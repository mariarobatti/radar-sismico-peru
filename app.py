import streamlit as st
from src.config import RUTA_PROYECTO, VERSION
from src.modulos import inicio,mapa,estadisticas,territorial,historico,calidad,actualizacion
from src.modulos.utilidades import cargar_datos,filtros_instrumental,grafico
import plotly.express as px
st.set_page_config(page_title='Radar Sísmico Perú',page_icon='🌎',layout='wide')
st.html(RUTA_PROYECTO / 'assets' / 'estilos.css')

try: datos=cargar_datos()
except Exception as e:
    st.error('No se pudieron leer los datos procesados.')
    st.write(str(e))
    if st.button('Reconstruir datos locales'): actualizacion.ejecutar(False)
    st.stop()
def page(mod,title=None,pref=None):
    def run():
        if pref:
            st.title(title); mod.mostrar(datos,filtros_instrumental(datos['instrumental'],pref=pref))
        else: mod.mostrar(datos)
        st.caption('Fuente: IGP – CENSIS e INEI | Proyecto académico.')
    return run
from src.modulos import consulta_v8
# Navegación nativa: mismos iconos de colores de la versión anterior.
nav = st.navigation({
    "MONITOREO": [
        st.Page(page(inicio), title="Inicio", icon="📊", default=True),
        st.Page(page(consulta_v8), title="Últimos sismos", icon="📡", url_path="eventos"),
        st.Page(page(mapa, "Mapa sísmico", "mapa"), title="Mapa sísmico", icon="🗺️", url_path="mapa"),
    ],
    "ANÁLISIS": [
        st.Page(page(estadisticas, "Tendencias sísmicas", "tend_cat"), title="Tendencias", icon="📈", url_path="tendencias"),
        st.Page(page(territorial, "Actividad por departamento", "territorial"), title="Actividad por departamento", icon="📍", url_path="territorial"),
    ],
    "CONSULTAS": [
        st.Page(page(historico), title="Sismos históricos", icon="📜", url_path="historico"),
    ],
    "GESTIÓN DE DATOS": [
        st.Page(page(calidad), title="Fuentes y calidad", icon="✅", url_path="calidad"),
        st.Page(page(actualizacion), title="Actualización", icon="🔄", url_path="actualizacion"),
    ],
})
st.sidebar.markdown('<div class="radar-sidebar-footer"><strong>Radar Sísmico Perú</strong><br><span>Monitoreo y análisis de datos · v'+VERSION+'</span></div>',unsafe_allow_html=True)
nav.run()
