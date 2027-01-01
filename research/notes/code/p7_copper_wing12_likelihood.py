#!/usr/bin/env python3
"""P7: is the KXCOPPERD 'NO on YES 2-10c, 11-13 h before the close' cell told apart from luck by the LADDER'S OWN prices?

Own implementation (reads frames through engine.panel with the DEFAULT readers only: in sample, closes on or after
the hold-out boundary; nothing here asks a reader for the locked months). Read-only, writes nothing, deterministic
(no clock, fixed seeds derived from each test's label). Run from the repo root:

    python3 research/notes/code/p7_copper_wing12_likelihood.py

What it does
  1. EVENT level. One KXCOPPERD event = one close day. The observation is the event's last frame in the window (newest
     frame whose hours to the settle are inside it: Kalshi's hourly candle closes, say which). The YES rungs are nested
     ('greater than K'), so an upper-wing hit (some traded band rung pays YES) is the same event as "the LOWEST-strike
     band rung pays YES"; its implied probability is that rung's YES mid (variants: its YES ask, 0.8 of the mid, and its YES bid). Direction matters: the claim is that FEWER hits occur
     than priced, so a higher p (the ask) flatters it and a lower p (0.8 x mid, the bid: the price the NO buyer actually
     receives for the YES he sells) is the conservative variant.
     The mirror (downside) wing is the reflection: band = rungs whose 100 - YES mid is in the band, a hit = some band
     rung pays NO = the HIGHEST-strike band rung pays NO, implied probability 1 - YES mid (variants: 1 - YES bid, and 1 - YES ask for the YES buyer's price).
     Tests: E[hits] = sum p_e, exact Poisson-binomial P(hits <= observed) (integer arithmetic, no approximation),
     the other tail, and a parametric bootstrap (Bernoulli(p_e) draws, seeded).
  2. The same wing by horizon (centres 3,6,9,12,15,18,24 h, window +-1 h), two frame rules: the cell's own (newest frame
     in the window: for hourly candles that is the window's LOW edge) and the frame nearest the centre. Both wings.
  3. Placebo: the same test at 12 h, upper wing, KXBRENTD KXGOLDD KXSILVERD KXWTI (KXWTI keyed on its settle instant,
     config fine.settle_offset_s through engine.fine.settle_of).
  4. Size on RECORDED frames (panel.frames, full frames), 10-14 h before the close: what is displayed at the NO ask.
  5. Forward power in exact integer arithmetic, and the honest count of every cell looked at.
"""
import math
import statistics
import sys
import time
import zlib
from fractions import Fraction
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import json  # noqa: E402

import numpy as np  # noqa: E402

from engine import fine, panel  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

DATA = ROOT / "data"
LOT = 100
BAND = (2.0, 10.0)          # YES mid in cents, low inclusive, high exclusive (as cell.py reads a band)
MAX_SPREAD = 5.0            # cents, as cell.py's default
SCALE = 10 ** 6             # probabilities as integers over 10^6: exact Poisson-binomial
BOOT = 200000
SHRINK = 0.8
MAIN = "KXCOPPERD"
PLACEBOS = ["KXBRENTD", "KXGOLDD", "KXSILVERD", "KXWTI"]
CENTRES = [3, 6, 9, 12, 15, 18, 24]
HOURS = [9, 10, 11, 12, 13, 14, 15]   # exact candle hours around the cell: window h +- 0.5
LOOKS = []                  # every cell / variant this script computes, in order (the honest count)


def look(label):
    LOOKS.append(label)


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def binary(outcomes):
    return {mid: float(v[0]) for mid, v in (outcomes or {}).items()
            if isinstance(v, (list, tuple)) and len(v) >= 1 and v[0] in (0.0, 1.0)}


def offsets():
    return fine.offsets(json.loads((ROOT / "config" / "fund.json").read_text(encoding="utf-8")))


