import pandas as pd
from src.modulos.seleccion import (
    ZONAS_MAPA, PROFUNDIDADES_MAPA, anios_mapa, ubicaciones_mapa,
    distribucion_mapa, seleccionar_eventos,
)

def test_anio_actual():
    assert anios_mapa([2026,2025],2026)==[2026,2025]
    assert anios_mapa([2026,2025],2027)==[2027,2026,2025]

def test_distribucion_ubicacion_captura():
    s=pd.Series(['Terrestre']*521+['Marítimo']*288+['Marítimo probable']+['Por determinar']*36)
    r=distribucion_mapa(s,ZONAS_MAPA)
    assert [i[1] for i in r]==[521,288,1,36]
    assert [round(i[2],2) for i in r]==[61.58,34.04,0.12,4.26]
    assert abs(sum(i[2] for i in r)-100)<1e-9

def test_ubicacion_faltante_y_desconocida():
    s=ubicaciones_mapa(pd.Series(['Terrestre',None,'Otro']))
    assert s.tolist()==['Terrestre','Por determinar','Por determinar']
    assert distribucion_mapa(s,ZONAS_MAPA)[-1][1]==2
    r=distribucion_mapa(s[s.eq('Terrestre')],ZONAS_MAPA)
    assert r[0][1:]==(1,100.0)

def test_profundidad_y_consulta_vacia():
    df=pd.DataFrame({'anio':[2026]*4,'magnitud':[4.0]*4,'profundidad_km':[69,70,300,None], 'estado_integracion':['Catálogo']*4})
    d=seleccionar_eventos(df,(2026,2026),(3.,8.4))
    r=distribucion_mapa(d.categoria,PROFUNDIDADES_MAPA)
    assert [i[1] for i in r]==[1,1,1,1]
    assert [i[2] for i in r]==[25.0]*4
    assert all(n==0 and p==0 for _,n,p in distribucion_mapa(pd.Series([],dtype='string'),ZONAS_MAPA))
