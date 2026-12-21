#!/usr/bin/env python3
"""P8: AAA gas / diesel ladders measured against SETTLEMENT OUTCOMES (2026-12-21).

READ-ONLY. Reads the synced ledger under data/ (snaps, episodes, meta/settled.json, cache/kalshi_series.json)
and one transcribed fixture next to this file (p8-aaa-ladder-outcomes-2026-12-21.outcomes.json: the `result`
field of 68 settled markets, from the public get_market tool; the ledger holds only 3 of them and the script
checks those 3). Writes nothing, calls nothing, needs no network. Stdlib only.

Run:  python3 -I research/notes/p8-aaa-ladder-outcomes-2026-12-21.py   (from the repo root; about 1 minute)

Sections printed:
  0 inventory and fixture checks      1 ladder mid vs outcome (Brier, calibration, hours to close)
  2 naive persistence model           3 maker economics on joined bids, fills supported by prints
  4 rung-class edge tests (cluster bootstrap)       5 what a seat would need
Every number in the note comes from this output (saved beside it as .out.txt).
"""
import bisect
import collections
import datetime
import glob
import gzip
import json
import math
import os
import random
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(ROOT, "data")
STEM = "p8-aaa-ladder-outcomes-2026-12-21"
SERIES = ("KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW")
SEED = 20261221
B_BOOT = 20000
PRINT_FRAC = 0.5          # config execution.maker_print_fraction, read from config below when present
ORDER_QTY = 100           # lots per quote side in the fill replay (fills are capped at this per window)
LO_BAND, HI_BAND = 0.05, 0.95


def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc)


def hhmm(ts):
    return utc(ts).strftime("%m-%d %H:%MZ")


def gname(event):
    s = event.split("-")[0]
    return ("gas" if "AAAGAS" in s else "diesel") + ("-D" if s.endswith("D") else "-W")


def subject_of(event):
    """One underlying number at one date. AAA gas on 12-21 is one subject whether read on the D or the W ladder."""
    s = event.split("-")[0]
    fuel = "gas" if "AAAGAS" in s else "diesel"
    return fuel + ":" + event.split("-")[1]


# ----------------------------------------------------------------------------------------------- loading
cfg_path = os.path.join(ROOT, "config", "fund.json")
try:
    with open(cfg_path) as fh:
        _cfg = json.load(fh)
    PRINT_FRAC = float(_cfg.get("execution", {}).get("maker_print_fraction", PRINT_FRAC))
except Exception:  # config is optional for this read-only script
    pass

with open(os.path.join(HERE, STEM + ".outcomes.json")) as fh:
    OUT = json.load(fh)
OUTCOME = {}
EVENTS = list(OUT["events"])
for ev, d in OUT["events"].items():
    for tk, v in d.items():
        OUTCOME[tk] = int(v)

with open(os.path.join(DATA, "cache", "kalshi_series.json")) as fh:
    SERIES_FEES = json.load(fh)["v"]
with open(os.path.join(DATA, "meta", "settled.json")) as fh:
    LEDGER_SETTLED = json.load(fh)


def fee_taker(px, qty):
    raw = 0.07 * qty * px * (1 - px)
    return math.ceil(raw * 100 - 1e-9) / 100 if raw > 0 else 0.0


def fee_maker(px, qty, series):
    """Maker fee exists only on series whose fee type carries maker fees (engine/fees.py)."""
    f = SERIES_FEES.get(series, {})
    if "maker" not in str(f.get("f", "")):
        return 0.0
    raw = 0.0175 * float(f.get("m", 1.0)) * qty * px * (1 - px)
    return math.ceil(raw * 100 - 1e-9) / 100 if raw > 0 else 0.0


def load_frames():
    """frames: list of (ts, [rung rows]) for the six settled events only; ALLTS: every snap ts (30-min grid)."""
    frames, allts = [], []
    other = collections.Counter()
    for f in sorted(glob.glob(os.path.join(DATA, "snaps", "*", "*.json.gz"))):
        with gzip.open(f, "rt") as fh:
            d = json.load(fh)
        allts.append(d["ts"])
        rows = []
        for m in d["markets"]:
            if m.get("series") not in SERIES:
                continue
            ev = m["event"][2:]
            if ev not in OUT["events"]:
                other[ev] += 1
                continue
            tk = m["id"][2:]
            rows.append({
                "ts": d["ts"], "ev": ev, "tk": tk, "series": m["series"], "K": m["strike"]["floor"],
                "close": m["close"], "exp": m.get("exp"), "yb": m.get("yb"), "ya": m.get("ya"),
                "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0, "vol": m.get("vol") or 0.0,
                "last": m.get("last"), "fee": m.get("fee"),
            })
        frames.append((d["ts"], rows))
    return frames, allts, other


def load_prints():
    pr = {}
    for f in sorted(glob.glob(os.path.join(DATA, "episodes", "*", "steps.jsonl.gz"))):
        with gzip.open(f, "rt") as fh:
            for line in fh:
                r = json.loads(line)
                for t in r.get("trades", []):
                    if t["t"].split("-")[0] in SERIES and t["t"] in OUTCOME:
                        pr[(t["t"], t["ts"], t["yp"], t["n"], t["side"])] = 1
    by = collections.defaultdict(list)
    for (tk, ts, yp, n, side) in pr:
        by[tk].append((ts, yp, n, side))
    for v in by.values():
        v.sort()
    return by


FRAMES, ALLTS, OTHER_EV = load_frames()
PRINTS = load_prints()
NEXT_TS = {t: (ALLTS[i + 1] if i + 1 < len(ALLTS) else None) for i, t in enumerate(ALLTS)}

# rung-frame table ---------------------------------------------------------------------------------
RF = []
for ts, rows in FRAMES:
    for r in rows:
        yb, ya = r["yb"], r["ya"]
        if yb is not None and ya is not None:
            q, p = "two", (yb + ya) / 2
        elif yb is not None:
            q, p = "bid", yb
        elif ya is not None:
            q, p = "ask", ya
        else:
            continue
        r["q"], r["p"] = q, p
        r["o"] = OUTCOME[r["tk"]]
        r["hrs"] = (r["close"] - ts) / 3600.0
        r["grp"] = gname(r["ev"])
        r["subj"] = subject_of(r["ev"])
        RF.append(r)
by_key = collections.defaultdict(list)
for r in RF:
    by_key[r["tk"]].append(r)

# ----------------------------------------------------------------------------------------------- stats
def brier(rows, key="p"):
    return sum((r[key] - r["o"]) ** 2 for r in rows) / len(rows) if rows else float("nan")


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (c - h, c + h)


def cluster_boot(items, B=B_BOOT, seed=SEED, ckey=None):
    """items: list of (cluster, weight, value). Statistic: sum(w*v)/sum(w). Resample clusters with replacement.
    Returns (estimate, se, n_clusters, ci_lo, ci_hi, frac_pos)."""
    if not items:
        return (float("nan"), float("nan"), 0, float("nan"), float("nan"), float("nan"))
    agg = collections.OrderedDict()
    for c, w, v in items:
        a = agg.setdefault(c, [0.0, 0.0])
        a[0] += w * v
        a[1] += w
    sw = sum(a[1] for a in agg.values())
    est = sum(a[0] for a in agg.values()) / sw if sw else float("nan")
    cl = list(agg.values())
    G = len(cl)
    if G < 2:
        return (est, float("nan"), G, float("nan"), float("nan"), float("nan"))
    rng = random.Random(seed)
    vals = []
    for _ in range(B):
        sn = sd = 0.0
        for _g in range(G):
            a = cl[rng.randrange(G)]
            sn += a[0]
            sd += a[1]
        if sd > 0:
            vals.append(sn / sd)
    vals.sort()
    m = sum(vals) / len(vals)
    se = math.sqrt(sum((x - m) ** 2 for x in vals) / (len(vals) - 1))
    lo, hi = vals[int(0.025 * len(vals))], vals[int(0.975 * len(vals)) - 1]
    return (est, se, G, lo, hi, sum(1 for x in vals if x > 0) / len(vals))


def fmt_c(x, d=2):
    return "   n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:+.{d}f}c"


def fmt_u(x, d=2):
    return "   n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * abs(x):.{d}f}c"


def pct(x):
    return "  n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:5.1f}%"


# =============================================================================================== 0
print("=" * 110)
print("0. INVENTORY AND FIXTURE CHECKS")
print("=" * 110)
snap_first, snap_last = ALLTS[0], ALLTS[-1]
print(f"snap frames: {len(ALLTS)} from {hhmm(snap_first)} to {hhmm(snap_last)} (30-min grid). repo data tick: see data/health.json")
print(f"settled.json holds {len(LEDGER_SETTLED)} outcomes; the fixture holds {len(OUTCOME)} (6 ladders).")
bad = 0
for k, (v, _t) in LEDGER_SETTLED.items():
    tk = k[2:]
    ok = OUTCOME.get(tk) == int(v)
    bad += (not ok)
    print(f"  ledger vs fixture {tk}: ledger {v:.0f} fixture {OUTCOME.get(tk)} {'OK' if ok else 'MISMATCH'}")
