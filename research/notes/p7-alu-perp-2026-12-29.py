#!/usr/bin/env python3
"""P7 quant: a measured study of the KXALUMINUMPERP perp (hourly candles), pre-registered in
research/notes/p7-alu-perp-2026-12-29.prereg.txt (printed first in the output).

Reads data only through engine.panel (candles, frames) and json read of data/meta/perp_tape.json and perp_bars.json.
Deterministic: numpy default_rng with fixed seeds, no wall clock, no set iteration over strings.
Run:  python3 -I research/notes/p7-alu-perp-2026-12-29.py > research/notes/p7-alu-perp-2026-12-29.out.txt
"""
import json
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

from engine import panel  # noqa: E402

DATA = str(ROOT / "data")
SEED = 20261229
B = 2000
LS = (6, 24, 72)
ALU, CU, AU = "KXALUMINUMPERP", "KXCOPPERPERP", "KXGOLDPERP"
NAN = float("nan")


def fmt_ts(t):
    return time.strftime("%a %Y-%m-%d %H:%M", time.gmtime(t))


def hdr(s):
    print()
    print("=" * 118)
    print(s)
    print("=" * 118)


# ------------------------------------------------------------------------------------------------ data
class Inst:
    def __init__(self, rows):
        self.ts = np.array([int(r[0]) for r in rows], dtype=np.int64)
        self.o = np.array([r[1] for r in rows], dtype=float)
        self.h = np.array([r[2] for r in rows], dtype=float)
        self.l = np.array([r[3] for r in rows], dtype=float)
        self.c = np.array([r[4] for r in rows], dtype=float)
        self.n = len(rows)
        self.idx = {int(t): i for i, t in enumerate(self.ts)}
        r = np.full(self.n, np.nan)
        for i in range(1, self.n):
            if self.ts[i] - self.ts[i - 1] == 3600:
                r[i] = math.log(self.c[i] / self.c[i - 1])
        self.ret = r  # log return of bar i vs bar i-1 (nan if not contiguous)

    def contiguous(self, i, j):
        """bars i..j (i <= j) all exist and are contiguous."""
        return 0 <= i <= j < self.n and self.ts[j] - self.ts[i] == (j - i) * 3600


# ------------------------------------------------------------------------------------------------ statistics
def sb_index(rng, n, L, nb):
    """Stationary bootstrap (Politis-Romano), circular, mean block length L: (nb, n) index matrix."""
    p = 1.0 / L
    ar = np.arange(n)
    new = rng.random((nb, n)) < p
    new[:, 0] = True
    starts = rng.integers(0, n, size=(nb, n))
    pos = np.where(new, ar, 0)
    last = np.maximum.accumulate(pos, axis=1)
    base = np.take_along_axis(starts, last, axis=1)
    return (base + ar - last) % n


def vr_batch(X, qs):
    """X: (nb, T) returns. Lo-MacKinlay VR(q) with small-sample correction, and rho1. Returns dict."""
    T = X.shape[1]
    mu = X.mean(axis=1, keepdims=True)
    s1 = ((X - mu) ** 2).sum(axis=1) / (T - 1)
    cs = np.concatenate([np.zeros((X.shape[0], 1)), np.cumsum(X, axis=1)], axis=1)
    out = {}
    for q in qs:
        rq = cs[:, q:] - cs[:, :-q]
        m = q * (T - q + 1) * (1.0 - q / T)
        out[q] = ((rq - q * mu) ** 2).sum(axis=1) / m / s1
    d = X - mu
    out["rho1"] = (d[:, :-1] * d[:, 1:]).sum(axis=1) / (d ** 2).sum(axis=1)
    return out


def tstats(x, days):
    """mean, iid t, UTC-day-clustered t, conservative t (smaller magnitude, sign of the mean)."""
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 2:
        return (x.mean() if n else NAN), NAN, NAN, NAN
    m = x.mean()
    sd = x.std(ddof=1)
    t_iid = m / (sd / math.sqrt(n)) if sd > 0 else NAN
    days = np.asarray(days)
    d = x - m
    g = 0.0
    for u in np.unique(days):
        g += d[days == u].sum() ** 2
    se = math.sqrt(g) / n
    t_cl = m / se if se > 0 else NAN
    if math.isnan(t_iid) or math.isnan(t_cl):
        return m, t_iid, t_cl, NAN
    tc = min(abs(t_iid), abs(t_cl)) * (1 if m >= 0 else -1)
    return m, t_iid, t_cl, tc


ROWS = []  # every rule row (for the verdict)


