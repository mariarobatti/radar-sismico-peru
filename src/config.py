from pathlib import Path
import os

# ==================================================
# 1. IDENTIDAD DEL PROYECTO
# ==================================================

NOMBRE_PROYECTO = "Radar Sísmico Perú"
VERSION = "8.3.0"
ZONA_HORARIA = "America/Lima"

# ==================================================
# 2. RUTAS PRINCIPALES
# ==================================================

RUTA_PROYECTO = Path(__file__).resolve().parent.parent

RUTA_DATOS = RUTA_PROYECTO / "datos"
RUTA_SRC = RUTA_PROYECTO / "src"
RUTA_DOCUMENTACION = RUTA_PROYECTO / "documentacion"

# ==================================================
# 3. DATOS ORIGINALES
# ==================================================

RUTA_ORIGINALES = RUTA_DATOS / "originales"

# Catalogos
RUTA_CATALOGOS = RUTA_ORIGINALES / "catalogos"
RUTA_HISTORICO = RUTA_CATALOGOS / "historico"
RUTA_INSTRUMENTAL = RUTA_CATALOGOS / "instrumental"

# Monitoreo
RUTA_MONITOREO = RUTA_ORIGINALES / "monitoreo"
RUTA_API_ARCGIS = RUTA_MONITOREO / "api_arcgis"

# Reportes
RUTA_REPORTES = RUTA_ORIGINALES / "reportes"
RUTA_API_CENSIS = RUTA_REPORTES / "api_censis"
RUTA_WEB_SCRAPING = RUTA_REPORTES / "web_scraping"

# ==================================================
# 4. DATOS PROCESADOS Y CONTROLES
# ==================================================

RUTA_PROCESADOS = RUTA_DATOS / "procesados"
RUTA_RECHAZADOS = RUTA_DATOS / "rechazados"
RUTA_LOGS = RUTA_DATOS / "logs"

# ==================================================
# 5. FUENTES OFICIALES IGP
# ==================================================

URL_REPOSITORIO = (
    "https://ultimosismo.igp.gob.pe"
    "/repositorio/datos-sismicos"
)

URL_API_ARCGIS = (
    "https://ide.igp.gob.pe/arcgis/rest/services/"
    "monitoreocensis/Sismicidad/MapServer/0/query"
)

URL_API_CENSIS = (
    "https://ultimosismo.igp.gob.pe"
    "/api/ultimo-sismo/sismo/"
)

URL_WEB_REPORTES = (
    "https://ultimosismo.igp.gob.pe"
    "/productos/reportes-sismicos"
)

# ==================================================
# 6. PARAMETROS DE INGESTA
# ==================================================

ANIO_INICIO_HISTORICO = 1471
ANIO_FIN_HISTORICO = 1959
ANIO_INICIO_INSTRUMENTAL = 1960
ANIO_INICIO_REPORTES = 2020

TIEMPO_ESPERA_API = 30
TIEMPO_ESPERA_SELENIUM = 30
REGISTROS_POR_PAGINA = 100
MAX_REINTENTOS = 3

# Ruta opcional; Selenium Manager es la primera opción si no se configura.
RUTA_CHROMEDRIVER = os.getenv("RADAR_CHROMEDRIVER", "").strip()
MODO_REPORTES = os.getenv("RADAR_MODO_REPORTES", "selenium").lower()
URL_API_REPORTES_ANUAL = "https://ultimosismo.igp.gob.pe/api/ultimo-sismo/ajaxb/{year}"

# ==================================================
# 7. ARCHIVOS PROCESADOS
# ==================================================

ARCHIVO_INSTRUMENTAL = (
    RUTA_PROCESADOS / "sismos_instrumentales.parquet"
)

ARCHIVO_HISTORICO = (
    RUTA_PROCESADOS / "sismos_historicos.parquet"
)

ARCHIVO_REPORTES = (
    RUTA_PROCESADOS / "reportes_sismicos.parquet"
)

ARCHIVO_CONTROL_CALIDAD = (
    RUTA_PROCESADOS / "control_calidad.parquet"
)

ARCHIVO_CONTROL_INGESTA = (
    RUTA_PROCESADOS / "control_ingesta.parquet"
)

# ==================================================
# 8. VERIFICACION DE LA CONFIGURACION
# ==================================================

if __name__ == "__main__":

    print("=" * 60)
    print(NOMBRE_PROYECTO)
    print("=" * 60)

    print(f"Version: {VERSION}")
    print(f"Ruta del proyecto: {RUTA_PROYECTO}")
    print(f"Zona horaria: {ZONA_HORARIA}")

    print("\nVerificacion de carpetas:")

    carpetas = {
        "Historico": RUTA_HISTORICO,
        "Instrumental": RUTA_INSTRUMENTAL,
        "API ArcGIS": RUTA_API_ARCGIS,
        "API CENSIS": RUTA_API_CENSIS,
        "Web Scraping": RUTA_WEB_SCRAPING,
        "Procesados": RUTA_PROCESADOS,
        "Rechazados": RUTA_RECHAZADOS,
        "Logs": RUTA_LOGS
    }

    for nombre, ruta in carpetas.items():
        estado = "OK" if ruta.is_dir() else "NO EXISTE"
        print(f"{nombre}: {estado}")

    print("\nVerificacion de ChromeDriver:")
    print(f"Ruta: {RUTA_CHROMEDRIVER}")
    estado = "Automático" if not RUTA_CHROMEDRIVER else ("OK" if Path(RUTA_CHROMEDRIVER).is_file() else "NO EXISTE")
    print(f"ChromeDriver: {estado}")

    print("\nFin de la verificacion.")
