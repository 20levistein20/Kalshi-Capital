#!/usr/bin/env python3
"""P7 KXEIACRUDEW history study, part (2): calibration by price band net of the taker fee, and the 10 pre-registered cells with loss-rate bounds.
Pre-registration: research/notes/p7-eia-history-2026-12-30.md (sections 2 (2) and 3). Run: python3 -I research/notes/code/p7_eia_hist_calib.py
Uses scripts/cell.py's own collect/events_of/score/fee (imported, not copied), so every cell here is the cell `scripts/cell.py` scores; the real CLI
output of each cell is saved beside it (p7_eia_hist_cells.sh). Quotes: 'hist' = hourly CANDLE closes (size 0), 'rec' = recorded 30-minute frames
(displayed size). The two are never pooled in a verdict. Read-only, deterministic."""
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import cell  # noqa: E402
from engine import panel  # noqa: E402
from scipy.stats import beta as beta_dist  # noqa: E402

DATA = ROOT / "data"
S = "KXEIACRUDEW"
HORIZ = (168, 72, 24, 6, 2)
BANDS = ((3, 15), (15, 35), (35, 65), (65, 85), (85, 97))
MAXSP = 10.0
CELLS = (("C1", 24, (3, 15), "yes"), ("C2", 24, (85, 97), "no"), ("C3", 24, (85, 97), "yes"), ("C4", 24, (3, 15), "no"),
         ("C5", 2, (3, 15), "yes"), ("C6", 2, (85, 97), "no"), ("C7", 2, (85, 97), "yes"), ("C8", 2, (3, 15), "no"),
         ("C9", 6, (3, 15), "yes"), ("C10", 6, (85, 97), "no"))
TRIED = 50


def rung_rows(picked, band, side):
    lo, hi = band
    out = []
    for (s, ev), rec in picked.items():
        rs = []
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > MAXSP + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            if not lo - 1e-9 <= mid < hi - 1e-9:
                continue
            net, size, px = cell.score(r, side)
            win = (1.0 - r["pay"]) if side == "no" else r["pay"]
            rs.append((px, win, net, size, mid, r["pay"]))
        if rs:
            out.append((rec["close"], ev, rs))
    return sorted(out, key=lambda x: x[0])


def week_nets(rr):
    return [(c, ev, sum(x[2] for x in rs) / len(rs)) for c, ev, rs in rr]


def cp_upper(k, n, conf=0.95):
    """One-sided Clopper-Pearson upper bound of a rate after k events in n."""
    if n == 0:
        return None
    if k >= n:
        return 1.0
    return float(beta_dist.ppf(conf, k + 1, n - k))


def cp_lower(k, n, conf=0.95):
    if n == 0 or k == 0:
        return 0.0 if n else None
    return float(beta_dist.ppf(1 - conf, k, n - k + 1))


def tstat(xs):
    return cell.stats(xs)["t"]


def line(label, nets):
    st = cell.stats(nets)
    h1, h2 = cell.halves(nets)
    return (f"{label:<12} weeks {st['n']:>2}  net {cell._c(st['mean'])}  t {cell._t(st['t'])}  losing weeks {st['lost']}  worst {cell._c(st['worst'], '{:+.1f}c')}  "
            f"halves {cell._c(h1)} / {cell._c(h2)}")


