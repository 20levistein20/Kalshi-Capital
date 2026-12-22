#!/usr/bin/env python3
"""PRE-REGISTERED forecast for P7-01's open YES copper rungs (written 2026-12-22 ~18:00Z, before the D22 close at 22:00Z
and the weekly close at 12-24 18:45Z).  READ-ONLY on data/; no network; no orders.  Writes only the frozen JSON next to the
note (research/notes/p7-p701-preregistered-2026-12-22.frozen.json) unless --no-write / --check.

    python3 research/notes/code/p7_p701_prereg.py            # print tables, write the frozen JSON
    python3 research/notes/code/p7_p701_prereg.py --check    # recompute and compare with the frozen JSON (exit 1 on a diff)

What it does (all declared before any outcome exists):
 1. open lots = buys minus sells minus settles per ticker in data/fills/*.jsonl for bot P7-01 (cross-checked with data/accounts/P7-01.json)
 2. ONE pinned snapshot (data/snaps/2026-12-22/1746.json.gz, tick 17:46:40Z, sha256 recorded): copper perp ref and the rung quotes
 3. time to close = (close - tick) hours minus closed_hours() of the strategy (weekend closure Fri 22:00 - Sun 23:00 UTC), floor 0.05 h,
    divided by YEAR_S exactly like strategies/p7_industrial/p7_copper_ladder_fair.py rung_fairs()
 4. P(YES) = engine.sdk.prob_above(ref + offset, K + 0.005, t, vol): driftless lognormal.  The rule text (Kalshi get_market
    rules_secondary, fetched 2026-12-22T17:51Z) is "above K" with "settlement value is rounded to the nearest 2 decimal places", so
    YES <=> round(S,2) > K <=> S >= K + 0.005.  That term is applied in all 10 cells (it is rule text, not a grid axis).
    GRID: vol in VOLS x centre offset in OFFSETS (dollars).  Two unranked REFERENCE rows drop the rounding term.
 5. position distribution: D22 (S1, 22:00Z today) and the weekly (S2, 12-24 18:45Z) are two closes of one Brownian path
    (S2 | S1 lognormal over the remaining trading time), each event's rungs are perfectly correlated through its one close.
    Joint pmf over (rungs YES in D22, rungs YES in W) by quadrature on a 0.001 grid of S1, then P&L = sum q*(1{YES}-avg) - fees paid.
"""
import argparse, datetime as dt, glob, gzip, hashlib, json, math, pathlib, sys
from statistics import NormalDist

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.sdk import prob_above, YEAR_S                                             # noqa: E402
from strategies.p7_industrial.p7_copper_ladder_fair import CopperLadderFair           # noqa: E402

BOT = "P7-01"
SNAP = "data/snaps/2026-12-22/1746.json.gz"            # PINNED: the newest tick when this was written (17:46:40Z)
PERP = "KXCOPPERPERP"
VOLS = [0.18, 0.22, 0.26, 0.295, 0.33]
OFFSETS = [0.0, -0.005]                                  # dollars (0.0c, -0.5c)
HALF_TICK = 0.005
FROZEN = ROOT / "research/notes/p7-p701-preregistered-2026-12-22.frozen.json"
EVENTS = {"D22": "KXCOPPERD-26DEC2217", "W": "KXCOPPERW-26DEC2413"}
N = NormalDist()


def closed_hours(t0, t1):
    return CopperLadderFair.closed_hours(None, t0, t1)   # the strategy's own function (does not use self)


def t_eff_years(now, close):
    t_h = (close - now) / 3600.0
    return max(t_h - closed_hours(now, close), 0.05) * 3600.0 / YEAR_S


