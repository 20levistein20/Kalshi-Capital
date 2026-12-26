"""P6 quant: volume steps on the monthly path ladders (LOWM/HIGHM) of the metals, and what they say about a resting
post-only buy-YES at 0.96 on KXGOLDLOWM-31DEC26 T3650/T3700/T3750/T3800.   Run: python3 -I research/notes/code/p6_lowm_flow.py

Read-only. Reads only the synced ledger through engine.panel (frames, outcomes, history_markets, prints), the config
fee numbers, data/cache/perp_candles.json and data/cache/kalshi_series.json. No network, no account tool, nothing written.
"""
import calendar
import json
import math
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import fees, panel          # noqa: E402

DATA = ROOT / "data"
START = calendar.timegm((2026, 12, 19, 0, 0, 0))
SERIES_RE = re.compile(r"^KX(GOLD|SILVER|COPPER|PLATINUM|PALLADIUM|ALUMINUM|ALUMINIUM|ZINC|NICKEL|LITHIUM|IRON|STEEL)(LOW|HIGH)M$")
CORE = ("KXGOLDLOWM", "KXGOLDHIGHM", "KXSILVERLOWM", "KXSILVERHIGHM")
TRIG = ["T3650", "T3700", "T3750", "T3800"]
OPEN_TS = 1796854800.0          # window open of the 31DEC26 path markets (12-09 22:20Z), same on every strike
GAP_S = 2700.0                  # frames are ~1800 s apart; a longer hole between two frames with the market is a "gap"
ORDER_QTY, ORDER_PX, HORIZON_D = 30, 0.96, 5.0


def T(ts):
    return time.strftime("%m-%d %H:%MZ", time.gmtime(ts))


def f(x, nd=2):
    return "-" if x is None else ("%.*f" % (nd, x))


def book(m):
    return "%s x%s / %s x%s" % (f(m.get("yb")), f(m.get("ybs"), 0) if m.get("yb") is not None else "-",
                                f(m.get("ya")), f(m.get("yas"), 0) if m.get("ya") is not None else "-")


def pois_cdf(k, mu):
    return sum(math.exp(-mu) * mu ** i / math.factorial(i) for i in range(k + 1))


def pois_ci(k, alpha=0.05):
    """Exact (Garwood) two-sided CI for a Poisson mean given k events, by bisection."""
    def bis(fn, lo, hi):
        for _ in range(200):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if fn(mid) else (lo, mid)
        return (lo + hi) / 2
    lo = 0.0 if k == 0 else bis(lambda mu: 1 - pois_cdf(k - 1, mu) < alpha / 2, 0.0, 10.0 + 10 * k)
    hi = bis(lambda mu: pois_cdf(k, mu) > alpha / 2, 0.0, 10.0 + 10 * k + 20)
    return lo, hi


def bid_class(yb):
    if yb is None:
        return "no bid"
    y = round(yb, 2)
    return "below 0.95" if y < 0.95 else ("at 0.95" if y == 0.95 else "above 0.95")


def side_guess(b, a):
    """Which side took, from the last-trade price after the step against the best bid/ask before and after.
    A print AT the best YES bid means a YES seller (a NO taker) hit it; AT the best YES ask a YES taker lifted it."""
    last = a.get("last")
    if last is None:
        return "?"
    at_bid = any(x is not None and abs(last - x) < 1e-6 for x in (b.get("yb"), a.get("yb")))
    at_ask = any(x is not None and abs(last - x) < 1e-6 for x in (b.get("ya"), a.get("ya")))
    if at_bid and not at_ask:
        return "NO-taker"
    if at_ask and not at_bid:
        return "YES-taker"
    return "both?" if at_bid and at_ask else "other"


def oi_kind(dv, doi):
    if dv is None or doi is None:
        return "?"
    if abs(doi - dv) < 0.011:
        return "open"             # both sides new: OI up by the volume
    if abs(doi + dv) < 0.011:
        return "close"            # both sides closing
    return "mixed"


