import pandas as pd
from src.modulos.seleccion import seleccionar_eventos


def datos():
    return pd.DataFrame({'anio':[2025, 2025, 2026, 2026],
                         'magnitud':[4.,6.,7.,5.],
                         'profundidad_km':[69.,70.,300.,20.],
                         'ubicacion_epicentro':['Terrestre','Marítimo','Terrestre','Por determinar'],
                         'estado_integracion':['Solo catálogo','Solo catálogo','Solo catálogo','Reporte incorporado provisionalmente']})


def test_periodo_magnitud_interseccion():
    d = datos()
    r = seleccionar_eventos(d, (2025,2025), (6.,8.))
    assert r.index.tolist() == [1]
    assert 'categoria' not in d.columns


def test_limites_profundidad():
    r = seleccionar_eventos(datos(), (2025,2026), (0.,10.))
    assert r.categoria.tolist() == ['Superficial','Intermedio','Profundo']


def test_provisional_y_ubicacion():
    r = seleccionar_eventos(datos(), (2025,2026), (0.,10.), zona='Por determinar')
    assert r.empty
    r = seleccionar_eventos(datos(), (2025,2026), (0.,10.), zona='Por determinar', incluir=True)
    assert r.index.tolist() == [3]


def test_seleccion_vacia():
    r = seleccionar_eventos(datos(), (2020,2020), (0.,10.))
    assert r.empty
