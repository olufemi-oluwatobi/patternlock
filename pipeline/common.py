"""Shared helpers for the Patternlock pipeline scripts."""
import json, os, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.environ.get('PATTERNLOCK_MODEL_DIR', os.path.join(ROOT, 'model', 'football'))
LEAGUE = {'E0': 'Premier League', 'SP1': 'La Liga', 'D1': 'Bundesliga', 'I1': 'Serie A', 'F1': 'Ligue 1',
          'E1': 'Championship', 'N1': 'Eredivisie', 'P1': 'Primeira Liga', 'SC0': 'Scottish Premiership', 'T1': 'Super Lig'}


def codes():
    """A[div][code] = name in the league CSVs; NM[div][csv name] = archive name used by the model."""
    sys.path.insert(0, MODEL)
    from add_results_1128 import A
    NM = json.load(open(os.path.join(MODEL, 'name_map.json')))
    return A, NM


def ext_id(div, date, home, away):
    return f'{div}|{date}|{home}|{away}'


def post(path, body, api=None, pin=None):
    api = (api or os.environ.get('PATTERNLOCK_API', 'http://localhost:8787')).rstrip('/')
    pin = pin or os.environ.get('INGEST_PIN', '')
    if not pin:
        sys.exit('INGEST_PIN is not set')
    req = urllib.request.Request(api + path, data=json.dumps(body).encode(), method='POST',
                                 headers={'content-type': 'application/json', 'x-ingest-pin': pin})
    try:
        return json.loads(urllib.request.urlopen(req).read().decode())
    except urllib.error.HTTPError as e:
        sys.exit(f'{path}: {e.code} {e.read().decode()[:300]}')
