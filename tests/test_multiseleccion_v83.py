import pandas as pd
from src.modulos.seleccion import (normalizar_multiseleccion,resolver_multiseleccion,
    bandas_magnitud,filtrar_bandas,texto_anios)

def test_todos_y_seleccion_multiple():
    assert normalizar_multiseleccion(['Todos',2026],['Todos'],'Todos')==[2026]
    assert normalizar_multiseleccion([2024,2026,'Todos'],[2024,2026],'Todos')==['Todos']
    assert normalizar_multiseleccion([2024,2026],[2024],'Todos')==[2024,2026]
    assert normalizar_multiseleccion([],['Todos'],'Todos')==[]

def test_todos_resuelve_y_vacio():
    assert resolver_multiseleccion(['Todos'],[2024,2025,2026],'Todos')==[2024,2025,2026]
    assert resolver_multiseleccion([2024,2026],[2024,2025,2026],'Todos')==[2024,2026]
    assert resolver_multiseleccion([], [2024,2025,2026],'Todos')==[]

def test_bandas_disjuntas_y_maximo():
    d=pd.DataFrame({'magnitud':[3.,3.49,3.5,4.49,4.5,5.99,6.,8.4,None]})
    b=bandas_magnitud(d.magnitud)
    assert b==list(range(6,17))
    assert filtrar_bandas(d,'magnitud',[6,9,16]).index.tolist()==[0,1,4,7]
    assert filtrar_bandas(d,'magnitud',b).index.tolist()==list(range(8))
    assert filtrar_bandas(d,'magnitud',[]).empty

def test_anios_sin_continuidad_falsa():
    assert texto_anios([2026,2024,2021,2020])=='2020–2021, 2024, 2026'
    assert texto_anios(range(1960,2027))=='1960–2026'
    assert texto_anios([])=='Sin años seleccionados'
    assert texto_anios([2026])=='2026'

def test_anios_disjuntos_no_llenar_intermedios():
    d=pd.DataFrame({'anio':[2024,2025,2026,2026],'magnitud':[4.,4.,4.,4.]})
    a=resolver_multiseleccion([2024,2026],[2024,2025,2026],'Todos')
    s=d.loc[d.anio.isin(a)]
    conteo=s.groupby('anio').size().reindex(a,fill_value=0)
    assert conteo.to_dict()=={2024:1,2026:2}
