import pandas as pd
from src.modulos.seleccion import filtrar_tramo_magnitud,resumen_ubicacion,seleccionar_eventos

def test_tramos_sin_solapamiento():
    d=pd.DataFrame({'magnitud':[3.,4.49,4.5,5.99,6.,8.4]})
    assert filtrar_tramo_magnitud(d,'M < 4.5').index.tolist()==[0,1]
    assert filtrar_tramo_magnitud(d,'4.5 ≤ M < 6').index.tolist()==[2,3]
    assert filtrar_tramo_magnitud(d,'M ≥ 6').index.tolist()==[4,5]
    assert len(filtrar_tramo_magnitud(d,'Todas'))==6

def test_ubicaciones_porcentaje_y_nulos():
    d=pd.DataFrame({'ubicacion_epicentro':['Terrestre','Marítimo','Marítimo probable','Por determinar',None]})
    assert resumen_ubicacion(d)==(20.,40.,40.)
    assert resumen_ubicacion(d.iloc[:0])==(0.,0.,0.)

def test_filtros_acumulados():
    d=pd.DataFrame({'anio':[2025,2026,2026,2026], 'magnitud':[6.,4.5,5.,6.], 'profundidad_km':[20,10,100,10], 'ubicacion_epicentro':['Terrestre']*4,'estado_integracion':['Solo catálogo']*4})
    base=seleccionar_eventos(d,(2026,2026),(4.,6.),'Superficial','Terrestre',True)
    assert filtrar_tramo_magnitud(base,'4.5 ≤ M < 6').index.tolist()==[1]
