import pandas as pd, numpy as np, json, warnings
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
warnings.filterwarnings('ignore')
NM = json.load(open('name_map.json')); HFA = json.load(open('elo_rule.json'))['HFA']
X = pd.read_pickle('history_plus.pkl')
X = X[X['div'].isin(NM)].dropna(subset=['hg','HomeElo','AwayElo']).sort_values(['date','div'], kind='stable').reset_index(drop=True)
X['mid'] = np.arange(len(X))
X['season'] = np.where(X.date.dt.month >= 7, X.date.dt.year, X.date.dt.year - 1)
e = X.HomeElo - X.AwayElo + HFA; weH = 1/(1+10**(-e/400))
rows = []
for side, t, gf, ga, we in [('H','home','hg','ag',weH), ('A','away','ag','hg',1-weH)]:
    act = np.where(X[gf] > X[ga], 1, np.where(X[gf] == X[ga], .5, 0))
    rows.append(pd.DataFrame({'mid':X.mid,'date':X.date,'div':X['div'],'season':X.season,'team':X[t],'side':side,
        'gf':X[gf],'ga':X[ga],'d':act-we}))
tl = pd.concat(rows).sort_values(['team','div','date','mid'])
tl['p'] = np.where(tl.gf>tl.ga,3,np.where(tl.gf==tl.ga,1,0)).astype(float)
tl['scored']=(tl.gf>0).astype(float); tl['cs']=(tl.ga==0).astype(float)
g = tl.groupby(['div','team'])
tl['f3']=g.p.transform(lambda s:s.shift(1).rolling(3,min_periods=3).sum())
tl['f5']=g.p.transform(lambda s:s.shift(1).rolling(5,min_periods=5).sum())
feat=['gf','ga','scored','cs']
for c in feat: tl['r_'+c]=g[c].transform(lambda s:s.shift(1).rolling(10,min_periods=10).mean())
gs = tl.groupby(['div','team','season'])
tl['n_s'] = gs.cumcount()
tl['over'] = gs.d.transform(lambda s: s.shift(1).fillna(0).cumsum()) / (tl.n_s + 5)   # shrunk season over-performance
seasons = tl.groupby(['div','season']).team.unique().to_dict()
tl['prom'] = [0.0 if (dv, s-1) not in seasons else float(tm not in seasons[(dv, s-1)]) for dv, s, tm in zip(tl['div'], tl.season, tl.team)]
first = tl.groupby('div').season.transform('min'); tl.loc[tl.season == first, 'prom'] = np.nan
hh=tl[tl.side=='H'].set_index('mid'); aa=tl[tl.side=='A'].set_index('mid')
for c in feat: X['h_r_'+c]=hh['r_'+c]; X['a_r_'+c]=aa['r_'+c]
X['Form3Home']=hh.f3; X['Form5Home']=hh.f5; X['Form3Away']=aa.f3; X['Form5Away']=aa.f5
for c in ['over','prom','n_s']: X['h_'+c]=hh[c]; X['a_'+c]=aa[c]
X['elo_diff']=X.HomeElo-X.AwayElo
base=['elo_diff','HomeElo','AwayElo','Form3Home','Form5Home','Form3Away','Form5Away']+['h_r_'+f for f in feat]+['a_r_'+f for f in feat]
X = X.dropna(subset=base+['h_prom','a_prom']).reset_index(drop=True)
X.to_pickle('/tmp/evalX.pkl')
variants = {'current': base,
            'promoted flag': base+['h_prom','a_prom'],
            'promoted + overperf': base+['h_prom','a_prom','h_over','a_over']}
divs = pd.get_dummies(X['div'],prefix='div').astype(float).values
top5 = X['div'].isin(['E0','SP1','D1','I1','F1']).values
res = []; allp = {}
for ts in range(2018, 2027):
    tr = (X.season < ts).values; te = (X.season == ts).values & top5
    for name, cols in variants.items():
        sc = StandardScaler().fit(X.loc[tr,cols]); Z = np.hstack([sc.transform(X[cols]), divs])
        P = {}
        for m, y in {'h': X.hg > X.ag, 'a': X.ag > X.hg}.items():
            P[m] = LogisticRegression(max_iter=3000).fit(Z[tr], y.values[tr].astype(int)).predict_proba(Z[te])[:,1]
        T = X.loc[te, ['date','div','home','away','hg','ag','h_prom','a_prom','h_over','a_over','h_n_s','a_n_s']].copy()
        T['ph']=P['h']; T['pa']=P['a']; T['home_pick']=T.ph>=T.pa; T['p']=np.maximum(T.ph,T.pa)
        T['won']=np.where(T.home_pick, T.hg>T.ag, T.ag>T.hg)
        T['season']=ts; allp.setdefault(name, []).append(T)
for name in variants: allp[name] = pd.concat(allp[name])
pd.to_pickle(allp, '/tmp/eval_allp.pkl')
def summ(T, label):
    S = T[T.p >= .65]
    opp_prom = np.where(S.home_pick, S.a_prom, S.h_prom)==1
    return dict(variant=label, picks=len(S), won=int(S.won.sum()), hit=round(S.won.mean()*100,1),
                vs_promoted=int(opp_prom.sum()), hit_vs_promoted=round(S.won[opp_prom].mean()*100,1))
out=[]
for name,T in allp.items():
    out.append(summ(T, name))
# skip rule on current model: drop picks against a promoted side that is beating its rating (over>0.05 after 5+ games)
T = allp['current']; S=T.copy()
opp_over = np.where(S.home_pick, S.a_over, S.h_over); opp_prom = np.where(S.home_pick, S.a_prom, S.h_prom)==1
opp_n = np.where(S.home_pick, S.a_n_s, S.h_n_s)
for thr in [0.0, 0.05, 0.1]:
    keep = ~(opp_prom & (opp_n>=5) & (opp_over>thr))
    out.append(summ(S[keep], f'skip rule (promoted, over>{thr})'))
print(pd.DataFrame(out).to_string(index=False))
print()
for name,T in allp.items():
    S=T[T.p>=.65]; print(name, S.groupby('season').won.agg(['size','mean']).round(3).T.to_string())
