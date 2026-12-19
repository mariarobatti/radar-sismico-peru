import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from .utilidades import grafico,numero,MESES,texto_anios
from .comparativo import interpretar_comparativo

def metricas(d):
    a,b,c=st.columns(3)
    a.metric('Sismos',numero(len(d)))
    b.metric('Magnitud media',f'{d.magnitud.mean():.2f}' if len(d) else '—')
    c.metric('Profundidad mediana',f'{d.profundidad_km.median():.1f} km' if d.profundidad_km.notna().any() else '—')

def mostrar(fuentes,datos):
    anios=datos.attrs.get('anios',[])
    ini,fin=datos.attrs.get('periodo',(1960,2026))
    corte=pd.Timestamp(fuentes['instrumental'].fecha_hora_local.max())
    vista=st.segmented_control('Consulta',['Anual','Mensual','Comparativo','Magnitud y profundidad'],default='Anual',label_visibility='collapsed') or 'Anual'
    if datos.empty: st.info('No hay eventos para estos filtros.'); return
    if vista=='Anual':
        st.caption(f'Período consultado: {texto_anios(anios)}')
        metricas(datos)
        anual=datos.groupby('anio').size().reindex(anios,fill_value=0).rename('Sismos')
        t=anual.rename_axis('Año').reset_index()
        curva=anual.reindex(range(ini,fin+1)).rename_axis('Año').reset_index()
        f=px.line(curva,x='Año',y='Sismos',markers=True,height=320)
        p=t[t.Sismos.eq(t.Sismos.max())]
        f.add_trace(go.Scatter(x=p.Año,y=p.Sismos,mode='markers+text',marker=dict(color='#e59124',size=11),text=p.Sismos.map(numero),textposition='top center',name='Mayor conteo'))
        f.update_layout(showlegend=False)
        a,b=st.columns([3,2],vertical_alignment='center')
        with a: grafico(f)
        with b:
            st.write(f"El mayor conteo del período corresponde a {', '.join(p.Año.astype(str))}, con {numero(p.Sismos.iloc[0])} registros por año.")
            if fin==corte.year: st.write(f'Al {corte:%d-%m-%Y}, {fin} registra {numero(anual.loc[fin])} sismos en la consulta.')
    elif vista=='Mensual':
        y=st.columns([1,3])[0].selectbox('Año de análisis',sorted(anios,reverse=True),key='mensual_anio')
        d=datos.loc[datos.anio.eq(y)]; metricas(d)
        limite=corte.month if y==corte.year else 12
        s=d.groupby('mes').size().reindex(range(1,limite+1),fill_value=0)
        t=pd.DataFrame({'Mes':MESES[:limite],'Sismos':s.values})
        a,b=st.columns([3,2],vertical_alignment='center')
        with a: grafico(px.bar(t,x='Mes',y='Sismos',text='Sismos',height=290))
        with b: st.write(f'En {y} se registraron {numero(s.sum())} sismos. {MESES[int(s.idxmax())-1]} presenta el mayor conteo ({numero(s.max())}).' if s.sum() else 'Sin registros para el año seleccionado.')
        if y==corte.year: st.caption(f'Información hasta el {corte:%d-%m-%Y}.')
    elif vista=='Comparativo':
        if len(anios)<2: st.info('Selecciona Todos en el filtro Año para comparar dos años.'); return
        a,b=st.columns(2)
        y1=a.selectbox('Año base',sorted(anios,reverse=True)[1:],key='comparativo_base')
        y2=b.selectbox('Año de comparación',sorted(anios,reverse=True),key='comparativo_otro')
        if y1==y2: st.info('Selecciona años distintos.'); return
        parcial=corte.year in (y1,y2); limite=corte.month if parcial else 12
        d=datos.loc[datos.anio.isin([y1,y2])].copy(); f=pd.to_datetime(d.fecha_hora_local)
        if parcial: d=d.loc[(f.dt.month<corte.month)|((f.dt.month==corte.month)&(f.dt.day<=corte.day))]
        metricas(d)
        t=d.groupby(['anio','mes']).size().reindex(pd.MultiIndex.from_product([[y1,y2],range(1,limite+1)],names=['anio','mes']),fill_value=0).reset_index(name='Sismos')
        t['Mes']=t.mes.map(dict(enumerate(MESES,1))); t['Año']=t.anio.astype(int).astype(str)
        a,b=st.columns([3,2],vertical_alignment='center')
        with a: grafico(px.bar(t,x='Mes',y='Sismos',color='Año',barmode='group',height=290))
        with b:
            for parrafo in interpretar_comparativo(t,y1,y2):
                st.write(parrafo)
        if parcial: st.caption(f'Comparación de ambos años hasta el {corte:%d-%m} inclusive.')
    else:
        st.caption(f'Período consultado: {texto_anios(anios)}')
        metricas(datos)
        d=datos.dropna(subset=['profundidad_km','magnitud'])
        a,b=st.columns([3,2],vertical_alignment='center')
        with a: grafico(px.scatter(d,x='profundidad_km',y='magnitud',opacity=.3,height=340,labels={'profundidad_km':'Profundidad (km)','magnitud':'Magnitud'}))
        with b:
            r=d.profundidad_km.corr(d.magnitud)
            if pd.notna(r):
                fuerza='débil' if abs(r)<.3 else 'moderada' if abs(r)<.7 else 'fuerte'
                st.write(f'Correlación lineal de Pearson: {r:.2f} ({fuerza}, {"positiva" if r>0 else "negativa" if r<0 else "nula"}). Se evaluaron {numero(len(d))} eventos.')
            else: st.write('No hay variación suficiente para calcular la correlación.')
            st.caption('La magnitud mide el tamaño del sismo, no la intensidad percibida. La profundidad por sí sola no permite estimar intensidad ni radio de percepción. La asociación no prueba causalidad.')
    st.caption('La cobertura instrumental puede influir en los conteos históricos.')
