
import pandas as pd
import unicodedata

from src.config import (
    NOMBRE_PROYECTO, 
    RUTA_DOCUMENTACION, 
    ZONA_HORARIA
)
from src.pipeline import ejecutar_ingesta


# ==================================================
# 1. DIAGNOSTICAR ESTRUCTURA DE DATOS
# ==================================================

def diagnosticar_fuente(df, nombre):

    print("\n" + "=" * 60)
    print(f"FUENTE: {nombre.upper()}")
    print("=" * 60)

    print(f"Registros: {len(df):,}")
    print(f"Columnas: {len(df.columns)}")

    diagnostico = pd.DataFrame({
        "columna": df.columns,
        "tipo_dato": df.dtypes.astype(str).values,
        "nulos": df.isna().sum().values,
        "valores_unicos": df.nunique().values
    })

    print("\nESTRUCTURA DE COLUMNAS")
    print(diagnostico.to_string(index=False))

    print("\nDuplicados exactos:")
    print(df.duplicated().sum())

    return diagnostico


# ==================================================
# 2. DIAGNOSTICAR TODAS LAS FUENTES
# ==================================================

def diagnosticar_fuentes(fuentes):

    resultados = []

    for nombre, df in fuentes.items():

        diagnostico = diagnosticar_fuente(
            df,
            nombre
        )

        diagnostico.insert(
            0,
            "fuente",
            nombre
        )

        resultados.append(diagnostico)

    return pd.concat(
        resultados,
        ignore_index=True
    )



# ==================================================
# 3. NORMALIZAR NOMBRES DE COLUMNAS
# ==================================================

def normalizar_columnas(df):

    df = df.copy()

    columnas = []

    for columna in df.columns:

        nombre = unicodedata.normalize(
            "NFKD",
            str(columna)
        )

        nombre = nombre.encode(
            "ascii",
            errors="ignore"
        ).decode("ascii")

        nombre = nombre.strip().lower()

        nombre = nombre.replace("(", "")
        nombre = nombre.replace(")", "")

        nombre = "_".join(nombre.split())

        columnas.append(nombre)

    df.columns = columnas

    return df


# ==================================================
# 4. LIMPIAR CATALOGO INSTRUMENTAL
# ==================================================

def limpiar_instrumental(df):

    df = normalizar_columnas(df)

    # Renombrar columnas

    df = df.rename(columns={
        "latitud_o": "latitud",
        "longitud_o": "longitud",
        "profundidad_km": "profundidad_km",
        "magnitud_m": "magnitud"
    })

    # Verificar columnas necesarias

    columnas_requeridas = [
        "fecha_utc",
        "hora_utc",
        "latitud",
        "longitud",
        "profundidad_km",
        "magnitud"
    ]

    faltantes = [
        columna
        for columna in columnas_requeridas
        if columna not in df.columns
    ]

    if faltantes:

        raise ValueError(
            f"Columnas faltantes: {faltantes}"
        )

    # Convertir campos numericos

    columnas_numericas = [
        "latitud",
        "longitud",
        "profundidad_km",
        "magnitud"
    ]

    for columna in columnas_numericas:

        df[columna] = pd.to_numeric(
            df[columna],
            errors="coerce"
        )

    # Unir fecha y hora UTC

    fecha_hora = (
        df["fecha_utc"].astype("string").str.strip()
        + " "
        + df["hora_utc"].astype("string").str.strip()
    )

    df["fecha_hora_utc"] = pd.to_datetime(
        fecha_hora,
        format="mixed",
        errors="coerce",
        utc=True
    )

    # Convertir a hora local del Peru

    df["fecha_hora_local"] = (
        df["fecha_hora_utc"]
        .dt.tz_convert(ZONA_HORARIA)
    )

    # Separar fecha y hora

    df["fecha_utc"] = (
        df["fecha_hora_utc"].dt.date
    )

    df["hora_utc"] = (
        df["fecha_hora_utc"].dt.time
    )

    df["fecha_local"] = (
        df["fecha_hora_local"].dt.date
    )

    df["hora_local"] = (
        df["fecha_hora_local"].dt.time
    )

    # Campos para analisis temporal

    df["anio"] = df["fecha_hora_local"].dt.year
    df["mes"] = df["fecha_hora_local"].dt.month
    df["dia"] = df["fecha_hora_local"].dt.day

    # Identificar fuente

    df["fuente"] = "IGP - Catalogo instrumental"

    # Ordenar columnas

    columnas_finales = [
        "fecha_hora_utc",
        "fecha_hora_local",
        "fecha_utc",
        "hora_utc",
        "fecha_local",
        "hora_local",
        "anio",
        "mes",
        "dia",
        "latitud",
        "longitud",
        "profundidad_km",
        "magnitud",
        "fuente"
    ]

    return df[columnas_finales]


