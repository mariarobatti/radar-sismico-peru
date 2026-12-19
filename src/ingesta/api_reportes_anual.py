"""Alternativa experimental a la extracción de la tabla web del IGP.

No reemplaza los detalles CENSIS. Conserva el formato de entrada del pipeline.
"""
import re
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from src.config import URL_API_REPORTES_ANUAL, RUTA_WEB_SCRAPING, ZONA_HORARIA


def convertir_reportes(registros, anio):
    if not isinstance(registros, list) or not registros:
        raise ValueError('Respuesta anual vacía o con estructura inesperada')
    filas = []
    for r in registros:
        codigo = str(r['codigo'])
        if not re.fullmatch(fr'{anio}-\d{{4}}', codigo):
            raise ValueError(f'Código inválido: {codigo}')
        magnitud = float(r['magnitud'])
        if not 0 <= magnitud <= 10:
            raise ValueError(f'Magnitud inválida: {codigo}')
        fecha = datetime.strptime(r['fecha_local'][:10] + ' ' + r['hora_local'][11:19], '%Y-%m-%d %H:%M:%S')
        if fecha.year != anio or not isinstance(r['referencia'], str) or not r['referencia'].strip():
            raise ValueError(f'Fecha o referencia inválida: {codigo}')
        filas.append(dict(codigo=codigo, referencia=r['referencia'].strip(),
                          semaforo='Verde' if magnitud < 4.5 else 'Amarillo' if magnitud < 6 else 'Rojo',
                          magnitud=magnitud, fecha_hora_local=fecha.strftime('%d/%m/%Y %H:%M:%S'),
                          url_reporte='https://ultimosismo.igp.gob.pe/evento/' + codigo))
    df = pd.DataFrame(filas)
    if df.codigo.duplicated().any():
        raise ValueError('Códigos duplicados en respuesta anual')
    return df.sort_values('codigo', ascending=False).reset_index(drop=True)


def comparar_con_web(nuevo, anterior):
    """Exige cobertura de códigos previos y concordancia de los campos comparables."""
    if anterior.codigo.duplicated().any() or not set(anterior.codigo).issubset(nuevo.codigo):
        raise ValueError('La API no cubre todos los códigos de la tabla previa')
    m = anterior.merge(nuevo, on='codigo', suffixes=('_web', '_api'), validate='one_to_one')
    for c in ('referencia', 'fecha_hora_local', 'semaforo', 'url_reporte'):
        if not m[f'{c}_web'].astype(str).str.strip().eq(m[f'{c}_api'].astype(str).str.strip()).all():
            raise ValueError(f'Diferencias de {c} respecto de la tabla previa')
    if not pd.to_numeric(m.magnitud_web).eq(pd.to_numeric(m.magnitud_api)).all():
        raise ValueError('Diferencias de magnitud respecto de la tabla previa')
    return len(m)


def descargar_anual(anio):
    with requests.Session() as sesion:
        sesion.mount('https://', HTTPAdapter(max_retries=Retry(total=2, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])))
        respuesta = sesion.get(URL_API_REPORTES_ANUAL.format(year=anio), timeout=30)
        respuesta.raise_for_status()
        registros = respuesta.json()
    df = convertir_reportes(registros, anio)
    # No activar sin una tabla previa con la que contrastar el año solicitado.
    previos = sorted(RUTA_WEB_SCRAPING.glob(f'reportes_web_{anio}_*.csv'))
    if not previos:
        raise ValueError('No existe tabla previa para validar este año; utiliza Selenium primero')
    anterior = pd.read_csv(previos[-1], sep=';', encoding='utf-8-sig', dtype={'codigo': str})
    coincidencias = comparar_con_web(df, anterior)
    sello = datetime.now(ZoneInfo(ZONA_HORARIA)).strftime('%Y-%m-%d_%H%M%S_%f')
    archivo = RUTA_WEB_SCRAPING / f'reportes_web_{anio}_{sello}_ajaxb.csv'
    temporal = archivo.with_suffix('.tmp')
    ruta_original = archivo.with_suffix('.json')
    ruta_original.write_text(json.dumps(registros, ensure_ascii=False), encoding='utf-8')
    df['metodo_extraccion'] = 'API anual ajaxb'
    df.to_csv(temporal, sep=';', encoding='utf-8-sig', index=False)
    temporal.replace(archivo)
    print(f'API anual: {len(df)} registros; {coincidencias} códigos previos contrastados')
    return df, archivo
