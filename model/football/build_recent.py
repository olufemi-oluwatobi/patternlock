"""Rebuild pre-kickoff inputs for matches after the archive ends, using the SAME definitions as the archive.
Elo: updated from each team's last archive rating with an update rule fitted on the archive itself.
Form3/Form5: league points in last 3/5 league games (checked against the archive's own columns).
"""
import pandas as pd, numpy as np, json, glob, os, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
ARCHIVE = os.environ.get('PATTERNLOCK_ARCHIVE', os.path.join(HERE, 'Matches.csv'))
ARCHIVE_URL = 'https://raw.githubusercontent.com/xgabora/Club-Football-Match-Data-2000-2025/main/data/Matches.csv'
if not os.path.exists(ARCHIVE):
    print('downloading the match archive (about 40 MB) ...')
    urllib.request.urlretrieve(ARCHIVE_URL, ARCHIVE)

A = pd.read_csv(ARCHIVE, low_memory=False)
A = A.dropna(subset=['FTHome', 'FTAway'])
A['MatchDate'] = pd.to_datetime(A['MatchDate'])
NM = json.load(open(os.path.join(HERE, 'name_map.json')))
DIVS = sorted(NM)

# ---------- 1. recent results, mapped to archive names; check overlap agrees ----------
rec = []
for div in DIVS:
    R = pd.read_csv(os.path.join(HERE, f'{div}.csv'))
    R['home'] = R.home.map(NM[div]); R['away'] = R.away.map(NM[div]); R['div'] = div
    rec.append(R)
R = pd.concat(rec, ignore_index=True)
R['date'] = pd.to_datetime(R.date)
key = lambda df, d, h, a: df[d].dt.strftime('%Y-%m-%d') + '|' + df[h] + '|' + df[a]
Ak = set(key(A, 'MatchDate', 'HomeTeam', 'AwayTeam') + '|' + A.Division)
R['k'] = key(R, 'date', 'home', 'away') + '|' + R['div']
over = R[R.k.isin(Ak)]
Aidx = A.assign(k=key(A, 'MatchDate', 'HomeTeam', 'AwayTeam') + '|' + A.Division).set_index('k')
agree = sum(int(Aidx.loc[k, 'FTHome']) == r.hg and int(Aidx.loc[k, 'FTAway']) == r.ag for k, r in over.set_index('k').iterrows())
print(f"overlap with archive: {len(over)} matches, scores agree on {agree}")
new = R[~R.k.isin(Ak)].copy()
print(f"new matches after the archive: {len(new)}  ({new.date.min().date()} to {new.date.max().date()})")

# ---------- 2. fit the Elo update rule on the archive ----------
E = A[A.Division.isin(DIVS)].dropna(subset=['HomeElo', 'AwayElo']).sort_values('MatchDate')
E = E[E.MatchDate >= '2022-07-01']
rows = []
for side, t, o, te, oe, gf, ga in [('H', 'HomeTeam', 'AwayTeam', 'HomeElo', 'AwayElo', 'FTHome', 'FTAway'),
                                   ('A', 'AwayTeam', 'HomeTeam', 'AwayElo', 'HomeElo', 'FTAway', 'FTHome')]:
    rows.append(pd.DataFrame({'date': E.MatchDate, 'team': E.Division + '|' + E[t], 'home': side == 'H',
                              'elo': E[te], 'oelo': E[oe], 'gf': E[gf], 'ga': E[ga]}))
T = pd.concat(rows).sort_values(['team', 'date'])
T['next_elo'] = T.groupby('team').elo.shift(-1)
T['gap_days'] = (T.groupby('team').date.shift(-1) - T.date).dt.days
T = T.dropna(subset=['next_elo'])
T = T[(T.gap_days <= 10)]  # short gaps: fewer other (cup/European) games in between


def upd(df, k, hfa, mexp):
    dr = df.elo - df.oelo + np.where(df.home, hfa, -hfa)
    we = 1 / (1 + 10 ** (-dr / 400))
    w = np.where(df.gf > df.ga, 1, np.where(df.gf == df.ga, 0.5, 0))
    gd = np.abs(df.gf - df.ga)
    return k * np.maximum(gd, 1) ** mexp * (w - we)


best = None
for k in [4, 6, 8, 10, 12, 15, 20]:
    for hfa in [0, 40, 60, 80, 100]:
        for mexp in [0, 0.5, 1.0]:
            err = (T.elo + upd(T, k, hfa, mexp) - T.next_elo)
            r = np.sqrt((err ** 2).mean())
            if best is None or r < best[0]:
                best = (r, k, hfa, mexp)
naive = np.sqrt(((T.elo - T.next_elo) ** 2).mean())
print(f"Elo rule fitted on {len(T)} archive steps: k={best[1]}, home edge={best[2]}, margin exponent={best[3]} | "
      f"error {best[0]:.1f} points vs {naive:.1f} if ratings never moved")
