import argparse
import json
import logging
import shutil
import tempfile
from time import perf_counter
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
from src.config import (
    NOMBRE_PROYECTO, ZONA_HORARIA, RUTA_LOGS, RUTA_API_ARCGIS,
    RUTA_API_CENSIS, RUTA_WEB_SCRAPING, ANIO_INICIO_REPORTES,
    RUTA_PROCESADOS, RUTA_DOCUMENTACION, RUTA_RECHAZADOS,
    ARCHIVO_HISTORICO, ARCHIVO_INSTRUMENTAL, ARCHIVO_REPORTES,
    ARCHIVO_CONTROL_CALIDAD,
)
from src.ingesta.repositorio import cargar_historico, cargar_instrumental


def configurar_logs():
    RUTA_LOGS.mkdir(parents=True, exist_ok=True)
    fecha = datetime.now(ZoneInfo(ZONA_HORARIA)).strftime('%Y-%m-%d_%H%M%S_%f')
    archivo = RUTA_LOGS / f'pipeline_{fecha}.log'
    logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s',
                        handlers=[logging.FileHandler(archivo, encoding='utf-8'), logging.StreamHandler()], force=True)
    return archivo


@contextmanager
def bloqueo_pipeline():
    # El sistema operativo libera el bloqueo si termina el proceso.
    import os
    RUTA_LOGS.mkdir(parents=True, exist_ok=True)
    with open(RUTA_LOGS / 'pipeline.lock', 'a+b') as f:
        if f.tell() == 0:
            f.write(b'0'); f.flush()
        f.seek(0)
        if os.name == 'nt':
            import msvcrt
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as e:
                raise RuntimeError('Ya existe un pipeline en ejecución.') from e
        else:
            import fcntl
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as e:
                raise RuntimeError('Ya existe un pipeline en ejecución.') from e
        try:
            yield
        finally:
            f.seek(0)
            if os.name == 'nt':
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(f, fcntl.LOCK_UN)


def buscar_ultimo_archivo(ruta, patron):
    archivos = sorted(ruta.glob(patron))
    if not archivos:
        raise FileNotFoundError(f'No se encontraron archivos: {ruta / patron}')
    return archivos[-1]


def leer_arcgis_local():
    archivo = buscar_ultimo_archivo(RUTA_API_ARCGIS, 'sismos_arcgis_*.json')
    with archivo.open(encoding='utf-8') as f:
        paginas = json.load(f)
    registros = [r for pagina in paginas for r in pagina['features']]
    df = pd.json_normalize(registros, sep='_')
    df.columns = df.columns.str.replace('attributes_', '', regex=False)
    return df, archivo


def anios_locales():
    import re
    anios = sorted({int(m.group(1)) for p in RUTA_WEB_SCRAPING.glob('reportes_web_*.csv')
                    if (m := re.fullmatch(r'reportes_web_(\d{4})_.*\.csv', p.name))})
    if not anios or anios != list(range(ANIO_INICIO_REPORTES, max(anios)+1)):
        raise ValueError('Faltan archivos anuales de Web Scraping.')
    return anios


def leer_web_local():
    tablas = []
    for anio in anios_locales():
        archivo = buscar_ultimo_archivo(RUTA_WEB_SCRAPING, f'reportes_web_{anio}_*.csv')
        tablas.append(pd.read_csv(archivo, sep=';', encoding='utf-8-sig', dtype={'codigo': str}))
    return pd.concat(tablas, ignore_index=True)


def leer_censis_local():
    registros = []
    for anio in anios_locales():
        archivo = RUTA_API_CENSIS / f'reportes_censis_{anio}.json'
        with archivo.open(encoding='utf-8') as f:
            registros.extend(json.load(f))
    return pd.json_normalize(registros)


