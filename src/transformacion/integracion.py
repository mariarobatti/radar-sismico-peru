
import pandas as pd
import numpy as np
from time import perf_counter
import sys

from src.config import (
    NOMBRE_PROYECTO,
    RUTA_PROCESADOS,
    RUTA_DOCUMENTACION,
    ARCHIVO_INSTRUMENTAL,
    ARCHIVO_HISTORICO,
    ARCHIVO_REPORTES
)

# ==================================================
# 1. PARAMETROS DE INTEGRACION
# ==================================================

TOLERANCIA_SEGUNDOS = 2
TOLERANCIA_COORDENADAS = 0.05
TOLERANCIA_MAGNITUD = 0.2
TOLERANCIA_PROFUNDIDAD = 10

VENTANA_REVISION_SEGUNDOS = 60


# ==================================================
# 2. INTEGRAR REPORTES POR CODIGO
# ==================================================

def integrar_reportes(fuentes):

    censis = fuentes["censis"].copy()
    web = fuentes["web_scraping"].copy()
    arcgis = fuentes["arcgis"].copy()

    censis["en_censis"] = True
    web["en_web"] = True
    arcgis["en_arcgis"] = True

    # Campos complementarios de Web Scraping

    columnas_web = [
        "codigo",
        "semaforo",
        "url_reporte",
        "magnitud",
        "fecha_hora_utc",
        "en_web"
    ]

    web = web[columnas_web].rename(columns={
        "magnitud": "magnitud_web",
        "fecha_hora_utc": "fecha_utc_web"
    })

    # Campos complementarios de ArcGIS

    columnas_arcgis = [
        "codigo",
        "objectid",
        "departamento",
        "clasificacion_profundidad",
        "sentido",
        "magnitud",
        "fecha_hora_utc",
        "en_arcgis"
    ]

    complemento_arcgis = arcgis[
        columnas_arcgis
    ].rename(columns={
        "magnitud": "magnitud_arcgis",
        "fecha_hora_utc": "fecha_utc_arcgis"
    })

    # Relacionar fuentes

    reportes = censis.merge(
        web,
        on="codigo",
        how="left",
        validate="one_to_one"
    )

    reportes = reportes.merge(
        complemento_arcgis,
        on="codigo",
        how="left",
        validate="one_to_one"
    )

    # Incorporar reportes nuevos de ArcGIS
    # que todavia no existen en CENSIS

    nuevos_arcgis = arcgis.loc[
        ~arcgis["codigo"].isin(censis["codigo"])
    ].copy()

    nuevos_arcgis["en_censis"] = False

    nuevos_arcgis["magnitud_arcgis"] = (
        nuevos_arcgis["magnitud"]
    )

    nuevos_arcgis["fecha_utc_arcgis"] = (
        nuevos_arcgis["fecha_hora_utc"]
    )

    nuevos_arcgis = nuevos_arcgis.merge(
        web,
        on="codigo",
        how="left",
        validate="one_to_one"
    )

    reportes = pd.concat(
        [reportes, nuevos_arcgis],
        ignore_index=True
    )

    # Indicadores de procedencia

    for columna in [
        "en_censis",
        "en_web",
        "en_arcgis"
    ]:

        reportes[columna] = (
            reportes[columna]
            .eq(True)
            .fillna(False)
        )

    # Diferencias entre fuentes

    reportes["diferencia_magnitud_web"] = (
        reportes["magnitud"]
        - reportes["magnitud_web"]
    )

    reportes["diferencia_magnitud_arcgis"] = (
        reportes["magnitud"]
        - reportes["magnitud_arcgis"]
    )

    reportes["diferencia_segundos_web"] = (
        reportes["fecha_hora_utc"]
        - reportes["fecha_utc_web"]
    ).dt.total_seconds()

    reportes["diferencia_segundos_arcgis"] = (
        reportes["fecha_hora_utc"]
        - reportes["fecha_utc_arcgis"]
    ).dt.total_seconds()

    if reportes["codigo"].duplicated().any():
        raise ValueError(
            "Existen codigos duplicados en reportes."
        )

    # Identificar reportes web sin detalle

    web_sin_detalle = web.loc[
        ~web["codigo"].isin(reportes["codigo"])
    ].copy()

    return reportes, web_sin_detalle


