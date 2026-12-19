import re
import time
import pandas as pd

from datetime import datetime
from pathlib import Path
import logging
from zoneinfo import ZoneInfo

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

from src.config import (
    NOMBRE_PROYECTO,
    URL_WEB_REPORTES,
    RUTA_WEB_SCRAPING,
    TIEMPO_ESPERA_SELENIUM,
    REGISTROS_POR_PAGINA,
    ANIO_INICIO_REPORTES,
    ZONA_HORARIA,
    RUTA_CHROMEDRIVER,
)


# ==================================================
# 1. SELECTORES HTML
# ==================================================

SELECTOR_ANIO = 'select[aria-label="Filtrar reportes por año"]'

SELECTOR_CANTIDAD = 'select[name="datatable-page-size"]'

SELECTOR_FILAS = "table tbody tr"

SELECTOR_SIGUIENTE = (
    'button[aria-label^="Ir a la página siguiente"]'
)


# ==================================================
# 2. INICIAR NAVEGADOR
# ==================================================

def iniciar_navegador():

    opciones = webdriver.ChromeOptions()
    opciones.add_argument("--headless=new")
    opciones.add_argument("--window-size=1600,1000")

    if RUTA_CHROMEDRIVER:
        ruta = Path(RUTA_CHROMEDRIVER).expanduser()
        if not ruta.is_file():
            raise FileNotFoundError(f"RADAR_CHROMEDRIVER no existe: {ruta}")
        return webdriver.Chrome(service=Service(str(ruta)), options=opciones)

    try:
        return webdriver.Chrome(options=opciones)
    except Exception as error:
        # Alternativa para equipos donde Selenium Manager está bloqueado.
        cache = Path.home() / ".cache" / "selenium" / "chromedriver"
        candidatos = sorted(
            (p for p in cache.rglob("chromedriver*")
             if p.is_file() and p.name in {"chromedriver", "chromedriver.exe"}),
            key=lambda p: p.stat().st_mtime, reverse=True,
        )
        for ruta in candidatos:
            try:
                logging.info("Probando ChromeDriver de caché: %s", ruta)
                return webdriver.Chrome(service=Service(str(ruta)), options=opciones)
            except Exception:
                continue
        raise RuntimeError(
            "No se pudo iniciar Chrome. Configura RADAR_CHROMEDRIVER "
            "con un controlador compatible o prueba el modo ajaxb."
        ) from error


# ==================================================
# 3. EXTRAER REGISTROS DE LA TABLA
# ==================================================

def extraer_tabla(navegador):

    registros = []

    filas = navegador.find_elements(
        By.CSS_SELECTOR,
        SELECTOR_FILAS
    )

    for fila in filas:

        celdas = fila.find_elements(By.TAG_NAME, "td")

        if len(celdas) < 6:
            continue

        coincidencia = re.search(
            r"\d{4}-\d{4}",
            celdas[1].text
        )

        if not coincidencia:
            continue

        codigo = coincidencia.group()

        registro = {
            "codigo": codigo,
            "referencia": celdas[2].text.strip(),
            "semaforo": celdas[3].text.strip(),
            "magnitud": celdas[4].text.strip(),
            "fecha_hora_local": celdas[5].text.strip(),
            "url_reporte": (
                "https://ultimosismo.igp.gob.pe/evento/"
                + codigo
            )
        }

        registros.append(registro)

    return registros


# ==================================================
# 4. SELECCIONAR ANIO
# ==================================================

def seleccionar_anio(navegador, espera, anio):

    selector = espera.until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, SELECTOR_ANIO)
        )
    )

    Select(selector).select_by_visible_text(str(anio))

    def verificar_anio(driver):

        registros = extraer_tabla(driver)

        return registros and all(
            r["codigo"].startswith(f"{anio}-")
            for r in registros
        )

    espera.until(verificar_anio)

    print(f"Anio seleccionado: {anio}")


# ==================================================
# 5. OBTENER TOTAL DE REPORTES
# ==================================================

def obtener_total(navegador):

    elementos = navegador.find_elements(
        By.CSS_SELECTOR,
        '[role="status"]'
    )

    for elemento in elementos:

        coincidencia = re.search(
            r"([\d.,]+)\s+reportes?\s+encontrados?",
            elemento.text,
            re.IGNORECASE
        )

        if coincidencia:

            cantidad = coincidencia.group(1)
            cantidad = cantidad.replace(".", "")
            cantidad = cantidad.replace(",", "")

            return int(cantidad)

    return None


# ==================================================
# 6. CONFIGURAR FILAS POR PAGINA
# ==================================================

def seleccionar_cantidad(espera, total):

    selector = espera.until(
        EC.element_to_be_clickable(
            (By.CSS_SELECTOR, SELECTOR_CANTIDAD)
        )
    )

    Select(selector).select_by_value(
        str(REGISTROS_POR_PAGINA)
    )

    cantidad_esperada = min(
        total,
        REGISTROS_POR_PAGINA
    )

    espera.until(
        lambda driver: len(extraer_tabla(driver))
        == cantidad_esperada
    )

    print(f"Filas por pagina: {REGISTROS_POR_PAGINA}")


# ==================================================
# 7. RECORRER TODAS LAS PAGINAS
# ==================================================

