#!/usr/bin/env python3
"""Sanity scans (read-only; python3 -I): (1) crossed/locked single books across all frames; (2) identical-rule-text twins in data/meta/rules.json."""
import glob,gzip,json,os,re,collections
ROOT=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),"..",".."))
n=cross=0
for f in sorted(glob.glob(ROOT+"/data/snaps/*/*.json.gz")):
    for m in json.load(gzip.open(f))['markets']:
        if m.get('yb') is None or m.get('ya') is None: continue
        n+=1; cross+= m['ya']<=m['yb']
print("two-sided market-frames",n,"crossed or locked (ya<=yb)",cross)
r=json.load(open(ROOT+"/data/meta/rules.json")); g=collections.defaultdict(list)
for k,t in r.items(): g[t.strip()].append(k)
tw=[ks for ks in g.values() if len(ks)>1 and len({re.sub(r'-[^-]*$','',k) for k in ks})>1]
print("identical-text groups spanning >1 event:",len(tw))
print(collections.Counter(tuple(sorted({re.match(r'K:([A-Z]+)',k).group(1) for k in ks})) for ks in tw))
