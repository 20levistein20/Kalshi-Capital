#!/usr/bin/env python3 -I
"""OVERREACT-832: which commodity series carry the volume, and how often do the repo's ideas/notes already name them?
Latest frame in data/snaps/2026-12-22; mentions = substring count over research/ideas/*.md + research/notes/*.md (a crude proxy for 'already examined')."""
import json,gzip,glob,collections
R='/home/claude/kalshi-capital/'
d=json.load(gzip.open(sorted(glob.glob(R+'data/snaps/2026-12-22/*.json.gz'))[-1]))
agg=collections.defaultdict(lambda:[0,0.0,0.0])
for m in d['markets']:
    a=agg[m['series']]; a[0]+=1; a[1]+=m.get('vol24',0) or 0; a[2]+=m.get('oi',0) or 0
txt=''.join(open(f).read() for f in glob.glob(R+'research/ideas/*.md')+glob.glob(R+'research/notes/*.md'))
tot=sum(v[1] for v in agg.values())
print('frame ts',d['ts'],'series',len(agg),'total vol24',round(tot))
for s,(n,v,oi) in sorted(agg.items(),key=lambda x:-x[1][1])[:30]:
    print(f"{s:20s} n={n:3d} vol24={v:9.0f} ({100*v/tot:4.1f}%) oi={oi:10.0f} mentions={txt.count(s)}")
