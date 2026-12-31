"""Lee la inflación oficial (IPC, total nacional) en el anexo de Excel que publica el DANE y escribe inflacion.json.

Si el DANE no responde o el archivo cambia de forma, conserva lo que ya había.
Uso: python3 inflacion.py [--revisa]   (--revisa lee el DANE aunque ya esté al día)
"""
import datetime
import json
import re
import sys
import urllib.error
import urllib.request
import zipfile
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree

ARCHIVO = Path(__file__).with_name('inflacion.json')
MES = 'ene feb mar abr may jun jul ago sep oct nov dic'.split()
LARGO = 'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split()
N = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'


def baja(a, m):
    """El anexo de ese mes, o None si aún no se ha publicado."""
    x = f'{MES[m - 1]}{a}'
    q = urllib.request.Request(f'https://www.dane.gov.co/files/operaciones/IPC/{x}/anex-IPC-{x}.xlsx', headers={'User-Agent': 'Mozilla/5.0'})
    try:
        b = urllib.request.urlopen(q, timeout=60).read(20_000_000)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    return b if b[:2] == b'PK' else None


def hojas(b):
    """{nombre: filas}, con las celdas vacías fuera."""
    z = zipfile.ZipFile(BytesIO(b))
    xml = lambda n: ElementTree.fromstring(z.read(n))
    txt = [''.join(t.text or '' for t in s.iter(N + 't')) for s in xml('xl/sharedStrings.xml')]
    ruta = {r.get('Id'): r.get('Target').lstrip('/').removeprefix('xl/') for r in xml('xl/_rels/workbook.xml.rels')}
    out = {}
    for s in xml('xl/workbook.xml').iter(N + 'sheet'):
        filas = []
        for r in xml('xl/' + ruta[s.get(R)]).iter(N + 'row'):
            v = [(c.get('t'), c.find(N + 'v')) for c in r]
            filas.append([txt[int(x.text)].strip() if t == 's' else x.text.strip() for t, x in v if x is not None and x.text])
        out[s.get('name').strip()] = [f for f in filas if f]
    return out


def lee(b, a, m):
    """{año: variación anual} de ese mes, comprobada contra otra hoja del mismo archivo."""
    H = hojas(b)
    uno = H['1']
    cab = ' '.join(' '.join(f) for f in uno[:5]).lower()
    assert 'variación mensual, año corrido y anual' in cab and 'total ipc' in cab and LARGO[m - 1] in cab, cab[:200]
    V = {f[0]: round(float(f[3]), 2) for f in uno if len(f) == 4 and re.fullmatch(r'20\d\d', f[0])}
    assert len(V) >= 5 and str(a) in V and all(-5 < v < 40 for v in V.values()), V
    seis = H['6']
    assert 'variación anual' in seis[0][0].lower(), seis[0]
    total = next(f for f in seis if f[0] == 'Total IPC')
    assert round(float(total[-1]), 2) == V[str(a)], (total[-1], V[str(a)])
    return V


def main():
    o = json.loads(ARCHIVO.read_text(encoding='utf8')) if ARCHIVO.exists() else {'a': {}, 'u': None}
    hoy = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5))).date()
    ult = (hoy.year - (hoy.month == 1), (hoy.month - 2) % 12 + 1)     # el mes que acaba de terminar
    if '--revisa' not in sys.argv and o['u'] and o['u']['m'] == '%d-%02d' % ult and str(ult[0] - 1) in o['a']:
        return print('Al día.')
    antes = json.dumps(o)
    a, m = ult
    for _ in range(3):                                               # el más reciente publicado
        if b := baja(a, m):
            V = lee(b, a, m)
            if not o['u'] or o['u']['m'] <= '%d-%02d' % (a, m):
                o['u'] = {'m': '%d-%02d' % (a, m), 'v': V[str(a)]}
            if m == 12:
                o['a'].update(V)
            break
        a, m = a - (m == 1), (m - 2) % 12 + 1
    ya = int(o['u']['m'][:4]) - 1 if o['u'] else a - 1               # el último cierre de año que debe estar
    if str(ya) not in o['a'] and (b := baja(ya, 12)):
        o['a'].update(lee(b, ya, 12))
    assert o['u'] and o['a'], 'El DANE no respondió como se esperaba.'
    if json.dumps(o) == antes:
        return print('Sin cambios. Leído del DANE:', o['u'])
    o = {'a': dict(sorted(o['a'].items())), 'u': o['u']}
    ARCHIVO.write_text(json.dumps(o, separators=(',', ':')) + '\n', encoding='utf8')
    print('Inflación:', o['u'], 'años cerrados hasta', max(o['a']))


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        sys.exit(f'No se cambia nada: {e!r}'[:400])
