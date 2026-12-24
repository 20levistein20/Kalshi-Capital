"""STORAGE-316 census (read-only). Usage: python3 -I research/notes/storage_316_census.py <repo>
For every series that settles on a scheduled release / published number: frames in data/snaps,
max rungs, two-sided share, median spread, vol24, and whether data/meta/settled.json holds ANY
settled rung of it. Also the taker-fee wall at typical prices."""
import json, gzip, glob, sys, collections, math, statistics, os
repo = sys.argv[1]
REL = ['KXEIACRUDEW','KXSPRLVL','KXEIAGASINVM','KXOILRIGS','KXBARRELS','KXUSGASCPI','KXERCOTHOUM','KXNGASMAX','KXNGASMIN',
       'KXHORMUZWEEKLY','KXHORMUZPEAK','KXHORMUZMAX','KXHORMUZAVG','KXHORMUZNORM','KXHORMUZZERO','KXMAXSHIPSHORMUZ',
       'KXAAAGASW','KXAAAGASD','KXAAAGASM','KXDIESELD','KXDIESELW','KXDIESELMON','KXDIESELYE','KXAAAGASCDTX','KXAAAGASEOYNJ']
frames = collections.defaultdict(int); maxr = collections.defaultdict(int)
two = collections.defaultdict(int); n = collections.defaultdict(int)
spr = collections.defaultdict(list); v24 = collections.defaultdict(float); days = collections.defaultdict(set)
files = sorted(glob.glob(os.path.join(repo, 'data/snaps/*/*.json.gz')))
for f in files:
    d = json.load(gzip.open(f)); per = collections.Counter()
    for m in d['markets']:
        s = m['series']
        if s not in REL: continue
        per[s] += 1; n[s] += 1
        yb, ya = m.get('yb'), m.get('ya')
        if yb and ya and yb > 0 and ya > 0:
            two[s] += 1; spr[s].append(ya - yb)
        v24[s] = max(v24[s], m.get('vol24') or 0)
        days[s].add(f.split('/')[-2])
    for s, c in per.items():
        frames[s] += 1; maxr[s] = max(maxr[s], c)
settled = json.load(open(os.path.join(repo, 'data/meta/settled.json')))
sc = collections.Counter(k.split(':')[-1].split('-')[0] for k in settled)
print('frames files:', len(files), ' settled.json rungs:', len(settled), ' series with any settled rung:', dict(sc))
print('%-18s %6s %5s %6s %7s %9s %5s %s' % ('series','frames','maxR','2sided','medSprd','max_vol24','days','settled_rungs_in_ledger'))
for s in REL:
    ms = statistics.median(spr[s]) if spr[s] else float('nan')
    print('%-18s %6d %5d %5.0f%% %7.3f %9.0f %5d %d' % (s, frames[s], maxr[s], 100*two[s]/max(n[s],1), ms, v24[s], len(days[s]), sc.get(s,0)))
print('\ntaker fee per contract (c), ceil(0.07*C*P*(1-P)) at C=100 / C=1:')
for p in (0.02,0.05,0.10,0.25,0.50,0.75,0.90):
    print(' P=%.2f  C=100: %dc total (%.2fc/ct)   C=1: %dc' % (p, math.ceil(100*0.07*p*(1-p)*100-1e-9)/1, math.ceil(100*0.07*p*(1-p)*100-1e-9)/100*1.0, math.ceil(0.07*p*(1-p)*100-1e-9)))
