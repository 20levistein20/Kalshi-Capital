#!/usr/bin/env python3
"""Stage 2 of p3-shoulder-internals-2026-12-27 (see the .prereg.txt). Reads the FROZEN lists written by the .select.py
stage (quotes only), and only then the outcomes (engine.panel.outcomes), and scores four looks:

  LOOK 1 (A) what the filter takes and what those rungs realised
  LOOK 2 (B) the rungs it takes against the cell's rungs it rejects, by mid bucket
  LOOK 3 (C) dollars under the live caps at displayed depths 5, 20, 100 (and the real depth on recorded books)
  LOOK 4 (D) the event cap needed for 1% of desk capital over 20 close days, against the locked limits

  python3 -I research/notes/p3-shoulder-internals-2026-12-27.score.py > research/notes/p3-shoulder-internals-2026-12-27.score.out.txt
  python3 -I research/notes/p3-shoulder-internals-2026-12-27.score.py --selftest     (SYNTHETIC outcomes, to test the code only)

Read-only: data/ through engine.panel, config/fund.json, fund/risk.py; the only file written is none (stdout).
"""
import calendar
import hashlib
import json
import math
import pathlib
import re
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from engine import panel                      # noqa: E402
from engine.fees import fee as engine_fee      # noqa: E402
from fund import risk as R                     # noqa: E402

HERE = pathlib.Path(__file__).parent
STEM = "p3-shoulder-internals-2026-12-27"
FROZEN = HERE / f"{STEM}.taken.frozen.json"
STATUS = HERE / f"{STEM}.status-p3-line.out.txt"
DATA = ROOT / "data"
CFG = json.loads((ROOT / "config" / "fund.json").read_text())
SELFTEST = "--selftest" in sys.argv
_print = print


def print(*a, **k):                      # noqa: A001  ("n/a" + unit "c" reads "n/ac")
    _print(*[str(x).replace("n/ac", "n/a") for x in a], **k)


EVENT_CAP = 150.0
FILL_FRAC = 0.5
DEPTHS = (5, 20, 100)
POD_CAPITAL = 100_000.0
ALLOC = 2_500.0
ALLOC_AUDIT = 5_000.0
TARGET_PCT = 0.01
TARGET_DAYS = 20
BUCKETS = ((10.0, 13.0), (13.0, 16.0), (16.0, 20.0), (20.0, 25.0))
CLASSES = ("TAKEN", "REJ_EDGE", "REJ_PX", "REJ_MAXR")
MIN_DAYS_READ = 20
T_BAR = 2.0


# ------------------------------------------------------------------------------------------------ helpers
def f2(x, fmt="{:+.2f}"):
    return "n/a" if x is None else fmt.format(x)


def mean(v):
    return statistics.fmean(v) if v else None


def tstat(v):
    n = len(v)
    if n < 3:
        return None
    sd = statistics.stdev(v)
    return None if sd == 0 else statistics.fmean(v) / (sd / math.sqrt(n))


def halves(v):
    k = len(v) // 2
    a, b = v[:k], v[k:]
    return mean(a), mean(b)