def actualizar_fuentes(tiempos=None):
    tiempos = {} if tiempos is None else tiempos
    from src.ingesta.api_arcgis import cargar_arcgis
    from src.config import MODO_REPORTES
    from src.ingesta.api_censis import cargar_todos_censis
    logging.info('Actualizando ArcGIS')
    t = perf_counter()
    cargar_arcgis()
    tiempos["ArcGIS"] = perf_counter()-t
    logging.info('Actualizando reportes web')
    t = perf_counter()
    if MODO_REPORTES == 'ajaxb':
        from src.ingesta.api_reportes_anual import descargar_anual
        descargar_anual(datetime.now(ZoneInfo(ZONA_HORARIA)).year)
        tiempos["API anual ajaxb"] = perf_counter() - t
    elif MODO_REPORTES == 'selenium':
        from src.ingesta.web_scraping import cargar_todos_reportes
        cargar_todos_reportes()
        tiempos["Web Scraping"] = perf_counter() - t
    else:
        raise ValueError('RADAR_MODO_REPORTES debe ser selenium o ajaxb')
    logging.info('Actualizando CENSIS')
    t = perf_counter()
    resumen = cargar_todos_censis()
    tiempos["CENSIS"] = perf_counter()-t
    if resumen['pendientes'].sum() > 0:
        raise RuntimeError('CENSIS tiene reportes pendientes; se conservan los Parquet anteriores.')


def ejecutar_ingesta(actualizar=False):
    if actualizar:
        actualizar_fuentes()
    historico, _ = cargar_historico()
    instrumental, _ = cargar_instrumental()
    arcgis, _ = leer_arcgis_local()
    return {'historico': historico, 'instrumental': instrumental, 'arcgis': arcgis,
            'web_scraping': leer_web_local(), 'censis': leer_censis_local()}


def mostrar_resumen(fuentes):
    resumen = pd.DataFrame([{'fuente': n, 'registros': len(d), 'columnas': len(d.columns)} for n,d in fuentes.items()])
    print(resumen.to_string(index=False))
    web = set(fuentes['web_scraping']['codigo'].dropna())
    censis = set(fuentes['censis']['codigos'].dropna())
    print(f'Pendientes CENSIS: {len(web-censis)} | Adicionales CENSIS: {len(censis-web)}')
    return resumen


@contextmanager
def proteger_salidas():
    # Respaldo temporal de las salidas, sin copiar los originales.
    rutas = [ARCHIVO_HISTORICO, ARCHIVO_INSTRUMENTAL, ARCHIVO_REPORTES, ARCHIVO_CONTROL_CALIDAD,
             RUTA_PROCESADOS / 'control_integracion.parquet', RUTA_PROCESADOS / 'pendientes_integracion.parquet',
             RUTA_DOCUMENTACION / 'diagnostico_v6.xlsx', RUTA_DOCUMENTACION / 'control_calidad.xlsx', RUTA_DOCUMENTACION / 'control_integracion.xlsx',
             RUTA_PROCESADOS / 'ultima_ejecucion.json']
    rutas += [RUTA_RECHAZADOS / f'rechazados_{n}.csv' for n in ('historico','instrumental','arcgis','web_scraping','censis')]
    rutas += [RUTA_PROCESADOS / n for n in ("sismos_enriquecidos.parquet","historico_geografico.parquet","reportes_geograficos.parquet","distritos_inei.parquet","departamentos_inei.parquet","departamentos.geojson","diagnostico_avanzado.parquet","resumen_atipicos.parquet","detalle_atipicos.parquet","revision_candidatos.parquet","control_memoria.parquet","sismos_optimizados.parquet","control_avanzado.json")]
    rutas += [RUTA_DOCUMENTACION / n for n in ("observaciones_inei.csv","control_enriquecimiento.json")]
    rutas = list(dict.fromkeys(rutas))
    with tempfile.TemporaryDirectory(prefix='radar_respaldo_') as tmp:
        from pathlib import Path
        respaldos = {}
        for i, ruta in enumerate(rutas):
            if ruta.exists():
                copia = Path(tmp) / str(i)
                shutil.copy2(ruta, copia)
                respaldos[ruta] = copia
        try:
            yield
        except BaseException:
            for ruta in rutas:
                if ruta in respaldos:
                    shutil.copy2(respaldos[ruta], ruta)
                elif ruta.exists():
                    ruta.unlink()
            logging.warning('Se restauraron las salidas anteriores.')
            raise


