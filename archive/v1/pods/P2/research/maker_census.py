#!/usr/bin/env python3
"""P2 maker census: where can a passive post-only maker earn on maker-fee-free Kalshi series?

Read-only on data/. Rerun any time:

    python3 pods/P2/research/maker_census.py                 # all snaps under data/snaps/
    python3 pods/P2/research/maker_census.py --days 2026-12-09 2026-12-10 --json pods/P2/research/maker_census.json

Inputs (never written):
  data/snaps/<day>/*.json.gz      engine snapshots (compact: top of book, vol, last; no prints, no depth)
  data/cache/kalshi_series.json   GET /series cache {series: {c, f: fee_type, m}}
  config/fund.json                fees.maker_series (engine charges maker fees there too) and universe mandates
  data/meta/settled.json, data/episodes/*/settlement.json   settled results (partial: markets the fund touched/recorded)
  data/episodes/*/steps.jsonl.gz  the recorder's real trade tape (taker side), used only to calibrate the snap model

Maker-free = the engine's own test (engine/adapters/kalshi.py normalise + engine/fetch.py): fee[2] == 0, i.e. the
series' fee_type has no "maker" in it AND the series is not in config fees.maker_series. The script asserts that the
snapshot flag agrees with the cache rule and counts mismatches.

Method
  Window   two consecutive snaps <= 45 min apart. A market-window needs the market in both snaps.
  Flow     dv = vol(t1) - vol(t0). Flow "at 6-94c" counts dv where last(t1) is in [0.06, 0.94].
  Side     coarse, from the last print only (as in the P5 census): bid-side if last(t1) <= yb(t0) (a YES seller hit the
           bid), ask-side if last(t1) >= ya(t0), else inside. All of the window's dv is credited to that side.
  Fill     the engine's maker model (engine/broker.py process_resting) approximated on snaps: a resting order sits
           behind the displayed size at its price (q_ahead = ybs/yas at t0); prints at its price first consume
           q_ahead at execution.maker_print_fraction (0.5); the rest fills us at 0.5 per print. Snap version:
             join-touch bid  L = yb0, q = ybs0, fills min(25, floor(0.5*dv - q)) if bid-side
             1c-inside bid   L = yb0 + 1c (only if spread >= 2c), q = 0, fills min(25, floor(0.5*dv)) if last1 <= L
             asks mirror (L = ya0 / ya0 - 1c, sell YES = buy NO at 1 - L).
           Quotes only at L in [0.06, 0.94]. 25-lot quotes. Prints through the level are treated as at-level
           (conservative). Calibrated against the real tape where the recorder has it (see "tape check").
  Markout  per fill, in cents, vs the mid of later snaps: h1 = mid at t1 (~+30 min after the quote went up, ~+15 min
           after the average fill), h2 = mid at the next snap (~+60). Buy YES at L: mid - L. Sell YES at L: L - mid.
           If the market is gone from the later snap and a settled result is known, the result is used as the mid;
           otherwise the fill is counted as "lost" (lost share is reported: a high value means flow just before reveal).
           Settlement markout where the result is known (result - L, or L - result).
           SE is clustered by event (CR1: sqrt(G/(G-1)) * sqrt(sum_g (sum_i e_i)^2) / N).
  Fees     0 maker fee by construction (maker-free series only). Exiting by taking would pay the taker fee (not modelled).
"""
from __future__ import annotations

import argparse
import glob
import gzip
import json
import math
import os
import re
import statistics as stats
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MAX_GAP = 45 * 60
LOT = 25
PF = 0.5            # execution.maker_print_fraction
LO, HI = 0.06, 0.94

# P2 already quotes or has ruled these out (NOTES.md); kept for calibration in an appendix, not ranked.
P2_DONE = [r"^KXHIGH(NY|CHI|MIA|AUS|DEN|LAX|PHIL)$", r"^KXTSAD$", r"^KXTSAW$", r"^KXEARNINGSMENTION", r"^KXBTCD$", r"^KXETHD$",
           r"^KXNCAAWBGAME$", r"^KXINXU$", r"^KXNASDAQ100U$"]
