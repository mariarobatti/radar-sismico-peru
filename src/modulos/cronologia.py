"""Preparación de fechas y magnitudes históricas sin depender de Streamlit."""
from datetime import date
import pandas as pd

def fecha_iso(valor):
    """Conserva fechas anteriores a 1677 sin la limitación de datetime64[ns]."""
    try:
        return date.fromisoformat(str(valor)[:10]).isoformat()
    except (ValueError, TypeError):
        return None

def preparar_cronologia(df, campo):
    d=df.copy()
    d['Fecha cronológica']=d.fecha_utc.map(fecha_iso)
    d['Fecha']=d['Fecha cronológica'].map(lambda x: f'{x[8:10]}-{x[5:7]}-{x[:4]}' if x else 'Sin fecha válida')
    d['Lugar']=d.departamento.astype('string').fillna(d.ubicacion_epicentro.astype('string')).fillna('Sin ubicación')
    d['Evento']=d.Fecha+' · '+d.Lugar
    d['Registro']='Otros eventos'
    if not d.empty:
        d.loc[d[campo].eq(d[campo].max()),'Registro']='Mayor magnitud'
    return d

def texto_magnitud_maxima(d, campo, escala):
    if d.empty:
        return 'No hay registros que cumplan los filtros seleccionados.'
    mayor=d[campo].max()
    maximos=d.loc[d[campo].eq(mayor)].sort_values('Fecha cronológica',na_position='last')
    r=maximos.iloc[0]
    if len(maximos)==1:
        return f'La mayor magnitud registrada en la escala {escala} es {mayor:.1f}, correspondiente al evento del {r.Fecha} (UTC), con ubicación: {r.Lugar}.'
    return f'La mayor magnitud registrada en la escala {escala} es {mayor:.1f}. Se identificaron {len(maximos):,} eventos con ese valor; el primero en orden cronológico corresponde al {r.Fecha} (UTC), con ubicación: {r.Lugar}.'
