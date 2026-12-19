"""Controles reproducibles para sustentar las decisiones de transformación."""
import pandas as pd
from src.config import RUTA_DOCUMENTACION


def construir_evidencias(originales, limpias, aceptadas, rechazadas):
    resumen, campos, motivos = [], [], []
    for nombre, original in originales.items():
        limpio, valido, rechazado = limpias[nombre], aceptadas[nombre], rechazadas[nombre]
        for etapa, df in [('Original', original), ('Limpio', limpio)]:
            resumen.append(dict(fuente=nombre, etapa=etapa, registros=len(df), columnas=len(df.columns),
                                nulos=int(df.isna().sum().sum()), duplicados_exactos=int(df.duplicated().sum())))
            for c in df.columns:
                campos.append(dict(fuente=nombre, etapa=etapa, campo=c, tipo=str(df[c].dtype),
                                   nulos=int(df[c].isna().sum()), unicos=int(df[c].nunique())))
        for estado, df, campo in [('Observado', valido, 'observaciones'), ('Rechazado', rechazado, 'motivo_rechazo')]:
            if campo in df:
                valores = df[campo].fillna('').str.split('; ').explode()
                for motivo, cantidad in valores[valores.ne('')].value_counts().items():
                    motivos.append(dict(fuente=nombre, estado=estado, motivo=motivo, registros=int(cantidad)))
    return {'Resumen': pd.DataFrame(resumen), 'Campos': pd.DataFrame(campos), 'Motivos': pd.DataFrame(motivos)}


def guardar_evidencias(originales, limpias, aceptadas, rechazadas):
    tablas = construir_evidencias(originales, limpias, aceptadas, rechazadas)
    with pd.ExcelWriter(RUTA_DOCUMENTACION / 'diagnostico_v6.xlsx', engine='openpyxl') as escritor:
        for nombre, tabla in tablas.items():
            tabla.to_excel(escritor, sheet_name=nombre, index=False)