# ------------------------------------------------------------------------------------------------ frame collection
def collect(frames, results, series, windows, offs, need_result=True):
    """One pass. windows: {name: (lo, hi, centre, mode)}, mode 'newest' (newest frame with hours-to-settle in [lo, hi])
    or 'nearest' (the frame closest to `centre`, the newer on a tie). A row is a two-sided 'greater' rung (0 < yb < ya < 1)
    with a binary result (unless need_result is False). Returns {window: {(series, event): record}}."""
    series = set(series)
    best = {w: {} for w in windows}
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        per = {}
        for m in fr.get("markets") or []:
            s = m.get("series")
            if s not in series or ((m.get("strike") or {}).get("type")) != "greater":
                continue
            close = m.get("close")
            settle = fine.settle_of(m, offs)
            if not close or settle is None or settle <= ts:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            pay = results.get(m.get("id"))
            if pay is None and need_result:
                continue
            f = m.get("fee") or []
            per.setdefault((s, m.get("event"), close, settle), []).append(
                {"id": m["id"], "k": (m.get("strike") or {}).get("floor"), "yb": yb, "ya": ya, "pay": pay,
                 "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0,
                 "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0})
        for (s, ev, close, settle), rows in per.items():
            h = (settle - ts) / 3600.0
            for w, (lo, hi, centre, mode) in windows.items():
                if not lo <= h <= hi:
                    continue
                key = (ts,) if mode == "newest" else (-abs(h - centre), ts)
                cur = best[w].get((s, ev))
                if cur is None or key > cur["key"]:
                    best[w][(s, ev)] = {"key": key, "ts": ts, "h": h, "close": close, "settle": settle, "rows": rows}
    return best


def mid_c(r):
    return round((r["yb"] + r["ya"]) * 50.0, 6)


def in_band(r, wing):
    """Rung in the cell's band? upper: YES mid in [lo, hi) cents; mirror: (100 - mid) in [lo, hi)."""
    if round((r["ya"] - r["yb"]) * 100.0, 6) > MAX_SPREAD + 1e-9:
        return False
    key = mid_c(r) if wing == "upper" else round(100.0 - mid_c(r), 6)
    return BAND[0] - 1e-9 <= key < BAND[1] - 1e-9


def wing_events(picked, series, wing):
    """One dict per event of `series` that has a traded rung in the band. Upper wing: outcome = lowest-strike band rung
    pays YES, p = its YES mid / YES ask. Mirror wing: outcome = highest-strike band rung pays NO, p = 1 - YES mid /
    1 - YES bid. `any_hit` is the OR over the band rungs; `mono` says the two agree (nestedness held in the data)."""
    out = []
    for (s, ev), rec in picked.items():
        if s != series:
            continue
        rungs = sorted((r for r in rec["rows"] if in_band(r, wing)), key=lambda r: r["k"])
        if not rungs:
            continue
        if wing == "upper":
            r0 = rungs[0]
            hit, p_mid, p_ask, p_bid = r0["pay"], (r0["yb"] + r0["ya"]) / 2.0, r0["ya"], r0["yb"]
            any_hit = max(r["pay"] for r in rungs)
        else:
            r0 = rungs[-1]
            hit, p_mid, p_ask, p_bid = 1.0 - r0["pay"], 1.0 - (r0["yb"] + r0["ya"]) / 2.0, 1.0 - r0["yb"], 1.0 - r0["ya"]
            any_hit = max(1.0 - r["pay"] for r in rungs)
        out.append({"series": s, "event": ev, "day": day_of(rec["close"]), "close": rec["close"], "h": rec["h"],
                    "n_rungs": len(rungs), "k": r0["k"], "hit": int(hit), "any_hit": int(any_hit),
                    "mono": int(hit) == int(any_hit), "p_mid": p_mid, "p_ask": p_ask, "p_bid": p_bid,
                    "spread_c": round((r0["ya"] - r0["yb"]) * 100.0, 6), "rungs": rungs})
    return sorted(out, key=lambda e: (e["close"], e["series"]))


# ------------------------------------------------------------------------------------------------ exact statistics
def to_int(p):
    return int(round(p * SCALE))


def pb_dist(ints):
    """Exact Poisson-binomial: numerators over SCALE**n of P(X = k). Integer arithmetic only."""
    dist = [1]
    for a in ints:
        b = SCALE - a
        new = [0] * (len(dist) + 1)
        for k, v in enumerate(dist):
            new[k] += v * b
            new[k + 1] += v * a
        dist = new
    return dist, SCALE ** len(ints)


def pb_tails(ps, k):
    """(P(X <= k), P(X >= k)) as floats, from the exact integer distribution."""
    ints = [to_int(p) for p in ps]
    dist, den = pb_dist(ints)
    le = sum(dist[: k + 1])
    ge = sum(dist[k:]) if k <= len(ints) else 0
    return float(Fraction(le, den)), float(Fraction(ge, den))


def boot(ps, k, label, reps=BOOT):
    """Parametric bootstrap: each event a Bernoulli(p_e); share of replications with <= k hits and with >= k hits."""
    rng = np.random.default_rng(zlib.crc32(label.encode()))
    p = np.asarray(ps, dtype=float)
    le = ge = 0
    chunk = 20000
    for i in range(0, reps, chunk):
        c = min(chunk, reps - i)
        cnt = (rng.random((c, len(p))) < p).sum(axis=1)
        le += int((cnt <= k).sum())
        ge += int((cnt >= k).sum())
    return le / reps, ge / reps


def test_row(label, evs):
    """All the likelihood numbers for a list of wing events. Counts one look per price variant."""
    n = len(evs)
    obs = sum(e["hit"] for e in evs)
    row = {"label": label, "n": n, "obs": obs}
    if not n:
        return row
    variants = {"mid": [e["p_mid"] for e in evs], "ask": [e["p_ask"] for e in evs],
                "x0.8": [SHRINK * e["p_mid"] for e in evs], "bid": [e["p_bid"] for e in evs]}
    look(label)
    for name, ps in variants.items():
        le, ge = pb_tails(ps, obs)
        bl, bg = boot(ps, obs, f"{label}|{name}")
        row[name] = {"E": sum(ps), "le": le, "ge": ge, "boot_le": bl, "boot_ge": bg}
    row["hs"] = sorted(e["h"] for e in evs)
    row["mono_bad"] = sum(1 for e in evs if not e["mono"])
    row["spread"] = statistics.fmean(e["spread_c"] for e in evs)
    row["p_mean"] = statistics.fmean(e["p_mid"] for e in evs)
    return row


# ------------------------------------------------------------------------------------------------ printing helpers
def g(x):
    return "n/a" if x is None else f"{x:.6g}"


def h_range(row):
    hs = row.get("hs") or []
    return "n/a" if not hs else f"{statistics.median(hs):.2f} ({hs[0]:.1f}-{hs[-1]:.1f})"


def print_tests(rows, title):
    print(f"\n{title}")
    print("| cell | events | hits | E mid | P(<=obs) mid | boot mid | E ask | P(<=obs) ask | boot ask | E 0.8*mid | "
          "P(<=obs) 0.8*mid | E bid | P(<=obs) bid | P(>=obs) mid | median h (range) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        if not r["n"]:
            print(f"| {r['label']} | 0 | | | | | | | | | | | | | |")
            continue
        a, b, c, d = r["mid"], r["ask"], r["x0.8"], r["bid"]
        print(f"| {r['label']} | {r['n']} | {r['obs']} | {a['E']:.4f} | {g(a['le'])} | {g(a['boot_le'])} | "
              f"{b['E']:.4f} | {g(b['le'])} | {g(b['boot_le'])} | {c['E']:.4f} | {g(c['le'])} | {d['E']:.4f} | "
              f"{g(d['le'])} | {g(a['ge'])} | {h_range(r)} |")


# ------------------------------------------------------------------------------------------------ cell.py reproduction
def fee_pc(px, mult):
    return kalshi_fee(px, LOT, mult) / LOT


def reproduce(picked, series, wing):
    """The cell's own arithmetic, re-done: one net per rung (NO at 1-yb for the upper wing, YES at ya for the mirror),
    the event's mean, the close day's mean of events, then the mean and the losing days over close days."""
    days = {}
    rungs = 0
    ev_mids = []
    hit = 0.0
    for (s, ev), rec in picked.items():
        if s != series:
            continue
        nets = []
        mids = []
        for r in rec["rows"]:
            if not in_band(r, wing):
                continue
            if wing == "upper":
                px, win = 1.0 - r["yb"], 1.0 - r["pay"]
            else:
                px, win = r["ya"], r["pay"]
            nets.append((win - px - fee_pc(px, r["mult"])) * 100.0)
            rungs += 1
            mids.append(mid_c(r))
            hit += r["pay"]
        if nets:
            ev_mids.append(statistics.fmean(mids))
            days.setdefault(day_of(rec["close"]), []).append(statistics.fmean(nets))
    dv = [statistics.fmean(v) for _, v in sorted(days.items())]
    return {"days": len(dv), "rungs": rungs, "mean": statistics.fmean(dv) if dv else None,
            "lost": sum(1 for v in dv if v < 0), "yes_hit": hit / rungs if rungs else None,
            "mid": statistics.fmean(ev_mids) if ev_mids else None}


# ------------------------------------------------------------------------------------------------ recorded-book size
def pct10(xs):
    """The 10th percentile as scripts/cell.py takes it: sorted(x)[int(0.1 * (n - 1))]."""
    xs = sorted(xs)
    return xs[int(0.1 * (len(xs) - 1))] if xs else None


def size_study(results, offs):
    wins = {"size": (10.0, 14.0, 12.0, "newest")}
    got = collect(panel.frames(DATA), results, [MAIN], wins, offs, need_result=False)["size"]
    rows = []
    for (s, ev), rec in sorted(got.items(), key=lambda kv: kv[1]["close"]):
        band = sorted((r for r in rec["rows"] if in_band(r, "upper")), key=lambda r: r["k"])
        rows.append({"event": ev, "day": day_of(rec["close"]), "h": rec["h"], "n_quoted": len(rec["rows"]),
                     "band": band, "settled": all(r["pay"] is not None for r in band) if band else None})
    return rows


# ------------------------------------------------------------------------------------------------ forward power
def cdf_int(n, a, d, c):
    """Numerator over d**n of P(Binomial(n, a/d) <= c), exact."""
    return sum(comb(n, k) * a ** k * (d - a) ** (n - k) for k in range(0, min(c, n) + 1))


def reject_c(n, a, d, alpha_num=1, alpha_den=20):
    """Largest c with P_implied(X <= c) <= alpha (one-sided exact), -1 when even 0 hits cannot reject."""
    c = -1
    tot = 0
    for k in range(0, n + 1):
        tot += comb(n, k) * a ** k * (d - a) ** (n - k)
        if tot * alpha_den <= alpha_num * d ** n:
            c = k
        else:
            break
    return c


def power_table(a, d, nmax=900):
    """For a per-event implied probability a/d and a true rate half of it: for each N the rejection bound c_N, the exact
    size P_implied(X <= c_N), and the exact power P_true(X <= c_N)."""
    rows = []
    for n in range(1, nmax + 1):
        c = reject_c(n, a, d)
        if c < 0:
            rows.append((n, -1, None, 0.0))
            continue
        size = float(Fraction(cdf_int(n, a, d, c), d ** n))
        pw = float(Fraction(cdf_int(n, a, 2 * d, c), (2 * d) ** n))
        rows.append((n, c, size, pw))
    return rows


def first_and_stay(rows, thr):
    first = next((r[0] for r in rows if r[3] >= thr), None)
    stay = None
    for r in reversed(rows):
        if r[3] < thr:
            stay = r[0] + 1
            break
    else:
        stay = 1
    return first, (stay if stay <= rows[-1][0] else None)


# ------------------------------------------------------------------------------------------------ main
def main():
    offs = offsets()
    results = binary(panel.outcomes(DATA))
    names = [MAIN] + PLACEBOS
    windows = {"main": (11.0, 13.0, 12.0, "newest")}
    for h in HOURS:
        windows[f"hr{h}"] = (h - 0.5, h + 0.5, float(h), "newest")
    for c in CENTRES:
        windows[f"new{c}"] = (c - 1.0, c + 1.0, float(c), "newest")
        windows[f"near{c}"] = (c - 1.0, c + 1.0, float(c), "nearest")
    cand = collect(panel.history_frames(DATA), results, names, windows, offs)
    rec = collect(panel.frames(DATA), results, [MAIN], {"main": windows["main"]}, offs)["main"]

    print("P7 KXCOPPERD wing-12 likelihood test (own code; default readers: in-sample only; candle quotes unless stated)")
    print(f"settle offsets read from config: {offs}")
    print(f"binary outcomes available: {len(results)}; band YES mid {BAND[0]:g}-{BAND[1]:g}c; max spread {MAX_SPREAD:g}c; "
          f"bootstrap reps {BOOT}; shrink {SHRINK}")

    # ---------------- 0. reproduction of the scan's cell
    print("\n## 0. Reproduction of the cell (candle closes, window 11-13 h, newest frame), my own arithmetic")
    up = reproduce(cand["main"], MAIN, "upper")
    mi = reproduce(cand["main"], MAIN, "mirror")
    print(f"NO on YES mid 2-10c : close days {up['days']}, rungs {up['rungs']}, YES hit per rung {up['yes_hit']:.4f}, "
          f"mean mid {up['mid']:.2f}c, net {up['mean']:+.2f}c, losing days {up['lost']}")
    print("  scripts/cell.py said: 61 close days, 368 rungs, YES hit 0.00, mean mid 4.7c, net +2.99c, 0 losing days")
    print(f"YES on YES mid 90-98c (mirror): close days {mi['days']}, rungs {mi['rungs']}, net {mi['mean']:+.2f}c, "
          f"losing days {mi['lost']}")
    print("  scripts/cell.py said: 54 close days, net -2.34c, 4 losing days")

    # ---------------- 1. event level, copper, 12 h
    print("\n## 1. Event level: KXCOPPERD, last candle frame 11-13 h before the close, upper wing")
    evs = wing_events(cand["main"], MAIN, "upper")
    print(f"events with a traded band rung: {len(evs)}; events whose newest frame in the window exists at all: "
          f"{sum(1 for k in cand['main'] if k[0] == MAIN)}; nestedness violations (lowest-strike outcome != any band rung "
          f"paying): {sum(1 for e in evs if not e['mono'])}")
    hs = [e["h"] for e in evs]
    print(f"hours to the close of the frame used: min {min(hs):.2f}, median {statistics.median(hs):.2f}, max {max(hs):.2f}; "
          f"events per h value: " + ", ".join(f"{h:g}: {hs.count(h)}" for h in sorted(set(round(x, 3) for x in hs))))
    print(f"band rungs per event: min {min(e['n_rungs'] for e in evs)}, median {statistics.median(e['n_rungs'] for e in evs)}, "
          f"max {max(e['n_rungs'] for e in evs)}; spread of the lowest-strike band rung: mean "
          f"{statistics.fmean(e['spread_c'] for e in evs):.2f}c, max {max(e['spread_c'] for e in evs):.1f}c")
    print(f"span: {evs[0]['day']} to {evs[-1]['day']}; hit events {sum(e['hit'] for e in evs)}")
    print("\n| close day | strike | rungs in band | YES bid | YES ask | p mid | p ask | hit |")
    print("|---|---|---|---|---|---|---|---|")
    for e in evs:
        r0 = e["rungs"][0]
        print(f"| {e['day']} | {e['k']:g} | {e['n_rungs']} | {r0['yb'] * 100:.0f} | {r0['ya'] * 100:.0f} | "
              f"{e['p_mid'] * 100:.1f} | {e['p_ask'] * 100:.0f} | {e['hit']} |")
    main_row = test_row("KXCOPPERD upper 11-13h newest frame (the scanned cell)", evs)
    print_tests([main_row], "Step 1 result (exact Poisson-binomial on the ladder's own prices; boot = parametric bootstrap)")
    a = main_row["mid"]
    ps = [e["p_mid"] for e in evs]
    var = sum(p * (1 - p) for p in ps)
    print(f"\nmid variant: sum p = {a['E']:.4f}, variance {var:.4f}, sd {math.sqrt(var):.3f}; P(0 hits) = "
          f"{g(pb_tails(ps, 0)[0])}; probability of observing 0 if every p were the sample mean {main_row['p_mean']:.4f}: "
          f"{g((1 - main_row['p_mean']) ** len(ps))}")
    bonf = 798
    for nm in ("mid", "ask", "x0.8", "bid"):
        p = main_row[nm]["le"]
        print(f"post-selection ({nm}): nominal P {g(p)}; x{bonf} (Bonferroni, capped at 1) {g(min(1.0, p * bonf))}; "
              f"1-(1-P)^{bonf} (Sidak) {g(1 - (1 - p) ** bonf)}; the scan's bar 0.05/{bonf} = {g(0.05 / bonf)}")

    # supplementary: recorded frames (not in the candle sample)
    print("\nSupplementary (not part of the 61): the same event-level rule on RECORDED frames (full frames, every 30 min)")
    rev = wing_events({k: v for k, v in rec.items()}, MAIN, "upper")
    print("| close day | h of frame | rungs in band | lowest strike | YES bid | YES ask | p mid | hit |")
    print("|---|---|---|---|---|---|---|---|")
    for e in rev:
        r0 = e["rungs"][0]
        print(f"| {e['day']} | {e['h']:.2f} | {e['n_rungs']} | {e['k']:g} | {r0['yb'] * 100:.0f} | {r0['ya'] * 100:.0f} | "
              f"{e['p_mid'] * 100:.1f} | {e['hit']} |")
    print(f"recorded events with a frame in the window: {sum(1 for k in rec if k[0] == MAIN)}; with a band rung: {len(rev)}; "
          f"overlap with the candle events: {len({e['event'] for e in rev} & {e['event'] for e in evs})}")
    sup = [test_row("KXCOPPERD upper 12h recorded frames only", rev),
           test_row("KXCOPPERD upper 12h candles + recorded", evs + rev)]
    print_tests(sup, "Supplementary rows")

    # ---------------- 1b. exact hours around the cell
    print("\n## 1b. The same event-level test at each exact candle hour around the cell (window h +- 0.5: the hourly candle at h)")
    print("scripts/leads.py scores the '12h' cell in the window 11.5-12.5, i.e. the candle at h = 12.0; the 11-13 window "
          "of the command under test takes the NEWEST frame, which is the candle at h = 11.0 (section 1).")
    rows = []
    for h in HOURS:
        e = wing_events(cand[f"hr{h}"], MAIN, "upper")
        same = [x["event"] for x in e] == [x["event"] for x in evs] and [x["hit"] for x in e] == [x["hit"] for x in evs]
        if h == 11 and same:
            rows.append(dict(main_row, label="KXCOPPERD upper h = 11.0 (window 10.5-11.5; same events as the scanned cell)"))
            continue
        rows.append(test_row(f"KXCOPPERD upper h = {h}.0 (window {h - 0.5:g}-{h + 0.5:g})", e))
    print_tests(rows, "Exact-hour table, upper wing (NO on YES 2-10c)")
    for h in HOURS:
        r = reproduce(cand[f"hr{h}"], MAIN, "upper")
        print(f"h = {h}.0: cell-style NO net {r['mean']:+.2f}c over {r['days']} close days, {r['lost']} losing, YES hit per rung "
              f"{r['yes_hit']:.3f}, {r['rungs']} rungs")
    at11 = {ev: rec for (ss, ev), rec in cand["hr11"].items() if ss == MAIN}
    print("\nThe events that hit at the neighbouring hours, and what the same rung looked like at h = 11.0 (why 11.0 shows none):")
    print("| hour | close day | band rung strike | YES bid/ask then | in the h=11.0 cell? | the same rung at h = 11.0 |")
    print("|---|---|---|---|---|---|")
    for h in HOURS:
        if h == 11:
            continue
        for e in wing_events(cand[f"hr{h}"], MAIN, "upper"):
            hit_rungs = [r for r in e["rungs"] if r["pay"] == 1.0]
            if not hit_rungs:
                continue
            r0 = hit_rungs[0]
            rec11 = at11.get(e["event"])
            if rec11 is None:
                note, where = "no frame at 11.0 with a rated rung", "n/a"
            else:
                same = [x for x in rec11["rows"] if x["k"] == r0["k"]]
                cell11 = any(x["id"] == r0["id"] for x in rec11["rows"] if in_band(x, "upper"))
                note = "yes" if cell11 else "no"
                where = (f"bid {same[0]['yb'] * 100:.0f} / ask {same[0]['ya'] * 100:.0f} (mid {mid_c(same[0]):.1f}c)"
                         if same else "rung not quoted")
            print(f"| {h}.0 | {e['day']} | {r0['k']:g} | {r0['yb'] * 100:.0f}/{r0['ya'] * 100:.0f} | {note} | {where} |")
    print("scripts/leads.py row 5 said for the 11.5-12.5 window: 45 close days, +2.11c, t +3.93, 2 losing days, worst -17.8c")

    # ---------------- 2. horizons
    print("\n## 2. Calibration of the same wing by horizon (window centre +-1 h)")
    horizon_rows = {}
    for mode, pre, ttl in (("newest", "new", "Rule A: the cell's own rule, the NEWEST frame inside the window (for hourly "
                                                  "candles the window's low edge: the real horizon is about centre - 1 h)"),
                           ("nearest", "near", "Rule B: the frame NEAREST the centre (hourly candles: the centre itself)")):
        for wing, wname in (("upper", "upper wing: YES rungs 2-10c, hit = lowest-strike band rung pays YES"),
                            ("mirror", "downside wing (mirror): YES rungs 90-98c, hit = highest-strike band rung pays NO")):
            rows = []
            for c in CENTRES:
                if wing == "upper" and mode == "newest" and c == 12:
                    rows.append(main_row)        # the identical window (11-13 h, newest frame): not counted twice
                    continue
                e = wing_events(cand[f"{pre}{c}"], MAIN, wing)
                tag = " (the scanned cell's mirror)" if wing == "mirror" and mode == "newest" and c == 12 else ""
                rows.append(test_row(f"KXCOPPERD {wing} centre {c}h rule {'A' if mode == 'newest' else 'B'}{tag}", e))
            print_tests(rows, f"{ttl}; {wname}")
            horizon_rows[(wing, mode)] = rows

    print("\nWing totals over the seven horizons (the horizons share the same price paths: these are descriptions, "
          "not seven independent tests, and no pooled P is claimed)")
    print("| wing | rule | hits | E mid | hits / E | horizons with hits < E | horizons with hits > E |")
    print("|---|---|---|---|---|---|---|")
    for (wing, mode), rows in horizon_rows.items():
        o = sum(r["obs"] for r in rows)
        ee = sum(r["mid"]["E"] for r in rows)
        print(f"| {wing} | {'A' if mode == 'newest' else 'B'} | {o} | {ee:.3f} | {o / ee:.3f} | "
              f"{sum(1 for r in rows if r['obs'] < r['mid']['E'])} | {sum(1 for r in rows if r['obs'] > r['mid']['E'])} |")

    # ---------------- 3. placebo
    print("\n## 3. Placebo: identical event-level test, 12 h window (11-13 h before the SETTLE), upper wing, candle closes")
    rows, pool = [], []
    for s in [MAIN] + PLACEBOS:
        e = wing_events(cand["main"], s, "upper")
        if s != MAIN:
            pool += e
        r = main_row if s == MAIN else test_row(f"{s} upper 11-13h newest frame", e)
        if s == "KXWTI":
            moved = sum(1 for (ss, ev), v in cand["main"].items() if ss == s and v["close"] - v["settle"] > 0)
            r = dict(r)
            r["label"] += f" (settle keyed; {moved} of {sum(1 for k in cand['main'] if k[0] == s)} events carry the 4 h offset)"
        rows.append(r)
    rows.append(test_row("four placebos pooled (same-day events of different series treated as independent)", pool))
    print_tests(rows, "Placebo table")
    pc = main_row["mid"]["le"]
    print(f"Copper against four placebos: chance that the smallest P of five independent calibrated series is <= copper's "
          f"{g(pc)} is 1-(1-P)^5 = {g(1 - (1 - pc) ** 5)} (five series, not the 798 cells the scan chose from)")
    for s in PLACEBOS:
        e = wing_events(cand["main"], s, "upper")
        r = reproduce(cand["main"], s, "upper")
        print(f"{s}: cell-style NO net {r['mean']:+.2f}c over {r['days']} close days ({r['lost']} losing), YES hit per rung "
              f"{r['yes_hit']:.3f}, events {len(e)}")

    # ---------------- 4. size
    print("\n## 4. Size on RECORDED frames (panel.frames full frames, newest frame 10-14 h before the close; no candle)")
    sz = size_study(results, offs)
    print("Displayed contracts at the NO ask = the YES bid size (ybs) of each band rung (YES mid 2-10c, spread <= 5c).")
    print("| close day | h | rungs quoted | band rungs | NO ask (c) per band rung | displayed at the NO ask | settled |")
    print("|---|---|---|---|---|---|---|")
    allsz, best, tot = [], [], []
    for r in sz:
        nos = ", ".join(f"{(1 - x['yb']) * 100:.0f}" for x in r["band"])
        ss = [x["ybs"] for x in r["band"]]
        allsz += ss
        if ss:
            best.append(max(ss))
            tot.append(sum(ss))
        print(f"| {r['day']} | {r['h']:.2f} | {r['n_quoted']} | {len(r['band'])} | {nos or '-'} | "
              f"{', '.join(f'{x:g}' for x in ss) or '-'} | {r['settled']} |")
    print(f"recorded events with a frame 10-14 h out: {len(sz)}; with at least one band rung: {sum(1 for r in sz if r['band'])}; "
          f"band rungs: {len(allsz)}")
    if allsz:
        print(f"displayed at the NO ask, per rung: median {statistics.median(allsz):g}, p10 {pct10(allsz):g} (cell.py's "
              f"definition), min {min(allsz):g}, max {max(allsz):g}; rungs showing under 10: {sum(1 for x in allsz if x < 10)} "
              f"of {len(allsz)}; zero: {sum(1 for x in allsz if x == 0)}")
        print(f"per event: best single rung median {statistics.median(best):g} (min {min(best):g}, max {max(best):g}); "
              f"whole band summed median {statistics.median(tot):g} (min {min(tot):g}, max {max(tot):g}); the paper engine "
              f"fills half of what is displayed")

    # ---------------- 5. forward power and the honest count
    print("\n## 5. What the test can show: exact forward power (one-sided exact binomial, size <= 5%, true rate = half the implied)")
    pbar = main_row["p_mean"]
    spans = sorted({e["close"] for e in evs})
    weeks = (spans[-1] - spans[0]) / 86400.0 / 7.0 + 1.0 / 7.0
    per_week = len(evs) / weeks
    print(f"sample mean implied p (lowest-strike band rung, mid) = {pbar:.4f}; events per calendar week in the candle sample "
          f"= {per_week:.2f} ({len(evs)} events over {weeks:.1f} weeks)")
    be = reproduce(cand["main"], MAIN, "upper")
    print(f"break-even: the cell's net at zero hits is {be['mean']:+.2f}c a contract on a mean mid of {be['mid']:.2f}c, so NO "
          f"breaks even at a true YES-hit rate of about {be['mean'] / be['mid']:.2f} of the implied mid (half-spread and "
          f"fee are the rest): 'half the implied rate' is about the break-even, not a big edge")
    bar = 0.05 / 798
    for label, pp in (("0.05", 0.05), ("0.07", 0.07), (f"{pbar:.4f}", pbar), ("0.09", 0.09)):
        nz = math.ceil(math.log(bar) / math.log(1 - pp))
        print(f"post-selection bar {g(bar)}: zero hits clears it only from N = {nz} events at p = {label} "
              f"(the sample has {len(evs)})")
    grid = [("p = 0.05", 5, 100), ("p = 0.07", 7, 100), (f"p = sample mean {pbar:.3f}", int(round(pbar * 1000)), 1000),
            ("p = 0.09", 9, 100)]
    marks = [61, 100, 150, 200, 250, 300, 400, 500, 600, 800]
    for label, a_, d_ in grid:
        rows = power_table(a_, d_)
        n_rej = next((r[0] for r in rows if r[1] >= 0), None)
        f50, s50 = first_and_stay(rows, 0.5)
        f80, s80 = first_and_stay(rows, 0.8)
        f90, s90 = first_and_stay(rows, 0.9)
        print(f"\n{label}: zero hits first rejects calibration at N = {n_rej} events; power 50%: first at N = {f50}, "
              f"always from N = {s50}; power 80%: first {f80}, always from {s80}; power 90%: first {f90}, always from {s90} "
              f"(calendar weeks at {per_week:.2f} events a week: 80% first {None if f80 is None else round(f80 / per_week, 1)}, "
              f"always {None if s80 is None else round(s80 / per_week, 1)})")
        print("| N events | reject if hits <= | exact size | power at half the implied rate | expected hits under implied | "
              "under half |")
        print("|---|---|---|---|---|---|")
        for n in marks:
            r = rows[n - 1]
            print(f"| {n} | {r[1] if r[1] >= 0 else 'cannot reject'} | {g(r[2])} | {g(r[3])} | {n * a_ / d_:.2f} | "
                  f"{n * a_ / d_ / 2:.2f} |")
    print("\nFor the record, the power of the event test on THIS sample's n = 61 at the mid p_e, true rate half the implied: ")
    ps = [e["p_mid"] for e in evs]
    dist_h, den_h = pb_dist([to_int(p / 2.0) for p in ps])
    dist_i, den_i = pb_dist([to_int(p) for p in ps])
    cum, c_rej = 0, -1
    for k in range(len(ps) + 1):
        cum += dist_i[k]
        if cum * 20 <= den_i:
            c_rej = k
        else:
            break
    if c_rej >= 0:
        size = float(Fraction(sum(dist_i[: c_rej + 1]), den_i))
        pw = float(Fraction(sum(dist_h[: c_rej + 1]), den_h))
        print(f"reject at <= {c_rej} hits (exact size {g(size)}); power at half the implied rate {g(pw)}")
    else:
        print("even 0 hits does not reject at 5% on these 61 events")

    print("\n## 6. The honest count: every cell this script computed (each with 4 price variants: mid, ask, 0.8 x mid, bid, bid)")
    print(f"cells: {len(LOOKS)}; likelihood tests: {4 * len(LOOKS)} (each cell in 4 price variants, exact P and bootstrap)")
    for i, x in enumerate(LOOKS, 1):
        print(f"{i:3d}. {x}")
    print("also computed, not extra cells: the reproduction of the scanned cell and of its mirror (they are cells 1 and "
          "the mirror 12h rule A), the recorded-frame size table (window 10-14 h, 1 cell), 4 forward-power grids "
          "(arithmetic on p, no data).")
    print(f"data cells in all: {len(LOOKS)} + 1 (size table) = {len(LOOKS) + 1}, on top of the 798 cells the scan counted and the "
          f"cell.py runs before this task (the 1 h and 6 h rows of the horizon table, the mirror, the KXWTI placebo).")


if __name__ == "__main__":
    main()
