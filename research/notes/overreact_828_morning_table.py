# OVERREACT-828: in-sample table, three mornings (12-20, 12-21, 12-22). Rule written AFTER seeing these, so they are in-sample and do not count
# toward the forward kill sample (which starts with the 12-23 morning). Read-only on data/snaps. Run from the repo root with python3 -I.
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
GAP={'KXAAAGASD':0.0101,'KXDIESELD':0.0101,'KXAAAGASW':0.0201,'KXAAAGASM':0.1001,'KXDIESELW':0.0201,'KXDIESELMON':0.1001}
tab=collections.defaultdict(dict)
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); t=utc(d['ts'])
    by=collections.defaultdict(list)
    for m in d['markets']:
        if m['series'] in GAP: by[(m['series'],m['event'].split('-')[-1])].append(m)
    for key,ms in by.items():
        c=cross(ms,GAP[key[0]])
        if c: tab[key][t]=c
def near(ser,day,h,m,tol=25,before=False):
    tgt=datetime.datetime(2026,12,day,h,m,tzinfo=datetime.UTC)
    cand=[t for t in ser if abs((t-tgt).total_seconds())<=tol*60 and (not before or t<=tgt)]
    return ser[min(cand,key=lambda t:abs((t-tgt).total_seconds()))] if cand else None
MORN=[(20,'26DEC20',3.3491,3.3424),(21,'26DEC21',3.3424,3.3403),(22,'26DEC22',3.3403,None)]
print('gas: D = KXAAAGASD (event of the morning), last print A, c_D = last pre-close centre (<=04:59Z)')
res=[]
for day,ev,A,pr in MORN:
    ser=tab.get(('KXAAAGASD',ev),{})
    close=datetime.datetime(2026,12,day,4,59,tzinfo=datetime.UTC)
    pre=[t for t in ser if t<=close]
    if not pre: print(ev,'no D centre'); continue
    tl=max(pre); cD=ser[tl]
    dsr=tab.get(('KXDIESELD',ev),{}); dpre=[t for t in dsr if t<=close]
    print(f'{ev}: A={A} c_D={cD:.4f} (frame {tl:%m-%d %H:%MZ}) c_D-A={100*(cD-A):+.2f}c | print={pr} print-A={None if pr is None else round(100*(pr-A),2)}c print-c_D={None if pr is None else round(100*(pr-cD),2)}c')
    row={'day':day,'x':100*(cD-A)}
    for key in [('KXAAAGASM','26DEC31'),('KXAAAGASW','26DEC28' if day==22 else '26DEC21'),('KXDIESELMON','26DEC31'),('KXDIESELW','26DEC28' if day==22 else '26DEC21')]:
        s=tab.get(key,{})
        p0=near(s,day,7,30); p1=near(s,day,8,32); p2=near(s,day,9,32); p3=near(s,day,10,4); p4=near(s,day,12,0,40)
        if None in (p0,p4): continue
        out=[100*(v-p0) if v is not None else None for v in (p1,p2,p3,p4)]
        print('   ',key,'centre 07:30Z=%.4f; change since 07:30Z at 08:32 09:32 10:04 12:00 (cents):'%p0,[None if v is None else round(v,2) for v in out])
        row[key[0]]=out[3]
    res.append(row)
print()
for k in ['KXAAAGASM','KXDIESELMON','KXAAAGASW','KXDIESELW']:
    pts=[(r['x'],r[k]) for r in res if k in r]
    if len(pts)>=2:
        sxx=sum(x*x for x,_ in pts); sxy=sum(x*y for x,y in pts)
        print(k,'n=%d mornings, slope of (12:00Z centre - 07:30Z centre) on (c_D - A), through origin: %.2f'%(len(pts),sxy/sxx),[(round(x,2),round(y,2)) for x,y in pts])
