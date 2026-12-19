import pandas as pd
import streamlit as st
import plotly.express as px
from .seleccion import texto_anios
from src.config import (ARCHIVO_INSTRUMENTAL, ARCHIVO_HISTORICO, ARCHIVO_REPORTES,
                        ARCHIVO_CONTROL_CALIDAD, RUTA_PROCESADOS)

COLORES = {"Verde":"#009900", "Amarillo":"#ffd600", "Rojo":"#e00000"}
MESES = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']

@st.cache_data(show_spinner=False)
def _leer(archivos):
    return {nombre: pd.read_parquet(ruta) for nombre, ruta, _ in archivos}

def cargar_datos():
    rutas = {'instrumental': RUTA_PROCESADOS / 'sismos_optimizados.parquet', 'historico': RUTA_PROCESADOS / 'historico_geografico.parquet',
             'reportes': RUTA_PROCESADOS / 'reportes_geograficos.parquet', 'calidad': ARCHIVO_CONTROL_CALIDAD,
             'integracion': RUTA_PROCESADOS / 'control_integracion.parquet'}
    for nombre in ('departamentos_inei','distritos_inei','diagnostico_avanzado','resumen_atipicos','detalle_atipicos','revision_candidatos','control_memoria'):
        rutas[nombre] = RUTA_PROCESADOS / f'{nombre}.parquet'
    for nombre in ('departamentos.geojson','control_avanzado.json'):
        if not (RUTA_PROCESADOS/nombre).is_file(): raise FileNotFoundError(nombre)
    return _leer(tuple((n, str(r), r.stat().st_mtime_ns) for n, r in rutas.items()))

def desplegable_simple(col, etiqueta, opciones, key, todos='Todos', formato=str, inicial=None):
    """Desplegable nativo de selección única; Todos representa las opciones completas."""
    from .seleccion import resolver_seleccion_simple
    opciones=list(opciones)
    alternativas=[todos]+opciones
    seleccion=col.selectbox(etiqueta,alternativas,index=alternativas.index(inicial) if inicial in alternativas else 0,key=key+'_simple',
        format_func=lambda x: todos if x==todos else formato(x))
    return resolver_seleccion_simple(seleccion,opciones,todos)


def filtro_magnitudes(col, df, campo, key):
    from .seleccion import bandas_magnitud
    opciones=bandas_magnitud(df[campo])
    return desplegable_simple(col,'Magnitud',opciones,key,todos='Todas',
        formato=lambda n:f'{n/2:.1f} a < {(n+1)/2:.1f}')


def filtros_instrumental(df, reportes=False, pref='consulta'):
    """Sin sliders: selección única por año, magnitud, profundidad y ubicación."""
    from .seleccion import seleccionar_eventos, filtrar_bandas, anios_mapa, ubicaciones_mapa
    if df.empty:
        d=df.copy()
        d['categoria']=pd.Series(index=d.index,dtype='string')
        d.attrs.update(periodo=(0,0),anios=[])
        return d
    a,b=int(df.anio.min()),int(df.anio.max())
    minimo,maximo=float(df.magnitud.min()),float(df.magnitud.max())
    pesos=[1,1.3,1.25,1.6,1.65] if pref=='mapa' else [1.1,1.5,1.4,1.6,1.2]
    c1,c2,c3,c5,c4=st.columns(pesos,vertical_alignment='bottom')
    opciones_anios=list(range(b,a-1,-1))
    inicial=None
    if pref=='mapa':
        from datetime import datetime
        from zoneinfo import ZoneInfo
        inicial=datetime.now(ZoneInfo('America/Lima')).year
        opciones_anios=anios_mapa(opciones_anios,inicial)
    anios=desplegable_simple(c1,'Año',opciones_anios,pref+'_anios',inicial=inicial)
    bandas=filtro_magnitudes(c2,df,'magnitud',pref+'_magnitudes')
    profs=desplegable_simple(c3,'Profundidad',['Superficial','Intermedio','Profundo','Sin dato'],pref+'_prof',todos='Todas')
    incluir=c4.checkbox('Incluir provisionales',value=True,key=pref+'_prov',help='Reportes sin coincidencia con el catálogo; los casos ambiguos no se incorporan.')
    zonas=['Terrestre','Marítimo','Marítimo probable','Por determinar']
    ubicaciones=desplegable_simple(c5,'Ubicación del epicentro',zonas,pref+'_zona',todos='Todas')
    d=seleccionar_eventos(df,(a,b),(minimo,maximo),incluir=incluir)
    d=d.loc[d.anio.isin(anios)].copy()
    d=filtrar_bandas(d,'magnitud',bandas)
    d=d.loc[d.categoria.fillna('Sin dato').isin(profs)].copy()
    # Conserva las ubicaciones no definidas bajo Todos, sin excluirlas silenciosamente.
    if pref=='mapa':
        d['ubicacion_epicentro']=ubicaciones_mapa(d.ubicacion_epicentro)
    if set(ubicaciones)!=set(zonas):
        d=d.loc[d.ubicacion_epicentro.isin(ubicaciones)].copy()
    if pref=='territorial':
        c1,c2,_=st.columns([1.1,1.6,3.3])
        evento=c1.selectbox('Eventos',['Todos','Sismos M ≥ 6'],key=pref+'_evento')
        territorios=df.departamento.astype('string').fillna(df.departamento_referencia.astype('string'))
        opciones=['Todos']+sorted(territorios.dropna().unique().tolist())
        dep=c2.selectbox('Departamento asociado',opciones,key=pref+'_dep')
        d.attrs['evento_territorial']=evento
        d.attrs['departamento_territorial']=dep
    d.attrs['fuente']='reportes' if reportes else 'instrumental'
    d.attrs['anios']=sorted(anios)
    d.attrs['periodo']=(min(anios),max(anios)) if anios else (0,0)
    return d


