"""WTI settle moment + holiday calendar evidence, 2026-12-24 (desk P1 trader requests 2 and 3).
READ-ONLY on data/ (data/meta/perp_bars.json, perp_tape.json, data/cache/perp_candles.json, data/snaps/2026-12-24/*.json.gz)
and on wti-settle-holiday-2026-12-24.live.json (hand-copied public connector reads, fetched_at 13:28-13:29Z).
No network, no writes. Run: python3 -I research/notes/wti-settle-holiday-2026-12-24.py
"""
import json, gzip, os, collections, datetime as dt
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UTC = dt.UTC
def z(ts): return dt.datetime.fromtimestamp(ts, UTC)
def hm(ts): return z(ts).strftime('%m-%d %H:%MZ')
live = json.load(open(os.path.join(R, 'research/notes/wti-settle-holiday-2026-12-24.live.json')))

print('1. CLOSE / SETTLE TIMES FROM THE CONNECTOR RECORDS')
print('   ET offset on 2026-12-24 and 12-31 is UTC-5 (EST), so 14:30 ET = 19:30Z, 13:45 ET = 18:45Z, 17:00 ET = 22:00Z, 18:30 ET = 23:30Z')
for k, v in live.items():
    if isinstance(v, dict) and 'close_time' in v:
        print('   %-30s close_time %s  expected_expiration_time %s  equal=%s' % (k, v['close_time'], v.get('expected_expiration_time'), v['close_time'] == v.get('expected_expiration_time')))
for k in ('KXWTIFUTURE', 'KXBRENTFUTURE'):
    s = live[k]['schedule']
    print('   %-14s schedule.next_close_ts %d = %s  next_open_ts=%s is_open=%s halt_sources=%s' % (k, s['next_close_ts'], z(s['next_close_ts']).strftime('%Y-%m-%d %H:%M:%SZ'), s['next_open_ts'], s['is_open'], live[k]['halt_sources']))
print('   rule text mentions of a clock time: KXWTI primary/secondary:',
      any(t in (live['KXWTI-26DEC2418-T80.99']['rules_primary'] + live['KXWTI-26DEC2418-T80.99']['rules_secondary']) for t in ('PM', 'AM', ':', 'ET', 'EST', 'UTC', 'Z ')),
      '| KXWTIW:', any(t in (live['KXWTIW-26DEC2414-B80.50']['rules_primary'] + live['KXWTIW-26DEC2414-B80.50']['rules_secondary']) for t in ('PM', 'AM', ':', 'ET', 'EST', 'UTC', 'Z ')),
      '| KXWTIDIRY:', any(t in live['KXWTIDIRY-26DEC31H1430-T80']['rules_primary'] for t in ('PM', 'AM')))
for k, v in live.items():
    if k.startswith('_'): continue
    txt = json.dumps(v).lower()
    print('   %-30s holiday/early-close words in rules:' % k, [w for w in ('holiday', 'early close', 'early-close', 'christmas', 'closed', 'shortened', 'abbreviated') if w in txt and 'rules' in v.get('rules_primary', 'rules') ] if 'rules_primary' in v else 'n/a')

for k,v in live['_event_odds'].items():
    if k.startswith('_'): continue
    print('   event %-24s settlement_sources %s strike_date %s' % (k, [x['name'] for x in v['settlement_sources']], v['strike_date']))

print('\n2. PERP BARS (data/meta/perp_bars.json rows [slot_start, mid, ref, spread, open]): runs of the engine open flag')
bars = json.load(open(os.path.join(R, 'data/meta/perp_bars.json')))
for k in ('KXWTIFUTURE', 'KXBRENTFUTURE'):
    rows = bars[k]; runs = []; cur = None
    for r in rows:
        if cur and cur[0] == r[4]: cur[2] = r[0]; cur[3].append(r[2])
        else: cur = [r[4], r[0], r[0], [r[2]]]; runs.append(cur)
    print('  ', k, 'bars', len(rows), hm(rows[0][0]), '->', hm(rows[-1][0]))
    for f, s, e, refs in runs:
        print('     open=%d  %s .. %s  n=%2d  distinct ref=%2d  ref first %.4f last %.4f' % (f, hm(s), hm(e), len(refs), len(set(refs)), refs[0], refs[-1]))

