#!/usr/bin/env python3
"""CROSSTENOR-606: KXNATGASLOWM-31DEC26-T2P8 touch book vs KXNATGASMON-26DEC3117-T2.799 rung per frame (read-only)."""
import glob,gzip,json,datetime as dt,sys,os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."));sys.path.insert(0,ROOT)
from engine.fees import fee
print('ts_utc  touch bid/ask (sizes) | term yes bid/ask (sizes) | 2x P(S_T<2.799) mid | perp ref | B net (10 touch lots, taker fee)')
for f in sorted(glob.glob(os.path.join(ROOT,'data/snaps/*/*.json.gz'))):
    d=json.load(gzip.open(f)); p=t=None
    for m in d['markets']:
        if m['id']=='K:KXNATGASLOWM-31DEC26-T2P8': p=m
        if m['id']=='K:KXNATGASMON-26DEC3117-T2.799': t=m
    if not p or not t or p.get('yb') is None or t.get('yb') is None or t.get('ya') is None: continue
    ref=[v for k,v in d['perps'].items() if 'NATGAS' in k]
    r=ref[0]['ref'] if ref else None
    B=2-(p['ya']+2*t['ya'])-fee({},p,p['ya'],10)/10-fee({},t,t['ya'],20)/10
    print(dt.datetime.fromtimestamp(d['ts'],dt.timezone.utc).strftime('%m-%d %H:%M'),'%.2f/%.2f (%s/%s) | %.2f/%.2f (%s/%s) | %.3f | %s | %+.3f'%(p['yb'],p['ya'],p.get('ybs'),p.get('yas'),t['yb'],t['ya'],t.get('ybs'),t.get('yas'),2*(1-(t['yb']+t['ya'])/2),r,B))
