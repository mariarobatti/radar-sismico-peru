"""Enriquecimiento territorial IGP-INEI. No modifica los datos originales."""
from pathlib import Path
from time import perf_counter
import json
import tempfile
import pandas as pd
import geopandas as gpd
from src.transformacion.ubicacion import clasificar

RAIZ = Path(__file__).resolve().parents[2]
INEI = RAIZ / 'datos/originales/inei'
SALIDA = RAIZ / 'datos/procesados'
DOC = RAIZ / 'documentacion'
ANIOS = list(range(2018, 2027))


def leer_inei(archivo_excel, archivo_geo):
    bruto = pd.read_excel(archivo_excel, header=None, dtype={0: str})
    if list(bruto.iloc[4, 2:11]) != ANIOS:
        raise ValueError('Revisar cabecera de años del Excel INEI.')
    p = bruto.loc[bruto[0].str.fullmatch(r'\d{6}', na=False)].iloc[:, :11].copy()
    p.columns = ['ubigeo', 'nombre_inei'] + [f'poblacion_{a}' for a in ANIOS]
    if p.ubigeo.duplicated().any():
        raise ValueError('UBIGEO duplicados en población.')
    p['nivel'] = 'Distrito'
    p.loc[p.ubigeo.str.endswith('00'), 'nivel'] = 'Provincia'
    p.loc[p.ubigeo.str.endswith('0000'), 'nivel'] = 'Departamento'
    p.loc[p.ubigeo.eq('000000'), 'nivel'] = 'Nacional'
    for a in ANIOS:
        c = f'poblacion_{a}'
        p[c] = pd.to_numeric(p[c], errors='coerce').astype('Int64')
        if p[c].dropna().lt(0).any():
            raise ValueError(f'Población negativa: {a}')
    d = p.loc[p.nivel.eq('Distrito')].copy()
    g = gpd.read_file(archivo_geo, layer='DISTRITO')[['ubigeo','nombdep','nombprov','nombdist','geometry']]
    g = g.rename(columns={'nombdep':'departamento','nombprov':'provincia','nombdist':'distrito'})
    g['ubigeo'] = g.ubigeo.astype('string')
    if g.crs is None or g.ubigeo.duplicated().any() or not g.ubigeo.str.fullmatch(r'\d{6}').fillna(False).all():
        raise ValueError('Cartografía sin CRS o UBIGEO válidos y únicos.')
    if g.geometry.isna().any() or g.geometry.is_empty.any() or not g.geometry.is_valid.all():
        raise ValueError('Geometrías inválidas: revisar fuente antes de continuar.')
    g = g.to_crs(4326)
    g['superficie_km2'] = g.to_crs(6933).area / 1e6
    maestro = d.merge(pd.DataFrame(g.drop(columns='geometry')), on='ubigeo', how='outer', validate='one_to_one', indicator=True)
    maestro['estado_inei'] = maestro.pop('_merge').map({'both':'Coincidente','left_only':'Sin cartografía','right_only':'Sin población'}).astype('string')
    maestro['densidad_poblacional_2026'] = maestro.poblacion_2026 / maestro.superficie_km2
    maestro['cod_departamento'] = maestro.ubigeo.str[:2]
    maestro['distrito'] = maestro.distrito.fillna(maestro.nombre_inei)
    nombres = p.set_index('ubigeo').nombre_inei
    maestro['departamento'] = maestro.departamento.fillna((maestro.cod_departamento + '0000').map(nombres))
    maestro['provincia'] = maestro.provincia.fillna((maestro.ubigeo.str[:4] + '00').map(nombres))
    deps = p.loc[p.nivel.eq('Departamento'), ['ubigeo','nombre_inei','poblacion_2026']].copy()
    deps['cod_departamento'] = deps.ubigeo.str[:2]
    return p, g, maestro, deps


