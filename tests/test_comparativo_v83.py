import pandas as pd
from src.modulos.comparativo import interpretar_comparativo

def tabla(a,b):
    return pd.DataFrame([{'anio':y,'mes':m,'Sismos':n}
        for y,serie in [(2025,a),(2026,b)] for m,n in enumerate(serie,1)])

def test_comparativo_aumento_y_picos():
    # Datos sintéticos: julio y agosto son los máximos y agosto la mayor diferencia.
    a=[80,70,80,60,70,60,80,70,80,60,70,11]
    b=[60,60,70,60,80,70,115,108,82,60,80,1]
    total,picos=interpretar_comparativo(tabla(a,b),2025,2026)
    assert str(sum(a)) in total and str(sum(b)) in total
    assert 'aumento' in total and 'julio (115 sismos) y agosto (108 sismos)' in picos
    assert '38 sismos más' in picos

def test_disminucion_identifica_picos_del_anio_con_mas_registros():
    total,picos=interpretar_comparativo(tabla([9,8,3],[2,3,4]),2025,2026)
    assert '11 menos' in total and 'disminución del 55.00 %' in total
    assert '2025' in picos and 'enero (9 sismos)' in picos

def test_empate_con_variacion_mensual():
    total,picos=interpretar_comparativo(tabla([3,1],[1,3]),2025,2026)
    assert 'misma cantidad' in total
    assert 'enero' in picos and 'febrero' in picos

def test_base_cero_y_consulta_vacia():
    total,picos=interpretar_comparativo(tabla([0,0],[0,4]),2025,2026)
    assert '4 más' in total and '%' not in total and 'febrero' in picos
    assert 'ninguno' in interpretar_comparativo(tabla([0,0],[0,0]),2025,2026)[0]

def test_empate_maximos():
    _,picos=interpretar_comparativo(tabla([1,1,1],[3,3,1]),2025,2026)
    assert 'enero y febrero fueron' in picos

def test_redaccion_neutral():
    total,picos=interpretar_comparativo(tabla([1,2],[3,4]),2025,2026)
    texto=total+' '+picos
    for frase in ['a favor','año base','período comparable','mayor conteo']:
        assert frase not in texto
    assert 'Los meses con más sismos' in picos

def test_diferencia_mensual_absoluta():
    total,picos=interpretar_comparativo(tabla([10,0,0],[0,6,6]),2025,2026)
    assert '2 más' in total and 'enero, cuando 2025 registró 10 sismos más' in picos