print('\n3. PERP TAPE (24 h, 2-min ticks [ts,bid,ask,last,ref]): extent and the Thursday 08:00-10:00Z window')
tape = json.load(open(os.path.join(R, 'data/meta/perp_tape.json')))
for k in ('KXWTIFUTURE', 'KXBRENTFUTURE'):
    t = tape[k]
    print('  ', k, 'ticks', len(t), hm(t[0][0]), '->', hm(t[-1][0]))
    for lo, hi, lab in ((dt.datetime(2026, 12, 24, 7, 30, tzinfo=UTC), dt.datetime(2026, 12, 24, 8, 0, tzinfo=UTC), 'before 07:30-08:00Z'),
                        (dt.datetime(2026, 12, 24, 8, 2, tzinfo=UTC), dt.datetime(2026, 12, 24, 9, 58, tzinfo=UTC), 'in 08:02-09:58Z'),
                        (dt.datetime(2026, 12, 24, 10, 2, tzinfo=UTC), dt.datetime(2026, 12, 24, 10, 30, tzinfo=UTC), 'after 10:02-10:30Z')):
        w = [x for x in t if lo.timestamp() <= x[0] <= hi.timestamp()]
        if not w: print('      %-22s no ticks' % lab); continue
        sp = [(x[2] - x[1]) / ((x[2] + x[1]) / 2) * 1e4 for x in w]
        print('      %-22s n=%3d distinct last=%2d distinct ref=%2d spread bps min %.1f max %.1f' % (lab, len(w), len({x[3] for x in w}), len({x[4] for x in w}), min(sp), max(sp)))
    w = [x for x in t if dt.datetime(2026, 12, 23, 21, 40, tzinfo=UTC).timestamp() <= x[0] <= dt.datetime(2026, 12, 23, 23, 20, tzinfo=UTC).timestamp()]
    print('      12-23 21:40-23:20Z (daily break): ticks', len(w), 'distinct last', len({x[3] for x in w}), 'distinct ref', len({x[4] for x in w}))

print('\n4. HOURLY CANDLES (data/cache/perp_candles.json, [label_ts,o,h,l,c,vol]; label hours as stored; end of file %s)' % hm(json.load(open(os.path.join(R, 'data/cache/perp_candles.json')))['candles']['KXWTIFUTURE'][-1][0]))
cc = json.load(open(os.path.join(R, 'data/cache/perp_candles.json')))['candles']
for k in ('KXWTIFUTURE', 'KXBRENTFUTURE'):
    byday = collections.defaultdict(list)
    for r in cc[k]: byday[z(r[0]).strftime('%Y-%m-%d %a')].append(z(r[0]).hour)
    print('  ', k)
    for d in ('2026-11-25 Wed', '2026-11-26 Thu', '2026-11-27 Fri', '2026-11-28 Sat', '2026-11-29 Sun', '2026-11-30 Mon', '2026-12-17 Thu', '2026-12-18 Fri', '2026-12-19 Sat', '2026-12-20 Sun', '2026-12-21 Mon', '2026-12-22 Tue'):
        h = sorted(byday.get(d, []))
        print('      %s  n=%2d first label %s last label %s missing labels in 0..22: %s' % (d, len(h), h[0] if h else '-', h[-1] if h else '-', [x for x in range(23) if x not in h] if h else 'ALL (no candles)'))

print('\n5. LADDER EVENTS IN THE LAST 12-24 SNAPSHOT (engine frame; drops vol24=0 markets, so partial)')
d = json.load(gzip.open(os.path.join(R, 'data/snaps/2026-12-24/1311.json.gz')))
print('   frame ts', z(d['ts']).strftime('%Y-%m-%d %H:%M:%SZ'))
ev = collections.defaultdict(list)
for m in d['markets']:
    if m['series'] in ('KXWTI', 'KXWTIW', 'KXWTIDIRY', 'KXBRENTD', 'KXBRENTW', 'KXBRENTMON'): ev[(m['series'], m['event'])].append(m)
for (s, e), ms in sorted(ev.items()):
    print('   %-11s %-26s rungs in frame %2d close %s status %s' % (s, e, len(ms), {hm(x['close']) for x in ms}, {x['status'] for x in ms}))