def snap_utc(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def cell_id(v, o, rounded=True):
    return f"v{v:g}|o{o * 100:+.1f}c|{'round' if rounded else 'cont'}"


# ------------------------------------------------------------------------------------------------ 1. lots
def open_lots():
    net = {}
    for f in sorted(glob.glob(str(ROOT / "data/fills/*.jsonl"))):
        for line in open(f):
            d = json.loads(line)
            if d.get("bot") != BOT:
                continue
            e = net.setdefault(d["inst"], {"buy_q": 0.0, "buy_cost": 0.0, "fee": 0.0, "out_q": 0.0})
            if d["side"] == "buy":
                e["buy_q"] += d["qty"]; e["buy_cost"] += d["qty"] * d["px"]; e["fee"] += d["fee"]
            else:                                         # sell or settle both remove quantity
                e["out_q"] += d["qty"]
    lots = []
    for inst, e in sorted(net.items()):
        q = e["buy_q"] - e["out_q"]
        if q > 1e-9:
            lots.append({"inst": inst, "ticker": inst.split(":")[1], "side": inst.split(":")[2], "qty": q,
                         "avg": round(e["buy_cost"] / e["buy_q"], 6), "fee": round(e["fee"], 2)})
    acct = json.load(open(ROOT / "data/accounts/P7-01.json"))["pos"]
    for l in lots:                                         # cross-check against the engine's account file
        a = acct.get(l["inst"])
        assert a and abs(a["q"] - l["qty"]) < 1e-9 and abs(a["avg"] - l["avg"]) < 1e-6 and abs(a["fee"] - l["fee"]) < 1e-9, l
    assert set(acct) == {l["inst"] for l in lots}, "account has positions the fills do not"
    return lots


# ------------------------------------------------------------------------------------------------ 2. snapshot
def load_snap():
    raw = (ROOT / SNAP).read_bytes()
    s = json.loads(gzip.decompress(raw))
    q = s["perps"]["P:" + PERP]
    assert q["open"], "copper perp closed in the pinned snapshot"
    return s, q, {m["id"]: m for m in s["markets"]}, hashlib.sha256(raw).hexdigest()


def p_yes(s0, K, t, vol, rounded=True):
    return prob_above(s0, K + (HALF_TICK if rounded else 0.0), t, vol)


# ------------------------------------------------------------------------------------------------ 5. position
def pnl_table(ev_rungs, fees_paid):
    """pnl[k1][k2] for k1 = # D22 rungs YES (the k lowest strikes, nested), k2 = # W rungs YES."""
    def part(rs, k):
        rs = sorted(rs, key=lambda r: r["K"])
        return sum(r["qty"] * ((1.0 if i < k else 0.0) - r["avg"]) for i, r in enumerate(rs))
    d, w = ev_rungs["D22"], ev_rungs["W"]
    return [[part(d, k1) + part(w, k2) - fees_paid for k2 in range(len(w) + 1)] for k1 in range(len(d) + 1)]


def class_probs(s0, ks, t, vol, rounded):
    """P(exactly k of the rungs YES), k = 0..n, ascending strikes ks (k YES = the k lowest strikes)."""
    pa = [1.0] + [p_yes(s0, K, t, vol, rounded) for K in ks] + [0.0]
    return [pa[k] - pa[k + 1] for k in range(len(ks) + 1)]


def joint(s0, ks1, ks2, t1, t2, vol, rounded):
    dtt = t2 - t1
    off = HALF_TICK if rounded else 0.0
    th1 = [K + off for K in ks1]
    n1, n2 = len(ks1), len(ks2)
    J = [[0.0] * (n2 + 1) for _ in range(n1 + 1)]
    tot = 0.0
    for i in range(4000, 7000):                                     # S1 cells [i/1000, (i+1)/1000)
        a, b = i / 1000.0, (i + 1) / 1000.0
        m = prob_above(s0, a, t1, vol) - prob_above(s0, b, t1, vol)
        if m <= 0:
            continue
        mid = a + 0.0005
        k1 = sum(1 for x in th1 if mid >= x)
        pa = [1.0] + [prob_above(mid, K + off, dtt, vol) for K in ks2] + [0.0]
        for k2 in range(n2 + 1):
            J[k1][k2] += m * (pa[k2] - pa[k2 + 1])
        tot += m
    return J, 1.0 - tot


def dist_stats(pmf):
    pmf = sorted((v, p) for v, p in pmf if p > 1e-12)
    z = sum(p for _, p in pmf)
    pmf = [(v, p / z) for v, p in pmf]
    mean = sum(v * p for v, p in pmf)
    sd = math.sqrt(sum(p * (v - mean) ** 2 for v, p in pmf))
    qs = {}
    for q in (0.05, 0.25, 0.5, 0.75, 0.95):
        c = 0.0
        for v, p in pmf:
            c += p
            if c >= q - 1e-12:
                qs[str(q)] = v
                break
    return {"mean": mean, "sd": sd, "q": qs, "p_neg": sum(p for v, p in pmf if v < 0), "min": pmf[0][0], "max": pmf[-1][0]}


def lognormal_q(s0, t, vol, q):
    sd = vol * math.sqrt(t)
    return s0 * math.exp(-0.5 * sd * sd + sd * N.inv_cdf(q))


def implied_vol(s0, K, t, target):
    lo, hi = 0.01, 3.0
    f = lambda v: p_yes(s0, K, t, v) - target
    if f(lo) * f(hi) > 0:
        return None
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) * f(lo) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def build():
    lots = open_lots()
    snap, q, mk, sha = load_snap()
    tick = snap["ts"]
    ref = q["ref"] / (q.get("cs") or 1.0)
    fees_paid = round(sum(l["fee"] for l in lots), 2)
    ev_rungs = {"D22": [], "W": []}
    for l in lots:
        m = mk["K:" + l["ticker"]]
        ev = "D22" if m["series"] == "KXCOPPERD" else "W"
        assert m["event"] == "K:" + EVENTS[ev] and l["side"] == "Y" and m["strike"]["type"] == "greater"
        ev_rungs[ev].append({"ticker": l["ticker"], "K": float(m["strike"]["floor"]), "qty": l["qty"], "avg": l["avg"], "fee": l["fee"],
                             "close": m["close"], "yb": m["yb"], "ya": m["ya"]})
    for ev in ev_rungs:
        ev_rungs[ev].sort(key=lambda r: r["K"])
    close = {ev: ev_rungs[ev][0]["close"] for ev in ev_rungs}
    assert all(r["close"] == close[ev] for ev in ev_rungs for r in ev_rungs[ev])
    t = {ev: t_eff_years(tick, close[ev]) for ev in close}
    ks = {ev: [r["K"] for r in ev_rungs[ev]] for ev in ev_rungs}
    table = pnl_table(ev_rungs, fees_paid)
    out = {"snapshot": {"file": SNAP, "sha256": sha, "tick_ts": tick, "tick_utc": snap_utc(tick), "perp_ref": ref,
                        "perp_bid": q["bid"], "perp_ask": q["ask"], "perp_mark": q["mark"]},
           "lots": [dict(l) for l in lots], "fees_paid": fees_paid,
           "events": {ev: {"close_ts": close[ev], "close_utc": snap_utc(close[ev]), "hours_calendar": (close[ev] - tick) / 3600.0,
                           "closed_hours": closed_hours(tick, close[ev]), "t_eff_years": t[ev], "t_eff_hours": t[ev] * YEAR_S / 3600.0,
                           "rungs": [dict(r) for r in ev_rungs[ev]], "strikes_asc": ks[ev],
                           "thresholds_asc": [round(K + HALF_TICK, 3) for K in ks[ev]]} for ev in ev_rungs},
           "pnl_table": {"values": table},
           "grid": {"vols": VOLS, "offsets": OFFSETS}, "cells": {}}
    cells = [(v, o, True, "G") for v in VOLS for o in OFFSETS] + [(0.295, 0.0, False, "R"), (0.295, -HALF_TICK, False, "R")]
    for v, o, rnd, kind in cells:
        s0 = ref + o
        c = {"kind": kind, "vol": v, "offset": o, "rounded": rnd, "s0": s0, "p_yes": {}, "ev_rung": {}, "class_prob": {}, "settle_q": {}}
        for ev in ev_rungs:
            for r in ev_rungs[ev]:
                p = p_yes(s0, r["K"], t[ev], v, rnd)
                c["p_yes"][r["ticker"]] = p
                c["ev_rung"][r["ticker"]] = r["qty"] * (p - r["avg"])
            c["class_prob"][ev] = class_probs(s0, ks[ev], t[ev], v, rnd)
            c["settle_q"][ev] = {str(qq): lognormal_q(s0, t[ev], v, qq) for qq in (0.05, 0.25, 0.5, 0.75, 0.95)}
        J, resid = joint(s0, ks["D22"], ks["W"], t["D22"], t["W"], v, rnd)
        c["joint_resid"], c["joint"] = resid, J
        m1 = [sum(row) for row in J]
        m2 = [sum(J[i][j] for i in range(len(J))) for j in range(len(J[0]))]
        c["marg_err"] = max(max(abs(a - b) for a, b in zip(m1, c["class_prob"]["D22"])), max(abs(a - b) for a, b in zip(m2, c["class_prob"]["W"])))
        c["pnl"] = dist_stats([(table[i][j], J[i][j]) for i in range(len(J)) for j in range(len(J[0]))])
        c["ev_gross"] = sum(c["ev_rung"].values())
        c["ev_net"] = c["ev_gross"] - fees_paid
        assert abs(c["pnl"]["mean"] - c["ev_net"]) < 0.01, (v, o, c["pnl"]["mean"], c["ev_net"])
        out["cells"][cell_id(v, o, rnd)] = c
    be = {}
    for o in OFFSETS:
        f = lambda v: sum(r["qty"] * (p_yes(ref + o, r["K"], t[ev], v) - r["avg"]) for ev in ev_rungs for r in ev_rungs[ev]) - fees_paid
        lo, hi = 0.05, 1.5
        be[str(o)] = None
        if f(lo) * f(hi) < 0:
            for _ in range(70):
                mid = (lo + hi) / 2
                if f(mid) * f(lo) > 0:
                    lo = mid
                else:
                    hi = mid
            be[str(o)] = (lo + hi) / 2
    out["breakeven_vol"] = be
    out["implied_vol_diag"] = {r["ticker"]: {"mid": (r["yb"] + r["ya"]) / 2,
                                             "iv_at_offset0": implied_vol(ref, r["K"], t[ev], (r["yb"] + r["ya"]) / 2),
                                             "iv_at_offset-0.5c": implied_vol(ref - 0.005, r["K"], t[ev], (r["yb"] + r["ya"]) / 2)}
                               for ev in ev_rungs for r in ev_rungs[ev]}
    out["power"] = power(out, t, ref)
    return out


