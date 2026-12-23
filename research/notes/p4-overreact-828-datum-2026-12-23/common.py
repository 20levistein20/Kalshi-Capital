"""Shared loader for OVERREACT-828 datum measurement (read-only on data/snaps). Run scripts from the repo root with python3 -I
(scripts add their own directory to sys.path explicitly, since -I removes it)."""
import gzip,json,glob,datetime,collections,math
UTC=datetime.UTC
def utc(t): return datetime.datetime.fromtimestamp(t,UTC)
def dt(day,h,m=0): return datetime.datetime(2026,12,day,h,m,tzinfo=UTC)
LADDERS=('KXAAAGASD','KXDIESELD','KXAAAGASW','KXDIESELW','KXAAAGASM','KXDIESELMON')
GAP={'KXAAAGASD':0.0101,'KXDIESELD':0.0101,'KXAAAGASW':0.0201,'KXAAAGASM':0.1001,'KXDIESELW':0.0201,'KXDIESELMON':0.1001}
def strike(m):
    try: return float(m['id'].split('-')[-1].lstrip('T'))
    except Exception: return None
def load():
    """list of (ts, rows) ; rows: dict (series,eventdate) -> list of market dicts for the six AAA ladders"""
    out=[]
    for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
        d=json.load(gzip.open(f)); by=collections.defaultdict(list)
        for m in d['markets']:
            if m['series'] in LADDERS: by[(m['series'],m['event'].split('-')[-1])].append(m)
        out.append((d['ts'],by))
    return out
def cross(ms,maxgap):
    """0.5 crossing of two-sided mids (P(YES)=P(print>strike)), linear between adjacent listed rungs <= maxgap apart; last crossing."""
    pts=[]
    for m in ms:
        if m.get('yb') is None or m.get('ya') is None: continue
        k=strike(m)
        if k is None: continue
        pts.append((k,(m['yb']+m['ya'])/2))
    pts.sort(); c=None
    for (k1,p1),(k2,p2) in zip(pts,pts[1:]):
        if p1>=.5>=p2 and p1>p2 and k2-k1<=maxgap: c=k1+(p1-.5)/(p1-p2)*(k2-k1)
    return c
def centres(frames):
    """dict (series,eventdate) -> {ts: centre}"""
    tab=collections.defaultdict(dict)
    for ts,by in frames:
        for key,ms in by.items():
            c=cross(ms,GAP[key[0]])
            if c is not None: tab[key][ts]=c
    return tab
def first_at_or_after(ser,t,tol_min=45):
    c=[ts for ts in ser if ts>=t.timestamp() and ts<=t.timestamp()+tol_min*60]
    return min(c) if c else None
def nearest(ser,t,tol_min=25):
    c=[ts for ts in ser if abs(ts-t.timestamp())<=tol_min*60]
    return min(c,key=lambda ts:abs(ts-t.timestamp())) if c else None
def last_before(ser,t):
    c=[ts for ts in ser if ts<=t.timestamp()]
    return max(c) if c else None
# AAA prints, dollars. gas 12-19..12-21 are the AAA page values quoted in OVERREACT-826/828 (second-hand; bracket (3.340,3.345] for 12-20 and 12-21 agrees);
# 12-22 and 12-23 are bracket midpoints from exact-ticker connector results (3.350 yes/3.355 no ; 3.355 yes/3.360 no), half-width 0.25c.
GAS={19:3.3491,20:3.3424,21:3.3403,22:3.3525,23:3.3575}
GAS_HW={19:0,20:0,21:0,22:0.0025,23:0.0025}
# diesel: bracket midpoints (diesel_prints.csv for 12-19..12-21; connector for 12-22: 5.015 yes/5.020 no ; 12-23: 5.000 yes/5.005 no), half-width 0.25c
DSL={19:5.0775,20:5.0575,21:5.0225,22:5.0175,23:5.0025}
DSL_HW={d:0.0025 for d in DSL}
def ceil_cents(x): return math.ceil(round(x*100,9))
def fee_cents(C,P): return ceil_cents(0.07*C*P*(1-P))   # taker fee in cents for C contracts at price P (dollars), Kalshi round-up
