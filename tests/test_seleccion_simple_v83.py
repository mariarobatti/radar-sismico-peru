from src.modulos.seleccion import resolver_seleccion_simple,filtrar_bandas
import pandas as pd

def test_todos_seleccion_simple():
    assert resolver_seleccion_simple('Todos',[2024,2025,2026],'Todos')==[2024,2025,2026]

def test_unico_y_desconocido():
    assert resolver_seleccion_simple(2025,[2024,2025,2026],'Todos')==[2025]
    assert resolver_seleccion_simple(2023,[2024,2025,2026],'Todos')==[]

def test_magnitud_simple():
    d=pd.DataFrame({'magnitud':[3.2,4.5,4.9,5.]})
    bandas=resolver_seleccion_simple(9,[6,7,8,9,10],'Todas')
    assert filtrar_bandas(d,'magnitud',bandas).index.tolist()==[1,2]