# ==================================================
# 5. MOSTRAR RESULTADOS DE LIMPIEZA
# ==================================================

def mostrar_resultado_limpieza(original, limpio):

    print("\n" + "=" * 60)
    print("RESULTADO DE LIMPIEZA")
    print("=" * 60)

    print(f"Registros originales: {len(original):,}")
    print(f"Registros procesados: {len(limpio):,}")

    print(f"Columnas originales: {len(original.columns)}")
    print(f"Columnas procesadas: {len(limpio.columns)}")

    print("\nTipos de datos:")
    print(limpio.dtypes)

    print("\nValores nulos:")
    print(limpio.isna().sum())

    print("\nPrimeros 5 registros:")

    columnas = [
        "fecha_utc",
        "hora_utc",
        "fecha_local",
        "hora_local",
        "magnitud",
        "profundidad_km"
    ]

    print(
        limpio[columnas]
        .head(5)
        .to_string(index=False)
    )

    print("\nPeriodo UTC:")

    fechas_validas = limpio["fecha_utc"].dropna()

    print(f"Desde: {fechas_validas.min()}")
    print(f"Hasta: {fechas_validas.max()}")

    print("\nEstadisticas numericas:")

    print(
        limpio[
            [
                "latitud",
                "longitud",
                "profundidad_km",
                "magnitud"
            ]
        ].describe()
    )



# ==================================================
# 6. LIMPIAR CATALOGO HISTORICO
# ==================================================

def limpiar_historico(df):

    df = normalizar_columnas(df)

    # Renombrar columnas

    df = df.rename(columns={
        "latitud_o": "latitud",
        "longitud_o": "longitud",
        "magnitud_mb": "magnitud_mb",
        "magnitud_ms": "magnitud_ms",
        "magnitud_mw": "magnitud_mw"
    })

    # Verificar columnas necesarias

    columnas_requeridas = [
        "fecha_utc",
        "hora_utc",
        "latitud",
        "longitud",
        "profundidad_km",
        "magnitud_mb",
        "magnitud_ms",
        "magnitud_mw"
    ]

    faltantes = [
        columna
        for columna in columnas_requeridas
        if columna not in df.columns
    ]

    if faltantes:
        raise ValueError(
            f"Columnas faltantes: {faltantes}"
        )

    # Normalizar campos numericos

    columnas_numericas = [
        "latitud",
        "longitud",
        "profundidad_km",
        "magnitud_mb",
        "magnitud_ms",
        "magnitud_mw"
    ]

    for columna in columnas_numericas:

        df[columna] = pd.to_numeric(
            df[columna],
            errors="coerce"
        )

    # Conservar fecha y hora historicas

    df["fecha_utc"] = (
        df["fecha_utc"]
        .astype("string")
        .str.strip()
    )

    df["hora_utc"] = (
        df["hora_utc"]
        .astype("string")
        .str.strip()
    )

    # Obtener componentes de la fecha

    componentes = df["fecha_utc"].str.extract(
        r"^(\d{4})-(\d{2})-(\d{2})$"
    )

    df["anio"] = pd.to_numeric(
        componentes[0],
        errors="coerce"
    ).astype("Int64")

    df["mes"] = pd.to_numeric(
        componentes[1],
        errors="coerce"
    ).astype("Int64")

    df["dia"] = pd.to_numeric(
        componentes[2],
        errors="coerce"
    ).astype("Int64")

    # Identificar fuente

    df["fuente"] = "IGP - Catalogo historico"

    columnas_finales = [
        "fecha_utc",
        "hora_utc",
        "anio",
        "mes",
        "dia",
        "latitud",
        "longitud",
        "profundidad_km",
        "magnitud_mb",
        "magnitud_ms",
        "magnitud_mw",
        "fuente"
    ]

    return df[columnas_finales]


# ==================================================
# 7. MOSTRAR RESULTADO HISTORICO
# ==================================================

