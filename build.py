# raw/raw.json -> site/data.json (linhas granulares; a página recorta por período e calcula tudo)
import json, os, re, datetime as dt
AQUI = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(AQUI, 'metas.json')))
R = json.load(open(os.path.join(AQUI, 'raw', 'raw.json')))
TZ = dt.timezone(dt.timedelta(hours=-3))
act = lambda r, t: sum(float(a['value']) for a in r.get('actions', []) if a['action_type'] == t)

PAGS = {}  # nome da página -> endereço, imagem da primeira dobra (site/pags/<slug>.jpg) e tipo
def pagina(url):
    limpa = re.sub(r'[?#].*', '', url or '').rstrip('/')
    slug = limpa.split('/')[-1]
    yt = bool(re.search(r'(youtube\.com|youtu\.be)/', limpa))
    nome = 'Live no YouTube' if yt else CFG['paginas'].get(slug, slug or '—')
    if limpa and nome not in PAGS:
        img = 'pags/%s.jpg' % slug
        PAGS[nome] = {'url': re.sub(r'^https?://(www\.)?', '', limpa), 'href': limpa if limpa.startswith('http') else '',
                      'img': img if os.path.exists(os.path.join(AQUI, 'site', img)) else '', 'tipo': 'yt' if yt else 'lp'}
    return nome

# Criativo repetido: o mesmo código subido em lotes diferentes (a data entre colchetes muda) vira um só.
# Vídeo: une pelo código sem a data (o token da Meta não lê o arquivo de vídeo para comparar).
# Imagem: só une se for o mesmo arquivo (mesmo hash) — o mesmo número em outro lote pode ser outra arte.
SEMDATA = lambda n: re.sub(r'\[\d{8}\]', '', n)
EH_VIDEO = lambda n: bool(re.search(r'\[(VD|VID|VIDEO)\]', n, re.I))
def midia(c):
    oss = c.get('object_story_spec') or {}; af = c.get('asset_feed_spec') or {}
    vid = bool(c.get('video_id') or (oss.get('video_data') or {}).get('video_id') or af.get('videos'))
    hs = {c.get('image_hash'), (oss.get('link_data') or {}).get('image_hash')} | {x.get('hash') for x in (af.get('images') or [])}
    return vid, {h for h in hs if h}
tem_video, hashes = {}, {}
for a in R['ads']:
    vid, hs = midia(a.get('creative') or {})
    tem_video[a['name']] = tem_video.get(a['name'], False) or vid
    hashes.setdefault(a['name'], set()).update(hs)
por_base = {}
for n in sorted(set(hashes) | {r['ad_name'] for r in R['ins']}):
    por_base.setdefault(SEMDATA(n), []).append(n)
UNI = {}
for base, ns in por_base.items():
    if len(ns) < 2: continue
    if all(tem_video.get(n) or EH_VIDEO(n) for n in ns):
        for n in ns: UNI[n] = base
        continue
    comps = []  # imagens: junta os nomes que compartilham algum arquivo
    for n in ns:
        junta = [c for c in comps if any(hashes.get(n, set()) & hashes.get(m, set()) for m in c)]
        nova = [n] + [m for c in junta for m in c]
        comps = [c for c in comps if c not in junta] + [nova]
    multi = [c for c in comps if len(c) > 1]
    for c in multi:
        nome = base if len(multi) == 1 else base + '[' + '+'.join(sorted(re.search(r'\[(\d{4})\d{4}\]', m).group(1) for m in c)) + ']'
        for m in c: UNI[m] = nome
if R.get('anterior'): UNI = dict(R['anterior'].get('uni') or {})
uni = lambda n: UNI.get(n, n)

# anúncios: página de destino e miniatura
ad_pag, cre = {}, {}
for a in sorted(R['ads'], key=lambda a: a['name']):
    c = a.get('creative') or {}
    links = [u.get('website_url') for u in (c.get('asset_feed_spec') or {}).get('link_urls', [])]
    links += [((c.get('object_story_spec') or {}).get('link_data') or {}).get('link')]
    links = [l for l in links if l]
    ad_pag[a['id']] = pagina(links[0]) if links else '—'
    n = uni(a['name'])
    d = cre.setdefault(n, {'thumb': '', 'ativos': 0, 'anuncios': 0, 'ig': '', 'fb': '', 'nomes': []})
    if a['name'] not in d['nomes']: d['nomes'].append(a['name'])
    d['ig'] = d['ig'] or c.get('ig', ''); d['fb'] = d['fb'] or c.get('fb', '')
    d['thumb'] = d['thumb'] or c.get('thumb400') or c.get('thumbnail_url') or ''
    d['anuncios'] += 1; d['ativos'] += a.get('effective_status') == 'ACTIVE'
if R.get('anterior'):  # Meta não liberou /ads nesta rodada
    ad_pag, cre = dict(R['anterior']['ad_pag']), dict(R['anterior']['cre'])
    for k, v_ in (R['anterior'].get('pags') or {}).items(): PAGS.setdefault(k, v_)