def wilson_upper(h, n, z=1.96):
    if n == 0:
        return None
    p = h / n
    return (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


def welch(a, b):
    if len(a) < 3 or len(b) < 3:
        return None
    va, vb = statistics.variance(a), statistics.variance(b)
    se = math.sqrt(va / len(a) + vb / len(b))
    return None if se == 0 else (statistics.fmean(a) - statistics.fmean(b)) / se


def fee_order(mult, px, qty):
    return engine_fee(CFG, {"fee": ["k", mult, 0]}, px, qty)


def bucket_of(mid):
    c = round(mid * 100.0, 6)
    for lo, hi in BUCKETS:
        if lo <= c < hi:
            return f"{lo:g}-{hi:g}"
    return "other"


BNAMES = [f"{lo:g}-{hi:g}" for lo, hi in BUCKETS]


def day_series(rows, key="net"):
    """rung rows -> [(day, mean of event means)] in date order (rung -> event -> day)."""
    ev = {}
    for r in rows:
        ev.setdefault((r["day"], r["event"]), []).append(r[key])
    days = {}
    for (d, _e), v in ev.items():
        days.setdefault(d, []).append(statistics.fmean(v))
    return [(d, statistics.fmean(v)) for d, v in sorted(days.items())]


# ------------------------------------------------------------------------------------------------ load
def load():
    blob = FROZEN.read_text(encoding="utf-8")
    sha = hashlib.sha256(blob.encode("utf-8")).hexdigest()
    return json.loads(blob), sha


def outcomes_for(frozen):
    """{market id: 0.0/1.0} for binary results, and the set of events with any result."""
    if SELFTEST:
        res, evs = {}, set()
        for e in frozen["events"]:
            evs.add(e["event"])
            for fk in ("primary", "first"):
                if e.get(fk):
                    for c in e[fk]["cell"]:
                        res[c["id"]] = 1.0 if (int(hashlib.sha256(c["id"].encode()).hexdigest(), 16) % 7 == 0) else 0.0
        return res, evs, 0
    out = panel.outcomes(str(DATA))
    res, evs, nonbin = {}, set(), 0
    for mid, v in out.items():
        if not (isinstance(v, (list, tuple)) and v):
            continue
        evs.add(mid.rsplit("-", 1)[0])
        if v[0] in (0.0, 1.0):
            res[mid] = float(v[0])
        else:
            nonbin += 1
    return res, evs, nonbin


def rung_rows(frozen, res, settled, which="primary", variant_filter=None):
    """One row per cell rung at the chosen frame of every SETTLED event. Returns (rows, excluded_no_result)."""
    rows, excl = [], []
    for e in frozen["events"]:
        if e["event"] not in settled:
            continue
        fr = e.get(which)
        if not fr:
            continue
        for c in fr["cell"]:
            pay = res.get(c["id"])
            if pay is None:
                excl.append(c["id"])
                continue
            net = ((1.0 - pay) - c["na"] - c["fee"]) * 100.0
            rows.append({"src": e["src"], "event": e["event"], "day": e["day"], "id": c["id"], "strike": c["strike"],
                         "cls": c["cls"], "rank": c["rank"], "mid": c["mid"], "na": c["na"], "fee": c["fee"],
                         "edge": c["edge"], "mult": c["mult"], "ybs": c["ybs"], "pay": pay,
                         "hit": 1 if pay == 1.0 else 0, "net": net})
    return rows, excl


def stats_block(rows):
    """n rungs, hits, mean net per rung, day-level stats of these rows."""
    ds = day_series(rows)
    v = [x for _d, x in ds]
    h1, h2 = halves(v)
    return {"rungs": len(rows), "events": len({r["event"] for r in rows}), "days": len(v), "hits": sum(r["hit"] for r in rows),
            "mid": mean([r["mid"] for r in rows]), "exp": sum(r["mid"] for r in rows), "net_rung": mean([r["net"] for r in rows]),
            "mean": mean(v), "t": tstat(v), "lost": sum(1 for x in v if x < 0), "worst": min(v) if v else None,
            "h1": h1, "h2": h2, "days_list": ds}


def line_block(label, s):
    hr = None if not s["rungs"] else s["hits"] / s["rungs"]
    wu = wilson_upper(s["hits"], s["rungs"])
    return (f"{label:<26}| rungs {s['rungs']:>3} | events {s['events']:>3} | days {s['days']:>3} | mid {f2(None if s['mid'] is None else s['mid'] * 100, '{:.1f}')}c"
            f" | YES hits {s['hits']:>2} (rate {f2(hr, '{:.3f}')}, expected {f2(s['exp'], '{:.2f}')}, Wilson95 upper {f2(wu, '{:.3f}')})"
            f" | net/rung {f2(s['net_rung'])}c | net/bet {f2(s['mean'])}c t {f2(s['t'], '{:.2f}')} | lost days {s['lost']}"
            f" | worst {f2(s['worst'], '{:+.1f}')}c | halves {f2(s['h1'])}c / {f2(s['h2'])}c")


# ------------------------------------------------------------------------------------------------ sizing
def size_event(rungs, cap, depth, cash=None):
    """The bot's own sizing for one event's TAKEN rungs (l.90-107). `depth` is the displayed size per side (None = no
    depth limit, 'real' = each rung's recorded ybs). Returns a list of fills [(rung, qty)]."""
    k = len(rungs)
    if k == 0:
        return []
    share = cap / k
    out = []
    for r in sorted(rungs, key=lambda x: x["rank"]):
        cost = r["na"] + r["fee"]
        budget = min(share, ALLOC if cash is None else cash, R.MAX_MARKET_LOSS_FRAC * POD_CAPITAL)
        q = int(math.floor(budget / cost))
        if depth is not None:
            d = r["ybs"] if depth == "real" else float(depth)
            q = min(q, int(math.floor(d * FILL_FRAC)))
        if q >= 1:
            out.append((r, q))
    return out


def dollars(fills):
    cost = pnl = 0.0
    for r, q in fills:
        f = fee_order(r["mult"], r["na"], q)
        cost += q * r["na"] + f
        pnl += q * ((1.0 - r["pay"]) - r["na"]) - f
    return cost, pnl


def event_dollars(taken_rows, cap, depth, which_src=None):
    """{event: (day, src, fills, cost, pnl, rung ids that hit)} over events with a taken list."""
    by = {}
    for r in taken_rows:
        by.setdefault(r["event"], []).append(r)
    out = {}
    for e, rs in sorted(by.items(), key=lambda kv: kv[1][0]["day"]):
        if which_src and rs[0]["src"] != which_src:
            continue
        fills = size_event(rs, cap, depth)
        cost, pnl = dollars(fills)
        out[e] = {"day": rs[0]["day"], "src": rs[0]["src"], "fills": fills, "cost": cost, "pnl": pnl,
                  "lost": [(r["strike"], q) for r, q in fills if r["hit"]]}
    return out


# ------------------------------------------------------------------------------------------------ main
def main():
    frozen, sha = load()
    res, settled_ev, nonbin = outcomes_for(frozen)
    P = frozen["params"]
    print("P3-03 shoulder internals, stage 2 (score)" + ("  *** SELFTEST ON SYNTHETIC OUTCOMES: NOT RESULTS ***" if SELFTEST else ""))
    print(f"frozen lists: {FROZEN.name} sha256 {sha}  (written by the select stage from quotes only)")
    print(f"prereg: {STEM}.prereg.txt sha256 {hashlib.sha256((HERE / (STEM + '.prereg.txt')).read_bytes()).hexdigest()}")
    print("params replayed: " + json.dumps(P))
    print(f"H = Kalshi history candles: yb/ya are the CLOSING bid/ask of the hour (one quote an hour), sizes unknown; displayed depth ASSUMED = {frozen['hist_depth_assumed']:g} per side.")
    print("R = engine recorded frames with real displayed size. Net = cents per contract, taker fee per contract on a 100 lot, held to settlement.")
    print(f"outcomes read: {len(res)} binary market results ({nonbin} non-binary ignored); looks taken in this file: 4 (A, B, C, D)")

    events = frozen["events"]
    sample = [e for e in events if e["event"] in settled_ev and e["status"] != "no_window_frame"]
    unsettled = [e for e in events if e["event"] not in settled_ev]
    nowin = [e for e in events if e["status"] == "no_window_frame"]
    print(f"events in the frozen file {len(events)}; settled with a window frame (the sample): {len(sample)} "
          f"(H {sum(1 for e in sample if e['src'] == 'H')}, R {sum(1 for e in sample if e['src'] == 'R')}); no result yet: "
          f"{[e['day'] for e in unsettled]}; no frame in the window: {[(e['src'], e['day']) for e in nowin]}")
    days_all = sorted({e["day"] for e in sample})
    print(f"close days in the sample: {len(days_all)} ({days_all[0]} to {days_all[-1]}); KXNATGASD lists one event a close day, so event = day")
    present = set(days_all)
    t0 = calendar.timegm(time.strptime(days_all[0], "%Y-%m-%d"))
    miss = []
    cur = t0
    while cur <= calendar.timegm(time.strptime(days_all[-1], "%Y-%m-%d")):
        d = time.strftime("%Y-%m-%d", time.gmtime(cur))
        wd = time.strptime(d, "%Y-%m-%d").tm_wday
        if wd <= 3 and d not in present:
            miss.append(d)
        cur += 86400
    print(f"Mon-Thu calendar days between the first and last close with no KXNATGASD event in the sample (holidays, unlisted, or no quote in the window): {len(miss)}: {miss}")
    print(f"Friday/weekend closes: {sum(1 for e in sample if time.strptime(e['day'], '%Y-%m-%d').tm_wday >= 4)} in the sample")

    prim, excl = rung_rows(frozen, res, settled_ev, "primary")
    print(f"cell rungs scored at the primary frames: {len(prim)}; rungs of settled events with no binary result (excluded): {len(excl)} {excl}")
    taken = [r for r in prim if r["cls"] == "TAKEN"]

    # ======================================================================================= LOOK 1 (A)
    print("\n" + "=" * 110)
    print("LOOK 1 (A). What the live entry filter takes, per event, and what those rungs realised (primary = LAST eligible frame in the window)")
    print("=" * 110)
    print("day        src  k  rungs: strike  YESmid  NOask  fee/ct   edge  shown | YES hit?  net c/ct   || event net c/ct")
    by_ev = {}
    for r in taken:
        by_ev.setdefault(r["event"], []).append(r)
    ev_rows = []
    for e in sample:
        rs = sorted(by_ev.get(e["event"], []), key=lambda x: x["rank"])
        if not rs:
            print(f"{e['day']}  {e['src']}   0  (nothing taken: {e['status']})")
            continue
        for i, r in enumerate(rs):
            tail = f"  || {mean([x['net'] for x in rs]):+.2f}" if i == 0 else ""
            print(f"{e['day']}  {e['src']}   {len(rs)}  T{r['strike']:.3f}  {r['mid'] * 100:5.1f}c  {r['na']:.2f}  {r['fee']:.4f}  {r['edge']:+.3f}  {r['ybs']:>5g} | {'YES' if r['hit'] else 'no '}       {r['net']:+7.2f}{tail}")
    print()
    for label, sel in (("H (history, depth assumed)", lambda r: r["src"] == "H"), ("R (recorded)", lambda r: r["src"] == "R"), ("H + R pooled (labelled pool)", lambda r: True)):
        rs = [r for r in taken if sel(r)]
        s = stats_block(rs)
        nd = len({e["day"] for e in sample if sel({"src": e["src"]})})
        print(line_block(label, s) + f" | sample close days {nd}, days with a take {s['days']}")
    pooled = stats_block(taken)
    kdist = {}
    for e_, rs_ in by_ev.items():
        kdist[len(rs_)] = kdist.get(len(rs_), 0) + 1
    print("\nevents by number of rungs taken (k: events): " + ", ".join(f"{k}: {v}" for k, v in sorted(kdist.items())) + f"; rungs taken per event with a take: mean {len(taken) / len(by_ev):.2f}")
    print("\nLosing events (taken list at the primary frame), with rung and result:")
    any_loss = False
    for d, v in pooled["days_list"]:
        if v < 0:
            any_loss = True
            rs = [r for r in taken if r["day"] == d]
            print(f"  {d} [{rs[0]['src']}] event net {v:+.2f}c  rungs: " + "; ".join(
                f"T{r['strike']:.3f} mid {r['mid'] * 100:.1f}c NOask {r['na']:.2f} {'YES HIT' if r['hit'] else 'ok'} {r['net']:+.2f}c" for r in sorted(rs, key=lambda x: x['rank'])))
    if not any_loss:
        print("  none")
    print(f"YES hits among the taken rungs: {pooled['hits']} of {pooled['rungs']}; the rungs' own mean YES mid {f2(pooled['mid'] * 100, '{:.2f}')}c; "
          f"the bot's assumed P(YES) = 0.55 x mid, i.e. {f2(0.55 * pooled['mid'] * 100, '{:.2f}')}c on average; expected hits at the mid {pooled['exp']:.2f}, at 0.55 x mid {0.55 * pooled['exp']:.2f}")
    print("\nVariant inside LOOK 1: R events at the FIRST eligible frame (the live bot's first tick in the window), labelled, never pooled")
    firsts, fx = rung_rows(frozen, res, settled_ev, "first")
    ft = [r for r in firsts if r["cls"] == "TAKEN"]
    for d in sorted({r["day"] for r in ft}):
        rs = sorted([r for r in ft if r["day"] == d], key=lambda x: x["rank"])
        print(f"  {d} first-tick: " + "; ".join(f"T{r['strike']:.3f} mid {r['mid'] * 100:.1f}c NOask {r['na']:.2f} {'YES HIT' if r['hit'] else 'ok'} {r['net']:+.2f}c" for r in rs)
              + f"  => event net {mean([r['net'] for r in rs]):+.2f}c")
    if ft:
        s = stats_block(ft)
        print("  " + line_block("R first-tick variant", s))

    # ======================================================================================= LOOK 2 (B)
    print("\n" + "=" * 110)
    print("LOOK 2 (B). Rungs the filter takes against the cell's rungs it rejects (cell = 10-25c YES mid, spread <= 5c, at the primary frame)")
    print("=" * 110)
    print("classes: TAKEN; REJ_EDGE (edge < 0.04, the comparison group); REJ_PX (edge ok, NO ask > 0.92); REJ_MAXR (edge ok, ranked 4th+). One bet = one event; one day = one close day.")
    print("source counts of rungs (H / R):", {c: (sum(1 for r in prim if r['cls'] == c and r['src'] == 'H'), sum(1 for r in prim if r['cls'] == c and r['src'] == 'R')) for c in CLASSES})
    table = {}
    for b in BNAMES + ["ALL"]:
        print(f"\n--- mid bucket {b}{'' if b == 'ALL' else 'c'} ---")
        for c in CLASSES + ("CELL",):
            rs = [r for r in prim if (c == "CELL" or r["cls"] == c) and (b == "ALL" or bucket_of(r["mid"]) == b)]
            s = stats_block(rs)
            table[(b, c)] = s
            print(line_block(c, s))
        a, bb = table[(b, "TAKEN")], table[(b, "REJ_EDGE")]
        va = [x for _d, x in a["days_list"]]
        vb = [x for _d, x in bb["days_list"]]
        w = welch(va, vb)
        diff = None if (a["mean"] is None or bb["mean"] is None) else a["mean"] - bb["mean"]
        print(f"TAKEN minus REJ_EDGE (net per bet, day level): {f2(diff)}c, Welch t {f2(w, '{:.2f}')} (days {a['days']} vs {bb['days']})")
    # halves of the difference, overall
    a, bb = table[("ALL", "TAKEN")], table[("ALL", "REJ_EDGE")]
    union = sorted({d for d, _ in a["days_list"]} | {d for d, _ in bb["days_list"]})
    k = len(union) // 2
    half_sets = (set(union[:k]), set(union[k:]))
    da, db = dict(a["days_list"]), dict(bb["days_list"])
    hd = []
    for hs in half_sets:
        ma = mean([da[d] for d in hs if d in da])
        mb = mean([db[d] for d in hs if d in db])
        hd.append(None if ma is None or mb is None else ma - mb)
    print(f"\nHalves of the union of days with either class ({len(union)} days; first {k}, last {len(union) - k}): TAKEN minus REJ_EDGE {f2(hd[0])}c / {f2(hd[1])}c")
    va = [x for _d, x in a["days_list"]]
    vb = [x for _d, x in bb["days_list"]]
    w = welch(va, vb)
    diff = a["mean"] - bb["mean"] if a["mean"] is not None and bb["mean"] is not None else None
    ok_n = a["days"] >= MIN_DAYS_READ and bb["days"] >= MIN_DAYS_READ
    ok_t = w is not None and abs(w) >= T_BAR
    ok_h = all(x is not None for x in hd) and diff is not None and all((x > 0) == (diff > 0) and x != 0 for x in hd)
    if ok_n and ok_t and ok_h and diff > 0:
        reading = "BETTER"
    elif ok_n and ok_t and ok_h and diff < 0:
        reading = "WORSE"
    else:
        reading = "unreadable at this n"
    print(f"Reading rule (prereg): both classes >= {MIN_DAYS_READ} days [{a['days']}, {bb['days']}: {ok_n}], Welch |t| >= {T_BAR} [{f2(w, '{:.2f}')}: {ok_t}], same sign in both halves [{ok_h}]")
    print(f"VERDICT (B): {reading}. TAKEN {f2(a['mean'])}c a bet over {a['days']} close days with {a['hits']} YES hit(s) in {a['rungs']} rungs; REJ_EDGE {f2(bb['mean'])}c over {bb['days']} close days with {bb['hits']} YES hit(s) in {bb['rungs']} rungs.")

    # selection counts under other edge_min (no outcome used)
    print("\nSelection counts only (no outcome used): the frozen cell rungs re-filtered at other edge_min values, same top-3 and px_cap rules, at the same primary frames")
    for em in (0.03, 0.04, 0.05, 0.06, 0.08, 0.10):
        nr = ne = 0
        for e in sample:
            pf = e.get("primary")
            if not pf:
                continue
            ps = sorted([c for c in pf["cell"] if c["edge"] >= em and c["na"] <= P["px_cap"]], key=lambda c: -c["edge"])[:int(P["max_rungs"])]
            nr += len(ps)
            ne += 1 if ps else 0
        print(f"  edge_min {em:.2f}: {nr} rungs on {ne} of {len(sample)} close days")
    # power
    print("\nn needed (close days per arm) to tell a difference of D cents a bet between two classes, two-sided 5%, 80% power, sd = the measured day-level sd of the TAKEN bets:")
    sdv = statistics.stdev(va) if len(va) >= 2 else None
    sdb = statistics.stdev(vb) if len(vb) >= 2 else None
    print(f"  measured day-level sd: TAKEN {f2(sdv, '{:.2f}')}c ({len(va)} days), REJ_EDGE {f2(sdb, '{:.2f}')}c ({len(vb)} days)")
    if sdv is not None and sdb is not None:
        sp = math.sqrt((sdv ** 2 + sdb ** 2) / 2)
        for D in (1.0, 2.0, 5.0, 10.0):
            n = 2 * ((1.96 + 0.8416) * sp / D) ** 2
            print(f"  D = {D:>4.1f}c: n = {math.ceil(n)} close days per arm (pooled sd {sp:.2f}c)")
        print(f"  measured difference {f2(diff)}c -> n per arm {('inf' if not diff else math.ceil(2 * ((1.96 + 0.8416) * sp / abs(diff)) ** 2))}")
    ts_ = [r for r in prim if r["cls"] == "TAKEN"]
    if ts_:
        pstar = mean([1.0 - r["na"] - r["fee"] for r in ts_])
        p1 = sum(r["hit"] for r in ts_) / len(ts_)
        denom = (pstar - p1)
        n1 = ((1.645 * math.sqrt(pstar * (1 - pstar)) + 0.8416 * math.sqrt(p1 * (1 - p1))) / denom) ** 2 if denom > 0 else None
        print(f"  TAKEN hit rate {p1:.4f} ({sum(r['hit'] for r in ts_)} of {len(ts_)}) against the break-even YES rate of the rungs taken {pstar:.4f} (1 - NO ask - fee): "
              f"independent bets to tell them apart at one-sided 5%, 80% power: {('n/a' if n1 is None else math.ceil(n1))}")
        print(f"  rule of three on the TAKEN hit rate: if the next m rungs hit 0 times the 95% upper bound is 3/m; to bring 3/m below the break-even {pstar:.4f} needs m >= {math.ceil(3 / pstar)} rungs with 0 hits")

    # ======================================================================================= LOOK 3 (C)
    print("\n" + "=" * 110)
    print("LOOK 3 (C). Dollars under the live caps (event cap $150 split over the rungs taken; qty = min(floor(budget/cost), floor(depth x 0.5)); fee per order rounded up to the cent)")
    print("=" * 110)
    print(f"sample close days {len(days_all)} (H {sum(1 for e in sample if e['src'] == 'H')}, R {sum(1 for e in sample if e['src'] == 'R')}); events where the filter takes >= 1 rung: {len(by_ev)}")
    nd_h = sum(1 for e in sample if e["src"] == "H")
    nd_r = sum(1 for e in sample if e["src"] == "R")
    summary = {}
    for depth in DEPTHS + ("real",):
        ed = event_dollars(taken, EVENT_CAP, depth)
        if depth == "real":
            ed = {e: v for e, v in ed.items() if v["src"] == "R"}
            lab = "real displayed size (R events only)"
        else:
            lab = f"displayed {depth} per side (qty cap {int(math.floor(depth * FILL_FRAC))} a rung)"
        wf = {e: v for e, v in ed.items() if v["fills"]}
        pn = [v["pnl"] for v in wf.values()]
        cs = [v["cost"] for v in wf.values()]
        print(f"\n-- {lab} --")
        print(f"  events with fills {len(wf)} of {len(ed)} with a taken list; cost per event with fills: mean ${f2(mean(cs), '{:.2f}')} (cap 150: {f2(None if not cs else mean(cs) / EVENT_CAP * 100, '{:.1f}')}% used)")
        if pn:
            worst_e = min(wf.items(), key=lambda kv: kv[1]["pnl"])
            best_e = max(wf.items(), key=lambda kv: kv[1]["pnl"])
            print(f"  $ per event with fills: mean {mean(pn):+.2f}, worst {worst_e[1]['pnl']:+.2f} ({worst_e[1]['day']} {worst_e[1]['src']}; rungs " +
                  ", ".join(f"T{r['strike']:.3f} x{q}{' YES HIT' if r['hit'] else ''}" for r, q in worst_e[1]["fills"]) + f"), best {best_e[1]['pnl']:+.2f} ({best_e[1]['day']})")
        for lab2, sel, nd in ((("R", "R", nd_r),) if depth == "real" else (("H", "H", nd_h), ("R", "R", nd_r), ("H+R", None, nd_h + nd_r))):
            vv = [v for v in wf.values() if sel is None or v["src"] == sel]
            tot = sum(v["pnl"] for v in vv)
            print(f"  total {lab2:<3}: ${tot:+9.2f} over {nd:>3} close days ({len(vv)} with fills) = ${f2(tot / nd if nd else None, '{:+.3f}')} a close day; "
                  f"{tot / POD_CAPITAL * 100:+.4f}% of ${POD_CAPITAL:,.0f} desk capital; {tot / ALLOC * 100:+.2f}% of ${ALLOC:,.0f} allocation ({tot / ALLOC_AUDIT * 100:+.2f}% of the audit's ${ALLOC_AUDIT:,.0f})")
        summary[depth] = (wf, ed)
        losers = [v for v in wf.values() if v["pnl"] < 0]
        print(f"  losing events: {len(losers)}" + "".join(f"\n    {v['day']} [{v['src']}] ${v['pnl']:+.2f}: " + ", ".join(f"T{r['strike']:.3f} x{q} @ {r['na']:.2f}{' YES HIT' if r['hit'] else ''}" for r, q in v["fills"]) for v in losers))

    # ======================================================================================= LOOK 4 (D)
    print("\n" + "=" * 110)
    print("LOOK 4 (D). The event cap needed for the cell to contribute 1% of desk capital over 20 close days, and the locked limits")
    print("=" * 110)
    inf = event_dollars(taken, EVENT_CAP, None)
    inf = {e: v for e, v in inf.items() if v["fills"]}
    tot_cost = sum(v["cost"] for v in inf.values())
    tot_pnl = sum(v["pnl"] for v in inf.values())
    r_rate = tot_pnl / tot_cost if tot_cost else None
    f_take = len(inf) / len(days_all)
    target = TARGET_PCT * POD_CAPITAL
    print(f"target ${target:,.0f} = {TARGET_PCT * 100:g}% of ${POD_CAPITAL:,.0f} over {TARGET_DAYS} close days = ${target / TARGET_DAYS:,.2f} a close day")
    print(f"TAKEN set, no depth limit, cap $150: sum net ${tot_pnl:+.2f} on sum cost ${tot_cost:.2f} over {len(inf)} events => r = {f2(r_rate, '{:+.5f}')} of cost; f = {len(inf)} / {len(days_all)} close days = {f_take:.4f}")
    for v in sorted((v for v in inf.values() if v["pnl"] < 0), key=lambda v: v["day"]):
        print(f"  losing event at cap $150, no depth limit: {v['day']} [{v['src']}] ${v['pnl']:+.2f} on cost ${v['cost']:.2f}: " + ", ".join(f"T{r['strike']:.3f} x{q} @ {r['na']:.2f}" for r, q in v["fills"]))
    print(f"  at cap $150, no depth limit: mean $ per event with fills {mean([v['pnl'] for v in inf.values()]):+.2f}, best {max(v['pnl'] for v in inf.values()):+.2f}, worst {min(v['pnl'] for v in inf.values()):+.2f}; total {tot_pnl:+.2f} = {tot_pnl / POD_CAPITAL * 100:+.3f}% of ${POD_CAPITAL:,.0f} and {tot_pnl / ALLOC * 100:+.1f}% of ${ALLOC:,.0f} over {len(days_all)} close days")
    cstar = cstar2 = None
    if r_rate and r_rate > 0:
        cstar = target / (TARGET_DAYS * f_take * r_rate)
        cstar2 = target / (TARGET_DAYS * f_take * (r_rate / 2))
        print(f"C* = {target:,.0f} / ({TARGET_DAYS} x f x r) = ${cstar:,.0f} an event; at half the measured net (r/2) C* = ${cstar2:,.0f}")
    else:
        print("r <= 0: no event cap reaches the target at the measured net")
    allr = [r for r in prim]
    rc_num = sum(r["net"] for r in allr)
    rc_den = sum((r["na"] + r["fee"]) * 100.0 for r in allr)
    rc = rc_num / rc_den if rc_den else None
    fc = len({r["day"] for r in allr}) / len(days_all)
    print(f"whole CELL (every 10-25c rung, spread <= 5c, one contract each, at the primary frame): sum net {rc_num:+.2f}c on sum cost {rc_den:.1f}c => r_cell = {f2(rc, '{:+.5f}')}; f_cell = {len({r['day'] for r in allr})} / {len(days_all)} = {fc:.4f}")
    if rc and rc > 0:
        print(f"  C*_cell = ${target / (TARGET_DAYS * fc * rc):,.0f} an event (r_cell/2: ${target / (TARGET_DAYS * fc * rc / 2):,.0f})")
    # limits
    m = re.search(r"room ([0-9.]+)", STATUS.read_text())
    room_live = float(m.group(1))
    room_green = R.POD_RED * POD_CAPITAL
    lim_mkt = R.MAX_MARKET_LOSS_FRAC * POD_CAPITAL
    lim_subj_green = min(R.MAX_SUBJECT_LOSS_FRAC * POD_CAPITAL, R.SUBJECT_ROOM_FRAC * room_green)
    lim_subj_live = min(R.MAX_SUBJECT_LOSS_FRAC * POD_CAPITAL, R.SUBJECT_ROOM_FRAC * room_live)
    lim_fund = R.FUND_SUBJECT_LOSS_FRAC * 1_000_000.0
    print(f"\nlocked limits (fund/risk.py, read only): MAX_MARKET_LOSS_FRAC {R.MAX_MARKET_LOSS_FRAC} -> ${lim_mkt:,.2f} a market; MAX_SUBJECT_LOSS_FRAC {R.MAX_SUBJECT_LOSS_FRAC} -> ${R.MAX_SUBJECT_LOSS_FRAC * POD_CAPITAL:,.2f}; "
          f"SUBJECT_ROOM_FRAC {R.SUBJECT_ROOM_FRAC} x room; FUND_SUBJECT_LOSS_FRAC {R.FUND_SUBJECT_LOSS_FRAC} -> ${lim_fund:,.2f} of AUM per subject across pods")
    print(f"room: green with no drawdown = POD_RED {R.POD_RED} x ${POD_CAPITAL:,.0f} = ${room_green:,.2f} -> subject limit ${lim_subj_green:,.2f}; live room from the saved status.py line = ${room_live:,.2f} -> subject limit ${lim_subj_live:,.2f}")
    print(f"  saved line: {STATUS.read_text().strip()}")
    print("nested NO legs on one close are ONE subject (fund/subjects.py: U:NG@close); their worst loss is the whole cost, so event cost + fees must fit the subject limit, each rung the market limit; the bot's cash (allocation) bounds the budget too.")
    cmax = min(lim_subj_live, 3 * lim_mkt, ALLOC)
    print(f"largest event cost the limits allow: min(subject {lim_subj_live:,.2f} live / {lim_subj_green:,.2f} green, 3 x market {3 * lim_mkt:,.2f}, cash {ALLOC:,.2f}) = ${cmax:,.2f} (before fees)")
    # the bot ladder (fund/risk.py BOT_HALVE / BOT_RETIRE) against one full loss at each cap. Added after the first
    # reading of this file: arithmetic on constants and on the events already scored, no new outcome quantity.
    halve_usd, retire_usd = R.BOT_HALVE * ALLOC, R.BOT_RETIRE * ALLOC
    print(f"\nbot ladder (fund/risk.py): BOT_HALVE {R.BOT_HALVE} x ${ALLOC:,.0f} allocation = ${halve_usd:,.2f} (allocation halved, entries frozen 24 h); BOT_RETIRE {R.BOT_RETIRE} x ${ALLOC:,.0f} = ${retire_usd:,.2f} (retired)")
    for cap_x in [150.0] + ([float(math.ceil(cstar / 50.0) * 50)] if cstar else []) + [float(math.floor(lim_subj_live))]:
        evx = {e: v for e, v in event_dollars(taken, cap_x, None).items() if v["fills"]}
        worst = min(evx.values(), key=lambda v: v["pnl"])
        full = max(v["cost"] for v in evx.values())
        print(f"  cap ${cap_x:>7,.0f} (no depth limit): worst scored event ${worst['pnl']:+.2f} ({worst['day']}); a full loss of the largest event cost ${full:,.2f} = {full / POD_CAPITAL * 100:.3f}% of ${POD_CAPITAL:,.0f} desk capital, "
              f"{full / ALLOC * 100:.1f}% of ${ALLOC:,.0f}: {'above' if full > retire_usd else ('above the halve line' if full > halve_usd else 'below')} the retire line" + (" and above the halve line" if full > retire_usd else ""))
    # displayed-size ceilings of cost per event
    print("\ncost the displayed size allows per event (sum over the taken rungs of floor(0.5 x depth) x (NO ask + fee)), events with a taken list:")
    sz = {}
    for label, depth in (("depth 20 assumed", 20), ("depth 100", 100), ("real displayed (R)", "real")):
        vals = []
        for e, rs in by_ev.items():
            if depth == "real" and rs[0]["src"] != "R":
                continue
            c = 0.0
            for r in rs:
                d = r["ybs"] if depth == "real" else float(depth)
                c += int(math.floor(d * FILL_FRAC)) * (r["na"] + r["fee"])
            vals.append(c)
        sz[label] = vals
        print(f"  {label:<20}: n {len(vals)}, mean ${f2(mean(vals), '{:.2f}')}, min ${f2(min(vals) if vals else None, '{:.2f}')}, max ${f2(max(vals) if vals else None, '{:.2f}')}")
    # resize at caps
    print("\nWhat the sample would have earned at other event caps (the bot's own sizing, depth as stated; per-rung budget capped by the $500 market limit and the cash):")
    caps = [150.0]
    if cstar:
        caps.append(float(math.ceil(cstar / 50.0) * 50))
    caps.append(math.floor(lim_subj_live))
    for cap in caps:
        for depth in (20, 100, "real", None):
            ed = event_dollars(taken, cap, depth)
            if depth == "real":
                ed = {e: v for e, v in ed.items() if v["src"] == "R"}
            wf = {e: v for e, v in ed.items() if v["fills"]}
            tot = sum(v["pnl"] for v in wf.values())
            nd = nd_r if depth == "real" else len(days_all)
            per20 = tot / nd * TARGET_DAYS if nd else None
            costs = [v["cost"] for v in wf.values()]
            dl = "no depth limit" if depth is None else (f"real depth (R only)" if depth == "real" else f"depth {depth}")
            print(f"  cap ${cap:>7,.0f} | {dl:<18}| events with fills {len(wf):>3} | mean cost/event ${f2(mean(costs), '{:.2f}')} | total ${tot:+10.2f} over {nd} days | per 20 close days ${f2(per20, '{:+.2f}')} = {f2(None if per20 is None else per20 / POD_CAPITAL * 100, '{:+.4f}')}% of capital")
    if cstar:
        print(f"\nC* ${cstar:,.0f} against the largest cost the limits allow ${cmax:,.2f}: {'within' if cstar <= cmax else 'OUTSIDE'} the limits; against the displayed-size ceilings above "
              f"(depth 20 mean ${f2(mean(sz['depth 20 assumed']), '{:.2f}')}, depth 100 mean ${f2(mean(sz['depth 100']), '{:.2f}')}, real mean ${f2(mean(sz['real displayed (R)']), '{:.2f}')}): "
              f"{'within' if cstar <= (mean(sz['real displayed (R)']) or 0) else 'OUTSIDE'} the real displayed size")

    print("\nlooks taken: 4 (A, B, C, D) plus the labelled first-tick variant inside A and the selection-count / n-needed tables (no outcome used / arithmetic on A and B)")


if __name__ == "__main__":
    main()