def mostrar_resultado_historico(original, limpio):

    print("\n" + "=" * 60)
    print("RESULTADO DE LIMPIEZA HISTORICA")
    print("=" * 60)

    print(f"Registros originales: {len(original):,}")
    print(f"Registros procesados: {len(limpio):,}")

    print(f"Columnas originales: {len(original.columns)}")
    print(f"Columnas procesadas: {len(limpio.columns)}")

    print("\nTipos de datos:")
    print(limpio.dtypes)

    print("\nValores nulos:")
    print(limpio.isna().sum())

    print("\nPrimeros 5 registros:")
    print(limpio.head(5).to_string(index=False))

    print("\nPeriodo historico:")
    print(f"Desde: {limpio['anio'].min()}")
    print(f"Hasta: {limpio['anio'].max()}")

    print("\nEstadisticas numericas:")

    print(
        limpio[
            [
                "profundidad_km",
                "magnitud_mb",
                "magnitud_ms",
                "magnitud_mw"
            ]
        ].describe()
    )



# ==================================================
# 8. NORMALIZAR CODIGO DE REPORTE
# ==================================================

def normalizar_codigo(codigos):

    partes = (
        codigos.astype("string")
        .str.strip()
        .str.extract(r"^(\d{4})-(\d{1,4})$")
    )

    return partes[0] + "-" + partes[1].str.zfill(4)


# ==================================================
# 9. LIMPIAR API ARCGIS
# ==================================================

