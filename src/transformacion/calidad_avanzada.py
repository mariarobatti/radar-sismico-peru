"""Diagnóstico estadístico, trazabilidad y optimización sin alterar datos fuente."""
from pathlib import Path
from time import perf_counter
import json
import tempfile
import pandas as pd
import numpy as np

RAIZ = Path(__file__).resolve().parents[2]
DATOS = RAIZ / 'datos' / 'procesados'


def diagnosticar(df):
    n = len(df)
    return pd.DataFrame({'campo': df.columns, 'tipo': df.dtypes.astype(str).values,
                         'nulos': df.isna().sum().values,
                         'completitud_pct': (100 * df.notna().mean()).values,
                         'unicos': df.nunique().values})


def atipicos(df):
    detalle = []
    resumen = []
    for campo in ('magnitud', 'profundidad_km'):
        x = pd.to_numeric(df[campo], errors='coerce').replace([np.inf, -np.inf], np.nan)
        q1, q3 = x.quantile([.25, .75])
        iqr = q3-q1
        media, sd = x.mean(), x.std(ddof=0)
        z = (x-media)/sd if pd.notna(sd) and sd > 0 else pd.Series(np.nan,index=x.index)
        flag_iqr = ((x < q1-1.5*iqr) | (x > q3+1.5*iqr)).fillna(False)
        flag_z = z.abs().gt(3).fillna(False)
        mask = flag_iqr | flag_z
        cols = [c for c in ('id_evento','codigo','fecha_hora_local','latitud','longitud','magnitud','profundidad_km') if c in df]
        t = df.loc[mask,cols].copy()
        t['campo_evaluado'] = campo
        t['valor'] = x[mask]
        t['iqr_atipico'] = flag_iqr[mask]
        t['zscore_atipico'] = flag_z[mask]
        t['zscore'] = z[mask]
        detalle.append(t)
        resumen.append({'campo':campo,'evaluados':int(x.notna().sum()),'faltantes':int(x.isna().sum()),'limite_inferior_iqr':float(q1-1.5*iqr),'limite_superior_iqr':float(q3+1.5*iqr),'atipicos_iqr':int(flag_iqr.sum()),'atipicos_zscore':int(flag_z.sum()),'atipicos_union':int(mask.sum())})
    return pd.DataFrame(resumen), pd.concat(detalle,ignore_index=True)


def verificar_columna(original, resultado):
    """Comprueba posiciones nulas y valores presentes sin exigir el mismo tipo."""
    pd.testing.assert_index_equal(original.index, resultado.index)
    nulos = original.isna()
    pd.testing.assert_series_equal(nulos, resultado.isna(), check_dtype=False)
    pd.testing.assert_series_equal(
        original.loc[~nulos].astype(object),
        resultado.loc[~nulos].astype(object),
        check_dtype=False, check_exact=True, check_categorical=False
    )


def optimizar(df):
    # Categorías para textos repetidos; no reducir precisión de coordenadas.
    salida = df.copy()
    cambios = []
    for c in df.columns:
        s = df[c]
        antes = int(s.memory_usage(index=False,deep=True))
        if (pd.api.types.is_string_dtype(s.dtype) or s.dtype == object) and len(s) and s.nunique(dropna=True) / len(s) <= .20:
            nuevo = s.astype('category')
        elif pd.api.types.is_integer_dtype(s.dtype) and not pd.api.types.is_bool_dtype(s.dtype):
            nuevo = pd.to_numeric(s,downcast='integer')
        else:
            continue
        despues = int(nuevo.memory_usage(index=False,deep=True))
        if despues < antes:
            # Verificar valores y nulos antes de aceptar el cambio de representación.
            verificar_columna(s, nuevo)
            salida[c] = nuevo
            cambios.append({'campo':c,'tipo_antes':str(s.dtype),'tipo_despues':str(nuevo.dtype),'bytes_antes':antes,'bytes_despues':despues})
    return salida, pd.DataFrame(cambios,columns=['campo','tipo_antes','tipo_despues','bytes_antes','bytes_despues'])


