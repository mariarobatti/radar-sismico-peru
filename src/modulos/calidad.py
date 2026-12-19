import streamlit as st
import pandas as pd
import plotly.express as px
from .utilidades import grafico,tabla,numero
from src.config import RUTA_DOCUMENTACION,RUTA_PROCESADOS

FUENTES=[
    ('IGP · Catálogo histórico','Excel descargado','Registros anteriores a 1960; sección histórica independiente.'),
    ('IGP · Catálogo instrumental','Excel descargado','Desde 1960; base de referencia para integrar y analizar.'),
    ('IGP · ArcGIS REST','API','Eventos recientes y contraste de reportes.'),
    ('IGP · Lista anual de reportes','Web scraping / API anual opcional','Códigos y datos publicados; acceso al reporte oficial.'),
    ('IGP · CENSIS','API','Detalle, intensidad y referencia; enriquece los eventos.'),
    ('INEI · Territorio y población','Archivos locales','Polígonos para ubicar epicentros terrestres y población residente referencial 2026.')]
NOMBRES={'historico':'Catálogo histórico','instrumental':'Catálogo instrumental','arcgis':'API ArcGIS','web_scraping':'Lista anual IGP','censis':'API CENSIS'}
def mostrar(fuentes):
    st.title('Calidad e integración de datos')
    q=fuentes['calidad']; i=fuentes['integracion']
    columna=st.columns([1.5,3.5])[0]
    fuente=columna.selectbox('Fuente de validación',['Todas']+q.fuente.astype(str).tolist(),format_func=lambda x:NOMBRES.get(x,x))
    if fuente!='Todas': q=q.loc[q.fuente.eq(fuente)]
    a,b,c=st.columns(3); a.metric('Registros por fuente',numero(q.registros_procesados.sum())); b.metric('Observados',numero(q.observados.sum())); c.metric('Rechazados',numero(q.rechazados.sum()))
    st.caption('Son conteos por fuente antes de consolidar; un mismo evento puede estar en varias fuentes.')
    tabs=st.tabs(['Validación','Integración','Atípicos','Completitud','Memoria'])
    with tabs[0]:
        st.subheader('Reglas de validación')
        st.write('Se revisan fechas, códigos, coordenadas y campos requeridos. Un valor faltante no esencial puede conservarse como observado; un incumplimiento obligatorio se rechaza.')
        t=q.copy(); t['fuente']=t.fuente.astype('string').map(NOMBRES).fillna(t.fuente.astype('string'))
        st.dataframe(t.rename(columns={'fuente':'Fuente','registros_procesados':'Procesados','validos_sin_observaciones':'Válidos','observados':'Observados','rechazados':'Rechazados','aceptados':'Aceptados','porcentaje_aceptacion':'Aceptación (%)'}),hide_index=True,width='stretch')
        total=q.registros_procesados.sum()
        if total: st.write(f'Aceptación: {100*(total-q.rechazados.sum())/total:.2f} %. Incluye válidos y observados. No implica que todos los campos estén completos.')
        archivo=RUTA_DOCUMENTACION/'diagnostico_v6.xlsx'
        if archivo.exists():
            st.subheader('Motivos de observación y rechazo')
            motivos=pd.read_excel(archivo,sheet_name='Motivos')
            if 'fuente' in motivos:
                if fuente!='Todas': motivos=motivos.loc[motivos.fuente.eq(fuente)]
                motivos['fuente']=motivos.fuente.map(NOMBRES).fillna(motivos.fuente)
            if 'estado' in motivos:
                est=st.columns([1,3])[0].selectbox('Estado de validación',['Todos']+sorted(motivos.estado.dropna().astype(str).unique().tolist()))
                if est!='Todos': motivos=motivos.loc[motivos.estado.eq(est)]
            st.dataframe(motivos.rename(columns={'fuente':'Fuente','estado':'Estado','motivo':'Motivo','registros':'Registros'}),hide_index=True,width='stretch')
            st.caption('Un registro puede incumplir varias reglas; no sumar los motivos como si fueran registros distintos.')
            st.download_button('Descargar diagnóstico completo',archivo.read_bytes(),'diagnostico_calidad.xlsx')
    with tabs[1]:
        st.subheader('Resultado de integración')
        st.write('Los reportes coincidentes complementan el catálogo; los que no coinciden se incorporan provisionalmente. Los ambiguos quedan pendientes de revisión, sin incorporarse a la base de eventos.')
        st.dataframe(i.estado_integracion.value_counts().rename_axis('Estado').reset_index(name='Reportes'),hide_index=True,width='stretch')
        st.dataframe(fuentes['instrumental'].estado_integracion.value_counts().rename_axis('Estado en base consolidada').reset_index(name='Eventos'),hide_index=True,width='stretch')
        estado=st.columns([1.5,3])[0].selectbox('Estado de integración',['Todos']+sorted(i.estado_integracion.unique().tolist()))
        p=i if estado=='Todos' else i.loc[i.estado_integracion.eq(estado)]
        st.dataframe(p,hide_index=True,width='stretch')
        st.download_button('Descargar selección',p.to_csv(index=False,sep=';').encode('utf-8-sig'),'integracion.csv','text/csv')
        revision=fuentes['revision_candidatos']
        st.subheader('Candidatos pendientes')
        st.caption('Tolerancias: 2 segundos, 0.05° por coordenada, 0.2 de magnitud y 10 km de profundidad. Los ambiguos no se asignan automáticamente.')
        if not revision.empty:
            codigo=st.columns([1,3])[0].selectbox('Reporte pendiente',sorted(revision.codigo.unique()))
            st.dataframe(revision.loc[revision.codigo.eq(codigo)].astype('string').fillna('No disponible').T,width='stretch')
        with st.expander('Reportes de origen · trazabilidad técnica'):
            r=fuentes['reportes']
            c1,c2=st.columns([1,2])
            año=c1.selectbox('Año de reporte',['Todos']+sorted(r.anio.dropna().astype(int).unique().tolist(),reverse=True),key='origen_anio')
            if año!='Todos': r=r.loc[r.anio.eq(año)]
            texto=c2.text_input('Buscar código de origen',key='origen_codigo').strip()
            if texto: r=r.loc[r.codigo.astype('string').str.contains(texto,case=False,regex=False,na=False)]
            st.caption(f'{numero(len(r))} reportes según la consulta. No son un segundo catálogo de sismos.')
            tabla(r.sort_values('fecha_hora_local',ascending=False),['codigo','fecha_local','magnitud','referencia','url_reporte','en_censis','en_web','en_arcgis','estado_integracion'])
            st.download_button('Descargar reportes de origen',r.to_csv(index=False).encode('utf-8-sig'),'reportes_origen.csv','text/csv')
    with tabs[2]:
        st.subheader('Valores atípicos (no eliminados)', help=(
            '**IQR:** identifica valores fuera del intervalo Q1 − 1.5 × IQR a Q3 + 1.5 × IQR, '
            'donde IQR = Q3 − Q1.\n\n'
            '**Z-score:** identifica valores que distan más de 3 desviaciones estándar de la media (|Z| > 3).\n\n'
            'Basta que se cumpla una de las dos reglas para marcar un valor como atípico. '
            'Esto no significa que el registro sea erróneo.'
        ))
        res=fuentes['resumen_atipicos']; det=fuentes['detalle_atipicos']
        nombres={'magnitud':'Magnitud','profundidad_km':'Profundidad (km)'}
        st.caption('Evaluación estadística de los eventos del catálogo instrumental (incluidos los enriquecidos con reportes coincidentes), sin reportes provisionales.')
        st.dataframe(res.assign(campo=res.campo.map(nombres)).rename(columns={'campo':'Variable','evaluados':'Evaluados','faltantes':'Faltantes','limite_inferior_iqr':'Límite inferior IQR','limite_superior_iqr':'Límite superior IQR','atipicos_iqr':'Atípicos IQR','atipicos_zscore':'Atípicos Z-score','atipicos_union':'Atípicos únicos'}),hide_index=True,width='stretch')
        campo=st.columns([1,3])[0].selectbox('Variable atípica',res.campo.tolist(),format_func=lambda x:nombres.get(x,x))
        r=res.loc[res.campo.eq(campo)].iloc[0]; lo,hi=r.limite_inferior_iqr,r.limite_superior_iqr
        st.write(f'{nombres[campo]}: valores fuera de {lo:.2f} a {hi:.2f} según IQR o con |Z| > 3. Se identificaron {numero(r.atipicos_union)} valores atípicos únicos.')
        base=fuentes['instrumental']; base=base.loc[base.estado_integracion.ne('Reporte incorporado provisionalmente')]
        if len(base)==r.evaluados+r.faltantes:
            fig=px.box(base,y=campo,points='outliers',height=320,labels={campo:nombres[campo]})
            grafico(fig)
        p=det.loc[det.campo_evaluado.eq(campo)].copy()
        def motivo(row):
            m=[]
            if row.iqr_atipico: m.append(f'IQR: {row.valor:.2f} '+(f'< {lo:.2f}' if row.valor<lo else f'> {hi:.2f}'))
            if row.zscore_atipico: m.append(f'Z = {row.zscore:.2f}; |Z| > 3')
            return '; '.join(m)
        p['Motivo']=p.apply(motivo,axis=1) if len(p) else ''
        st.dataframe(p[['id_evento','valor','zscore','Motivo']].rename(columns={'id_evento':'Evento','valor':'Valor','zscore':'Z-score'}),hide_index=True,width='stretch')
        st.caption('Un sismo inusual puede ser real. Los límites estadísticos no son límites físicos; no se eliminan ni imputan por ser atípicos.')
        st.download_button('Descargar detalle de atípicos',p.to_csv(index=False).encode('utf-8-sig'),'atipicos.csv')
    with tabs[3]:
        st.subheader('Completitud por campo')
        st.write('Completitud = valores presentes / total de registros × 100. Los valores faltantes se mantienen cuando no existe una fuente confiable para completarlos.')
        datos=fuentes['diagnostico_avanzado']
        campo=st.columns([1.5,3])[0].selectbox('Campo de completitud',['Todos']+datos.campo.astype(str).tolist())
        if campo!='Todos': datos=datos.loc[datos.campo.eq(campo)]
        st.dataframe(datos.rename(columns={'campo':'Campo','tipo':'Tipo','nulos':'Faltantes','completitud_pct':'Completitud (%)','unicos':'Valores únicos'}),hide_index=True,width='stretch')
    with tabs[4]:
        st.subheader('Optimización de memoria')
        import json
        m=json.loads((RUTA_PROCESADOS/'control_avanzado.json').read_text(encoding='utf-8'))
        a,b,c=st.columns(3); a.metric('Antes',f"{m['memoria_antes_bytes']/1e6:.2f} MB"); b.metric('Después',f"{m['memoria_despues_bytes']/1e6:.2f} MB"); c.metric('Reducción',f"{m['reduccion_pct']:.2f}%")
        st.write('Se optimizan textos repetidos y tipos enteros, después de comprobar que los valores y los nulos se conservan. No se reduce la precisión de las coordenadas.')
        st.caption(f"Duplicados exactos en la base evaluada: {m['duplicados_exactos']:,}. Tiempo de optimización: {m['segundos_optimizacion']:.3f} s.")
        memoria=fuentes['control_memoria']
        if 'campo' in memoria:
            campo=st.columns([1.5,3])[0].selectbox('Campo optimizado',['Todos']+memoria.campo.astype(str).tolist())
            if campo!='Todos': memoria=memoria.loc[memoria.campo.eq(campo)]
        st.dataframe(memoria,hide_index=True,width='stretch')
    st.subheader('Fuentes de datos')
    st.dataframe(pd.DataFrame(FUENTES,columns=['Fuente','Método de ingesta','Uso en la aplicación']),hide_index=True,width='stretch')
