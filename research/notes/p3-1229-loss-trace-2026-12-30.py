"""p3-1229-loss-trace: see p3-1229-loss-trace-2026-12-30.prereg.txt. Run: python3 -I research/notes/p3-1229-loss-trace-2026-12-30.py  (repo root, data synced). Read-only."""
import sys, time, calendar, json, collections, statistics
sys.path.insert(0, ".")
from engine import panel
from engine.fees import kalshi_fee
EV = {"K:KXNATGASD-26DEC2817": (calendar.timegm((2026,12,28,17,0,0)), 2.750), "K:KXNATGASD-26DEC2917": (calendar.timegm((2026,12,29,17,0,0)), 2.793)}
# a KXNATGASD close is 17:00 ET = 22:00Z; take 'close' from the records
def centre(r):
    r = sorted(r); k = [a for a, _ in r]; q = []; m = 1.0
    for _, b in r: m = min(m, b); q.append(m)
    if len(r) < 4 or not (q[0] > 0.5 >= q[-1]): return None
    i = max(j for j in range(len(q)) if q[j] > 0.5)
    return k[i] + (q[i] - 0.5) / (q[i] - q[i+1]) * (k[i+1] - k[i]) if q[i] > q[i+1] else k[i]
prev_ref = None
rows = collections.defaultdict(list)   # event -> [(h, centre, ref_prev, {strike: (yb, ya)})]
t0 = calendar.timegm((2026,12,28,18,0,0)); t1 = calendar.timegm((2026,12,29,22,5,0))
for f in panel.frames("data", start=t0, end=t1, fine=True):
    ref_now = None
    p = (f.get("perps") or {}).get("P:KXHHGASFUTURE")
    if p and p.get("ref"): ref_now = p["ref"] * 10
    ev = collections.defaultdict(dict); close = {}
    for m in f["markets"]:
        if m.get("series") != "KXNATGASD" or m.get("strike", {}).get("type") != "greater": continue
        yb = m.get("yb"); na = m.get("na")
        if yb is None or na is None: continue
        ya = 1 - m["na"] if m.get("na") is not None else None
        if m.get("ya") is not None: ya = m["ya"]
        ev[m["event"]][m["strike"]["floor"]] = (yb, ya); close[m["event"]] = m["close"]
    for e, rungs in ev.items():
        if e not in EV: continue
        h = (close[e] - f["ts"]) / 3600
        if not (0.05 <= h <= 1.7): continue
        two = [(k, (b + a) / 2) for k, (b, a) in rungs.items() if a is not None and a - b <= 0.10]
        rows[e].append((f["ts"], h, centre(two), prev_ref, rungs))
    if ref_now is not None: prev_ref = ref_now
def hhmm(ts): return time.strftime("%H:%M:%S", time.gmtime(ts))
for e, (_, pr) in EV.items():
    print(f"\n== {e}  settle print {pr}  (rows with a ladder: {len(rows[e])})")
    print("  time(Z)   h     centre  perp_prev  YES bid/ask of rungs 10-25c mid (strike:bid-ask)")
    for ts, h, c, rf, rungs in rows[e][::2]:
        band = [f"{k:.3f}:{b:.2f}-{a:.2f}" for k, (b, a) in sorted(rungs.items()) if a is not None and 0.10 <= (b+a)/2 <= 0.25 and a - b <= 0.05]
        print(f"  {hhmm(ts)} {h:5.2f} {('%.3f'%c) if c else '  n/a':>7} {('%.3f'%rf) if rf else '  n/a':>8}  {' '.join(band[:5])}")
print("\n== NO taker net by hours-to-close bucket (rungs with YES mid 10-25c, spread <= 5c, newest frame in the bucket; held to the print; cents/ct after the entry fee on 100)")
buckets = [(1.5,1.25),(1.25,1.0),(1.0,0.75),(0.75,0.5)]
for e, (_, pr) in EV.items():
    for hi, lo in buckets:
        fr = [x for x in rows[e] if lo <= x[1] < hi]
        if not fr: print(f"  {e[-6:]} h {hi}-{lo}: no frame"); continue
        ts, h, c, rf, rungs = fr[-1]
        out = []
        for k, (b, a) in sorted(rungs.items()):
            if a is None or a - b > 0.05: continue
            mid = (a + b) / 2
            if not (0.10 <= mid <= 0.25): continue
            px = 1 - b                       # NO ask = 1 - YES bid
            win = 0.0 if pr > k else 1.0     # NO pays if print <= strike
            out.append((k, px, 100*(win - px) - kalshi_fee(px, 100)))
        print(f"  {e[-6:]} h {hi}-{lo} frame {hhmm(ts)} (h {h:.2f}): " + ("; ".join(f"T{k:.3f} NO@{px:.2f} {n:+.1f}c" for k, px, n in out) or "no rung in 10-25c"))
