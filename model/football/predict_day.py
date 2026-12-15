"""Score upcoming fixtures with the straight-win model (same method as predict_recent.py).
Usage: python3 predict_day.py fixtures.json  ->  writes picks_<name>.csv
fixtures.json: [[div, date, home_feed_code, away_feed_code], ...] using the codes in add_results_1128.A
"""
import pandas as pd, numpy as np, json, sys, warnings
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
warnings.filterwarnings('ignore')
import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
from add_results_1128 import A

NM = json.load(open('name_map.json'))
rule = json.load(open('elo_rule.json')); K, HFA, MEXP = rule['K'], rule['HFA'], rule['MEXP']
fx = json.load(open(sys.argv[1]))
H = pd.read_pickle('history_plus.pkl').sort_values(['date', 'div']).reset_index(drop=True)
H = H[H['div'].isin(NM)].reset_index(drop=True)
import os
if os.environ.get('CUTOFF'): H = H[H.date < pd.Timestamp(os.environ['CUTOFF'])].reset_index(drop=True)

F = pd.DataFrame([dict(div=d, date=pd.Timestamp(dt), home=NM[d][A[d][h]], away=NM[d][A[d][a]], hg=np.nan, ag=np.nan, src='fixture')
                  for d, dt, h, a in fx])

# current Elo = each team's last pre-match rating plus that match's update
def upd(elo, oelo, gf, ga, home):
    dr = elo - oelo + (HFA if home else -HFA)
    we = 1 / (1 + 10 ** (-dr / 400))
    w = 1 if gf > ga else (0.5 if gf == ga else 0)
    return elo + K * max(abs(gf - ga), 1) ** MEXP * (w - we)
cur = {}
for r in H.dropna(subset=['HomeElo', 'AwayElo', 'hg']).itertuples():
    cur[(r.div, r.home)] = upd(r.HomeElo, r.AwayElo, r.hg, r.ag, True)
    cur[(r.div, r.away)] = upd(r.AwayElo, r.HomeElo, r.ag, r.hg, False)
F['HomeElo'] = [cur.get((d, t), np.nan) for d, t in zip(F['div'], F.home)]
F['AwayElo'] = [cur.get((d, t), np.nan) for d, t in zip(F['div'], F.away)]

# form (league points last 3/5) and rolling last-10 goal features, from strictly earlier matches
X = pd.concat([H, F], ignore_index=True).sort_values(['date', 'div'], kind='stable').reset_index(drop=True)
X['mid'] = np.arange(len(X))
X['season'] = np.where(X.date.dt.month >= 7, X.date.dt.year, X.date.dt.year - 1)
weH = 1 / (1 + 10 ** (-(X.HomeElo - X.AwayElo + HFA) / 400))
rows = []
for side, t, gf, ga, we in [('H', 'home', 'hg', 'ag', weH), ('A', 'away', 'ag', 'hg', 1 - weH)]:
    act = np.where(X[gf] > X[ga], 1, np.where(X[gf] == X[ga], .5, 0)).astype(float)
    act[X[gf].isna().values] = np.nan
    rows.append(pd.DataFrame({'mid': X.mid, 'date': X.date, 'team': X['div'] + '|' + X[t], 'side': side, 'gf': X[gf], 'ga': X[ga],
                              'div': X['div'], 'tm': X[t], 'season': X.season, 'd': act - we}))
tl = pd.concat(rows).sort_values(['team', 'date', 'mid'])
tl['p'] = np.where(tl.gf > tl.ga, 3, np.where(tl.gf == tl.ga, 1, 0)).astype(float)
tl.loc[tl.gf.isna(), 'p'] = np.nan
tl['scored'] = (tl.gf > 0).astype(float); tl['cs'] = (tl.ga == 0).astype(float)
tl.loc[tl.gf.isna(), ['scored', 'cs']] = np.nan
g = tl.groupby('team')
tl['f3'] = g.p.transform(lambda s: s.shift(1).rolling(3, min_periods=3).sum())
tl['f5'] = g.p.transform(lambda s: s.shift(1).rolling(5, min_periods=5).sum())
feat = ['gf', 'ga', 'scored', 'cs']
for c in feat:
    tl['r_' + c] = g[c].transform(lambda s: s.shift(1).rolling(10, min_periods=10).mean())
# v2 (6 Dec 2026): promoted-this-season flag + season over-performance vs rating (shrunk), see eval_promoted.py
gs = tl.groupby(['team', 'season'])
tl['over'] = gs.d.transform(lambda s: s.shift(1).fillna(0).cumsum()) / (gs.cumcount() + 5)
seas = tl.dropna(subset=['gf']).groupby(['div', 'season']).tm.unique().to_dict()
seas = {k: set(v) for k, v in seas.items()}
tl['prom'] = [np.nan if (dv, se - 1) not in seas else float(t not in seas[(dv, se - 1)]) for dv, se, t in zip(tl['div'], tl.season, tl.tm)]
hh = tl[tl.side == 'H'].set_index('mid'); aa = tl[tl.side == 'A'].set_index('mid')
for c in feat:
    X['h_r_' + c] = hh['r_' + c]; X['a_r_' + c] = aa['r_' + c]
fx_m = X.src == 'fixture'
X.loc[fx_m, 'Form3Home'] = hh.f3; X.loc[fx_m, 'Form5Home'] = hh.f5
X.loc[fx_m, 'Form3Away'] = aa.f3; X.loc[fx_m, 'Form5Away'] = aa.f5

for c in ['over', 'prom']:
    X['h_' + c] = hh[c]; X['a_' + c] = aa[c]
X['elo_diff'] = X.HomeElo - X.AwayElo
cols = ['elo_diff', 'HomeElo', 'AwayElo', 'Form3Home', 'Form5Home', 'Form3Away', 'Form5Away'] + \
       ['h_r_' + f for f in feat] + ['a_r_' + f for f in feat] + ['h_prom', 'a_prom', 'h_over', 'a_over']
X = X.dropna(subset=cols)
train = (X.src != 'fixture').values; test = (X.src == 'fixture').values
divs = pd.get_dummies(X['div'], prefix='div').astype(float)
sc = StandardScaler().fit(X.loc[train, cols].astype(float))
Z = np.hstack([sc.transform(X[cols].astype(float)), divs.values])
out = X.loc[test, ['div', 'date', 'home', 'away']].copy()
for name, y in {'home_win': X.hg > X.ag, 'away_win': X.ag > X.hg}.items():
    clf = LogisticRegression(max_iter=3000, C=1.0).fit(Z[train], y.values[train].astype(int))
    out[name] = clf.predict_proba(Z[test])[:, 1]
out['pick'] = np.where(out.home_win >= out.away_win, out.home, out.away + ' (away)')
out['p'] = out[['home_win', 'away_win']].max(axis=1)
missing = len(F) - len(out)
out = out.sort_values('p', ascending=False)
out.to_csv('picks_' + sys.argv[1].replace('.json', '.csv'), index=False)
print(f"scored {len(out)} of {len(F)} fixtures" + (f" ({missing} lacked enough history)" if missing else ""))
print(out[['div', 'date', 'home', 'away', 'pick', 'p']].to_string(index=False))
