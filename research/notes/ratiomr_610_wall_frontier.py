"""RATIOMR-610 step 1: the cost wall of a ratio view held as two daily/weekly LADDER rungs, as a function of hours to close,
measured on every recorded frame (data/snaps, 30-min frames since 2026-12-19) with TWO independent delta inputs.

RATIOMR-604 measured the wall only for h = 3..24 h and from one delta source (candle vol).  This script fills the gaps it listed
(h < 3 h, weekly ladders KXGOLDW / KXSILVERW / KXCOPPERW up to 4+ days) and re-prices every wall with a second delta that needs
no vol input at all: the ladder's own finite difference across the two rungs that bracket the ATM rung.

Definitions (all declared before the result was looked at):
  * frame = one snapshot with ok = true; for each (series, close) event with active two-sided rungs take the rung whose YES mid is closest to 0.5,
    |mid - 0.5| <= 0.15.  c = (ask - mid) + taker fee per contract at C contracts: ceil(0.07*C*p*(1-p) to the cent)/C, p = ask.
  * delta_vol  (cents of rung mid per bp of leg move) = 100 * 0.3989 / (sd_1h_bps * sqrt(h)), sd_1h = std of non-flat hourly log returns of the perp (30 d candles).
  * delta_ladder = 100 * (mid(K_lo) - mid(K_hi)) / ((K_hi - K_lo) / K_atm * 1e4), K_lo < K_atm < K_hi the nearest listed rungs below/above the ATM rung
    in the same event (both two-sided, spread <= 0.10).  No vol, no perp.
  * wall of the pair (bps of RATIO reversion that must be earned to break even) = c_1/d_1 + c_2/d_2 for equal bp exposure on both legs
    (YES on one leg, NO on the other; both held to settlement, no exit trade).
  * Pairs are formed only from rungs of the SAME frame and the SAME close time (gold/silver dailies share a close; gold/copper dailies share a close).
  * The perp wall is 2 legs x 2 fills x taker_bps (config/fund.json) + the median open half-spread of both legs x 2 (see ratiomr_604_wrapper_cost.py: 0.82 + 2.10 bps).
Read-only on data/.  Run from the repo root:  python3 -I research/notes/ratiomr_610_wall_frontier.py [--C 40]
"""
import glob, gzip, json, math, os, sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
C = 40
if "--C" in sys.argv:
    C = int(sys.argv[sys.argv.index("--C") + 1])
cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
TAKER_BPS = float(cfg["perps"]["fees"]["taker_bps"])
import gzip as _gz
_CP = os.path.join(ROOT, "data/cache/perp_candles.json")
if "--candles" in sys.argv:                       # frozen copy, e.g. research/notes/ratiomr_610_candles_2026-12-24.json.gz
    _CP = sys.argv[sys.argv.index("--candles") + 1]
cand = (json.load(_gz.open(_CP, "rt")) if _CP.endswith(".gz") else json.load(open(_CP)))["candles"]
bars = json.load(open(os.path.join(ROOT, "data/meta/perp_bars.json")))
print("config perps.fees.taker_bps = %.1f ; order size for the fee = C = %d contracts" % (TAKER_BPS, C))


def fee_per_contract(p, C=C):
    # engine/fees.py rule as cited in IDEA_TEMPLATE: ceil(0.07*C*P*(1-P)) in cents on the order, per contract = that / C
    return math.ceil(0.07 * C * p * (1 - p) * 100 - 1e-9) / 100.0 / C


PERP = {"KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP",
        "KXGOLDW": "KXGOLDPERP", "KXSILVERW": "KXSILVERPERP", "KXCOPPERW": "KXCOPPERPERP"}


def sd1h(t):
    c = {int(r[0]): float(r[4]) for r in cand[t] if r[4] is not None}
    k = sorted(c)
    r = [math.log(c[b] / c[a]) for a, b in zip(k[:-1], k[1:]) if b - a == 3600 and c[b] != c[a]]
    return float(np.std(r) * 1e4), len(r)


SD = {}
for s, t in PERP.items():
    if t not in SD:
        SD[t] = sd1h(t)
        print("%-13s hourly sd of open (non-flat) candle returns %.1f bps (n=%d)" % (t, *SD[t]))

