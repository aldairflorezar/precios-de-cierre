"""Baja los cierres diarios de una lista fija de productos y escribe precios.json (últimos 12 meses, ajustados por dividendos).

Si un producto falla, conserva lo que ya había de él. Si fallan muchos a la vez, no escribe nada y termina con error.
Uso: python3 precios.py
"""
import datetime
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ARCHIVO = Path(__file__).with_name('precios.json')
BVC = ('CIBEST PFCIBEST BOGOTA PFDAVIGRP GRUPOAVAL PFAVAL CORFICOLCF GRUPOSURA PFGRUPSURA GRUPOARGOS BVC ISA GEB CELSIA PROMIGAS TERPEL '
       'MINEROS CEMARGOS EXITO NUTRESA ICOLCAP PEI').split()
EEUU = ('SPY VTI QQQ DIA IWM SCHD VIG VT ACWI VXUS VWO VGK EWJ MCHI INDA EWZ XLK XLF XLV XLE XLP XLI XLU VNQ SGOV SHY IEF TLT BND TIP LQD HYG '
        'EMB GLD IAU SLV USO COPX DBC IBIT ETHA AAPL GOOGL AMZN META AVGO TSM TSLA NFLX JPM V MA LLY JNJ WMT COST KO XOM EC CIB AVAL TGLS MELI NU').split()
OTROS = {'VOOCO': 'VOO', 'BRK.B': 'BRK-B', 'NVDA': 'NVDA', 'MSFTCO': 'MSFT', 'SMHCO': 'SMH', 'ECO.CO': 'ECOPETROL.CL',
         'IB01CO': 'IB01.L', 'ISACCO': 'ISAC.L', 'IUITCO': 'IUIT.L', 'SGLDCO': 'SGLD.L', 'SPXSCO': 'SPXS.L'}
LISTA = {**{k: k + '.CL' for k in BVC}, **{k: k for k in EEUU}, **OTROS}


def pide(y):
    for intento in range(5):
        try:
            u = f'https://query{1 + intento % 2}.finance.yahoo.com/v8/finance/chart/{y}?range=1y&interval=1d'
            q = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
            return json.load(urllib.request.urlopen(q, timeout=20))['chart']['result'][0]
        except Exception:
            if intento == 4:
                raise
            time.sleep(3 * (intento + 1))


def cierres(y):
    """{día: cierre}. Sin el día en curso si la bolsa sigue abierta, ni días sin negocios, ni precios sueltos imposibles."""
    r = pide(y)
    m, z = r['meta'], r['meta']['gmtoffset']
    assert m['currency'] == ('COP' if y.endswith('.CL') else 'USD'), (y, m['currency'])
    dia = lambda t: time.strftime('%Y-%m-%d', time.gmtime(t + z))
    fin = dia(m['regularMarketTime'])
    abierta = fin == dia(time.time()) and time.time() < m['currentTradingPeriod']['regular']['end']
    q, out, u = r['indicators']['quote'][0], [], None
    for t, cl, a, v in zip(r['timestamp'], q['close'], r['indicators']['adjclose'][0]['adjclose'], q['volume']):
        if a and a > 0 and dia(t) < fin and (v or cl != u):
            out.append((dia(t), a))
            u = cl
    if not abierta:
        out.append((fin, float(m['regularMarketPrice'])))
    # un día salta más de 15 % y al siguiente vuelve a donde estaba: error de la fuente
    malo = lambda x, y, z: min(abs(y / x - 1), abs(y / z - 1)) > .15 and (y > x) == (y > z) and abs(z / x - 1) < abs(y / x - 1) / 2
    out = dict(v for i, v in enumerate(out) if not (0 < i < len(out) - 1 and malo(out[i - 1][1], v[1], out[i + 1][1])))
    assert len(out) > 20, (y, len(out))
    return out


def intenta(par):
    try:
        return par[0], cierres(par[1]), None
    except Exception as e:
        return par[0], None, repr(e)[:160]


def main():
    viejo = json.loads(ARCHIVO.read_text(encoding='utf8')) if ARCHIVO.exists() else {'d': [], 's': {}}
    antes = {k: {d: float(x) for d, x in zip(viejo['d'], v.split(',')) if x} for k, v in viejo['s'].items() if k in LISTA}
    with ThreadPoolExecutor(4) as p:
        R = list(p.map(intenta, LISTA.items()))
    fallas = {k: e for k, _, e in R if e}
    for k, e in fallas.items():
        print('sin respuesta:', k, e, '(se conserva lo anterior)' if k in antes else '')
    if len(fallas) > len(LISTA) * .3:
        sys.exit(f'Fallaron {len(fallas)} de {len(LISTA)}: no se cambia nada.')
    S = {**antes, **{k: v for k, v, e in R if not e}}
    limite = (datetime.date.today() - datetime.timedelta(days=370)).isoformat()
    dias = sorted({d for v in S.values() for d in v if d >= limite})
    n = lambda x: '' if x is None else f'{float(f"{x:.6g}"):.10g}'
    S = {k: ','.join(n(S[k].get(d)) for d in dias) for k in LISTA if k in S}
    if dias == viejo['d'] and S == viejo['s']:
        print('Sin cambios.')
        return
    hecho = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
    ARCHIVO.write_text(json.dumps({'hecho': hecho, 'd': dias, 's': S}, separators=(',', ':')) + '\n', encoding='utf8')
    print(f'{len(S)} productos, {len(dias)} días, hasta {dias[-1]}.')


if __name__ == '__main__':
    main()
