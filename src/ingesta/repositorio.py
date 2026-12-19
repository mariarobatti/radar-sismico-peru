import pandas as pd

from src.config import RUTA_HISTORICO, RUTA_INSTRUMENTAL


# ==================================================
# 1. LOCALIZAR ARCHIVO DEL CATALOGO
# ==================================================

def buscar_archivo(ruta, patron):

    archivos = sorted(ruta.glob(patron))

    if not archivos:
        raise FileNotFoundError(
            f"No se encontraron archivos en: {ruta}"
        )

    return archivos[-1]


# ==================================================
# 2. LEER ARCHIVO EXCEL
# ==================================================

def leer_catalogo(archivo):

    df = pd.read_excel(
        archivo,
        engine="openpyxl"
    )

    if df.empty:
        raise ValueError(
            f"El archivo no contiene registros: {archivo.name}"
        )

    return df


# ==================================================
# 3. CARGAR CATALOGO HISTORICO
# ==================================================

def cargar_historico():

    archivo = buscar_archivo(
        RUTA_HISTORICO,
        "datos-sismicos_Historico_*.xlsx"
    )

    df = leer_catalogo(archivo)

    return df, archivo


# ==================================================
# 4. CARGAR CATALOGO INSTRUMENTAL
# ==================================================

def cargar_instrumental():

    archivo = buscar_archivo(
        RUTA_INSTRUMENTAL,
        "datos-sismicos_Instrumental_*.xlsx"
    )

    df = leer_catalogo(archivo)

    return df, archivo


# ==================================================
# 5. MOSTRAR RESUMEN
# ==================================================

def mostrar_resumen(df, archivo, nombre):

    print("\n" + "=" * 60)
    print(nombre)
    print("=" * 60)

    print(f"Archivo: {archivo.name}")
    print(f"Registros: {len(df):,}")
    print(f"Columnas: {len(df.columns)}")

    print("\nCampos encontrados:")

    for columna in df.columns:
        print(f" - {columna}")

    print("\nPrimeros 5 registros:")
    print(df.head(5).to_string(index=False))


# ==================================================
# 6. PRUEBA DE INGESTA
# ==================================================

if __name__ == "__main__":

    print("RADAR SISMICO PERU")
    print("Ingesta de catalogos IGP")

    try:

        df_historico, archivo_historico = cargar_historico()

        mostrar_resumen(
            df_historico,
            archivo_historico,
            "CATALOGO HISTORICO"
        )

        df_instrumental, archivo_instrumental = cargar_instrumental()

        mostrar_resumen(
            df_instrumental,
            archivo_instrumental,
            "CATALOGO INSTRUMENTAL"
        )

        print("\n" + "=" * 60)
        print("RESUMEN DE INGESTA")
        print("=" * 60)

        print(f"Historico: {len(df_historico):,}")
        print(f"Instrumental: {len(df_instrumental):,}")

        total = len(df_historico) + len(df_instrumental)

        print(f"Total de registros: {total:,}")

        print("\nIngesta completada correctamente.")

    except Exception as error:

        print(f"\nERROR: {error}")
        raise SystemExit(1)
