"""CRACK-212 housekeeping: freeze the inputs of crack-212-lead.py / crack-212-final-hours.py (the snapshot retention is 7 days,
config/fund.json tick.snapshot_retention_days), so the numbers can be re-derived after data/snaps rolls.
Run: python3 -I research/notes/crack-212-extract.py   (read only on data/; writes research/notes/crack-212-input.json.gz)
Layout: frames[i] = {t, p: {RBOB|DIESEL|WTI|BRENT: [bid, ask, ref, open, cs, bs, as]}, m: {series: {event: [[strike, yb, ya, ybs, yas, last], ...]}}}
"""
import glob, gzip, json
R = '/home/claude/kalshi-capital/'
SER = ('KXAAAGASD', 'KXAAAGASW', 'KXAAAGASM', 'KXDIESELD', 'KXDIESELW', 'KXDIESELMON', 'KXDIESELYE')
PERP = {'RBOB': 'P:KXRBOBFUTURE', 'DIESEL': 'P:KXDIESELFUTURE', 'WTI': 'P:KXWTIFUTURE', 'BRENT': 'P:KXBRENTFUTURE'}
out = []
for f in sorted(glob.glob(R + 'data/snaps/*/*.json.gz')):
    d = json.load(gzip.open(f))
    p = {}
    for nm, k in PERP.items():
        x = d['perps'].get(k)
        if x:
            p[nm] = [x.get('bid'), x.get('ask'), x.get('ref'), x.get('open'), x.get('cs'), x.get('bs'), x.get('as')]
    m = {}
    for mk in d['markets']:
        if mk['series'] in SER:
            s = mk['id'].split('-')[-1]
            m.setdefault(mk['series'], {}).setdefault(mk['id'].split('-')[1], []).append([s, mk.get('yb'), mk.get('ya'), mk.get('ybs'), mk.get('yas'), mk.get('last')])
    out.append(dict(t=d['ts'], p=p, m=m))
with gzip.open(R + 'research/notes/crack-212-input.json.gz', 'wt') as fh:
    json.dump(out, fh, separators=(',', ':'))
print('frames', len(out))
