# Coleta Meta (anúncio × dia) + HubSpot (form [XEQUEMATE] - LIVE) das campanhas [XMTRIBUTARIO] — Xeque-Mate Tributário, 2ª edição
import requests, os, json, time, datetime as dt
AQUI = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(AQUI, 'raw'); os.makedirs(RAW, exist_ok=True)
CFG = json.load(open(os.path.join(AQUI, 'metas.json')))
TZ = dt.timezone(dt.timedelta(hours=-3))
G = 'https://graph.facebook.com/v21.0/'
def tok(env, arq):
    return os.environ.get(env) or open(os.path.expanduser(arq)).read().strip()
T = tok('META_TOKEN', '~/.config/meta/token')
H = {'Authorization': 'Bearer ' + tok('HUBSPOT_TOKEN', '~/.config/hubspot/token')}
ACC = CFG['conta']; FILTRO = CFG['filtro_campanha']

def meta(url, p, tentativas=8):
    out = []
    while url:
        for tent in range(tentativas):
            try:
                r = requests.get(url, params=p, timeout=180).json()
            except Exception as e:
                print('rede', e); time.sleep(15); continue
            if 'error' in r:
                e = r['error']; print('meta erro', e.get('code'), e.get('message'))
                if e.get('code') in (1, 2, 4, 17, 80004, 613) or e.get('is_transient'):
                    time.sleep(min(300, 30 * (tent + 1))); continue
                raise SystemExit(1)
            break
        else:
            raise SystemExit('Meta não respondeu')
        out += r['data']; url = r.get('paging', {}).get('next'); p = None
    return out

hoje = dt.datetime.now(TZ).date()
ini = CFG['inicio']; fim = min(hoje.isoformat(), CFG['fim'])
filt = json.dumps([{'field': 'campaign.name', 'operator': 'CONTAIN', 'value': FILTRO}])
ins = meta(G + ACC + '/insights', {'access_token': T, 'level': 'ad', 'time_increment': 1, 'limit': 500,
      'fields': 'campaign_id,campaign_name,adset_name,ad_id,ad_name,spend,impressions,inline_link_clicks,actions',
      'time_range': json.dumps({'since': ini, 'until': fim}), 'filtering': filt})
print('insights', len(ins))
# Mesmo recorte por estado × dia, para o mapa (investimento e visitas por estado)
try:
    reg = meta(G + ACC + '/insights', {'access_token': T, 'level': 'account', 'breakdowns': 'region', 'time_increment': 1, 'limit': 500,
          'fields': 'spend,impressions,inline_link_clicks,actions', 'time_range': json.dumps({'since': ini, 'until': fim}), 'filtering': filt}, tentativas=4)
except SystemExit:
    print('regiões indisponíveis nesta rodada'); reg = []
