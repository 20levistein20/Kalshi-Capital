import gzip,json,glob,collections
prints={}   # key -> (tkr, ts, yp, n, side)
steps=0
for f in sorted(glob.glob('data/episodes/*/steps.jsonl.gz')):
    with gzip.open(f,'rt') as fh:
        for line in fh:
            d=json.loads(line); steps+=1
            for t in d.get('trades') or []:
                # trades list entries: need ticker
                key=(t.get('t'),t.get('ts'),t.get('yp'),t.get('n'),t.get('side'))
                prints[key]=1
print(steps,len(prints))
bys=collections.defaultdict(lambda:[0,0.0])
for (t,ts,yp,n,side) in prints:
    s=t.split('-')[0]
    bys[s][0]+=1; bys[s][1]+=n
# volume from snaps
files=sorted(glob.glob('data/snaps/*/*.json.gz'))
first={};last={}
for f in files:
    d=json.load(gzip.open(f))
    for m in d['markets']:
        k=m['id'].replace('K:','')
        if k not in first: first[k]=m.get('vol') or 0
        last[k]=m.get('vol') or 0
dv=collections.defaultdict(float)
for k in last:
    dv[k.split('-')[0]]+=max(0,last[k]-first[k])
print("series prints contracts snapDeltaVol coverage")
for s,(n,c) in sorted(bys.items(), key=lambda kv:-dv[kv[0]]):
    print(f"{s:16s} {n:6d} {c:10.0f} {dv[s]:10.0f} {c/dv[s] if dv[s] else float('nan'):6.2f}")