# ---- frames
rows = {}   # (ts, close) -> {series: dict}
for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(f, "rt"))
    if not d.get("ok"):
        continue
    ts = d["ts"]
    ev = {}
    for m in d["markets"]:
        if m["series"] in PERP and m.get("status") == "active" and isinstance(m.get("strike"), dict) and m["strike"].get("type") == "greater" \
                and m["strike"].get("floor") and m["close"] > ts and m.get("yb") is not None and m.get("ya") is not None:
            ev.setdefault((m["series"], m["close"]), []).append(m)
    for (s, c), rg in ev.items():
        rg = sorted(rg, key=lambda r: r["strike"]["floor"])
        best = min(rg, key=lambda r: abs((r["yb"] + r["ya"]) / 2 - 0.5))
        mid = (best["yb"] + best["ya"]) / 2
        if abs(mid - 0.5) > 0.15:
            continue
        i = rg.index(best)
        lo = next((r for r in reversed(rg[:i]) if r["ya"] - r["yb"] <= 0.10), None)
        hi = next((r for r in rg[i + 1:] if r["ya"] - r["yb"] <= 0.10), None)
        dl = None
        if lo and hi:
            mlo, mhi = (lo["yb"] + lo["ya"]) / 2, (hi["yb"] + hi["ya"]) / 2
            kbp = (hi["strike"]["floor"] - lo["strike"]["floor"]) / best["strike"]["floor"] * 1e4
            if kbp > 0 and mlo > mhi:
                dl = 100.0 * (mlo - mhi) / kbp          # cents per bp
        h = (c - ts) / 3600.0
        hs = (best["ya"] - best["yb"]) / 2
        cost = hs + fee_per_contract(best["ya"])
        rows.setdefault((ts, c), {})[s] = dict(h=h, cost=cost, hs=hs, mid=mid, dl=dl, ask_sz=best.get("yas") or 0.0, bid_sz=best.get("ybs") or 0.0)


def delta_vol(s, h):
    return 100.0 * 0.3989 / (SD[PERP[s]][0] * math.sqrt(h))   # cents per bp


spreads = {}
for t in ("KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP"):
    v = [r[3] / r[1] * 1e4 for r in bars[t] if len(r) > 4 and r[4] == 1 and r[3] is not None and r[1]]
    spreads[t] = float(np.median(v))
print("median open relative spread (30-min bars): gold %.2f, silver %.2f, copper %.2f bps" % (spreads["KXGOLDPERP"], spreads["KXSILVERPERP"], spreads["KXCOPPERPERP"]))

BUCKETS = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 6), (6, 12), (12, 18), (18, 24), (24, 48), (48, 96), (96, 200)]
PAIRS = [("gold/silver", "KXGOLDD", "KXSILVERD"), ("gold/silver W", "KXGOLDW", "KXSILVERW"),
         ("copper/gold", "KXCOPPERD", "KXGOLDD"), ("copper/gold W", "KXCOPPERW", "KXGOLDW")]
out = {}
for name, a, b in PAIRS:
    perp_wall = 2 * (2 * TAKER_BPS) + spreads[PERP[a]] + spreads[PERP[b]]
    print("\n=== %s : rungs %s + %s ; PERP wall = 2 legs x 2 fills x %.0f + spreads = %.1f bps" % (name, a, b, TAKER_BPS, perp_wall))
    print("%-9s %4s | %7s %7s | %8s %8s | %9s %9s | %8s | %10s %10s" % ("h bucket", "n", "c_a (c)", "c_b (c)", "wall_vol", "wall_lad", "ratio_vol", "ratio_lad", "n_lad", "ask_a", "ask_b"))
    for lo, hi in BUCKETS:
        wv, wl, ca, cb, aa, ab = [], [], [], [], [], []
        for (ts, c), d in rows.items():
            if a in d and b in d and lo <= d[a]["h"] < hi:
                ra, rb = d[a], d[b]
                h = ra["h"]
                wv.append(ra["cost"] * 100 / delta_vol(a, h) + rb["cost"] * 100 / delta_vol(b, h))
                if ra["dl"] and rb["dl"]:
                    wl.append(ra["cost"] * 100 / ra["dl"] + rb["cost"] * 100 / rb["dl"])
                ca.append(ra["cost"] * 100); cb.append(rb["cost"] * 100); aa.append(ra["ask_sz"]); ab.append(rb["ask_sz"])
        if len(wv) < 3:
            continue
        mv = float(np.median(wv)); ml = float(np.median(wl)) if len(wl) >= 3 else float("nan")
        out[(name, lo, hi)] = (len(wv), mv, ml)
        print("%3d-%-5d %4d | %7.2f %7.2f | %8.1f %8.1f | %9.2f %9.2f | %8d | %10.0f %10.0f" % (lo, hi, len(wv), np.median(ca), np.median(cb), mv, ml, mv / perp_wall, ml / perp_wall, len(wl), np.median(aa), np.median(ab)))
print("\nReading: wall_vol uses the candle-vol delta, wall_lad the ladder's own finite-difference delta; a bucket needs >= 3 paired frames.  Frames are 30 min apart, so n paired frames is NOT n independent observations.")
json.dump({"|".join(map(str, k)): v for k, v in out.items()}, open(os.path.join(ROOT, "research/notes/ratiomr_610_wall_frontier.json"), "w"), indent=1)
