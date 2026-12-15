import pandas as pd, numpy as np, glob
from collections import defaultdict
d = pd.concat([pd.read_csv(f, low_memory=False) for f in sorted(glob.glob('raw/20*.csv'))] + [pd.read_csv('raw/ongoing_tourneys.csv', low_memory=False)])
d = d[~d.tourney_level.isin(['D','O'])]                     # drop Davis Cup / Olympics exhibition-ish
d = d[~d.score.astype(str).str.contains('W/O|DEF|RET', na=False)]  # walkovers/retirements out
rmap = {'Q1':0,'Q2':1,'Q3':2,'R128':3,'R64':4,'R32':5,'R16':6,'RR':6,'QF':7,'SF':8,'BR':8,'F':9}
d['ro'] = d['round'].map(rmap).fillna(5)
d = d.sort_values(['tourney_date','tourney_id','ro','match_num']).reset_index(drop=True)
E = defaultdict(lambda: 1500.); S = defaultdict(lambda: 1500.); N = defaultdict(int); NS = defaultdict(int)
k = lambda n: 250 / (n + 5) ** 0.4
rows = []
rng = np.random.default_rng(0)
for r in d.itertuples():
    w, l, s = r.winner_id, r.loser_id, r.surface
    ew, el = E[w], E[l]; sw, sl = S[(w,s)], S[(l,s)]
    bw, bl = (ew + sw) / 2, (el + sl) / 2                    # overall + surface blend
    pw = 1 / (1 + 10 ** ((bl - bw) / 400))
    rows.append((r.tourney_date, r.tourney_level, s, N[w], N[l], pw, r.winner_rank, r.loser_rank))
    pe = 1 / (1 + 10 ** ((el - ew) / 400)); ps = 1 / (1 + 10 ** ((sl - sw) / 400))
    E[w] += k(N[w]) * (1 - pe); E[l] -= k(N[l]) * (1 - pe)
    S[(w,s)] += k(NS[(w,s)]) * (1 - ps); S[(l,s)] -= k(NS[(l,s)]) * (1 - ps)
    N[w] += 1; N[l] += 1; NS[(w,s)] += 1; NS[(l,s)] += 1
R = pd.DataFrame(rows, columns=['date','level','surface','nw','nl','pw','wr','lr'])
R['year'] = R.date // 10000
R = R[(R.year >= 2010) & (R.nw >= 20) & (R.nl >= 20)]       # both players need history
R['p'] = np.maximum(R.pw, 1 - R.pw); R['won'] = R.pw >= .5  # favourite = pick
R['rank_fav_won'] = R.wr < R.lr
print('all matches since 2010 (both 20+ matches):', len(R), ' favourite won', round(R.won.mean()*100,1), '% | better-ranked won', round(R.rank_fav_won.mean()*100,1),'%')
for lo, hi in [(.65,.75),(.75,.85),(.85,1.01)]:
    S_ = R[(R.p>=lo)&(R.p<hi)]; print(f'{lo:.0%}-{hi:.0%}: {len(S_)} picks, won {S_.won.mean()*100:.1f}%, model said {S_.p.mean()*100:.1f}%')
P = R[R.p >= .65]
print('\n65%+ by year:'); print(P.groupby('year').won.agg(['size','mean']).round(3).T.to_string())
print('\n65%+ by level:'); print(P.groupby('level').won.agg(['size','mean']).round(3).T.to_string())
print('\n65%+ by surface:'); print(P.groupby('surface').won.agg(['size','mean']).round(3).T.to_string())
R.to_pickle('bt.pkl')