HTC_BUCKETS = [(0, 1, "<1h"), (1, 6, "1-6h"), (6, 24, "6-24h"), (24, 72, "1-3d"), (72, 240, "3-10d"), (240, 1e9, ">10d")]


def p(*a):
    return os.path.join(ROOT, *a)


def load_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def load_snaps(days):
    files = []
    for d in days:
        files += sorted(glob.glob(p("data", "snaps", d, "*.json.gz")))
    out = []
    for f in files:
        with gzip.open(f, "rt") as fh:
            d = json.load(fh)
        if not d.get("ok", True):
            continue
        out.append((float(d["ts"]), {m["id"]: m for m in d.get("markets") or []}))
    out.sort(key=lambda x: x[0])
    return out


def load_results():
    res = {}
    for k, v in (load_json(p("data", "meta", "settled.json"), {}) or {}).items():
        try:
            res[k] = float(v[0])
        except (TypeError, ValueError, IndexError):
            pass
    for f in glob.glob(p("data", "episodes", "*", "settlement.json")):
        for t, v in (load_json(f, {}) or {}).items():
            try:
                res.setdefault("K:" + t, float(v))
            except (TypeError, ValueError):
                pass
    return res


def load_tape():
    """{market id: [(ts, yp, n, side)]} and {market id: set of step ts where it was recorded}."""
    tape, seen = defaultdict(list), defaultdict(list)
    for f in glob.glob(p("data", "episodes", "*", "steps.jsonl.gz")):
        with gzip.open(f, "rt") as fh:
            for line in fh:
                s = json.loads(line)
                for t in s.get("books") or {}:
                    seen["K:" + t].append(s["ts"])
                for tr in s.get("trades") or []:
                    tape["K:" + tr["t"]].append((tr["ts"], tr["yp"], tr["n"], tr["side"]))
    for v in tape.values():
        v.sort()
    return tape, seen


def mid_of(m):
    if m is None:
        return None
    yb, ya = m.get("yb"), m.get("ya")
    if yb is not None and ya is not None:
        return (yb + ya) / 2.0
    return None


def cluster_se(vals, groups):
    n = len(vals)
    if n < 2:
        return None
    mu = sum(vals) / n
    by = defaultdict(float)
    for v, g in zip(vals, groups):
        by[g] += v - mu
    G = len(by)
    if G < 2:
        return None
    return math.sqrt(G / (G - 1.0)) * math.sqrt(sum(s * s for s in by.values())) / n


def summarize(xs, groups, w=None):
    if not xs:
        return {"n": 0}
    out = {"n": len(xs), "events": len(set(groups)), "mean": sum(xs) / len(xs), "median": stats.median(xs),
           "se_cl": cluster_se(xs, groups)}
    if w:
        tw = sum(w)
        out["wmean"] = sum(a * b for a, b in zip(xs, w)) / tw if tw else None
    return out


