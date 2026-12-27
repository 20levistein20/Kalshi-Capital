import json,gzip,glob,datetime
def mid(m):
    b,a=m.get('yb'),m.get('ya')
    if b is not None and a is not None: return (b+a)/2
    if b is not None and a is None: return b if b>=0.5 else None
    if a is not None and b is None: return a if a<=0.5 else None
    return None
def centre(rows):
    rows=sorted(r for r in rows if r[1] is not None)
    for (f0,m0),(f1,m1) in zip(rows,rows[1:]):
        if m0>=0.5>m1: return round(f0+(0.5-m0)/(m1-m0)*(f1-f0),4)
EV={'W28':'K:KXAAAGASW-26DEC28','D27':'K:KXAAAGASD-26DEC27','DW28':'K:KXDIESELW-26DEC28','DD27':'K:KXDIESELD-26DEC27'}
print('time   ', *EV)
last=None
for f in sorted(glob.glob('data/snaps/2026-12-2[67]/*.json.gz')):
    d=json.load(gzip.open(f,'rt')); t=datetime.datetime.utcfromtimestamp(d['ts']).strftime('%m-%d %H:%MZ')
    res=[]
    for k,e in EV.items():
        rows=[(m['strike']['floor'],mid(m)) for m in d['markets'] if m.get('event')==e and m.get('strike',{}).get('type')=='greater']
        res.append(centre(rows))
    # also W28 >3.34 quote
    q=[(m['yb'],m['ya']) for m in d['markets'] if m['id']=='K:KXAAAGASW-26DEC28-3.3400']
    line=(t,res,q[0] if q else None)
    if line[1:]!=last: print(*line)
    last=line[1:]