camps, cidx = [], {}
def ci(id_, nome):
    if id_ not in cidx:
        cidx[id_] = len(camps)
        lp = re.search(r'LP (V\d+)', nome)
        camps.append({'id': id_, 'nome': nome, 'temp': 'Quente' if 'QUENTE' in nome else ('Frio' if 'FRIO' in nome else 'Sem tag'),
                      'lp': 'LP ' + lp.group(1) if lp else '—', 'teste': 'Página' if 'TESTE_PAGINA' in nome else ('Criativo' if 'TESTE_CRIATIVO' in nome else '')})
    return cidx[id_]
nomes = []; nidx = {}
def ni(n):
    if n not in nidx: nidx[n] = len(nomes); nomes.append(n)
    return nidx[n]
paginas = []; pidx = {}
def pi(p):
    if p not in pidx: pidx[p] = len(paginas); paginas.append(p)
    return pidx[p]
conj = []; jidx = {}
def ji(n):
    if n not in jidx: jidx[n] = len(conj); conj.append(n)
    return jidx[n]

md = []
for r in R['ins']:
    md.append([r['date_start'], ci(r['campaign_id'], r['campaign_name']), ni(uni(r['ad_name'])), pi(ad_pag.get(r['ad_id'], '—')), ji(r['adset_name']),
               round(float(r['spend']), 2), int(r['impressions']), int(r.get('inline_link_clicks', 0)), int(act(r, 'landing_page_view')), int(act(r, 'lead') + act(r, 'offsite_conversion.fb_pixel_lead'))])

# Estados: sigla, nome, região. O estado do lead vem do DDD do telefone; o da mídia, da região informada pela Meta.
import unicodedata
UFS = [['AC','Acre','Norte'],['AL','Alagoas','Nordeste'],['AP','Amapá','Norte'],['AM','Amazonas','Norte'],['BA','Bahia','Nordeste'],['CE','Ceará','Nordeste'],
       ['DF','Distrito Federal','Centro-Oeste'],['ES','Espírito Santo','Sudeste'],['GO','Goiás','Centro-Oeste'],['MA','Maranhão','Nordeste'],['MT','Mato Grosso','Centro-Oeste'],
       ['MS','Mato Grosso do Sul','Centro-Oeste'],['MG','Minas Gerais','Sudeste'],['PA','Pará','Norte'],['PB','Paraíba','Nordeste'],['PR','Paraná','Sul'],['PE','Pernambuco','Nordeste'],
       ['PI','Piauí','Nordeste'],['RJ','Rio de Janeiro','Sudeste'],['RN','Rio Grande do Norte','Nordeste'],['RS','Rio Grande do Sul','Sul'],['RO','Rondônia','Norte'],['RR','Roraima','Norte'],
       ['SC','Santa Catarina','Sul'],['SP','São Paulo','Sudeste'],['SE','Sergipe','Nordeste'],['TO','Tocantins','Norte']]
UFI = {u[0]: i for i, u in enumerate(UFS)}
DDD = {'SP': '11 12 13 14 15 16 17 18 19', 'RJ': '21 22 24', 'ES': '27 28', 'MG': '31 32 33 34 35 37 38', 'PR': '41 42 43 44 45 46', 'SC': '47 48 49', 'RS': '51 53 54 55',
       'DF': '61', 'GO': '62 64', 'TO': '63', 'MT': '65 66', 'MS': '67', 'AC': '68', 'RO': '69', 'BA': '71 73 74 75 77', 'SE': '79', 'PE': '81 87', 'AL': '82', 'PB': '83',
       'RN': '84', 'CE': '85 88', 'PI': '86 89', 'PA': '91 93 94', 'AM': '92 97', 'RR': '95', 'AP': '96', 'MA': '98 99'}
DDD_UF = {d: uf for uf, ds in DDD.items() for d in ds.split()}
def uf_tel(tel):
    d = re.sub(r'\D', '', tel or '')
    if len(d) >= 12 and d.startswith('55'): d = d[2:]
    d = d.lstrip('0')
    return UFI.get(DDD_UF.get(d[:2]), -1) if len(d) in (10, 11) else -1
sem_acento = lambda t: unicodedata.normalize('NFD', t).encode('ascii', 'ignore').decode().lower()
NOME_UF = {sem_acento(u[1]): i for i, u in enumerate(UFS)}; NOME_UF['federal district'] = UFI['DF']
def uf_meta(nome):
    n = sem_acento(nome or '').replace('(state)', '').replace('state of', '').strip()
    return NOME_UF.get(n, -1)
regd = {}
for r in R.get('reg', []):
    u = uf_meta(r.get('region'))
    if u < 0: continue
    x = regd.setdefault((r['date_start'], u), [0, 0, 0, 0])
    x[0] += float(r['spend']); x[1] += int(r['impressions']); x[2] += int(r.get('inline_link_clicks', 0)); x[3] += int(act(r, 'landing_page_view'))