def rule_row(name, entry, gross, days, half, wall, fam):
    """gross: per-trade directional gross bp; half: 1/2 per trade. Appends and returns the row."""
    gross = np.asarray(gross, dtype=float)
    days = np.asarray(days)
    half = np.asarray(half)
    net = gross - wall
    r = {"name": name, "entry": entry, "fam": fam, "n": len(gross)}
    r["n1"] = int((half == 1).sum())
    r["n2"] = int((half == 2).sum())
    r["gross"] = gross.mean() if len(gross) else NAN
    r["sd"] = gross.std(ddof=1) if len(gross) > 1 else NAN
    for tag, mask in (("", np.ones(len(gross), bool)), ("1", half == 1), ("2", half == 2)):
        if mask.sum():
            m, ti, tc, t = tstats(net[mask], days[mask])
        else:
            m, ti, tc, t = NAN, NAN, NAN, NAN
        r["net" + tag] = m
        r["t" + tag] = t
    ok = (entry in ("C", "clock") and r["n"] > 0 and r["net"] > 0 and r["net1"] > 0 and r["net2"] > 0
          and r["t1"] >= 3 and r["t2"] >= 3 and r["n1"] >= 30 and r["n2"] >= 30)
    r["pass"] = bool(ok)
    ROWS.append(r)
    return r


def print_rule_header():
    print(f"{'rule':<40}{'E':<6}{'n':>5}{'n1':>5}{'n2':>5}{'gross':>8}{'net':>8}{'net1':>8}{'net2':>8}"
          f"{'t':>7}{'t1':>7}{'t2':>7}  pass")


def print_rule(r):
    print(f"{r['name']:<40}{r['entry']:<6}{r['n']:>5}{r['n1']:>5}{r['n2']:>5}{r['gross']:>8.1f}{r['net']:>8.1f}"
          f"{r['net1']:>8.1f}{r['net2']:>8.1f}{r['t']:>7.2f}{r['t1']:>7.2f}{r['t2']:>7.2f}  {'PASS' if r['pass'] else '-'}")


def run_rule(ins, sig, H, entry):
    """sig[i] in {-1,0,1}: signal known at the close of bar i (ts_end[i]). Entry model C: fill at close of bar i+1,
    exit at close of bar i+1+H. Entry model O: fill at open of bar i+1, exit at close of bar i+H.
    One position at a time. Returns list of (signal ts, entry ts, directional gross bp)."""
    out = []
    busy_until = -1
    n = ins.n
    for i in range(n):
        d = sig[i]
        if d == 0:
            continue
        if entry == "C":
            e_idx, x_idx, e_ts = i + 1, i + 1 + H, int(ins.ts[i]) + 3600
        else:
            e_idx, x_idx, e_ts = i + 1, i + H, int(ins.ts[i])
        if x_idx >= n or not ins.contiguous(i, x_idx):
            continue
        if e_ts < busy_until:
            continue
        px_e = ins.c[e_idx] if entry == "C" else ins.o[e_idx]
        px_x = ins.c[x_idx]
        out.append((int(ins.ts[i]), e_ts, d * math.log(px_x / px_e) * 1e4))
        busy_until = int(ins.ts[x_idx])
    return out


