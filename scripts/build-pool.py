#!/usr/bin/env python3
"""Rebuild movies.json: the N most-voted films released between 1910 and 2010, with all clue data.

Run from the repo root:  python3 scripts/build-pool.py [--size 1500] [--max-recent 0.45]

Films released from 2000 on are capped at --max-recent of the pool (they would otherwise be well over half of it,
since recent films collect the most votes). The remaining slots go to the most-voted older films.

Needs TMDB_API_KEY (v3 key) in the environment or in a .env file at the repo root.
The browser never calls TMDB's API: everything the game needs is written to movies.json.
Image files are loaded from TMDB's public image CDN (no key needed).

Note: the daily film is picked from this list by date, so rebuilding it changes which film
future days map to. Rebuild occasionally, not every day.
"""
import argparse, datetime, json, os, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

API = 'https://api.themoviedb.org/3'
YEAR_FROM, YEAR_TO = 1910, 2010
RECENT_FROM = 2000            # films from this year on count towards the --max-recent cap
DATE_FROM, DATE_TO = f'{YEAR_FROM}-01-01', f'{YEAR_TO}-12-31'
MAX_CAST = 8                  # billed actors kept per film (the game compares them all)
MIN_RUNTIME = 45              # drops shorts, which make poor mystery films
EXCLUDED_GENRES = '99|10770'  # documentary, TV movie (also re-checked on each film below)

ap = argparse.ArgumentParser()
ap.add_argument('--size', type=int, default=1500, help='number of films to keep')
ap.add_argument('--max-recent', type=float, default=0.45, help=f'max share of films released from {RECENT_FROM} on')
ap.add_argument('--out', default='movies.json')
args = ap.parse_args()

# --- key (never printed, never written to movies.json) ---
key = os.environ.get('TMDB_API_KEY')
if not key and os.path.exists('.env'):
    for line in open('.env'):
        if line.startswith('TMDB_API_KEY='):
            key = line.split('=', 1)[1].strip()
if not key:
    sys.exit('TMDB_API_KEY missing (environment or .env)')

lock = threading.Lock()
last = [0.0]

def get(path, **params):
    params.update(api_key=key)
    url = f'{API}{path}?{urllib.parse.urlencode(params)}'
    for attempt in range(6):
        with lock:                      # ~15 requests/s overall, well under TMDB's limit
            time.sleep(max(0, 0.065 - (time.time() - last[0])))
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

# 1. discover: most-voted films of a date range (over-fetch, the filters below drop some)
def discover(date_from, date_to, want):
    ids, page = [], 1
    while len(ids) < want:
        d = get('/discover/movie', language='fr-FR', sort_by='vote_count.desc', include_adult='false', include_video='false',
                without_genres=EXCLUDED_GENRES, page=page,
                **{'primary_release_date.gte': date_from, 'primary_release_date.lte': date_to})
        if not d or not d.get('results'):
            break
        ids += [m['id'] for m in d['results'] if m['id'] not in ids]
        page += 1
    return ids[:want]

n_recent = int(args.size * args.max_recent)
n_old = args.size - n_recent
old_ids = discover(DATE_FROM, f'{RECENT_FROM - 1}-12-31', int(n_old * 1.4))
new_ids = discover(f'{RECENT_FROM}-01-01', DATE_TO, int(n_recent * 1.6))
print(f'discovered {len(old_ids)} older and {len(new_ids)} recent candidates', flush=True)
ids = old_ids + new_ids

# 2. details: credits + textless backdrops, in French
def details(mid):
    m = get(f'/movie/{mid}', language='fr-FR', append_to_response='credits,images', include_image_language='null')
    if not m:
        return None
    date = m.get('release_date') or ''
    year = int(date[:4]) if date[:4].isdigit() else None
    if year is None or not (YEAR_FROM <= year <= YEAR_TO):
        return None
    if (m.get('runtime') or 0) < MIN_RUNTIME:
        return None
    crew, cast = m['credits']['crew'], m['credits']['cast']
    directors, director_ids = [], []
    for p in crew:
        if p.get('job') == 'Director' and p['id'] not in director_ids:
            directors.append(p['name']); director_ids.append(p['id'])
    top = sorted(cast, key=lambda p: p.get('order', 999))[:MAX_CAST]
    actors, actor_ids = [p['name'] for p in top], [p['id'] for p in top]
    if any(g['id'] in (99, 10770) for g in m.get('genres', [])):
        return None
    if not directors or len(actors) < 2 or not m.get('genres'):
        return None
    backs = [b for b in m.get('images', {}).get('backdrops', []) if not b.get('iso_639_1') and b.get('width', 0) >= 1280]
    backs.sort(key=lambda b: (b.get('vote_average', 0), b.get('vote_count', 0)), reverse=True)
    overview = (m.get('overview') or '').strip()
    return {
        'id': m['id'],
        't': m.get('title') or m.get('original_title'),
        'o': m.get('original_title') or m.get('title'),
        'y': year,
        'g': [g['name'] for g in m['genres']],
        'd': directors,
        'di': director_ids,
        'c': [c['iso_3166_1'] for c in m.get('production_countries', [])],
        'r': m['runtime'],
        'a': actors,
        'ai': actor_ids,
        's': overview if len(overview) >= 80 else '',
        'b': backs[0]['file_path'] if backs else '',
        'p': m.get('poster_path') or '',
        'v': m.get('vote_count', 0),
    }

with ThreadPoolExecutor(6) as ex:
    results = list(ex.map(details, ids))   # keeps discovery order (= vote_count desc inside each range)
old, recent, seen = [], [], set()
for f in results:
    if f and (f['t'], f['y']) not in seen:
        seen.add((f['t'], f['y']))
        (recent if f['y'] >= RECENT_FROM else old).append(f)
films = old[:n_old] + recent[:n_recent]
if len(films) < args.size:                  # not enough older films: top up with recent ones, but never past the cap
    films += recent[n_recent:args.size - len(films) + n_recent][:max(0, int(args.size * args.max_recent) - n_recent)]
films.sort(key=lambda f: f['v'], reverse=True)   # most-voted first: the game's popularity order
print(f'kept {sum(1 for f in films if f["y"] < RECENT_FROM)} older and {sum(1 for f in films if f["y"] >= RECENT_FROM)} recent films', flush=True)

out = {'generated': datetime.date.today().isoformat(), 'from': YEAR_FROM, 'to': YEAR_TO, 'count': len(films), 'movies': films}
with open(args.out, 'w') as fh:
    json.dump(out, fh, ensure_ascii=False, separators=(',', ':'))
print(f'wrote {args.out}: {len(films)} films, {sum(1 for f in films if f["s"])} with synopsis, {sum(1 for f in films if f["b"])} with scene image, '
      f'{os.path.getsize(args.out) // 1024} KB')
