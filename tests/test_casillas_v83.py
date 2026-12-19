from src.modulos.seleccion import seleccion_confirmada,resumen_casillas

def test_todos_incluye_nuevas_opciones():
    assert seleccion_confirmada(None,[2024,2025,2026,2027])==[2024,2025,2026,2027]

def test_aplicado_no_confunde_vacio_con_todos():
    assert seleccion_confirmada([], [2024,2025,2026])==[]
    assert seleccion_confirmada([2024,2026], [2024,2025,2026])==[2024,2026]
    assert seleccion_confirmada([2023,2026], [2024,2025,2026])==[2026]

def test_resumen_compacto():
    opciones=[2026,2025,2024,2022]
    assert resumen_casillas(opciones,opciones,'Todos')=='Todos'
    assert resumen_casillas([2026,2025,2022],opciones,'Todos')=='3 seleccionados'
    assert resumen_casillas([2026],opciones,'Todos')=='2026'
    assert resumen_casillas([],opciones,'Todos')=='Sin selección'
