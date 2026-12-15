"""Add final scores to the league CSVs (the model learns from them) and, with --settle, settle them on the site.

  python3 pipeline/add_results.py results.txt [--settle]
  python3 pipeline/add_results.py "E0 2026-12-19 MCI 3 0 HUL" "SP1 2026-12-19 BAR 4 1 RSO" --settle

One game per line: league date home_code home_goals away_goals away_code  (codes: python3 pipeline/teams.py)
Afterwards run python3 pipeline/build_model.py so the next round's picks use these results.
"""
import os, sys
import pandas as pd
from common import MODEL, codes, ext_id, post

args = [a for a in sys.argv[1:] if not a.startswith('--')]
lines = []
for a in args:
    lines += open(a).read().splitlines() if os.path.exists(a) else a.split(';')
A, NM = codes()
new, settle, bad = {}, [], []
for ln in lines:
    p = ln.split()
    if not p or ln.strip().startswith('#'):
        continue
    try:
        div, date, h, hg, ag, aw = p
        home, away = A[div][h], A[div][aw]
    except (ValueError, KeyError):
        bad.append(ln); continue
    new.setdefault(div, []).append(dict(date=date, home=home, away=away, hg=int(hg), ag=int(ag)))
    settle.append(dict(ext_id=ext_id(div, date, NM[div][home], NM[div][away]), home_score=int(hg), away_score=int(ag)))
for div, rows in new.items():
    f = os.path.join(MODEL, f'{div}.csv')
    C = pd.read_csv(f); n0 = len(C)
    C = pd.concat([C, pd.DataFrame(rows)]).drop_duplicates(['date', 'home', 'away'], keep='last').sort_values('date')
    C.to_csv(f, index=False); print(f'{div}: {len(C) - n0} new results')
if bad:
    print('skipped (check the line and the codes):', *bad, sep='\n  ')
if '--settle' in sys.argv and settle:
    r = post('/api/admin/results', {'results': settle})
    print(f"settled {r['settled']} on the site" + (f"; not found there: {r['missing']}" if r['missing'] else ''))
