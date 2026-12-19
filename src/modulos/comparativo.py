"""Interpretación reproducible de los conteos mensuales comparados."""
import pandas as pd

MESES_COMPLETOS = (
    'enero','febrero','marzo','abril','mayo','junio',
    'julio','agosto','septiembre','octubre','noviembre','diciembre'
)

def _num(n):
    return f'{int(n):,}'

def _sismos(n):
    return f'{_num(n)} {"sismo" if n==1 else "sismos"}'

def _mes_count(n):
    return f'{n} {"mes" if n==1 else "meses"}'

def _listar(items):
    if len(items)<=1:
        return items[0] if items else ''
    return ', '.join(items[:-1]) + ' y ' + items[-1]

def _meses(meses):
    return _listar([MESES_COMPLETOS[int(m)-1] for m in meses])

def _picos(s, anio, segundo=True):
    positivos=s[s.gt(0)]
    if positivos.empty:
        return f'En {anio} no se registraron sismos para los filtros seleccionados.'
    valores=sorted(positivos.unique(),reverse=True)
    mayor=int(valores[0])
    meses=positivos.index[positivos.eq(mayor)].tolist()
    if len(meses)==1 and segundo and len(valores)>1:
        siguiente=int(valores[1])
        segundos=positivos.index[positivos.eq(siguiente)].tolist()
        if len(segundos)<=3:
            return (f'Los meses con más sismos en {anio} fueron {_meses(meses)} '
                    f'({_sismos(mayor)}) y {_meses(segundos)} '
                    f'({_num(siguiente)} {"sismo" if siguiente==1 else "sismos"}{" por mes" if len(segundos)>1 else ""}).')
    if len(meses)==1:
        return f'En {anio}, el mes con más sismos fue {_meses(meses)}, con {_sismos(mayor)}.'
    return f'En {anio}, {_meses(meses)} fueron los meses con más sismos, con {_sismos(mayor)} cada mes.'

def interpretar_comparativo(t, y1, y2):
    """Usa exactamente los conteos de las barras, incluidos meses sin registros."""
    tabla=t.pivot_table(index='mes',columns='anio',values='Sismos',aggfunc='sum',fill_value=0)
    tabla=tabla.reindex(columns=[y1,y2],fill_value=0).sort_index()
    b,c=tabla[y1],tabla[y2]
    n1,n2=int(b.sum()),int(c.sum())
    dif=n2-n1
    if not n1 and not n2:
        return ('No se registraron sismos en ninguno de los años comparados con los filtros seleccionados.',)
    if dif==0:
        resumen=f'{y1} y {y2} registraron la misma cantidad de sismos durante el período consultado: {_sismos(n1)} cada año.'
        picos=_picos(b,y1,segundo=False)+' '+_picos(c,y2,segundo=False)
        mayores=int(c.gt(b).sum()); menores=int(c.lt(b).sum())
        detalle=(f'Aunque los totales coinciden, {y2} registró más sismos en {_mes_count(mayores)} y menos en {_mes_count(menores)}, respecto de {y1}.' if mayores or menores
                 else 'La cantidad de sismos también fue la misma en cada mes.')
        return (resumen,picos+' '+detalle)
    variacion=f", {'un aumento' if dif>0 else 'una disminución'} del {100*abs(dif)/n1:.2f} %" if n1 else ''
    resumen=(f'En {y2} se registraron {_sismos(n2)}, {_num(abs(dif))} {"más" if dif>0 else "menos"} que en {y1} '
             f'({_sismos(n1)}){variacion}.')
    anio_mayor=y2 if dif>0 else y1
    g=c if dif>0 else b
    picos=_picos(g,anio_mayor)
    delta=c-b
    max_delta=int(delta.abs().max())
    if max_delta>0:
        partes=[]
        for diferencia,anio_mas,anio_menos in ((max_delta,y2,y1),(-max_delta,y1,y2)):
            meses=delta.index[delta.eq(diferencia)].tolist()
            if meses:
                mes_texto=_meses(meses) if len(meses)<=3 else f'{len(meses)} meses'
                partes.append(f'en {mes_texto}, cuando {anio_mas} registró {_sismos(max_delta)} más que {anio_menos}'+(' en cada mes' if len(meses)>1 else ''))
        picos+=' La mayor diferencia entre ambos años se observó '+'; '.join(partes)+'.'
    return (resumen,picos)
