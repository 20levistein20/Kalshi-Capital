"""SETTLELAG-004 kill-condition measurement: Game Awards 2026 reveal windows (read-only on data/).

For every KXGAMEAWARDS market in the 12-10/12-11 slow-tick snaps, find the winner per event (the leg
whose YES bid reaches >= 0.99 and stays there, or result if present) and the reveal snap (first snap
where the winner's yb >= 0.99 (argv[1]; the idea's 0.97 proxy fires pre-show on GOTY, where GTA sat 0.96-0.98) AND every other leg's yb <= 0.03). After the reveal, while the leg is
still `active`, flag any standing quote that is >= 1c net of the taker fee away from the settled value
with >= 10 contracts: winner YES ask <= 0.98, or loser YES bid >= 0.02 (i.e. NO buyable <= 0.98).
Also reads the recorder episode prints. Snap resolution is ~30 min, so a hit in 2+ consecutive snaps
spans >= 2 minutes by construction; a hit in a single snap is reported separately.
"""
import gzip, json, glob, math, datetime as dt, collections, sys

def fee(p, c=100):
    return math.ceil(0.07 * c * p * (1 - p) * 100 - 1e-9) / 100 / c  # per contract, rounded up per 100-lot order

REVEAL_YB = float(sys.argv[1]) if len(sys.argv) > 1 else 0.99  # 0.97 mislabels GTA's pre-show 0.96-0.98 favourite price as a reveal

def ts(t):
    return dt.datetime.fromtimestamp(float(t), dt.UTC).strftime('%m-%d %H:%M')

snaps = sorted(glob.glob('data/snaps/2026-12-10/*.json.gz'))[-6:] + sorted(glob.glob('data/snaps/2026-12-11/*.json.gz'))
series = collections.defaultdict(list)   # market -> [(ts, rec)]
for f in snaps:
    s = json.load(gzip.open(f))
    for m in s['markets']:
        if m['id'].startswith('K:KXGAMEAWARDS'):
            series[m['id']].append((s['ts'], m))
events = collections.defaultdict(list)
for k, v in series.items():
    events[v[-1][1]['event']].append(k)
print(f'{len(snaps)} snaps {ts(json.load(gzip.open(snaps[0]))["ts"])} .. {ts(json.load(gzip.open(snaps[-1]))["ts"])}; '
      f'{len(series)} GA markets in {len(events)} events')
statuses = collections.Counter(v[-1][1].get('status') for v in series.values())
print('last-snap statuses', dict(statuses))
hits, revealed = [], 0
for ev, legs in sorted(events.items()):
    def last(k, key): return series[k][-1][1].get(key)
    res = {k: last(k, 'result') for k in legs}
    win = [k for k in legs if res[k] == 'yes'] or [k for k in legs if (last(k, 'yb') or 0) >= 0.99]
    if len(win) != 1:
        print(f'  {ev}: no unique winner yet ({len(win)}); legs {len(legs)}; '
              f'max last yb {max((last(k,"yb") or 0) for k in legs):.2f}')
        continue
    w = win[0]
    times = sorted({t for k in legs for t, _ in series[k]})
    book = {k: dict(series[k]) for k in legs}
    rv = None
    for t in times:
        wm = book[w].get(t)
        if wm and (wm.get('yb') or 0) >= REVEAL_YB and all(((book[k].get(t) or {}).get('yb') or 0) <= 0.03 for k in legs if k != w):
            rv = t; break
    if rv is None:
        print(f'  {ev}: winner {w} but no reveal snap'); continue
    revealed += 1
    pre = [t for t in times if t < rv]
    pw = book[w].get(pre[-1]) if pre else None
    print(f'  {ev}: winner {w.split("-")[-1]} reveal snap {ts(rv)} (prev snap winner yb/ya '
          f'{(pw or {}).get("yb")}/{(pw or {}).get("ya")}); legs {len(legs)}')
    for k in legs:
        for t, m in series[k]:
            if t < rv or m.get('status') != 'active':
                continue
            if k == w and m.get('ya') is not None and m['ya'] <= 0.98 and (m.get('yas') or 0) >= 10:
                net = 1 - m['ya'] - fee(m['ya'])
                hits.append((ev, k, ts(t), 'buy YES winner', m['ya'], m.get('yas'), round(net, 4)))
            if k != w and (m.get('yb') or 0) >= 0.02 and (m.get('ybs') or 0) >= 10:
                p = 1 - m['yb']
                net = 1 - p - fee(p)
                hits.append((ev, k, ts(t), 'buy NO loser', p, m.get('ybs'), round(net, 4)))
print(f'\nrevealed events: {revealed}; candidate stale quotes (>=1c net, >=10 lots, post-reveal, active): {len(hits)}')
per = collections.Counter((h[1], h[3]) for h in hits)
for h in hits:
    print('  ', h, 'snaps:', per[(h[1], h[3])])
multi = [k for k, n in per.items() if n >= 2]
print(f'qualifying windows (stale quote standing in >= 2 consecutive-or-later snaps): {len(multi)}')
# episode prints
for day in ['2026-12-10', '2026-12-11']:
    pr = []
    for l in gzip.open(f'data/episodes/{day}/steps.jsonl.gz', 'rt'):
        s = json.loads(l)
        pr += [t for t in s['trades'] if 'GAMEAWARD' in t['t']]
    print(f'episode {day}: {len(pr)} GA prints'
          + (f', {ts(min(t["ts"] for t in pr))}..{ts(max(t["ts"] for t in pr))}, yp {sorted({t["yp"] for t in pr})}' if pr else ''))
