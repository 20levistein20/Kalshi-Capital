# OVERREACT-828: absorption of the daily AAA publication by the ladders that stay open. Centre of each W/M ladder at the frames around
# the publication vs its centre at the 12:00Z frame of the same morning (a stand-in for "after everyone has re-anchored").
# Read-only on data/snaps. Run from repo root: python3 -I research/notes/overreact_828_absorption.py
import gzip,json,glob,datetime,collections,statistics as S
def utc(t): return datetime.datetime.fromtimestamp(t,datetime.UTC)
def cross(ms,maxgap):
    pts=[]
    for m in ms:
        if m.get('yb') is None or m.get('ya') is None: continue
        try: k=float(m['id'].split('-')[-1].lstrip('T'))
        except: continue
        pts.append((k,(m['yb']+m['ya'])/2))
    pts.sort(); c=None
    for (k1,p1),(k2,p2) in zip(pts,pts[1:]):
        if p1>=.5>=p2 and p1>p2 and k2-k1<=maxgap: c=k1+(p1-.5)/(p1-p2)*(k2-k1)
    return c
GAP={'KXAAAGASW':0.0201,'KXAAAGASM':0.1001,'KXDIESELW':0.0201,'KXDIESELM':0.1001,'KXDIESELMON':0.1001}
tab=collections.defaultdict(dict)   # (series,event) -> {datetime: centre}
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); t=utc(d['ts'])
    by=collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] in GAP: by[(m['series'],m['event'].split('-')[-1])].append(m)
    for key,ms in by.items():
        c=cross(ms,GAP[key[0]])
        if c: tab[key][t]=c
print('series-event | morning | centre at 07:30Z-ish(pre) -> frames after publication, all minus the 12:00Z-ish centre (cents)')
rows=[]
for key,ser in sorted(tab.items()):
    for day in (20,21,22):
        def at(h,m,tol=20):
            tgt=datetime.datetime(2026,12,day,h,m,tzinfo=datetime.UTC)
            best=min(ser,key=lambda t:abs((t-tgt).total_seconds()),default=None)
            return ser[best] if best and abs((best-tgt).total_seconds())<=tol*60 else None
        ref=at(12,0,40)
        if ref is None: continue
        vals=[at(7,30),at(8,2),at(8,32),at(9,2),at(9,32),at(10,4)]
        if sum(v is not None for v in vals)<4: continue
        rows.append((key,day,[None if v is None else round((v-ref)*100,2) for v in vals],round(ref,4)))
        print(key,'12-%d'%day,'07:30 08:02 08:32 09:02 09:32 10:04 ->',rows[-1][2],'ref12Z',rows[-1][3])
# noise: frame-to-frame centre change sd outside the 07:30-10:30 window
dif=[]
for key,ser in tab.items():
    ts=sorted(ser)
    for a,b in zip(ts,ts[1:]):
        if (b-a).total_seconds()<=2400 and not (7<=b.hour<=10): dif.append((ser[b]-ser[a])*100)
print('frame-to-frame centre change, outside 07-11Z, W/M gas+diesel: n=%d sd=%.2fc mean=%.3fc'%(len(dif),S.pstdev(dif),S.mean(dif)))