# ==================================================
# 3. PREPARAR CATALOGO INSTRUMENTAL
# ==================================================

def preparar_instrumental(df):

    df = df.copy()

    df = df.sort_values(
        [
            "fecha_hora_utc",
            "latitud",
            "longitud",
            "magnitud",
            "profundidad_km"
        ],
        kind="stable"
    ).reset_index(drop=True)

    df["id_evento"] = [
        f"INS-{numero:07d}"
        for numero in range(1, len(df) + 1)
    ]

    df["codigo"] = pd.Series(
        pd.NA,
        index=df.index,
        dtype="string"
    )

    df["estado_integracion"] = "Solo catalogo"

    return df


# ==================================================
# 4. BUSCAR COINCIDENCIAS
# ==================================================

def buscar_coincidencias(instrumental, reportes):
    # Buscar todas las ventanas temporales de una sola vez.
    fechas = instrumental["fecha_hora_utc"]
    fechas_reportes = reportes["fecha_hora_utc"]
    ventana = pd.Timedelta(seconds=VENTANA_REVISION_SEGUNDOS)
    inicios = fechas.searchsorted(fechas_reportes - ventana, side="left")
    fines = fechas.searchsorted(fechas_reportes + ventana, side="right")

    # Extraer columnas una vez, sin copiar DataFrames por reporte.
    campos = ["latitud", "longitud", "magnitud", "profundidad_km"]
    nombres = ["dif_segundos", "dif_latitud", "dif_longitud",
               "dif_magnitud", "dif_profundidad"]
    tolerancias = [TOLERANCIA_SEGUNDOS, TOLERANCIA_COORDENADAS,
                   TOLERANCIA_COORDENADAS, TOLERANCIA_MAGNITUD,
                   TOLERANCIA_PROFUNDIDAD]
    valores = instrumental[campos].to_numpy(dtype=float, na_value=np.nan)
    valores_reportes = reportes[campos].to_numpy(dtype=float, na_value=np.nan)
    ids = instrumental["id_evento"].to_numpy()
    resultados = []

    for k, (codigo, fecha) in enumerate(zip(reportes["codigo"], fechas_reportes)):
        inicio, fin = inicios[k], fines[k]
        diferencias = np.empty((fin - inicio, 5), dtype=float)
        diferencias[:, 0] = (fechas.iloc[inicio:fin] - fecha).dt.total_seconds().abs().to_numpy()
        diferencias[:, 1:] = np.abs(valores[inicio:fin] - valores_reportes[k])
        candidatos = np.flatnonzero((diferencias <= tolerancias).all(axis=1))
        resultado = {
            "codigo": codigo, "id_evento": None,
            "candidatos": len(candidatos), "eventos_cercanos": int(fin - inicio),
            **dict.fromkeys(nombres),
            "ids_cercanos": ";".join(ids[inicio:fin]),
            "estado_integracion": ""
        }
        if len(candidatos) == 1:
            j = candidatos[0]
            resultado["id_evento"] = ids[inicio + j]
            resultado.update(zip(nombres, diferencias[j]))
            resultado["estado_integracion"] = "Coincidente"
        elif len(candidatos) > 1:
            resultado["estado_integracion"] = "Coincidencia multiple"
        elif fin > inicio:
            resultado["estado_integracion"] = "Requiere revision"
        else:
            resultado["estado_integracion"] = "Sin coincidencia"
        resultados.append(resultado)

    control = pd.DataFrame(resultados)
    conflicto = (control["id_evento"].notna()
                 & control["id_evento"].duplicated(keep=False))
    control.loc[conflicto, "estado_integracion"] = "Conflicto de asignacion"
    control.loc[conflicto, "id_evento"] = None
    return control