def comparar_pendientes(control, eventos, reportes):
    pendientes = control.loc[control.estado_integracion.isin(['Coincidencia multiple','Requiere revision','Conflicto de asignacion'])].copy()
    # Usar candidatos ya registrados por el integrador, sin cambiar su decisión.
    if not {'codigo','ids_cercanos'}.issubset(pendientes.columns) or 'id_evento' not in eventos or 'codigo' not in reportes:
        raise ValueError('No se encuentran las claves de trazabilidad esperadas; revisar columnas de integración.')
    import re
    campos = ['fecha_hora_utc','latitud','longitud','magnitud','profundidad_km']
    e = eventos.dropna(subset=['id_evento']).set_index('id_evento')
    r = reportes.dropna(subset=['codigo']).set_index('codigo')
    if not e.index.is_unique or not r.index.is_unique:
        raise ValueError("Claves duplicadas en candidatos o reportes.")
    filas = []
    for _, p in pendientes.iterrows():
        ids = list(dict.fromkeys(re.findall(r'INS-\d+',str(p.ids_cercanos)))) or [None]
        for i in ids:
            f = {'codigo':p.codigo,'id_candidato':i,'estado_integracion':p.estado_integracion,'candidato_disponible':i in e.index,'reporte_disponible':p.codigo in r.index}
            for c in campos:
                a = e.at[i,c] if i in e.index and c in e else None
                b = r.at[p.codigo,c] if p.codigo in r.index and c in r else None
                f[c+'_catalogo'] = a
                f[c+'_reporte'] = b
                if pd.isna(a) or pd.isna(b):
                    dif = None
                elif c == 'fecha_hora_utc':
                    dif = abs((pd.to_datetime(a,utc=True)-pd.to_datetime(b,utc=True)).total_seconds())
                else:
                    dif = abs(float(a)-float(b))
                f['dif_'+('segundos' if c=='fecha_hora_utc' else c)] = dif
            filas.append(f)
    return pd.DataFrame(filas), len(pendientes)


def ejecutar():
    inicio = perf_counter()
    base = pd.read_parquet(DATOS/'sismos_enriquecidos.parquet')
    instrumental = pd.read_parquet(DATOS/'sismos_instrumentales.parquet')
    reportes = pd.read_parquet(DATOS/'reportes_sismicos.parquet')
    control = pd.read_parquet(DATOS/'control_integracion.parquet')
    if len(base) != len(instrumental):
        raise ValueError('El enriquecimiento no coincide con la base instrumental; ejecutar Bloque A.')
    if 'id_evento' in base and 'id_evento' in instrumental:
        pd.testing.assert_series_equal(base.id_evento.reset_index(drop=True), instrumental.id_evento.reset_index(drop=True),check_dtype=False)
    # El diagnóstico estadístico excluye reportes provisionales.
    catalogo = base.loc[base.estado_integracion.ne('Reporte incorporado provisionalmente')] if 'estado_integracion' in base else base
    diag = diagnosticar(base)
    resumen, detalle = atipicos(catalogo)
    comparacion, n_pend = comparar_pendientes(control,instrumental,reportes)
    t = perf_counter()
    optimizada, cambios = optimizar(base)
    segundos_opt = perf_counter()-t
    antes = int(base.memory_usage(deep=True).sum())
    despues = int(optimizada.memory_usage(deep=True).sum())
    met = {'registros_antes':len(base),'registros_despues':len(optimizada),'catalogo_evaluado_outliers':len(catalogo),'pendientes':n_pend,'candidatos_detallados':len(comparacion),'memoria_antes_bytes':antes,'memoria_despues_bytes':despues,'reduccion_pct':round(100*(antes-despues)/antes,2) if antes else 0,'segundos_optimizacion':round(segundos_opt,4),'duplicados_exactos':int(base.duplicated().sum())}
    with tempfile.TemporaryDirectory(dir=DATOS) as tmp:
        p = Path(tmp)
        for nombre, tabla in [('diagnostico_avanzado',diag),('resumen_atipicos',resumen),('detalle_atipicos',detalle),('revision_candidatos',comparacion),('control_memoria',cambios),('sismos_optimizados',optimizada)]:
            tabla.to_parquet(p/f'{nombre}.parquet',index=False)
        lectura = pd.read_parquet(p/'sismos_optimizados.parquet')
        pd.testing.assert_index_equal(base.columns, lectura.columns)
        if len(base) != len(lectura):
            raise ValueError('La cantidad de registros cambio al guardar Parquet.')
        for campo in base.columns:
            verificar_columna(base[campo].reset_index(drop=True), lectura[campo].reset_index(drop=True))
        met['archivo_antes_bytes'] = (DATOS/'sismos_enriquecidos.parquet').stat().st_size
        met['archivo_despues_bytes'] = (p/'sismos_optimizados.parquet').stat().st_size
        met['segundos_total'] = round(perf_counter()-inicio,3)
        (p/'control_avanzado.json').write_text(json.dumps(met,ensure_ascii=False,indent=2),encoding='utf-8')
        for archivo in p.iterdir():
            archivo.replace(DATOS/archivo.name)
    print('RESUMEN DE VALORES ATIPICOS (NO ELIMINADOS)')
    print(resumen.to_string(index=False))
    print('\nCONTROL DE CALIDAD Y OPTIMIZACION')
    print(json.dumps(met,ensure_ascii=False,indent=2))
    print('Bloque B: diagnostico y optimizacion de memoria completados.')


if __name__ == '__main__':
    ejecutar()