print('regiões', len(reg))
# Anúncios: chamada leve (a pesada estourava o limite 80004 da conta) + creatives pelos ids.
# Se a Meta não liberar, reaproveita página/miniatura da versão publicada em vez de parar tudo.
anterior = None
try:
    ads = meta(G + ACC + '/ads', {'access_token': T, 'limit': 200, 'filtering': filt,
          'fields': 'name,effective_status,campaign_id,creative{id}'}, tentativas=6)
    cids = list({a['creative']['id'] for a in ads if a.get('creative')})
    det = {}
    for i in range(0, len(cids), 25):
        for tent in range(4):
            try:
                j = requests.get(G, params={'access_token': T, 'ids': ','.join(cids[i:i+25]), 'thumbnail_width': 400, 'thumbnail_height': 400,
                    'fields': 'thumbnail_url,video_id,image_hash,object_story_spec{link_data{link,image_hash},video_data{video_id}},asset_feed_spec{link_urls,images{hash},videos{video_id}},effective_instagram_media_id,effective_object_story_id'}, timeout=60).json()
            except Exception as e:
                print('creatives', e); time.sleep(20); continue
            if 'error' in j:
                print('creatives erro', j['error'].get('code')); time.sleep(60 * (tent + 1)); continue
            det.update({k: v for k, v in j.items() if isinstance(v, dict)}); break
    for a in ads:
        c = a.get('creative') or {}
        d = det.get(c.get('id'), {})
        c.update({k: v for k, v in d.items() if k != 'thumbnail_url'})
        if d.get('thumbnail_url'): c['thumb400'] = d['thumbnail_url']
    # link do post do anúncio no Instagram (permalink da mídia), para abrir pelo painel
    mids = list({v.get('effective_instagram_media_id') for v in det.values() if v.get('effective_instagram_media_id')})
    perm = {}
    for i in range(0, len(mids), 25):
        try:
            j = requests.get(G, params={'access_token': T, 'ids': ','.join(mids[i:i+25]), 'fields': 'permalink'}, timeout=60).json()
            perm.update({k: v['permalink'] for k, v in j.items() if isinstance(v, dict) and v.get('permalink')})
        except Exception as e:
            print('permalinks', e)
    for a in ads:
        c = a.get('creative') or {}
        if perm.get(c.get('effective_instagram_media_id')): c['ig'] = perm[c['effective_instagram_media_id']]
        if c.get('effective_object_story_id'): c['fb'] = 'https://www.facebook.com/' + c['effective_object_story_id']
    # Miniaturas como arquivos do próprio site (site/thumbs): o link da Meta expira e, fora da Vercel, imagem externa não carrega
    if os.environ.get('MINIATURAS_LOCAIS'):
        import subprocess, shutil
        pasta = os.path.join(AQUI, 'site', 'thumbs'); os.makedirs(pasta, exist_ok=True)
        feitas = {}
        for a in ads:
            c = a.get('creative') or {}; u = c.get('thumb400')
            if not u or not c.get('id'): continue
            if c['id'] not in feitas:
                rel = ''
                try:
                    im = requests.get(u, timeout=60); im.raise_for_status()
                    ext = {'image/png': 'png', 'image/webp': 'webp'}.get(im.headers.get('Content-Type', '').split(';')[0], 'jpg')
                    arq = os.path.join(pasta, c['id'] + '.' + ext); open(arq, 'wb').write(im.content); rel = 'thumbs/' + c['id'] + '.' + ext
                    if shutil.which('sips'):  # no Mac: reduz para JPEG leve
                        jpg = os.path.join(pasta, c['id'] + '.jpg'); tmp = jpg + '.tmp.jpg'
                        if subprocess.run(['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '72', arq, '--out', tmp], capture_output=True).returncode == 0:
                            if arq != jpg: os.remove(arq)
                            os.replace(tmp, jpg); rel = 'thumbs/' + c['id'] + '.jpg'
                except Exception as e:
                    print('miniatura', e)
                feitas[c['id']] = rel
            if feitas[c['id']]: c['thumb400'] = feitas[c['id']]
        print('miniaturas locais', sum(1 for v in feitas.values() if v))
    print('anúncios', len(ads), 'creatives', len(det), 'links IG', len(perm))
except SystemExit:
    print('anúncios indisponíveis: usando página/miniatura da versão publicada')
    ads = []
    try:
        if not CFG.get('url_publica'): raise RuntimeError('sem url_publica no metas.json')
        pub = requests.get(CFG['url_publica'].rstrip('/') + '/data.json', timeout=60).json()
        anterior = {'ad_pag': pub.get('ad_pag', {}), 'cre': pub.get('cre', {}), 'pags': pub.get('pags', {}), 'uni': pub.get('uni', {})}
    except Exception as e:
        print('sem versão publicada', e)
        raise SystemExit(1)

subs = []; after = None
while True:
    p = {'limit': 50}
    if after: p['after'] = after
    r = requests.get('https://api.hubapi.com/form-integrations/v1/submissions/forms/' + CFG['form_hubspot'], headers=H, params=p, timeout=60)
    if r.status_code == 429: time.sleep(10); continue
    r.raise_for_status(); j = r.json()
    res = j.get('results', []); subs += res; after = j.get('paging', {}).get('next', {}).get('after')
    # mesmo formulário da 1ª edição: os envios vêm do mais novo para o mais antigo, então para ao passar do início desta captação
    antigo = res and dt.datetime.fromtimestamp(res[-1]['submittedAt'] / 1000, TZ).date().isoformat() < ini
    if not after or not res or antigo: break
print('envios', len(subs))
json.dump({'ins': ins, 'reg': reg, 'ads': ads, 'anterior': anterior, 'subs': subs, 'coleta': dt.datetime.now(TZ).isoformat(timespec='minutes')}, open(os.path.join(RAW, 'raw.json'), 'w'))