def buscar_coincidencias_original(instrumental, reportes):

    resultados = []

    fechas = instrumental["fecha_hora_utc"]

    for _, evento in reportes.iterrows():

        fecha = evento["fecha_hora_utc"]

        # Buscar eventos cercanos en el tiempo

        inicio = fecha - pd.Timedelta(
            seconds=VENTANA_REVISION_SEGUNDOS
        )

        fin = fecha + pd.Timedelta(
            seconds=VENTANA_REVISION_SEGUNDOS
        )

        posicion_inicio = fechas.searchsorted(
            inicio,
            side="left"
        )

        posicion_fin = fechas.searchsorted(
            fin,
            side="right"
        )

        cercanos = instrumental.iloc[
            posicion_inicio:posicion_fin
        ].copy()

        cercanos["dif_segundos"] = (
            cercanos["fecha_hora_utc"] - fecha
        ).dt.total_seconds().abs()

        cercanos["dif_latitud"] = (
            cercanos["latitud"] - evento["latitud"]
        ).abs()

        cercanos["dif_longitud"] = (
            cercanos["longitud"] - evento["longitud"]
        ).abs()

        cercanos["dif_magnitud"] = (
            cercanos["magnitud"] - evento["magnitud"]
        ).abs()

        cercanos["dif_profundidad"] = (
            cercanos["profundidad_km"]
            - evento["profundidad_km"]
        ).abs()

        # Aplicar tolerancias

        candidatos = cercanos.loc[
            cercanos["dif_segundos"].le(
                TOLERANCIA_SEGUNDOS
            )
            & cercanos["dif_latitud"].le(
                TOLERANCIA_COORDENADAS
            )
            & cercanos["dif_longitud"].le(
                TOLERANCIA_COORDENADAS
            )
            & cercanos["dif_magnitud"].le(
                TOLERANCIA_MAGNITUD
            )
            & cercanos["dif_profundidad"].le(
                TOLERANCIA_PROFUNDIDAD
            )
        ]

        resultado = {
            "codigo": evento["codigo"],
            "id_evento": None,
            "candidatos": len(candidatos),
            "eventos_cercanos": len(cercanos),
            "dif_segundos": None,
            "dif_latitud": None,
            "dif_longitud": None,
            "dif_magnitud": None,
            "dif_profundidad": None,
            "ids_cercanos": ";".join(
                cercanos["id_evento"].tolist()
            ),
            "estado_integracion": ""
        }

        if len(candidatos) == 1:

            candidato = candidatos.iloc[0]

            resultado["id_evento"] = (
                candidato["id_evento"]
            )

            for columna in [
                "dif_segundos",
                "dif_latitud",
                "dif_longitud",
                "dif_magnitud",
                "dif_profundidad"
            ]:

                resultado[columna] = candidato[columna]

            resultado["estado_integracion"] = (
                "Coincidente"
            )

        elif len(candidatos) > 1:

            resultado["estado_integracion"] = (
                "Coincidencia multiple"
            )

        elif not cercanos.empty:

            resultado["estado_integracion"] = (
                "Requiere revision"
            )

        else:

            resultado["estado_integracion"] = (
                "Sin coincidencia"
            )

        resultados.append(resultado)

    control = pd.DataFrame(resultados)

    # Evitar relacionar dos reportes con un mismo evento

    conflicto = (
        control["id_evento"].notna()
        & control["id_evento"].duplicated(keep=False)
    )

    control.loc[
        conflicto,
        "estado_integracion"
    ] = "Conflicto de asignacion"

    control.loc[
        conflicto,
        "id_evento"
    ] = None

    return control


# ==================================================
# 5. CONSTRUIR BASE INSTRUMENTAL CONSOLIDADA
# ==================================================

