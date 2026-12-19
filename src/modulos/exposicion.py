import streamlit as st
from .utilidades import tabla,ranking,numero,conclusion

def mostrar(fuentes,datos):
    st.caption('¿Cuánta población reside en los distritos donde se registraron epicentros terrestres?')
    d=datos.loc[datos.estado_territorial.eq('Asignado')].copy()
    a=b=c=st.sidebar; dep=a.selectbox('Departamento',['Todos']+sorted(d.departamento.dropna().astype(str).unique())); anio=b.selectbox('Año de población',list(range(2026,2017,-1))); orden=c.selectbox('Ordenar por',['Sismos','Magnitud máxima','Población','Densidad'])
    if dep != 'Todos':
        d = d.loc[d.departamento.eq(dep)].copy()
        provincias = ['Todas'] + sorted(d.provincia.dropna().astype(str).unique().tolist())
        provincia = st.sidebar.selectbox('Provincia', provincias)
        if provincia != 'Todas':
            d = d.loc[d.provincia.eq(provincia)].copy()
            distritos = ['Todos'] + sorted(d.distrito.dropna().astype(str).unique().tolist())
            distrito = st.sidebar.selectbox('Distrito', distritos)
            if distrito != 'Todos':
                d = d.loc[d.distrito.eq(distrito)].copy()
    d['ubigeo']=d.ubigeo.astype('string'); t=d.groupby('ubigeo',observed=True).agg(Sismos=('magnitud','size'),Magnitud_maxima=('magnitud','max')).reset_index()
    m=fuentes['distritos_inei'].copy(); m['ubigeo']=m.ubigeo.astype('string'); p=f'poblacion_{anio}'
    t=t.merge(m[['ubigeo','departamento','provincia','distrito',p,'superficie_km2']],on='ubigeo',how='left',validate='one_to_one').rename(columns={p:'Población'})
    t['Magnitud máxima']=t.Magnitud_maxima
    t['Densidad']=t['Población']/t.superficie_km2; t['Distrito / departamento']=t.distrito.astype('string')+' · '+t.departamento.astype('string')
    poblacion=t['Población'].sum(min_count=1); faltantes=t['Población'].isna().sum()
    a,b,c=st.columns(3); a.metric('Distritos con sismos',numero(len(t))); b.metric('Población residente',numero(poblacion) if t['Población'].notna().any() else '—'); c.metric('Sismos terrestres',numero(len(d)))
    if t.empty: st.info('No hay epicentros terrestres para estos filtros.'); return
    st.markdown('**Actividad sísmica por distrito · Top 5**')
    vista=t.sort_values(orden,ascending=False).head(5).copy()
    tabla(vista.rename(columns={'Distrito / departamento':'Distrito','Magnitud_maxima':'M. máxima','Densidad':'Hab/km²'}).round(2),['Distrito','Sismos','M. máxima','Población','Hab/km²'])
    texto=f'En la consulta se registran {numero(len(d))} sismos terrestres en {numero(len(t))} distritos.'
    if t['Población'].notna().any(): texto+=f' La población proyectada para {anio} de los distritos con información suma {numero(poblacion)} habitantes.'
    if faltantes: texto+=f' {faltantes} distritos no cuentan con población para ese año.'
    mayor=t.sort_values('Magnitud_maxima',ascending=False).iloc[0]
    texto+=f' La mayor magnitud es {mayor.Magnitud_maxima:.1f} en {mayor.distrito} ({mayor.departamento}).'
    conclusion(texto)
    st.caption('Cada distrito se cuenta una vez. Población residente, no afectada; no mide distancia al epicentro ni riesgo. No incluye sismos marítimos.')
    with st.expander('Detalle por distrito'):
        tabla(t.sort_values(orden,ascending=False).rename(columns={'departamento':'Departamento','provincia':'Provincia','distrito':'Distrito','Magnitud_maxima':'M. máxima','Densidad':'Hab/km²'}).round(2),['Departamento','Provincia','Distrito','Sismos','M. máxima','Población','Hab/km²'])
        st.download_button('Descargar análisis',t.to_csv(index=False).encode('utf-8-sig'),'exposicion.csv','text/csv')
