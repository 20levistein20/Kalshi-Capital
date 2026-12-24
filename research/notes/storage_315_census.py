"""STORAGE-315 step 1: census of natural-gas series in data/snaps and data/meta/settled.json (read-only).
Pre-declared question: which natgas series exist, how many frames/events/rungs each, how liquid, and which have settled outcomes."""
import json,gzip,glob,collections,datetime
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
print('frames',len(fs),fs[0],fs[-1])
GAS=('KXNATGAS','KXNGAS','KXTTF','KXHHGAS','KXEIAGAS','KXGASINV','KXNG')
ser=collections.defaultdict(lambda:{'frames':0,'events':set(),'rungs':set(),'vol24max':0,'two':0,'mk':0})
first=None
for f in fs:
    d=json.load(gzip.open(f,'rt'))
    seen=set()
    for m in d['markets']:
        s=m.get('series','')
        if not s.startswith(GAS): continue
        r=ser[s]
        if s not in seen: r['frames']+=1; seen.add(s)
        r['events'].add(m['event']); r['rungs'].add(m['id'])
        r['vol24max']=max(r['vol24max'],m.get('vol24') or 0)
        r['mk']+=1
        if (m.get('yb') or 0)>0 and (m.get('ya') or 0)>0 and m['ya']>m['yb'] and m['ya']-m['yb']<=0.04: r['two']+=1
for s,r in sorted(ser.items()):
    print(f"{s:20s} frames {r['frames']:4d} events {len(r['events']):3d} rungs {len(r['rungs']):4d} market-frames {r['mk']:6d} tight2sided {r['two']:6d} max vol24 {r['vol24max']:.0f}")
st=json.load(open('data/meta/settled.json'))
print('settled.json type',type(st).__name__,len(st))
items=st.items() if isinstance(st,dict) else enumerate(st)
n=0
for k,v in items:
    if any(g in json.dumps(k)+json.dumps(v)[:200] for g in GAS):
        print('SETTLED gas:',k,json.dumps(v)[:200]); n+=1
print('gas entries in settled.json:',n)
if isinstance(st,dict):
    import itertools
    print('sample keys',list(itertools.islice(st.keys(),5)))
