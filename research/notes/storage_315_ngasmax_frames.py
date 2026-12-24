"""STORAGE-315 step 2: KXNGASMAX / KXNGASMIN (EIA Henry Hub SPOT path max/min) rungs in data/snaps, first/last frames and daily summary. Read-only."""
import json,gzip,glob,datetime,collections
fs=sorted(glob.glob('data/snaps/*/*.json.gz'))
rows=collections.defaultdict(list)
for f in fs:
    d=json.load(gzip.open(f,'rt'))
    for m in d['markets']:
        if m.get('series') in('KXNGASMAX','KXNGASMIN'):
            rows[m['id']].append((d['ts'],m.get('yb'),m.get('ya'),m.get('ybs'),m.get('yas'),m.get('last'),m.get('vol24'),m.get('oi')))
for k,v in sorted(rows.items()):
    print(k,'frames',len(v))
    for tag,r in (('first',v[0]),('last',v[-1])):
        print('  ',tag,datetime.datetime.fromtimestamp(r[0],datetime.UTC).strftime('%m-%d %H:%MZ'),'yb',r[1],'ya',r[2],'sizes',r[3],r[4],'last',r[5],'vol24',r[6],'oi',r[7])
    ybs=[r[1] for r in v if r[1] is not None]; yas=[r[2] for r in v if r[2] is not None]
    if ybs: print('   yes-bid range',min(ybs),max(ybs),' yes-ask range',min(yas) if yas else None,max(yas) if yas else None)