def rows_from_trades(name, tr, wall, split, fam, entry):
    if tr:
        gross = [t[2] for t in tr]
        days = [t[1] // 86400 for t in tr]
        half = [1 if t[0] <= split else 2 for t in tr]
    else:
        gross, days, half = [], [], []
    return rule_row(name, entry, gross, days, half, wall, fam)


# ------------------------------------------------------------------------------------------------ main
def main():
    print((HERE / "p7-alu-perp-2026-12-29.prereg.txt").read_text())
    cand = panel.perp_candles(DATA)
    A, C, G = Inst(cand[ALU]), Inst(cand[CU]), Inst(cand[AU])
    first_ts, last_ts = int(A.ts[0]), int(A.ts[-1])
    split = (first_ts + last_ts) // 2

    # ---------------------------------------------------------------- 0. sample and costs
    hdr("0. SAMPLE AND COST WALL")
    segs = []
    s0 = 0
    for i in range(1, A.n):
        if A.ts[i] - A.ts[i - 1] != 3600:
            segs.append((s0, i - 1))
            s0 = i
    segs.append((s0, A.n - 1))
    closures = []
    for i in range(1, A.n):
        gap = int(A.ts[i] - A.ts[i - 1])
        if gap != 3600:
            closures.append((i - 1, i, gap // 3600))
    longc = [c for c in closures if c[2] >= 24]
    shortc = [c for c in closures if c[2] < 24]
    r_all = A.ret[~np.isnan(A.ret)]
    nbars_days = {}
    for t in A.ts:
        nbars_days[int((t - 3600) // 86400)] = nbars_days.get(int((t - 3600) // 86400), 0) + 1
    print(f"{ALU} candles: n bars = {A.n}, first ts_end {fmt_ts(first_ts)}, last ts_end {fmt_ts(last_ts)} UTC")
    print(f"halves split at {fmt_ts(split)} UTC (midpoint of first and last candle); bars in half 1 = "
          f"{int((A.ts <= split).sum())}, half 2 = {int((A.ts > split).sum())}")
    print(f"contiguous segments = {len(segs)}; hourly returns = {len(r_all)} (half 1 "
          f"{int(np.sum(~np.isnan(A.ret) & (A.ts <= split)))}, half 2 {int(np.sum(~np.isnan(A.ret) & (A.ts > split)))})")
    print(f"closures (gaps > 1 h) = {len(closures)}: LONG (>= 24 h) = {len(longc)}, SHORT (< 24 h) = {len(shortc)}")
    print(f"UTC days with >= 12 bars = {sum(1 for v in nbars_days.values() if v >= 12)}; independent non-overlapping 24 h "
          f"windows of the gap-free return stream = {len(r_all) // 24}")
    print(f"hourly return sd = {r_all.std(ddof=1) * 1e4:.1f} bp, mean |r| = {np.abs(r_all).mean() * 1e4:.1f} bp, "
          f"mean r = {r_all.mean() * 1e4:.3f} bp")
    dop = [abs(math.log(A.o[i] / A.c[i - 1])) * 1e4 for i in range(1, A.n) if A.ts[i] - A.ts[i - 1] == 3600]
    print(f"|open_i / close_(i-1) - 1| over contiguous bars: median {np.median(dop):.1f} bp, mean {np.mean(dop):.1f} bp "
          f"(the O and C entry models differ by about this much)")
    print("closures list (pre = last bar before, F = first bar after; closed hours = gap - 1):")
    for (p, f, g) in closures:
        print(f"  {fmt_ts(A.ts[p])} -> {fmt_ts(A.ts[f])}  gap {g:>3d} h  ({'LONG' if g >= 24 else 'SHORT'})")

    sp = {ALU: [], CU: [], AU: []}
    nfr = 0
    nfine = 0
    for fr in panel.frames(DATA, fine=True):
        nfr += 1
        nfine += 1 if fr.get("fine") else 0
        for t in sp:
            q = (fr.get("perps") or {}).get("P:" + t)
            if q and q.get("open") and q.get("bid") and q.get("ask") and q["ask"] > q["bid"]:
                sp[t].append((q["ask"] - q["bid"]) / ((q["ask"] + q["bid"]) / 2) * 1e4)
    walls = {}
    for t in sp:
        a = np.array(sp[t])
        walls[t] = 24.0 + float(np.median(a))
        print(f"frames (panel.frames fine=True; {nfr} frames, {nfine} fine): {t}: open-book samples {len(a)}, spread bp of mid: "
              f"median {np.median(a):.2f}, mean {a.mean():.2f}, p90 {np.percentile(a, 90):.2f}  -> WALL = 24 + median = {walls[t]:.2f} bp")
    tape = json.load(open(Path(DATA) / "meta" / "perp_tape.json"))
    sp_t = tape.get("_spread", {}).get(ALU)
    last_px = [r for r in tape[ALU] if r[3]][-1][3]
    print(f"cross-check: data/meta/perp_tape.json _spread[{ALU}] = {sp_t} $ on last {last_px} -> {sp_t / last_px * 1e4:.2f} bp "
          f"(ledger's last open-book spread, one number)")
    tq = [(r[2] - r[1]) / ((r[2] + r[1]) / 2) * 1e4 for r in tape[ALU] if r[1] and r[2] and r[2] > r[1]]
    print(f"cross-check: 24 h tape ({len(tq)} ticks with bid<ask, includes shut-book ticks if any): median {np.median(tq):.2f} bp")
    wall_a, wall_c = walls[ALU], walls[CU]
    print(f"WALL used: aluminium {wall_a:.2f} bp, copper {wall_c:.2f} bp (round trip, taker both sides)")

    for nm, ins in (("copper", C), ("gold", G)):
        gaps = [int(ins.ts[i] - ins.ts[i - 1]) // 3600 for i in range(1, ins.n) if ins.ts[i] >= first_ts and ins.ts[i] - ins.ts[i - 1] != 3600]
        print(f"{nm} perp candles since {fmt_ts(first_ts)}: gaps > 1 h = {len(gaps)}, of which >= 24 h = {sum(1 for g in gaps if g >= 24)}, "
              f"< 24 h = {sum(1 for g in gaps if g < 24)} (gap hours: {sorted(set(gaps))})")

    # ---------------------------------------------------------------- 1a. variance ratios
    hdr("1a. VARIANCE RATIOS AND AUTOCORRELATION (gap-free concatenated hourly returns, closures removed)")
    qs = (2, 4, 8, 24)
    T = len(r_all)
    pt = vr_batch(r_all[None, :], qs)
    # within-segment-only point estimate
    mu = r_all.mean()
    s1 = ((r_all - mu) ** 2).sum() / (T - 1)
    runs = []
    cur = []
    for i in range(A.n):
        if not np.isnan(A.ret[i]):
            cur.append(A.ret[i])
        else:
            if cur:
                runs.append(np.array(cur))
            cur = []
    if cur:
        runs.append(np.array(cur))
    within = {}
    for q in qs:
        vals = []
        for rr in runs:
            if len(rr) >= q:
                cs = np.concatenate([[0], np.cumsum(rr)])
                vals.extend(((cs[q:] - cs[:-q] - q * mu) ** 2 / q).tolist())
        within[q] = (np.mean(vals) / s1, len(vals))
    print(f"T = {T} returns; mean {mu * 1e4:.3f} bp; sd {math.sqrt(s1) * 1e4:.2f} bp; segments of returns = {len(runs)}")
    boots = {}
    for L in LS:
        rng = np.random.default_rng(SEED + L)
        idx = sb_index(rng, T, L, B)
        boots[L] = vr_batch(r_all[idx], qs)
    print(f"{'stat':<8}{'point':>8}{'in-seg only (n win)':>22}" + "".join(f"{'CI95 L=' + str(L):>24}" for L in LS) + "  excludes null (L=6/24/72)")
    for key in list(qs) + ["rho1"]:
        null = 0.0 if key == "rho1" else 1.0
        flags = []
        cis = []
        for L in LS:
            lo, hi = np.percentile(boots[L][key], [2.5, 97.5])
            cis.append(f"[{lo:7.3f},{hi:7.3f}]")
            flags.append("Y" if (lo > null or hi < null) else "N")
        pv = pt[key][0]
        w = f"{within[key][0]:.3f} ({within[key][1]})" if key != "rho1" else "-"
        name = f"VR({key})" if key != "rho1" else "rho1"
        print(f"{name:<8}{pv:>8.3f}{w:>22}" + "".join(f"{c:>24}" for c in cis) + "  " + "/".join(flags))
    print("(null: VR = 1, rho1 = 0. rho1 and VR on closure-free returns; trade-price candles carry bid-ask bounce, which pushes rho1 negative"
          " without being capturable.)")
    se_rho = 1 / math.sqrt(T)
    print(f"iid band for rho1: +-{1.96 * se_rho:.3f}")

    # ---------------------------------------------------------------- 1a. rules on last-q-hour return
    hdr("1a-RULE. FOLLOW / FADE the sign of the last q-hour return, hold q hours (net of wall %.1f bp)" % wall_a)
    print_rule_header()
    for q in (1, 4, 24):
        sg = np.zeros(A.n, dtype=int)
        for i in range(q, A.n):
            if A.contiguous(i - q, i):
                v = math.log(A.c[i] / A.c[i - q])
                sg[i] = 1 if v > 0 else (-1 if v < 0 else 0)
        for entry in ("C", "O"):
            for dname, dm in (("FOLLOW", 1), ("FADE", -1)):
                tr = run_rule(A, sg * dm, q, entry)
                print_rule(rows_from_trades(f"H1a q={q}h hold {q}h {dname}", tr, wall_a, split, "H1a-RULE", entry))

    # ---------------------------------------------------------------- 1b. reopen gaps
    hdr("1b. CLOSURES AND REOPEN GAPS (bp, log). pre = last bar before the closure, F = first bar after")
    print("G_open = ln(o_F / c_pre) (first print vs last print); G_close = ln(c_F / c_pre); cu/au = copper/gold perp move over the same window")
    print("(ln c(ts_F) / c(ts_pre), exact candle timestamps); r1..r4 = ln(c_(F+h) / c_F), h hours after F (descriptive, c_F is NOT a fill).")
    events = {"LONG": [], "SHORT": []}
    for (p, f, g) in closures:
        e = {"p": p, "f": f, "g": g}
        e["Go"] = math.log(A.o[f] / A.c[p]) * 1e4
        e["Gc"] = math.log(A.c[f] / A.c[p]) * 1e4
        for nm, ins in (("cu", C), ("au", G)):
            a, b = ins.idx.get(int(A.ts[p])), ins.idx.get(int(A.ts[f]))
            e[nm] = math.log(ins.c[b] / ins.c[a]) * 1e4 if (a is not None and b is not None) else NAN
        for h in (1, 2, 3, 4):
            e["r%d" % h] = math.log(A.c[f + h] / A.c[f]) * 1e4 if A.contiguous(f, f + h) else NAN
        events["LONG" if g >= 24 else "SHORT"].append(e)
    for stratum in ("LONG", "SHORT"):
        ev = events[stratum]
        print(f"\n-- {stratum} closures: n = {len(ev)}")
        print(f"{'pre ts_end':<22}{'F ts_end':<22}{'gap_h':>6}{'G_open':>9}{'G_close':>9}{'cu':>9}{'au':>9}"
              f"{'r1':>8}{'r2':>8}{'r3':>8}{'r4':>8}")
        for e in ev:
            print(f"{fmt_ts(A.ts[e['p']]):<22}{fmt_ts(A.ts[e['f']]):<22}{e['g']:>6d}{e['Go']:>9.1f}{e['Gc']:>9.1f}{e['cu']:>9.1f}{e['au']:>9.1f}"
                  f"{e['r1']:>8.1f}{e['r2']:>8.1f}{e['r3']:>8.1f}{e['r4']:>8.1f}")
        if not ev:
            continue
        Gc = np.array([e["Gc"] for e in ev])
        Go = np.array([e["Go"] for e in ev])
        cu = np.array([e["cu"] for e in ev])
        au = np.array([e["au"] for e in ev])
        print(f"mean G_open {Go.mean():.1f}, mean G_close {Gc.mean():.1f}, mean |G_close| {np.abs(Gc).mean():.1f} bp (wall {wall_a:.1f}); "
              f"share |G_close| > wall: {np.mean(np.abs(Gc) > wall_a):.2f}; first-bar own move mean (G_close-G_open) {np.mean(Gc - Go):.1f}")
        for nm, v in (("copper", cu), ("gold", au)):
            ok = ~np.isnan(v)
            n = int(ok.sum())
            if n >= 4:
                x, y = Gc[ok], v[ok]
                rho = np.corrcoef(x, y)[0, 1]
                rng = np.random.default_rng(SEED + 7)
                ii = rng.integers(0, n, size=(B, n))
                X, Y = x[ii], y[ii]
                xm, ym = X.mean(1, keepdims=True), Y.mean(1, keepdims=True)
                den = np.sqrt(((X - xm) ** 2).sum(1) * ((Y - ym) ** 2).sum(1))
                with np.errstate(invalid="ignore", divide="ignore"):
                    cc = ((X - xm) * (Y - ym)).sum(1) / den
                cc = cc[~np.isnan(cc)]
                lo, hi = np.percentile(cc, [2.5, 97.5])
                diff = x - y
                print(f"  vs {nm}: n = {n}, mean move {y.mean():.1f} bp (mean |.| {np.abs(y).mean():.1f}), corr(G_close, {nm}) = {rho:.2f} "
                      f"[{lo:.2f}, {hi:.2f}] (event bootstrap), mean(G_close - {nm}) = {diff.mean():.1f} bp, sd {diff.std(ddof=1):.1f}, "
                      f"mean |G_close - {nm}| {np.abs(diff).mean():.1f}")
            else:
                print(f"  vs {nm}: n = {n} (too few)")
        print("  descriptive follow-through c_F -> c_(F+h) (NOT tradable: c_F built the signal): mean of sign(G_close) * r_h, bp")
        print(f"  (closures with G_close exactly 0 have no direction and are left out; G_open == 0.0 exactly in "
              f"{sum(1 for e in ev if e['Go'] == 0.0)} of {len(ev)}: the first bar's open is then the carried previous close)")
        for h in (1, 2, 3, 4):
            v = np.array([np.sign(e["Gc"]) * e["r%d" % h] for e in ev if e["Gc"] != 0.0])
            v = v[~np.isnan(v)]
            if len(v) >= 2:
                print(f"    h={h}: n = {len(v)}, mean {v.mean():+.1f} bp (+ continues, - reverts), t = {v.mean() / (v.std(ddof=1) / math.sqrt(len(v))):.2f}, "
                      f"continued in {int((v > 0).sum())}/{len(v)}")

    hdr("1b-RULE. Reopen continuation / reversion rules (signal bar = F, entry per D5), net of wall %.1f bp; n is small by construction" % wall_a)
    print_rule_header()
    for stratum in ("LONG", "SHORT"):
        ev = events[stratum]
        for h in (1, 2, 4):
            sg = np.zeros(A.n, dtype=int)
            sg_rel = np.zeros(A.n, dtype=int)
            for e in ev:
                s = 1 if e["Gc"] > 0 else (-1 if e["Gc"] < 0 else 0)
                sg[e["f"]] = s
                if stratum == "LONG" and not math.isnan(e["cu"]):
                    d = e["Gc"] - e["cu"]
                    sg_rel[e["f"]] = 1 if d > 0 else (-1 if d < 0 else 0)
            for entry in ("C", "O"):
                for dname, dm in (("FOLLOW", 1), ("FADE", -1)):
                    tr = run_rule(A, sg * dm, h, entry)
                    print_rule(rows_from_trades(f"H1b-CONT {stratum} h={h} {dname}", tr, wall_a, split, "H1b-CONT", entry))
                if stratum == "LONG":
                    for dname, dm in (("FOLLOW", 1), ("FADE", -1)):
                        tr = run_rule(A, sg_rel * dm, h, entry)
                        print_rule(rows_from_trades(f"H1b-REL  {stratum} h={h} {dname}", tr, wall_a, split, "H1b-REL", entry))
    print("(REL direction = sign of the aluminium gap in excess of copper's; FOLLOW trades the excess further, FADE trades it back.)")

    # cross-check with the 30-min bars of the ledger (LONG closures that the bars cover on both sides)
    bars = json.load(open(Path(DATA) / "meta" / "perp_bars.json"))[ALU]
    print("\nCross-check of LONG closures against data/meta/perp_bars.json (30-min [slot start, mid, ref, spread, open]; bars start "
          + fmt_ts(bars[0][0]) + "):")
    nchk = 0
    for e in events["LONG"]:
        t_pre, t_f = int(A.ts[e["p"]]), int(A.ts[e["f"]])
        pre_b = [b for b in bars if b[4] == 1 and b[0] + 1800 <= t_pre]
        post_b = [b for b in bars if b[4] == 1 and b[0] >= t_pre]
        if pre_b and post_b and pre_b[-1][0] >= t_pre - 3600:
            b0, b1 = pre_b[-1], post_b[0]
            nchk += 1
            print(f"  closure ending {fmt_ts(t_f)}: last open bar {fmt_ts(b0[0])} mid {b0[1]} spread {b0[3]:.4f}, first open bar "
                  f"{fmt_ts(b1[0])} mid {b1[1]} spread {b1[3]:.4f} -> {math.log(b1[1] / b0[1]) * 1e4:+.1f} bp; candles: "
                  f"G_open {e['Go']:+.1f}, G_close {e['Gc']:+.1f} bp")
    if nchk == 0:
        print("  none covered")

    # ---------------------------------------------------------------- 1c. time of day
    hdr("1c. HOUR OF DAY (UTC, by bar start), clock rule: fill = open of the first bar of the block, exit = close of the last bar")
    print(f"gross = mean ln(c_last/o_first) in bp for LONG; net of the better direction = |mean| - wall ({wall_a:.1f} bp). halves split {fmt_ts(split)}.")
    tod_best = []
    for w in (1, 4, 8):
        print(f"\n-- block width w = {w} h")
        print(f"{'bin(UTC)':<10}{'n':>5}{'mean':>8}{'sd':>8}{'t':>7}{'n1':>5}{'mean1':>8}{'t1':>7}{'n2':>5}{'mean2':>8}{'t2':>7}{'|mean|-wall':>13}")
        blocks = {}
        for i in range(A.n):
            sh = int(((A.ts[i] - 3600) % 86400) // 3600)
            if sh % w != 0:
                continue
            j = i + w - 1
            if not A.contiguous(i, j):
                continue
            g = math.log(A.c[j] / A.o[i]) * 1e4
            blocks.setdefault(sh // w, []).append((int(A.ts[i]), (int(A.ts[i]) - 3600) // 86400, g))
        for b in sorted(blocks):
            bl = blocks[b]
            g = np.array([x[2] for x in bl])
            half = np.array([1 if x[0] <= split else 2 for x in bl])
            day = np.array([x[1] for x in bl])
            n = len(g)
            sd = g.std(ddof=1)
            t = g.mean() / (sd / math.sqrt(n))
            parts = []
            for hh in (1, 2):
                gg = g[half == hh]
                if len(gg) >= 2:
                    parts.append((len(gg), gg.mean(), gg.mean() / (gg.std(ddof=1) / math.sqrt(len(gg)))))
                else:
                    parts.append((len(gg), NAN, NAN))
            label = f"{b * w:02d}-{(b * w + w) % 24:02d}"
            print(f"{label:<10}{n:>5}{g.mean():>8.1f}{sd:>8.1f}{t:>7.2f}{parts[0][0]:>5}{parts[0][1]:>8.1f}{parts[0][2]:>7.2f}"
                  f"{parts[1][0]:>5}{parts[1][1]:>8.1f}{parts[1][2]:>7.2f}{abs(g.mean()) - wall_a:>13.1f}")
            for dname, dm in (("LONG", 1), ("SHORT", -1)):
                tod_best.append(rule_row(f"H1c TOD w={w} {label} {dname}", "clock", dm * g, day, half, wall_a, "H1c-TOD"))
        nbin = 24 // w
        g_all = np.array([x[2] for bb in sorted(blocks) for x in blocks[bb]])
        hr_all = np.array([bb for bb in sorted(blocks) for _ in blocks[bb]])

        def maxt(h_arr, g_all=g_all, nbin=nbin):
            cnt = np.bincount(h_arr, minlength=nbin).astype(float)
            s_ = np.bincount(h_arr, weights=g_all, minlength=nbin)
            s2 = np.bincount(h_arr, weights=g_all ** 2, minlength=nbin)
            m = s_ / cnt
            var = (s2 - cnt * m ** 2) / (cnt - 1)
            tt = m / np.sqrt(var / cnt)
            return np.abs(tt).max(), int(np.abs(tt).argmax())

        obs, ob = maxt(hr_all)
        rng = np.random.default_rng(SEED + 11 + w)
        cnt_ge = 0
        for _ in range(B):
            if maxt(rng.permutation(hr_all))[0] >= obs:
                cnt_ge += 1
        tag = "PRE-REGISTERED" if w == 1 else "added after seeing the table, not pre-registered, not in the verdict"
        print(f"permutation family check (w={w}, labels shuffled, B={B}; {tag}): observed max|t| over {nbin} bins = {obs:.2f} at "
              f"{ob * w:02d}h UTC, {cnt_ge} of {B} permutations reached it, p = {(cnt_ge + 1) / (B + 1):.4f}")
    top = max(tod_best, key=lambda r: r["gross"])
    print(f"\nlargest directional gross over {len(tod_best)} TOD rows: {top['name']}  gross {top['gross']:.1f} bp vs wall {wall_a:.1f} bp (n {top['n']})")
    # post-hoc arithmetic on the two largest effects (NOT a tested rule, not in the verdict)
    gl = np.array([x[2] for x in blocks[2]])  # w = 8 blocks, bin 2 = 16-00 (last w of the loop)
    gs = np.array([x[2] for x in blocks[0]])  # bin 0 = 00-08
    print(f"post-hoc arithmetic, NOT a tested rule: long 16-00 UTC ({gl.mean():+.1f} bp) then short 00-08 UTC ({-gs.mean():+.1f} bp) each day = "
          f"{gl.mean() - gs.mean():.1f} bp gross per day; it needs 4 fills per day = 2 round trips = {2 * wall_a:.1f} bp of wall.")
    print("TOD rule rows (net of wall) with net > 0 in the whole sample:")
    print_rule_header()
    k = 0
    for r in tod_best:
        if r["net"] > 0:
            print_rule(r)
            k += 1
    if k == 0:
        print("  none")
    print("TOD rule rows: the 5 with the highest mean net (all printed with their t and halves):")
    print_rule_header()
    for r in sorted(tod_best, key=lambda r: -r["net"])[:5]:
        print_rule(r)

    # ---------------------------------------------------------------- 2. lead-lag
    hdr("2. CROSS-CORRELATION OF HOURLY RETURNS, COPPER vs ALUMINIUM (pairs at exact lag; stationary bootstrap CI)")
    rA = {int(A.ts[i]): A.ret[i] for i in range(A.n) if not np.isnan(A.ret[i])}
    rC = {int(C.ts[i]): C.ret[i] for i in range(C.n) if not np.isnan(C.ret[i])}
    print(f"aluminium returns {len(rA)}, copper returns {len(rC)}, common ts {len([t for t in rA if t in rC])}")
    print(f"{'pair':<26}{'k':>3}{'n':>6}{'corr':>8}{'iid band':>10}" + "".join(f"{'CI95 L=' + str(L):>20}" for L in LS)
          + f"{'excl0':>9}{'beta':>8}{'beta*E|x| bp':>14}")
    xc_rows = []
    for (lead, foll, rl, rf, lname) in ((CU, ALU, rC, rA, "cu(t-k) -> alu(t)"), (ALU, CU, rA, rC, "alu(t-k) -> cu(t)")):
        for k in range(0, 7):
            ts_ok = sorted(t for t in rf if (t - 3600 * k) in rl)
            x = np.array([rl[t - 3600 * k] for t in ts_ok])
            y = np.array([rf[t] for t in ts_ok])
            n = len(x)
            rho = np.corrcoef(x, y)[0, 1]
            beta = np.cov(x, y, ddof=1)[0, 1] / x.var(ddof=1)
            cis = []
            flags = []
            for L in LS:
                rng = np.random.default_rng(SEED + 100 * L + k + (0 if lead == CU else 50))
                ii = sb_index(rng, n, L, B)
                X, Y = x[ii], y[ii]
                xm, ym = X.mean(1, keepdims=True), Y.mean(1, keepdims=True)
                cc = ((X - xm) * (Y - ym)).sum(1) / np.sqrt(((X - xm) ** 2).sum(1) * ((Y - ym) ** 2).sum(1))
                lo, hi = np.percentile(cc, [2.5, 97.5])
                cis.append(f"[{lo:6.3f},{hi:6.3f}]")
                flags.append("Y" if (lo > 0 or hi < 0) else "N")
            xc_rows.append((lname, k, n, rho, flags))
            print(f"{lname:<26}{k:>3}{n:>6}{rho:>8.3f}{'+-%.3f' % (1.96 / math.sqrt(n)):>10}" + "".join(f"{c:>20}" for c in cis)
                  + f"{'/'.join(flags):>9}{beta:>8.3f}{abs(beta) * np.abs(x).mean() * 1e4:>14.1f}")
    nk = [r for r in xc_rows if r[1] >= 1]
    print(f"lags k = 1..6 (12 correlations): excluding 0 at L=6/24/72 respectively: "
          f"{sum(1 for r in nk if r[4][0] == 'Y')}/{sum(1 for r in nk if r[4][1] == 'Y')}/{sum(1 for r in nk if r[4][2] == 'Y')}; "
          f"expected by chance at 95% = 0.6 of 12")
    print(f"max |corr| over k=1..6: {max(abs(r[3]) for r in nk):.3f} ({[ (r[0], r[1]) for r in nk if abs(r[3]) == max(abs(q[3]) for q in nk)][0]}); "
          f"Bonferroni (12 tests) |corr| threshold at n~1300 is about {2.87 / math.sqrt(1300):.3f}")

    hdr("2-LEAD. Trade the follower for 1 h on the sign of the leader's last-bar return (net of the follower's own wall)")
    print_rule_header()

    def roll_sigma(ins):
        sig = np.full(ins.n, np.nan)
        vals = []
        for i in range(ins.n):
            if not np.isnan(ins.ret[i]):
                vals.append(ins.ret[i])
            if len(vals) >= 48:
                sig[i] = np.std(vals[-168:], ddof=1)
        return sig

    sigA, sigC = roll_sigma(A), roll_sigma(C)
    for (leader, follower, sl, wf, lname, ldr_sig) in ((C, A, None, wall_a, "cu->alu", sigC), (A, C, None, wall_c, "alu->cu", sigA)):
        for m in (0, 1, 2):
            sg = np.zeros(follower.n, dtype=int)
            for i in range(follower.n):
                t = int(follower.ts[i])
                j = leader.idx.get(t)
                if j is None or np.isnan(leader.ret[j]) or np.isnan(ldr_sig[j]):
                    continue
                v = leader.ret[j]
                if v == 0 or abs(v) < m * ldr_sig[j]:
                    continue
                sg[i] = 1 if v > 0 else -1
            for entry in ("C", "O"):
                for dname, dm in (("FOLLOW", 1), ("FADE", -1)):
                    tr = run_rule(follower, sg * dm, 1, entry)
                    print_rule(rows_from_trades(f"H2 {lname} m={m} {dname}", tr, wf, split, "H2-LEAD", entry))

    # ---------------------------------------------------------------- 3. verdict
    hdr("3. VERDICT (rule fixed in code; see D7, D8 in the pre-registration)")
    basis = [r for r in ROWS if r["entry"] in ("C", "clock")]
    print(f"rule rows printed: {len(ROWS)} (verdict basis, entry C or clock: {len(basis)}); by family: " +
          ", ".join(f"{f} {sum(1 for r in ROWS if r['fam'] == f)}" for f in ("H1a-RULE", "H1b-CONT", "H1b-REL", "H1c-TOD", "H2-LEAD")))
    print("other variants tried: VR/rho1 bootstrap block lengths 3; cross-correlation block lengths 3 x 26 correlations; "
          "no other cell was looked at.")
    npass = [r for r in basis if r["pass"]]
    both = [r for r in basis if r["net1"] > 0 and r["net2"] > 0]
    pos_all = [r for r in basis if r["net"] > 0]
    print(f"rows passing D7: {len(npass)}; rows with mean net > 0 in BOTH halves: {len(both)}; rows with mean net > 0 whole sample: {len(pos_all)}")
    gmax = max(basis, key=lambda r: r["gross"] if not math.isnan(r["gross"]) else -1e9)
    print(f"largest mean gross over all verdict-basis rows: {gmax['name']} {gmax['gross']:.1f} bp (n {gmax['n']}) vs wall {wall_a:.1f} bp")
    ranked = sorted(basis, key=lambda r: -(min(r["t1"], r["t2"]) if not (math.isnan(r["t1"]) or math.isnan(r["t2"])) else -99))[:8]
    print("top 8 rows by min(t_half1, t_half2):")
    print_rule_header()
    for r in ranked:
        print_rule(r)
    if both:
        print("rows with mean net > 0 in both halves:")
        print_rule_header()
        for r in both:
            print_rule(r)
    if npass:
        verdict = "EDGE CANDIDATE (needs confirmation on new data)"
    elif both:
        verdict = "UNPROVEN"
    else:
        verdict = "NO EDGE"
    hdr("4. WHAT IT WOULD TAKE (arithmetic on the rows above; the five named rows were chosen as the headline rows of each family)")
    weeks = (last_ts - first_ts) / (7 * 86400.0)
    print(f"sample span = {weeks:.1f} weeks. n30 = 30 trades per half. net needed for t = 3 at n = 30 is 3 * sd / sqrt(30); "
          f"break-even round-trip cost = mean gross.")
    print(f"{'row':<38}{'E':<6}{'n':>4}{'per wk':>7}{'gross':>8}{'sd':>8}{'wall':>7}{'net':>7}{'net@t=3,n30':>13}{'gross needed':>14}{'wks for 30/half':>17}")
    for nm, en in (("H1c TOD w=8 16-00 LONG", "clock"), ("H1c TOD w=8 00-08 SHORT", "clock"), ("H1b-REL  LONG h=4 FOLLOW", "C"),
                   ("H1a q=4h hold 4h FADE", "C"), ("H2 alu->cu m=2 FOLLOW", "C")):
        r = [x for x in ROWS if x["name"] == nm and x["entry"] == en][0]
        w_ = wall_c if "alu->cu" in nm else wall_a
        need = 3 * r["sd"] / math.sqrt(30)
        rate = r["n"] / weeks
        print(f"{nm:<38}{en:<6}{r['n']:>4}{rate:>7.2f}{r['gross']:>8.1f}{r['sd']:>8.1f}{w_:>7.1f}{r['net']:>7.1f}{need:>13.1f}{w_ + need:>14.1f}{2 * 30 / rate:>17.1f}")
    print(f"\nVERDICT: {verdict}. n bars {A.n}, n returns {len(r_all)}, LONG reopens {len(longc)}, SHORT reopens {len(shortc)}, "
          f"independent 24 h windows {len(r_all) // 24}, wall {wall_a:.1f} bp; rows passing {len(npass)} of {len(basis)}.")


if __name__ == "__main__":
    main()
