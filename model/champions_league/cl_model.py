import pandas as pd, numpy as np, json, warnings
from sklearn.linear_model import LogisticRegression
from scipy.optimize import minimize_scalar
warnings.filterwarnings('ignore')
from cl_games import G, NEXT, NAME
rule = json.load(open('/home/claude/odds/recent/elo_rule.json')); K, HFA = rule['K'], rule['HFA']
H = pd.read_pickle('/home/claude/odds/recent/history_plus.pkl').dropna(subset=['HomeElo','AwayElo']).sort_values('date')
def post(r, home):
    e, o = (r.HomeElo, r.AwayElo) if home else (r.AwayElo, r.HomeElo)
    gf, ga = (r.hg, r.ag) if home else (r.ag, r.hg)
    if pd.isna(gf): return e
    we = 1/(1+10**(-(e-o+(HFA if home else -HFA))/400))
    return e + K*((gf>ga) + .5*(gf==ga) - we)
def rating(team, D):
    s = H[((H.home==team)|(H.away==team)) & (H.date < D)]
    if s.empty: return np.nan, None
    r = s.iloc[-1]
    if (D - r.date).days > 180: return np.nan, None          # stale (e.g. Norway data ends 2024) -> estimate from CL results
    return post(r, r.home==team), r.date
# win/draw model from domestic matches: P(home win), P(away win) vs rating gap
T = H[(H.date>='2015-07-01') & H['div'].isin(['E0','SP1','D1','I1','F1','N1','P1','T1','B1','SC0'])].dropna(subset=['hg'])
x = (T.HomeElo-T.AwayElo).values.reshape(-1,1)
mh = LogisticRegression().fit(x, (T.hg>T.ag).astype(int)); ma = LogisticRegression().fit(x, (T.ag>T.hg).astype(int))
def probs(d): d=np.array([[d]]); return mh.predict_proba(d)[0,1], ma.predict_proba(d)[0,1]
games = []
for g in G.replace('\n','|').split('|'):
    dt,h,hg,ag,a = g.split(); games.append(dict(date=pd.Timestamp('2026-'+dt),h=h,a=a,hg=int(hg),ag=int(ag)))
games = pd.DataFrame(games).sort_values('date').reset_index(drop=True)
# clubs with no league data in our archive: estimate rating from their CL results so far (strictly earlier games only)
def est(team, D):
    past = games[(games.date<D) & ((games.h==team)|(games.a==team))]
    rows=[]
    for r in past.itertuples():
        opp = r.a if r.h==team else r.h; oe = rating(NAME[opp], r.date)[0] if NAME.get(opp) else np.nan
        if np.isnan(oe): continue
        pts = 1 if (r.hg>r.ag)==(r.h==team) and r.hg!=r.ag else (.5 if r.hg==r.ag else 0)
        rows.append((oe, r.h==team, pts))
    if len(rows) < 2: return np.nan
    def nll(e):
        s=0
        for oe,home,p in rows:
            we=1/(1+10**(-(e-oe+(HFA if home else -HFA))/400)); s-= p*np.log(we)+(1-p)*np.log(1-we)
        return s + ((e-1650)/150)**2/2          # gentle pull toward a typical CL-outsider level
    return minimize_scalar(nll, bounds=(1300,2000), method='bounded').x
def team_elo(t, D):
    e = rating(NAME[t], D)[0] if NAME.get(t) else np.nan
    return e if not np.isnan(e) else est(t, D)
def score(df):
    out=[]
    for r in df.itertuples():
        eh, ea = team_elo(r.h, r.date), team_elo(r.a, r.date)
        if np.isnan(eh) or np.isnan(ea): out.append((np.nan,np.nan,eh,ea)); continue
        ph, pa = probs(eh-ea); out.append((ph,pa,eh,ea))
    df[['ph','pa','eh','ea']] = out; df['p']=df[['ph','pa']].max(axis=1)
    df['pick']=np.where(df.ph>=df.pa, df.h, df.a+' (away)'); return df
bt = score(games.copy())
bt['won'] = np.where(bt.ph>=bt.pa, bt.hg>bt.ag, bt.ag>bt.hg)
S = bt[bt.p>=.65]
print(f'CL games so far scored: {bt.p.notna().sum()} of {len(bt)} | 65%+ picks: {len(S)}, won {int(S.won.sum())} ({S.won.mean()*100:.0f}%), model expected {S.p.mean()*100:.0f}%')
print(S[['date','h','hg','ag','a','pick','p','won']].assign(p=lambda d:d.p.round(2)).to_string(index=False))
# all picks 55%+
S2=bt[bt.p>=.55]; print(f'55%+: {len(S2)} picks, won {S2.won.mean()*100:.0f}%')
nx=[]
for g in NEXT.replace('\n','|').split('|'):
    dt,h,a=g.split(); nx.append(dict(date=pd.Timestamp('2026-'+dt),h=h,a=a))
nx = score(pd.DataFrame(nx))
print(nx[['date','h','a','pick','p','eh','ea']].round(2).sort_values('p',ascending=False).to_string(index=False))
nx.to_csv('cl_md6_picks.csv',index=False); bt.to_csv('cl_backtest.csv',index=False)
