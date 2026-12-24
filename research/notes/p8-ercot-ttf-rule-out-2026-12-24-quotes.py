"""P8 rule-out: KXERCOTHOUM and KXTTFW quote history from data/snaps (read-only). Run: python3 -I <this> from repo root."""
import gzip, json, glob, os, datetime, math
SER = ('KXERCOTHOUM', 'KXTTFW')
def fee(c, p, mult=1.0):
    return math.ceil(round(0.07 * mult * c * p * (1 - p) * 100, 6)) / 100  # dollars, rounded up to cent
fs = sorted(glob.glob('data/snaps/2026-12-*/*.json.gz'))
rows = {}
for f in fs:
    d = json.load(gzip.open(f))
    ts = datetime.datetime.fromtimestamp(d['ts'], datetime.timezone.utc).strftime('%m-%d %H:%MZ')
    for m in d['markets']:
        if m.get('series') in SER:
            rows.setdefault(m['id'], []).append((ts, m))
print('frames', len(fs), fs[0], '..', fs[-1])
for mid, lst in sorted(rows.items()):
    print('\n==', mid, 'n_frames', len(lst), 'first', lst[0][0], 'last', lst[-1][0])
    prev = None
    for ts, m in lst:
        key = tuple(m.get(k) for k in ('yb', 'ya', 'ybs', 'yas', 'last', 'oi'))
        if key != prev:  # print only on change
            print(f"  {ts} yb={m.get('yb')} ya={m.get('ya')} ybs={m.get('ybs')} yas={m.get('yas')} nb={m.get('nb')} na={m.get('na')} last={m.get('last')} vol24={m.get('vol24')} oi={m.get('oi')}")
            prev = key
# newest frame fee/edge table
print('\n== NEWEST FRAME', fs[-1])
d = json.load(gzip.open(fs[-1]))
for m in sorted(d['markets'], key=lambda m: m['id']):
    if m.get('series') in SER:
        yb, ya, nb, na = (m.get(k) for k in ('yb', 'ya', 'nb', 'na'))
        print(m['id'], 'ask', ya, 'bid', yb, 'spread', None if yb is None or ya is None else round(ya - yb, 2),
              'taker fee@ask(1 lot)', None if ya is None else fee(1, ya), 'fee@ask(100)', None if ya is None else fee(100, ya), 'fee', m.get('fee'))
