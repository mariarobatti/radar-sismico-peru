
import pandas as pd

from src.config import (
    NOMBRE_PROYECTO,
    RUTA_RECHAZADOS,
    RUTA_PROCESADOS,
    RUTA_DOCUMENTACION,
    ARCHIVO_CONTROL_CALIDAD
)


# ==================================================
# 1. VALIDAR UNA FUENTE
# ==================================================

def validar_fuente(df, nombre):

    df = df.copy().reset_index(drop=True)

    errores = pd.Series("", index=df.index)
    observaciones = pd.Series("", index=df.index)

    def registrar_error(condicion, mensaje):

        condicion = condicion.fillna(False)

        errores.loc[condicion] += mensaje + "; "

    def registrar_observacion(condicion, mensaje):

        condicion = condicion.fillna(False)

        observaciones.loc[condicion] += mensaje + "; "

    # --------------------------------------------------
    # Validar fechas
    # --------------------------------------------------

    if nombre == "historico":

        registrar_error(
            df["anio"].isna(),
            "Anio historico no identificado"
        )

        registrar_error(
            df["anio"].notna()
            & ~df["anio"].between(1471, 1959),
            "Anio fuera del periodo historico"
        )

        registrar_observacion(
            ~df["mes"].between(1, 12).fillna(False)
            | ~df["dia"].between(1, 31).fillna(False),
            "Fecha historica incompleta o irregular"
        )

    else:

        registrar_error(
            df["fecha_hora_utc"].isna(),
            "Fecha UTC invalida"
        )

        registrar_error(
            df["fecha_hora_local"].isna(),
            "Fecha local invalida"
        )

    # --------------------------------------------------
    # Validar coordenadas
    # --------------------------------------------------

    if "latitud" in df.columns:

        registrar_error(
            ~df["latitud"].between(-90, 90).fillna(False),
            "Latitud invalida o faltante"
        )

    if "longitud" in df.columns:

        registrar_error(
            ~df["longitud"].between(-180, 180).fillna(False),
            "Longitud invalida o faltante"
        )

    # --------------------------------------------------
    # Validar profundidad
    # --------------------------------------------------

    if "profundidad_km" in df.columns:

        registrar_error(
            df["profundidad_km"].lt(0),
            "Profundidad negativa"
        )

        registrar_observacion(
            df["profundidad_km"].gt(700),
            "Profundidad superior a 700 km"
        )

        if nombre == "historico":

            registrar_observacion(
                df["profundidad_km"].isna(),
                "Profundidad no disponible"
            )

        else:

            registrar_error(
                df["profundidad_km"].isna(),
                "Profundidad faltante"
            )

    # --------------------------------------------------
    # Validar magnitudes
    # --------------------------------------------------

    if nombre == "historico":

        columnas_magnitud = [
            "magnitud_mb",
            "magnitud_ms",
            "magnitud_mw"
        ]

        for columna in columnas_magnitud:

            registrar_error(
                df[columna].notna()
                & ~df[columna].between(0, 10),
                f"Valor irregular en {columna}"
            )

        registrar_observacion(
            df[columnas_magnitud].isna().all(axis=1),
            "Sin magnitud disponible"
        )

    elif "magnitud" in df.columns:

        registrar_error(
            ~df["magnitud"].between(0, 10).fillna(False),
            "Magnitud invalida o faltante"
        )

    # --------------------------------------------------
    # Validar codigos
    # --------------------------------------------------

    if "codigo" in df.columns:

        codigo_valido = (
            df["codigo"]
            .astype("string")
            .str.fullmatch(r"\d{4}-\d{4}")
            .fillna(False)
        )

        registrar_error(
            ~codigo_valido,
            "Codigo invalido o faltante"
        )

        registrar_error(
            df["codigo"].notna()
            & df["codigo"].duplicated(keep=False),
            "Codigo duplicado"
        )

    # --------------------------------------------------
    # Validar intensidad
    # --------------------------------------------------

    if "intensidad" in df.columns:

        registrar_observacion(
            df["intensidad"].isna(),
            "Intensidad no disponible"
        )

    # --------------------------------------------------
    # Validar diferencias de horario
    # --------------------------------------------------

    if "diferencia_utc_segundos" in df.columns:

        registrar_observacion(
            df["diferencia_utc_segundos"].notna()
            & df["diferencia_utc_segundos"].ne(0),
            "Diferencia entre UTC original y calculado"
        )

    # --------------------------------------------------
    # Validar semaforo sismico
    # --------------------------------------------------

    if "semaforo" in df.columns:

        esperado = pd.Series(
            pd.NA,
            index=df.index,
            dtype="string"
        )

        esperado.loc[df["magnitud"].lt(4.5)] = "Verde"

        esperado.loc[
            df["magnitud"].ge(4.5)
            & df["magnitud"].lt(6)
        ] = "Amarillo"

        esperado.loc[df["magnitud"].ge(6)] = "Rojo"

        registrar_observacion(
            esperado.notna()
            & df["semaforo"].ne(esperado),
            "Semaforo diferente al esperado"
        )

        registrar_observacion(
            df["semaforo"].isna(),
            "Semaforo no disponible"
        )

    # --------------------------------------------------
    # Validar duplicados exactos
    # --------------------------------------------------

    registrar_observacion(
        df.duplicated(keep=False),
        "Posible duplicado exacto"
    )

    # --------------------------------------------------
    # Clasificar registros
    # --------------------------------------------------

    df["motivo_rechazo"] = errores.str.strip("; ")
    df["observaciones"] = observaciones.str.strip("; ")

    df["estado_calidad"] = "Valido"

    df.loc[
        df["observaciones"].ne(""),
        "estado_calidad"
    ] = "Observado"

    df.loc[
        df["motivo_rechazo"].ne(""),
        "estado_calidad"
    ] = "Rechazado"

    validos = df.loc[
        df["estado_calidad"].ne("Rechazado")
    ].copy()

    rechazados = df.loc[
        df["estado_calidad"].eq("Rechazado")
    ].copy()

    return validos, rechazados


