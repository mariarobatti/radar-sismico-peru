import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
from .utilidades import numero, grafico, filtros_instrumental, texto_anios

def mostrar(fuentes):
    st.title('Radar Sísmico Perú')
    st.caption('Panorama general · Base consolidada')
    d=filtros_instrumental(fuentes['instrumental'],pref='inicio')
    if d.empty:
        st.info('No hay eventos para estos filtros.'); return
    anios=d.attrs['anios']
    a,b,c=st.columns(3)
    a.metric('Sismos registrados',numero(len(d)))
    b.metric('Magnitud máxima',f'{d.magnitud.max():.1f}')
    c.metric('Período consultado',texto_anios(anios))
    t=d.groupby('anio').size().reindex(anios,fill_value=0).rename_axis('Año').reset_index(name='Sismos')
    mayor=t.Sismos.max(); t['Conteo']=np.where(t.Sismos.eq(mayor),'Mayor conteo','Otros años')
    st.subheader('Evolución anual de la actividad sísmica')
    fig=px.bar(t,x='Año',y='Sismos',color='Conteo',color_discrete_map={'Mayor conteo':'#e59124','Otros años':'#0871bc'},height=310)
    for tr in fig.data:
        if tr.name=='Mayor conteo': tr.update(text=[numero(v) for v in tr.y],textposition='outside',cliponaxis=False)
    fig.update_layout(showlegend=False,yaxis_range=[0,mayor*1.16]); grafico(fig)
    años=', '.join(t.loc[t.Sismos.eq(mayor),'Año'].astype(str))
    st.write(f'Mayor conteo: {años}, con {numero(mayor)} sismos ({100*mayor/len(d):.1f} % de la consulta por año).')
    with st.expander('Ver conteos por año'): st.dataframe(t[['Año','Sismos']],hide_index=True,width='stretch')
    a,b=st.columns(2)
    with a:
        st.subheader('Distribución por magnitud')
        edges=np.arange(np.floor(d.magnitud.min()*2)/2,np.floor(d.magnitud.max()*2)/2+1,0.5)
        bins=pd.cut(d.magnitud,edges,right=False)
        h=bins.value_counts(sort=False).rename_axis('Intervalo').reset_index(name='Sismos')
        h['Magnitud']=h.Intervalo.map(lambda x:f'{x.left:.1f}–< {x.right:.1f}').astype(str)
        f=px.bar(h,x='Magnitud',y='Sismos',height=300); f.update_layout(bargap=.03); grafico(f)
        r=h.loc[h.Sismos.idxmax()]
        st.write(f"Intervalo predominante: {r.Magnitud}, con {numero(r.Sismos)} sismos ({100*r.Sismos/len(d):.1f} %).")
    with b:
        st.subheader('Distribución por profundidad')
        p=d.categoria.fillna('Sin dato').value_counts().rename_axis('Profundidad').reset_index(name='Sismos')
        grafico(px.pie(p,names='Profundidad',values='Sismos',hole=.48,height=300,color='Profundidad',color_discrete_map={'Superficial':'#2377b5','Intermedio':'#e7a13b','Profundo':'#a53c75','Sin dato':'#888888'}))
        r=p.iloc[0]; st.write(f'{r.Profundidad}: {numero(r.Sismos)} eventos ({100*r.Sismos/len(d):.1f} %).')
        st.caption('Superficial: < 70 km; intermedio: 70 a < 300 km; profundo: ≥ 300 km.')