def limpiar_arcgis(df):

    df = df.copy()

    # Renombrar columnas

    df = df.rename(columns={
        "code": "codigo",
        "lat": "latitud",
        "lon": "longitud",
        "prof": "profundidad_km",
        "ref": "referencia",
        "int_": "intensidad",
        "profundidad": "clasificacion_profundidad",
        "reporte": "numero_reporte"
    })

    # Normalizar codigo del reporte

    df["codigo"] = normalizar_codigo(
        df["codigo"]
    )

    # Convertir campos numericos

    columnas_numericas = [
        "latitud",
        "longitud",
        "profundidad_km",
        "magnitud",
        "numero_reporte"
    ]

    for columna in columnas_numericas:

        df[columna] = pd.to_numeric(
            df[columna],
            errors="coerce"
        )

    # Convertir fecha original

    fecha = pd.to_datetime(
        df["fecha"],
        unit="ms",
        errors="coerce",
        utc=True
    ).dt.strftime("%Y-%m-%d")

    # Unir fecha y hora local

    fecha_hora = (
        fecha.astype("string")
        + " "
        + df["hora"].astype("string").str.strip()
    )

    df["fecha_hora_local"] = pd.to_datetime(
        fecha_hora,
        format="mixed",
        errors="coerce"
    ).dt.tz_localize(ZONA_HORARIA)

    # Convertir a UTC

    df["fecha_hora_utc"] = (
        df["fecha_hora_local"]
        .dt.tz_convert("UTC")
    )

    # Conservar fechaevento para comparacion

    df["fechaevento_original"] = pd.to_datetime(
        df["fechaevento"],
        unit="ms",
        errors="coerce",
        utc=True
    )

    # Separar fechas y horas

    df["fecha_utc"] = df["fecha_hora_utc"].dt.date
    df["hora_utc"] = df["fecha_hora_utc"].dt.time

    df["fecha_local"] = df["fecha_hora_local"].dt.date
    df["hora_local"] = df["fecha_hora_local"].dt.time

    # Campos temporales

    df["anio"] = df["fecha_hora_local"].dt.year
    df["mes"] = df["fecha_hora_local"].dt.month
    df["dia"] = df["fecha_hora_local"].dt.day

    # Normalizar campos de texto

    columnas_texto = [
        "referencia",
        "intensidad",
        "departamento",
        "clasificacion_profundidad",
        "sentido"
    ]

    for columna in columnas_texto:

        df[columna] = (
            df[columna]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    # Identificar fuente

    df["fuente"] = "IGP - API ArcGIS"

    # Ordenar columnas

    columnas_finales = [
        "codigo",
        "objectid",
        "fecha_hora_utc",
        "fecha_hora_local",
        "fecha_utc",
        "hora_utc",
        "fecha_local",
        "hora_local",
        "anio",
        "mes",
        "dia",
        "latitud",
        "longitud",
        "profundidad_km",
        "clasificacion_profundidad",
        "magnitud",
        "referencia",
        "departamento",
        "intensidad",
        "sentido",
        "numero_reporte",
        "fechaevento_original",
        "fuente"
    ]

    return df[columnas_finales]



# ==================================================
# 10. LIMPIAR WEB SCRAPING
# ==================================================

def limpiar_web(df):

    df = df.copy()

    # Normalizar codigo

    df["codigo"] = normalizar_codigo(
        df["codigo"]
    )

    # Convertir magnitud

    df["magnitud"] = pd.to_numeric(
        df["magnitud"],
        errors="coerce"
    )

    # Normalizar fecha y hora local

    df["fecha_hora_local"] = pd.to_datetime(
        df["fecha_hora_local"],
        format="%d/%m/%Y %H:%M:%S",
        errors="coerce"
    ).dt.tz_localize(ZONA_HORARIA)

    # Convertir a UTC

    df["fecha_hora_utc"] = (
        df["fecha_hora_local"]
        .dt.tz_convert("UTC")
    )

    # Separar fechas y horas

    df["fecha_utc"] = df["fecha_hora_utc"].dt.date
    df["hora_utc"] = df["fecha_hora_utc"].dt.time

    df["fecha_local"] = df["fecha_hora_local"].dt.date
    df["hora_local"] = df["fecha_hora_local"].dt.time

    # Campos temporales

    df["anio"] = df["fecha_hora_local"].dt.year
    df["mes"] = df["fecha_hora_local"].dt.month
    df["dia"] = df["fecha_hora_local"].dt.day

    # Normalizar campos de texto

    columnas_texto = [
        "referencia",
        "semaforo",
        "url_reporte"
    ]

    for columna in columnas_texto:

        df[columna] = (
            df[columna]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    df["semaforo"] = (
        df["semaforo"].str.capitalize()
    )

    # Identificar fuente

    df["fuente"] = "IGP - Web Scraping"
    if "metodo_extraccion" in df.columns:
        df.loc[df["metodo_extraccion"].eq("API anual ajaxb"), "fuente"] = "IGP - API anual ajaxb"

    # Ordenar columnas

    columnas_finales = [
        "codigo",
        "fecha_hora_utc",
        "fecha_hora_local",
        "fecha_utc",
        "hora_utc",
        "fecha_local",
        "hora_local",
        "anio",
        "mes",
        "dia",
        "magnitud",
        "referencia",
        "semaforo",
        "url_reporte",
        "fuente"
    ]

    return df[columnas_finales]



# ==================================================
# 11. LIMPIAR API CENSIS
# ==================================================

def limpiar_censis(df):

    df = df.copy()

    # Renombrar columnas

    df = df.rename(columns={
        "codigos": "codigo",
        "profundidad": "profundidad_km"
    })

    # Normalizar codigo

    df["codigo"] = normalizar_codigo(
        df["codigo"]
    )

    # Convertir campos numericos

    columnas_numericas = [
        "latitud",
        "longitud",
        "profundidad_km",
        "magnitud"
    ]

    for columna in columnas_numericas:

        df[columna] = pd.to_numeric(
            df[columna],
            errors="coerce"
        )

    # Extraer fecha y hora local

    fecha_local = (
        df["fecha_local"]
        .astype("string")
        .str.slice(0, 10)
    )

    hora_local = (
        df["hora_local"]
        .astype("string")
        .str.slice(11, 19)
    )

    # Construir fecha y hora local

    df["fecha_hora_local"] = pd.to_datetime(
        fecha_local + " " + hora_local,
        format="%Y-%m-%d %H:%M:%S",
        errors="coerce"
    ).dt.tz_localize(ZONA_HORARIA)

    # Recuperar fecha y hora UTC original

    fecha_utc = (
        df["fecha_utc"]
        .astype("string")
        .str.slice(0, 10)
    )

    hora_utc = (
        df["hora_utc"]
        .astype("string")
        .str.slice(11, 19)
    )

    df["fecha_hora_utc_original"] = pd.to_datetime(
        fecha_utc + " " + hora_utc,
        format="%Y-%m-%d %H:%M:%S",
        errors="coerce",
        utc=True
    )

    # Calcular UTC desde la hora local

    df["fecha_hora_utc_calculada"] = (
        df["fecha_hora_local"]
        .dt.tz_convert("UTC")
    )

    # Identificar origen de la fecha UTC

    df["origen_utc"] = "Original"

    df.loc[
        df["fecha_hora_utc_original"].isna(),
        "origen_utc"
    ] = "Calculado"

    # Completar informacion UTC faltante

    df["fecha_hora_utc"] = (
        df["fecha_hora_utc_original"]
        .fillna(df["fecha_hora_utc_calculada"])
    )

    df.loc[
        df["fecha_hora_utc"].isna(),
        "origen_utc"
    ] = "No disponible"

    # Comparar UTC original y calculado

    df["diferencia_utc_segundos"] = (
        df["fecha_hora_utc_original"]
        - df["fecha_hora_utc_calculada"]
    ).dt.total_seconds()

    # Separar fechas y horas

    df["fecha_utc"] = df["fecha_hora_utc"].dt.date
    df["hora_utc"] = df["fecha_hora_utc"].dt.time

    df["fecha_local"] = df["fecha_hora_local"].dt.date
    df["hora_local"] = df["fecha_hora_local"].dt.time

    # Campos temporales

    df["anio"] = df["fecha_hora_local"].dt.year
    df["mes"] = df["fecha_hora_local"].dt.month
    df["dia"] = df["fecha_hora_local"].dt.day

    # Limpiar campos de texto

    columnas_texto = [
        "referencia",
        "intensidad"
    ]

    for columna in columnas_texto:

        df[columna] = (
            df[columna]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    # Identificar fuente

    df["fuente"] = "IGP - API CENSIS"

    # Seleccionar columnas finales

    columnas_finales = [
        "codigo",
        "idlistasismos",
        "numero_reporte",
        "fecha_hora_utc",
        "fecha_hora_local",
        "fecha_utc",
        "hora_utc",
        "fecha_local",
        "hora_local",
        "anio",
        "mes",
        "dia",
        "latitud",
        "longitud",
        "profundidad_km",
        "magnitud",
        "referencia",
        "intensidad",
        "origen_utc",
        "fecha_hora_utc_original",
        "fecha_hora_utc_calculada",
        "diferencia_utc_segundos",
        "mapa_sismico_url",
        "mapa_aceleracion_teorica_url",
        "mapa_intensidades_url",
        "mapa_pseudo_aceleracion_url",
        "mapa_aceleracion_maxima_url",
        "mapa_velocidades_maxima_url",
        "reporte_acelerometrico_pdf",
        "createdAt",
        "updatedAt",
        "fuente"
    ]

    return df[columnas_finales]



# ==================================================
# 12. LIMPIAR TODAS LAS FUENTES
# ==================================================

def limpiar_fuentes(fuentes):

    fuentes_limpias = {
        "historico": limpiar_historico(
            fuentes["historico"]
        ),

        "instrumental": limpiar_instrumental(
            fuentes["instrumental"]
        ),

        "arcgis": limpiar_arcgis(
            fuentes["arcgis"]
        ),

        "web_scraping": limpiar_web(
            fuentes["web_scraping"]
        ),

        "censis": limpiar_censis(
            fuentes["censis"]
        )
    }

    return fuentes_limpias


# ==================================================
# 13. RESUMEN GENERAL DE LIMPIEZA
# ==================================================

def resumen_limpieza(originales, limpias):

    resultados = []

    for nombre, df in limpias.items():

        original = originales[nombre]

        resultados.append({
            "fuente": nombre,
            "registros_originales": len(original),
            "registros_procesados": len(df),
            "columnas_originales": len(original.columns),
            "columnas_procesadas": len(df.columns),
            "registros_eliminados": len(original) - len(df)
        })

    resumen = pd.DataFrame(resultados)

    return resumen


# ==================================================
# 14. PRUEBA GENERAL DE LIMPIEZA
# ==================================================

if __name__ == "__main__":

    print("=" * 60)
    print(NOMBRE_PROYECTO)
    print("LIMPIEZA GENERAL DE FUENTES")
    print("=" * 60)

    try:

        originales = ejecutar_ingesta(
            actualizar=False
        )

        limpias = limpiar_fuentes(originales)

        resumen = resumen_limpieza(
            originales,
            limpias
        )

        print("\nRESUMEN GENERAL DE LIMPIEZA")

        print(resumen.to_string(index=False))

        print("\nCONTROL DE FECHAS")

        for nombre, df in limpias.items():

            if "fecha_hora_utc" in df.columns:

                nulos = df["fecha_hora_utc"].isna().sum()

                print(f"{nombre}: {nulos} fechas UTC nulas")

        historico = limpias["historico"]

        print("\nCONTROL HISTORICO")

        print(
            f"Registros sin anio: "
            f"{historico['anio'].isna().sum()}"
        )

        print("\nFechas historicas sin anio identificado:")

        print(
            historico.loc[
                historico["anio"].isna(),
                ["fecha_utc", "hora_utc"]
            ].head(10).to_string(index=False)
        )

        print("\nCONTROL CENSIS")

        print(
            limpias["censis"]["origen_utc"]
            .value_counts()
        )

        print("\nLimpieza general completada correctamente.")

    except Exception as error:

        print(f"\nERROR: {error}")
        raise SystemExit(1)