sp = os.path.join(DATA, "episodes", "2026-12-21", "settlement.json")
if os.path.exists(sp):
    with open(sp) as fh:
        for tk, v in json.load(fh).items():
            ok = OUTCOME.get(tk) == int(v)
            bad += (not ok)
            print(f"  episode settlement.json vs fixture {tk}: {v:.0f} vs {OUTCOME.get(tk)} {'OK' if ok else 'MISMATCH'}")
print(f"mismatches: {bad}")
print("series fee records (data/cache/kalshi_series.json):",
      {s: SERIES_FEES.get(s) for s in SERIES + ('KXAAAGASM',)})
print("market fee flag seen in snaps (all rung-frames):",
      dict(collections.Counter(tuple(r["fee"]) if r["fee"] else None for r in RF)))
print(f"maker print fraction used: {PRINT_FRAC}; fill replay order size: {ORDER_QTY} lots per side per 30-min window")
print(f"not scored (their markets had not closed when the fixture was pulled): {dict(OTHER_EV)} rung-frames")

# brackets from settled outcomes
BRACKET = {}
for ev, d in OUT["events"].items():
    ks = {}
    for tk, v in d.items():
        if ev.startswith("KXAAAGAS"):
            kk = float(tk.rsplit("-", 1)[1])
        else:
            kk = float(tk.rsplit("-T", 1)[1])
        ks[kk] = v
    yes = [k for k, v in ks.items() if v == 1]
    no = [k for k, v in ks.items() if v == 0]
    mono = (max(yes) < min(no))
    BRACKET[ev] = (max(yes), min(no))
    print(f"{ev}: settled bracket value in ({max(yes):.3f}, {min(no):.3f}]  rungs {len(ks)} (yes {len(yes)} / no {len(no)})  monotone: {mono}")

print("\nsubject-days (one underlying number at one date):")
subj_ev = collections.defaultdict(list)
for ev in EVENTS:
    subj_ev[subject_of(ev)].append(ev)
for s, evs in sorted(subj_ev.items()):
    print(f"  {s}: ladders {evs}")
print(f"=> {len(subj_ev)} independent subject-days on {len(EVENTS)} ladders (and the two fuels share the same weekday, so even 4 is generous).")

print("\nper-ladder coverage in the ledger:")
print(f"{'ladder':22s} {'first frame':>12s} {'last frame':>12s} {'frames':>6s} {'rungs':>5s} {'rung-frames':>11s} {'two-sided':>9s} {'in-band':>7s} {'hrs to close first':>18s}")
for ev in EVENTS:
    rs = [r for r in RF if r["ev"] == ev]
    fr = sorted({r["ts"] for r in rs})
    two = [r for r in rs if r["q"] == "two"]
    inb = [r for r in two if LO_BAND <= r["p"] <= HI_BAND]
    print(f"{ev:22s} {hhmm(fr[0]):>12s} {hhmm(fr[-1]):>12s} {len(fr):6d} {len({r['tk'] for r in rs}):5d} {len(rs):11d} {len(two):9d} {len(inb):7d} {rs[0]['hrs']:18.1f}")
n_inb = sum(1 for r in RF if r["q"] == "two" and LO_BAND <= r["p"] <= HI_BAND)
print(f"total rung-frames {len(RF)}; two-sided {sum(1 for r in RF if r['q']=='two')}; in-band (two-sided, mid 0.05-0.95) {n_inb}")
print(f"quote types: {dict(collections.Counter(r['q'] for r in RF))}")

# =============================================================================================== 1
print("\n" + "=" * 110)
print("1. LADDER MID vs SETTLEMENT OUTCOME")
print("=" * 110)
print("p = (bid+ask)/2 when two-sided; bid-only rungs use the bid, ask-only rungs the ask (a bound, not a mid).")
print("Rung-frames are 30 minutes apart on the same rung, so n counts frames and is NOT independent; 'rungs' and 'subj' give the clusters.\n")


def calib_table(rows, edges, label):
    print(f"{label}")
    print(f"{'bucket':>12s} {'n_frm':>6s} {'rungs':>5s} {'ladders':>7s} {'subj':>4s} {'mean p':>7s} {'YES rate':>8s} {'rung-level YES':>14s} {'Wilson95 (rung)':>16s} {'Brier':>7s}  one-sided")
    for lo, hi in zip(edges[:-1], edges[1:]):
        rs = [r for r in rows if lo <= r["p"] < hi or (hi == edges[-1] and r["p"] == hi)]
        if not rs:
            print(f"{lo:5.2f}-{hi:4.2f}  (none)")
            continue
        rungs = {}
        for r in rs:
            rungs.setdefault(r["tk"], []).append(r)
        rk = sum(1 for v in rungs.values() if v[0]["o"] == 1)
        wl = wilson(rk, len(rungs))
        osd = sum(1 for r in rs if r["q"] != "two") / len(rs)
        print(f"{lo:5.2f}-{hi:4.2f}  {len(rs):6d} {len(rungs):5d} {len({r['ev'] for r in rs}):7d} {len({r['subj'] for r in rs}):4d} "
              f"{sum(r['p'] for r in rs)/len(rs):7.3f} {pct(sum(r['o'] for r in rs)/len(rs)):>8s} {rk:>5d}/{len(rungs):<4d}     "
              f"{wl[0]:5.2f}-{wl[1]:4.2f}      {brier(rs):7.4f}  {pct(osd)}")
    print()


EDGES = [0.0, 0.02, 0.05, 0.15, 0.35, 0.65, 0.85, 0.95, 0.98, 1.0001]
calib_table(RF, EDGES, "1a. All quoted rung-frames, by price bucket:")
print(f"overall Brier {brier(RF):.4f} on {len(RF)} rung-frames; always-0.5 baseline 0.2500; base rate YES {pct(sum(r['o'] for r in RF)/len(RF))}")
MISS = {"KXAAAGASD-26DEC21-3.3400", "KXAAAGASW-26DEC21-3.3400"}   # the one rung (gas 12-21, strike 3.340, on both ladders) that carries the misses
RF_EX = [r for r in RF if r["tk"] not in MISS]
print(f"without the gas 12-21 3.340 rung (both ladders; {len(RF)-len(RF_EX)} rung-frames): Brier {brier(RF_EX):.4f}; in-band two-sided Brier "
      f"{brier([r for r in RF_EX if r['q']=='two' and LO_BAND<=r['p']<=HI_BAND]):.4f} on {len([r for r in RF_EX if r['q']=='two' and LO_BAND<=r['p']<=HI_BAND])} frames")
calib_table(RF_EX, EDGES, "1a-ex. Same table without that rung:")
live = [r for r in RF if r["q"] == "two" and LO_BAND <= r["p"] <= HI_BAND]
print(f"in-band two-sided only: n={len(live)} Brier {brier(live):.4f} (always-0.5: 0.2500; always-base-rate: "
      f"{(lambda b: sum((b-r['o'])**2 for r in live)/len(live))(sum(r['o'] for r in live)/len(live)):.4f}) mean(o-p) {fmt_c(sum(r['o']-r['p'] for r in live)/len(live))}")
print()

print("1b. By hours to close (all quoted rung-frames | in-band two-sided):")
HB = [(0, 2), (2, 6), (6, 12), (12, 24), (24, 99)]
print(f"{'hrs':>8s} | {'n':>5s} {'Brier':>7s} {'ex-3.340':>8s} {'mean(o-p)':>10s} | {'n_in':>5s} {'rungs':>5s} {'Brier':>7s} {'mean p':>7s} {'YES':>6s} {'mean(o-p)':>10s} {'mean spread':>11s}")
for lo, hi in HB:
    rs = [r for r in RF if lo <= r["hrs"] < hi]
    lv = [r for r in live if lo <= r["hrs"] < hi]
    sp = (sum(r["ya"] - r["yb"] for r in lv) / len(lv)) if lv else float("nan")
    rx = [r for r in rs if r["tk"] not in MISS]
    print(f"{lo:3d}-{hi:<4d} | {len(rs):5d} {brier(rs):7.4f} {brier(rx):8.4f} {fmt_c(sum(r['o']-r['p'] for r in rs)/len(rs) if rs else float('nan')):>10s} | "
          f"{len(lv):5d} {len({r['tk'] for r in lv}):5d} {brier(lv):7.4f} {sum(r['p'] for r in lv)/len(lv) if lv else float('nan'):7.3f} "
          f"{pct(sum(r['o'] for r in lv)/len(lv) if lv else float('nan')):>6s} {fmt_c(sum(r['o']-r['p'] for r in lv)/len(lv) if lv else float('nan')):>10s} {fmt_c(sp):>11s}")
print()

print("1c. By ladder (all quoted | in-band two-sided):")
print(f"{'ladder':22s} {'n':>5s} {'Brier':>7s} | {'n_in':>5s} {'Brier':>7s} {'mean(o-p)':>10s}")
for ev in EVENTS:
    rs = [r for r in RF if r["ev"] == ev]
    lv = [r for r in live if r["ev"] == ev]
    print(f"{ev:22s} {len(rs):5d} {brier(rs):7.4f} | {len(lv):5d} {brier(lv):7.4f} {fmt_c(sum(r['o']-r['p'] for r in lv)/len(lv) if lv else float('nan')):>10s}")
