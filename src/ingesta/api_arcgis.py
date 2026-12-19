import json
import time
import requests
import pandas as pd

from datetime import datetime
from zoneinfo import ZoneInfo

from src.config import (
    NOMBRE_PROYECTO,
    URL_API_ARCGIS,
    RUTA_API_ARCGIS,
    TIEMPO_ESPERA_API,
    MAX_REINTENTOS,
    ZONA_HORARIA
)


# ==================================================
# 1. CONSULTAR API REST
# ==================================================

def consultar_api(parametros):

    for intento in range(1, MAX_REINTENTOS + 1):

        try:

            respuesta = requests.get(
                URL_API_ARCGIS,
                params=parametros,
                timeout=TIEMPO_ESPERA_API
            )

            respuesta.raise_for_status()

            datos = respuesta.json()

            if "error" in datos:
                raise ValueError(datos["error"])

            return datos

        except (requests.RequestException, ValueError) as error:

            print(f"Intento {intento}: {error}")

            if intento == MAX_REINTENTOS:
                raise

            time.sleep(2)


# ==================================================
# 2. CONSULTAR CANTIDAD DE REGISTROS
# ==================================================

def consultar_total():

    parametros = {
        "where": "1=1",
        "returnCountOnly": "true",
        "f": "json"
    }

    datos = consultar_api(parametros)

    return datos["count"]


# ==================================================
# 3. EXTRAER REGISTROS CON PAGINACION
# ==================================================

def extraer_sismos():

    registros = []
    paginas = []
    desplazamiento = 0
    cantidad_pagina = 500

    while True:

        parametros = {
            "where": "1=1",
            "outFields": "*",
            "returnGeometry": "false",
            "orderByFields": "objectid ASC",
            "resultOffset": desplazamiento,
            "resultRecordCount": cantidad_pagina,
            "f": "json"
        }

        datos = consultar_api(parametros)

        eventos = datos["features"]

        paginas.append(datos)

        if not eventos:
            break

        registros.extend(eventos)

        print(f"Registros obtenidos: {len(registros)}")

        if not datos.get("exceededTransferLimit", False):
            break

        desplazamiento += len(eventos)

    return registros, paginas


# ==================================================
# 4. GUARDAR RESPUESTA ORIGINAL
# ==================================================

def guardar_json(paginas):

    fecha = datetime.now(
        ZoneInfo(ZONA_HORARIA)
    ).strftime("%Y-%m-%d_%H%M%S")

    archivo = RUTA_API_ARCGIS / f"sismos_arcgis_{fecha}.json"

    with open(archivo, "w", encoding="utf-8") as salida:

        json.dump(
            paginas,
            salida,
            ensure_ascii=False,
            indent=4
        )

    return archivo


# ==================================================
# 5. CARGAR DATOS ARCGIS
# ==================================================

def cargar_arcgis():

    total_api = consultar_total()

    print(f"Total informado por API: {total_api}")

    registros, paginas = extraer_sismos()

    if len(registros) != total_api:
        print("ADVERTENCIA: Diferencia en cantidad de registros.")

    archivo = guardar_json(paginas)

    df = pd.json_normalize(
        registros,
        sep="_"
    )

    df.columns = df.columns.str.replace(
        "attributes_",
        "",
        regex=False
    )

    return df, archivo


# ==================================================
# 6. PRUEBA DE INGESTA
# ==================================================

if __name__ == "__main__":

    print("=" * 60)
    print(NOMBRE_PROYECTO)
    print("INGESTA API REST ARCGIS")
    print("=" * 60)

    try:

        df, archivo = cargar_arcgis()

        print("\nRESUMEN DE INGESTA")
        print(f"Archivo: {archivo.name}")
        print(f"Total de registros: {len(df):,}")
        print(f"Total de columnas: {len(df.columns)}")

        print("\nCampos encontrados:")

        for columna in df.columns:
            print(f" - {columna}")

        print("\nRegistros sin fecha de evento:")
        print(df["fechaevento"].isna().sum())

        print("\nPrimeros 5 registros:")
        print(df.head(5).to_string(index=False))

        print("\nIngesta completada correctamente.")

    except Exception as error:

        print(f"\nERROR: {error}")
        raise SystemExit(1)