def recorrer_paginas(navegador, espera, anio, total):

    registros = []
    codigos_vistos = set()
    pagina = 1

    while True:

        datos_pagina = extraer_tabla(navegador)

        cantidad_esperada = min(
            REGISTROS_POR_PAGINA,
            total - len(registros)
        )

        if len(datos_pagina) != cantidad_esperada:
            raise ValueError(
                f"Cantidad incorrecta en pagina {pagina}"
            )

        for registro in datos_pagina:

            codigo = registro["codigo"]

            if not codigo.startswith(f"{anio}-"):
                raise ValueError(
                    f"Reporte de otro anio: {codigo}"
                )

            if codigo in codigos_vistos:
                raise ValueError(
                    f"Codigo duplicado: {codigo}"
                )

            codigos_vistos.add(codigo)
            registros.append(registro)

        print(
            f"Pagina {pagina}: "
            f"{len(datos_pagina)} registros | "
            f"Acumulado: {len(registros)}"
        )

        boton = navegador.find_element(
            By.CSS_SELECTOR,
            SELECTOR_SIGUIENTE
        )

        if not boton.is_enabled():
            break

        if len(registros) >= total:
            raise ValueError(
                "Existen mas paginas de las esperadas."
            )

        codigo_anterior = datos_pagina[0]["codigo"]

        boton.click()

        cantidad_siguiente = min(
            REGISTROS_POR_PAGINA,
            total - len(registros)
        )

        def verificar_pagina(driver):

            nuevos = extraer_tabla(driver)

            return (
                len(nuevos) == cantidad_siguiente
                and nuevos[0]["codigo"] != codigo_anterior
            )

        espera.until(verificar_pagina)

        pagina += 1

        time.sleep(1)

    return registros


# ==================================================
# 8. GUARDAR ARCHIVO CSV
# ==================================================

def guardar_csv(df, anio):

    fecha = datetime.now(
        ZoneInfo(ZONA_HORARIA)
    ).strftime("%Y-%m-%d_%H%M%S")

    archivo = (
        RUTA_WEB_SCRAPING
        / f"reportes_web_{anio}_{fecha}.csv"
    )

    df.to_csv(
        archivo,
        index=False,
        encoding="utf-8-sig",
        sep=";"
    )

    return archivo


# ==================================================
# 9. CARGAR REPORTES DE UN ANIO
# ==================================================

def cargar_reportes_web(anio):

    navegador = iniciar_navegador()

    try:

        navegador.get(URL_WEB_REPORTES)

        espera = WebDriverWait(
            navegador,
            TIEMPO_ESPERA_SELENIUM
        )

        espera.until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, SELECTOR_FILAS)
            )
        )

        seleccionar_anio(navegador, espera, anio)

        total = espera.until(obtener_total)

        print(f"Reportes informados por IGP: {total}")

        seleccionar_cantidad(espera, total)

        registros = recorrer_paginas(
            navegador,
            espera,
            anio,
            total
        )

        df = pd.DataFrame(registros)

        if len(df) != total:
            raise ValueError(
                "La cantidad extraida no coincide "
                "con el total informado por el IGP."
            )

        archivo = guardar_csv(df, anio)

        return df, archivo

    finally:

        navegador.quit()



# ==================================================
# 10. BUSCAR ARCHIVO EXISTENTE
# ==================================================

def buscar_archivo_anual(anio):

    archivos = sorted(
        RUTA_WEB_SCRAPING.glob(
            f"reportes_web_{anio}_*.csv"
        )
    )

    if archivos:
        return archivos[-1]

    return None


# ==================================================
# 11. CARGAR TODOS LOS ANIOS
# ==================================================

def cargar_todos_reportes():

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

        archivo_existente = buscar_archivo_anual(anio)

        if anio < anio_actual and archivo_existente:

            df = pd.read_csv(
                archivo_existente,
                sep=";",
                encoding="utf-8-sig",
                dtype={"codigo": str}
            )

            archivo = archivo_existente
            estado = "Archivo existente"

            print(f"Reutilizando: {archivo.name}")

        else:

            df, archivo = cargar_reportes_web(anio)

            estado = "Descargado"

        resumen.append({
            "anio": anio,
            "registros": len(df),
            "duplicados": df["codigo"].duplicated().sum(),
            "estado": estado,
            "archivo": archivo.name
        })

    return pd.DataFrame(resumen)


# ==================================================
# 12. EJECUTAR INGESTA
# ==================================================

if __name__ == "__main__":

    print("=" * 60)
    print(NOMBRE_PROYECTO)
    print("WEB SCRAPING DE REPORTES SISMICOS")
    print("=" * 60)

    try:

        resumen = cargar_todos_reportes()

        print("\n" + "=" * 60)
        print("RESUMEN GENERAL DE INGESTA")
        print("=" * 60)

        print(
            resumen[
                [
                    "anio",
                    "registros",
                    "duplicados",
                    "estado"
                ]
            ].to_string(index=False)
        )

        print(
            f"\nTotal de reportes: "
            f"{resumen['registros'].sum():,}"
        )

        print(
            f"Total de duplicados por anio: "
            f"{resumen['duplicados'].sum()}"
        )

        print("\nIngesta completada correctamente.")

    except Exception as error:

        print(f"\nERROR: {error}")
        raise SystemExit(1)