def engine_fill_from_tape(prints, side, L, q, lot=LOT):
    """Exact broker._hits/process_resting logic for one resting YES-token order (side 'buy' or 'sell' YES)."""
    got = 0.0
    for ts, yp, n, tside in prints:
        if side == "buy":       # our YES bid is hit by a taker buying NO
            if tside != "no" or yp > L + 1e-9:
                continue
        else:                   # our YES offer (= NO bid at 1-L) is lifted by a taker buying YES
            if tside != "yes" or yp < L - 1e-9:
                continue
        avail = PF * float(n)
        if abs(yp - L) < 1e-6:
            if q >= avail:
                q -= avail
                continue
            avail -= q
            q = 0.0
        got += avail
        if got >= lot:
            break
    return math.floor(min(lot, got) + 1e-9)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", nargs="*", default=None, help="snap day folders (default: all)")
    ap.add_argument("--json", default=None, help="write per-series results here")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--pool-detail", nargs=2, default=None, metavar=("CATEGORY", "BUCKET"),
                    help="per-series breakdown of one pooled cell, e.g. Sports 1-3d")
    ap.add_argument("--series", nargs="*", default=None, help="also print per-hour-to-close markouts for these")
    a = ap.parse_args()
    days = a.days or sorted(os.path.basename(x) for x in glob.glob(p("data", "snaps", "*")))

    meta = (load_json(p("data", "cache", "kalshi_series.json"), {}) or {}).get("v", {})
    cfg = load_json(p("config", "fund.json"), {})
    maker_cfg = set((cfg.get("fees") or {}).get("maker_series") or [])
    uni = cfg.get("universe") or {}
    mandate = defaultdict(list)
    for pod, ss in (uni.get("series_by_pod") or {}).items():
        for s in ss:
            mandate[s].append(pod)
    prefixes = uni.get("series_prefixes_by_pod") or {}

    def pods_for(s):
        out = list(mandate.get(s, []))
        for pod, pres in prefixes.items():
            if any(s.startswith(x) for x in pres) and pod not in out:
                out.append(pod)
        return out

    def maker_free(s):
        f = (meta.get(s) or {}).get("f")
        if f is None:
            return None
        return ("maker" not in f) and s not in maker_cfg

    snaps = load_snaps(days)
    results = load_results()
    tape, tape_seen = load_tape()
    span_h = (snaps[-1][0] - snaps[0][0]) / 3600.0 if snaps else 0
    print(f"snaps {len(snaps)}  {days}  span {span_h:.1f} h  settled results known {len(results)}")

    S = defaultdict(lambda: {"mk": set(), "ev": set(), "mw": 0, "mw_flow": 0, "dv": 0.0, "dv_mid": 0.0, "spr": [],
                             "tb": [], "ta": [], "htc": defaultdict(float), "htx": defaultdict(float), "side": defaultdict(float), "tmpl": 0,
                             "fills": {k: [] for k in ("join", "in1")}, "cat": None, "hours": 0.0})
    flag_mismatch, unknown = 0, set()
    win_hours = 0.0
    tape_cmp = defaultdict(lambda: {"n": 0, "snap_fill": 0, "tape_fill": 0, "both": 0, "snap_c": 0, "tape_c": 0,
                                    "tape_mk": [], "snap_mk": []})

    idx_by_ts = list(range(len(snaps)))
    for i in idx_by_ts[:-1]:
        t0, A = snaps[i]
        t1, B = snaps[i + 1]
        if t1 - t0 > MAX_GAP or t1 <= t0:
            continue
        dt = (t1 - t0) / 3600.0
        win_hours += dt
        later = snaps[i + 2] if i + 2 < len(snaps) and snaps[i + 2][0] - t1 <= MAX_GAP else None
        prev1 = snaps[i - 1] if i >= 1 and t0 - snaps[i - 1][0] <= MAX_GAP else None
        prev2 = snaps[i - 2] if i >= 2 and prev1 and prev1[0] - snaps[i - 2][0] <= MAX_GAP else None
        for mid, m0 in A.items():
            s = m0.get("series")
            mf = maker_free(s)
            if mf is None:
                unknown.add(s)
                continue
            fee = m0.get("fee") or ["k", 1, 0]
            if bool(mf) != (len(fee) > 2 and not fee[2]):
                flag_mismatch += 1
            if not mf:
                continue
            m1 = B.get(mid)
            if m1 is None:
                continue
            R = S[s]
            R["cat"] = (meta.get(s) or {}).get("c")
            R["mk"].add(mid)
            ev = m0.get("event") or mid
            R["ev"].add(ev)
            R["mw"] += 1
            dv = (m1.get("vol") or 0.0) - (m0.get("vol") or 0.0)
            if dv < 0:
                dv = 0.0
            yb, ya, ybs, yas = m0.get("yb"), m0.get("ya"), m0.get("ybs") or 0.0, m0.get("yas") or 0.0
            last1 = m1.get("last")
            if yb is not None and ya is not None:
                R["spr"].append(round((ya - yb) * 100))
                R["tb"].append(ybs)
                R["ta"].append(yas)
                if ya - yb >= 0.15 and dv == 0:
                    R["tmpl"] += 1
            if dv <= 0 or last1 is None:
                continue
            R["mw_flow"] += 1
            R["dv"] += dv
            midprice = LO <= last1 <= HI
            htc = ((m0.get("close") or t0) - t0) / 3600.0
            htx = ((m0.get("exp") or m0.get("close") or t0) - t0) / 3600.0
            if midprice:
                R["dv_mid"] += dv
            for key, hv in (("htc", htc), ("htx", htx)):
                for lo, hi, lab in HTC_BUCKETS:
                    if lo <= hv < hi:
                        if midprice:
                            R[key][lab] += dv
                        break
            side = "inside"
            if yb is not None and last1 <= yb + 1e-9:
                side = "bid"
            elif ya is not None and last1 >= ya - 1e-9:
                side = "ask"
            if midprice:
                R["side"][side] += dv
            if yb is None or ya is None:
                continue
            spread = ya - yb
            m2 = later[1].get(mid) if later else None

            def mk(L, buy, m_at, gone_ts):
                v = mid_of(m_at)
                if v is None and m_at is None:
                    r = results.get(mid)
                    if r is not None:
                        v = r
                if v is None:
                    return None
                return (v - L) * 100 if buy else (L - v) * 100

            res = results.get(mid)
            # causal calm flag: the mid moved <= 2c in each of the two windows before t0 (a bot can see this)
            calm = False
            if prev1 and prev2:
                ma, mb, mc = mid_of(prev2[1].get(mid)), mid_of(prev1[1].get(mid)), mid_of(m0)
                calm = None not in (ma, mb, mc) and abs(mc - mb) <= 0.02 + 1e-9 and abs(mb - ma) <= 0.02 + 1e-9
            quotes = []
            if side == "bid":
                quotes.append(("join", True, yb, max(0.0, PF * dv - ybs)))
            if side == "ask":
                quotes.append(("join", False, ya, max(0.0, PF * dv - yas)))
            if spread >= 0.02 - 1e-9:
                if last1 <= yb + 0.01 + 1e-9:
                    quotes.append(("in1", True, round(yb + 0.01, 2), PF * dv))
                if last1 >= ya - 0.01 - 1e-9:
                    quotes.append(("in1", False, round(ya - 0.01, 2), PF * dv))
            for kind, buy, L, avail in quotes:
                if not (LO <= L <= HI):
                    continue
                q = math.floor(min(LOT, avail) + 1e-9)
                if q < 1:
                    continue
                h1 = mk(L, buy, m1, t1)
                h2 = mk(L, buy, m2, later[0]) if later else None
                lost2 = later is not None and m2 is None and res is None
                st = None
                if res is not None:
                    st = (res - L) * 100 if buy else (L - res) * 100
                R["fills"][kind].append({"ev": ev, "q": q, "h1": h1, "h2": h2, "st": st, "lost2": lost2, "htc": htc,
                                         "half": spread * 50, "L": L, "buy": buy, "id": mid, "t0": t0,
                                         "htx": htx, "calm": calm, "sf_snap": None})
            # ---- tape check (join-touch only, markets the recorder covered across this window)
            seen = tape_seen.get(mid)
            if seen and any(t0 < x <= t1 + 300 for x in seen):
                pr = [x for x in tape.get(mid, []) if t0 < x[0] <= t1]
                C = tape_cmp[s]
                for buy, L, q0 in ((True, yb, ybs), (False, ya, yas)):
                    if not (LO <= L <= HI):
                        continue
                    C["n"] += 1
                    tf = engine_fill_from_tape(pr, "buy" if buy else "sell", L, q0)
                    sf = 0
                    if buy and side == "bid":
                        sf = math.floor(min(LOT, max(0.0, PF * dv - ybs)) + 1e-9)
                    if (not buy) and side == "ask":
                        sf = math.floor(min(LOT, max(0.0, PF * dv - yas)) + 1e-9)
                    C["snap_fill"] += sf >= 1
                    C["tape_fill"] += tf >= 1
                    C["both"] += (sf >= 1) and (tf >= 1)
                    C["snap_c"] += sf
                    C["tape_c"] += tf
                    if sf >= 1:
                        v = mid_of(m1)
                        if v is not None:
                            C["snap_mk"].append(((v - L) * 100 if buy else (L - v) * 100, ev))
                    if tf >= 1:
                        v = mid_of(m1)
                        if v is not None:
                            C["tape_mk"].append(((v - L) * 100 if buy else (L - v) * 100, ev))

    # ---- per-series rows
    rows = []
    for s, R in S.items():
        if R["mw"] == 0:
            continue
        hrs = win_hours
        row = {"series": s, "cat": R["cat"], "markets": len(R["mk"]), "events": len(R["ev"]),
               "flow_ch": R["dv"] / hrs, "flow_mid_ch": R["dv_mid"] / hrs, "flow_share": R["mw_flow"] / R["mw"],
               "spread_p50": stats.median(R["spr"]) if R["spr"] else None,
               "touch_bid_p50": stats.median(R["tb"]) if R["tb"] else None,
               "touch_ask_p50": stats.median(R["ta"]) if R["ta"] else None,
               "template_share": R["tmpl"] / max(1, len(R["spr"])),
               "htc_mid": {k: v / R["dv_mid"] for k, v in R["htc"].items()} if R["dv_mid"] else {},
               "htx_mid": {k: v / R["dv_mid"] for k, v in R["htx"].items()} if R["dv_mid"] else {},
               "side_mid": {k: v / R["dv_mid"] for k, v in R["side"].items()} if R["dv_mid"] else {},
               "p2_done": any(re.search(x, s) for x in P2_DONE), "pods": pods_for(s)}
        for kind in ("join", "in1"):
            F = R["fills"][kind]
            row[kind + "_windows"] = len(F)
            row[kind + "_contracts"] = sum(f["q"] for f in F)
            row[kind + "_fills_per_day"] = len(F) / hrs * 24
            for h in ("h1", "h2", "st"):
                xs = [(f[h], f["ev"], f["q"]) for f in F if f[h] is not None]
                row[f"{kind}_{h}"] = summarize([x[0] for x in xs], [x[1] for x in xs], [x[2] for x in xs])
            for tag, cond in (("calm", lambda f: f["calm"]), ("calm6", lambda f: f["calm"] and f["htx"] >= 6)):
                FF = [f for f in F if cond(f)]
                row[f"{kind}_{tag}_fills_per_day"] = len(FF) / hrs * 24
                for h in ("h1", "h2"):
                    xs = [(f[h], f["ev"]) for f in FF if f[h] is not None]
                    row[f"{kind}_{tag}_{h}"] = summarize([x[0] for x in xs], [x[1] for x in xs])
            row[kind + "_lost2"] = (sum(1 for f in F if f["lost2"]) / len(F)) if F else None
            row[kind + "_half"] = stats.median([f["half"] for f in F]) if F else None
        FA = R["fills"]["join"] + R["fills"]["in1"]
        for tag, cond in (("calm", lambda f: f["calm"]), ("calm6", lambda f: f["calm"] and f["htx"] >= 6)):
            FF = [f for f in FA if cond(f)]
            row[f"pool_{tag}_fills_per_day"] = len(FF) / hrs * 24
            xs = [(f["h2"], f["ev"]) for f in FF if f["h2"] is not None]
            row[f"pool_{tag}_h2"] = summarize([x[0] for x in xs], [x[1] for x in xs])
        rows.append(row)
    rows.sort(key=lambda r: -r["flow_mid_ch"])

    def fmt(x, nd=1):
        return "—" if x is None else (f"{x:,.{nd}f}" if isinstance(x, float) else str(x))

    def mkfmt(d):
        if not d or d.get("n", 0) == 0:
            return "n 0"
        se = d.get("se_cl")
        return f"{d['mean']:+.2f} (med {d['median']:+.1f}, se {fmt(se, 2)}, n {d['n']}/{d['events']}ev)"

    print(f"window-hours {win_hours:.1f}; maker-flag mismatches {flag_mismatch}; series missing from cache "
          f"{sorted(x for x in unknown if x)}")
    ranked = [r for r in rows if not r["p2_done"]]
    done = [r for r in rows if r["p2_done"]]

    def census_line(r):
        htx = ", ".join(f"{k} {v:.0%}" for k, v in sorted(r["htx_mid"].items(), key=lambda x: -x[1])[:2])
        sd = r["side_mid"]
        return "|".join([r["series"], str(r["cat"]), str(r["markets"]), str(r["events"]), fmt(r["flow_mid_ch"], 0),
                         fmt(r["flow_ch"], 0), f"{r['flow_share']:.0%}", fmt(r["spread_p50"], 0),
                         f"{fmt(r['touch_bid_p50'], 0)}/{fmt(r['touch_ask_p50'], 0)}", f"{r['template_share']:.0%}", htx,
                         f"{sd.get('bid', 0):.0%}/{sd.get('ask', 0):.0%}/{sd.get('inside', 0):.0%}",
                         ",".join(r["pods"]) or "-"])

    def mk_line(r):
        return "|".join([r["series"], fmt(r["join_fills_per_day"], 0), mkfmt(r["join_h1"]), mkfmt(r["join_h2"]),
                         fmt(r["in1_fills_per_day"], 0), mkfmt(r["in1_h1"]), mkfmt(r["in1_h2"]),
                         fmt(r["pool_calm_fills_per_day"], 0), mkfmt(r["pool_calm_h2"]), mkfmt(r["pool_calm6_h2"]),
                         f"{fmt(r['join_lost2'], 2)}/{fmt(r['in1_lost2'], 2)}"])

    chdr = "series|cat|mkts|ev|c/h 6-94|c/h all|any-flow|spr p50 c|touch b/a p50|tmpl|flow by h-to-exp (6-94)|side b/a/in|mandates"
    mhdr = "series|join fills/d|join h1|join h2|in1 fills/d|in1 h1|in1 h2|calm fills/d|calm h2|calm & >=6h-to-exp h2|lost2 j/i"
    print(f"\n== A. CENSUS, top {a.top} maker-free series by flow at 6-94c (not P2-done)")
    print(chdr)
    for r in ranked[: a.top]:
        print(census_line(r))
    print(f"\n== B. MARKOUTS (cents per contract, mean (median, event-clustered se, n fills/events)), same series")
    print(mhdr)
    for r in ranked[: a.top]:
        print(mk_line(r))
    print("\n== C. SHORTLIST: any maker-free series (not P2-done) with >= 20 calm fills, by calm h2 mean")
    print(mhdr)
    sl = [r for r in ranked if r["pool_calm_h2"].get("n", 0) >= 20]
    for r in sorted(sl, key=lambda r: -r["pool_calm_h2"]["mean"])[:30]:
        print(mk_line(r) + f"|c/h 6-94 {fmt(r['flow_mid_ch'], 0)}|spr {fmt(r['spread_p50'], 0)}")
    print("\n== D. P2 ALREADY QUOTES / RULED OUT (calibration), with >= 1 fill")
    print(mhdr)
    for r in done:
        if r["join_windows"] + r["in1_windows"] > 0:
            print(mk_line(r) + f"|c/h 6-94 {fmt(r['flow_mid_ch'], 0)}|spr {fmt(r['spread_p50'], 0)}")

    print("\n== E. SETTLEMENT MARKOUTS (only where a result is known; partial, biased to markets the fund touched)")
    for r in rows:
        for kind in ("join", "in1"):
            d = r[f"{kind}_st"]
            if d.get("n", 0) >= 5:
                print(f"{r['series']} {kind}: {mkfmt(d)}")

    print("\n== F. TAPE CHECK (join-touch, market-windows the recorder covered): snap model vs exact engine fills on prints")
    print("series|quote-windows|snap fills|tape fills|both|snap contracts|tape contracts|snap-fill markout h1|tape-fill markout h1")
    for s, C in sorted(tape_cmp.items(), key=lambda x: -x[1]["n"]):
        if C["n"] < 20:
            continue
        tm = summarize([x[0] for x in C["tape_mk"]], [x[1] for x in C["tape_mk"]])
        sm = summarize([x[0] for x in C["snap_mk"]], [x[1] for x in C["snap_mk"]])
        print("|".join([s, str(C["n"]), str(C["snap_fill"]), str(C["tape_fill"]), str(C["both"]), str(C["snap_c"]),
                        str(C["tape_c"]), mkfmt(sm), mkfmt(tm)]))
    allt = [x for C in tape_cmp.values() for x in C["tape_mk"]]
    alls = [x for C in tape_cmp.values() for x in C["snap_mk"]]
    print(f"ALL tape-covered: snap-model h1 {mkfmt(summarize([x[0] for x in alls], [x[1] for x in alls]))}; "
          f"tape-exact h1 {mkfmt(summarize([x[0] for x in allt], [x[1] for x in allt]))}")

    print("\n== G. POOLED BY CATEGORY x HOURS-TO-EXP (join + in1, not P2-done; per-day fills; event-clustered se)")
    print("category|h-to-exp|fills/d|contracts/d|series|h1|h2|calm h2")
    pool = defaultdict(list)
    for s, R in S.items():
        if any(re.search(x, s) for x in P2_DONE):
            continue
        for k in ("join", "in1"):
            for f in R["fills"][k]:
                lab = next(lb for lo, hi, lb in HTC_BUCKETS if lo <= f["htx"] < hi) if f["htx"] >= 0 else "<1h"
                pool[(R["cat"] or "?", lab)].append((s, f))
    order = {lb: i for i, (_, _, lb) in enumerate(HTC_BUCKETS)}
    for (cat, lab), L in sorted(pool.items(), key=lambda x: (str(x[0][0]), order[x[0][1]])):
        if len(L) < 20:
            continue
        h1 = [(f["h1"], f["ev"]) for _, f in L if f["h1"] is not None]
        h2 = [(f["h2"], f["ev"]) for _, f in L if f["h2"] is not None]
        c2 = [(f["h2"], f["ev"]) for _, f in L if f["h2"] is not None and f["calm"]]
        print("|".join([str(cat), lab, fmt(len(L) / win_hours * 24, 0), fmt(sum(f["q"] for _, f in L) / win_hours * 24, 0),
                        str(len({x for x, _ in L})), mkfmt(summarize([x[0] for x in h1], [x[1] for x in h1])),
                        mkfmt(summarize([x[0] for x in h2], [x[1] for x in h2])),
                        mkfmt(summarize([x[0] for x in c2], [x[1] for x in c2]))]))
    print("\n== H. POOLED BY SPREAD AT QUOTE, fills >= 24h before exp only (all categories, not P2-done)")
    print("spread c|quote|fills/d|series|h2|calm h2|median half-spread c")
    sp = defaultdict(list)
    for s, R in S.items():
        if any(re.search(x, s) for x in P2_DONE):
            continue
        for k in ("join", "in1"):
            for f in R["fills"][k]:
                if f["htx"] < 24:
                    continue
                c = round(f["half"] * 2)
                b = "1" if c <= 1 else "2" if c == 2 else "3-4" if c <= 4 else "5-9" if c <= 9 else "10+"
                sp[(b, k)].append((s, f))
    for key in sorted(sp, key=lambda x: (["1", "2", "3-4", "5-9", "10+"].index(x[0]), x[1])):
        L = sp[key]
        h2 = [(f["h2"], f["ev"]) for _, f in L if f["h2"] is not None]
        c2 = [(f["h2"], f["ev"]) for _, f in L if f["h2"] is not None and f["calm"]]
        print("|".join([key[0], key[1], fmt(len(L) / win_hours * 24, 0), str(len({x for x, _ in L})),
                        mkfmt(summarize([x[0] for x in h2], [x[1] for x in h2])),
                        mkfmt(summarize([x[0] for x in c2], [x[1] for x in c2])),
                        fmt(stats.median([f["half"] for _, f in L]), 1)]))

    if a.pool_detail:
        cat, lab = a.pool_detail
        L = pool.get((cat, lab), [])
        by = defaultdict(list)
        for s_, f in L:
            if f["h2"] is not None:
                by[s_].append((f["h2"], f["ev"]))
        print(f"\n== G detail: {cat} {lab} by series (h2)")
        for s_, xs in sorted(by.items(), key=lambda x: -len(x[1]))[:25]:
            print(f"  {s_}: {mkfmt(summarize([x[0] for x in xs], [x[1] for x in xs]))}")

    if a.series:
        for s in a.series:
            R = S.get(s)
            if not R:
                continue
            print(f"\n== {s}: markouts by hours-to-exp (join + in1 pooled)")
            for lo, hi, lab in HTC_BUCKETS:
                F = [f for k in ("join", "in1") for f in R["fills"][k] if lo <= f["htx"] < hi]
                h2 = [(f["h2"], f["ev"]) for f in F if f["h2"] is not None]
                h1 = [(f["h1"], f["ev"]) for f in F if f["h1"] is not None]
                fc = [(f["h2"], f["ev"]) for f in F if f["h2"] is not None and f["calm"]]
                print(f"  {lab}: fills {len(F)}  h1 {mkfmt(summarize([x[0] for x in h1], [x[1] for x in h1]))}  "
                      f"h2 {mkfmt(summarize([x[0] for x in h2], [x[1] for x in h2]))}  "
                      f"calm h2 {mkfmt(summarize([x[0] for x in fc], [x[1] for x in fc]))}")
            for buy in (True, False):
                F = [f for k in ("join", "in1") for f in R["fills"][k] if f["buy"] == buy and f["h2"] is not None]
                print(f"  {'bid (buy YES)' if buy else 'ask (sell YES)'} h2: "
                      f"{mkfmt(summarize([f['h2'] for f in F], [f['ev'] for f in F]))}")
            evs = defaultdict(list)
            for k in ("join", "in1"):
                for f in R["fills"][k]:
                    if f["h2"] is not None:
                        evs[f["ev"]].append(f["h2"])
            top = sorted(evs.items(), key=lambda x: -len(x[1]))[:6]
            print("  biggest events (fills, mean h2): " + "; ".join(f"{e[2:]} {len(v)} {sum(v) / len(v):+.1f}" for e, v in top))

    if a.json:
        with open(a.json, "w") as f:
            json.dump({"days": days, "snaps": len(snaps), "span_h": span_h, "window_hours": win_hours,
                       "rows": [r for r in rows if r["flow_mid_ch"] > 0 or r["join_windows"] + r["in1_windows"] > 0]}, f,
                      separators=(",", ":"), default=lambda o: sorted(o) if isinstance(o, set) else str(o))
        print(f"\nwrote {a.json}")


if __name__ == "__main__":
    main()
