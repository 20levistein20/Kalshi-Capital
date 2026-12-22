#!/usr/bin/env python3 -I
"""OVERREACT-832: state of each settled P8-02/P8-03 entry at its fill tick (time to close, time since the assumed 19:30Z ICE/CME print for KXWTI,
YES bid/ask/size, perp open flag and spread, perp ref vs ladder centre is NOT recomputed here: see p8-02-fill-audit)."""
import json,gzip,glob,datetime as dt
R='/home/claude/kalshi-capital/'
snaps={}
for f in sorted(glob.glob(R+'data/snaps/*/*.json.gz')):
    d=json.load(gzip.open(f)); snaps[d['ts']]=d
fills=[json.loads(l) for f in sorted(glob.glob(R+'data/fills/*.jsonl')) for l in open(f)]
seen=set()
for b in fills:
    if b['bot'] not in('P8-02','P8-03') or b['side']!='buy': continue
    if (b['bot'],b['inst'],round(b['ts'])) in seen: continue
    seen.add((b['bot'],b['inst'],round(b['ts'])))
    d=snaps[min(snaps,key=lambda t:abs(t-b['ts']))]
    mid=b['inst'].rsplit(':',1)[0]
    m=[x for x in d['markets'] if x['id']==mid][0]
    t=dt.datetime.fromtimestamp(b['ts'],dt.UTC)
    close=dt.datetime.fromtimestamp(m['close'],dt.UTC)
    print(b['bot'],mid.split(':')[1],'fill',t.strftime('%m-%d %H:%M:%S'),'close',close.strftime('%m-%d %H:%M'),'min_to_close',round((m['close']-b['ts'])/60,1),
          'yes bid/ask',m['yb'],m['ya'],'sizes',m['ybs'],m['yas'],'vol24',m['vol24'])
    if 'KXWTI-' in mid:
        t0=dt.datetime(2026,12,21,19,30,tzinfo=dt.UTC)
        print('   minutes since the assumed 19:30Z settle print:',round((t-t0).total_seconds()/60,1))
    for k,p in d['perps'].items():
        if any(s in k for s in ('GOLD','WTI','BRENT')) and any(s in mid for s in (('GOLD' if 'GOLD' in k else 'zz'),('WTI' if 'WTI' in k and 'WTI' in mid else 'zz'),('BRENT' if 'BRENT' in k and 'BRENT' in mid else 'zz'))):
            print('   perp',k,{kk:p[kk] for kk in p if kk in('open','ref','bid','ask','mid')})
