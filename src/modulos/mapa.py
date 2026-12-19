import html
import streamlit as st
import plotly.express as px
from .utilidades import semaforo, COLORES, texto_anios
from .seleccion import ZONAS_MAPA, PROFUNDIDADES_MAPA, distribucion_mapa

COLOR_ZONA={'Terrestre':'#17677e','Marítimo':'#4195b9','Marítimo probable':'#88bccf','Por determinar':'#9ca3af'}
COLOR_PROF={'Superficial':'#2377b5','Intermedio':'#e7a13b','Profundo':'#a53c75','Sin dato':'#888888'}
NOMBRE_ZONA={'Terrestre':'Terrestres','Marítimo':'Marítimos','Marítimo probable':'Marítimos probables','Por determinar':'Por determinar'}

ALTO_MAPA=400

def barras(filas,nombres,colores):
    bloques=[]
    for cat,n,pct in filas:
        nombre=html.escape(nombres.get(cat,cat))
        bloques.append(
            f'<div><div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:2px 8px;font-size:.83rem">'
            f'<span>{nombre}</span><strong style="white-space:nowrap;font-size:.79rem">{n:,} · {pct:.2f} %</strong></div>'
            f'<div style="height:6px;background:#e5ebee;border-radius:4px;margin-top:4px;overflow:hidden">'
            f'<div style="height:6px;width:{pct:.8f}%;background:{colores[cat]};border-radius:4px"></div></div></div>'
        )
    return ''.join(bloques)

def panel(datos,modo,anios,representados):
    total=len(datos)
    if modo=='Profundidad':
        titulo='Distribución por profundidad'
        filas=distribucion_mapa(datos.categoria,PROFUNDIDADES_MAPA)
        nombres,colores={},COLOR_PROF
    else:
        titulo='Distribución de epicentros'
        filas=distribucion_mapa(datos.ubicacion_epicentro,ZONAS_MAPA)
        nombres,colores=NOMBRE_ZONA,COLOR_ZONA
    texto='No hay eventos para los filtros seleccionados.'
    if total:
        cat,n,pct=max(filas,key=lambda x:x[1])
        if modo=='Profundidad':
            texto=(f'La profundidad no está disponible para {n:,} eventos ({pct:.2f} %).' if cat=='Sin dato'
                   else f'Predominan los sismos de profundidad {cat.lower()}, con {n:,} registros ({pct:.2f} %).')
        elif cat=='Por determinar':
            texto=f'La ubicación de {n:,} epicentros ({pct:.2f} %) queda por determinar.'
        else:
            texto=f'En el período consultado predominan los epicentros {NOMBRE_ZONA[cat].lower()}, que representan el {pct:.2f} % de los sismos registrados.'
    nota=(f'<div style="font-size:.75rem;color:#849099">{representados:,} eventos representados con coordenadas.</div>'
          if representados!=total else '')
    # Una sola composición sin tarjeta ni separador: su altura mínima acompaña al mapa.
    st.markdown(
        f'<div style="min-height:{ALTO_MAPA}px;display:flex;flex-direction:column;gap:12px;box-sizing:border-box;padding:0 0 2px">'
        f'<div style="display:flex;flex-direction:column;gap:4px">'
        f'<div style="font-size:.78rem;color:#849099">Período consultado: {html.escape(texto_anios(anios))}</div>'
        f'<div style="font-size:.85rem">Sismos de la consulta</div>'
        f'<div style="font-size:1.45rem;line-height:1.25;font-weight:600;color:#17677e">{total:,}</div>{nota}</div>'
        f'<div style="flex:1;display:flex;flex-direction:column;gap:8px">'
        f'<div style="font-size:.95rem;font-weight:600">{titulo}</div>'
        f'<div style="flex:1;display:flex;flex-direction:column;justify-content:space-evenly;gap:9px">{barras(filas,nombres,colores)}</div></div>'
        f'<div style="font-size:.85rem;line-height:1.55">{html.escape(texto)}</div></div>',
        unsafe_allow_html=True
    )

def mostrar(fuentes, datos):
    anios=datos.attrs.get('anios',[])
    fondo,controles,espacio_leyenda=st.columns([1.35,2.25,2.65],vertical_alignment='bottom')
    estilo=fondo.selectbox('Mapa base',['OpenStreetMap','Claro (CARTO)'],index=0,key='fondo_mapa',help='Estilo claro opcional; si no carga, selecciona OpenStreetMap.')
    with controles:
        modo=st.segmented_control('Visualización',['Epicentros','Densidad','Profundidad'],default='Epicentros') or 'Epicentros'
    etiquetas={'Verde':'M < 4.5','Amarillo':'4.5 ≤ M < 6','Rojo':'M ≥ 6'} if modo=='Epicentros' else {'Superficial':'< 70 km','Intermedio':'70 a < 300 km','Profundo':'≥ 300 km','Sin dato':'Sin dato'}
    leyenda=[(COLORES[k],v) for k,v in etiquetas.items()] if modo=='Epicentros' else [(COLOR_PROF[k],f'{k} · {v}' if k!='Sin dato' else k) for k,v in etiquetas.items()]
    with espacio_leyenda:
        if modo=='Densidad':
            st.caption('Los colores más intensos indican mayor concentración de registros.')
        else:
            filas=[]
            for c,t in leyenda:
                filas.append(f'<span style="display:inline-flex;align-items:center;gap:5px;white-space:nowrap;font-size:.78rem"><span style="background:{c};width:10px;height:10px;border-radius:50%;flex-shrink:0"></span>{html.escape(t)}</span>')
            st.markdown('<div style="min-height:36px;display:flex;flex-wrap:wrap;align-content:center;align-items:center;gap:5px 12px">'+''.join(filas)+'</div>',unsafe_allow_html=True)
    izquierda,derecha=st.columns([3,2],vertical_alignment="top",gap="small")
    d=semaforo(datos.dropna(subset=['latitud','longitud','magnitud']))
    with izquierda:
        if d.empty:
            st.info('No hay eventos para representar en el mapa.')
        else:
            opciones=dict(lat='latitud',lon='longitud',zoom=3.7,center={'lat':-10,'lon':-75},map_style='carto-positron' if estilo.startswith('Claro') else 'open-street-map',height=ALTO_MAPA)
            if modo=='Densidad':
                fig=px.density_map(d,radius=12,**opciones)
            else:
                color='rango_magnitud' if modo=='Epicentros' else 'categoria'
                colores=COLORES if modo=='Epicentros' else COLOR_PROF
                d[color]=d[color].astype('string').map(etiquetas).fillna('Sin dato')
                colores={etiquetas[k]:v for k,v in colores.items()}
                colores['Sin dato']='#888888'
                campos={k:True for k in ['fecha_local','hora_local','magnitud','profundidad_km','ubicacion_epicentro','referencia'] if k in d}
                fig=px.scatter_map(d,color=color,color_discrete_map=colores,labels={color:'Rango de magnitud' if modo=='Epicentros' else 'Profundidad','magnitud':'Magnitud','profundidad_km':'Profundidad (km)','referencia':'Referencia','fecha_local':'Fecha Perú','hora_local':'Hora Perú','ubicacion_epicentro':'Ubicación'},hover_data=campos,**opciones)
                fig.update_traces(marker=dict(size=5,opacity=.45))
                fig.update_layout(showlegend=False)
            fig.update_layout(margin=dict(l=0,r=0,t=0,b=0))
            st.plotly_chart(fig,width="stretch")
    with derecha:
        panel(datos,modo,anios,len(d))
    st.caption('Mapa base requiere Internet.')
