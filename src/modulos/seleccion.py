"""Selección reproducible, independiente de la interfaz Streamlit."""
import pandas as pd


def seleccionar_eventos(df, periodo, mag, profundidad='Todas', zona='Todas', incluir=False):
    """Aplica los filtros de forma acumulativa, sin modificar el dataset original."""
    d = df.loc[df.anio.between(*periodo) & df.magnitud.between(*mag)].copy()
    if not incluir:
        d = d.loc[d.estado_integracion.ne('Reporte incorporado provisionalmente')].copy()
    d['categoria'] = pd.cut(d.profundidad_km, [-1, 70, 300, float('inf')],
                            labels=['Superficial', 'Intermedio', 'Profundo'], right=False).astype('string')
    if profundidad != 'Todas':
        d = d.loc[d.categoria.eq(profundidad).fillna(False)].copy()
    if zona != 'Todas':
        d = d.loc[d.ubicacion_epicentro.eq(zona).fillna(False)].copy()
    for campo in d.select_dtypes(include='category').columns:
        d[campo] = d[campo].astype('string')
    return d


def filtrar_tramo_magnitud(df,tramo):
    """Rangos sin solapamientos; combina con el rango personalizado."""
    if tramo=='M < 4.5':
        return df.loc[df.magnitud.lt(4.5)].copy()
    if tramo=='4.5 ≤ M < 6':
        return df.loc[df.magnitud.ge(4.5)&df.magnitud.lt(6)].copy()
    if tramo=='M ≥ 6':
        return df.loc[df.magnitud.ge(6)].copy()
    return df.copy()

def resumen_ubicacion(df):
    """Porcentajes sobre todos los registros representados, incluidos los no clasificados."""
    n=len(df)
    if not n: return (0.,0.,0.)
    tierra=int(df.ubicacion_epicentro.eq('Terrestre').sum())
    mar=int(df.ubicacion_epicentro.isin(['Marítimo','Marítimo probable']).sum())
    return (100*tierra/n,100*mar/n,100*(n-tierra-mar)/n)


def normalizar_multiseleccion(actual, anterior, todos):
    """Todos se comporta como acceso rápido excluyente a las demás opciones."""
    if todos in actual and len(actual)>1:
        return [x for x in actual if x!=todos] if todos in anterior else [todos]
    return list(actual)


def resolver_multiseleccion(seleccion, opciones, todos):
    return list(opciones) if todos in seleccion else [x for x in opciones if x in seleccion]


def bandas_magnitud(serie):
    """Intervalos de 0.5 unidades; incluye el extremo máximo en su propia banda."""
    from math import floor
    valores=pd.to_numeric(serie,errors='coerce').dropna()
    if valores.empty: return []
    return list(range(floor(float(valores.min())*2),floor(float(valores.max())*2)+1))


def filtrar_bandas(df, campo, bandas):
    valores=pd.to_numeric(df[campo],errors='coerce')
    return df.loc[(valores*2//1).isin(bandas)].copy()


def texto_anios(anios):
    """Muestra los años consultados, sin aparentar continuidad si no la hay."""
    anios=sorted(set(int(a) for a in anios))
    if not anios: return 'Sin años seleccionados'
    grupos=[]
    inicio=fin=anios[0]
    for y in anios[1:]:
        if y==fin+1:
            fin=y
        else:
            grupos.append(str(inicio) if inicio==fin else f'{inicio}–{fin}')
            inicio=fin=y
    grupos.append(str(inicio) if inicio==fin else f'{inicio}–{fin}')
    return ', '.join(grupos)


def seleccion_confirmada(aplicado, opciones):
    """Una selección pendiente no modifica el filtro hasta pulsar Aplicar."""
    return list(opciones) if aplicado is None else [x for x in opciones if x in aplicado]


def resumen_casillas(seleccion, opciones, todos, formato=str):
    """Etiqueta corta: el botón no aumenta de tamaño al marcar muchas opciones."""
    if len(seleccion)==len(opciones): return todos
    if not seleccion: return 'Sin selección'
    if len(seleccion)==1: return formato(seleccion[0])
    return f'{len(seleccion)} seleccionados'


def resolver_seleccion_simple(seleccion, opciones, todos):
    """Todos devuelve todas las alternativas; una selección devuelve solo esa alternativa."""
    return list(opciones) if seleccion==todos else [seleccion] if seleccion in opciones else []


ZONAS_MAPA = ('Terrestre','Marítimo','Marítimo probable','Por determinar')
PROFUNDIDADES_MAPA = ('Superficial','Intermedio','Profundo','Sin dato')

def anios_mapa(anios, actual):
    """El año actual aparece incluso si aún no tiene registros."""
    return sorted(set(anios) | {actual}, reverse=True)

def ubicaciones_mapa(serie):
    return serie.astype('string').where(serie.isin(ZONAS_MAPA),'Por determinar').fillna('Por determinar')

def distribucion_mapa(serie, categorias):
    """Distribución exhaustiva y porcentajes sobre la consulta filtrada."""
    n=len(serie)
    valores=serie.astype('string').where(serie.isin(categorias),categorias[-1]).fillna(categorias[-1])
    conteos=valores.value_counts()
    return [(cat,int(conteos.get(cat,0)),100*int(conteos.get(cat,0))/n if n else 0.) for cat in categorias]