def consolidar_instrumental(instrumental, reportes, control):

    base = instrumental.copy()

    coincidencias = control.loc[
        control["estado_integracion"].eq("Coincidente"),
        ["id_evento", "codigo"]
    ]

    mapa_codigos = coincidencias.set_index(
        "id_evento"
    )["codigo"]

    base["codigo"] = base["id_evento"].map(
        mapa_codigos
    ).astype("string")

    base.loc[
        base["codigo"].notna(),
        "estado_integracion"
    ] = "Catalogo enriquecido"

    # Eventos sin coincidencia cercana

    codigos_nuevos = control.loc[
        control["estado_integracion"].eq(
            "Sin coincidencia"
        ),
        "codigo"
    ]

    nuevos = reportes.loc[
        reportes["codigo"].isin(codigos_nuevos)
    ].copy()

    nuevos["id_evento"] = (
        "REP-" + nuevos["codigo"]
    )

    nuevos["estado_integracion"] = (
        "Reporte incorporado provisionalmente"
    )

    columnas_base = base.columns.tolist()

    nuevos = nuevos.reindex(
        columns=columnas_base
    )

    base = pd.concat(
        [base, nuevos],
        ignore_index=True
    )

    # Incorporar informacion complementaria

    columnas_complementarias = [
        "codigo",
        "referencia",
        "departamento",
        "intensidad",
        "semaforo",
        "url_reporte",
        "en_censis",
        "en_web",
        "en_arcgis",
        "mapa_sismico_url",
        "mapa_aceleracion_teorica_url",
        "mapa_intensidades_url",
        "reporte_acelerometrico_pdf"
    ]

    base = base.merge(
        reportes[columnas_complementarias],
        on="codigo",
        how="left",
        validate="many_to_one"
    )

    for columna in [
        "en_censis",
        "en_web",
        "en_arcgis"
    ]:

        base[columna] = (
            base[columna].eq(True).fillna(False)
        )

    base = base.sort_values(
        "fecha_hora_utc"
    ).reset_index(drop=True)

    if base["id_evento"].duplicated().any():
        raise ValueError(
            "Existen identificadores internos duplicados."
        )

    if base["codigo"].dropna().duplicated().any():
        raise ValueError(
            "Existen codigos de reporte duplicados."
        )

    return base


# ==================================================
# 6. PREPARAR CATALOGO HISTORICO
# ==================================================

def preparar_historico(df):

    df = df.copy().reset_index(drop=True)

    df["id_evento"] = [
        f"HIS-{numero:07d}"
        for numero in range(1, len(df) + 1)
    ]

    return df


# ==================================================
# 7. EJECUTAR INTEGRACION
# ==================================================

def integrar_fuentes(fuentes):

    historico = preparar_historico(
        fuentes["historico"]
    )

    instrumental = preparar_instrumental(
        fuentes["instrumental"]
    )

    reportes, web_sin_detalle = integrar_reportes(
        fuentes
    )

    inicio = perf_counter()
    control = buscar_coincidencias(instrumental, reportes)
    tiempo_nuevo = perf_counter() - inicio
    print(f"Busqueda optimizada: {tiempo_nuevo:.3f} segundos")
    if "--comparar" in sys.argv:
        inicio = perf_counter()
        control_anterior = buscar_coincidencias_original(instrumental, reportes)
        tiempo_anterior = perf_counter() - inicio
        pd.testing.assert_frame_equal(control_anterior, control, check_dtype=False,
                                      check_exact=True)
        print("Comparacion: controles identicos (todos los campos).")
        print(f"Busqueda anterior: {tiempo_anterior:.3f} segundos")
        print(f"Reduccion de tiempo: {100*(1-tiempo_nuevo/tiempo_anterior):.2f}%")

    consolidado = consolidar_instrumental(
        instrumental,
        reportes,
        control
    )

    reportes = reportes.merge(
        control[
            [
                "codigo",
                "id_evento",
                "estado_integracion"
            ]
        ],
        on="codigo",
        how="left",
        validate="one_to_one"
    )

    mapa_ids = consolidado.loc[
        consolidado["codigo"].notna()
    ].set_index("codigo")["id_evento"]

    reportes["id_evento"] = (
        reportes["codigo"].map(mapa_ids)
    )

    pendientes = control.loc[
        control["estado_integracion"].isin([
            "Coincidencia multiple",
            "Requiere revision",
            "Conflicto de asignacion"
        ])
    ].copy()

    return {
        "historico": historico,
        "instrumental": consolidado,
        "reportes": reportes,
        "control_integracion": control,
        "pendientes": pendientes,
        "web_sin_detalle": web_sin_detalle
    }


# ==================================================
# 8. GUARDAR ARCHIVOS PROCESADOS
# ==================================================