# ==================================================
# 2. VALIDAR TODAS LAS FUENTES
# ==================================================

def validar_fuentes(fuentes):

    fuentes_validas = {}
    fuentes_rechazadas = {}
    resultados = []

    for nombre, df in fuentes.items():

        validos, rechazados = validar_fuente(
            df,
            nombre
        )

        fuentes_validas[nombre] = validos
        fuentes_rechazadas[nombre] = rechazados

        observados = (
            validos["estado_calidad"]
            .eq("Observado")
            .sum()
        )

        resultados.append({
            "fuente": nombre,
            "registros_procesados": len(df),
            "validos_sin_observaciones": (
                len(validos) - observados
            ),
            "observados": observados,
            "rechazados": len(rechazados),
            "aceptados": len(validos),
            "porcentaje_aceptacion": round(
                len(validos) / len(df) * 100, 2
            ) if len(df) else 0
        })

    resumen = pd.DataFrame(resultados)

    return (
        fuentes_validas,
        fuentes_rechazadas,
        resumen
    )


# ==================================================
# 3. GUARDAR REGISTROS RECHAZADOS
# ==================================================

def guardar_rechazados(fuentes_rechazadas):

    RUTA_RECHAZADOS.mkdir(
        parents=True,
        exist_ok=True
    )

    for nombre, df in fuentes_rechazadas.items():

        archivo = (
            RUTA_RECHAZADOS
            / f"rechazados_{nombre}.csv"
        )

        df.to_csv(
            archivo,
            index=False,
            sep=";",
            encoding="utf-8-sig"
        )


# ==================================================
# 4. GUARDAR CONTROL DE CALIDAD
# ==================================================

def guardar_control_calidad(resumen):

    RUTA_PROCESADOS.mkdir(
        parents=True,
        exist_ok=True
    )

    RUTA_DOCUMENTACION.mkdir(
        parents=True,
        exist_ok=True
    )

    resumen.to_parquet(
        ARCHIVO_CONTROL_CALIDAD,
        index=False
    )

    archivo_excel = (
        RUTA_DOCUMENTACION
        / "control_calidad.xlsx"
    )

    resumen.to_excel(
        archivo_excel,
        index=False
    )


# ==================================================
# 5. MOSTRAR RESULTADOS
# ==================================================

def mostrar_control_calidad(resumen):

    print("\n" + "=" * 60)
    print("CONTROL GENERAL DE CALIDAD")
    print("=" * 60)

    columnas = [
        "fuente",
        "registros_procesados",
        "validos_sin_observaciones",
        "observados",
        "rechazados",
        "aceptados"
    ]

    print(
        resumen[columnas].to_string(index=False)
    )

    print(
        f"\nTotal rechazados: "
        f"{resumen['rechazados'].sum():,}"
    )


# ==================================================
# 6. EJECUTAR VALIDACION GENERAL
# ==================================================

if __name__ == "__main__":

    from src.pipeline import ejecutar_ingesta
    from src.transformacion.limpieza import limpiar_fuentes

    print("=" * 60)
    print(NOMBRE_PROYECTO)
    print("VALIDACION GENERAL DE DATOS")
    print("=" * 60)

    try:

        originales = ejecutar_ingesta(
            actualizar=False
        )

        limpias = limpiar_fuentes(originales)

        validas, rechazadas, resumen = validar_fuentes(
            limpias
        )

        guardar_rechazados(rechazadas)

        guardar_control_calidad(resumen)

        mostrar_control_calidad(resumen)

        print("\nDETALLE DE REGISTROS RECHAZADOS")

        for nombre, df in rechazadas.items():

            if not df.empty:

                print(f"\nFuente: {nombre}")

                print(
                    df["motivo_rechazo"]
                    .value_counts()
                    .to_string()
                )

        print("\nValidacion completada correctamente.")

    except Exception as error:

        print(f"\nERROR: {error}")
        raise SystemExit(1)
