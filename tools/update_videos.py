# Обновляет data/videos.json из ленты YouTube-канала Unv Tajikistan.
# Запускается GitHub Action (.github/workflows/videos.yml) каждые 3 часа. Только стандартная библиотека Python.
import json, os, re, time, urllib.error, urllib.request, xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'videos.json')
CH = os.path.join(ROOT, 'tools', 'channel.txt')
SEED = 'lWg7fxEXoHI'  # первый ролик канала: по нему находим id канала
UA = {'User-Agent': 'Mozilla/5.0 (unv.tj video sync)', 'Accept-Language': 'ru'}

def get(url):
    # YouTube иногда отвечает 503/429: пробуем ещё раз через паузу, прежде чем считать запуск неудачным
    for i in range(4):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or i == 3: raise
            time.sleep(20 * (i + 1))

def channel_id():
    if os.path.exists(CH):
        c = open(CH).read().strip()
        if c.startswith('UC'): return c
    page = get(f'https://www.youtube.com/watch?v={SEED}')
    m = re.search(r'"channelId":"(UC[\w-]{20,})"', page) or re.search(r'"externalChannelId":"(UC[\w-]{20,})"', page)
    if not m: raise SystemExit('channel id not found')
    open(CH, 'w').write(m.group(1) + '\n')
    return m.group(1)

ns = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015', 'media': 'http://search.yahoo.com/mrss/'}
try:
    feed = ET.fromstring(get(f'https://www.youtube.com/feeds/videos.xml?channel_id={channel_id()}'))
except urllib.error.HTTPError as e:
    # YouTube временно недоступен даже после повторов: список роликов не трогаем, следующий запуск через 3 часа
    if e.code in (429, 500, 502, 503, 504): print('YouTube недоступен, пропуск', e.code); raise SystemExit(0)
    raise
old = json.load(open(OUT)) if os.path.exists(OUT) else []
by = {v['id']: v for v in old}
full = {}  # полное описание: «unv.tj» часто стоит в конце, дальше 400 знаков
for e in feed.findall('a:entry', ns):
    vid = e.findtext('yt:videoId', namespaces=ns)
    if not vid: continue
    desc = e.findtext('media:group/media:description', default='', namespaces=ns) or ''
    full[vid] = desc
    by[vid] = {'id': vid, 'title': re.sub(r'(\s*#\S+)+\s*$', '', (e.findtext('a:title', namespaces=ns) or '')).strip(),  # без «#Shorts» в конце
               'desc': desc[:400], 'date': (e.findtext('a:published', namespaces=ns) or '')[:10]}
# на сайт идут только ролики про наше оборудование (в названии или описании есть UNV, Uniarch или unv.tj)
KEEP = re.compile(r'unv|uniarch|uniview', re.I)
new = sorted((v for v in by.values() if KEEP.search(v['title'] + ' ' + full.get(v['id'], v.get('desc', '')))), key=lambda v: v['date'], reverse=True)
if new != old:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(new, open(OUT, 'w'), ensure_ascii=False, indent=1)
    print('updated', len(new))
else:
    print('no change', len(new))
