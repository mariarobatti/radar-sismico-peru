import json
import pandas as pd
import plotly.express as px
import streamlit as st
from src.config import RUTA_PROCESADOS
from .utilidades import grafico,tabla,ranking,numero,conclusion,texto_anios
import plotly.graph_objects as go

@st.cache_data(show_spinner=False)
def leer_geo(ruta,version):
    from pathlib import Path
    return json.loads(Path(ruta).read_text(encoding='utf-8'))

def mostrar(fuentes,datos):
    d=datos.copy()
    evento=datos.attrs.get('evento_territorial','Todos')
    if evento!='Todos': d=d.loc[d.magnitud.ge(6)].copy()
    d['Territorio']=d.departamento.astype('string')
    d['Territorio']=d.Territorio.fillna(d.departamento_referencia.astype('string'))
    dep=datos.attrs.get('departamento_territorial','Todos')
    base=d.dropna(subset=['Territorio']); t=base.groupby('Territorio').agg(Sismos=('magnitud','size'),Maxima=('magnitud','max'),Fuertes=('sismo_fuerte','sum')).reset_index().sort_values('Sismos',ascending=False)
    s=d if dep=='Todos' else base.loc[base.Territorio.eq(dep)]
    st.caption(f"{('Todos los departamentos' if dep=='Todos' else dep.capitalize())} · Período consultado: {texto_anios(datos.attrs.get('anios',[]))}")
    a,b,c=st.columns(3); a.metric('Sismos de la consulta',numero(len(s))); b.metric('Magnitud máxima',f'{s.magnitud.max():.1f}' if len(s) else '—'); c.metric('Sismos M ≥ 6',numero(s.magnitud.ge(6).sum()))
    maestro=fuentes['departamentos_inei']
    poblacion=maestro.set_index('nombre_inei')['poblacion_2026']
    t['Población INEI 2026']=t.Territorio.map(poblacion)
    if t.empty:
        if dep!='Todos' and pd.notna(poblacion.get(dep)):
            st.caption(f'Población residente de referencia en {dep.capitalize()} (INEI 2026): **{numero(poblacion.get(dep))} habitantes**.')
        st.info('No hay departamentos asociados para esta consulta.')
        if len(s):
            with st.expander('Detalle de sismos'):
                tabla(s.sort_values('magnitud',ascending=False),['fecha_local','hora_local','magnitud','profundidad_km','Territorio','ubicacion_epicentro','distrito','poblacion_2026','referencia','url_reporte'])
                st.download_button('Descargar selección',s.to_csv(index=False).encode('utf-8-sig'),'eventos_territoriales.csv','text/csv')
        return
    a,b=st.columns([.85,1.15],vertical_alignment='center')
    with a:
        ruta=RUTA_PROCESADOS/'departamentos.geojson'; geo=leer_geo(str(ruta),ruta.stat().st_mtime_ns)
        maestro=fuentes['departamentos_inei']; tt=maestro.merge(t,left_on='nombre_inei',right_on='Territorio',how='left'); tt['Sismos']=tt.Sismos.fillna(0)
        fig=px.choropleth(tt,geojson=geo,locations='cod_departamento',featureidkey='properties.cod_departamento',color='Sismos',hover_name='nombre_inei',color_continuous_scale='Blues',height=340)
        if dep!='Todos':
            sel=tt.loc[tt.nombre_inei.eq(dep)]
            if not sel.empty:
                fig.add_trace(go.Choropleth(geojson=geo,locations=sel.cod_departamento,
                    featureidkey='properties.cod_departamento',z=[0]*len(sel),
                    colorscale=[[0,'rgba(0,0,0,0)'],[1,'rgba(0,0,0,0)']],
                    showscale=False,marker_line_color='#b76b15',marker_line_width=3,
                    hoverinfo='skip',name=dep))
        fig.update_geos(visible=False,projection_type='mercator',lonaxis_range=[-82,-68],lataxis_range=[-19,0],center=dict(lat=-9.5,lon=-75)); fig.update_layout(coloraxis_colorbar=dict(thickness=9,len=.65,title='Sismos'),margin=dict(l=0,r=0,t=0,b=0)); st.plotly_chart(fig,width="stretch",config={'displayModeBar':'hover'})
    with b:
        st.markdown('**Ranking departamental · Top 5**'); ranking(t,'Territorio','Sismos',maximo=5)
        if dep=='Todos':
            r=t.iloc[0]
            texto=f'{r.Territorio.capitalize()} lidera el ranking con {numero(r.Sismos)} sismos registrados'
            if len(t)>1:
                segundo=t.iloc[1]
                texto+=f', seguido de {segundo.Territorio.capitalize()} con {numero(segundo.Sismos)}.'
            else:
                texto+='.'
            conclusion(texto)
        elif len(s):
            pos=int(t.reset_index(drop=True).index[t.reset_index(drop=True).Territorio.eq(dep)][0])+1
            conclusion(f'{dep.capitalize()} registra {numero(len(s))} sismos y ocupa el puesto {pos} del ranking. Su magnitud máxima es {s.magnitud.max():.1f}.')
        elif dep!='Todos':
            conclusion(f'{dep.capitalize()} no registra sismos con los filtros seleccionados.')
        st.caption(f'De {numero(len(d))} sismos, {numero(len(base))} tienen departamento asociado y {numero(len(d)-len(base))} no lo tienen. El ranking compara todos los departamentos.')
        if dep!='Todos':
            pob=poblacion.get(dep)
            if pd.notna(pob): st.caption(f'Población residente de referencia en {dep.capitalize()} (INEI 2026): **{numero(pob)} habitantes**.')
            else: st.caption('Población de referencia no disponible.')
    with st.expander('Resumen departamental',expanded=True):
        st.caption('INEI para epicentros terrestres; referencia IGP cuando está disponible. No equivale a límites marítimos oficiales.')
        t['Participación (%)']=100*t.Sismos/len(d)
        tabla(t.rename(columns={'Territorio':'Departamento','Maxima':'Magnitud máxima','Fuertes':'M ≥ 6'})[['Departamento','Sismos','Magnitud máxima','M ≥ 6','Participación (%)','Población INEI 2026']].round(2))
        st.caption('Población residente de referencia: no representa personas afectadas ni personas que sintieron los sismos.')
    with st.expander('Detalle de sismos'):
        tabla(s.sort_values('magnitud',ascending=False),['fecha_local','hora_local','magnitud','profundidad_km','Territorio','ubicacion_epicentro','distrito','poblacion_2026','referencia','url_reporte'])
        st.download_button('Descargar selección',s.to_csv(index=False).encode('utf-8-sig'),'eventos_territoriales.csv','text/csv')