def main():
    results = cell.binary(panel.outcomes(DATA))
    windows = {f"w{h}": (float(h), float(h + 1)) for h in HORIZ}
    hist = cell.collect(panel.history_frames(DATA), results, [S], windows)
    rec = cell.collect(panel.frames(DATA), results, [S], windows)
    print("P7 KXEIACRUDEW history study, part 2: calibration by price band net of the taker fee  (pre-registration research/notes/p7-eia-history-2026-12-30.md)")
    print(f"cell.py machinery: one observation per rung at the NEWEST frame whose time to close is in [h, h+1] hours, both sides quoted, spread <= {MAXSP:g}c, band on the YES mid (low inclusive),")
    print("net = payout - price - taker fee (the 100-lot ceil of 0.07*p*(1-p), cell.py's), c per contract, held to settlement; nested rungs of a week = ONE bet (the week's mean).")
    print("hist = hourly CANDLE closing quotes (size unknown), rec = recorded frames (displayed size). Weeks are scored apart per source.\n")
    firstlast = {}
    for w in windows:
        for name, got in (("hist", hist), ("rec", rec)):
            cs = sorted(rec_["close"] for rec_ in got[w].values())
            firstlast[(name, w)] = (cs[0], cs[-1]) if cs else None
    for name in ("hist", "rec"):
        evs = sorted({ev for w in windows for (s, ev) in (hist if name == "hist" else rec)[w]})
        import time
        day = lambda t: time.strftime("%Y-%m-%d", time.gmtime(t))
        spans = [firstlast[(name, w)] for w in windows if firstlast[(name, w)]]
        print(f"  {name}: events with a frame in some window: {len(evs)}; first close day used {day(min(a for a, _ in spans)) if spans else 'n/a'}, last {day(max(b for _, b in spans)) if spans else 'n/a'}")
    print()

    # ------------------------------------------------------------------ 50-cell descriptive table
    print("== A. DESCRIPTIVE TABLE: 5 horizons x 5 bands x 2 sides = 50 look-cells (the 10 pre-registered cells are 10 of them; honest --tried = 50). No verdicts here.")
    print("   cell = side/band of the YES mid; weeks = events with a rung in the cell; rungs; mid = mean YES mid; YEShit = share of those rungs that settled YES; net = event-mean c/contract, t over weeks; lost = losing weeks")
    for src, got in (("hist (candle closes)", hist), ("rec (recorded frames)", rec)):
        print(f"-- {src}")
        print(f"   {'h':>4} {'band':>7} {'side':<4} {'weeks':>5} {'rungs':>5} {'mid':>6} {'YEShit':>6} {'net c':>7} {'t':>6} {'lost':>4}")
        for h in HORIZ:
            for band in BANDS:
                for side in ("yes", "no"):
                    rr = rung_rows(got[f"w{h}"], band, side)
                    if not rr:
                        continue
                    nets = [x for _, _, x in week_nets(rr)]
                    rungs = [x for _, _, rs in rr for x in rs]
                    st = cell.stats(nets)
                    print(f"   {h:>4} {band[0]:>3}-{band[1]:<3} {side:<4} {st['n']:>5} {len(rungs):>5} {sum(x[4] for x in rungs) / len(rungs):>6.1f} {sum(x[5] for x in rungs) / len(rungs):>6.2f} "
                          f"{cell._c(st['mean']):>7} {cell._t(st['t']):>6} {st['lost']:>4}")
    print()

    # ------------------------------------------------------------------ the 10 cells
    print("== B. THE 10 PRE-REGISTERED CELLS (number tried 10; cell.py --tried 50). Verdict rule (fixed before the run): not evidence < 8 weeks; null = mean <= 0 or t < 2.0 (8+ weeks);")
    print("   unproven = 8-19 weeks, mean > 0, t >= 2.0, both halves > 0; holds = >= 20 weeks, mean > 0, t >= 2.8, both halves > 0. NO CELL CAN HOLD: at most 14 candle weeks exist.")
    verdicts = {}
    for cid, h, band, side in CELLS:
        rr_h = rung_rows(hist[f"w{h}"], band, side)
        rr_r = rung_rows(rec[f"w{h}"], band, side)
        wh = week_nets(rr_h)
        wr = week_nets(rr_r)
        nets = [x for _, _, x in wh]
        st = cell.stats(nets)
        h1, h2 = cell.halves(nets)
        rungs = [x for _, _, rs in rr_h for x in rs]
        # cross-check against cell.events_of (the function scripts/cell.py itself uses)
        ev_cell = [e for e in cell.events_of(hist[f"w{h}"], band, side, MAXSP)]
        agree = len(ev_cell) == len(nets) and all(abs(a["net"] - b) < 1e-9 for a, b in zip(ev_cell, nets))
        if st["n"] < 8:
            v = "not evidence"
        elif st["mean"] <= 0 or st["t"] is None or st["t"] < 2.0:
            v = "null"
        elif h1 is not None and h2 is not None and h1 > 0 and h2 > 0:
            v = "unproven" if st["n"] < 20 else ("holds" if st["t"] >= 2.8 else "null")
        else:
            v = "null (one half only)"
        verdicts[cid] = v
        mixed = nets + [x for _, _, x in wr]
        print(f"\n{cid}: h {h}-{h + 1} h before the close, buy {side.upper()} on YES mid {band[0]}-{band[1]}c   [cell.events_of cross-check: {'IDENTICAL' if agree else '!!! DIFFERS'}]")
        if rungs:
            px = sum(x[0] for x in rungs) / len(rungs)
            win = sum(x[1] for x in rungs) / len(rungs)
            from engine.fees import kalshi_fee
            fee = sum(kalshi_fee(x[0], 100, 1.0) / 100.0 for x in rungs) / len(rungs)
            print(f"   hist rungs {len(rungs)} in {st['n']} weeks: mean price paid {px * 100:.1f}c + fee {fee * 100:.2f}c = break-even win rate {(px + fee) * 100:.1f}%; observed win rate {win * 100:.1f}% (rung level; rungs of a week are not independent)")
        print("   " + line("hist weeks", nets))
        kk = st["lost"]
        ub = cp_upper(kk, st["n"])
        print(f"   losing weeks {kk} of {st['n']}: one-sided 95% upper bound on the losing-week rate {('n/a' if ub is None else format(ub, '.1%'))}"
              + ("" if kk else f" (rule of three form 1 - 0.05^(1/n) = {1 - 0.05 ** (1 / st['n']):.1%})" if st['n'] else ""))
        if rungs:
            be = px + fee
            wins = sum(1 for x in nets if x > 0)
            lo_w, hi_w = cp_lower(wins, st["n"]), cp_upper(wins, st["n"])
            msg = (f"   week-level win rate {wins}/{st['n']}: one-sided 95% bounds [{lo_w * 100:.1f}%, {hi_w * 100:.1f}%] vs break-even {be * 100:.1f}% -> "
                   + ("lower bound ABOVE break-even" if lo_w > be else "upper bound BELOW break-even (loses)" if hi_w < be else "break-even NOT excluded (cannot tell from fair pricing)"))
            if wins == st["n"] and be < 1:
                msg += f"; zero losses would need {math.log(0.05) / math.log(be):.0f} weeks in a row to clear it"
            print(msg)
        print("   weeks: " + "; ".join(f"{ev.split('-')[1]} {x:+.1f}c x{len(rs)}" for (c, ev, x), (_, _, rs) in zip(wh, rr_h)))
        if wr:
            print("   rec weeks (recorded frames, size shown): " + "; ".join(f"{ev.split('-')[1]} {x:+.1f}c x{len(rs)} size med {sorted(r[3] for r in rs)[len(rs) // 2]:.0f}" for (c, ev, x), (_, _, rs) in zip(wr, rr_r)))
        print("   " + line("MIXED hist+rec", mixed) + "   (labelled mixed: NOT the verdict pool)")
        print(f"   VERDICT {cid}: {v.upper()} ({st['n']} candle weeks, t {cell._t(st['t'])}, mean {cell._c(st['mean'])}, halves {cell._c(h1)} / {cell._c(h2)}, "
              f"{kk} losing; bound {('n/a' if ub is None else format(ub, '.1%'))})")
    print("\n== C. SUMMARY OF VERDICTS: " + ", ".join(f"{k} {v}" for k, v in verdicts.items()))


if __name__ == "__main__":
    main()
