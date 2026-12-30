#!/usr/bin/env python3
"""P7 quant: a measured study of the KXCOPPERPERP perp, pre-registered in
research/notes/p7-copper-perp-2026-12-30.prereg.txt (printed first in the output, with its sha256).

Same family and pass criteria as the aluminium study (research/notes/p7-alu-perp-2026-12-29.py), plus the copper-specific
families (a) basis fade on the 30-minute bars and (e) copper/gold ratio z-score fade, and reopen-gap fades against gold and silver.
Reads data only through engine.panel (candles, frames) and json read of data/meta/perp_tape.json and perp_bars.json.
Deterministic: numpy default_rng with fixed seeds, no wall clock, no iteration over sets.
Run:  python3 -I research/notes/code/p7_copper_perp_study.py > research/notes/p7-copper-perp-2026-12-30.out.txt
"""
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

from engine import panel  # noqa: E402

DATA = str(ROOT / "data")
PREREG = ROOT / "research" / "notes" / "p7-copper-perp-2026-12-30.prereg.txt"
SEED = 20261230
B = 2000
LS = (6, 24, 72)
CU, AL, AU, AG, PT, PD = ("KXCOPPERPERP", "KXALUMINUMPERP", "KXGOLDPERP", "KXSILVERPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP")
NAN = float("nan")
N_ROWS = 134
Z_B = NormalDist().inv_cdf(1 - 0.05 / (2 * N_ROWS))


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
    r = {"name": name, "entry": entry, "fam": fam, "n": len(gross), "wall": wall}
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
    base = (entry in ("C", "clock") and r["n"] > 0 and r["net"] > 0 and r["net1"] > 0 and r["net2"] > 0
            and r["t1"] >= 3 and r["t2"] >= 3 and r["n1"] >= 30 and r["n2"] >= 30)
    r["pass_nobonf"] = bool(base)
    r["pass"] = bool(base and r["t"] >= Z_B)
    ROWS.append(r)
    return r


def print_rule_header():
    print(f"{'rule':<46}{'E':<6}{'n':>5}{'n1':>5}{'n2':>5}{'gross':>8}{'net':>8}{'net1':>8}{'net2':>8}"
          f"{'t':>7}{'t1':>7}{'t2':>7}  pass")


def print_rule(r):
    print(f"{r['name']:<46}{r['entry']:<6}{r['n']:>5}{r['n1']:>5}{r['n2']:>5}{r['gross']:>8.1f}{r['net']:>8.1f}"
          f"{r['net1']:>8.1f}{r['net2']:>8.1f}{r['t']:>7.2f}{r['t1']:>7.2f}{r['t2']:>7.2f}  "
          f"{'PASS' if r['pass'] else ('nobonf' if r['pass_nobonf'] else '-')}")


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


def sgn(x):
    return 1 if x > 0 else (-1 if x < 0 else 0)


