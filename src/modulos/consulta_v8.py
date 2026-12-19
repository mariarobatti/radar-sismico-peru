import streamlit as st
import pandas as pd
from .utilidades import tabla,ficha,COLORES,desplegable_simple
from .actualizacion import ejecutar

def mostrar(fuentes):
    st.title('Últimos sismos')
    d=fuentes['instrumental'].copy()
    d=d.loc[d.codigo.notna()].sort_values('fecha_hora_local',ascending=False)
    if not d.empty: st.caption(f'Último evento con reporte integrado: {d.iloc[0].fecha_hora_local:%d-%m-%Y %H:%M} (hora Perú).')
    if 'radar_resultado' in st.session_state:
        cod,salida=st.session_state['radar_resultado']
        if cod==0: st.success('Procesamiento completado correctamente.')
        else:
            st.error(f'La actualización terminó con código {cod}.')
            with st.expander('Detalle del error'): st.code(salida[-10000:])
    # Reservar el espacio superior; los controles se dibujan al final.
    resultados=st.container()
    c1,c2,c3,c4=st.columns([1,2.5,1,1.4],vertical_alignment='bottom')
    opciones=sorted(d.anio.dropna().astype(int).unique().tolist(),reverse=True)
    anios=desplegable_simple(c1,'Año',opciones,'reportes_anios')
    d=d.loc[d.anio.isin(anios)]
    q=c2.text_input('Buscar código o referencia').strip()
    if q: d=d.loc[d.codigo.astype('string').str.contains(q,case=False,regex=False,na=False)|d.referencia.astype('string').str.contains(q,case=False,regex=False,na=False)]
    n=c3.selectbox('Cantidad visible',[10,20,50,100])
    if d.empty:
        c4.selectbox('Consultar evento',['Sin eventos'],disabled=True)
        with resultados:
            st.info('No se encontraron reportes.')
            if st.button('Actualizar desde IGP',type='primary',width='content'): ejecutar(True,'selenium')
        return
    codigo=c4.selectbox('Consultar evento',d.codigo.astype(str).tolist())
    with resultados:
        if q or len(anios)!=len(opciones): st.caption(f'Eventos encontrados: {len(d):,}')
        r=d.loc[d.codigo.astype(str).eq(codigo)].iloc[0]
        m=r.magnitud; color=COLORES['Verde' if m<4.5 else 'Amarillo' if m<6 else 'Rojo']
        st.markdown(f'<style>[data-testid="stVerticalBlockBorderWrapper"]:has(.ultimo-sismo-marca) {{border:1px solid {color} !important;border-left:5px solid {color} !important;border-radius:8px;}}</style>',unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown('<span class="ultimo-sismo-marca"></span>',unsafe_allow_html=True)
            ficha(r,actualizar=lambda: ejecutar(True,'selenium'))
            if pd.notna(r.get('poblacion_2026')): st.caption(f"Población residente de referencia en {r.get('distrito','el distrito')} (INEI 2026): {r['poblacion_2026']:,.0f}. No indica personas que sintieron el sismo ni afectadas.")
        titulo,descarga=st.columns([4,1.3],vertical_alignment='center')
        titulo.subheader('Reportes de la consulta')
        descarga.download_button('Descargar consulta',d.to_csv(index=False).encode('utf-8-sig'),'eventos.csv','text/csv',width='content')
        tabla(d.head(n),['codigo','fecha_local','hora_local','magnitud','profundidad_km','referencia','intensidad','url_reporte'])
