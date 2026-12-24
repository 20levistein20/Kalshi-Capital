"""SPREADMR-208: KXGOLDVSSILVER-26DEC31 (year-end head-to-head) - how far is silver from outperforming gold?
Read-only. Run: python3 -I -W ignore research/notes/spreadmr-208-goldsilver-carry.py
Window: data/cache/perp_candles.json as synced (last candle <= decision time) and the latest snapshot at or before
2026-12-24 00:55Z. Base prices are typed from public pages (labelled) - they are the ONLY external inputs.
"""
import json, gzip, glob, math, datetime as dt
import numpy as np
from scipy import stats

def utc(ts): return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime('%Y-%m-%d %H:%MZ')

# ---- 1. base (start-of-2026) prices, typed from pages opened 2026-12-24 (see idea Sources)
bases = {
 'goldsilver.com Dec-31-2025 close (4,318.175 / 71.593)': (4318.175, 71.593),
 'Fortune Dec-31-2025 12:28 NY (4,322.04 / 71.44)':        (4322.04, 71.44),
 'AdvisorPerspectives Jan-2-2026 12:42 London (4,387.57 / 73.88)': (4387.57, 73.88),
}
print('== 1. base gold/silver ratios (the contract compares 2026 returns; ratio at base R0)')
R0s=[]
for k,(g,s) in bases.items():
    R0s.append(g/s); print(f'  {k}: ratio {g/s:.2f}')
lo,hi=min(R0s),max(R0s)

# ---- 2. current levels from perp candles (price unit: gold perp price*1000 = $/oz ; silver perp price*10 = $/oz) [checked below vs goldsilver.com 12-18 close]
d=json.load(open('data/cache/perp_candles.json'))
print('\n== 2. perp candle cache ts', utc(d['ts']))
G=d['candles']['KXGOLDPERP']; S=d['candles']['KXSILVERPERP']
gd={int(r[0]):r for r in G}; sd_={int(r[0]):r for r in S}
ts=sorted(set(gd)&set(sd_)); print('  joint hourly bars', len(ts), utc(ts[0]), '->', utc(ts[-1]))
g=np.array([gd[t][4] for t in ts])*1000.0; s=np.array([sd_[t][4] for t in ts])*10.0
ratio=g/s; lr=np.log(ratio)
print(f'  last bar {utc(ts[-1])}: gold ${g[-1]:.1f}  silver ${s[-1]:.2f}  ratio {ratio[-1]:.2f}')
# unit check against the 12-18 close quoted on goldsilver.com (3,657.68 / 42.89)
k=[i for i,t in enumerate(ts) if utc(t).startswith('2026-12-18 22')]
if k: print(f'  unit check 12-18 22:00Z bar: gold ${g[k[0]]:.1f} (page 3,657.68), silver ${s[k[0]]:.2f} (page 42.89)')
print(f'  30d ratio range {ratio.min():.2f} - {ratio.max():.2f}')

# ---- 3. what silver needs
print('\n== 3. what XAG-YES needs: ratio back to base R0 (ties band 0.001% each way is irrelevant)')
for R0 in (lo,hi):
    print(f'  R0 {R0:.2f}: needs ln(ratio) fall {math.log(ratio[-1]/R0):.3f} ({100*(1-R0/ratio[-1]):.1f}% drop in the ratio)')
need=math.log(ratio[-1]/hi)   # the easiest base for silver
# YTD returns
g0,s0=bases['goldsilver.com Dec-31-2025 close (4,318.175 / 71.593)']
print(f'  YTD to last bar: gold {100*(g[-1]/g0-1):+.1f}%  silver {100*(s[-1]/s0-1):+.1f}%  (gold ahead by {100*((g[-1]/g0)-(s[-1]/s0)):.1f} points)')

# ---- 4. vol and horizon
dl=np.diff(lr)
sd_h=dl.std(ddof=1)
print('\n== 4. hourly log-ratio vol (715 bars): sd', f'{sd_h*1e4:.1f} bps/h, annualised {sd_h*math.sqrt(24*365):.3f}')
settle=dt.datetime(2027,1,1,0,0,tzinfo=dt.timezone.utc).timestamp()   # conservative: Dec 31 24:00Z (contract closes 2027-01-01 04:59Z)
H=(settle-ts[-1])/3600.0
print(f'  hours from last bar to 2027-01-01 00:00Z: {H:.1f}')
sdH=sd_h*math.sqrt(H)
print(f'  sd of ln ratio over horizon (random-walk scaling): {sdH:.4f}; needed move {need:.3f} = {need/sdH:.1f} sd')
print(f'  gaussian tail P(<= -need) = {stats.norm.sf(need/sdH):.2e}')
# fat-tail stress: t(3) scaled to the same sd, and sd x3
for df in (3,):
    sc=sdH/math.sqrt(df/(df-2)); print(f'  t(df={df}) same sd: P = {stats.t.sf(need/sc,df):.2e}')
