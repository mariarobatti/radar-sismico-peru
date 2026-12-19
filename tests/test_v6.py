import pandas as pd
import pytest
from src.ingesta.api_reportes_anual import convertir_reportes, comparar_con_web
from src.transformacion.calidad_avanzada import atipicos, optimizar, verificar_columna
from src.transformacion.validacion import validar_fuente
from src.transformacion.evidencias import construir_evidencias
from src.pipeline import ejecutar_ingesta


def reporte(codigo='2026-0001', magnitud='4.5'):
    return dict(codigo=codigo, magnitud=magnitud, fecha_local='2026-01-01T00:00:00.000Z', hora_local='1970-01-01T05:20:25.000Z', referencia='Referencia de prueba')


@pytest.mark.parametrize('m,esperado', [('4.4','Verde'),('4.5','Amarillo'),('5.99','Amarillo'),('6.0','Rojo')])
def test_semaforo(m, esperado):
    assert convertir_reportes([reporte(magnitud=m)], 2026).semaforo.iloc[0] == esperado


def test_fecha_local():
    assert convertir_reportes([reporte()], 2026).fecha_hora_local.iloc[0] == '01/01/2026 05:20:25'


def test_api_duplicados():
    with pytest.raises(ValueError):
        convertir_reportes([reporte(), reporte()], 2026)


def test_api_cobertura():
    anterior = convertir_reportes([reporte(), reporte('2026-0002')], 2026)
    with pytest.raises(ValueError):
        comparar_con_web(anterior.iloc[:1], anterior)


def test_api_cambio_magnitud():
    anterior = convertir_reportes([reporte()], 2026)
    with pytest.raises(ValueError):
        comparar_con_web(convertir_reportes([reporte(magnitud='4.6')], 2026), anterior)


def test_api_incremento():
    anterior = convertir_reportes([reporte()], 2026)
    nuevo = convertir_reportes([reporte(), reporte('2026-0002')], 2026)
    assert comparar_con_web(nuevo, anterior) == 1


def test_atipico_se_conserva():
    d = pd.DataFrame({'magnitud':[4.0]*20+[8.4], 'profundidad_km':[30]*20+[600]})
    anterior = d.copy()
    _, detalle = atipicos(d)
    assert 8.4 in detalle.magnitud.values
    pd.testing.assert_frame_equal(d, anterior)


def test_optimizacion_preserva_nulos():
    d = pd.DataFrame({'texto':['Perú']*50+[pd.NA], 'entero':range(51)})
    resultado, _ = optimizar(d)
    for c in d:
        verificar_columna(d[c], resultado[c])
    assert len(resultado)==len(d)


def test_rechazo_coordenadas_globales():
    fecha = pd.Timestamp('2026-01-01', tz='UTC')
    d = pd.DataFrame({'fecha_hora_utc':[fecha,fecha], 'fecha_hora_local':[fecha,fecha], 'latitud':[-22.78,100], 'longitud':[-70,-70], 'magnitud':[7.1,4], 'profundidad_km':[20,20]})
    aceptados, rechazados = validar_fuente(d,'instrumental')
    assert aceptados.latitud.tolist()==[-22.78]
    assert rechazados.latitud.tolist()==[100]


def test_evidencias_motivos():
    original = pd.DataFrame({'a':[1,1,None]})
    aceptados = pd.DataFrame({'observaciones':['Motivo A; Motivo B','']})
    rechazados = pd.DataFrame({'motivo_rechazo':['Motivo C']})
    tablas = construir_evidencias({'x':original},{'x':original},{'x':aceptados},{'x':rechazados})
    assert tablas['Resumen'].duplicados_exactos.tolist()==[1,1]
    assert set(tablas['Motivos'].motivo)=={'Motivo A','Motivo B','Motivo C'}


def test_fuentes_locales():
    fuentes = ejecutar_ingesta(False)
    assert set(fuentes)=={'historico','instrumental','arcgis','web_scraping','censis'}
    assert all(len(d)>0 for d in fuentes.values())
    assert set(fuentes['web_scraping'].codigo)==set(fuentes['censis'].codigos)
