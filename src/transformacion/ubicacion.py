"""Clasificación de referencia; no delimita soberanía marítima."""
import pandas as pd
import numpy as np
import unicodedata
import shapely


def normalizar(x):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(x).upper().strip()) if not unicodedata.combining(c))


def clasificar(base, geo, deps):
    d = base.copy()
    nombres = {normalizar(n): str(n) for n in deps.nombre_inei}
    nombres.update({'CALLAO': next((str(n) for n in deps.nombre_inei if 'CALLAO' in normalizar(n)), 'CALLAO')})
    origen = d.get('departamento_origen', pd.Series(pd.NA,index=d.index)).astype('string')
    ref = d.get('referencia', pd.Series(pd.NA,index=d.index)).astype('string')
    # El sufijo de la referencia CENSIS identifica una localidad de referencia, no el epicentro.
    sufijo = ref.str.rsplit(' - ',n=1).str[-1]
    d['departamento'] = d.departamento.astype('string').map(lambda x: nombres.get(normalizar(x),x) if pd.notna(x) else pd.NA).astype('string')
    d['departamento_referencia'] = origen.map(lambda x: nombres.get(normalizar(x))).fillna(sufijo.map(lambda x: nombres.get(normalizar(x)))).astype('string')
    d['ubicacion_epicentro'] = 'Por determinar'
    d['metodo_ubicacion'] = 'Sin evidencia suficiente'
    terrestre = d.estado_territorial.eq('Asignado')
    fuera = d.estado_territorial.eq('Fuera de polígonos INEI')
    oceano = origen.map(normalizar).isin(['OCEANO','MAR','OCEANO PACIFICO'])
    d.loc[terrestre,['ubicacion_epicentro','metodo_ubicacion']] = ['Terrestre','Cruce INEI']
    d.loc[fuera & oceano,['ubicacion_epicentro','metodo_ubicacion']] = ['Marítimo','Clasificación oceánica IGP']
    # Aproximación conservadora: oeste del límite occidental a la misma latitud,
    # evitando extremos fronterizos y una franja de ~3 km junto al límite.
    candidatos = fuera & ~oceano & d.latitud.between(-18,-4.5) & d.longitud.lt(-69)
    if candidatos.any():
        costa = shapely.union_all(geo.geometry.to_numpy()).simplify(.005,preserve_topology=True)
        lat = np.round(d.loc[candidatos,'latitud'].astype(float).to_numpy(),2)
        niveles, inverso = np.unique(lat,return_inverse=True)
        lineas = shapely.linestrings(np.stack([np.column_stack([np.full(len(niveles),-90.),niveles]),np.column_stack([np.full(len(niveles),-65.),niveles])],axis=1))
        cortes = shapely.intersection(costa,lineas)
        oeste = shapely.bounds(cortes)[:,0][inverso]
        mar = d.loc[candidatos,'longitud'].astype(float).to_numpy() < oeste-.03
        idx = d.index[candidatos][mar]
        d.loc[idx,['ubicacion_epicentro','metodo_ubicacion']] = ['Marítimo probable','Oeste del límite INEI (aproximado)']
    return d
