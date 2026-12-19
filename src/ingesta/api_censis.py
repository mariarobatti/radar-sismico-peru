import json
import time
import requests
import pandas as pd

from datetime import datetime
from zoneinfo import ZoneInfo

from src.config import (
    NOMBRE_PROYECTO,
    URL_API_CENSIS,
    RUTA_API_CENSIS,
    TIEMPO_ESPERA_API,
    MAX_REINTENTOS,
    ZONA_HORARIA
)


# ==================================================
# 1. CONSULTAR REPORTE SISMICO
# ==================================================

def consultar_reporte(codigo):

    url = URL_API_CENSIS + codigo

    for intento in range(1, MAX_REINTENTOS + 1):

        try:

            respuesta = requests.get(
                url,
                timeout=TIEMPO_ESPERA_API
            )

            if respuesta.status_code == 404:
                return None

            respuesta.raise_for_status()

            datos = respuesta.json()

            if "error" in datos:
                print(f"Reporte no encontrado: {codigo}")
                return None

            return datos

        except (requests.RequestException, ValueError) as error:

            print(f"Intento {intento}: {error}")

            if intento == MAX_REINTENTOS:
                raise

            time.sleep(2)


# ==================================================
# 2. EXTRAER REPORTES
# ==================================================

def extraer_reportes(codigos):

    registros = []
    no_encontrados = []

    for codigo in codigos:

        print(f"Consultando reporte: {codigo}")

        datos = consultar_reporte(codigo)

        if datos is not None:
            registros.append(datos)

        else:
            no_encontrados.append(codigo)

        time.sleep(1)

    return registros, no_encontrados


# ==================================================
# 3. GUARDAR RESPUESTA ORIGINAL
# ==================================================

def guardar_json(registros):

    fecha = datetime.now(
        ZoneInfo(ZONA_HORARIA)
    ).strftime("%Y-%m-%d_%H%M%S")

    archivo = RUTA_API_CENSIS / f"reportes_censis_{fecha}.json"

    with open(archivo, "w", encoding="utf-8") as salida:

        json.dump(
            registros,
            salida,
            ensure_ascii=False,
            indent=4
        )

    return archivo


# ==================================================
# 4. CARGAR REPORTES CENSIS
# ==================================================

def cargar_censis(codigos):

    registros, no_encontrados = extraer_reportes(codigos)

    if not registros:
        raise ValueError("No se obtuvieron reportes.")

    archivo = guardar_json(registros)

    df = pd.json_normalize(registros)

    return df, archivo, no_encontrados



# ==================================================
# 5. LEER CODIGOS DEL WEB SCRAPING
# ==================================================

from src.config import RUTA_WEB_SCRAPING


def leer_codigos_web(anio):

    archivos = sorted(
        RUTA_WEB_SCRAPING.glob(
            f"reportes_web_{anio}_*.csv"
        )
    )

    if not archivos:
        raise FileNotFoundError(
            f"No existe archivo web del anio {anio}"
        )

    archivo = archivos[-1]

    df = pd.read_csv(
        archivo,
        sep=";",
        encoding="utf-8-sig",
        dtype={"codigo": str}
    )

    if df["codigo"].isna().any():
        raise ValueError("Existen codigos vacios.")

    if df["codigo"].duplicated().any():
        raise ValueError("Existen codigos duplicados.")

    codigos = df["codigo"].tolist()

    if not all(
        codigo.startswith(f"{anio}-")
        for codigo in codigos
    ):
        raise ValueError("Existen codigos de otro anio.")

    print(f"Archivo web: {archivo.name}")
    print(f"Codigos disponibles: {len(codigos)}")

    return codigos


# ==================================================
# 6. RECUPERAR REPORTES DESCARGADOS
# ==================================================

def leer_reportes_existentes(archivo):

    if archivo.exists():

        with open(archivo, "r", encoding="utf-8") as entrada:

            registros = json.load(entrada)

        return {
            registro["codigos"]: registro
            for registro in registros
        }

    return {}


# ==================================================
# 7. GUARDAR AVANCE
# ==================================================

def guardar_avance(registros, archivo):

    temporal = archivo.with_suffix(".tmp")

    with open(temporal, "w", encoding="utf-8") as salida:

        json.dump(
            list(registros.values()),
            salida,
            ensure_ascii=False,
            indent=4
        )

    temporal.replace(archivo)


