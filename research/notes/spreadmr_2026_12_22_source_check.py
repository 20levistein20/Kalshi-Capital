"""Source check for SPREADMR-203 / SPREADMR-204 / CRACK-203 (read-only; run: python3 -B -I <this file> from repo root).
Reads data/cache/perp_candles.json, data/snaps, engine/adapters/perps.py and the m1/parent strategy modules."""
import sys, os, json, glob, gzip, math, datetime as dt, re
sys.path.insert(0, os.getcwd()); sys.dont_write_bytecode = True
from strategies.p2_spreads.p2_brent_wti_ou import *  # noqa  (parent)
import strategies.p2_spreads.p2_brent_wti_ou as P0, strategies.p2_spreads.p2_brent_wti_ou_m1 as M1
U = dt.timezone.utc
def T(ts): return dt.datetime.fromtimestamp(ts, U).strftime('%a %m-%d %H:%MZ')

c = json.load(open('data/cache/perp_candles.json'))['candles']
print("== candle cache span (the idea says 'starts 2026-11-20'):")
for k in ('KXBRENTFUTURE', 'KXWTIFUTURE'):
    print(k, len(c[k]), T(c[k][0][0]), '->', T(c[k][-1][0]))

# ---- SPREADMR-203: bad print and the fit comparison
cs = 0.01
B = {r[0]: r[4] / cs for r in c['KXBRENTFUTURE'] if r[4] is not None}
W = {r[0]: r[4] / cs for r in c['KXWTIFUTURE'] if r[4] is not None}
ts = sorted(set(B) & set(W))
s = [B[t] - W[t] for t in ts]
print("\n== bad print around 11-24 22:00Z (claim: Brent candle -10.8%, spread 7.8 -> -1.5 -> 7.1 two hours later)")
bt = sorted(B)
worst = min(range(1, len(bt)), key=lambda i: B[bt[i]] / B[bt[i-1]] - 1)
i = worst
print("largest one-bar Brent close change:", T(bt[i]), "%.2f%%" % (100 * (B[bt[i]] / B[bt[i-1]] - 1)))
for t in ts:
    if dt.datetime.fromtimestamp(t, U).strftime('%m-%d') in ('11-24', '11-25') and 18 <= dt.datetime.fromtimestamp(t, U).hour <= 23 or dt.datetime.fromtimestamp(t, U).strftime('%m-%d %H') in ('11-25 00', '11-25 01'):
        print(T(t), "spread %.2f" % (B[t] - W[t]), "Brent %.2f WTI %.2f" % (B[t], W[t]))
# also the raw candle (open/low) of that bar
for r in c['KXBRENTFUTURE']:
    if r[0] == bt[i]:
        print("raw Brent candle o/h/l/c:", r[1:5])

def fitcmp(end_ts, tag):
    idx = [j for j, t in enumerate(ts) if t <= end_ts]
    x = [s[j] for j in idx]
    out = {}
    for name, mod, cls in (("parent", P0, P0.BrentWtiOU if hasattr(P0, 'BrentWtiOU') else None), ("m1", M1, None)):
        klass = [v for k, v in vars(mod).items() if isinstance(v, type) and hasattr(v, 'fit_') and v.__module__ == mod.__name__][0]
        o = klass({"min_bars": 96, "n": 100000})
        f = o.fit_(x)
        out[name] = f
    print(tag, "points", len(x), {k: (None if v is None else {a: round(b, 3) for a, b in v.items()}) for k, v in out.items()})
    return out
print("\n== fit comparison (parent vs m1) on hourly closes; idea quotes hl 0.42h->5.17h (to 11-30) and 1.54h->17.02h (to 12-18)")
for end in ("2026-11-30 23:00", "2026-12-18 23:00", "2026-12-22 00:00"):
    e = dt.datetime.strptime(end, "%Y-%m-%d %H:%M").replace(tzinfo=U).timestamp()
    fitcmp(e, "window ending " + end)

# ---- CRACK-203: Thanksgiving gaps (claim: WTI/Brent last candle 20:00Z on Thu 11-26 and Fri 11-27 vs 22:00Z normal)
print("\n== last candle stamp per UTC day, crude (claim: 20:00Z on Thu 11-26 and Fri 11-27, 22:00Z normal)")
for k in ('KXWTIFUTURE', 'KXBRENTFUTURE'):
    days = {}
    for r in c[k]:
        d = dt.datetime.fromtimestamp(r[0], U)
        days.setdefault(d.strftime('%a %m-%d'), []).append(d.hour)
    print(k, {d: max(h) for d, h in days.items() if d[4:] in ('11-23', '11-24', '11-25', '11-26', '11-27', '11-30', '12-01')})
print("first product candles:", {k: T(c[k][0][0]) for k in ('KXRBOBFUTURE', 'KXDIESELFUTURE')})

# ---- SPREADMR-204 / CRACK-203: what the engine exposes
print("\n== engine exposure of the schedule")
src = open('engine/adapters/perps.py').read()
print("normalise keeps next_open:", "next_open" in src, "| mentions next_close:", "next_close" in src)
n = no = nc = 0
for f in sorted(glob.glob('data/snaps/*/*.json.gz')):
    t = gzip.open(f, 'rt').read(); n += 1; no += ('next_open' in t); nc += ('next_close' in t)
print("snapshots scanned", n, "containing next_open:", no, "containing next_close:", nc)
b = json.load(open('data/meta/perp_bars.json'))
print("bar row width (ts, mid, ref, spread, open):", len(b['KXWTIFUTURE'][-1]))
tp = json.load(open('data/meta/perp_tape.json'))
print("tape row width (ts, bid, ask, last, ref):", len(tp['KXWTIFUTURE'][-1]))

# ---- Connector readings (public get_perps_market, fetched_at 2026-12-22T10:25:05Z), typed in from the tool result
print("\n== connector readings (typed from get_perps_market, fetched 2026-12-22T10:25:05Z)")
for k, v in (("KXDIESELFUTURE", 1798137900), ("KXRBOBFUTURE", 1798137900), ("KXBRENTFUTURE", 1797976800), ("KXWTIFUTURE", 1797976800)):
    print(k, "schedule.next_close_ts", v, "=", dt.datetime.fromtimestamp(v, U).strftime('%a %Y-%m-%d %H:%M:%SZ'), "| next_open_ts null")
