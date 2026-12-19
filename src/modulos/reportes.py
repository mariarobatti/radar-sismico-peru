import streamlit as st
from .utilidades import ficha,tabla

def mostrar(fuentes):
    st.title('Reportes sísmicos')
    r=fuentes['reportes']; anios=sorted(r.anio.dropna().astype(int).unique(),reverse=True)
    if not anios: st.info('No hay reportes.'); return
    a=b=st.sidebar; anio=a.selectbox('Año',anios); texto=b.text_input('Buscar código o referencia').strip()
    d=r.loc[r.anio.eq(anio)].copy()
    if texto: d=d.loc[d.codigo.str.contains(texto,case=False,regex=False,na=False)|d.referencia.str.contains(texto,case=False,regex=False,na=False)]
    d=d.sort_values('fecha_hora_utc',ascending=False)
    st.metric('Reportes encontrados',f'{len(d):,}')
    if d.empty: return
    cols=['codigo','fecha_local','hora_local','magnitud','profundidad_km','referencia','intensidad','semaforo','url_reporte']
    vista=d.copy(); vista['hora_local']=vista.hora_local.astype(str).str.slice(0,5)
    vista['referencia']=vista.referencia.astype('string').str.replace(r'^\d+(?:[.,]\d+)?\s*km\s+al?\s+.*?\s+de\s+', '',regex=True)
    with st.expander('Ver lista de reportes'):
        tabla(vista,[c for c in cols if c!='semaforo'])
    st.download_button('Descargar CSV',d[cols].to_csv(index=False,sep=';').encode('utf-8-sig'),f'reportes_{anio}.csv','text/csv')
    codigo=st.selectbox('Consultar ficha de evento',d.codigo.tolist())
    ficha(d.loc[d.codigo.eq(codigo)].iloc[0])