def texto_periodo(periodo):
    a,b=periodo
    return str(a) if a==b else f'{a}–{b}'


def numero(x):
    return f'{x:,.0f}'


def ranking(df, etiqueta, valor, formato=numero, maximo=10):
    t=df.dropna(subset=[valor]).sort_values(valor,ascending=False).head(maximo)
    if t.empty: st.info('No hay datos para esta consulta.'); return
    mayor=max(float(t[valor].max()),1)
    import html
    filas=[]
    for _,r in t.iterrows():
        ancho=max(0.,min(100.,100*float(r[valor])/mayor))
        filas.append(f'<div style="display:flex;justify-content:space-between;font-size:13px;gap:8px"><span>{html.escape(str(r[etiqueta]))}</span><b>{html.escape(str(formato(r[valor])))}</b></div><div style="height:7px;background:#e5edf2;border-radius:4px;margin:3px 0 8px"><div style="height:7px;width:{ancho}%;background:#176b88;border-radius:4px"></div></div>')
    st.markdown(''.join(filas),unsafe_allow_html=True)


def conclusion(texto):
    st.write(texto)

def semaforo(d):
    d=d.copy(); d['rango_magnitud']='Verde'
    d.loc[d.magnitud.ge(4.5) & d.magnitud.lt(6),'rango_magnitud']='Amarillo'
    d.loc[d.magnitud.ge(6),'rango_magnitud']='Rojo'
    return d

def grafico(fig):
    fig.update_layout(margin=dict(l=5,r=5,t=18,b=5), font=dict(size=11), legend=dict(orientation='h',y=1.02,x=0,yanchor='bottom'))
    st.plotly_chart(fig,width="stretch",config={'displayModeBar':'hover'})

def tabla(df, columnas=None):
    d=df.copy() if columnas is None else df[[c for c in columnas if c in df]].copy()
    if 'fecha_local' in d:
        d['fecha_local']=pd.to_datetime(d.fecha_local,errors='coerce').dt.strftime('%d-%m-%Y')
    if 'fecha_utc' in d: d['fecha_utc']=d.fecha_utc.astype(str).str.replace(r'^(\d{4})-(\d{2})-(\d{2})',r'\3-\2-\1',regex=True)
    d=d.rename(columns={'codigo':'Código','fecha_local':'Fecha','hora_local':'Hora','magnitud':'Magnitud','profundidad_km':'Prof. km','referencia':'Referencia','intensidad':'Intensidad','semaforo':'Semáforo','url_reporte':'Reporte oficial','anio':'Año','fecha_utc':'Fecha UTC','hora_utc':'Hora UTC','ubicacion_epicentro':'Ubicación','distrito':'Distrito','magnitud_mb':'Magnitud mb','magnitud_ms':'Magnitud Ms','magnitud_mw':'Magnitud Mw','latitud':'Latitud','longitud':'Longitud','poblacion_2026':'Población distrital INEI 2026'})
    for c in d.select_dtypes(include=['object','string','category']).columns:
        if c in d: d[c] = d[c].astype('string').fillna('—')
    st.dataframe(d,hide_index=True,width="stretch",height=min(230, 38+35*len(d)),column_config={'Reporte oficial':st.column_config.LinkColumn('Reporte',display_text='Ver',width='small'),'Código':st.column_config.TextColumn(width='small'),'Fecha':st.column_config.TextColumn(width='small'),'Hora':st.column_config.TextColumn(width='small'),'Magnitud':st.column_config.NumberColumn('M',format='%.1f',width='small'),'Prof. km':st.column_config.NumberColumn(width='small'),'Referencia':st.column_config.TextColumn(width='medium'),'Intensidad':st.column_config.TextColumn(width='small'),'Población INEI 2026':st.column_config.NumberColumn(format='%d'),'Población distrital INEI 2026':st.column_config.NumberColumn(format='%d')})

def ficha(r,compacta=False,actualizar=None):
    titulo,accion=st.columns([4,1],vertical_alignment='center')
    titulo.subheader(f"{r.get('codigo','')} · M {r['magnitud']:.1f}")
    url=r.get('url_reporte')
    if isinstance(url,str) and url.startswith('https://'):
        accion.link_button('Reporte oficial',url,width='content')
    if actualizar is not None and accion.button('Actualizar desde IGP',type='primary',width='content',key='actualizar_ficha'):
        actualizar()
    st.write(str(r.get('referencia','Sin referencia')))
    if compacta:
        st.write(f"{r['fecha_hora_local']:%d-%m-%Y %H:%M:%S} · {r['profundidad_km']:g} km")
        st.caption(f"Intensidad: {r.get('intensidad') if pd.notna(r.get('intensidad')) else '—'}")
    else:
        a,b,c=st.columns(3)
        a.caption('Fecha y hora Perú'); a.write(f"{r['fecha_hora_local']:%d-%m-%Y %H:%M:%S}")
        b.caption('Profundidad'); b.write(f"{r['profundidad_km']:g} km")
        c.caption('Intensidad'); intensidad=r.get('intensidad'); c.write(str(intensidad) if pd.notna(intensidad) else '—')
    st.caption(f"Latitud: {r['latitud']} | Longitud: {r['longitud']}")