def main():
    fr_n = 0
    F = []
    for fr in panel.frames(DATA, start=START):
        fr_n += 1
        F.append((fr["ts"], {m["id"]: m for m in fr["markets"] if SERIES_RE.match(m.get("series") or "")}))
    t0, t1 = F[0][0], F[-1][0]
    print("# p6_lowm_flow.py output")
    print("frames since 2026-12-19: %d (%s .. %s), median spacing %.0f s, max spacing %.0f s; fine frames: not used "
          "(data/fine does not exist: %s)" % (fr_n, T(t0), T(t1), sorted(b - a for (a, _), (b, _) in zip(F, F[1:]))[len(F) // 2],
                                              max(b - a for (a, _), (b, _) in zip(F, F[1:])), not (DATA / "fine").exists()))
    ids = sorted({i for _, d in F for i in d})
    sers = sorted({i.split("-")[0][2:] for i in ids})
    print("monthly path series present in the panel: %s" % ", ".join(sers))
    print("events per series: " + "; ".join("%s %s" % (s, sorted({i.split("-")[1] for i in ids if i.startswith("K:" + s + "-")})) for s in sers))
    hm = panel.history_markets(DATA)
    oc = panel.outcomes(DATA)
    pre_hist = [k for k, v in hm.items() if re.search(r"(LOW|HIGH)M-", k)]
    pre_out = [k for k in oc if re.search(r"(LOW|HIGH)M-", k)]
    print("history_markets with a LOWM/HIGHM series: %d of %d (series in history: %s)" % (
        len(pre_hist), len(hm), sorted({(v["m"].get("series") or "") for v in hm.values()})))
    print("outcomes (panel+history+settled.json) for any LOWM/HIGHM id: %d of %d" % (len(pre_out), len(oc)))

    # ----------------------------------------------------------------------------------- steps
    steps, cover = [], {}
    for mid in ids:
        pres = [(ts, d[mid]) for ts, d in F if mid in d]
        span = pres[-1][0] - pres[0][0]
        gaps = [b[0] - a[0] for a, b in zip(pres, pres[1:]) if b[0] - a[0] > GAP_S]
        cover[mid] = {"n": len(pres), "of": len(F), "first": pres[0][0], "last": pres[-1][0], "span_d": span / 86400.0,
                      "gaps": len(gaps), "gap_h": sum(gaps) / 3600.0, "m0": pres[0][1], "m1": pres[-1][1],
                      "contig_h": (span - sum(gaps)) / 3600.0}
        for (ta, a), (tb, b) in zip(pres, pres[1:]):
            va, vb = a.get("vol"), b.get("vol")
            if va is None or vb is None or abs(vb - va) < 1e-9:
                continue
            steps.append({"id": mid, "ta": ta, "tb": tb, "gap_min": (tb - ta) / 60.0, "dv": vb - va, "doi": (b.get("oi") or 0) - (a.get("oi") or 0),
                          "a": a, "b": b, "side": side_guess(a, b), "kind": oi_kind(vb - va, (b.get("oi") or 0) - (a.get("oi") or 0))})

    print("\n## A. Coverage of every metals monthly market (frames = frames in which the market appears, of %d)" % len(F))
    print("| market | frames | first | last | span d | gaps>45min (n, h) | vol first -> last | oi first -> last | vol24 first -> last | fee field |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for mid in ids:
        c = cover[mid]
        print("| %s | %d | %s | %s | %.2f | %d, %.1f | %s -> %s | %s -> %s | %s -> %s | %s |" % (
            mid[2:], c["n"], T(c["first"]), T(c["last"]), c["span_d"], c["gaps"], c["gap_h"], f(c["m0"].get("vol")), f(c["m1"].get("vol")),
            f(c["m0"].get("oi")), f(c["m1"].get("oi")), f(c["m0"].get("vol24")), f(c["m1"].get("vol24")), c["m0"].get("fee")))

    print("\n## B. Every step in the cumulative volume field `vol` (= venue volume_fp), all metals monthly path markets, frames since 12-19")
    print("Step = `vol` differs between two consecutive frames that both carry the market. before/after = best YES bid x size / best YES ask x size "
          "of those two frames. gap = minutes between the two frames (the print happened somewhere in it). kind: open = OI rose by the step, "
          "close = OI fell by it, mixed = other. side: from `last` after the step against the bid/ask before and after (AT bid = NO taker hit a YES bid; "
          "AT ask = YES taker). Decreases of `vol`: %d." % sum(1 for s in steps if s["dv"] < 0))
    print("| series | strike | frame before | frame after | gap min | step (contracts) | d OI | kind | last before->after | book before | book after | side | bid before vs 0.95 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in sorted(steps, key=lambda x: (x["id"].split("-")[0], x["id"], x["tb"])):
        sr, _, k = s["id"][2:].split("-")
        print("| %s | %s | %s | %s | %.0f | %.2f | %+.2f | %s | %s -> %s | %s | %s | %s | %s |" % (
            sr, k, T(s["ta"]), T(s["tb"]), s["gap_min"], s["dv"], s["doi"], s["kind"], f(s["a"].get("last")), f(s["b"].get("last")),
            book(s["a"]), book(s["b"]), s["side"], bid_class(s["a"].get("yb"))))
    print("\nsteps by series: " + ", ".join("%s %d (%.2f contracts)" % (k, sum(1 for s in steps if s["id"][2:].startswith(k + "-")),
          sum(s["dv"] for s in steps if s["id"][2:].startswith(k + "-"))) for k in sers))

    # ----------------------------------------------------------------------------------- Q1
    print("\n## Q1. Pace of NO-taker steps on gold LOWM")
    print("Observation time of a market = last frame minus first frame that carries it (a step inside a gap is detected at the next frame, merged with any other "
          "print in that gap, so counts are lower bounds on prints). NO-taker step = side guess 'NO-taker' (last price AT a best YES bid).")
    print("| market | observed d | frames | all steps | NO-taker steps | NO-taker contracts | all-step contracts | vol at first frame | vol at last frame |")
    print("|---|---|---|---|---|---|---|---|---|")
    pool = {"d": 0.0, "k": 0, "ks": 0, "c": 0.0}
    gold = [i for i in ids if i.startswith("K:KXGOLDLOWM-")]
    for mid in gold:
        c = cover[mid]
        st = [s for s in steps if s["id"] == mid]
        no = [s for s in st if s["side"] == "NO-taker"]
        print("| %s | %.2f | %d | %d | %d | %s | %.2f | %s | %s |" % (mid[2:], c["span_d"], c["n"], len(st), len(no),
              ", ".join("%.2f" % s["dv"] for s in no) or "-", sum(s["dv"] for s in st), f(c["m0"].get("vol")), f(c["m1"].get("vol"))))
    trig_ids = [i for i in gold if i.split("-")[-1] in TRIG]
    for label, grp in (("T3650..T3800 (the four P6-05 strikes)", trig_ids), ("all gold LOWM strikes", gold)):
        d = sum(cover[i]["span_d"] for i in grp)
        st = [s for s in steps if s["id"] in grp]
        no = [s for s in st if s["side"] == "NO-taker"]
        lo, hi = pois_ci(len(no))
        lo2, hi2 = pois_ci(len(st))
        print("\n%s: strike-days observed %.2f; all steps %d (%.2f contracts); NO-taker steps %d (%s contracts)" % (
            label, d, len(st), sum(s["dv"] for s in st), len(no), ", ".join("%.2f" % s["dv"] for s in no) or "-"))
        print("  NO-taker steps per strike-day: %.4f  (exact 95%% CI %.4f .. %.4f);  all steps per strike-day: %.4f (CI %.4f .. %.4f)" % (
            len(no) / d, lo / d, hi / d, len(st) / d, lo2 / d, hi2 / d))
        pool[label[:5]] = (d, len(no), len(st))
    print("\nLifetime volume of the four P6-05 strikes at the last frame (window opened %s; `vol` counts from the market's listing): %s; total %.2f contracts in %.1f days since the open" % (
        T(OPEN_TS), ", ".join("%s vol %s oi %s" % (i.split("-")[-1], f(cover[i]["m1"].get("vol")), f(cover[i]["m1"].get("oi"))) for i in trig_ids),
        sum(cover[i]["m1"].get("vol") or 0 for i in trig_ids), (t1 - OPEN_TS) / 86400.0))
    print("  volume seen BEFORE the first frame that carries each strike (timing unknown, not counted as steps): " + ", ".join(
        "%s %.2f" % (i.split("-")[-1], cover[i]["m0"].get("vol") or 0) for i in trig_ids))
    allm = [s for s in steps if s["id"].split("-")[0][2:] in CORE]
    dall = sum(cover[i]["span_d"] for i in ids if i.split("-")[0][2:] in CORE)
    nno = sum(1 for s in allm if s["side"] == "NO-taker")
    print("\nfour core series (gold/silver LOWM/HIGHM), every strike: strike-days %.2f, steps %d, NO-taker-guess %d, YES-taker-guess %d, other/both %d" % (
        dall, len(allm), nno, sum(1 for s in allm if s["side"] == "YES-taker"), sum(1 for s in allm if s["side"] in ("other", "both?", "?"))))
    sizes = sorted(s["dv"] for s in allm)
    print("step sizes, four core series, sorted: %s" % ", ".join("%.2f" % x for x in sizes))
    print("step sizes where the YES bid before was at or above 0.95 (a pinned market): %s" % (
        ", ".join("%s %.2f" % (s["id"][2:], s["dv"]) for s in allm if (s["a"].get("yb") or 0) >= 0.95) or "none"))

    # ----------------------------------------------------------------------------------- Q2
    print("\n## Q2. Best YES bid in the frame BEFORE each step, against 0.95 (all metals monthly path markets)")
    cnt = {}
    for s in steps:
        cnt.setdefault(bid_class(s["a"].get("yb")), []).append(s)
    for k in ("below 0.95", "at 0.95", "above 0.95", "no bid"):
        l = cnt.get(k, [])
        print("  %-10s steps %2d  NO-taker-guess %d  contracts %.2f  %s" % (k, len(l), sum(1 for s in l if s["side"] == "NO-taker"), sum(s["dv"] for s in l),
              "; ".join("%s %s %.2f" % (s["id"][2:].replace("-31DEC26", ""), T(s["tb"]), s["dv"]) for s in l if s["side"] == "NO-taker" or (s["a"].get("yb") or 0) >= 0.9)[:600]))
    print("A bid at 0.96 sits above a best bid of 0.95 or lower (queue ahead = 0 in the paper broker's _queue_ahead) and is hit by any NO-taker print at a YES price <= 0.96. "
          "The steps at 'at 0.95' on pinned strikes (best bid 0.95) are the ones it would have caught first in line:")
    for s in steps:
        if (s["a"].get("yb") or 0) >= 0.95:
            print("  %s %s -> %s step %.2f oi %+.2f last %s->%s bid before %s after %s side %s" % (s["id"][2:], T(s["ta"]), T(s["tb"]), s["dv"], s["doi"],
                  f(s["a"].get("last")), f(s["b"].get("last")), book(s["a"]), book(s["b"]), s["side"]))
    print("Displayed sizes are 100 / 200 on most quotes (1, 3, 5, 11 ... on thin ones): the recurring 100/200 look like venue or maker-program lots, not organic flow.")

    # ----------------------------------------------------------------------------------- Q3
    print("\n## Q3. Steps with the market near a settlement value (YES price >= 0.90 or <= 0.05 by last or best bid before), and results")
    near = [s for s in steps if max(x for x in (s["a"].get("last"), s["b"].get("last"), s["a"].get("yb"), s["b"].get("yb"), 0) if x is not None) >= 0.90 or
            (s["b"].get("last") is not None and s["b"]["last"] <= 0.05)]
    for s in near:
        mid = s["id"]
        print("  %s %s -> %s step %.2f oi %+.2f last %s->%s book before %s after %s side %s | result: %s" % (
            mid[2:], T(s["ta"]), T(s["tb"]), s["dv"], s["doi"], f(s["a"].get("last")), f(s["b"].get("last")), book(s["a"]), book(s["b"]), s["side"],
            "unresolved (event closes 2027-01-01T04:59:59Z)" if mid not in oc else "settled %s" % oc[mid]))
    print("Results available for any of the %d markets above: %d" % (len(ids), sum(1 for i in ids if i in oc)))
    print("Prior-month LOWM/HIGHM markets in history_markets: %d; with an outcome: %d. (engine/history.py files only %s.)" % (
        len(pre_hist), len(pre_out), "the D/W ladders in config history.series"))
    print("Events of any LOWM/HIGHM series in the frames other than 31DEC26: %s" % (
        sorted({i.split("-")[1] for i in ids if i.split("-")[1] != "31DEC26"}) or "none"))

    print("\n### Is the barrier crossed? (a) Kalshi settlement prints of the gold/silver ladders since the window opened (12-09 22:20Z)")
    P = panel.prints(DATA)
    for pre, lvl in (("KXGOLD", [3650, 3700, 3750, 3800, 3600]), ("KXSILVER", [43, 44, 45, 46, 47, 41])):
        rows = sorted((v["v"], v["ts"], e) for e, v in P.items() if e.startswith("K:" + pre) and v.get("ts") and v["ts"] >= OPEN_TS and v.get("v") is not None
                      and not e.split("-")[0].endswith(("HIGHM", "LOWM")))
        print("  %s: %d events with a print after the window opened; lowest three: %s" % (pre, len(rows), "; ".join("%.3f %s (%s)" % (v, T(t), e[2:]) for v, t, e in rows[:3])))
        print("    margin of the lowest print under each strike: " + ", ".join("%s %.2f%%" % (k, (1 - rows[0][0] / k) * 100) for k in lvl))
    print("  (a print is the settlement value of a DAILY/EVENT ladder: whether it is the same Pyth one-minute close the LOWM rule reads is the desk's inference, not shown here)")

    print("\n### (b) perp hourly closes since the window opened (data/cache/perp_candles.json; row ts taken as the candle end; price = perp / contract size)")
    cd = json.load(open(DATA / "cache" / "perp_candles.json"))
    for perp, cs, strikes, lows in (("KXGOLDPERP", 0.001, [3600, 3650, 3700, 3750, 3800], True), ("KXSILVERPERP", 0.1, [41, 43, 44, 45, 46, 47], True)):
        rows = [r for r in cd["candles"][perp] if r[0] > OPEN_TS + 60]
        cl = [(r[4] / cs, r[0]) for r in rows]
        lo = min(cl)
        print("  %s: %d hourly rows after open (last %s); min close %.2f at %s, min low %.2f" % (perp, len(rows), T(rows[-1][0]), lo[0], T(lo[1]), min(r[3] for r in rows) / cs))
        print("    closes strictly below strike / of n: " + ", ".join("%s %d/%d (margin %.2f%%)" % (k, sum(1 for c, _ in cl if c < k), len(cl), (1 - lo[0] / k) * 100) for k in strikes))
    print("  Prior months: perp candles start %s, so even the November window (about 11-01..11-30) is only %.1f days covered at its end; no November strike list exists in the ledger anyway." % (
        T(cd["candles"]["KXGOLDPERP"][0][0]), (calendar.timegm((2026, 12, 1, 0, 0, 0)) - cd["candles"]["KXGOLDPERP"][0][0]) / 86400.0))

    # ----------------------------------------------------------------------------------- Q4
    print("\n## Q4. Expected fills in %.0f days and P&L per fill for P6-05 (buy YES %.2f x %d on each of %s)" % (HORIZON_D, ORDER_PX, ORDER_QTY, ", ".join(TRIG)))
    m = cover[[i for i in trig_ids if i.endswith("T3650")][0]]["m1"]
    ks = json.load(open(DATA / "cache" / "kalshi_series.json"))["v"].get("KXGOLDLOWM")
    print("fee field on the frame: %s; series fee type from kalshi_series.json: %s" % (m.get("fee"), ks))
    mk = fees.fee(None, m, ORDER_PX, ORDER_QTY, maker=True)
    tk = fees.fee(None, m, ORDER_PX, ORDER_QTY, maker=False)
    mk_if = fees.kalshi_fee(ORDER_PX, ORDER_QTY, 1.0, maker=True, maker_applies=True)
    print("engine.fees.fee, maker, %d @ %.2f: $%.2f (maker fee applies only where the series charges it; KXGOLDLOWM is 'quadratic', not in config fees.maker_series)" % (ORDER_QTY, ORDER_PX, mk))
    print("  for comparison: if a maker fee applied: $%.2f; taker fee for the same %d @ %.2f: $%.2f" % (mk_if, ORDER_QTY, ORDER_PX, tk))
    win = ORDER_QTY * (1 - ORDER_PX) - mk
    loss = -(ORDER_QTY * ORDER_PX) - mk
    print("  per fill of %d: settles YES %+.2f; settles NO %+.2f; break-even P(NO) = %.4f" % (ORDER_QTY, win, loss, (1 - ORDER_PX)))
    d4, k4, s4 = pool["T3650"] if "T3650" in pool else (None, None, None)
    d4 = sum(cover[i]["span_d"] for i in trig_ids)
    no4 = [s for s in steps if s["id"] in trig_ids and s["side"] == "NO-taker"]
    all4 = [s for s in steps if s["id"] in trig_ids]
    print("rate input: %d NO-taker step(s) on the four strikes in %.2f strike-days (all steps %d)" % (len(no4), d4, len(all4)))
    lo, hi = pois_ci(len(no4))
    rate = len(no4) / d4
    print("  scenario            lambda/strike-day   E[fill events], 4 strikes, %.0f d   P(no event at all)" % HORIZON_D)
    for lab, lam in (("point estimate", rate), ("CI low", lo / d4), ("CI high", hi / d4),
                     ("rate from 1 step in the longest gap-free gold-LOWM spell", None)):
        if lam is None:
            continue
        e = lam * HORIZON_D * len(TRIG)
        print("  %-18s %.4f              %.3f                          %.3f" % (lab, lam, e, math.exp(-e)))
    if no4:
        dv = no4[0]["dv"]
        take = min(ORDER_QTY, math.floor(0.5 * dv))
        print("  paper broker: a NO print of size n at a yes price <= %.2f fills min(%d, floor(0.5 x n)) when nothing is queued ahead (maker_print_fraction 0.5, "
              "q_ahead 0 because %.2f beats the 0.95 bid); the one observed step (%.2f) would fill %d contracts" % (ORDER_PX, ORDER_QTY, ORDER_PX, dv, take))
    print("  expected P&L over %.0f days = E[fill events] x per-fill outcome; at P(NO)=p: per fill %.2f x (1-p) %+.2f x p" % (HORIZON_D, win, loss))
    print("  p(NO)   EV per fill($)   EV per contract($)   E[P&L] at point lambda ($)")
    for p in (0.0, 0.01, 0.02, 0.04, 0.06, 0.10):
        ev = (1 - p) * win + p * loss
        print("  %.2f    %+8.3f        %+8.4f             %+8.3f" % (p, ev, ev / ORDER_QTY, ev * rate * HORIZON_D * len(TRIG)))
    print("\n(no individual prints exist for these markets in the ledger: data/episodes trade tape holds 0 prints on any metals LOWM/HIGHM; only the `vol` field.)")
    last_fr = F[-1][1]
    print("latest frame %s, the four strikes: %s" % (T(F[-1][0]), "; ".join("%s %s vol %s oi %s vol24 %s" % (k, book(last_fr["K:KXGOLDLOWM-31DEC26-" + k]), f(last_fr["K:KXGOLDLOWM-31DEC26-" + k].get("vol")),
                                                                    f(last_fr["K:KXGOLDLOWM-31DEC26-" + k].get("oi")), f(last_fr["K:KXGOLDLOWM-31DEC26-" + k].get("vol24"))) for k in TRIG if "K:KXGOLDLOWM-31DEC26-" + k in last_fr)))


if __name__ == "__main__":
    main()
