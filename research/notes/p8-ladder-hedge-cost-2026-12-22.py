#!/usr/bin/env python3
"""P8: what does it cost to delta-hedge a ladder rung in the paper perps, versus the rung's spread?
Read-only: python3 -I research/notes/p8-ladder-hedge-cost-2026-12-22.py   (reads data/snaps only, writes stdout)
For each frame and each daily-ladder series: take the front event with 3h..30h to close, the two-sided
'greater' rungs, and the rung whose YES mid is closest to 0.50 (the ATM rung, where a maker would quote).
delta (contracts of underlying per 1 YES contract) = -(mid[K_hi]-mid[K_lo])/(K_hi-K_lo) from its two
neighbours (central difference of the ladder's own curve; no model).  Hedge cost per YES contract per
perp fill = |delta| * K * FEE_BPS/1e4 with K = the ATM strike (underlying price; the perp ref is a per-contract price).  Compared with the rung's
half-spread (what a maker is trying to earn) and one tick.  FEE_BPS is read from config/fund.json.
"""
import glob, gzip, json, os, statistics as st, collections
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
cfg = json.load(open(os.path.join(R, "config", "fund.json")))
def find(d, key):
    if isinstance(d, dict):
        for k, v in d.items():
            if key in k.lower() and isinstance(v, (int, float)): return k, v
            r = find(v, key)
            if r: return r
    return None
kf = find(cfg, "perp") 
FEE_BPS = None
for k in ("perp_fee_bps", "perp_taker_bps"):
    r = find(cfg, k)
    if r: FEE_BPS = r[1]; print("config key", r)
if FEE_BPS is None:
    FEE_BPS = 12.0; print("FEE_BPS not found in config/fund.json; using the 12 bps per fill stated in roles/_COMMON.md [read]")
print("FEE_BPS per perp fill:", FEE_BPS)
SER = {"KXBRENTD": "KXBRENTFUTURE", "KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP",
       "KXNATGASD": "KXHHGASFUTURE", "KXCOPPERD": "KXCOPPERPERP", "KXWTI": "KXWTIFUTURE"}
rows = collections.defaultdict(list)
for fn in sorted(glob.glob(os.path.join(R, "data", "snaps", "*", "*.json.gz"))):
    d = json.load(gzip.open(fn)); ts = d["ts"]
    perps = d["perps"]
    by_ev = collections.defaultdict(list)
    for m in d["markets"]:
        if m.get("series") in SER and m.get("strike", {}).get("type") == "greater" and m.get("yb") is not None and m.get("ya") is not None:
            by_ev[(m["series"], m["event"])].append(m)
    for (s, ev), ms in by_ev.items():
        h = (min(m["close"] for m in ms) - ts) / 3600
        if not 3 <= h <= 30: continue
        p = perps.get("P:" + SER[s]) or {}
        S = p.get("ref") or p.get("mid")
        if not S or not p.get("open", 1): continue
        ms = sorted([m for m in ms if m["yb"] > 0 and m["ya"] < 1 and m["ya"] >= m["yb"]], key=lambda m: m["strike"]["floor"])
        if len(ms) < 3: continue
        mid = [(m["yb"] + m["ya"]) / 2 for m in ms]
        i = min(range(1, len(ms) - 1), key=lambda j: abs(mid[j] - 0.5))
        if not 0.2 <= mid[i] <= 0.8: continue
        K = [m["strike"]["floor"] for m in ms]
        delta = abs((mid[i + 1] - mid[i - 1]) / (K[i + 1] - K[i - 1]))
        tick = ms[i].get("tick") or 0.01
        half = (ms[i]["ya"] - ms[i]["yb"]) / 2
        U = K[i]  # underlying price in strike units (perp ref is a per-contract price, not the underlying)
        hedge = delta * U * FEE_BPS / 1e4
        rows[s].append((hedge, half, tick, delta * U, h))
print(f"\n{'series':10s} {'n':>4s} {'half-spread c':>14s} {'hedge fee c / fill':>19s} {'round trip c (open+close)':>26s} {'ratio hedge/half-spread':>24s} {'delta notional $/ctr':>21s}")
allr = []
for s in ("KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"):
    r = rows.get(s, [])
    if not r: print(s, "no rows"); continue
    allr += r
    hs = st.median(x[1] for x in r) * 100; hf = st.median(x[0] for x in r) * 100
    ratio = st.median(x[0] / x[1] for x in r if x[1] > 0)
    print(f"{s:10s} {len(r):4d} {hs:14.2f} {hf:19.2f} {2*hf:26.2f} {ratio:24.2f} {st.median(x[3] for x in r):21.3f}")
print("\nfraction of rows where ONE hedge fill costs more than the whole half-spread:", round(sum(1 for x in allr if x[0] > x[1]) / len(allr), 3), "n", len(allr))
print("fraction where a hedge round trip (2 fills) costs more than a full tick:", round(sum(1 for x in allr if 2 * x[0] > x[2]) / len(allr), 3))