def guardar_resultados(resultados):

    RUTA_PROCESADOS.mkdir(
        parents=True,
        exist_ok=True
    )

    RUTA_DOCUMENTACION.mkdir(
        parents=True,
        exist_ok=True
    )

    resultados["historico"].to_parquet(
        ARCHIVO_HISTORICO,
        index=False
    )

    resultados["instrumental"].to_parquet(
        ARCHIVO_INSTRUMENTAL,
        index=False
    )

    resultados["reportes"].to_parquet(
        ARCHIVO_REPORTES,
        index=False
    )

    resultados["control_integracion"].to_parquet(
        RUTA_PROCESADOS / "control_integracion.parquet",
        index=False
    )

    resultados["pendientes"].to_parquet(
        RUTA_PROCESADOS / "pendientes_integracion.parquet",
        index=False
    )

    # Reporte de control en Excel

    resumen = (
        resultados["control_integracion"]
        ["estado_integracion"]
        .value_counts()
        .rename_axis("estado")
        .reset_index(name="registros")
    )

    archivo_excel = (
        RUTA_DOCUMENTACION
        / "control_integracion.xlsx"
    )

    with pd.ExcelWriter(
        archivo_excel,
        engine="openpyxl"
    ) as writer:

        resumen.to_excel(
            writer,
            sheet_name="Resumen",
            index=False
        )

        resultados["control_integracion"].to_excel(
            writer,
            sheet_name="Detalle",
            index=False
        )

        resultados["pendientes"].to_excel(
            writer,
            sheet_name="Pendientes",
            index=False
        )

        web_pendiente = (
            resultados["web_sin_detalle"].copy()
        )

        if "fecha_utc_web" in web_pendiente.columns:

            web_pendiente["fecha_utc_web"] = (
                web_pendiente["fecha_utc_web"]
                .astype("string")
            )

        web_pendiente.to_excel(
            writer,
            sheet_name="Web sin detalle",
            index=False
        )


# ==================================================
# 9. MOSTRAR RESUMEN
# ==================================================

def mostrar_resumen_integracion(resultados):

    print("\n" + "=" * 60)
    print("RESUMEN GENERAL DE INTEGRACION")
    print("=" * 60)

    for nombre, df in resultados.items():

        print(f"{nombre}: {len(df):,}")

    print("\nRESULTADO DEL CRUCE DE REPORTES")

    print(
        resultados["control_integracion"]
        ["estado_integracion"]
        .value_counts()
        .to_string()
    )

    print("\nBASE INSTRUMENTAL CONSOLIDADA")

    print(
        resultados["instrumental"]
        ["estado_integracion"]
        .value_counts()
        .to_string()
    )

    print("\nCOBERTURA DE FUENTES EN REPORTES")

    for columna in [
        "en_censis",
        "en_web",
        "en_arcgis"
    ]:

        total = resultados["reportes"][columna].sum()

        print(f"{columna}: {total:,}")

    print("\nIdentificadores internos duplicados:")

    print(
        resultados["instrumental"]
        ["id_evento"]
        .duplicated()
        .sum()
    )


# ==================================================
# 10. PRUEBA GENERAL DE INTEGRACION
# ==================================================

if __name__ == "__main__":

    from src.pipeline import ejecutar_ingesta

    from src.transformacion.limpieza import (
        limpiar_fuentes
    )

    from src.transformacion.validacion import (
        validar_fuentes
    )

    print("=" * 60)
    print(NOMBRE_PROYECTO)
    print("INTEGRACION DE FUENTES SISMICAS")
    print("=" * 60)

    try:

        originales = ejecutar_ingesta(
            actualizar=False
        )

        limpias = limpiar_fuentes(originales)

        validas, rechazadas, calidad = (
            validar_fuentes(limpias)
        )

        resultados = integrar_fuentes(validas)

        guardar_resultados(resultados)

        mostrar_resumen_integracion(resultados)

        print("\nArchivos Parquet generados.")
        print("\nIntegracion completada correctamente.")

    except Exception as error:

        print(f"\nERROR: {error}")
        raise SystemExit(1)
