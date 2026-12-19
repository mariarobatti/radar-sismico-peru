import streamlit as st
import pandas as pd
import plotly.express as px
from .utilidades import ranking,tabla,numero,grafico,desplegable_simple,filtro_magnitudes
from .seleccion import filtrar_bandas
from .cronologia import preparar_cronologia, texto_magnitud_maxima

def mostrar(fuentes):
    st.title('Sismos históricos')
    d=fuentes['historico']; a,b=int(d.anio.min()),int(d.anio.max())
    st.caption(f'Período histórico: {a}–{b} · Fechas UTC del catálogo.')
    st.write('Consulta los antecedentes de la actividad sísmica del Perú anteriores al catálogo instrumental, e identifica cuándo ocurrieron los sismos de mayor magnitud y dónde se registraron.')
    c1,c2,c3=st.columns([1.1,1.7,1.5],vertical_alignment='center')
    anios=desplegable_simple(c1,'Año',sorted(d.anio.dropna().astype(int).unique().tolist(),reverse=True),'historico_anios')
    tipos={'magnitud_mb':'mb — Ondas de cuerpo','magnitud_ms':'Ms — Ondas superficiales','magnitud_mw':'Mw — Momento sísmico'}
    tipo=c2.selectbox('Escala de magnitud',list(tipos),format_func=tipos.get,help='Cada escala se consulta por separado; un mismo sismo puede tener valores en más de una escala.')
    bandas=filtro_magnitudes(c3,d,tipo,'historico_magnitud_'+tipo)
    d=d.loc[d.anio.isin(anios)].copy()
    s=d.dropna(subset=[tipo]).copy()
    disponibles=len(s)
    s=filtrar_bandas(s,tipo,bandas)
    c1,c2,c3=st.columns([1,1.5,1.5])
    profs=desplegable_simple(c1,'Profundidad',['Superficial','Intermedio','Profundo','Sin dato'],'historico_profs',todos='Todas')
    categorias=pd.cut(s.profundidad_km,[-1,70,300,float('inf')],labels=['Superficial','Intermedio','Profundo'],right=False).astype('string').fillna('Sin dato')
    s=s.loc[categorias.isin(profs)]
    opciones=sorted(fuentes['historico'].ubicacion_epicentro.dropna().astype(str).unique().tolist())
    zonas=desplegable_simple(c2,'Ubicación del epicentro',opciones,'historico_zonas',todos='Todas')
    if set(zonas)!=set(opciones): s=s.loc[s.ubicacion_epicentro.isin(zonas)]
    dep=c3.selectbox('Departamento',['Todos']+sorted(fuentes['historico'].departamento.dropna().astype(str).unique().tolist()))
    if dep!='Todos': s=s.loc[s.departamento.eq(dep)]
    escala=tipos[tipo].split(' ')[0]
    a,b,c=st.columns(3)
    a.metric('Sismos del período',numero(len(d)))
    b.metric('Sismos de la consulta',numero(len(s)))
    c.metric(f'Magnitud máxima ({escala})',f'{s[tipo].max():.1f}' if len(s) else '—')
    st.caption(f'De los {numero(len(d))} sismos del período seleccionado, {numero(disponibles)} cuentan con magnitud {escala}. La consulta considera solo los registros de esta escala que cumplen los filtros. Un evento puede tener más de una escala.')
    if s.empty:
        st.info('No hay registros que cumplan los filtros seleccionados.')
        return
    s=preparar_cronologia(s,tipo)
    izquierda,derecha=st.columns([1.3,1])
    with izquierda:
        st.markdown('**Cronología de eventos históricos**')
        cron=s.dropna(subset=['Fecha cronológica'])
        if cron.empty:
            st.info('No hay fechas válidas para la cronología.')
        else:
            fig=px.scatter(cron,x='Fecha cronológica',y=tipo,color='Registro',
                color_discrete_map={'Otros eventos':'#2377b5','Mayor magnitud':'#e59124'},
                category_orders={'Registro':['Otros eventos','Mayor magnitud']},
                labels={'Fecha cronológica':'Año' if len(anios)!=1 else 'Fecha UTC',tipo:f'Magnitud ({escala})'},
                hover_name='Evento',hover_data={'Fecha cronológica':False,'Registro':False,'profundidad_km':True,'hora_utc':True},
                height=340)
            fig.update_xaxes(type='date',tickformat='%Y' if len(anios)!=1 else '%d-%m')
            if len(anios)==1:
                fig.update_xaxes(range=[f'{anios[0]}-01-01',f'{anios[0]+1}-01-01'])
            for tr in fig.data:
                mayor=tr.name=='Mayor magnitud'
                tr.update(marker=dict(size=9 if mayor else 5,opacity=1 if mayor else .55))
            grafico(fig)
            if len(cron)!=len(s):
                st.caption(f'{numero(len(s)-len(cron))} registros sin fecha válida se conservan en la tabla, pero no aparecen en la cronología.')
    with derecha:
        st.markdown('**Cinco eventos de mayor magnitud**')
        ranking(s,'Evento',tipo,lambda x:f'{escala} {x:.1f}',maximo=5)
        st.write(texto_magnitud_maxima(s,tipo,escala))
    st.caption('Los registros históricos son incompletos: permiten conocer antecedentes documentados, pero no comparar directamente la frecuencia de sismos con el catálogo instrumental. Las ubicaciones se refieren a los límites territoriales actuales.')
    with st.expander('Detalle histórico',expanded=True):
        tabla(s.sort_values(tipo,ascending=False),['fecha_utc','hora_utc','Lugar','distrito','profundidad_km',tipo]); st.download_button('Descargar consulta',s.drop(columns=['Fecha cronológica','Registro']).to_csv(index=False).encode('utf-8-sig'),'historico.csv','text/csv')
