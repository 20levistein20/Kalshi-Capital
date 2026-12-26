"""P6 quant, trader request 5: does a bot that follows the best YES bid up fill more often than one that holds 0.96, and at
what cost per fill?   Run from the repo root: python3 -I research/notes/code/p6_follow_bid.py

Read-only. Reads only the synced ledger through engine.panel.frames (data/meta/panel/quotes + data/snaps), engine.fees (fee
arithmetic), the trade tape in data/episodes (to confirm it holds no print of these series) and the broker's fill rule as
text (engine/broker.py, read by eye, NOT imported; the rule is re-implemented below and flagged ASSUMPTION/RULE). No network,
no account tool, nothing written. Every figure in the note is copied from this script's output.

Labels in the output: [DATA] = counted from frames, [RULE] = the paper broker's code re-implemented, [INFER] = inference from
bid/ask/last, [ASSUMPTION] = a number the ledger cannot measure.
"""
import calendar
import glob
import gzip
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
SERIES = ("KXGOLDLOWM", "KXGOLDHIGHM", "KXSILVERLOWM")
TRIG = ["T3650", "T3700", "T3750", "T3800"]          # the four P6-05 strikes (KXGOLDLOWM-31DEC26)
GAP_S = 2700.0                                        # frames are ~1800 s apart; a longer hole is a gap
PIN = 0.90                                            # "pinned" = best YES bid at or above this
QTY, HORIZON_D, NSTRIKE = 30, 5.0, 4
PRINT_FRAC = 0.5                                      # [RULE] execution.maker_print_fraction (engine/broker.py process_resting)
PRICES = (0.95, 0.96, 0.97, 0.98)
QGRID = (0.0, 0.01, 0.02, 0.03, 0.04, 0.06, 0.10)     # P(NO) grid; the PM's note used 0, .01, .02, .04, .06, .10 (+ .03 for the IC's 1-3%)
Q_HEAD = 0.02                                         # [ASSUMPTION] midpoint of the IC's inferred 1-3%; n = 0 settled LOWM months


def T(ts):
    return time.strftime("%m-%d %H:%MZ", time.gmtime(ts))


def f(x, nd=2):
    return "-" if x is None else ("%.*f" % (nd, x))


def lvl(x):
    return None if x is None else round(x, 2)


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


def median(xs):
    xs = sorted(xs)
    if not xs:
        return None
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def infer_print(a, b):
    """[INFER] (print price, taker side, basis) of a volume step between frame a (before) and b (after).
    `last` after the step is the price of the LAST print inside the gap (venue field), so it is exact when the gap held one print and
    only the last of several otherwise. Side: a print AT a best YES bid is a YES seller = a NO taker hitting the bid; AT a best YES
    ask is a YES taker lifting it; anything else is 'other' (the book moved inside the gap, or the print was inside the spread)."""
    last = b.get("last")
    if last is None:
        return None, "?", "no last"
    bids = [x for x in (a.get("yb"), b.get("yb")) if x is not None]
    asks = [x for x in (a.get("ya"), b.get("ya")) if x is not None]
    at_bid = any(abs(last - x) < 1e-6 for x in bids)
    at_ask = any(abs(last - x) < 1e-6 for x in asks)
    if at_bid and not at_ask:
        return last, "NO-taker", "last == a best YES bid before/after"
    if at_ask and not at_bid:
        return last, "YES-taker", "last == a best YES ask before/after"
    if at_bid and at_ask:
        return last, "both?", "last equals both a bid and an ask"
    lo = min(bids + asks) if bids + asks else None
    hi = max(bids + asks) if bids + asks else None
    if lo is not None and lo < last < hi:
        return last, "other", "last strictly inside the bid/ask hull"
    return last, "other", "last outside every quoted bid/ask (book moved in the gap)"


def exch_fill(n, ahead, qty=QTY):
    """[RULE/assumption] price-time matching: a NO print of size n takes the best bid first; an order with `ahead` contracts in
    front of it at equal or better price gets clip(n - ahead, 0, qty). (Real-venue matching, not the paper broker.)"""
    return max(0.0, min(float(qty), n - ahead))