def ladder_strikes(ev):
    rules = json.load(open(ROOT / "data/meta/rules.json"))
    pre = "K:" + EVENTS[ev] + "-T"
    return sorted(float(k.split("-T")[1]) for k in rules if k.startswith(pre))


def power(o, t, ref):
    """What the scoring can and cannot tell the cells apart (all cells of the grid, rounded rule)."""
    g = {cid: c for cid, c in o["cells"].items() if c["kind"] == "G"}
    pw = {"min_class_prob": {}, "max_class_gap_nats": {}, "false_alarm_F1": {}, "ladder_step_c": {}}
    for ev in ("D22", "W"):
        cp = [c["class_prob"][ev] for c in g.values()]
        pw["min_class_prob"][ev] = min(min(r) for r in cp)
        pw["max_class_gap_nats"][ev] = max(math.log(max(r[k] for r in cp) / min(r[k] for r in cp)) for k in range(len(cp[0])))
        ks = ladder_strikes(ev)
        pw["ladder_step_c"][ev] = round(100 * (ks[1] - ks[0]), 2)
        th = [K + HALF_TICK for K in ks]
        fa = {}
        for cid, c in g.items():
            pa = [1.0] + [prob_above(c["s0"], x, t[ev], c["vol"]) for x in th] + [0.0]
            br = [pa[i] - pa[i + 1] for i in range(len(pa) - 1)]       # below ladder, each 1-step bracket, above ladder
            fa[cid] = sum(b for b in br if b < 0.05)
        pw["false_alarm_F1"][ev] = fa
    return pw