def enriquecer(eventos, g, maestro):
    # Índice espacial: no recorrer todos los polígonos por cada evento.
    base = eventos.copy().reset_index(drop=True)
    nuevos = ['ubigeo','departamento','provincia','distrito','superficie_km2','poblacion_2026','densidad_poblacional_2026','estado_territorial','sismo_fuerte','cod_departamento']
    conflicto = set(nuevos) & set(base.columns)
    # Conservar columnas de origen si coinciden con nombres derivados.
    for c in conflicto:
        destino = f'{c}_origen'
        if destino in base.columns:
            raise ValueError(f'Columna de origen ya existe: {destino}')
        base = base.rename(columns={c:destino})
    lat = pd.to_numeric(base.latitud, errors='coerce')
    lon = pd.to_numeric(base.longitud, errors='coerce')
    validas = lat.between(-90,90) & lon.between(-180,180)
    puntos = gpd.GeoDataFrame(index=base.index[validas], geometry=gpd.points_from_xy(lon[validas], lat[validas]), crs=4326)
    cruce = gpd.sjoin(puntos, g[['ubigeo','geometry']], how='left', predicate='intersects')
    candidatos = cruce.dropna(subset=['ubigeo'])
    conteos = candidatos.groupby(level=0).size()
    unicos = candidatos.loc[~candidatos.index.duplicated(keep=False)]
    base['ubigeo'] = unicos.ubigeo.reindex(base.index).astype('string')
    base['estado_territorial'] = 'Fuera de polígonos INEI'
    base.loc[~validas, 'estado_territorial'] = 'Coordenadas inválidas'
    base.loc[base.ubigeo.notna(), 'estado_territorial'] = 'Asignado'
    base.loc[conteos[conteos.gt(1)].index, 'estado_territorial'] = 'Límite ambiguo'
    cols = ['ubigeo','departamento','provincia','distrito','superficie_km2','poblacion_2026','densidad_poblacional_2026','cod_departamento']
    base = base.merge(maestro[cols], on='ubigeo', how='left', validate='many_to_one', sort=False)
    base['sismo_fuerte'] = pd.to_numeric(base.magnitud,errors='coerce').astype('Float64').ge(6)
    if len(base) != len(eventos):
        raise ValueError('El cruce cambió la cantidad de eventos.')
    return base


def ejecutar():
    inicio = perf_counter()
    archivos = sorted((INEI/'poblacion').glob('*.xlsx'))
    if len(archivos) != 1:
        raise ValueError('Debe existir exactamente un Excel de población INEI.')
    p,g,m,deps = leer_inei(archivos[0], INEI/'cartografia/DISTRITO.gpkg')
    eventos = pd.read_parquet(SALIDA/'sismos_instrumentales.parquet')
    enriquecido = enriquecer(eventos,g,m)
    # Geometría departamental para mapas; simplificación solo visual.
    geo = g.assign(cod_departamento=g.ubigeo.str[:2]).dissolve(by='cod_departamento', as_index=False)[['cod_departamento','geometry']]
    geo.geometry = geo.geometry.simplify(0.005, preserve_topology=True)
    enriquecido = clasificar(enriquecido, geo, deps)
    historico = clasificar(enriquecer(pd.read_parquet(SALIDA/'sismos_historicos.parquet').assign(magnitud=pd.NA),g,m),geo,deps).drop(columns=['magnitud','sismo_fuerte'])
    reportes = clasificar(enriquecer(pd.read_parquet(SALIDA/'reportes_sismicos.parquet'),g,m),geo,deps)
    control = {'distritos_poblacion':int(p.nivel.eq('Distrito').sum()),'distritos_cartografia':len(g),
               'coincidentes':int(m.estado_inei.eq('Coincidente').sum()),'sin_cartografia':int(m.estado_inei.eq('Sin cartografía').sum()),
               'sin_poblacion':int(m.estado_inei.eq('Sin población').sum()),
               'nulos_poblacion_por_anio':{str(a):int(p.loc[p.nivel.eq('Distrito'), f'poblacion_{a}'].isna().sum()) for a in ANIOS},'eventos_originales':len(eventos),'eventos_enriquecidos':len(enriquecido),
               'estados_territoriales':enriquecido.estado_territorial.value_counts().to_dict(),
               'ubicacion_epicentro':enriquecido.ubicacion_epicentro.value_counts().to_dict(),
               'memoria_original_bytes':int(eventos.memory_usage(deep=True).sum()),'memoria_enriquecida_bytes':int(enriquecido.memory_usage(deep=True).sum())}
    SALIDA.mkdir(parents=True,exist_ok=True); DOC.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SALIDA) as tmp:
        t=Path(tmp)
        enriquecido.to_parquet(t/'sismos_enriquecidos.parquet',index=False)
        m.to_parquet(t/'distritos_inei.parquet',index=False)
        historico.to_parquet(t/'historico_geografico.parquet',index=False)
        reportes.to_parquet(t/'reportes_geograficos.parquet',index=False)
        deps.to_parquet(t/'departamentos_inei.parquet',index=False)
        (t/'departamentos.geojson').write_text(geo.to_json(drop_id=True),encoding='utf-8')
        for f in t.iterdir():
            f.replace(SALIDA/f.name)
    m.loc[m.estado_inei.ne('Coincidente')].to_csv(DOC/'observaciones_inei.csv',index=False,encoding='utf-8-sig')
    control['segundos'] = round(perf_counter()-inicio,3)
    (DOC/'control_enriquecimiento.json').write_text(json.dumps(control,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(control,ensure_ascii=False,indent=2))
    print('Enriquecimiento completado correctamente.')


if __name__ == '__main__':
    ejecutar()
