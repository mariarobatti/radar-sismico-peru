import streamlit as st
from .utilidades import tabla, ficha, COLORES

def mostrar(fuentes):
    st.title('Últimos sismos')
    r=fuentes['reportes'].sort_values('fecha_hora_utc',ascending=False)
    if r.empty: st.info('No hay reportes.'); return
    ultimo=r.iloc[0]
    a,b=st.sidebar,st; n=a.selectbox('Cantidad',[10,20,50,100]); b.caption(f'Información disponible al {ultimo.fecha_hora_local:%d-%m-%Y} · No es una consulta en vivo.')
    m=ultimo.magnitud; color=COLORES['Verde' if m<4.5 else 'Amarillo' if m<6 else 'Rojo']
    st.markdown(f'<style>[data-testid="stVerticalBlockBorderWrapper"]:has(.ultimo-sismo-marca) {{border:2px solid {color} !important;border-left:6px solid {color} !important;border-radius:9px;}}</style>',unsafe_allow_html=True)
    with st.container(border=True):
        st.markdown('<span class="ultimo-sismo-marca"></span>',unsafe_allow_html=True)
        st.caption('Último reporte disponible'); ficha(ultimo)
    with st.expander("Ver reportes recientes", expanded=True):
        tabla(r.head(n),['codigo','fecha_local','hora_local','magnitud','profundidad_km','referencia','intensidad','url_reporte'])