def klass(e, k, tag):
    th = e["thresholds_asc"]
    if k == 0:
        return f"{tag}={k}: S < {th[0]:.3f}"
    return f"{tag}={k}: S >= {th[k - 1]:.3f}" + (f" and < {th[k]:.3f}" if k < len(th) else "")


def show(o):
    S = o["snapshot"]
    print(f"PRE-REGISTERED FORECAST, P7-01 open YES rungs.  Frozen on snapshot tick {S['tick_utc']} ({SNAP}, sha256 {S['sha256'][:16]}...)")
    print(f"copper perp at that tick: ref {S['perp_ref']:.4f}  bid {S['perp_bid']}  ask {S['perp_ask']}  mark {S['perp_mark']}  (centre used: ref)")
    print("closed_hours() imported from strategies/p7_industrial/p7_copper_ladder_fair.py; rule: YES <=> round(S,2) > K <=> S >= K+0.005 (all 10 cells)")
    print("\n== 1. OPEN LOTS (fills minus settles, cross-checked with data/accounts/P7-01.json)")
    print(f"{'ticker':<30}{'side':>5}{'lots':>7}{'avg':>7}{'fee$':>7}{'cost$':>9}{'bid':>6}{'ask':>6}")
    for ev in ("D22", "W"):
        for r in o["events"][ev]["rungs"]:
            print(f"{r['ticker']:<30}{'YES':>5}{r['qty']:>7.0f}{r['avg']:>7.2f}{r['fee']:>7.2f}{r['qty'] * r['avg']:>9.2f}{r['yb']:>6.2f}{r['ya']:>6.2f}")
    tl = sum(r["qty"] for ev in o["events"] for r in o["events"][ev]["rungs"])
    tc = sum(r["qty"] * r["avg"] for ev in o["events"] for r in o["events"][ev]["rungs"])
    print(f"{'TOTAL (7 rungs)':<30}{'':>5}{tl:>7.0f}{'':>7}{o['fees_paid']:>7.2f}{tc:>9.2f}")
    print("\n== 2. TIME TO CLOSE (closure-aware)")
    for ev, e in o["events"].items():
        print(f"{ev:>4} close {e['close_utc']}  calendar {e['hours_calendar']:.4f} h  closed {e['closed_hours']:.2f} h  t_eff {e['t_eff_hours']:.4f} h = {e['t_eff_years']:.8f} y  thresholds (K+0.005): {e['thresholds_asc']}")
    order = [r["ticker"] for ev in ("D22", "W") for r in o["events"][ev]["rungs"]]
    print("\n== 3. P(YES) PER RUNG PER CELL (rounded rule; last column = quote mid)")
    for off in OFFSETS:
        print(f"-- centre offset {off * 100:+.1f}c (centre {S['perp_ref'] + off:.4f})")
        print(f"{'rung':<30}" + "".join(f"{'vol ' + format(v, 'g'):>10}" for v in VOLS) + f"{'mid':>8}")
        for tk in order:
            print(f"{tk:<30}" + "".join(f"{o['cells'][cell_id(v, off)]['p_yes'][tk]:>10.4f}" for v in VOLS) + f"{o['implied_vol_diag'][tk]['mid']:>8.3f}")
    print("\n== 3b. EV BY RUNG ($ = lots*(P - avg), before the already-paid fees)")
    for off in OFFSETS:
        print(f"-- offset {off * 100:+.1f}c")
        for tk in order:
            print(f"{tk:<30}" + "".join(f"{o['cells'][cell_id(v, off)]['ev_rung'][tk]:>10.2f}" for v in VOLS))
    print(f"\n== 4. HEADLINE: HOLD-TO-SETTLE EV OF THE WHOLE POSITION, NET OF THE ${o['fees_paid']:.2f} BUY FEES ALREADY PAID (EV net $)")
    print(f"{'vol':>7}" + "".join(f"{'off ' + format(off * 100, '+.1f') + 'c':>12}" for off in OFFSETS))
    for v in VOLS:
        print(f"{v:>7g}" + "".join(f"{o['cells'][cell_id(v, off)]['ev_net']:>12.2f}" for off in OFFSETS))
    print("reference rows (NOT ranked, no rounding term, vol 0.295): " + ", ".join(
        f"offset {c['offset'] * 100:+.1f}c: {c['ev_net']:.2f}" for c in o["cells"].values() if c["kind"] == "R"))
    print("EV break-even vol (rounded rule), by offset in $:", {k: (round(v, 4) if v else None) for k, v in o["breakeven_vol"].items()})
    print("\n== 5. POSITION P&L DISTRIBUTION (joint over the two closes; $ net of fees paid)")
    print(f"{'cell':<26}{'mean':>9}{'sd':>8}{'P(<0)':>8}{'p05':>9}{'p25':>9}{'p50':>9}{'p75':>9}{'p95':>9}{'min':>9}{'max':>9}")
    for cid, c in o["cells"].items():
        s = c["pnl"]
        print(f"{cid:<26}{s['mean']:>9.2f}{s['sd']:>8.2f}{s['p_neg']:>8.3f}" + "".join(f"{s['q'][str(q)]:>9.2f}" for q in (0.05, 0.25, 0.5, 0.75, 0.95)) + f"{s['min']:>9.2f}{s['max']:>9.2f}")
    T = o["pnl_table"]["values"]
    e1, e2 = o["events"]["D22"], o["events"]["W"]
    print("\n== 5b. P&L GRID BY SETTLEMENT OUTCOME (rows: D22 rungs YES, lowest strikes first; columns: weekly rungs YES)")
    print("D22: " + "; ".join(klass(e1, k, "k1") for k in range(len(T))))
    print("W:   " + "; ".join(klass(e2, k, "k2") for k in range(len(T[0]))))
    print("        " + "".join(f"{'k2=' + str(j):>10}" for j in range(len(T[0]))))
    for i, row in enumerate(T):
        print(f"k1={i}: " + "".join(f"{x:>10.2f}" for x in row))
    print("\n== 5c. CLASS PROBABILITIES (the score is taken on these): D22 k1=0..3 | W k2=0..4; quadrature residuals")
    for cid, c in o["cells"].items():
        print(f"{cid:<26} D22 " + " ".join(f"{x:.4f}" for x in c["class_prob"]["D22"]) + " | W " + " ".join(f"{x:.4f}" for x in c["class_prob"]["W"]) + f" | resid {c['joint_resid']:.1e} marg_err {c['marg_err']:.1e}")
    print("\n== 5d. SETTLEMENT-PRICE QUANTILES p05 p25 p50 p75 p95 (lognormal at the cell's centre and vol)")
    for cid, c in o["cells"].items():
        if c["kind"] == "G":
            print(f"{cid:<26} S1 " + " ".join(f"{c['settle_q']['D22'][q]:.4f}" for q in ("0.05", "0.25", "0.5", "0.75", "0.95")) +
                  " | S2 " + " ".join(f"{c['settle_q']['W'][q]:.4f}" for q in ("0.05", "0.25", "0.5", "0.75", "0.95")))
    print("\n== 6. DIAGNOSTIC (not a cell): rung-mid implied vol under the rounded rule at offset 0 and -0.5c")
    fm = lambda x: "n/a" if x is None else f"{x:.3f}"
    for tk in order:
        d = o["implied_vol_diag"][tk]
        print(f"{tk:<30} mid {d['mid']:.3f}  iv(0.0c) {fm(d['iv_at_offset0'])}  iv(-0.5c) {fm(d['iv_at_offset-0.5c'])}")