def paper_fill(L, y, n, q_ahead_posted, qty=QTY):
    """[RULE] engine/broker.py `_hits` + `process_resting` for ONE print of n contracts at YES price y and a resting buy-YES at L:
    the print hits the order if y <= L; if y == L it first eats q_ahead (fixed when the order was posted); each print counts at
    PRINT_FRAC; the fill is floor(min(qty, avail)) and is booked at the ORDER's limit L, not at y."""
    if y > L + 1e-9:
        return 0
    avail = PRINT_FRAC * n
    if abs(y - L) < 1e-6:
        if q_ahead_posted >= avail:
            return 0
        avail -= q_ahead_posted
    return math.floor(min(qty, avail) + 1e-9)


def main():
    F = []
    for fr in panel.frames(DATA, start=START):
        F.append((fr["ts"], {m["id"]: m for m in fr["markets"] if (m.get("series") or "") in SERIES}))
    t0, t1 = F[0][0], F[-1][0]
    gaps_all = sorted(b - a for (a, _), (b, _) in zip(F, F[1:]))
    print("# p6_follow_bid.py output (labels: [DATA] counted, [RULE] broker code re-implemented, [INFER], [ASSUMPTION])")
    print("[DATA] frames since 2026-12-19 00:00Z via panel.frames(DATA, start=): %d, %s .. %s, median spacing %.0f s, max spacing %.0f s; "
          "data/fine exists: %s (not used)" % (len(F), T(t0), T(t1), gaps_all[len(gaps_all) // 2], gaps_all[-1], (DATA / "fine").exists()))
    ids = sorted({i for _, d in F for i in d})
    print("[DATA] rung markets of %s in those frames: %d (%s)" % ("/".join(SERIES), len(ids),
          "; ".join("%s %d" % (s, sum(1 for i in ids if i.startswith("K:" + s + "-"))) for s in SERIES)))
    print("task scope note: KXSILVERHIGHM is not in the requested list and is not read here.")

    # trade tape: does any print of these series exist?
    n_tape, n_hit = 0, 0
    for p in sorted(glob.glob(str(DATA / "episodes" / "*" / "steps.jsonl.gz"))):
        for ln in gzip.open(p, "rt"):
            for t in json.loads(ln).get("trades") or []:
                n_tape += 1
                n_hit += bool(re.match(r"^(KXGOLDLOWM|KXGOLDHIGHM|KXSILVERLOWM)-", t.get("t") or ""))
    print("[DATA] trade tape data/episodes/*/steps.jsonl.gz: %d prints in all markets, %d on KXGOLDLOWM/KXGOLDHIGHM/KXSILVERLOWM. "
          "So no individual print (price, size, side) exists for these rungs: only the cumulative `vol` field." % (n_tape, n_hit))

    cover, steps = {}, []
    for mid in ids:
        pres = [(ts, d[mid]) for ts, d in F if mid in d]
        span = pres[-1][0] - pres[0][0]
        cover[mid] = {"n": len(pres), "span_d": span / 86400.0, "pres": pres, "m1": pres[-1][1]}
        for (ta, a), (tb, b) in zip(pres, pres[1:]):
            va, vb = a.get("vol"), b.get("vol")
            if va is None or vb is None or abs(vb - va) < 1e-9:
                continue
            py, side, basis = infer_print(a, b)
            steps.append({"id": mid, "ta": ta, "tb": tb, "gap": (tb - ta) / 60.0, "dv": vb - va, "doi": (b.get("oi") or 0) - (a.get("oi") or 0),
                          "a": a, "b": b, "py": py, "side": side, "basis": basis})

    # ------------------------------------------------------------------------------------------ Q1
    print("\n## Q1. Every volume step (a step = one or more prints between two consecutive frames that both carry the rung)")
    print("[DATA] steps: %d on %d rungs; decreases of `vol`: %d. bid/ask columns = best YES bid x displayed size / best YES ask x size (frame before | frame after)." % (
        len(steps), len({s['id'] for s in steps}), sum(1 for s in steps if s["dv"] < 0)))
    print("[INFER] print price = `last` after the step (the venue's last-trade price: exact if the gap held one print, the LAST of several otherwise). "
          "Side: `last` equal to a best YES bid before/after => a YES seller (NO taker) hit the bid; equal to a best YES ask => YES taker; else 'other'. "
          "dOI = +step means both sides opened; -step both closed. 'ahead' = displayed size at the best bid before the step = what a bot "
          "resting AT that price would have in front of it; a bot one cent ABOVE the best bid has 0 ahead. 'left' = ahead - step if the print was at the bid.")
    print("| rung | before | after | gap min | step | dOI | last b->a | book before | book after | print px [INFER] | side [INFER] | bid before | ahead | left after |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in sorted(steps, key=lambda x: (x["id"].split("-")[0], x["id"], x["tb"])):
        a, b = s["a"], s["b"]
        ahead = a.get("ybs") if a.get("yb") is not None else None
        left = (ahead - s["dv"]) if (ahead is not None and s["side"] == "NO-taker" and s["py"] is not None and a.get("yb") is not None
                                    and abs(s["py"] - a["yb"]) < 1e-6) else None
        print("| %s | %s | %s | %.0f | %.2f | %+.2f | %s -> %s | %s | %s | %s | %s | %s | %s | %s |" % (
            s["id"][2:].replace("-31DEC26", ""), T(s["ta"]), T(s["tb"]), s["gap"], s["dv"], s["doi"], f(a.get("last")), f(b.get("last")),
            book(a), book(b), f(s["py"]), s["side"], f(a.get("yb")), f(ahead, 0), f(left, 2)))
    pin = [s for s in steps if (s["a"].get("yb") or 0) >= PIN or (s["b"].get("yb") or 0) >= PIN]
    print("\n[DATA] steps with the best YES bid at or above %.2f before or after (a pinned/triggered-looking rung): %d" % (PIN, len(pin)))
    for s in pin:
        print("  %s %s -> %s step %.2f dOI %+.2f last %s->%s book %s | %s ; print %s %s (%s)" % (
            s["id"][2:], T(s["ta"]), T(s["tb"]), s["dv"], s["doi"], f(s["a"].get("last")), f(s["b"].get("last")), book(s["a"]), book(s["b"]),
            f(s["py"]), s["side"], s["basis"]))
    bypx = {}
    for s in steps:
        bypx.setdefault(s["side"], []).append(s)
    print("[DATA] all steps by inferred side: " + "; ".join("%s %d (%.2f contracts)" % (k, len(v), sum(x["dv"] for x in v)) for k, v in sorted(bypx.items())))
    print("[DATA] step sizes (contracts), all %d steps, sorted: %s" % (len(steps), ", ".join("%.2f" % x for x in sorted(s["dv"] for s in steps))))
    print("[DATA] each step's size is an UPPER bound on its largest print and the step count a LOWER bound on prints.")

    # ------------------------------------------------------------------------------------------ Q2
    print("\n## Q2. How often the best YES bid changes price between frames, and how long a level stays best")
    trig_ids = ["K:KXGOLDLOWM-31DEC26-" + k for k in TRIG]
    pin_ids = [i for i in ids if sum(1 for _, m in cover[i]["pres"] if (m.get("yb") or 0) >= 0.95) * 2 > cover[i]["n"]]
    print("[DATA] pinned rungs (best bid >= 0.95 in more than half of their frames): %s" % ", ".join(i[2:].replace("-31DEC26", "") for i in pin_ids))
    print("[DATA] contrast, NOT pinned: KXGOLDLOWM T3600 had a best bid >= 0.90 in %d of %d frames (it swings between 0.02 and 0.92)." % (
        sum(1 for _, m in cover["K:KXGOLDLOWM-31DEC26-T3600"]["pres"] if (m.get("yb") or 0) >= PIN), cover["K:KXGOLDLOWM-31DEC26-T3600"]["n"]))
    print("Pair = two consecutive frames that both carry the rung, <= %.0f s apart (so a 'change' is a change between frames: moves inside a 30-min "
          "gap that reverse are invisible)." % GAP_S)
    print("| rung | frames | pairs <=45 min with a bid in both | bid changed | share | hours observed (in such pairs) | changes per day | levels seen (frames) |")
    print("|---|---|---|---|---|---|---|---|")
    tot_pairs = tot_chg = 0
    tot_h = 0.0
    for i in ids:
        pres = cover[i]["pres"]
        pairs = chg = 0
        hrs = 0.0
        for (ta, a), (tb, b) in zip(pres, pres[1:]):
            if tb - ta > GAP_S or a.get("yb") is None or b.get("yb") is None:
                continue
            pairs += 1
            hrs += (tb - ta) / 3600.0
            chg += lvl(a["yb"]) != lvl(b["yb"])
        cnt = {}
        for _, m in pres:
            cnt[lvl(m.get("yb"))] = cnt.get(lvl(m.get("yb")), 0) + 1
        if i in pin_ids:
            tot_pairs += pairs
            tot_chg += chg
            tot_h += hrs
        lv = ", ".join("%s:%d" % (f(k), v) for k, v in sorted(cnt.items(), key=lambda kv: (kv[0] is None, kv[0] or 0)))
        if i in pin_ids or i.endswith(("T3600", "T3500")):
            print("| %s | %d | %d | %d | %s | %.1f | %s | %s |" % (i[2:].replace("-31DEC26", ""), cover[i]["n"], pairs, chg,
                  "-" if not pairs else "%.3f" % (chg / pairs), hrs, "-" if not hrs else "%.2f" % (chg / hrs * 24), lv[:150]))
    print("[DATA] pooled over the pinned rungs only (T3600/T3500 excluded): %d pairs, %d bid changes, %.1f hours -> %.3f changes per pair, %.2f per rung-day" % (
        tot_pairs, tot_chg, tot_h, tot_chg / tot_pairs if tot_pairs else float("nan"), tot_chg / tot_h * 24 if tot_h else float("nan")))

    print("\n### Dwell of each best-bid LEVEL on pinned rungs (pairs <= 45 min; a run = consecutive frames with the same level)")
    print("Time at a level = sum of the intervals that START in a frame at that level. Run length 'first->last' is a lower bound (frames are 30 min apart); "
          "'to next change' = first frame of the run to the first frame of the next run when the next frame is contiguous, else censored.")
    levels_present = sorted({lvl(m.get("yb")) for i in pin_ids for _, m in cover[i]["pres"] if (m.get("yb") or 0) >= 0.94} | {0.95, 0.96, 0.97, 0.98})
    for label, grp in (("the four P6-05 strikes (KXGOLDLOWM T3650..T3800), whole sample", trig_ids), ("all pinned rungs incl. silver LOWM T43..T47", pin_ids)):
        print("\n%s" % label)
        print("| level | hours as best bid | frames | runs | runs ended by a visible change | median to-next-change (min) | longest first->last (min) | displayed size at this level (min / median / max) |")
        print("|---|---|---|---|---|---|---|---|")
        for L in levels_present:
            hrs, frames_n, runs, ended, tonext, longest, sizes = 0.0, 0, 0, 0, [], 0.0, []
            for i in grp:
                pres = cover[i]["pres"]
                k = 0
                while k < len(pres):
                    if lvl(pres[k][1].get("yb")) != L:
                        k += 1
                        continue
                    j = k
                    while j + 1 < len(pres) and lvl(pres[j + 1][1].get("yb")) == L and pres[j + 1][0] - pres[j][0] <= GAP_S:
                        j += 1
                    runs += 1
                    frames_n += j - k + 1
                    for q in range(k, j + 1):
                        sizes.append(pres[q][1].get("ybs") or 0.0)
                        if q + 1 < len(pres) and pres[q + 1][0] - pres[q][0] <= GAP_S:
                            hrs += (pres[q + 1][0] - pres[q][0]) / 3600.0
                    longest = max(longest, (pres[j][0] - pres[k][0]) / 60.0)
                    if j + 1 < len(pres) and pres[j + 1][0] - pres[j][0] <= GAP_S:
                        ended += 1
                        tonext.append((pres[j + 1][0] - pres[k][0]) / 60.0)
                    k = j + 1
            if not runs:
                print("| %.2f | 0.0 | 0 | 0 | 0 | - | - | - (this level never appeared as the PUBLIC best bid) |" % L)
            if runs:
                print("| %.2f | %.1f | %d | %d | %d | %s | %.0f | %s |" % (L, hrs, frames_n, runs, ended, f(median(tonext), 0) if tonext else "all censored", longest,
                      "%s / %s / %s" % (f(min(sizes), 0), f(median(sizes), 0), f(max(sizes), 0))))
    print("\n[DATA] every frame in which a pinned gold LOWM strike (the four) had a best bid other than 0.95:")
    n_other = 0
    for i in trig_ids:
        for ts, m in cover[i]["pres"]:
            if m.get("yb") is not None and lvl(m["yb"]) != 0.95:
                n_other += 1
                print("  %s %s book %s last %s vol %s oi %s" % (i[2:].replace("-31DEC26", ""), T(ts), book(m), f(m.get("last")), f(m.get("vol")), f(m.get("oi"))))
    if not n_other:
        print("  none")
    print("[DATA] the recorded book is the public book: the paper bot's own resting orders are not in it (the PM's note, caveat 8, and the desk log say the same).")

    # ------------------------------------------------------------------------------------------ rate
    print("\n## Rate of NO-taker steps on the four P6-05 strikes (the PM's base, recomputed on the frames now in the panel)")
    d4 = sum(cover[i]["span_d"] for i in trig_ids)
    st4 = [s for s in steps if s["id"] in trig_ids]
    no4 = [s for s in st4 if s["side"] == "NO-taker"]
    k = len(no4)
    lo, hi = pois_ci(k)
    print("[DATA] strike-days (first to last frame of each rung, gaps included) %.2f; steps %d (all steps; NO-taker-inferred %d: %s)" % (
        d4, len(st4), k, "; ".join("%s %s->%s %.2f at %s" % (s["id"][-5:], T(s["ta"]), T(s["tb"]), s["dv"], f(s["py"])) for s in no4) or "none"))
    lam, lam_lo, lam_hi = k / d4, lo / d4, hi / d4
    print("[DATA] lambda = %d / %.2f = %.4f per strike-day; exact 95%% CI of the count mean %.4f..%.4f -> %.4f..%.4f per strike-day" % (k, d4, lam, lo, hi, lam_lo, lam_hi))
    print("[RULE] The PM's note has 10.90 strike-days (313 frames to 12-26 15:15Z); the panel now has %d frames to %s, so the denominator is %.2f. Same single step." % (len(F), T(t1), d4))
    E = {nm: l * HORIZON_D * NSTRIKE for nm, l in (("point", lam), ("CI low", lam_lo), ("CI high", lam_hi))}
    print("[ASSUMPTION] constant rate, independent strikes (they share one underlying and one rule), horizon %.0f days (12-26 to the 12-31 22:00Z settle is ~5.2 d) x %d strikes." % (HORIZON_D, NSTRIKE))
    for nm, e in E.items():
        print("  %-8s expected NO-print events on the 4 strikes in %.0f d: %.3f ; P(no event) = %.3f ; P(>=1) = %.3f ; P(>=2) = %.3f" % (
            nm, HORIZON_D, e, math.exp(-e), 1 - math.exp(-e), 1 - math.exp(-e) * (1 + e)))
    # sensitivity: every pinned rung (silver LOWM T43..T47 too; the silver settle feed is not tied to the perp)
    pd = 0.0
    for i in pin_ids:
        pres = cover[i]["pres"]
        for (ta, a), (tb, b) in zip(pres, pres[1:]):
            if tb - ta <= GAP_S and (a.get("yb") or 0) >= 0.95:
                pd += (tb - ta) / 86400.0
    kp = sum(1 for s in steps if s["id"] in pin_ids and (s["a"].get("yb") or 0) >= 0.95 and s["side"] == "NO-taker")
    print("[DATA] sensitivity: strike-days with a best bid >= 0.95 over ALL pinned rungs (gold LOWM x4 + silver LOWM x5, pairs <= 45 min): %.2f; NO-taker-inferred steps from a >=0.95 bid: %d -> %.4f per pinned strike-day (CI %.4f..%.4f)" % (
        pd, kp, kp / pd if pd else float("nan"), pois_ci(kp)[0] / pd if pd else float("nan"), pois_ci(kp)[1] / pd if pd else float("nan")))

    # ------------------------------------------------------------------------------------------ Q3
    print("\n## Q3. The model: payoff, break-even, fills, expected value, by resting price")
    m_ref = cover[trig_ids[0]]["m1"]
    print("[RULE] fee: engine.fees.fee(None, frame record, px, 30, maker=True); frame fee field %s" % (m_ref.get("fee"),))
    print("Algebra: a buy-YES at p, qty 30 pays 30 x (1[YES] - p) - fee. YES: 30(1-p); NO: -30p. EV = 30(1-q-p) - fee at P(NO) = q, so break-even q* = 1-p (fee 0).")
    print("| p | maker fee $ | win if YES $ | loss if NO $ | break-even P(NO) | check: EV at q=1-p | EV/fill q=0 | q=.01 | q=.02 | q=.03 | q=.04 | q=.06 | q=.10 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    fee_at = {}
    for p in PRICES:
        fee = fees.fee(None, m_ref, p, QTY, maker=True)
        fee_at[p] = fee
        win, loss = QTY * (1 - p) - fee, -QTY * p - fee
        be = (win) / (win - loss)
        chk = (1 - be) * win + be * loss
        evs = [(1 - q) * win + q * loss for q in QGRID]
        print("| %.2f | %.2f | %+.2f | %+.2f | %.4f | %+.4f | %s |" % (p, fee, win, loss, be, chk, " | ".join("%+.2f" % e for e in evs)))
    print("[DATA/RULE] n of settled KXGOLDLOWM/KXGOLDHIGHM/KXSILVERLOWM markets in panel.outcomes (any month): %d. The YES-always reading of the rule is UNMEASURED; "
          "q below is an ASSUMPTION, not an estimate." % sum(1 for k2 in panel.outcomes(DATA) if re.match(r"^K:KX(GOLD|SILVER)(LOW|HIGH)M-", k2)))
    print("[ASSUMPTION] headline q = %.2f: the midpoint of the IC's inferred 1-3%% (committee note, 'IC judgement 1-3%% (inferred)'). The full grid above is shown "
          "because the ledger cannot choose among them. A fill is also ADVERSELY selected (it happens when someone pays 0.05 for NO), so q at a fill is plausibly "
          "above q unconditionally; its size is unmeasured. The four strikes fail together if the Pyth source disagrees with the perp: one tail, not four." % Q_HEAD)

    print("\n### The cost of one cent of price")
    print("Payoff = 30 x (1[YES] - p): raising p by 0.01 lowers the payoff by exactly $0.30 per filled 30-lot in EVERY state (YES or NO), so the cost of following is "
          "$0.30 per cent per fill whatever q is. It buys something only if it raises P(fill). Required: F_follow x (1-q-p-0.01) > F_hold x (1-q-p).")
    print("| hold p | follow p+0.01 | q | EV/fill hold | EV/fill follow | follow must fill at least x as often as hold |")
    print("|---|---|---|---|---|---|")
    for p0 in (0.96, 0.97):
        for q in (0.0, 0.01, 0.02, 0.03):
            eh = QTY * (1 - q - p0)
            ef = QTY * (1 - q - p0 - 0.01)
            need = "never (EV(follow) <= 0)" if ef <= 1e-9 else "%.2f x" % (eh / ef)
            print("| %.2f | %.2f | %.2f | %+.2f | %+.2f | %s |" % (p0, p0 + 0.01, q, eh, ef, need))

    # fills per event
    print("\n### Fill per NO-print event, by resting price (the observed pinned print: %s)" % (
        "%s, %.2f contracts at %s [INFER]; book before %s" % (no4[0]["id"][-5:], no4[0]["dv"], f(no4[0]["py"]), book(no4[0]["a"])) if no4 else "none observed"))
    ev0 = no4[0] if no4 else None
    paper, exch_nor, exch_riv = {}, {}, {}
    if ev0:
        y, n = ev0["py"], ev0["dv"]
        qa_best = ev0["a"].get("ybs") or 0.0
        best = ev0["a"].get("yb")
        riv_sz = None
        for ts, m in cover[trig_ids[0]]["pres"]:
            if lvl(m.get("yb")) == 0.96:
                riv_sz = m.get("ybs") if riv_sz is None else min(riv_sz, m.get("ybs"))
        for L in PRICES:
            # [RULE] q_ahead at posting: size displayed at L if L is the displayed best bid; 0 if L improves it (_queue_ahead)
            qa = qa_best if abs(L - best) < 1e-6 else (0.0 if L > best else qa_best)
            paper[L] = paper_fill(L, y, n, qa)
            exch_nor[L] = exch_fill(n, qa_best if abs(L - best) < 1e-6 else 0.0)
            # a rival best bid at 0.96 of size riv_sz (the smallest size seen at 0.96 on T3650 in the frames); holder at 0.96 is behind it,
            # follower at >0.96 is in front; holder at 0.95 is behind the 0.96 rival and the 0.95 queue
            if riv_sz is not None:
                ahead = {0.95: riv_sz + qa_best, 0.96: riv_sz}.get(L, 0.0)
                exch_riv[L] = exch_fill(n, ahead)
        print("[RULE] paper broker (engine/broker.py): order at L, print at y=%.2f size %.2f: hit if y <= L; if y == L it first eats q_ahead (set when posted: 0 if the order improves the best bid, else the displayed size at L); avail = %.1f x size; fill = floor(min(30, avail)); booked at L." % (y, n, PRINT_FRAC))
        print("| p | paper-broker fill of the observed print (contracts) | exchange-like price-time fill, no rival above 0.95 | exchange-like fill, rival best bid 0.96 x%s ahead of a holder |" % f(riv_sz, 0))
        print("|---|---|---|---|")
        for L in PRICES:
            print("| %.2f | %d | %.2f | %s |" % (L, paper[L], exch_nor[L], "%.2f" % exch_riv[L] if L in exch_riv else "n/a"))
        print("[DATA] smallest size displayed at a 0.96 best bid on T3650 in any frame: %s" % f(riv_sz, 0))
        print("Reading: under the paper broker the print at 0.95 is 'through' any L >= 0.96, so 0.96, 0.97 and 0.98 fill alike and following up adds NO fill; "
              "only L=0.95 differs (queue 200 ahead, 0.5 x 93.76 < 200, no fill). Under price-time matching with the observed 93.76 print the holder at 0.96 "
              "still fills 30 behind a rival of that size, because 93.76 - rival >= 30.")

    # size threshold: how big must a print be for follow to beat hold under price-time?
    print("\n### Bot rule (strategies/p6_metals/p6_triggered_barrier_gold.py, read by eye): px = min(fair - edge = 0.97, best bid + 0.01, ask - 0.01), and no order at all if the best bid is already >= 0.97.")
    print("So the bot's 'follow' is: best bid 0.95 -> rests 0.96; best bid 0.96 -> rests 0.97; best bid >= 0.97 -> cancels. It never rests at 0.98. A 'hold 0.96' bot rests 0.96 whatever the book does.")
    print("p = 0.95 and 0.98 are shown only because the request asked for them.")

    print("\n### Size sensitivity: follow (0.97, nothing ahead) vs hold 0.96 behind a rival bid of A contracts, exchange-like price-time matching [ASSUMPTION: the venue matches the best bid first]")
    print("Step sizes are upper bounds on single prints and come from ALL %d steps (only 1 is on a pinned rung), so this is a size PROXY, not a measurement of pinned-rung flow. fill = clip(n - ahead, 0, 30)." % len(steps))
    sizes = sorted(s["dv"] for s in steps)
    sizes_no = sorted(s["dv"] for s in steps if s["side"] == "NO-taker")
    print("| rival ahead of the holder A | steps n>=30 (follower fills 30) all [NO-taker only] | steps n>=30+A (holder fills 30) all [NO-taker only] | mean fill/30 follower, all [NO] | mean fill/30 holder, all [NO] | ratio F_follow/F_hold, all [NO] | q* where follow = hold, all [NO] |")
    print("|---|---|---|---|---|---|---|")
    for ahead in (15.0, 100.0, 200.0):
        def mf(xs, A):
            return sum(exch_fill(x, A) for x in xs) / (QTY * len(xs)) if xs else float("nan")
        c1 = sum(1 for x in sizes if x >= QTY)
        c2 = sum(1 for x in sizes if x >= QTY + ahead)
        d1 = sum(1 for x in sizes_no if x >= QTY)
        d2 = sum(1 for x in sizes_no if x >= QTY + ahead)
        fa, ha, fn, hn = mf(sizes, 0.0), mf(sizes, ahead), mf(sizes_no, 0.0), mf(sizes_no, ahead)

        def qstar(R):
            # EV_follow = EV_hold  <=>  R (1-q-0.97) = (1-q-0.96)  <=>  q* = 0.04 - 0.01 R/(R-1)   (follow wins for q < q*)
            return float("nan") if (R != R or R <= 1.0 or R == float("inf")) else 0.04 - 0.01 * R / (R - 1.0)
        Ra = fa / ha if ha > 0 else float("inf")
        Rn = fn / hn if hn > 0 else float("inf")
        print("| %.0f | %d [%d] | %d [%d] | %.3f [%.3f] | %.3f [%.3f] | %s [%s] | %s [%s] |" % (
            ahead, c1, d1, c2, d2, fa, fn, ha, hn, "inf" if Ra == float("inf") else "%.2f" % Ra, "inf" if Rn == float("inf") else "%.2f" % Rn,
            "%.4f" % qstar(Ra) if Ra != float("inf") else "follow wins at any q < 0.04", "%.4f" % qstar(Rn) if Rn != float("inf") else "follow wins at any q < 0.04"))
    print("Reading: q* is the P(NO) below which following (0.97) beats holding (0.96) given that fill-ratio; above q* the extra cent costs more than the extra fills earn. "
          "The observed book behind T3650 since 15:45Z is A = 15, so the first row is the live case; it rests on step sizes of other rungs.")

    # expected fills in 5 days
    print("\n### Expected fills and expected P&L in %.0f days, four orders, by resting price" % HORIZON_D)
    print("[ASSUMPTION] events ~ Poisson(E), E = lambda x %.0f d x %d strikes (point and 95%% CI above); each event is the ONE observed print (%.2f at %s). fills (30-lots) = E x (fill contracts / 30). "
          "For this print the paper broker and price-time matching (with or without the 15-lot rival at 0.96) give the same fill, so one table." % (
              HORIZON_D, NSTRIKE, ev0["dv"] if ev0 else float("nan"), f(ev0["py"]) if ev0 else "-"))
    print("| p | fill per event, paper [exchange no rival] [exchange rival 0.96 x15, holder] | E[30-lot fills] point / CI low / CI high | P(>=1 fill) point / low / high | EV per fill at q=%.2f $ | E[P&L] over 5 d at q=%.2f: point / low / high $ |" % (Q_HEAD, Q_HEAD))
    print("|---|---|---|---|---|---|")
    for L in PRICES:
        ff = paper[L] / QTY
        ev = QTY * (1 - Q_HEAD - L) - fee_at[L]
        fl = {nm: e * ff for nm, e in E.items()}
        pa = {nm: 1 - math.exp(-e * ff) for nm, e in E.items()}
        print("| %.2f | %.2f [%.2f] [%.2f] | %.3f / %.3f / %.3f | %.3f / %.3f / %.3f | %+.2f | %+.3f / %+.3f / %+.3f |" % (
            L, ff, exch_nor[L] / QTY, exch_riv.get(L, float("nan")) / QTY, fl["point"], fl["CI low"], fl["CI high"], pa["point"], pa["CI low"], pa["CI high"], ev,
            fl["point"] * ev, fl["CI low"] * ev, fl["CI high"] * ev))

    print("\n### E[P&L] over 5 days at the POINT rate, by p and by q, paper broker (E[fills] x EV per fill)")
    if paper:
        print("| p | " + " | ".join("q=%.2f" % q for q in QGRID) + " |")
        print("|---|" + "---|" * len(QGRID))
        for L in PRICES:
            ff = paper[L] / QTY
            fills = E["point"] * ff
            print("| %.2f | %s |" % (L, " | ".join("%+.3f" % (fills * (QTY * (1 - q - L) - fee_at[L])) for q in QGRID)))
    print("\n### Loss if the barrier fails on every fill (the shared tail), four strikes x 30 x p, fee 0")
    for L in PRICES:
        print("  p=%.2f: four fills -> -$%.2f ; one fill -> -$%.2f" % (L, NSTRIKE * QTY * L, QTY * L))
    print("\n### Verdict inputs printed above: n(NO-taker steps on the four strikes) = %d; n(pinned-rung steps all) = %d; n(settled barrier months) = 0." % (k, len(pin)))


if __name__ == "__main__":
    main()