def ejecutar_pipeline(actualizar=False):
    # Importaciones locales para evitar dependencias circulares.
    from src.transformacion.limpieza import limpiar_fuentes
    from src.transformacion.validacion import (validar_fuentes, guardar_rechazados,
                                               guardar_control_calidad, mostrar_control_calidad)
    from src.transformacion.integracion import integrar_fuentes, guardar_resultados, mostrar_resumen_integracion
    with bloqueo_pipeline():
        inicio = perf_counter(); tiempos = {}
        anterior = {}
        if ARCHIVO_CONTROL_CALIDAD.exists():
            previo = pd.read_parquet(ARCHIVO_CONTROL_CALIDAD)
            anterior = {str(r.fuente):int(r.registros_procesados) for r in previo.itertuples()}
        logging.info('1. Ingesta')
        if actualizar:
            actualizar_fuentes(tiempos)
        t = perf_counter()
        originales = ejecutar_ingesta(False)
        tiempos['Lectura local'] = perf_counter()-t
        actual = {n:len(d) for n,d in originales.items()}
        mostrar_resumen(originales)
        logging.info('2. Limpieza')
        t = perf_counter()
        limpias = limpiar_fuentes(originales)
        tiempos["Limpieza"] = perf_counter()-t
        logging.info('3. Validación')
        t = perf_counter()
        validas, rechazadas, calidad = validar_fuentes(limpias)
        tiempos["Validación"] = perf_counter()-t
        for nombre, df in validas.items():
            if df.empty:
                raise ValueError(f'Fuente sin registros aceptados: {nombre}')
        if set(validas['web_scraping']['codigo']) - set(validas['censis']['codigo']):
            raise ValueError('Hay códigos web sin detalle CENSIS aceptado.')
        mostrar_control_calidad(calidad)
        logging.info('4. Integración')
        t = perf_counter()
        resultados = integrar_fuentes(validas)
        tiempos["Integración"] = perf_counter()-t
        mostrar_resumen_integracion(resultados)
        logging.info('5. Almacenamiento')
        with proteger_salidas():
            t = perf_counter()
            from src.transformacion.evidencias import guardar_evidencias
            guardar_evidencias(originales, limpias, validas, rechazadas)
            guardar_rechazados(rechazadas)
            guardar_control_calidad(calidad)
            guardar_resultados(resultados)
            tiempos['Almacenamiento'] = perf_counter()-t
            from src.transformacion.enriquecimiento import ejecutar as enriquecer
            from src.transformacion.calidad_avanzada import ejecutar as calidad_avanzada
            logging.info('6. Enriquecimiento territorial')
            t = perf_counter(); enriquecer(); tiempos['Enriquecimiento'] = perf_counter()-t
            logging.info('7. Calidad avanzada y optimización')
            t = perf_counter(); calidad_avanzada(); tiempos['Calidad avanzada'] = perf_counter()-t
            metadata = {'ejecucion': datetime.now(ZoneInfo(ZONA_HORARIA)).isoformat(),
                        'modo': 'Actualización' if actualizar else 'Local',
                        'ultimo_reporte_local': str(resultados['reportes']['fecha_hora_local'].max()),
                        'reportes': len(resultados['reportes']), 'instrumental': len(resultados['instrumental']),
                        'historico': len(resultados['historico']), 'pendientes': len(resultados['pendientes'])}
            metadata.update({'anterior':anterior,'actual':actual,'tiempos':tiempos,'segundos_total':perf_counter()-inicio})
            (RUTA_PROCESADOS / 'ultima_ejecucion.json').write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding='utf-8')
        logging.info('Pipeline completado correctamente')
        return metadata


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=NOMBRE_PROYECTO)
    parser.add_argument('--actualizar', action='store_true', help='Consultar IGP antes de procesar')
    args = parser.parse_args()
    log = configurar_logs()
    try:
        print(f'{NOMBRE_PROYECTO} | Modo: {"ACTUALIZACION" if args.actualizar else "LOCAL"}', flush=True)
        ejecutar_pipeline(args.actualizar)
        print(f'Archivo log: {log.name}')
    except KeyboardInterrupt:
        logging.warning('Ejecución interrumpida')
        raise SystemExit(130)
    except Exception:
        logging.exception('Error durante el pipeline')
        raise SystemExit(1)
