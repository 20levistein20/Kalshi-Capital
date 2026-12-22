# OVERREACT-828: what do the AAA ladders that stay open (W, M, diesel) do around the daily AAA publication (state CD books decide ~08:00-08:45Z)?
# Read-only on data/snaps. Run from repo root: python3 -I research/notes/overreact_828_publication_window.py
import gzip,json,glob,datetime,collections
B=['LD','SD','MC','SI','LI']
def utc(t): return datetime.datetime.fromtimestamp(t,datetime.UTC)
def crossing(ms,strike_ok=lambda k:True,maxgap=0.0401):
    pts=[]
    for m in ms:
        if m.get('yb') is None or m.get('ya') is None: continue
        try: k=float(m['id'].split('-')[-1].lstrip('T'))
        except: continue
        if strike_ok(k): pts.append((k,(m['yb']+m['ya'])/2,m['ya']-m['yb']))
    pts.sort(); c=None
    for (k1,p1,s1),(k2,p2,s2) in zip(pts,pts[1:]):
        if p1>=0.5>=p2 and p1>p2 and k2-k1<=maxgap: c=k1+(p1-0.5)/(p1-p2)*(k2-k1)
    return c,len(pts)
rows=[]
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); ts=d['ts']; t=utc(ts)
    series=collections.defaultdict(list)
    for m in d['markets']:
        series[(m['series'],m['event'].split('-')[-1])].append(m)
    cd=collections.defaultdict(int); 
    for (s,e),ms in series.items():
        if s.startswith('KXAAAGASCD'):
            if any((m.get('last') or 0)>=0.95 for m in ms): cd[e]+=1
    rec={'t':t.strftime('%m-%d %H:%MZ'),'cd_decided':dict(cd)}
    for (s,e),ms in series.items():
        if s in('KXAAAGASD','KXAAAGASW','KXAAAGASM','KXDIESELD','KXDIESELW'):
            c,n=crossing(ms,maxgap=0.0401 if s in('KXAAAGASW','KXDIESELW') else (0.1001 if s=='KXAAAGASM' else 0.0101))
            if c: rec[f'{s}-{e}']=round(c,4)
    rows.append(rec)
for r in rows:
    h=int(r['t'][6:8])
    if r['t'][:5] in('12-20','12-21','12-22') and (3<=h<=14):
        print(r['t'],'CD states decided(last>=.95):',r['cd_decided'],{k:v for k,v in r.items() if k.startswith('KX')})
