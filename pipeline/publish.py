"""Run the football model on a round of fixtures and post the insights to the Patternlock API.

Usage:
  python3 pipeline/publish.py fixtures.json --api https://patternlock.example --pin $INGEST_PIN [--publish] [--source backfill]

fixtures: a .txt file, one game per line:  E0 2026-12-19 15:00 MCI HUL   (league, date, kick-off in UTC, home code, away code)
          or .json: [[div, "YYYY-MM-DD", home_code, away_code, "HH:MM"], ...]   (codes: python3 pipeline/teams.py)
The model folder must hold history_plus.pkl: run python3 pipeline/build_model.py first.
Without --publish the insights arrive as drafts for an admin to publish; published insights are locked.
"""
import argparse, json, os, subprocess, sys, urllib.request
import pandas as pd

LEAGUE = {'E0': 'Premier League', 'SP1': 'La Liga', 'D1': 'Bundesliga', 'I1': 'Serie A', 'F1': 'Ligue 1',
          'E1': 'Championship', 'N1': 'Eredivisie', 'P1': 'Primeira Liga', 'SC0': 'Scottish Premiership', 'T1': 'Super Lig'}


def last5(H, div, team):
    s = H[(H['div'] == div) & ((H.home == team) | (H.away == team))].dropna(subset=['hg']).sort_values('date').tail(5)
    out = ''
    for r in s.itertuples():
        gf, ga = (r.hg, r.ag) if r.home == team else (r.ag, r.hg)
        out += 'W' if gf > ga else 'D' if gf == ga else 'L'
    return out


def rating(H, div, team):
    s = H[(H['div'] == div) & ((H.home == team) | (H.away == team))].dropna(subset=['HomeElo', 'AwayElo']).sort_values('date')
    if s.empty:
        return None
    r = s.iloc[-1]
    return round(float(r.HomeElo if r.home == team else r.AwayElo))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('fixtures')
    ap.add_argument('--api', default=os.environ.get('PATTERNLOCK_API', 'http://localhost:8787'))
    ap.add_argument('--pin', default=os.environ.get('INGEST_PIN', ''))
    ap.add_argument('--model-dir', default=os.environ.get('PATTERNLOCK_MODEL_DIR', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'model', 'football')))
    ap.add_argument('--publish', action='store_true')
    ap.add_argument('--source', default='live', choices=['live', 'backfill'])
    ap.add_argument('--cutoff', help='YYYY-MM-DD: only use results before this date (for backfills)')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()

    if a.fixtures.endswith('.json'):
        fx = json.load(open(a.fixtures))
    else:
        fx = [[d, dt, h, aw, t] for ln in open(a.fixtures) if ln.split() and not ln.startswith('#') for d, dt, t, h, aw in [ln.split()]]
    md = os.path.abspath(a.model_dir)
    if not os.path.exists(os.path.join(md, 'history_plus.pkl')):
        sys.exit('no model data yet: run python3 pipeline/build_model.py first')
    tmp = os.path.join(md, '_run.json')
    json.dump([f[:4] for f in fx], open(tmp, 'w'))
    env = dict(os.environ, **({'CUTOFF': a.cutoff} if a.cutoff else {}))
    subprocess.run([sys.executable, 'predict_day.py', '_run.json'], cwd=md, check=True, env=env, stdout=subprocess.DEVNULL)
    P = pd.read_csv(os.path.join(md, 'picks__run.csv'))
    H = pd.read_pickle(os.path.join(md, 'history_plus.pkl'))
    sys.path.insert(0, md)
    from add_results_1128 import A
    NM = json.load(open(os.path.join(md, 'name_map.json')))
    kick = {(d, dt, NM[d][A[d][h]], NM[d][A[d][aw]]): (f[4] if len(f) > 4 else '15:00') for f in fx for d, dt, h, aw in [f[:4]]}

    events = []
    for r in P.itertuples():
        date = str(r.date)[:10]
        hm = kick.get((r.div, date, r.home, r.away), '15:00')
        starts = int(pd.Timestamp(f'{date}T{hm}:00Z').timestamp() * 1000)
        draw = max(0.0, 1 - r.home_win - r.away_win)
        events.append({
            'ext_id': f'{r.div}|{date}|{r.home}|{r.away}', 'competition': LEAGUE.get(r.div, r.div),
            'title': f'{r.home} v {r.away}', 'home': r.home, 'away': r.away, 'starts_at': starts,
            'outcomes': [{'key': 'home', 'label': f'{r.home} to win', 'chance': round(float(r.home_win), 4)},
                         {'key': 'draw', 'label': 'Draw', 'chance': round(draw, 4)},
                         {'key': 'away', 'label': f'{r.away} to win', 'chance': round(float(r.away_win), 4)}],
            'analysis': {'home': r.home, 'away': r.away, 'home_rating': rating(H, r.div, r.home), 'away_rating': rating(H, r.div, r.away),
                         'home_form': last5(H, r.div, r.home), 'away_form': last5(H, r.div, r.away)},
        })
    body = {'category': 'football', 'model_version': 'elo-form-v2', 'publish': a.publish, 'source': a.source, 'events': events}
    if a.dry_run:
        print(json.dumps(body, indent=1)[:2000]); return
    req = urllib.request.Request(a.api.rstrip('/') + '/api/admin/ingest', data=json.dumps(body).encode(), method='POST',
                                 headers={'content-type': 'application/json', 'x-ingest-pin': a.pin})
    print(urllib.request.urlopen(req).read().decode())


if __name__ == '__main__':
    main()