# ==================================================
# 8. DESCARGA INCREMENTAL
# ==================================================

def cargar_censis_anual(anio, limite=None):

    codigos = leer_codigos_web(anio)

    archivo = (
        RUTA_API_CENSIS
        / f"reportes_censis_{anio}.json"
    )

    registros = leer_reportes_existentes(archivo)

    pendientes = [
        codigo
        for codigo in codigos
        if codigo not in registros
    ]

    print(f"Reportes existentes: {len(registros)}")
    print(f"Reportes pendientes: {len(pendientes)}")

    if limite is not None:
        pendientes = pendientes[:limite]

    descargados = 0
    no_encontrados = []

    try:

        for codigo in pendientes:

            print(f"Consultando: {codigo}")

            datos = consultar_reporte(codigo)

            if datos is None:

                no_encontrados.append(codigo)

            elif datos.get("codigos") == codigo:

                registros[codigo] = datos

                descargados += 1

                if descargados % 25 == 0:

                    guardar_avance(registros, archivo)

                    print("Avance guardado.")

            else:

                print(f"Respuesta incorrecta: {codigo}")
                no_encontrados.append(codigo)

            time.sleep(1)

    finally:

        if registros:
            guardar_avance(registros, archivo)

    total_pendientes = sum(
        codigo not in registros
        for codigo in codigos
    )

    print("\nRESUMEN DE DESCARGA")
    print(f"Anio: {anio}")
    print(f"Descargados en esta ejecucion: {descargados}")
    print(f"Total almacenados: {len(registros)}")
    print(f"Pendientes: {total_pendientes}")
    print(f"No encontrados: {len(no_encontrados)}")

    if no_encontrados:
        print(no_encontrados)

    return pd.DataFrame(list(registros.values())), archivo



# ==================================================
# 9. DESCARGAR REPORTES DE TODOS LOS ANIOS
# ==================================================

from src.config import ANIO_INICIO_REPORTES


def cargar_todos_censis():

    anio_actual = datetime.now(
        ZoneInfo(ZONA_HORARIA)
    ).year

    resumen = []

    for anio in range(
        ANIO_INICIO_REPORTES,
        anio_actual + 1
    ):

        print("\n" + "=" * 60)
        print(f"PROCESANDO ANIO: {anio}")
        print("=" * 60)

        df, archivo = cargar_censis_anual(anio)

        codigos = leer_codigos_web(anio)

        registros = leer_reportes_existentes(archivo)

        obtenidos = sum(
            codigo in registros
            for codigo in codigos
        )

        pendientes = len(codigos) - obtenidos

        estado = (
            "Completo"
            if pendientes == 0
            else "Pendiente"
        )

        resumen.append({
            "anio": anio,
            "esperados": len(codigos),
            "obtenidos": obtenidos,
            "pendientes": pendientes,
            "estado": estado
        })

    return pd.DataFrame(resumen)


# ==================================================
# 10. EJECUTAR DESCARGA COMPLETA
# ==================================================

if __name__ == "__main__":

    print("=" * 60)
    print(NOMBRE_PROYECTO)
    print("DESCARGA COMPLETA API CENSIS")
    print("=" * 60)

    try:

        resumen = cargar_todos_censis()

        print("\n" + "=" * 60)
        print("RESUMEN GENERAL DE DESCARGA")
        print("=" * 60)

        print(resumen.to_string(index=False))

        print(
            f"\nTotal esperados: "
            f"{resumen['esperados'].sum():,}"
        )

        print(
            f"Total obtenidos: "
            f"{resumen['obtenidos'].sum():,}"
        )

        print(
            f"Total pendientes: "
            f"{resumen['pendientes'].sum():,}"
        )

        if resumen["pendientes"].sum() == 0:

            print("\nDescarga completada correctamente.")

        else:

            print("\nProceso finalizado con reportes pendientes.")

    except KeyboardInterrupt:

        print("\nDescarga interrumpida por el usuario.")
        print("El avance guardado sera reutilizado.")

    except Exception as error:

        print(f"\nERROR: {error}")
        raise SystemExit(1)