print()

print("1d. Favourite / longshot check (rung-level clusters; frames in brackets):")
for name, sel in [("p >= 0.90", lambda r: r["p"] >= 0.90), ("p >= 0.95", lambda r: r["p"] >= 0.95), ("p >= 0.98", lambda r: r["p"] >= 0.98),
                  ("p <= 0.10", lambda r: r["p"] <= 0.10), ("p <= 0.05", lambda r: r["p"] <= 0.05), ("p <= 0.02", lambda r: r["p"] <= 0.02)]:
    rs = [r for r in RF if sel(r)]
    rungs = collections.defaultdict(list)
    for r in rs:
        rungs[r["tk"]].append(r)
    fav = name.startswith("p >=")
    # a "miss" is a rung whose outcome contradicts the favourite/longshot side in at least one frame
    miss_rungs = {tk for tk, v in rungs.items() if any((r["o"] == 0) if fav else (r["o"] == 1) for r in v)}
    k = sum(1 for v in rungs.values() if v[0]["o"] == (1 if fav else 0))
    wl = wilson(k, len(rungs))
    print(f"  {name}: frames {len(rs)} (YES rate {pct(sum(r['o'] for r in rs)/len(rs))}), rungs {len(rungs)}, "
          f"rungs on the expected side {k}/{len(rungs)} (Wilson95 {wl[0]:.2f}-{wl[1]:.2f}), rungs that went the other way: {len(miss_rungs)}")
print()
print("   every rung that went against its own price at some point (frame prices <=0.10 or >=0.90, outcome the other way):")
for tk, v in sorted(by_key.items()):
    o = v[0]["o"]
    wrong = [r for r in v if (o == 1 and r["p"] <= 0.10) or (o == 0 and r["p"] >= 0.90)]
    if not wrong:
        continue
    ws = sorted(r["p"] for r in wrong)
    print(f"   {tk:30s} outcome {'YES' if o else 'NO '}  wrong-side frames {len(wrong):3d}/{len(v):3d}  price range in those frames {ws[0]:.2f}-{ws[-1]:.2f}  "
          f"first {hhmm(v[0]['ts'])} p={v[0]['p']:.2f}  last frame p={v[-1]['p']:.2f} ({v[-1]['q']})  vol {v[-1]['vol']:.0f}")
print()

# ladder-implied median (0.5 crossing) at first and last frame vs settled bracket


def ladder_median(rows):
    pts = sorted((r["K"], r["p"]) for r in rows)
    for (k1, p1), (k2, p2) in zip(pts[:-1], pts[1:]):
        if p1 >= 0.5 > p2:
            return k1 + (p1 - 0.5) / (p1 - p2) * (k2 - k1)
    return float("nan")


print("1d2. Decisive rungs: every rung that was priced inside 0.05-0.95 (two-sided) in at least one frame, with its whole price path:")
print(f"{'rung':28s} {'ladder':>8s} {'frames':>6s} {'in-band':>7s} {'first p':>8s} {'min p':>6s} {'max p':>6s} {'last p':>7s} outcome")
for tk, v in sorted(by_key.items()):
    ib = [r for r in v if r["q"] == "two" and LO_BAND <= r["p"] <= HI_BAND]
    if not ib:
        continue
    ps = [r["p"] for r in v]
    print(f"{tk:28s} {v[0]['grp']:>8s} {len(v):6d} {len(ib):7d} {v[0]['p']:8.3f} {min(ps):6.3f} {max(ps):6.3f} {v[-1]['p']:7.3f} {'YES' if v[0]['o'] else 'NO'}")
print()

print("1e. Ladder-implied median (linear 0.5 crossing, prices as above) vs the settled bracket:")
print(f"{'ladder':22s} {'first frame':>12s} {'median':>8s} | {'last frame':>12s} {'median':>8s} | settled value in      | last-frame error vs bracket mid (c)")
LAST_MED = {}
for ev in EVENTS:
    fr = sorted({r["ts"] for r in RF if r["ev"] == ev})
    m0 = ladder_median([r for r in RF if r["ev"] == ev and r["ts"] == fr[0]])
    m1 = ladder_median([r for r in RF if r["ev"] == ev and r["ts"] == fr[-1]])
    lo, hi = BRACKET[ev]
    LAST_MED[ev] = m1
    print(f"{ev:22s} {hhmm(fr[0]):>12s} {m0:8.4f} | {hhmm(fr[-1]):>12s} {m1:8.4f} | ({lo:.3f},{hi:.3f}] | {100*(m1-(lo+hi)/2):+.2f}")
print()

# =============================================================================================== 2
print("=" * 110)
print("2. NAIVE PERSISTENCE MODEL (no model of wholesale, no look-ahead)")
print("=" * 110)
print("""Fair for 'AAA on day d > K' = P(U + e > K), U uniform on the latest KNOWN level bracket, e ~ N(0, s^2), clipped to [0.01, 0.99].
Latest known level (variant A) = the previous ladder's decided rungs at ITS last frame before close (rungs priced >=0.95 are above the value,
<=0.05 below), which is public in the ledger from that frame on. Variant B uses the settled outcomes of the previous ladder (known from its
expiry, 15:00Z); the script prints whether A and B agree. Previous ladder for D(d) is D(d-1); for the weekly it is the day before the Monday
settle (D 12-20). First-day ladders have no previous ladder in the ledger and are NOT scored here (frames before the level is known are dropped).""")

PREV = {  # ladder -> ladder whose settled level is the persistence anchor, and the series' step group
    "KXAAAGASD-26DEC21": "KXAAAGASD-26DEC20",
    "KXAAAGASW-26DEC21": "KXAAAGASD-26DEC20",
    "KXDIESELD-26DEC21": "KXDIESELD-26DEC20",
    "KXDIESELW-26DEC21": "KXDIESELD-26DEC20",
}


def decided_bracket(prev_ev):
    """latest decided-rung bracket from the last frame of prev_ev (variant A) and its timestamp."""
    fr = sorted({r["ts"] for r in RF if r["ev"] == prev_ev})
    t = fr[-1]
    rows = [r for r in RF if r["ev"] == prev_ev and r["ts"] == t]
    # also pool the last 3 frames: a rung with no quote in the last frame is still decided
    lo = max([r["K"] for r in RF if r["ev"] == prev_ev and r["ts"] in fr[-3:] and r["p"] >= 0.95], default=None)
    hi = min([r["K"] for r in RF if r["ev"] == prev_ev and r["ts"] in fr[-3:] and r["p"] <= 0.05], default=None)
    return lo, hi, t


ANCH = {}
for ev, pv in PREV.items():
    lo, hi, t = decided_bracket(pv)
    ANCH[ev] = (lo, hi, t, BRACKET[pv])
    print(f"  anchor for {ev}: from {pv} last frames {hhmm(t)}: decided bracket ({lo}, {hi})   settled bracket of {pv}: {BRACKET[pv]}   "
          f"A==B: {lo is not None and hi is not None and abs(lo-BRACKET[pv][0])<1e-9 and abs(hi-BRACKET[pv][1])<1e-9}")

print("\nMeasured one-day steps (bracket to bracket, from settled outcomes only; the ledger has ONE adjacent day pair per fuel):")
STEP = {}
for fuel, a, b in [("gas", "KXAAAGASD-26DEC20", "KXAAAGASD-26DEC21"), ("diesel", "KXDIESELD-26DEC20", "KXDIESELD-26DEC21")]:
    (l0, h0), (l1, h1) = BRACKET[a], BRACKET[b]
    dmin, dmax = l1 - h0, h1 - l0
    STEP[fuel] = (dmin, dmax)
    print(f"  {fuel}: value(d0) in ({l0:.3f},{h0:.3f}], value(d1) in ({l1:.3f},{h1:.3f}] => step in ({100*dmin:+.1f}c, {100*dmax:+.1f}c), mid {100*(dmin+dmax)/2:+.2f}c")
S_MEAS = {"gas": 0.005, "diesel": 0.035}
# ex-ante alternative: s.d. of the ladder-implied median per 30 min, from frames BEFORE the anchor time, scaled to one day by sqrt(48)
ANCHOR_T = min(a[2] for a in [decided_bracket(pv) for pv in set(PREV.values())])
S_EXANTE = {}
for fuel in ("gas", "diesel"):
    diffs = []
    for ev in EVENTS:
        if (fuel == "gas") != ("AAAGAS" in ev):
            continue
        fr = sorted({r["ts"] for r in RF if r["ev"] == ev and r["ts"] <= ANCHOR_T})
        ms = [ladder_median([r for r in RF if r["ev"] == ev and r["ts"] == t]) for t in fr]
        for a, b in zip(ms[:-1], ms[1:]):
            if a == a and b == b:
                diffs.append(b - a)
    if len(diffs) > 2:
        S_EXANTE[fuel] = statistics.pstdev(diffs) * math.sqrt(48)
    print(f"  ex-ante ladder-median step ({fuel}): {len(diffs)} 30-min changes before {hhmm(ANCHOR_T)}, s.d. {100*statistics.pstdev(diffs) if diffs else float('nan'):.3f}c per frame -> {100*S_EXANTE.get(fuel, float('nan')):.2f}c per day if frames were independent")
