"""Weekend book-quality baseline for crypto bracket ladders (P3, PM Ilse Varga, 2026-12-11 10:20 UTC). Read-only.

Question (pre-registered before the ledger's first weekend, 12-12/12-13): do KXBTC/KXETH bracket books get
materially wider/thinner on the weekend, enough that a sibling-consistent quote would be the tight one?
Every lane P3 has tested so far (sibling maker, DVOL model, taker longshot, tail calibration) ran on weekday
books made by professional quoters. The weekend is the one book regime the ledger has never seen.

Per snapshot, per (und, close) ladder with 0.25-36 h to close, near-the-money brackets (YES mid in [0.10, 0.90]):
  touch spread ya-yb (c), touch depth min(ybs, yas), and the forward sibling band where the threshold ladder
  for the same close exists: [bid(T_lo)-ask(T_hi), ask(T_lo)-bid(T_hi)] width vs the bracket's own spread.
Grouped by regime: WKDAY-US (Mon-Fri 14:30-21:00Z), WKDAY-OFF (other Mon-Fri hours), WKEND (Sat/Sun UTC).

Pre-registered rule (re-run Mon 12-14 after 06:00Z, >= 20 WKEND snapshots):
  write a CRYPTOVOL idea "weekend-only sibling maker" only if BOTH
    (a) WKEND median near-money spread >= 2x the WKDAY-OFF median, and
    (b) the sibling band is strictly tighter than the bracket spread in >= 50% of WKEND bracket-frames;
  otherwise close the weekend lane for P3 (note it in research/notes/weekend-book.md).
Usage: python3 pods/P3/research/weekend_book.py
"""
import glob, gzip, json, statistics as st, sys, time
from collections import defaultdict

BR = {"KXBTC": "BTC", "KXETH": "ETH"}
TH = {"KXBTCD": "BTC", "KXETHD": "ETH"}


def regime(ts):
    t = time.gmtime(ts)
    if t.tm_wday >= 5:
        return "WKEND"
    hm = t.tm_hour * 60 + t.tm_min
    return "WKDAY-US" if 14 * 60 + 30 <= hm < 21 * 60 else "WKDAY-OFF"


def ok(x):
    return x is not None and x > 0


spreads, depths, band_tighter, nframes = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(set)
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    s = json.load(gzip.open(f))
    if not s.get("ok"):
        continue
    ts, rg = s["ts"], regime(s["ts"])
    brs, ths = defaultdict(list), defaultdict(dict)
    for d in s["markets"]:
        if d.get("status", "active") != "active" or not d.get("close"):
            continue
        tau = (d["close"] - ts) / 3600
        if not 0.25 <= tau <= 36:
            continue
        k = d.get("strike") or {}
        if d.get("series") in BR and k.get("type") == "between":
            brs[(BR[d["series"]], d["close"])].append(d)
        elif d.get("series") in TH and k.get("type") == "greater" and k.get("floor") is not None:
            ths[(TH[d["series"]], d["close"])][round(k["floor"], 2)] = d
    for key, rows in brs.items():
        for d in rows:
            yb, ya = d.get("yb"), d.get("ya")
            if not (ok(yb) and ok(ya)) or ya <= yb:
                continue
            mid = (yb + ya) / 2
            if not 0.10 <= mid <= 0.90:
                continue
            nframes[rg].add(ts)
            sp = round((ya - yb) * 100, 1)
            spreads[rg].append(sp)
            depths[rg].append(min(d.get("ybs") or 0, d.get("yas") or 0))
            k = d["strike"]
            lo, hi = round(k["floor"] - 0.01, 2), round(k["cap"], 2)   # T(>lo-ish) - T(>hi)
            tl = ths.get(key, {}).get(lo) or ths.get(key, {}).get(round(k["floor"], 2))
            th = ths.get(key, {}).get(hi) or ths.get(key, {}).get(round(k["cap"] + 0.01, 2))
            if tl and th and all(ok(tl.get(x)) for x in ("yb", "ya")) and all(ok(th.get(x)) for x in ("yb", "ya")):
                band = (tl["ya"] - th["yb"]) - (tl["yb"] - th["ya"])
                band_tighter[rg].append(1 if band * 100 < sp - 1e-9 else 0)

print("regime     frames  bracket-frames  spread c (p25/med/p75)   depth med  sibling band tighter (n)")
for rg in ("WKDAY-US", "WKDAY-OFF", "WKEND"):
    sp = sorted(spreads[rg])
    if not sp:
        print(f"{rg:10s} {0:6d}  -- no data yet")
        continue
    q = lambda p: sp[min(len(sp) - 1, int(p * len(sp)))]
    bt = band_tighter[rg]
    print(f"{rg:10s} {len(nframes[rg]):6d}  {len(sp):14d}  {q(.25):5.1f} / {st.median(sp):4.1f} / {q(.75):4.1f}"
          f"      {st.median(depths[rg]):8.0f}  {(sum(bt) / len(bt) if bt else float('nan')):.0%} ({len(bt)})")
w, o = spreads["WKEND"], spreads["WKDAY-OFF"]
if len(nframes["WKEND"]) >= 20 and o:
    a = st.median(w) >= 2 * st.median(o)
    bt = band_tighter["WKEND"]
    b = bool(bt) and sum(bt) / len(bt) >= 0.5
    print(f"RULE: (a) {a}  (b) {b}  -> {'WRITE weekend-maker idea' if a and b else 'CLOSE weekend lane'}")
else:
    print(f"RULE: not yet testable ({len(nframes['WKEND'])} WKEND snapshots < 20)")