def show_power(o):
    pw = o["power"]
    print("\n== 7. DISCRIMINATING POWER OF THE SCORE (computed from the frozen cells)")
    for ev in ("D22", "W"):
        fa = pw["false_alarm_F1"][ev]
        print(f"{ev}: smallest class probability any cell gives any of the {len(o['events'][ev]['rungs']) + 1} held-rung classes = {pw['min_class_prob'][ev]:.4f} "
              f"(so a 5% falsification can NEVER fire on the held-rung classes); largest ln-likelihood gap between two cells on one class = {pw['max_class_gap_nats'][ev]:.3f} nats")
        print(f"     full ladder step {pw['ladder_step_c'][ev]}c: if the cell were TRUE, P(realised bracket gets < 5% from it) = "
              f"min {min(fa.values()):.3f} / max {max(fa.values()):.3f} over the 10 cells (false-alarm rate of rule F1)")
    print(f"upper bound on the two-event log-score gap between any two cells = {pw['max_class_gap_nats']['D22'] + pw['max_class_gap_nats']['W']:.3f} nats (class partition); tie band in the scorer = ln 2 = 0.693")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-write", action="store_true")
    a = ap.parse_args()
    o = build()
    show(o)
    show_power(o)
    if a.check:
        same = json.loads(json.dumps(o)) == json.load(open(FROZEN))
        print("\nCHECK:", "frozen JSON reproduced exactly" if same else "DIFFERS from the frozen JSON")
        sys.exit(0 if same else 1)
    if not a.no_write:
        json.dump(o, open(FROZEN, "w"), indent=1, sort_keys=True)
        print("\nwrote", FROZEN.relative_to(ROOT))


if __name__ == "__main__":
    main()