# ------------------------------------------------------------------------------------------------ main
def main():
    pre_text = PREREG.read_text()
    print(pre_text)
    print(f"[sha256 of the pre-registration file as read by this script: {hashlib.sha256(pre_text.encode()).hexdigest()}]")
    print(f"[family size N = {N_ROWS}; Bonferroni z_B = Phi^-1(1 - 0.05/(2*{N_ROWS})) = {Z_B:.3f}]")
    cand = panel.perp_candles(DATA)
    C, A, G, S = Inst(cand[CU]), Inst(cand[AL]), Inst(cand[AU]), Inst(cand[AG])
    P, D = Inst(cand[PT]), Inst(cand[PD])
    first_ts, last_ts = int(C.ts[0]), int(C.ts[-1])
    split = (first_ts + last_ts) // 2

    # ---------------------------------------------------------------- 0. sample and costs
    hdr("0. SAMPLE AND COST WALL")
    segs = []
    s0 = 0
    for i in range(1, C.n):
        if C.ts[i] - C.ts[i - 1] != 3600:
            segs.append((s0, i - 1))
            s0 = i
    segs.append((s0, C.n - 1))
    closures = []
    for i in range(1, C.n):
        gap = int(C.ts[i] - C.ts[i - 1])
        if gap != 3600:
            closures.append((i - 1, i, gap // 3600))
    longc = [c for c in closures if c[2] >= 24]
    shortc = [c for c in closures if c[2] < 24]
    r_all = C.ret[~np.isnan(C.ret)]
    nbars_days = {}
    for t in C.ts:
        k = int((t - 3600) // 86400)
        nbars_days[k] = nbars_days.get(k, 0) + 1
    ndays12 = sum(1 for v in nbars_days.values() if v >= 12)
    n24 = len(r_all) // 24
    print(f"{CU} candles: n bars = {C.n}, first ts_end {fmt_ts(first_ts)}, last ts_end {fmt_ts(last_ts)} UTC")
    print(f"halves split at {fmt_ts(split)} UTC (= {split}, midpoint of first and last candle); bars in half 1 = "
          f"{int((C.ts <= split).sum())}, half 2 = {int((C.ts > split).sum())}")
    print(f"contiguous segments = {len(segs)}; hourly returns = {len(r_all)} (half 1 "
          f"{int(np.sum(~np.isnan(C.ret) & (C.ts <= split)))}, half 2 {int(np.sum(~np.isnan(C.ret) & (C.ts > split)))})")
    print(f"closures (gaps > 1 h) = {len(closures)}: LONG (>= 24 h) = {len(longc)}, SHORT (< 24 h) = {len(shortc)}")
    print(f"INDEPENDENT EPISODES: UTC days with >= 12 bars = {ndays12}; non-overlapping 24 h windows of the gap-free return stream = {n24}; "
          f"LONG closures = {len(longc)}; SHORT breaks = {len(shortc)}")
    print(f"hourly return sd = {r_all.std(ddof=1) * 1e4:.1f} bp, mean |r| = {np.abs(r_all).mean() * 1e4:.1f} bp, "
          f"mean r = {r_all.mean() * 1e4:.3f} bp")
    dop = [abs(math.log(C.o[i] / C.c[i - 1])) * 1e4 for i in range(1, C.n) if C.ts[i] - C.ts[i - 1] == 3600]
    print(f"|open_i / close_(i-1) - 1| over contiguous bars: median {np.median(dop):.1f} bp, mean {np.mean(dop):.1f} bp "
          f"(the O and C entry models differ by about this much)")
    print("closures list (pre = last bar before, F = first bar after; closed hours = gap - 1):")
    for (p, f, g) in closures:
        print(f"  {fmt_ts(C.ts[p])} -> {fmt_ts(C.ts[f])}  gap {g:>3d} h  ({'LONG' if g >= 24 else 'SHORT'})")
    daily = [c for c in closures if int((C.ts[c[0]] % 86400) // 3600) == 22 and c[2] < 24]
    print(f"recurring daily 22:00Z pause visible as a candle gap (a gap < 24 h starting at ts_end 22:00Z): {len(daily)} instances")

    sp = {CU: [], AU: [], AL: []}
    nfr = 0
    nfine = 0
    for fr in panel.frames(DATA, fine=True):
        nfr += 1
        nfine += 1 if fr.get("fine") else 0
        for t in sp:
            q = (fr.get("perps") or {}).get("P:" + t)
            if q and q.get("open") and q.get("bid") and q.get("ask") and q["ask"] > q["bid"]:
                sp[t].append((q["ask"] - q["bid"]) / ((q["ask"] + q["bid"]) / 2) * 1e4)
    spm = {}
    for t in sp:
        a = np.array(sp[t])
        spm[t] = float(np.median(a))
        print(f"frames (panel.frames fine=True; {nfr} frames, {nfine} fine): {t}: open-book samples {len(a)}, spread bp of mid: "
              f"median {np.median(a):.2f}, mean {a.mean():.2f}, p90 {np.percentile(a, 90):.2f}")
    wall_c = 24.0 + spm[CU]
    wall_pair = 48.0 + spm[CU] + spm[AU]
    print(f"WALL copper = 24 + {spm[CU]:.2f} = {wall_c:.2f} bp (round trip, taker both sides); "
          f"WALL_PAIR (copper + gold legs, 4 fills) = 48 + {spm[CU]:.2f} + {spm[AU]:.2f} = {wall_pair:.2f} bp")
    tape = json.load(open(Path(DATA) / "meta" / "perp_tape.json"))
    sp_t = tape.get("_spread", {}).get(CU)
    last_px = [r for r in tape[CU] if r[3]][-1][3]
    print(f"cross-check: data/meta/perp_tape.json _spread[{CU}] = {sp_t} $ on last {last_px} -> {sp_t / last_px * 1e4:.2f} bp (ledger's last open-book spread)")
    tq = [(r[2] - r[1]) / ((r[2] + r[1]) / 2) * 1e4 for r in tape[CU] if r[1] and r[2] and r[2] > r[1]]
    print(f"cross-check: 24 h tape ({len(tq)} ticks with bid<ask): median spread {np.median(tq):.2f} bp")
    for nm, ins in (("gold", G), ("silver", S), ("platinum", P), ("palladium", D), ("aluminium", A)):
        gaps = [int(ins.ts[i] - ins.ts[i - 1]) // 3600 for i in range(1, ins.n) if ins.ts[i] >= first_ts and ins.ts[i] - ins.ts[i - 1] != 3600]
        print(f"{nm} perp candles since {fmt_ts(first_ts)}: n = {int((ins.ts >= first_ts).sum())}, gaps > 1 h = {len(gaps)}, "
              f">= 24 h = {sum(1 for g in gaps if g >= 24)}, < 24 h = {sum(1 for g in gaps if g < 24)}")

    # ---------------------------------------------------------------- 1a. variance ratios
    hdr("1a. VARIANCE RATIOS AND AUTOCORRELATION (gap-free concatenated hourly returns, closures removed)  [THE (c) FAMILY]")
    qs = (2, 4, 8, 24)
    T = len(r_all)
    pt = vr_batch(r_all[None, :], qs)
    mu = r_all.mean()
    s1 = ((r_all - mu) ** 2).sum() / (T - 1)
    runs = []
    cur = []
    for i in range(C.n):
        if not np.isnan(C.ret[i]):
            cur.append(C.ret[i])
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
    vr24_ci = {}
    for key in list(qs) + ["rho1"]:
        null = 0.0 if key == "rho1" else 1.0
        flags = []
        cis = []
        for L in LS:
            lo, hi = np.percentile(boots[L][key], [2.5, 97.5])
            cis.append(f"[{lo:7.3f},{hi:7.3f}]")
            flags.append("Y" if (lo > null or hi < null) else "N")
            if key == 24:
                vr24_ci[L] = (lo, hi)
        pv = pt[key][0]
        w = f"{within[key][0]:.3f} ({within[key][1]})" if key != "rho1" else "-"
        name = f"VR({key})" if key != "rho1" else "rho1"
        print(f"{name:<8}{pv:>8.3f}{w:>22}" + "".join(f"{c:>24}" for c in cis) + "  " + "/".join(flags))
    print("(null: VR = 1, rho1 = 0. rho1 and VR on closure-free returns; trade-price candles carry bid-ask bounce, which pushes rho1 negative"
          " without being capturable.)")
    print(f"iid band for rho1: +-{1.96 / math.sqrt(T):.3f}")
    print(f"VR(24) = {pt[24][0]:.3f}; 95% CI by stationary bootstrap: " + "; ".join(f"L={L} [{vr24_ci[L][0]:.3f}, {vr24_ci[L][1]:.3f}]" for L in LS)
          + f"; independent non-overlapping 24 h windows = {n24}")
    print(f"VR(4) = {pt[4][0]:.3f}; 95% CI: " + "; ".join(f"L={L} [{np.percentile(boots[L][4], 2.5):.3f}, {np.percentile(boots[L][4], 97.5):.3f}]" for L in LS))

    # ---------------------------------------------------------------- 1a. rules on last-q-hour return
    hdr("1a-RULE. FOLLOW / FADE the sign of the last q-hour return, hold q hours (net of wall %.1f bp)  [(c) mean-reversion rules: q = 4, 24 FADE]" % wall_c)
    print_rule_header()
    for q in (1, 4, 24):
        sg = np.zeros(C.n, dtype=int)
        for i in range(q, C.n):
            if C.contiguous(i - q, i):
                sg[i] = sgn(math.log(C.c[i] / C.c[i - q]))
        for entry in ("C", "O"):
            for dname, dm in (("FOLLOW", 1), ("FADE", -1)):
                tr = run_rule(C, sg * dm, q, entry)
                print_rule(rows_from_trades(f"H1a q={q}h hold {q}h {dname}", tr, wall_c, split, "H1a-RULE", entry))

    # ---------------------------------------------------------------- 1b. reopen gaps
    hdr("1b. CLOSURES AND REOPEN GAPS (bp, log). pre = last bar before the closure, F = first bar after  [(b)]")
    print("G_open = ln(o_F / c_pre); G_close = ln(c_F / c_pre); au/ag/pt/pd/al = that perp's move over the same window (ln c(ts_F)/c(ts_pre), exact candle")
    print("timestamps; nan where it has no candle at an end); auag = mean of au and ag; r1..r4 = ln(c_(F+h)/c_F), descriptive (c_F is NOT a fill).")
    refs = ((AU, G, "au"), (AG, S, "ag"), (PT, P, "pt"), (PD, D, "pd"), (AL, A, "al"))
    events = {"LONG": [], "SHORT": []}
    for (p, f, g) in closures:
        e = {"p": p, "f": f, "g": g}
        e["Go"] = math.log(C.o[f] / C.c[p]) * 1e4
        e["Gc"] = math.log(C.c[f] / C.c[p]) * 1e4
        for _, ins, nm in refs:
            a, b = ins.idx.get(int(C.ts[p])), ins.idx.get(int(C.ts[f]))
            e[nm] = math.log(ins.c[b] / ins.c[a]) * 1e4 if (a is not None and b is not None) else NAN
        e["auag"] = (e["au"] + e["ag"]) / 2 if not (math.isnan(e["au"]) or math.isnan(e["ag"])) else NAN
        for h in (1, 2, 3, 4):
            e["r%d" % h] = math.log(C.c[f + h] / C.c[f]) * 1e4 if C.contiguous(f, f + h) else NAN
        events["LONG" if g >= 24 else "SHORT"].append(e)
    for stratum in ("LONG", "SHORT"):
        ev = events[stratum]
        print(f"\n-- {stratum} closures: n = {len(ev)}")
        print(f"{'pre ts_end':<22}{'F ts_end':<22}{'gap_h':>6}{'G_open':>9}{'G_close':>9}{'au':>8}{'ag':>8}{'pt':>8}{'pd':>8}{'al':>8}"
              f"{'r1':>8}{'r2':>8}{'r3':>8}{'r4':>8}")
        for e in ev:
            print(f"{fmt_ts(C.ts[e['p']]):<22}{fmt_ts(C.ts[e['f']]):<22}{e['g']:>6d}{e['Go']:>9.1f}{e['Gc']:>9.1f}{e['au']:>8.1f}{e['ag']:>8.1f}"
                  f"{e['pt']:>8.1f}{e['pd']:>8.1f}{e['al']:>8.1f}{e['r1']:>8.1f}{e['r2']:>8.1f}{e['r3']:>8.1f}{e['r4']:>8.1f}")
        if not ev:
            continue
        Gc = np.array([e["Gc"] for e in ev])
        Go = np.array([e["Go"] for e in ev])
        print(f"mean G_open {Go.mean():.1f}, mean G_close {Gc.mean():.1f}, mean |G_close| {np.abs(Gc).mean():.1f} bp (wall {wall_c:.1f}); "
              f"share |G_close| > wall: {np.mean(np.abs(Gc) > wall_c):.2f}; first-bar own move mean (G_close-G_open) {np.mean(Gc - Go):.1f}")
        for nm in ("au", "ag", "auag", "pt", "pd", "al"):
            v = np.array([e[nm] for e in ev])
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
        for h in (1, 2, 3, 4):
            v = np.array([sgn(e["Gc"]) * e["r%d" % h] for e in ev if e["Gc"] != 0.0])
            v = v[~np.isnan(v)]
            if len(v) >= 2:
                print(f"    h={h}: n = {len(v)}, mean {v.mean():+.1f} bp (+ continues, - reverts), t = {v.mean() / (v.std(ddof=1) / math.sqrt(len(v))):.2f}, "
                      f"continued in {int((v > 0).sum())}/{len(v)}")

    hdr("1b-RULE. Reopen continuation / reversion rules (signal bar = F, entry per D5), net of wall %.1f bp; n is small by construction" % wall_c)
    print_rule_header()
    for stratum in ("LONG", "SHORT"):
        ev = events[stratum]
        for h in (1, 2, 4):
            sg = np.zeros(C.n, dtype=int)
            sg_rel = {"au": np.zeros(C.n, dtype=int), "auag": np.zeros(C.n, dtype=int)}
            for e in ev:
                sg[e["f"]] = sgn(e["Gc"])
                for k in sg_rel:
                    if not math.isnan(e[k]):
                        sg_rel[k][e["f"]] = sgn(e["Gc"] - e[k])
            for entry in ("C", "O"):
                for dname, dm in (("FOLLOW", 1), ("FADE", -1)):
                    tr = run_rule(C, sg * dm, h, entry)
                    print_rule(rows_from_trades(f"H1b-CONT {stratum} h={h} {dname}", tr, wall_c, split, "H1b-CONT", entry))
                for k, lab in (("au", "GOLD"), ("auag", "AUAG")):
                    for dname, dm in (("FOLLOW", 1), ("FADE", -1)):
                        tr = run_rule(C, sg_rel[k] * dm, h, entry)
                        print_rule(rows_from_trades(f"H1b-REL-{lab} {stratum} h={h} {dname}", tr, wall_c, split, "H1b-REL", entry))
    print("(REL direction = sign of the copper gap in excess of the reference metals' move over the same window; FOLLOW trades the excess further, "
          "FADE trades it back.)")

    # ---------------------------------------------------------------- 1c. time of day
    hdr("1c. HOUR OF DAY (UTC, by bar start), clock rule: fill = open of the first bar of the block, exit = close of the last bar  [(d)]")
    print(f"gross = mean ln(c_last/o_first) in bp for LONG; net of the better direction = |mean| - wall ({wall_c:.1f} bp). halves split {fmt_ts(split)}.")
    tod_rows = []
    for w in (1, 4, 8):
        print(f"\n-- block width w = {w} h")
        print(f"{'bin(UTC)':<10}{'n':>5}{'mean':>8}{'sd':>8}{'t':>7}{'n1':>5}{'mean1':>8}{'t1':>7}{'n2':>5}{'mean2':>8}{'t2':>7}{'|mean|-wall':>13}")
        blocks = {}
        for i in range(C.n):
            sh = int(((C.ts[i] - 3600) % 86400) // 3600)
            if sh % w != 0:
                continue
            j = i + w - 1
            if not C.contiguous(i, j):
                continue
            g = math.log(C.c[j] / C.o[i]) * 1e4
            blocks.setdefault(sh // w, []).append((int(C.ts[i]), (int(C.ts[i]) - 3600) // 86400, g))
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
                  f"{parts[1][0]:>5}{parts[1][1]:>8.1f}{parts[1][2]:>7.2f}{abs(g.mean()) - wall_c:>13.1f}")
            for dname, dm in (("LONG", 1), ("SHORT", -1)):
                tod_rows.append(rule_row(f"H1c TOD w={w} {label} {dname}", "clock", dm * g, day, half, wall_c, "H1c-TOD"))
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
        print(f"permutation family check (w={w}, pre-registered, labels shuffled, B={B}): observed max|t| over {nbin} bins = {obs:.2f} at "
              f"{ob * w:02d}h UTC, {cnt_ge} of {B} permutations reached it, p = {(cnt_ge + 1) / (B + 1):.4f}")
    top = max(tod_rows, key=lambda r: r["gross"])
    print(f"\nlargest directional gross over {len(tod_rows)} TOD rows: {top['name']}  gross {top['gross']:.1f} bp vs wall {wall_c:.1f} bp (n {top['n']})")
    print("TOD rule rows (net of wall) with net > 0 in the whole sample:")
    print_rule_header()
    k = 0
    for r in tod_rows:
        if r["net"] > 0:
            print_rule(r)
            k += 1
    if k == 0:
        print("  none")
    print("TOD rule rows: the 5 with the highest mean net (all printed with their t and halves):")
    print_rule_header()
    for r in sorted(tod_rows, key=lambda r: -r["net"])[:5]:
        print_rule(r)

    # ---------------------------------------------------------------- 2. lead-lag aluminium -> copper
    hdr("2. CROSS-CORRELATION OF HOURLY RETURNS, COPPER vs ALUMINIUM (pairs at exact lag; stationary bootstrap CI)  [descriptive]")
    rA = {int(A.ts[i]): A.ret[i] for i in range(A.n) if not np.isnan(A.ret[i])}
    rC = {int(C.ts[i]): C.ret[i] for i in range(C.n) if not np.isnan(C.ret[i])}
    print(f"aluminium returns {len(rA)}, copper returns {len(rC)}, common ts {len([t for t in rA if t in rC])}")
    print(f"{'pair':<26}{'k':>3}{'n':>6}{'corr':>8}{'iid band':>10}" + "".join(f"{'CI95 L=' + str(L):>20}" for L in LS)
          + f"{'excl0':>9}{'beta':>8}{'beta*E|x| bp':>14}")
    xc_rows = []
    for (lead, foll, rl, rf, lname) in ((CU, AL, rC, rA, "cu(t-k) -> alu(t)"), (AL, CU, rA, rC, "alu(t-k) -> cu(t)")):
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
    mx = max(abs(r[3]) for r in nk)
    print(f"max |corr| over k=1..6: {mx:.3f} ({[(r[0], r[1]) for r in nk if abs(r[3]) == mx][0]}); "
          f"Bonferroni (12 tests) |corr| threshold at n~1300 is about {2.87 / math.sqrt(1300):.3f}")

    hdr("2-LEAD. Trade COPPER for 1 h on the sign of aluminium's last-bar return (net of the copper wall %.1f bp)" % wall_c)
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

    sigA = roll_sigma(A)
    for m in (0, 1, 2):
        sg = np.zeros(C.n, dtype=int)
        for i in range(C.n):
            t = int(C.ts[i])
            j = A.idx.get(t)
            if j is None or np.isnan(A.ret[j]) or np.isnan(sigA[j]):
                continue
            v = A.ret[j]
            if v == 0 or abs(v) < m * sigA[j]:
                continue
            sg[i] = 1 if v > 0 else -1
        for entry in ("C", "O"):
            for dname, dm in (("FOLLOW", 1), ("FADE", -1)):
                tr = run_rule(C, sg * dm, 1, entry)
                print_rule(rows_from_trades(f"H2 alu->cu m={m} {dname}", tr, wall_c, split, "H2-LEAD", entry))

    # ---------------------------------------------------------------- (a) basis fade on 30-minute bars
    hdr("(a) PERP-vs-INDEX BASIS FADE on data/meta/perp_bars.json (30-minute bars [slot start, mid, ref, spread, open])")
    bars = json.load(open(Path(DATA) / "meta" / "perp_bars.json"))[CU]
    nb = len(bars)
    bts = np.array([int(b[0]) for b in bars], dtype=np.int64)
    bmid = np.array([b[1] if b[1] is not None else np.nan for b in bars], dtype=float)
    bref = np.array([b[2] if b[2] is not None else np.nan for b in bars], dtype=float)
    bspr = np.array([b[3] if b[3] is not None else np.nan for b in bars], dtype=float)
    bopen = np.array([int(b[4]) if b[4] is not None else 0 for b in bars], dtype=int)
    stale = np.zeros(nb, dtype=bool)
    for j in range(1, nb):
        if bopen[j] == 1 and bmid[j] == bmid[j - 1] and bref[j] == bref[j - 1] and bspr[j] == bspr[j - 1]:
            stale[j] = True
    usable = (bopen == 1) & (~stale) & ~np.isnan(bmid) & ~np.isnan(bref) & (bref > 0)
    basis = np.full(nb, np.nan)
    basis[usable] = np.log(bmid[usable] / bref[usable]) * 1e4
    uidx = np.where(usable)[0]
    print(f"bars {nb} from {fmt_ts(bts[0])} to {fmt_ts(bts[-1])} (slot starts); open = {int(bopen.sum())}, stale = {int(stale.sum())}, usable = {len(uidx)}; "
          f"slot gaps (non-1800 s steps) = {int(np.sum(np.diff(bts) != 1800))}")
    bsplit = (int(bts[uidx[0]]) + int(bts[uidx[-1]])) // 2
    print(f"bar-family halves split at {fmt_ts(bsplit)} (midpoint of first and last usable bar); usable bars half 1 = "
          f"{int((bts[uidx] <= bsplit).sum())}, half 2 = {int((bts[uidx] > bsplit).sum())}")
    bb = basis[uidx]
    print(f"basis ln(mid/ref) on usable bars: mean {bb.mean():+.2f} bp, sd {bb.std(ddof=1):.2f} bp, median {np.median(bb):+.2f}, "
          f"p5 {np.percentile(bb, 5):+.2f}, p95 {np.percentile(bb, 95):+.2f}; lag-1 autocorr of basis (usable consecutive-in-list) "
          f"{np.corrcoef(bb[:-1], bb[1:])[0, 1]:.3f}; median bar spread {np.median(bspr[uidx] / bmid[uidx]) * 1e4:.2f} bp of mid")
    tb = [math.log(((r[1] + r[2]) / 2) / r[4]) * 1e4 for r in tape[CU] if r[1] and r[2] and r[4] and r[2] > r[1]]
    print(f"descriptive cross-check, 2-minute tape (24 h, {len(tb)} ticks with bid<ask): basis mean {np.mean(tb):+.2f} bp, sd {np.std(tb, ddof=1):.2f} bp "
          f"(tape columns [ts, bid, ask, last, ref])")
    # trailing window stats over the previous up to 48 usable bars (excluding j), at least 24 needed
    pos_in_u = {int(j): k for k, j in enumerate(uidx)}
    sig_ok = np.zeros(nb, dtype=bool)
    wmean = np.full(nb, np.nan)
    wsd = np.full(nb, np.nan)
    for j in uidx:
        k = pos_in_u[int(j)]
        prev = basis[uidx[max(0, k - 48):k]]
        if len(prev) >= 24:
            sig_ok[j] = True
            wmean[j] = prev.mean()
            wsd[j] = prev.std(ddof=1)
    print(f"signal bars (usable with >= 24 previous usable bars) = {int(sig_ok.sum())}")
    print(f"(the signal is read from bar j; the fill is the MID of bar j+1, one 30-minute slot later; the exit is the mid of bar j+1+H; entry and exit bars must be "
          f"usable, all bars j..j+1+H consecutive slots with open == 1)")
    print_rule_header()
    for centre in ("ZERO", "MEAN"):
        for m in (1, 2):
            for Hb in (2, 4, 8):
                busy = -1
                tr = []
                for j in uidx:
                    if not sig_ok[j] or wsd[j] <= 0:
                        continue
                    dev = basis[j] if centre == "ZERO" else basis[j] - wmean[j]
                    if abs(dev) < m * wsd[j]:
                        continue
                    d = -sgn(dev)
                    ei, xi = j + 1, j + 1 + Hb
                    if xi >= nb:
                        continue
                    if bts[xi] - bts[j] != 1800 * (1 + Hb) or not np.all(bopen[j:xi + 1] == 1):
                        continue
                    if not (usable[ei] and usable[xi]):
                        continue
                    if int(bts[ei]) < busy:
                        continue
                    tr.append((int(bts[j]), int(bts[ei]), d * math.log(bmid[xi] / bmid[ei]) * 1e4))
                    busy = int(bts[xi])
                print_rule(rows_from_trades(f"(a) BASIS {centre} m={m} H={Hb} bars ({Hb // 2} h) FADE", tr, wall_c, bsplit, "(a)-BASIS", "C"))

    # ---------------------------------------------------------------- (e) copper / gold ratio z-score fade
    hdr("(e) COPPER / GOLD PERP RATIO z-SCORE FADE (hourly candles; R = ln c_cu - ln c_au where both exist; z vs previous 168 observations)")
    obs_ts = [int(t) for t in C.ts if int(t) in G.idx]
    Rv = np.array([math.log(C.c[C.idx[t]]) - math.log(G.c[G.idx[t]]) for t in obs_ts])
    zv = np.full(len(obs_ts), np.nan)
    for k in range(len(obs_ts)):
        prev = Rv[max(0, k - 168):k]
        if len(prev) >= 120 and prev.std(ddof=1) > 0:
            zv[k] = (Rv[k] - prev.mean()) / prev.std(ddof=1)
    zok = zv[~np.isnan(zv)]
    print(f"observations with both candles = {len(obs_ts)}; with z (>= 120 previous) = {len(zok)}; z mean {zok.mean():+.3f}, sd {zok.std(ddof=1):.3f}; "
          f"|z| >= 1 in {np.mean(np.abs(zok) >= 1):.2f}, >= 2 in {np.mean(np.abs(zok) >= 2):.3f} of observations")
    print(f"R level: mean {Rv.mean():.4f}, sd of hourly changes (both legs contiguous) "
          f"{np.nanstd([Rv[k] - Rv[k - 1] for k in range(1, len(obs_ts)) if obs_ts[k] - obs_ts[k - 1] == 3600], ddof=1) * 1e4:.1f} bp")
    print(f"walls: PAIR {wall_pair:.2f} bp (4 fills), CU-ONLY {wall_c:.2f} bp. The hold may span a closure; entry + h must be a candle in both legs.")
    print_rule_header()
    for kk in (1, 2):
        for h in (24, 72):
            for entry in ("C", "O"):
                for leg in ("PAIR", "CU-ONLY"):
                    wl = wall_pair if leg == "PAIR" else wall_c
                    busy = -1
                    tr = []
                    for k, t in enumerate(obs_ts):
                        z = zv[k]
                        if math.isnan(z) or abs(z) < kk:
                            continue
                        d = -sgn(z)
                        if entry == "C":
                            e_ts, x_ts = t + 3600, t + 3600 + h * 3600
                        else:
                            e_ts, x_ts = t, t + h * 3600
                        ic, ig = C.idx.get(t + 3600), G.idx.get(t + 3600)
                        xc, xg = C.idx.get(x_ts), G.idx.get(x_ts)
                        if ic is None or ig is None or xc is None or xg is None:
                            continue
                        if e_ts < busy:
                            continue
                        if entry == "C":
                            pe_c, pe_g = C.c[ic], G.c[ig]
                        else:
                            pe_c, pe_g = C.o[ic], G.o[ig]
                        rc = math.log(C.c[xc] / pe_c)
                        rg = math.log(G.c[xg] / pe_g)
                        gross = d * ((rc - rg) if leg == "PAIR" else rc) * 1e4
                        tr.append((t, e_ts, gross))
                        busy = x_ts
                    print_rule(rows_from_trades(f"(e) RATIO k={kk} h={h}h {leg} FADE", tr, wl, split, "(e)-RATIO", entry))

    # ---------------------------------------------------------------- 3. verdict
    hdr("3. VERDICT (rule fixed in code; see D7, D8 in the pre-registration)")
    basis_rows = [r for r in ROWS if r["entry"] in ("C", "clock")]
    fams = ("H1a-RULE", "H1b-CONT", "H1b-REL", "H1c-TOD", "H2-LEAD", "(a)-BASIS", "(e)-RATIO")
    print(f"rule rows printed: {len(ROWS)} (verdict basis, entry C or clock or bar-mid: {len(basis_rows)}); by family (verdict basis): " +
          ", ".join(f"{f} {sum(1 for r in basis_rows if r['fam'] == f)}" for f in fams))
    if len(basis_rows) != N_ROWS:
        print(f"ROW COUNT MISMATCH: pre-registered N = {N_ROWS}, script has {len(basis_rows)}. The Bonferroni bar used {Z_B:.3f} was computed for N = {N_ROWS}.")
        sys.exit(2)
    print("other variants tried: VR/rho1 bootstrap block lengths 3; cross-correlation block lengths 3 x 26 correlations; permutation family checks w = 1, 4, 8; "
          "no other cell was looked at.")
    npass = [r for r in basis_rows if r["pass"]]
    nobonf = [r for r in basis_rows if r["pass_nobonf"]]
    both = [r for r in basis_rows if r["net1"] > 0 and r["net2"] > 0]
    pos_all = [r for r in basis_rows if r["net"] > 0]
    reach = [r for r in basis_rows if r["n1"] >= 30 and r["n2"] >= 30]
    print(f"PASS COUNT: {len(npass)} of {len(basis_rows)} verdict rules pass D7 (net > 0, t >= 3 on both halves, n_eff >= 30 per half, whole-sample t >= {Z_B:.3f}).")
    print(f"rows passing the half-sample tests WITHOUT the Bonferroni bar: {len(nobonf)}; rows with mean net > 0 in BOTH halves: {len(both)}; "
          f"rows with mean net > 0 whole sample: {len(pos_all)}; rows able to reach n_eff >= 30 in both halves at all (n1 >= 30 and n2 >= 30): {len(reach)}")
    gmax = max(basis_rows, key=lambda r: r["gross"] if not math.isnan(r["gross"]) else -1e9)
    print(f"largest mean gross over all verdict-basis rows: {gmax['name']} {gmax['gross']:.1f} bp (n {gmax['n']}) vs wall {gmax['wall']:.1f} bp")
    ranked = sorted(basis_rows, key=lambda r: -(min(r["t1"], r["t2"]) if not (math.isnan(r["t1"]) or math.isnan(r["t2"])) else -99))[:8]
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
        verdict = "LEAD (needs confirmation on new data)"
    elif both:
        verdict = "UNPROVEN"
    else:
        verdict = "NULL"

    print("\nTABLE BY FAMILY (verdict-basis rows; best = the row with the highest mean net; all rows are printed above):")
    print(f"{'family':<12}{'rows':>5}{'reach30':>8}{'pass':>5}{'nobonf':>7}{'both+':>6}  {'best-net row':<46}{'n':>5}{'gross':>8}{'net':>8}{'t1':>7}{'t2':>7}")
    for f in fams:
        fr = [r for r in basis_rows if r["fam"] == f]
        bst = max(fr, key=lambda r: r["net"] if not math.isnan(r["net"]) else -1e9)
        print(f"{f:<12}{len(fr):>5}{sum(1 for r in fr if r['n1'] >= 30 and r['n2'] >= 30):>8}{sum(1 for r in fr if r['pass']):>5}"
              f"{sum(1 for r in fr if r['pass_nobonf']):>7}{sum(1 for r in fr if r['net1'] > 0 and r['net2'] > 0):>6}  "
              f"{bst['name']:<46}{bst['n']:>5}{bst['gross']:>8.1f}{bst['net']:>8.1f}{bst['t1']:>7.2f}{bst['t2']:>7.2f}")
    print(f"\nVR(24) = {pt[24][0]:.3f}, 95% CI " + "; ".join(f"L={L} [{vr24_ci[L][0]:.3f}, {vr24_ci[L][1]:.3f}]" for L in LS)
          + f"; independent episodes: {n24} non-overlapping 24 h windows, {ndays12} UTC days, {len(longc)} LONG closures, {len(shortc)} SHORT breaks")
    print(f"VERDICT: {verdict}   (rows examined: {len(basis_rows)} verdict rows, {len(ROWS)} printed incl. entry-O twins)")

    hdr("4. WHAT IT WOULD TAKE (arithmetic; per family the row with the highest mean net, chosen by code)")
    weeks = (last_ts - first_ts) / (7 * 86400.0)
    print(f"sample span = {weeks:.1f} weeks (bars family: {(int(bts[-1]) - int(bts[0])) / (7 * 86400.0):.1f} weeks). Gross needed for t = 3 at n = 30: wall + 3 sd/sqrt(30).")
    print(f"{'row':<46}{'E':<6}{'n':>4}{'per wk':>7}{'gross':>8}{'sd':>8}{'wall':>7}{'net':>7}{'net@t=3,n30':>13}{'gross needed':>14}{'wks for 30/half':>17}")
    for f in fams:
        fr = [r for r in basis_rows if r["fam"] == f and r["n"] > 1]
        r = max(fr, key=lambda r: r["net"])
        wk = ((int(bts[-1]) - int(bts[0])) / (7 * 86400.0)) if f == "(a)-BASIS" else weeks
        need = 3 * r["sd"] / math.sqrt(30)
        rate = r["n"] / wk
        print(f"{r['name']:<46}{r['entry']:<6}{r['n']:>4}{rate:>7.2f}{r['gross']:>8.1f}{r['sd']:>8.1f}{r['wall']:>7.1f}{r['net']:>7.1f}{need:>13.1f}"
              f"{r['wall'] + need:>14.1f}{(2 * 30 / rate if rate > 0 else float('inf')):>17.1f}")


if __name__ == "__main__":
    main()