K, HFA, MEXP = best[1:]

# ---------- 3. full result history (archive + new) for form and rolling goals ----------
H = pd.concat([
    pd.DataFrame({'div': A.Division, 'date': A.MatchDate, 'home': A.HomeTeam, 'away': A.AwayTeam, 'hg': A.FTHome, 'ag': A.FTAway,
                  'HomeElo': A.HomeElo, 'AwayElo': A.AwayElo, 'Form3Home': A.Form3Home, 'Form5Home': A.Form5Home,
                  'Form3Away': A.Form3Away, 'Form5Away': A.Form5Away, 'src': 'archive'}),
    pd.DataFrame({'div': new['div'], 'date': new.date, 'home': new.home, 'away': new.away, 'hg': new.hg, 'ag': new.ag, 'src': 'new'})
], ignore_index=True).sort_values(['date', 'div']).reset_index(drop=True)

# Form check: recompute Form3/Form5 from results for archive rows and compare
pts = []
for side, t, gf, ga in [('H', 'home', 'hg', 'ag'), ('A', 'away', 'ag', 'hg')]:
    pts.append(pd.DataFrame({'i': H.index, 'date': H.date, 'team': H['div'] + '|' + H[t], 'side': side,
                             'p': np.where(H[gf] > H[ga], 3, np.where(H[gf] == H[ga], 1, 0))}))
PT = pd.concat(pts).sort_values(['team', 'date', 'i'])
g = PT.groupby('team').p
PT['f3'] = g.transform(lambda s: s.shift(1).rolling(3, min_periods=3).sum())
PT['f5'] = g.transform(lambda s: s.shift(1).rolling(5, min_periods=5).sum())
for side in ['H', 'A']:
    x = PT[PT.side == side].set_index('i')
    H['f3' + side] = x.f3; H['f5' + side] = x.f5
chk = H[(H.src == 'archive') & H['div'].isin(DIVS) & (H.date >= '2024-08-01')].dropna(subset=['Form3Home', 'f3H'])
print("form check vs archive columns (2024-26, these leagues): Form3 exact match %.1f%%, Form5 exact match %.1f%%"
      % (100 * (chk.Form3Home == chk.f3H).mean(), 100 * (chk.Form5Home == chk.f5H).mean()))

# ---------- 4. roll Elo forward for new matches ----------
last = {}
arch = H[(H.src == 'archive') & H['div'].isin(DIVS)].dropna(subset=['HomeElo'])
for _, r in arch.iterrows():  # latest pre-match rating plus that match's update
    for t, o, te, oe, gf, ga, home in [(r.home, r.away, r.HomeElo, r.AwayElo, r.hg, r.ag, True),
                                       (r.away, r.home, r.AwayElo, r.HomeElo, r.ag, r.hg, False)]:
        df = pd.DataFrame({'elo': [te], 'oelo': [oe], 'gf': [gf], 'ga': [ga], 'home': [home]})
        last[(r['div'], t)] = (r.date, te + float(upd(df, K, HFA, MEXP)[0]))
newrows = H[H.src == 'new'].sort_values('date')
for i, r in newrows.iterrows():
    eh = last.get((r['div'], r.home), (None, np.nan))[1]
    ea = last.get((r['div'], r.away), (None, np.nan))[1]
    H.loc[i, 'HomeElo'] = eh; H.loc[i, 'AwayElo'] = ea
    if np.isnan(eh) or np.isnan(ea):
        continue
    df = pd.DataFrame({'elo': [eh, ea], 'oelo': [ea, eh], 'gf': [r.hg, r.ag], 'ga': [r.ag, r.hg], 'home': [True, False]})
    u = upd(df, K, HFA, MEXP)
    last[(r['div'], r.home)] = (r.date, eh + u[0]); last[(r['div'], r.away)] = (r.date, ea + u[1])
m = H.src == 'new'
H.loc[m, 'Form3Home'] = H.loc[m, 'f3H']; H.loc[m, 'Form5Home'] = H.loc[m, 'f5H']
H.loc[m, 'Form3Away'] = H.loc[m, 'f3A']; H.loc[m, 'Form5Away'] = H.loc[m, 'f5A']
print("new matches missing a rating (team had no archive history in that league):",
      int(H.loc[m, ['HomeElo', 'AwayElo']].isna().any(axis=1).sum()))
H.to_pickle(os.path.join(HERE, 'history.pkl'))
H.to_pickle(os.path.join(HERE, 'history_plus.pkl'))   # what predict_day.py reads
json.dump(dict(K=K, HFA=HFA, MEXP=MEXP), open(os.path.join(HERE, 'elo_rule.json'), 'w'))