print(f"  step s.d. used as 'measured' (IN-SAMPLE: it is the very day pair that is scored, so it is not a clean forecast input): gas {100*S_MEAS['gas']:.1f}c (the upper bound of |step|, one observation), diesel {100*S_MEAS['diesel']:.1f}c (mid of the one observed move). "
      f"Both come from ONE day pair per fuel; the sensitivity grid below does not rely on them.")


def phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def persist_p(K, lo, hi, s, n=60):
    if s <= 0:
        return 1.0 if (lo + hi) / 2 > K else 0.0
    tot = 0.0
    for i in range(n):
        u = lo + (hi - lo) * (i + 0.5) / n
        tot += 1 - phi((K - u) / s)
    return min(0.99, max(0.01, tot / n))


def pers_rows(rows, sfun):
    out = []
    for r in rows:
        a = ANCH.get(r["ev"])
        if not a or r["ts"] < a[2]:
            continue
        r2 = dict(r)
        r2["pp"] = persist_p(r["K"], a[0], a[1], sfun(r))
        out.append(r2)
    return out


def sdiag(name, rows, keys):
    base = brier(rows, "p")
    line = f"{name:34s} n={len(rows):4d} ladder {base:.4f}"
    for k in keys:
        line += f" | {k} {brier(rows, k):.4f}"
    print(line)


print("\n2a. Brier on identical rung-frames (ladder mid vs persistence), step s.d. as measured per fuel:")
meas = pers_rows(RF, lambda r: S_MEAS[r["grp"].split("-")[0]])
meas_live = [r for r in meas if r["q"] == "two" and LO_BAND <= r["p"] <= HI_BAND]
for nm, rows in [("all quoted rung-frames", meas), ("in-band two-sided", meas_live)]:
    sdiag(nm, rows, ["pp"])
for ev in PREV:
    rs = [r for r in meas if r["ev"] == ev]
    rl = [r for r in meas_live if r["ev"] == ev]
    print(f"   {ev:22s} all n={len(rs):4d} ladder {brier(rs,'p'):.4f} persist {brier(rs,'pp'):.4f} | in-band n={len(rl):3d} ladder {brier(rl,'p'):.4f} persist {brier(rl,'pp'):.4f}")
print()
print("2b. Sensitivity of the persistence Brier to the step s.d. (same scored rows; in-band two-sided / all quoted):")
print(f"{'s.d. (c)':>9s} | {'in-band: ladder':>15s} {'persist':>8s} {'diff':>8s} | {'all: ladder':>11s} {'persist':>8s} {'diff':>8s}   by fuel in-band: gas persist / diesel persist (ladder)")
for s_c in [0.1, 0.25, 0.5, 1.0, 2.0, 3.5, 5.0]:
    rr = pers_rows(RF, lambda r, s_c=s_c: s_c / 100)
    rl = [r for r in rr if r["q"] == "two" and LO_BAND <= r["p"] <= HI_BAND]
    g = [r for r in rl if r["grp"].startswith("gas")]
    d = [r for r in rl if r["grp"].startswith("diesel")]
    print(f"{s_c:9.2f} | {brier(rl,'p'):15.4f} {brier(rl,'pp'):8.4f} {brier(rl,'pp')-brier(rl,'p'):+8.4f} | {brier(rr,'p'):11.4f} {brier(rr,'pp'):8.4f} {brier(rr,'pp')-brier(rr,'p'):+8.4f}   "
          f"{brier(g,'pp'):.4f} ({brier(g,'p'):.4f}) / {brier(d,'pp'):.4f} ({brier(d,'p'):.4f})  n_gas {len(g)} n_diesel {len(d)}")

if S_EXANTE:
    rr = pers_rows(RF, lambda r: max(0.0005, S_EXANTE.get(r["grp"].split("-")[0], 0.005)))
    rl = [r for r in rr if r["q"] == "two" and LO_BAND <= r["p"] <= HI_BAND]
    g = [r for r in rl if r["grp"].startswith("gas")]
    d = [r for r in rl if r["grp"].startswith("diesel")]
    print(f"  ex-ante s.d. ({', '.join(f'{k} {100*v:.2f}c' for k, v in S_EXANTE.items())}) | in-band: ladder {brier(rl,'p'):.4f} persist {brier(rl,'pp'):.4f} diff {brier(rl,'pp')-brier(rl,'p'):+.4f} | "
          f"all: ladder {brier(rr,'p'):.4f} persist {brier(rr,'pp'):.4f} | gas {brier(g,'pp'):.4f} ({brier(g,'p'):.4f}) diesel {brier(d,'pp'):.4f} ({brier(d,'p'):.4f})")
print("\n2c. Paired difference (persistence - ladder) in squared error, in-band two-sided, measured s.d., cluster bootstrap by subject-day and by ladder:")
for ck in ("subj", "ev"):
    items = [(r[ck], 1.0, (r["pp"] - r["o"]) ** 2 - (r["p"] - r["o"]) ** 2) for r in meas_live]
    est, se, G, lo, hi, fp = cluster_boot(items)
    print(f"   clusters={ck:5s} G={G}: mean diff {est:+.4f} (SE {se:.4f}, 95% {lo:+.4f}..{hi:+.4f}); persistence better in {pct(1-fp) if fp==fp else 'n/a'} of resamples")
items = [(r["subj"], 1.0, (r["pp"] - r["o"]) ** 2 - (r["p"] - r["o"]) ** 2) for r in meas]
est, se, G, lo, hi, fp = cluster_boot(items)
print(f"   all quoted rows, subject-day clusters G={G}: mean diff {est:+.5f} (SE {se:.5f})")
print("   per subject-day (in-band, measured s.d.):")
for sj in sorted({r["subj"] for r in meas_live}):
    rs = [r for r in meas_live if r["subj"] == sj]
    print(f"     {sj:14s} n={len(rs):3d} ladder {brier(rs,'p'):.4f} persistence {brier(rs,'pp'):.4f}")

