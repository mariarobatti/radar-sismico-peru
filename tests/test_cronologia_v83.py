import pandas as pd
from src.modulos.cronologia import fecha_iso, preparar_cronologia, texto_magnitud_maxima

def datos():
    return pd.DataFrame({'fecha_utc':['1552-01-01','1784-05-13','1586-07-10'],
                         'departamento':['LIMA','AREQUIPA',None],
                         'ubicacion_epicentro':['Terrestre','Terrestre','Marítimo probable'],
                         'magnitud_mb':[5.0,7.8,7.7]})

def test_fecha_anterior_1677():
    assert fecha_iso('1552-01-01')=='1552-01-01'
    assert fecha_iso('1586-07-10 12:00:00')=='1586-07-10'
    assert fecha_iso('1552-02-30') is None

def test_cronologia_y_maximo():
    original=datos()
    d=preparar_cronologia(original,'magnitud_mb')
    assert d.iloc[0].Fecha=='01-01-1552'
    assert d.iloc[1].Registro=='Mayor magnitud'
    assert d.iloc[2].Lugar=='Marítimo probable'
    assert '13-05-1784' in texto_magnitud_maxima(d,'magnitud_mb','mb')
    assert 'AREQUIPA' in texto_magnitud_maxima(d,'magnitud_mb','mb')
    assert 'Registro' not in original.columns

def test_empate_y_consulta_vacia():
    original=datos()
    original.loc[0,'magnitud_mb']=7.8
    d=preparar_cronologia(original,'magnitud_mb')
    assert d.Registro.eq('Mayor magnitud').sum()==2
    texto=texto_magnitud_maxima(d,'magnitud_mb','mb')
    assert '2 eventos' in texto and '01-01-1552' in texto
    assert texto_magnitud_maxima(d.iloc[:0],'magnitud_mb','mb').startswith('No hay')