reg = [[d, u, round(x[0], 2), x[1], x[2], x[3]] for (d, u), x in sorted(regd.items())]

FAIXAS = ['Menor que 100 mil por mês', '100 mil a 200 mil por mês', '200 mil a 499 mil por mês', '500 mil a 999 mil por mês',
          '1 milhão a 3 milhões por mês', '3 milhões a 6 milhões por mês', 'Maior que 6 milhões por mês']
v = lambda s, k: next((x['value'] for x in s['values'] if x['name'] == k), '')
nome_c = {c['nome']: i for i, c in enumerate(camps)}
# origem do lead pela UTM do formulário: mídia paga (Meta, Google) ou orgânico (link da bio, stories…), por perfil
origens = []; oidx = {}
def oi(nome, pago):
    if nome not in oidx: oidx[nome] = len(origens); origens.append([nome, pago])
    return oidx[nome]
ROT = {'link_bio': 'Link da bio', 'linkbio': 'Link da bio', 'bio': 'Link da bio', 'stories': 'Stories', 'story': 'Stories', 'feed': 'Feed', 'manychat': 'ManyChat',
       'whatsapp': 'WhatsApp', 'email': 'E-mail', 'youtube': 'YouTube', 'live': 'Live'}
def origem(s):
    src = v(s, 'utm_source').strip(); med = v(s, 'utm_medium').strip().lower(); cont = v(s, 'utm_content').strip(); sl = src.lower()
    if not src and not med: return oi('Sem UTM', 0)
    if med in ('paid', 'pago', 'cpc', 'ppc', 'ads'):
        if sl.startswith(('facebook', 'meta', 'fb', 'ig', 'instagram')): return oi('Meta Ads · página', 1)
        if 'google' in sl or sl in ('adwords', 'youtube'): return oi('Google Ads', 1)
        return oi((src or 'Outra mídia') + ' · pago', 1)
    nome = ROT.get(sl, src.replace('_', ' ').capitalize() or 'Outras origens')
    perfil = cont.replace('_', ' ') if cont and '{{' not in cont else ''
    return oi(nome + (' · ' + perfil if perfil else ''), 0)
seen = set(); leads = []; envios = 0
for s in sorted(R['subs'], key=lambda s: s['submittedAt']):
    t = dt.datetime.fromtimestamp(s['submittedAt'] / 1000, TZ)
    if t.date().isoformat() < CFG['inicio']: continue
    e = v(s, 'email').strip().lower(); src = v(s, 'utm_source').lower()
    if not e or 'grupor1' in e or 'teste' in e or 'teste' in src: continue
    envios += 1
    if e in seen: continue
    seen.add(e)
    camp = v(s, 'utm_campaign')
    c = nome_c.get(camp, -1)
    term = v(s, 'utm_term').strip()
    fx = v(s, 'annualrevenue')
    leads.append([t.date().isoformat(), c, ni(uni(term)) if term else -1, pi(pagina(s.get('pageUrl'))), FAIXAS.index(fx) if fx in FAIXAS else -1,
                  0 if fx == FAIXAS[0] or fx not in FAIXAS else 1, 1 if src.startswith(('facebook', 'meta', 'fb', 'ig', 'instagram')) else 0, uf_tel(v(s, 'phone')), origem(s)])

agora = dt.datetime.fromisoformat(R['coleta'])
out = {'cfg': CFG, 'coleta': R['coleta'], 'hora': agora.strftime('%Hh%M'),
       'frac': round((agora.hour * 60 + agora.minute) / 1440, 3),
       'camps': camps, 'nomes': nomes, 'paginas': paginas, 'pags': PAGS, 'uni': UNI, 'origens': origens, 'conj': conj, 'faixas': FAIXAS, 'cre': cre, 'ad_pag': ad_pag, 'md': md, 'leads': leads, 'envios': envios, 'ufs': UFS, 'reg': reg}
os.makedirs(os.path.join(AQUI, 'site'), exist_ok=True)
json.dump(out, open(os.path.join(AQUI, 'site', 'data.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
sp = sum(r[5] for r in md); print('gasto', round(sp), 'leads', len(leads), 'qualif', sum(l[5] for l in leads), 'sem camp', sum(l[1] < 0 for l in leads), 'lpv', sum(r[8] for r in md))
import collections
print(collections.Counter((camps[r[1]]['lp'], paginas[r[3]]) for r in md))
print(collections.Counter((camps[l[1]]['lp'] if l[1] >= 0 else '-', paginas[l[3]]) for l in leads))
print(sorted({r[0] for r in md}))
print('estados com lead', len({l[7] for l in leads if l[7] >= 0}), 'sem estado', sum(l[7] < 0 for l in leads), 'linhas por estado', len(reg), 'gasto por estado', round(sum(r[2] for r in reg)))
