#!/usr/bin/env python3
"""Build links.json: who has worked with whom, for the directors and actors present in movies.json.

Run from the repo root, after build-pool.py:  python3 scripts/build-links.py

Needs TMDB_API_KEY (v3 key) in the environment or in a .env file at the repo root.

Two kinds of links are computed, from each person's full TMDB filmography (any year, any film):
  dd  director <-> director : both have a creative credit on the same film
                              (director, writer, producer, or one of the first 10 actors)
  ad  actor -> director     : the actor appeared in a film directed by that director

The game excludes the guess film and the mystery film itself, so each link keeps up to MAX_FILMS film ids.
"""
import json, os, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

API = 'https://api.themoviedb.org/3'
MAX_FILMS = 4
CREATIVE_JOBS = {'Director', 'Writer', 'Screenplay', 'Story', 'Producer'}   # executive producers are left out on purpose
MAX_CROWD = 6                                                                 # a film with more pool directors than this (anthology, tribute, gala) is ignored for director links
MAX_ORDER = 10                                                                # billing order counted for director links
DOCUMENTARY = 99

key = os.environ.get('TMDB_API_KEY')
if not key and os.path.exists('.env'):
    for line in open('.env'):
        if line.startswith('TMDB_API_KEY='):
            key = line.split('=', 1)[1].strip()
if not key:
    sys.exit('TMDB_API_KEY missing (environment or .env)')

lock = threading.Lock()
last = [0.0]

def get(path):
    url = f'{API}{path}?{urllib.parse.urlencode({"api_key": key})}'
    for attempt in range(6):
        with lock:                      # ~25 requests/s overall
            time.sleep(max(0, 0.04 - (time.time() - last[0])))
            last[0] = time.time()
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'Accept': 'application/json'}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code not in (429, 500, 502, 503, 504) or attempt == 5:
                raise
            time.sleep(int(e.headers.get('Retry-After', 0) or 0) or 5 * 2 ** attempt)
        except (urllib.error.URLError, TimeoutError):
            if attempt == 5:
                raise
            time.sleep(3 * 2 ** attempt)

data = json.load(open('movies.json'))
movies = data['movies']
directors = {i for m in movies for i in m['di']}
actors = {i for m in movies for i in m['ai']}
people = sorted(directors | actors)
print(f'{len(directors)} directors, {len(actors)} actors, {len(people)} people', flush=True)

done = [0]
def fetch(pid):
    d = get(f'/person/{pid}/movie_credits') or {'cast': [], 'crew': []}
    acted, directed, creative = set(), set(), set()
    for c in d['cast']:
        if DOCUMENTARY in c.get('genre_ids', []):
            continue
        ch = (c.get('character') or '').lower()
        if 'self' in ch or 'uncredited' in ch:
            continue
        acted.add(c['id'])
        if c.get('order', 0) < MAX_ORDER:
            creative.add(c['id'])
    for c in d['crew']:
        if DOCUMENTARY in c.get('genre_ids', []):
            continue
        if c.get('job') == 'Director':
            directed.add(c['id'])
        if c.get('job') in CREATIVE_JOBS:
            creative.add(c['id'])
    with lock:
        done[0] += 1
        if done[0] % 500 == 0:
            print(f'  {done[0]} fetched', flush=True)
    return pid, {'acted': acted, 'directed': directed, 'creative': creative}

CACHE = '.links-cache.json'
film = {}
if os.path.exists(CACHE):                     # filmographies already fetched on a previous run are reused
    film = {int(k): {kk: set(vv) for kk, vv in v.items()} for k, v in json.load(open(CACHE)).items()}
missing = [p for p in people if p not in film]
print(f'{len(film)} cached, {len(missing)} to fetch', flush=True)
if missing:
    with ThreadPoolExecutor(8) as ex:
        film.update(dict(ex.map(fetch, missing)))
    json.dump({k: {kk: sorted(vv) for kk, vv in v.items()} for k, v in film.items()}, open(CACHE, 'w'))

# films with a crowd of pool directors are noise (anthologies, tributes, ceremonies)
crowd = {}
for d in directors:
    for f in film[d]['creative']:
        crowd[f] = crowd.get(f, 0) + 1
crowded = {f for f, n in crowd.items() if n > MAX_CROWD}
print(f'ignoring {len(crowded)} crowded films for director links', flush=True)

dd, ad = {}, {}
dlist = sorted(directors)
for i, x in enumerate(dlist):
    for y in dlist[i + 1:]:
        shared = (film[x]['creative'] & film[y]['creative']) - crowded
        if shared:
            dd[f'{x}-{y}'] = sorted(shared)[:MAX_FILMS]
for a in sorted(actors):
    for d in dlist:
        shared = film[a]['acted'] & film[d]['directed']
        if shared:
            ad.setdefault(str(a), {})[str(d)] = sorted(shared)[:MAX_FILMS]

with open('links.json', 'w') as fh:
    json.dump({'dd': dd, 'ad': ad}, fh, separators=(',', ':'))
print(f'wrote links.json: {len(dd)} director pairs, {sum(len(v) for v in ad.values())} actor-director pairs, {os.path.getsize("links.json") // 1024} KB')
