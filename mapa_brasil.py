# Gera site/brasil.json (contorno dos estados para o mapa do painel) a partir da malha do IBGE.
# Roda uma vez só; o arquivo gerado fica no repositório. Uso: python3 mapa_brasil.py
import json, math, os, requests
AQUI = os.path.dirname(os.path.abspath(__file__))
URL = 'https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?formato=application/vnd.geo%2Bjson&qualidade=minima&intrarregiao=UF'
COD = {'11': 'RO', '12': 'AC', '13': 'AM', '14': 'RR', '15': 'PA', '16': 'AP', '17': 'TO', '21': 'MA', '22': 'PI', '23': 'CE', '24': 'RN', '25': 'PB', '26': 'PE',
       '27': 'AL', '28': 'SE', '29': 'BA', '31': 'MG', '32': 'ES', '33': 'RJ', '35': 'SP', '41': 'PR', '42': 'SC', '43': 'RS', '50': 'MS', '51': 'MT', '52': 'GO', '53': 'DF'}
g = requests.get(URL, timeout=120).json()
polis = lambda f: f['geometry']['coordinates'] if f['geometry']['type'] == 'MultiPolygon' else [f['geometry']['coordinates']]
pts = [p for f in g['features'] for po in polis(f) for r in po for p in r]
lon0, lon1 = min(p[0] for p in pts), max(p[0] for p in pts); lat0, lat1 = min(p[1] for p in pts), max(p[1] for p in pts)
W = 600; c = math.cos(math.radians((lat0 + lat1) / 2)); k = W / ((lon1 - lon0) * c); Hh = round((lat1 - lat0) * k)
xy = lambda p: (round((p[0] - lon0) * c * k, 1), round((lat1 - p[1]) * k, 1))
def area_c(r):
    a = cx = cy = 0
    for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]):
        f = x0 * y1 - x1 * y0; a += f; cx += (x0 + x1) * f; cy += (y0 + y1) * f
    return abs(a) / 2, ((cx / (3 * a), cy / (3 * a)) if a else r[0])
uf = {}
for f in g['features']:
    d = ''; maior = (0, None)
    for po in polis(f):
        for i, r in enumerate(po):
            q = []
            for p in map(xy, r):
                if not q or q[-1] != p: q.append(p)
            if len(q) < 3: continue
            d += 'M' + 'L'.join(f'{x:g},{y:g}' for x, y in q) + 'Z'
            if i == 0:
                a, ce = area_c(q)
                if a > maior[0]: maior = (a, ce)
    uf[COD[f['properties']['codarea']]] = {'d': d, 'c': [round(maior[1][0], 1), round(maior[1][1], 1)]}
json.dump({'vb': [W, Hh], 'uf': uf}, open(os.path.join(AQUI, 'site', 'brasil.json'), 'w'), separators=(',', ':'))
print('estados', len(uf), 'tamanho', os.path.getsize(os.path.join(AQUI, 'site', 'brasil.json')))
