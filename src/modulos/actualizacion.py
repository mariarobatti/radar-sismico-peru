import json
import os
import subprocess
import sys
from pathlib import Path

import streamlit as st
import pandas as pd
from src.config import RUTA_PROCESADOS


def ejecutar(remoto=False, metodo="selenium"):
    comando = [sys.executable, '-m', 'src.pipeline']
    if remoto:
        comando.append('--actualizar')
    raiz = Path(__file__).resolve().parents[2]
    with st.spinner('Procesando datos...'):
        resultado = subprocess.run(comando, cwd=raiz, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace',
                                   env={**os.environ, 'PYTHONIOENCODING': 'utf-8',
                                        'RADAR_MODO_REPORTES': metodo})
    st.session_state['radar_resultado'] = (resultado.returncode, resultado.stdout)
    if resultado.returncode == 0:
        st.cache_data.clear()
        st.rerun()

def mostrar(fuentes):
    st.title('Actualización de datos')
    archivo = RUTA_PROCESADOS / 'ultima_ejecucion.json'
    meta = {}
    if archivo.exists():
        try:
            meta = json.loads(archivo.read_text(encoding='utf-8'))
            st.caption(f"Último procesamiento: {pd.Timestamp(meta['ejecucion']):%d-%m-%Y %H:%M:%S} | Modo: {meta['modo']}")
        except (OSError, ValueError, KeyError):
            st.warning('No se pudo leer el control de ejecución.')
    ultimo = fuentes['reportes']['fecha_hora_local'].max()
    st.caption(f'Último reporte disponible: {ultimo:%d-%m-%Y %H:%M:%S}')
    st.caption('Actualiza eventos y reportes recientes desde ArcGIS, la lista anual IGP y CENSIS. Los catálogos Excel se incorporan manualmente.')
    remoto = True
    confirmado = True
    metodo = 'selenium'
    if remoto:
        control,confirmar,accion=st.columns([2,2,1.2],vertical_alignment='bottom')
        opcion = control.selectbox('Método para obtener la lista anual de reportes', ['Web Scraping (Selenium)', 'API anual ajaxb (experimental)'])
        metodo = 'ajaxb' if opcion.startswith('API') else 'selenium'
        if metodo == 'ajaxb':
            st.warning('Método experimental: se exige concordancia con la lista anual anterior. Si falla, utiliza Selenium. No necesita Chrome.')
        else:
            st.caption('Selenium intenta localizar ChromeDriver automáticamente; admite una ruta alternativa configurable.')
        st.caption('La actualización consulta al IGP; no es monitoreo en tiempo real.')
        confirmado = confirmar.checkbox('Confirmo que deseo consultar las fuentes del IGP')
    if accion.button('Actualizar datos',type='primary',disabled=not confirmado,width='content'):
        ejecutar(remoto,metodo)
    with st.expander('Comando de ejecución'):
        prefijo = '$env:RADAR_MODO_REPORTES = "' + metodo + '"\n' if remoto else ''
        st.code(prefijo + 'python -m src.pipeline' + (' --actualizar' if remoto else ''), language='powershell')
    if meta.get('tiempos'):
        st.subheader('Resultado del último procesamiento exitoso')
        ant=meta.get('anterior',{}); act=meta.get('actual',{})
        a,b,c=st.columns(3); anterior=ant.get('arcgis'); actual=act.get('arcgis')
        a.metric('ArcGIS anterior',anterior if anterior is not None else '—'); b.metric('ArcGIS actual',actual if actual is not None else '—'); c.metric('Variación',f'{actual-anterior:+,}' if anterior is not None and actual is not None else '—')
        with st.expander('Conteos por fuente'):
            st.dataframe(pd.DataFrame([{'Fuente':n,'Anterior':ant.get(n),'Actual':v,'Variación':v-ant[n] if n in ant else None} for n,v in act.items()]),hide_index=True)
        st.subheader('Rendimiento del proceso')
        with st.expander('Tiempos por etapa'):
            maximo=max(meta['tiempos'].values()) or 1
            for nombre, segundos in meta['tiempos'].items():
                st.progress(min(1.0,segundos/maximo),text=f'{nombre} · {segundos:.2f} s')
            st.caption('Barras relativas a la etapa más lenta.')
        total=meta['segundos_total']; st.metric('Tiempo total',f'{int(total//60)} min {total%60:.1f} s')
    else:
        st.info('Ejecuta el procesamiento para generar el comparativo y los tiempos reales.')
    if 'radar_resultado' in st.session_state:
        codigo, salida = st.session_state['radar_resultado']
        if codigo == 0:
            st.success('Procesamiento completado correctamente.')
        else:
            st.error(f'El pipeline terminó con código {codigo}. Revisa el registro de ejecución.')
        with st.expander('Detalle de ejecución', expanded=codigo != 0):
            st.code(salida[-20000:], language='text')
    with st.expander('Mantenimiento: reconstruir archivos locales'):
        st.caption('No descarga información nueva; sirve para recuperar o reproducir el procesamiento.')
        if st.button('Reconstruir archivos'): ejecutar(False)
    if st.button('Recargar archivos locales'):
        st.cache_data.clear()
        st.rerun()
    st.caption('No ejecutes los scripts de transformación por separado mientras el pipeline está activo.')