print("\n2d. What persistence said about the rungs the ladder got wrong (outcome vs ladder p vs persistence pp, measured s.d.), first and last scored frame:")
for tk in ["KXAAAGASD-26DEC21-3.3400", "KXAAAGASW-26DEC21-3.3400", "KXAAAGASD-26DEC21-3.3350", "KXAAAGASD-26DEC21-3.3450",
           "KXDIESELD-26DEC21-T5.020", "KXDIESELD-26DEC21-T5.025", "KXDIESELW-26DEC21-T5.02"]:
    rs = [r for r in meas if r["tk"] == tk]
    if not rs:
        continue
    for r in (rs[0], rs[len(rs) // 2], rs[-1]):
        print(f"   {tk:28s} {hhmm(r['ts'])} hrs {r['hrs']:5.1f} ladder p {r['p']:.3f} ({r['q']}) persistence {r['pp']:.3f} outcome {r['o']}")

# =============================================================================================== 3
print("=" * 110)
print("3. MAKER ECONOMICS ON JOINED BIDS (rungs two-sided with mid 0.05-0.95), AGAINST OUTCOMES")
print("=" * 110)
print("""A maker joins the best YES bid (price yb) and the best NO bid (price nb = 1 - ya) on each in-band rung each 30-min frame and holds any fill
to settlement. Edge per contract: YES bid = outcome - yb; NO bid = (1 - outcome) - nb. Fees: the maker fee is 0 on all four series (fee type
'quadratic'; maker fees only on '*_with_maker_fees', e.g. KXAAAGASM); a taker exit would pay ceil(0.07 C p (1-p)). Two views:
  (i)  QUOTE-LEVEL: every in-band rung-frame, one side at a time, no fill model (the outcome minus the quote);
  (ii) FILL-SUPPORTED: only contracts that the recorded prints support under engine/broker.py rules (taker on the other side, print at or
       through the limit, 50% of the print, queue ahead = displayed size at the bid for at-level prints, window = this frame to the next,
       a fresh quote each frame so the queue restarts, order size 100 lots per side).
Note the identity: the YES-bid edge is (half-spread + outcome - mid) and the NO-bid edge is (half-spread - (outcome - mid)); the two sides
average to exactly the half-spread, so 'both sides filling equally' is a spread cap, not a measured edge. All outcome content is in which side fills.""")

inb = [r for r in RF if r["q"] == "two" and LO_BAND <= r["p"] <= HI_BAND]
sp = sorted(100 * (r["ya"] - r["yb"]) for r in inb)


def qtl(xs, q):
    if not xs:
        return float("nan")
    xs = sorted(xs)
    i = (len(xs) - 1) * q
    lo = int(math.floor(i))
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


# forward volume: change in cumulative vol from this frame to the next frame of the same rung (only when that frame is the next snap)
for tk, rs in by_key.items():
    rs.sort(key=lambda r: r["ts"])
    for i, r in enumerate(rs):
        nxt = rs[i + 1] if i + 1 < len(rs) else None
        r["win_end"] = NEXT_TS.get(r["ts"])
        r["fvol"] = (nxt["vol"] - r["vol"]) if (nxt is not None and r["win_end"] is not None and abs(nxt["ts"] - r["win_end"]) < 1) else None

print(f"\n3a. In-band rung-frames: {len(inb)} on {len({r['tk'] for r in inb})} rungs, {len({r['ev'] for r in inb})} ladders, {len({r['subj'] for r in inb})} subject-days "
      f"(of {len(subj_ev)}; the other has none)")
print(f"   spread (c): mean {statistics.mean(sp):.2f}, p10 {qtl(sp,.1):.1f}, median {qtl(sp,.5):.1f}, p90 {qtl(sp,.9):.1f}; share at 1c {pct(sum(1 for x in sp if x<1.5)/len(sp))}, >=3c {pct(sum(1 for x in sp if x>=2.5)/len(sp))}")
for g in ("gas-D", "gas-W", "diesel-D", "diesel-W"):
    s_ = [100 * (r["ya"] - r["yb"]) for r in inb if r["grp"] == g]
    if s_:
        print(f"      {g:9s} n={len(s_):3d} spread mean {statistics.mean(s_):.2f}c median {statistics.median(s_):.1f}c")
ybs = [r["ybs"] for r in inb]
yas = [r["yas"] for r in inb]
print(f"   displayed size at the touch (contracts): YES bid median {qtl(ybs,.5):.0f} (p10 {qtl(ybs,.1):.0f}, p90 {qtl(ybs,.9):.0f}); YES ask median {qtl(yas,.5):.0f} (p10 {qtl(yas,.1):.0f}, p90 {qtl(yas,.9):.0f})")
dv = [r["fvol"] for r in inb if r["fvol"] is not None and r["fvol"] >= 0]
print(f"   volume traded on the rung in the 30 minutes after an in-band frame (change in cumulative vol; n={len(dv)} windows): "
      f"median {qtl(dv,.5):.0f}, p25 {qtl(dv,.25):.0f}, p75 {qtl(dv,.75):.0f}, p90 {qtl(dv,.9):.0f}, sum {sum(dv):.0f}; windows with no volume: {sum(1 for x in dv if x<=0.5)}")
alldv = [r["fvol"] for r in RF if r["fvol"] is not None and r["fvol"] >= 0]
print(f"   in-band windows carry {pct(sum(dv)/sum(alldv))} of the {sum(alldv):.0f} contracts traded in all scored 30-min windows of these six ladders (the rest trades on decided rungs, at 1-2c from 0 or 1)")
print(f"   per subject-day: ", {s: (len([r for r in inb if r['subj']==s]), round(sum(r['fvol'] for r in inb if r['subj']==s and r['fvol'] and r['fvol']>0))) for s in sorted(subj_ev)}, "(in-band frames, contracts traded in their windows)")


def win_prints(tk, t0, t1):
    pl = PRINTS.get(tk, [])
    i = bisect.bisect_right(pl, (t0, 9e9, 9e9, "z"))
    out = []
    while i < len(pl) and pl[i][0] <= t1:
        out.append(pl[i])
        i += 1
    return out


def sim_bid(tk, t0, t1, side, L, q_ahead):
    """Broker rules for one post-only bid of ORDER_QTY lots over (t0, t1]: returns contracts filled (floor).
    side 'Y' = YES bid at L; side 'N' = NO bid at L (hit by taker YES buys at yes-price >= 1 - L)."""
    got, q = 0.0, q_ahead
    for (ts, yp, n, ps) in win_prints(tk, t0, t1):
        if side == "Y":
            if ps != "no" or yp > L + 1e-9:
                continue
            at = abs(yp - L) < 1e-6
        else:
            px = round(1 - yp, 6)
            if ps != "yes" or px > L + 1e-9:
                continue
            at = abs(px - L) < 1e-6
        avail = PRINT_FRAC * n
        if at:
            if q >= avail:
                q -= avail
                continue
            avail -= q
            q = 0.0
        got += min(avail, ORDER_QTY - got)
        if got >= ORDER_QTY:
            break
    return math.floor(min(ORDER_QTY, got) + 1e-9)


FILLS = []
for r in inb:
    t1 = r["win_end"]
    r["tape_n"] = None
    r["fill_Y"] = r["fill_N"] = 0
    if t1 is None:
        continue
    r["tape_n"] = sum(n for (_, _, n, _) in win_prints(r["tk"], r["ts"], t1))
    for side, L, q0 in (("Y", r["yb"], r["ybs"]), ("N", round(1 - r["ya"], 6), r["yas"])):
        take = sim_bid(r["tk"], r["ts"], t1, side, L, q0)
        r["fill_" + side] = take
        if take >= 1:
            edge = (r["o"] - L) if side == "Y" else ((1 - r["o"]) - L)
            FILLS.append({"r": r, "side": side, "n": take, "L": L, "edge": edge, "fee": fee_maker(L, take, r["series"])})

cov_t = cov_v = 0.0
cov_rows = []
for r in inb:
    if r["tape_n"] is not None and r["fvol"] is not None and r["fvol"] >= 0:
        cov_t += r["tape_n"]
        cov_v += r["fvol"]
        cov_rows.append((r["grp"], r["tape_n"], r["fvol"]))
n_win = sum(1 for r in inb if r["win_end"] is not None)
n_win_tape0 = sum(1 for r in inb if r["win_end"] is not None and (r["tape_n"] or 0) == 0)
print(f"\n3b. Print coverage on the windows I can score: tape {cov_t:.0f} contracts vs change in cumulative vol {cov_v:.0f} = {pct(cov_t/cov_v if cov_v else float('nan'))}")
for g in sorted({g for g, _, _ in cov_rows}):
    a = sum(t for gg, t, _ in cov_rows if gg == g)
    b = sum(v for gg, _, v in cov_rows if gg == g)
    print(f"      {g:9s} tape {a:8.0f} vol {b:9.0f} coverage {pct(a/b if b else float('nan'))}  windows {sum(1 for gg,_,_ in cov_rows if gg==g)}")
print(f"      in-band windows scored {n_win}; windows with zero recorded prints: {n_win_tape0} ({pct(n_win_tape0/n_win if n_win else float('nan'))}). Every fill count below is a FLOOR (as in MAKER-804).")

for r in inb:
    r["eY"] = r["o"] - r["yb"]
    r["eN"] = (1 - r["o"]) - (1 - r["ya"])
    r["eB"] = 0.5 * (r["eY"] + r["eN"])
    r["half"] = 0.5 * (r["ya"] - r["yb"])
    r["bias"] = r["o"] - r["p"]

print("\n3c. QUOTE-LEVEL gross edge per contract, joined bid held to settlement, ALL in-band rung-frames (no fill model):")
print(f"   n={len(inb)}  YES-bid {fmt_c(sum(r['eY'] for r in inb)/len(inb))}  NO-bid {fmt_c(sum(r['eN'] for r in inb)/len(inb))}  mean half-spread {fmt_c(sum(r['half'] for r in inb)/len(inb))}  mean (outcome - mid) {fmt_c(sum(r['bias'] for r in inb)/len(inb))}")
print("   by subject-day:")
for sj in sorted({r["subj"] for r in inb}):
    rs = [r for r in inb if r["subj"] == sj]
    print(f"      {sj:14s} n={len(rs):3d} ({len(rs)/len(inb):5.1%} of frames)  YES-bid {fmt_c(sum(r['eY'] for r in rs)/len(rs))}  NO-bid {fmt_c(sum(r['eN'] for r in rs)/len(rs))}  half-spread {fmt_c(sum(r['half'] for r in rs)/len(rs))}  (o - mid) {fmt_c(sum(r['bias'] for r in rs)/len(rs))}")
print("   by rung (the whole in-band sample is these rungs):")
print(f"      {'rung':28s} {'n':>3s} {'out':>3s} {'mean mid':>8s} {'mean yb':>8s} {'YES-bid':>9s} {'NO-bid':>9s} {'spread':>7s}")
for tk in sorted({r["tk"] for r in inb}):
    rs = [r for r in inb if r["tk"] == tk]
    print(f"      {tk:28s} {len(rs):3d} {'Y' if rs[0]['o'] else 'N':>3s} {sum(r['p'] for r in rs)/len(rs):8.3f} {sum(r['yb'] for r in rs)/len(rs):8.3f} "
          f"{fmt_c(sum(r['eY'] for r in rs)/len(rs)):>9s} {fmt_c(sum(r['eN'] for r in rs)/len(rs)):>9s} {fmt_c(sum(r['ya']-r['yb'] for r in rs)/len(rs)):>7s}")
for ck, lab in (("subj", "subject-day"), ("ev", "ladder")):
    for nm, key in (("YES-bid", "eY"), ("NO-bid", "eN")):
        est, se, G, lo, hi, fp = cluster_boot([(r[ck], 1.0, r[key]) for r in inb])
        print(f"   {nm} by {lab:11s} clusters G={G}: {fmt_c(est)}  bootstrap SE {fmt_u(se)}  95% [{fmt_c(lo)}, {fmt_c(hi)}]  (SE with G<=5 is a floor, not a standard error)")
exm = [r for r in inb if r["tk"] not in MISS]
print(f"   WITHOUT the gas 12-21 3.340 rung: n={len(exm)} YES-bid {fmt_c(sum(r['eY'] for r in exm)/len(exm))} NO-bid {fmt_c(sum(r['eN'] for r in exm)/len(exm))} half-spread {fmt_c(sum(r['half'] for r in exm)/len(exm))}")

print("\n3d. FILL-SUPPORTED (prints in the window, broker rules, floor of contracts):")
tot = sum(f["n"] for f in FILLS)
print(f"   in-band windows scored {n_win}; fills {len(FILLS)} (YES-bid {sum(1 for f in FILLS if f['side']=='Y')}, NO-bid {sum(1 for f in FILLS if f['side']=='N')}); contracts {tot}; "
      f"rung-windows with fills on both sides {sum(1 for r in inb if r['fill_Y']>=1 and r['fill_N']>=1)}; subject-days with any fill {len({f['r']['subj'] for f in FILLS})}")
if FILLS:
    gross = sum(f["n"] * f["edge"] for f in FILLS)
    fees = sum(f["fee"] for f in FILLS)
    print(f"   gross {gross:+.2f}$ on {tot} contracts = {fmt_c(gross/tot)}/contract; maker fees {fees:.2f}$; net {fmt_c((gross-fees)/tot)}/contract; half-spread of those windows {fmt_c(sum(f['n']*f['r']['half'] for f in FILLS)/tot)}")
    for side in ("Y", "N"):
        fs = [f for f in FILLS if f["side"] == side]
        if fs:
            n_ = sum(f["n"] for f in fs)
            print(f"      {'YES bid' if side=='Y' else 'NO bid ':8s}: {len(fs):3d} fills {n_:5d} contracts, mean limit {sum(f['L']*f['n'] for f in fs)/n_:.3f}, edge {fmt_c(sum(f['n']*f['edge'] for f in fs)/n_)}")
    for sj in sorted({f["r"]["subj"] for f in FILLS}):
        fs = [f for f in FILLS if f["r"]["subj"] == sj]
        n_ = sum(f["n"] for f in fs)
        print(f"      {sj:14s}: {len(fs):3d} fills {n_:5d} contracts edge {fmt_c(sum(f['n']*f['edge'] for f in fs)/n_)}  gross {sum(f['n']*f['edge'] for f in fs):+.2f}$")
    print("   by rung and side:")
    byr = collections.defaultdict(list)
    for f in FILLS:
        byr[(f["r"]["tk"], f["side"])].append(f)
    for (tk, sd), fs in sorted(byr.items(), key=lambda kv: -sum(f["n"] for f in kv[1])):
        n_ = sum(f["n"] for f in fs)
        print(f"      {tk:28s} {'YES-bid' if sd=='Y' else 'NO-bid ':7s} outcome {'YES' if fs[0]['r']['o'] else 'NO '} fills {len(fs):3d} contracts {n_:5d} ({pct(n_/tot)}) mean limit {sum(f['L']*f['n'] for f in fs)/n_:.3f} edge {fmt_c(sum(f['n']*f['edge'] for f in fs)/n_)}")
    mf = [f for f in FILLS if f["r"]["tk"] in MISS]
    if mf:
        yb_ = sum(f["n"] for f in mf if f["side"] == "Y")
        nb_ = sum(f["n"] for f in mf if f["side"] == "N")
        print(f"   the gas 12-21 3.340 rung on both ladders: bought {yb_} contracts of YES on YES-bids ({sum(f['n']*f['edge'] for f in mf if f['side']=='Y'):+.2f}$) and sold {nb_} on NO-bids "
              f"({sum(f['n']*f['edge'] for f in mf if f['side']=='N'):+.2f}$): net {sum(f['n']*f['edge'] for f in mf):+.2f}$ on {yb_+nb_} contracts = {fmt_c(sum(f['n']*f['edge'] for f in mf)/(yb_+nb_))}; "
              f"driven by the {yb_-nb_}-contract imbalance of which side was hit")
    for ck, lab in (("subj", "subject-day"), ("ev", "ladder")):
        est, se, G, lo, hi, fp = cluster_boot([(f["r"][ck], f["n"], f["edge"]) for f in FILLS])
        print(f"   contract-weighted edge by {lab:11s} G={G}: {fmt_c(est)} SE {fmt_u(se)} 95% [{fmt_c(lo)}, {fmt_c(hi)}]")
    # robustness: the quote is only live after the tick's fetch window (LESSONS: 91-121 s; use 150 s)
    late = []
    for r in inb:
        if r["win_end"] is None:
            continue
        for side, L, q0 in (("Y", r["yb"], r["ybs"]), ("N", round(1 - r["ya"], 6), r["yas"])):
            take = sim_bid(r["tk"], r["ts"] + 150, r["win_end"], side, L, q0)
            if take >= 1:
                late.append((take, (r["o"] - L) if side == "Y" else ((1 - r["o"]) - L)))
    if late:
        nl = sum(a for a, _ in late)
        print(f"   robustness, quote live only 150 s after the tick start: {len(late)} fills, {nl} contracts ({pct(nl/tot)} of the base case), edge {fmt_c(sum(a*b for a, b in late)/nl)}")
    alt = sum(math.ceil(0.0175 * f["n"] * f["L"] * (1 - f["L"]) * 100 - 1e-9) / 100 for f in FILLS)
    print(f"   sensitivity ONLY (not the schedule): had these series charged the KXAAAGASM-style maker fee, it would be {alt:.2f}$ = {fmt_c(alt/tot)}/contract")
    tk_exit = sum(fee_taker(f["L"], f["n"]) for f in FILLS)
    print(f"   a taker exit instead of holding to settlement would cost {tk_exit:.2f}$ = {fmt_c(tk_exit/tot)}/contract in fees plus the spread")
    print("   unfilled windows and unrecorded prints are unmeasured, not zero (coverage in 3b).")

print("\n3e. WHO PAYS: every recorded print on these six ladders, scored against the outcome (taker edge = what the taker earned; the maker's gross is its negative):")
print("   taker fee shown unrounded as 0.07 p (1-p) per contract; prints are a floor sample of volume (coverage 3b).")
allp = []
for tk, pl in PRINTS.items():
    r0 = by_key[tk][0]
    for (ts, yp, n, side) in pl:
        o = OUTCOME[tk]
        te = (o - yp) if side == "yes" else (yp - o)
        allp.append({"tk": tk, "ev": r0["ev"], "subj": r0["subj"], "yp": yp, "n": n, "side": side, "te": te, "fee": 0.07 * yp * (1 - yp), "o": o, "ts": ts})
print(f"   prints {len(allp)}, contracts {sum(p['n'] for p in allp):.0f}")
PB = [(0, 0.05), (0.05, 0.15), (0.15, 0.35), (0.35, 0.65), (0.65, 0.85), (0.85, 0.95), (0.95, 1.0001)]
print(f"   {'print yes-price':>15s} {'prints':>6s} {'contracts':>9s} {'rungs':>5s} {'subj':>4s} {'taker gross':>11s} {'taker fee':>9s} {'taker net':>9s} {'maker gross':>11s} {'SE(subj)':>9s}")
for lo, hi in PB:
    ps = [p for p in allp if lo <= p["yp"] < hi]
    if not ps:
        continue
    n_ = sum(p["n"] for p in ps)
    te = sum(p["n"] * p["te"] for p in ps) / n_
    fe = sum(p["n"] * p["fee"] for p in ps) / n_
    est, se, G, *_ = cluster_boot([(p["subj"], p["n"], -p["te"]) for p in ps])
    print(f"   {lo:5.2f}-{min(hi,1):4.2f}      {len(ps):6d} {n_:9.0f} {len({p['tk'] for p in ps}):5d} {G:4d} {fmt_c(te):>11s} {fmt_c(fe):>9s} {fmt_c(te-fe):>9s} {fmt_c(-te):>11s} {fmt_u(se):>9s}")
ib_p = [p for p in allp if LO_BAND <= p["yp"] <= HI_BAND]
n_ = sum(p["n"] for p in ib_p)
print(f"   prints priced 0.05-0.95: {len(ib_p)} prints {n_:.0f} contracts; taker gross {fmt_c(sum(p['n']*p['te'] for p in ib_p)/n_)}; by subject-day:")
for sj in sorted({p["subj"] for p in ib_p}):
    ps = [p for p in ib_p if p["subj"] == sj]
    m_ = sum(p["n"] for p in ps)
    print(f"      {sj:14s} {len(ps):4d} prints {m_:7.0f} contracts taker gross {fmt_c(sum(p['n']*p['te'] for p in ps)/m_)}  (taker buys YES: {pct(sum(p['n'] for p in ps if p['side']=='yes')/m_)} of contracts)")
print("   by taker side, prints priced 0.05-0.95:")
for sd in ("yes", "no"):
    ps = [p for p in ib_p if p["side"] == sd]
    if ps:
        m_ = sum(p["n"] for p in ps)
        print(f"      taker buys {sd.upper():3s}: {len(ps):4d} prints {m_:7.0f} contracts mean yes-price {sum(p['n']*p['yp'] for p in ps)/m_:.3f} taker gross {fmt_c(sum(p['n']*p['te'] for p in ps)/m_)}")

print("\n3f. OUTSIDE THE REQUESTED BAND: the tails (P4's re-open condition: do rungs quoted at a 2c ask settle YES clearly below 1%?)")
tl = [r for r in RF if r["ya"] is not None and abs(r["ya"] - 0.02) < 1e-9 and (r["yb"] is None or r["yb"] <= 0.01)]
rg = collections.defaultdict(list)
for r in tl:
    rg[r["tk"]].append(r)
k = sum(1 for v in rg.values() if v[0]["o"] == 1)
wl = wilson(k, len(rg))
print(f"   rung-frames with YES ask 0.02 and no bid above 1c: {len(tl)} frames on {len(rg)} rungs; YES rate {pct(sum(r['o'] for r in tl)/len(tl))} of frames; "
      f"{k}/{len(rg)} rungs settled YES (Wilson95 {wl[0]:.3f}-{wl[1]:.3f}); subject-days with such a rung: {len({r['subj'] for r in tl})}; subject-days where one settled YES: {len({r['subj'] for r in tl if r['o']==1})}")
tl2 = [r for r in tl if r["hrs"] < 6]
rg2 = {r["tk"] for r in tl2}
print(f"   same, only the last 6 hours: {len(tl2)} frames on {len(rg2)} rungs; YES rate {pct(sum(r['o'] for r in tl2)/len(tl2) if tl2 else float('nan'))}; rungs YES {len({r['tk'] for r in tl2 if r['o']==1})}")
TAIL = []
for r in RF:
    t1 = r["win_end"]
    if t1 is None:
        continue
    # low tail: YES bid at 1c (or join a 1-2c bid) under a 2-3c ask
    if r["ya"] is not None and r["ya"] >= 0.02 - 1e-9 and r["ya"] <= 0.03 + 1e-9 and (r["yb"] is None or r["yb"] <= 0.02 + 1e-9):
        L = r["yb"] if r["yb"] else 0.01
        q0 = r["ybs"] if r["yb"] else 0.0
        take = sim_bid(r["tk"], r["ts"], t1, "Y", L, q0)
        TAIL.append({"r": r, "kind": "low YES-bid", "L": L, "take": take, "edge": r["o"] - L})
    # high tail: NO bid at 1c (a 99c YES sale) under a favourite whose YES bid is 0.97-0.98
    if r["yb"] is not None and 0.97 - 1e-9 <= r["yb"] <= 0.98 + 1e-9:
        L = round(1 - r["ya"], 6) if r["ya"] else 0.01
        q0 = r["yas"] if r["ya"] else 0.0
        if L <= 0.02 + 1e-9:
            take = sim_bid(r["tk"], r["ts"], t1, "N", L, q0)
            TAIL.append({"r": r, "kind": "high NO-bid", "L": L, "take": take, "edge": (1 - r["o"]) - L})
for kind in ("low YES-bid", "high NO-bid"):
    ts_ = [t for t in TAIL if t["kind"] == kind]
    if not ts_:
        print(f"   {kind}: no eligible frames")
        continue
    fl = [t for t in ts_ if t["take"] >= 1]
    est, se, G, lo, hi, fp = cluster_boot([(t["r"]["subj"], 1.0, t["edge"]) for t in ts_])
    print(f"   {kind}: eligible frames {len(ts_)} on {len({t['r']['tk'] for t in ts_})} rungs, {G} subject-days; quote-level edge {fmt_c(est)} (SE {fmt_u(se)}); "
          f"supported fills {len(fl)} = {sum(t['take'] for t in fl)} contracts" +
          (f", fill-weighted edge {fmt_c(sum(t['take']*t['edge'] for t in fl)/sum(t['take'] for t in fl))}" if fl else ""))

# =============================================================================================== 4
print("\n" + "=" * 110)
print("4. RUNG CLASSES: IS ANY OUTCOME-BASED EDGE >= 2 x ITS STANDARD ERROR? (cluster bootstrap, B=%d, seed %d)" % (B_BOOT, SEED))
print("=" * 110)
print("""Test statistic per class, one side at a time (the average of the two sides is the half-spread by identity and is not a test):
  quote-level edge of a joined YES bid and of a joined NO bid, and the fill-supported contract-weighted edge. The bootstrap resamples WHOLE
  subject-days (G <= 3 here: only 3 of the 4 subject-days have an in-band rung) and, separately, whole ladders (G <= 5, but a D and a W
  ladder of one subject-day are the same number, so ladder clusters overstate independence). A t is printed only when G >= 3 and is
  still a floor (a 3-cluster bootstrap cannot see variation that no cluster shows); a class in one subject-day has no SE at all.""")
frame_rungs = collections.defaultdict(list)
for r in RF:
    frame_rungs[(r["ev"], r["ts"])].append(r["K"])
for r in inb:
    ks = sorted(frame_rungs[(r["ev"], r["ts"])])
    r["pos"] = "end" if (r["K"] in ks[:2] or r["K"] in ks[-2:]) else "interior"
    r["atm"] = "ATM" if 0.25 <= r["p"] <= 0.75 else "wing"
    h = r["hrs"]
    r["hb"] = "<2h" if h < 2 else ("2-6h" if h < 6 else ("6-12h" if h < 12 else ">12h"))
CLASSES = [
    ("all in-band", lambda r: True),
    ("position: end rungs (2 lowest/highest listed)", lambda r: r["pos"] == "end"),
    ("position: interior", lambda r: r["pos"] == "interior"),
    ("moneyness: ATM mid 0.25-0.75", lambda r: r["atm"] == "ATM"),
    ("moneyness: wing", lambda r: r["atm"] == "wing"),
    ("hours to close: >12h", lambda r: r["hb"] == ">12h"),
    ("hours to close: 6-12h", lambda r: r["hb"] == "6-12h"),
    ("hours to close: 2-6h", lambda r: r["hb"] == "2-6h"),
    ("hours to close: <2h", lambda r: r["hb"] == "<2h"),
    ("fuel: gas", lambda r: r["grp"].startswith("gas")),
    ("fuel: diesel", lambda r: r["grp"].startswith("diesel")),
    ("tenor: daily", lambda r: r["grp"].endswith("-D")),
    ("tenor: weekly", lambda r: r["grp"].endswith("-W")),
    ("spread >= 3c", lambda r: r["ya"] - r["yb"] >= 0.0299),
    ("spread <= 2c", lambda r: r["ya"] - r["yb"] < 0.0299),
]


def tstat(items):
    est, se, G, *_ = cluster_boot(items)
    t = est / se if (se == se and se > 0 and G >= 3) else float("nan")
    return est, se, G, t


def fmt_t(t):
    return "  n/a" if t != t else f"{t:+5.2f}"


def binom_z(rs):
    """Calibration test with the right unit: one outcome per (subject-day, strike). z = sum(o - mean mid) / sqrt(sum mid(1-mid)). H0: the mid is fair.
    The cluster bootstrap cannot see binomial noise when every resampled outcome is the same (e.g. three 93c favourites that all won)."""
    cl = collections.defaultdict(list)
    for r in rs:
        cl[(r["subj"], r["K"])].append(r)
    num = den = 0.0
    for v in cl.values():
        pb = sum(x["p"] for x in v) / len(v)
        num += v[0]["o"] - pb
        den += pb * (1 - pb)
    return (num / math.sqrt(den) if den > 0 else float("nan")), len(cl)


FLAGS = []
CLS_Z = {}
print(f"\n4a. QUOTE-LEVEL, one side at a time (z_bin: calibration z of outcome vs mid, one outcome per subject-day x strike, K = number of such outcomes):")
print(f"{'class':46s} {'n':>4s} {'rungs':>5s} {'Gs':>3s} {'Gl':>3s} | {'YES-bid':>8s} {'SE(subj)':>8s} {'t':>5s} {'SE(lad)':>8s} {'t':>5s} | {'NO-bid':>8s} {'SE(subj)':>8s} {'t':>5s} {'SE(lad)':>8s} {'t':>5s} | {'half-spr':>8s} | {'K':>2s} {'z_bin':>6s}")
for nm, sel in CLASSES:
    rs = [r for r in inb if sel(r)]
    if not rs:
        print(f"{nm:46s}    0")
        continue
    zb, kb = binom_z(rs)
    row = f"{nm:46s} {len(rs):4d} {len({r['tk'] for r in rs}):5d}"
    cells = []
    gs = gl = 0
    for key in ("eY", "eN"):
        e1, s1, G1, t1 = tstat([(r["subj"], 1.0, r[key]) for r in rs])
        e2, s2, G2, t2 = tstat([(r["ev"], 1.0, r[key]) for r in rs])
        gs, gl = G1, G2
        cells.append(f"{fmt_c(e1):>8s} {fmt_u(s1):>8s} {fmt_t(t1):>5s} {fmt_u(s2):>8s} {fmt_t(t2):>5s}")
        for lab, t_ in (("subj", t1), ("ladder", t2)):
            if t_ == t_ and abs(t_) >= 2 and abs(e1 if lab == 'subj' else e2) > 0:
                FLAGS.append((nm, key, lab, e1 if lab == 'subj' else e2, t_))
    print(row + f" {gs:3d} {gl:3d} | " + " | ".join(cells) + f" | {fmt_c(sum(r['half'] for r in rs)/len(rs)):>8s} | {kb:2d} {fmt_t(zb) if kb >= 3 else '  n/a':>6s}")
    CLS_Z[nm] = (zb, kb)
print("\n   classes with |t| >= 2 on the cluster bootstrap (G>=3) -- and whether the binomial calibration z (K>=3 outcomes) agrees:")
for f in FLAGS:
    zb, kb = CLS_Z[f[0]]
    zs = zb if f[1] == "eY" else -zb          # NO-bid edge has the opposite sign of (outcome - mid)
    agree = (kb >= 3 and zs == zs and abs(zs) >= 2 and zs * f[3] > 0)
    print(f"      {f[0]:46s} {'YES-bid' if f[1]=='eY' else 'NO-bid '} by {f[2]:6s} edge {fmt_c(f[3])} t {f[4]:+.2f} | z_bin (signed for this side) {fmt_t(zs) if kb>=3 else 'n/a'} (K={kb}) -> {'CONFIRMED by both' if agree else 'bootstrap only'}")
if not FLAGS:
    print("      (none)")
both = [f for f in FLAGS if CLS_Z[f[0]][1] >= 3 and abs(CLS_Z[f[0]][0]) >= 2]
print(f"   flags passing BOTH the bootstrap and the binomial z: {len(both)} of {len(FLAGS)}")
print("   The bootstrap flags are all the same fact: two ladders (D and W) of one subject-day carry a 3.340 rung that traded at 1-40c and settled YES; the 2-6h and <2h")
print("   classes hold 2-3 rungs whose outcomes happen to agree, so their bootstrap SE collapses to ~0 (all-YES resamples) while z_bin is undefined (K<3).")

print(f"\n4b. FILL-SUPPORTED, contract-weighted (classes with fills only):")
print(f"{'class':46s} {'fills':>5s} {'contracts':>9s} {'edge':>8s} {'Gs':>3s} {'SE(subj)':>8s} {'t':>5s} | {'YES-bid fills':>13s} {'edge':>8s} | {'NO-bid fills':>12s} {'edge':>8s}")
for nm, sel in CLASSES:
    fs = [f for f in FILLS if sel(f["r"])]
    if not fs:
        print(f"{nm:46s}     0")
        continue
    e, s, G, t = tstat([(f["r"]["subj"], f["n"], f["edge"]) for f in fs])
    fy = [f for f in fs if f["side"] == "Y"]
    fn = [f for f in fs if f["side"] == "N"]
    ey = sum(f["n"] * f["edge"] for f in fy) / sum(f["n"] for f in fy) if fy else float("nan")
    en = sum(f["n"] * f["edge"] for f in fn) / sum(f["n"] for f in fn) if fn else float("nan")
    print(f"{nm:46s} {len(fs):5d} {sum(f['n'] for f in fs):9d} {fmt_c(e):>8s} {G:3d} {fmt_u(s):>8s} {fmt_t(t):>5s} | {len(fy):13d} {fmt_c(ey):>8s} | {len(fn):12d} {fmt_c(en):>8s}")
print(f"\n   {len(CLASSES)} classes x 2 sides x 2 cluster schemes of quote-level tests plus {len(CLASSES)} fill-level tests: at 2 SE about 1 in 20 would pass by chance.")

print("\n4a-ex. The same one-side tests WITHOUT the gas 12-21 3.340 rung (both ladders), ladder clusters (G in brackets), calibration z beside:")
inb_x = [r for r in inb if r["tk"] not in MISS]
print(f"{'class':46s} {'n':>4s} {'rungs':>5s} | {'YES-bid':>8s} {'SE':>7s} {'G':>3s} {'t':>5s} | {'NO-bid':>8s} {'t':>5s} | {'K':>2s} {'z_bin':>6s}")
for nm, sel in CLASSES:
    rs = [r for r in inb_x if sel(r)]
    if not rs:
        print(f"{nm:46s}    0")
        continue
    ey, sy, Gy, ty = tstat([(r["ev"], 1.0, r["eY"]) for r in rs])
    en, sn, Gn, tn = tstat([(r["ev"], 1.0, r["eN"]) for r in rs])
    zb, kb = binom_z(rs)
    print(f"{nm:46s} {len(rs):4d} {len({r['tk'] for r in rs}):5d} | {fmt_c(ey):>8s} {fmt_u(sy):>7s} {Gy:3d} {fmt_t(ty):>5s} | {fmt_c(en):>8s} {fmt_t(tn):>5s} | {kb:2d} {fmt_t(zb) if kb >= 3 else '  n/a':>6s}")

print("\n4c. Leave-one-subject-day-out, pooled in-band quote-level edges:")
for sj in sorted({r["subj"] for r in inb}):
    rs = [r for r in inb if r["subj"] != sj]
    print(f"   without {sj:14s} n={len(rs):3d} YES-bid {fmt_c(sum(r['eY'] for r in rs)/len(rs))}  NO-bid {fmt_c(sum(r['eN'] for r in rs)/len(rs))}  half-spread {fmt_c(sum(r['half'] for r in rs)/len(rs))}")

# =============================================================================================== 5
print("\n" + "=" * 110)
print("5. WHAT A SEAT WOULD NEED")
print("=" * 110)
sdY = statistics.pstdev([r["eY"] for r in inb])
sdN = statistics.pstdev([r["eN"] for r in inb])
sd_f = None
if FILLS:
    mu_f = sum(f["n"] * f["edge"] for f in FILLS) / tot
    sd_f = math.sqrt(sum(f["n"] * (f["edge"] - mu_f) ** 2 for f in FILLS) / tot)
print(f"one contract held to settlement: s.d. of the result across in-band rung-frames: YES bid {100*sdY:.1f}c, NO bid {100*sdN:.1f}c" +
      (f"; across supported fills (contract-weighted) {100*sd_f:.1f}c" if sd_f else ""))
rung_means = [sum(r["eY"] for r in inb if r["tk"] == tk) / len([r for r in inb if r["tk"] == tk]) for tk in sorted({r["tk"] for r in inb})]
print(f"s.d. of the rung-level mean YES-bid edge across the {len(rung_means)} in-band rungs: {100*statistics.stdev(rung_means):.1f}c  (the unit that is nearly independent is the rung-day, not the frame or the contract)")
print("independent units needed to resolve a TRUE edge e at 2 SE from outcomes alone: n = (2 s / e)^2 with s the s.d. of one unit's result:")
for e_c in (0.5, 1.0, 2.0):
    for nm, sd in (("per contract, s.d. %.0fc" % (100 * statistics.mean([sdY, sdN])), statistics.mean([sdY, sdN])), ("per rung-day, s.d. %.0fc" % (100 * statistics.stdev(rung_means)), statistics.stdev(rung_means))):
        print(f"   e = {e_c:.1f}c, {nm:28s}: n = {(2*sd/(e_c/100))**2:,.0f}")
n1 = (2 * statistics.stdev(rung_means) / 0.01) ** 2
print(f"   Subject-days arrive at 2 per calendar day at most (gas, diesel; the D and W ladder of one date are one number) and the fuels are correlated through")
print(f"   wholesale, so resolving +1.0c from outcomes alone needs at least {n1:,.0f} / 2 = {n1/2:,.0f} calendar days = {n1/2/365:.1f} years of ladders at about one live rung per subject-day.")
print(f"   The ledger today: {len(subj_ev)} subject-days, {len({r['tk'] for r in inb})} in-band rungs, {len(FILLS)} supported fills / {tot} contracts on {len({f['r']['subj'] for f in FILLS})} subject-days, print coverage {pct(cov_t/cov_v if cov_v else float('nan'))}.")
print("   Outcome-based proof of a cents-sized maker edge is therefore out of reach for this desk; the proof has to be a markout against an independent value on")
print("   live fills (P4's re-open: >= 200 fills on live ctx.trades; MAKER-804's: bid-marked +1-step markout >= +0.5c on >= 1,500 contracts), PLUS settled outcomes")
print("   that do not contradict it. Cited, not computed here: P4 measured an in-band print markout s.d. of 2.42c on 76 prints (CI -0.45..+0.62c).")
print("   fund bar (FUND.md section 6, paper): 30 days live, 50+ settled trades, Sharpe >= 1.5, DSR >= 0.95, max drawdown <= 5%.")
print("done.")
