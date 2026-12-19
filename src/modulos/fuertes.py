import streamlit as st
import plotly.express as px
from .utilidades import tabla,ranking,numero,conclusion,grafico

def mostrar(fuentes,datos):
    st.caption('¿Cuántos eventos de magnitud 6 o superior se registraron y dónde?')
    a=b=st.sidebar; minimo=a.selectbox('Magnitud desde',[6.,7.,8.],format_func=lambda x:f'M {x:.1f}'); d=datos.loc[datos.magnitud.ge(minimo)].copy()
    d['Lugar']=d.departamento.astype('string').fillna(d.departamento_referencia.astype('string')).fillna(d.ubicacion_epicentro.astype('string'))
    dep=b.selectbox('Lugar',['Todos']+sorted(d.Lugar.dropna().unique())); d=d if dep=='Todos' else d.loc[d.Lugar.eq(dep)]
    a,b,c=st.columns(3); a.metric('Sismos fuertes',numero(len(d))); b.metric('Magnitud máxima',f'{d.magnitud.max():.1f}' if len(d) else '—'); c.metric('Participación de la consulta',f'{100*len(d)/len(datos):.2f} %' if len(datos) else '—')
    if d.empty: st.info('No hay eventos para estos filtros.'); return
    d['Evento']=d.fecha_local.astype(str).str.replace(r'^(\d{4})-(\d{2})-(\d{2})',r'\3-\2-\1',regex=True)+' · '+d.Lugar
    a,b=st.columns([1,1])
    with a:
        fig=px.scatter_map(d,lat='latitud',lon='longitud',color='magnitud',hover_name='Evento',zoom=3.7,center={'lat':-10,'lon':-75},map_style='carto-positron',height=280); grafico(fig)
    with b:
        with st.expander('Cinco eventos de mayor magnitud'):
            ranking(d,'Evento','magnitud',lambda x:f'M {x:.1f}',maximo=5)
        r=d.loc[d.magnitud.idxmax()]; conclusion(f'Se registran {numero(len(d))} sismos desde M{minimo:.1f}. El mayor alcanza M{r.magnitud:.1f}: {r.Evento}.')
    with st.expander('Detalle de eventos'):
        tabla(d.sort_values('magnitud',ascending=False),['fecha_local','hora_local','magnitud','profundidad_km','Lugar','ubicacion_epicentro','referencia','url_reporte']); st.download_button('Descargar eventos',d.to_csv(index=False).encode('utf-8-sig'),'sismos_fuertes.csv','text/csv')