print(f'  sd x3 gaussian: P = {stats.norm.sf(need/(3*sdH)):.2e}')
# empirical: largest |8-day| and |1h| moves in the sample
w=int(round(H)); roll=lr[w:]-lr[:-w] if len(lr)>w else np.array([])
print(f'  empirical: largest 1h |dlr| {np.abs(dl).max():.4f}; largest {w}h move DOWN {roll.min():.4f}, UP {roll.max():.4f} (n windows {len(roll)}, ~{len(lr)//w} non-overlapping)')
# unit root / half-life of ln ratio, longest series available (715 hourly bars)
y=lr; dy=np.diff(y); x=y[:-1]; X=np.column_stack([np.ones_like(x),x]); b=np.linalg.lstsq(X,dy,rcond=None)[0]
res=dy-X@b; s2=res@res/(len(dy)-2); se=math.sqrt(s2*np.linalg.inv(X.T@X)[1,1]); t=b[1]/se
hl=-math.log(2)/math.log(1+b[1]) if b[1]<0 else float('inf')
print(f'  Dickey-Fuller on ln ratio, 715 hourly bars: b {b[1]:.5f} t {t:.2f} (5% crit -2.86; reject = {t<-2.86}); half-life {hl:.0f} h')
# even granting the sample half-life, reversion toward the sample mean over H hours:
mu=-b[0]/b[1] if b[1]<0 else float('nan')
print(f'  sample mean ratio {math.exp(mu):.2f}; implied reversion of ln ratio over horizon {(lr[-1]-mu)*(1-(1+b[1])**H):.4f} (needed {need:.3f})')
# slow, published equilibrium (Silver Institute: 59.65, half-life 17.3 months) over the horizon
eq=59.65; hl_d=17.3*30.44
rev=math.log(ratio[-1]/eq)*(1-0.5**((H/24)/hl_d))
print(f'  Silver Institute equilibrium {eq}, half-life 17.3 months: deviation {math.log(ratio[-1]/eq):.3f}, reversion in {H/24:.1f} d = {rev:.4f} (needed {need:.3f})')

# ---- 5. quotes and fee arithmetic from the latest snapshot
fs=sorted(glob.glob('data/snaps/*/*.json.gz')); f=[x for x in fs if x<='data/snaps/2026-12-24/0055.json.gz'][-1]
snap=json.load(gzip.open(f)); print('\n== 5. snapshot', f, utc(snap['ts']))
q={}
for m in snap['markets']:
    if m['id'].startswith('K:KXGOLDVSSILVER-26DEC31'): q[m['id'][-3:]]=m
for k,m in q.items(): print(f"  {k}: yes bid {m.get('yb')} x{m.get('ybs')}  yes ask {m.get('ya')} x{m.get('yas')}  oi {m.get('oi')} fee {m.get('fee')}")
def fee(C,P): return math.ceil(round(0.07*C*P*(1-P)*100,9))/100
xau=q['XAU']
# the XAG market is absent from the snapshot (vol24 filter, see platinum-palladium-measure-2026-12-23.md); typed from the
# public connector get_market / get_market_orderbook fetched 2026-12-24T01:23Z: yes bid 0.02 x312.46, yes ask 0.03 x1033.98
xag={'yb':0.02,'ybs':312.46,'ya':0.03,'yas':1033.98}
ask=xau['ya']; C=int(xau['yas'])
fx=fee(C,ask); gross=C*(1-ask); print(f'  A) buy XAU YES at {ask} x{C}: gross {gross:.2f} fee {fx:.2f} net {gross-fx:.2f} => {100*(gross-fx)/C:.3f} c/contract; locked $ {C*ask:.0f}')
pn=1-xag['yb']; Cn=int(xag['ybs']); fn=fee(Cn,pn)
print(f"  B) buy XAG NO at {pn:.2f} (= 1 - yes bid {xag['yb']}) x{Cn}: gross {Cn*(1-pn):.2f} fee {fn:.2f} net {Cn*(1-pn)-fn:.2f} => {100*(Cn*(1-pn)-fn)/Cn:.3f} c/contract")
pb=(1-ask-fee(100,ask)/100)   # break-even P(XAG wins) for A, fee per contract at C=100
print(f'  break-even P(silver wins) for A at C=100: {pb:.4f}; max loss per contract {ask}')
days=(1798779540.0-snap['ts'])/86400
print(f'  days to close {days:.2f}; return on locked capital {100*(1-ask-fee(100,ask)/100)/ask:.2f}% = {100*(1-ask-fee(100,ask)/100)/ask*365/days:.0f}% annualised')
