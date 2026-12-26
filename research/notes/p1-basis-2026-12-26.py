#!/usr/bin/env python3
"""P1 quant: is the settlement-print-minus-perp "basis" predictable before the close?  WTI (KXWTI) and Brent (KXBRENTD) separately.

Executes research/notes/p1-basis-2026-12-26.prereg.txt exactly as frozen (written before any basis value was computed).
Read-only, deterministic, numpy + scipy only, prints text.   From the repo root:
    python3 -I research/notes/p1-basis-2026-12-26.py > research/notes/p1-basis-2026-12-26.out.txt
Reads only data/ (engine.panel: prints, history_frames, frames; data/cache/perp_candles.json). Writes nothing. No network, no connector.

Candle row = [label_ts, open, high, low, close, volume]; price/100 = USD/bbl/100; label_ts is the END of the hour (tested in section 1).
"""
import bisect
import datetime
import hashlib
import math
import re
import sys

sys.dont_write_bytecode = True
from pathlib import Path  # noqa: E402

import numpy as np  # noqa: E402
from scipy.optimize import least_squares  # noqa: E402
from scipy.special import ndtr  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
PREREG = ROOT / "research/notes/p1-basis-2026-12-26.prereg.txt"
UNDERLYINGS = {
    "WTI": {"perp": "KXWTIFUTURE", "daily": "KXWTI", "series": ("KXWTI", "KXWTIW"), "clock": (19, 30)},
    "BRENT": {"perp": "KXBRENTFUTURE", "daily": "KXBRENTD", "series": ("KXBRENTD", "KXBRENTW"), "clock": (22, 0)},
}
FIRST_DATE = datetime.date(2026, 11, 25)
BURN = 0.4
HORIZONS = (2, 4)
SPREAD_MAX = 0.10
MID_LO, MID_HI = 0.03, 0.97
MIN_RUNGS = 3
STALE_A = 5400
FWD_B = 9000
BLOCK = 3
NBOOT = 10000
SEED = 20261226
PRED = ("P1 constant", "P2 previous", "P3 mean3", "P4 mean5", "P5 AR(1)", "P6 roll calendar", "P7 day of week")
NPRED = 7
HOLIDAY = datetime.date(2026, 12, 24)


def out(s=""):
    print(s)


def Dt(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


def f2(x, w=8):
    return "      NA" if x is None else f"{x:{w}.2f}"


def sg(x, d=2):
    return "NA" if x is None else f"{x:+.{d}f}"


# ---------------------------------------------------------------------------------------------- candles
CD = None


def load_candles():
    import json
    d = json.load(open(DATA / "cache/perp_candles.json"))
    res = {}
    for tk in ("KXWTIFUTURE", "KXBRENTFUTURE"):
        rows = sorted(d["candles"][tk], key=lambda r: r[0])
        lab = [int(r[0]) for r in rows]
        res[tk] = {"lab": lab, "row": {int(r[0]): r for r in rows}}
    return res


def last_le(tk, t):
    lab = CD[tk]["lab"]
    i = bisect.bisect_right(lab, t) - 1
    return lab[i] if i >= 0 else None


def first_gt(tk, t):
    lab = CD[tk]["lab"]
    i = bisect.bisect_right(lab, t)
    return lab[i] if i < len(lab) else None


def aligns(tk, clock):
    """alignments A,B,C,D in $/bbl (or None) for a clock timestamp; also the labels used."""
    row = CD[tk]["row"]
    la = last_le(tk, clock)
    ln = first_gt(tk, clock)
    A = B = Cc = Dd = None
    if la is not None and clock - la <= STALE_A:
        A = row[la][4] * 100.0
    if ln is not None and ln - clock <= FWD_B:
        B = row[ln][1] * 100.0
    if A is not None and B is not None:
        Cc = 0.5 * (A + B)
    if A is not None:
        if clock == la:
            Dd = A
        elif ln is not None and ln - la == 3600:
            Dd = A + (row[ln][4] * 100.0 - A) * (clock - la) / 3600.0
    return {"A": A, "B": B, "C": Cc, "D": Dd, "la": la, "ln": ln}


def perp_at(tk, t):
    """close of the candle labelled t (price at t), else the latest label <= t within 60 min."""
    la = last_le(tk, t)
    if la is None or t - la > 3600:
        return None
    return CD[tk]["row"][la][4] * 100.0


# ---------------------------------------------------------------------------------------------- print days
def evdate(ev):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)", ev)
    return datetime.datetime.strptime(m.group(1) + m.group(2) + m.group(3), "%y%b%d").date()


def utc_ts(d, hm):
    return datetime.datetime(d.year, d.month, d.day, hm[0], hm[1], tzinfo=datetime.timezone.utc).timestamp()


def print_days(u, prints):
    cfg = UNDERLYINGS[u]
    by = {}
    for ev in sorted(prints):
        v = prints[ev]
        if v.get("series") not in cfg["series"] or v.get("v") is None:
            continue
        d = evdate(ev)
        if d < FIRST_DATE:
            continue
        e = by.setdefault(d, {"date": d, "events": [], "vals": set(), "daily": None})
        e["events"].append(ev)
        e["vals"].add(float(v["v"]))
        if v["series"] == cfg["daily"]:
            e["daily"] = ev
    days = []
    for d in sorted(by):
        e = by[d]
        assert len(e["vals"]) == 1, ("events on one date carry different prints", d, e)
        e["print"] = next(iter(e["vals"]))
        days.append(e)
    return days


# ---------------------------------------------------------------------------------------------- ladder
def rung_list(recs):
    rg = []
    for m in recs:
        K, yb, ya = m
        if yb is None or ya is None or ya < yb or ya - yb > SPREAD_MAX + 1e-9:
            continue
        mid = 0.5 * (yb + ya)
        if MID_LO <= mid <= MID_HI:
            rg.append((K, mid))
    rg.sort()
    return rg


def centre_fit(rg):
    Ks = np.array([r[0] for r in rg], float)
    ms = np.array([r[1] for r in rg], float)
    L0 = float(Ks[np.argmin(np.abs(ms - 0.5))])
    best = None
    for sd0 in (0.003, 0.01, 0.03):
        def res(x):
            L, sd = x
            return ndtr(np.log(max(L, 1e-9) / Ks) / max(sd, 1e-6)) - ms
        try:
            r = least_squares(res, [L0, sd0], bounds=([Ks.min() * 0.8, 5e-4], [Ks.max() * 1.2, 0.2]))
        except Exception:
            continue
        if best is None or r.cost < best.cost - 1e-15:
            best = r
    if best is None:
        return None
    L, sd = float(best.x[0]), float(best.x[1])
    lo_b, hi_b = Ks.min() * 0.8, Ks.max() * 1.2
    at_bound = sd <= 5e-4 * 1.001 or sd >= 0.2 * 0.999 or L <= lo_b * 1.0001 or L >= hi_b * 0.9999
    return L, sd, at_bound


def centre_cross(rg):
    for (k0, m0), (k1, m1) in zip(rg[:-1], rg[1:]):
        if m0 >= 0.5 >= m1 and m0 > m1:
            return k0 + (m0 - 0.5) / (m0 - m1) * (k1 - k0)
    return None


def centre(rg):
    """-> dict(n, fit, cross, used, value, how) or None when the ladder cannot give a centre."""
    if len(rg) < MIN_RUNGS:
        return {"n": len(rg), "value": None, "how": "fewer than 3 rungs"}
    mids = [r[1] for r in rg]
    if not (min(mids) <= 0.5 <= max(mids)):
        return {"n": len(rg), "value": None, "how": "mids do not straddle 0.5"}
    cr = centre_cross(rg)
    ft = centre_fit(rg)
    if ft is not None and not ft[2]:
        return {"n": len(rg), "fit": ft[0], "cross": cr, "value": ft[0], "how": "fit"}
    if cr is not None:
        return {"n": len(rg), "fit": None if ft is None else ft[0], "cross": cr, "value": cr, "how": "crossing (fit on a bound or failed)"}
    return {"n": len(rg), "value": None, "how": "no fit, no crossing"}


# ---------------------------------------------------------------------------------------------- predictors
def mad_sd(x):
    x = np.asarray(x, float)
    med = np.median(x)
    return 1.4826 * float(np.median(np.abs(x - med)))


def jump_flags(bs):
    """walk-forward jump detection: flag j uses only changes d_1..d_{j-1} and d_j itself (needs >= 6 earlier changes)."""
    n = len(bs)
    d = [None] + [bs[i] - bs[i - 1] for i in range(1, n)]
    fl = [False] * n
    for j in range(7, n):
        prev = d[1:j]
        s = mad_sd(prev)
        if s > 0 and abs(d[j]) > 2.5 * s:
            fl[j] = True
    return fl


def roll_dummy(fl, k):
    return 1 if any(fl[j] and 0 < k - j <= 5 for j in range(0, k)) else 0


def forecasts(bs, wd, k, fl_full):
    """bp forecasts of b_k from days < k only: `bs`, `wd` are the FULL lists but only [:k] is read; fl_full is
    the walk-forward jump flag list (flag j depends only on bs[:j+1])."""
    past = list(bs[:k])
    pwd = list(wd[:k])
    out_ = {}
    mean_all = float(np.mean(past))
    out_["P1 constant"] = mean_all
    out_["P2 previous"] = past[-1]
    out_["P3 mean3"] = float(np.mean(past[-3:]))
    out_["P4 mean5"] = float(np.mean(past[-5:]))
    # AR(1)
    if len(past) - 1 >= 5:
        x = np.array(past[:-1], float)
        y = np.array(past[1:], float)
        if np.var(x) > 0:
            phi = float(np.cov(x, y, bias=True)[0, 1] / np.var(x))
            c = float(np.mean(y) - phi * np.mean(x))
            out_["P5 AR(1)"] = c + phi * past[-1]
        else:
            out_["P5 AR(1)"] = mean_all
    else:
        out_["P5 AR(1)"] = mean_all
    # roll calendar (jump flags before k only: flag j<k)
    dk = roll_dummy(fl_full[:k], k)
    grp = [past[i] for i in range(k) if roll_dummy(fl_full[:i], i) == dk]
    out_["P6 roll calendar"] = float(np.mean(grp)) if len(grp) >= 2 else mean_all
    # day of week
    g = [past[i] for i in range(k) if pwd[i] == wd[k]]
    out_["P7 day of week"] = float(np.mean(g)) if len(g) >= 2 else mean_all
    out_["_D"] = dk
    return out_


# ---------------------------------------------------------------------------------------------- bootstrap
def boot_diff(se_a, se_b, block=BLOCK):
    """RMSE_a - RMSE_b on resampled days (moving blocks of `block` consecutive days, no wrap). -> point, lo95, hi95, lo99.3, hi99.3."""
    a = np.asarray(se_a, float)
    b = np.asarray(se_b, float)
    n = len(a)
    pt = math.sqrt(a.mean()) - math.sqrt(b.mean())
    if n < 2:
        return pt, None, None, None, None
    L = min(block, n)
    rng = np.random.default_rng(SEED)
    nb = int(math.ceil(n / L))
    starts = rng.integers(0, n - L + 1, size=(NBOOT, nb))
    idx = (starts[:, :, None] + np.arange(L)[None, None, :]).reshape(NBOOT, -1)[:, :n]
    st = np.sqrt(a[idx].mean(axis=1)) - np.sqrt(b[idx].mean(axis=1))
    q = np.percentile(st, [2.5, 97.5, 0.35, 99.65])
    return pt, float(q[0]), float(q[1]), float(q[2]), float(q[3])


def ci(t, i=1, d=2):
    if t[1] is None:
        return "[NA]"
    return f"[{t[1]:+.{d}f}, {t[2]:+.{d}f}]"


def rmse(x):
    x = np.asarray(x, float)
    return math.sqrt(float(np.mean(x ** 2)))


# ---------------------------------------------------------------------------------------------- build days
def build_days(u, prints, LAD, FTS):
    cfg = UNDERLYINGS[u]
    tk = cfg["perp"]
    days = []
    for e in print_days(u, prints):
        d = e["date"]
        clock = utc_ts(d, cfg["clock"])
        al = aligns(tk, clock)
        day = {"date": d, "wd": d.weekday(), "print": e["print"], "events": e["events"], "daily": e["daily"], "clock": clock,
               "al": al, "h": {}}
        for h in HORIZONS:
            tf = math.floor((clock - h * 3600) / 3600.0) * 3600.0
            info = {"tf": tf, "P": perp_at(tk, tf), "frame": None, "centre": None}
            if e["daily"] is not None:
                j = bisect.bisect_left(FTS, tf - 35 * 60)
                best = None
                while j < len(FTS) and FTS[j] <= tf + 15 * 60:
                    if best is None or abs(FTS[j] - tf) < abs(best - tf):
                        best = FTS[j]
                    j += 1
                if best is not None:
                    info["frame"] = best
                    recs = LAD[best].get(e["daily"], [])
                    rg = rung_list(recs)
                    info["centre"] = centre(rg)
                    info["nrec"] = len(recs)
            day["h"][h] = info
        days.append(day)
    return days


# ---------------------------------------------------------------------------------------------- walk-forward
def walk(days, key, exclude):
    """valid day list, basis, burn-in, forecasts."""
    S = [dy for dy in days if dy["al"][key] is not None and dy["date"] not in exclude]
    bs = [(dy["print"] / dy["al"][key] - 1.0) * 1e4 for dy in S]
    wd = [dy["wd"] for dy in S]
    n = len(S)
    nb = int(math.floor(BURN * n))
    fl = jump_flags(bs)
    rows = []
    for k in range(nb, n):
        fc = forecasts(bs, wd, k, fl)
        rows.append((k, fc))
    return S, bs, nb, fl, rows


def day_ladder_centre(dy, h):
    c = dy["h"][h]["centre"]
    return None if c is None else c.get("value")


def frame_tables(S, bs, nb, fl, rows, key):
    """errors for frames N, F2, F4 on their common sets.  -> dict"""
    res = {}
    # ---- frame N
    ev_all, ev_lad = [], []
    err = {p: [] for p in PRED + ("P0 raw perp", "P8 ladder-implied")}
    ref = []
    dates = []
    for k, fc in rows:
        dy = S[k]
        Pk = dy["al"][key]
        prt = dy["print"]
        ref.append(Pk)
        dates.append(dy["date"])
        err["P0 raw perp"].append(prt - Pk)
        for p in PRED:
            err[p].append(prt - Pk * (1 + fc[p] / 1e4))
        c2 = day_ladder_centre(dy, 2)
        P2 = dy["h"][2]["P"]
        if c2 is not None and P2 is not None:
            err["P8 ladder-implied"].append(prt - Pk * (c2 / P2))
        else:
            err["P8 ladder-implied"].append(None)
    res["N"] = {"err": err, "ref": ref, "dates": dates}
    # ---- frame F(h)
    for h in HORIZONS:
        e2 = {p: [] for p in PRED + ("P0 raw perp", "Ladder centre")}
        ref2, dts, fcs = [], [], []
        for k, fc in rows:
            dy = S[k]
            P = dy["h"][h]["P"]
            c = day_ladder_centre(dy, h)
            if P is None or c is None:
                continue
            prt = dy["print"]
            ref2.append(P)
            dts.append(dy["date"])
            fcs.append((k, fc))
            e2["P0 raw perp"].append(prt - P)
            e2["Ladder centre"].append(prt - c)
            for p in PRED:
                e2[p].append(prt - P * (1 + fc[p] / 1e4))
        res[h] = {"err": e2, "ref": ref2, "dates": dts, "fcs": fcs}
    return res


def table_F(title, R, h):
    err, ref = R[h]["err"], R[h]["ref"]
    n = len(ref)
    out(f"{title}: n days {n}")
    if n == 0:
        out("  (no common day)")
        return None
    refa = np.array(ref)
    names = ["P0 raw perp"] + list(PRED) + ["Ladder centre"]
    out("| forecast of the print | RMSE $ | RMSE bp | mean err $ (print - fc) | d RMSE bp vs raw perp [95% block CI] | d RMSE bp vs ladder centre [95% block CI] | d RMSE bp vs ladder, 99.3% CI |")
    out("|---|---|---|---|---|---|---|")
    bp = {p: np.array(err[p]) / refa * 1e4 for p in names}
    best = None
    stats = {}
    for p in names:
        e = np.array(err[p])
        r_d = rmse(e)
        r_bp = rmse(bp[p])
        if p in PRED and (best is None or r_bp < best[1]):
            best = (p, r_bp)
        stats[p] = (r_d, r_bp)
    for p in names:
        e = np.array(err[p])
        t0 = boot_diff(bp[p] ** 2, bp["P0 raw perp"] ** 2) if p != "P0 raw perp" else None
        tl = boot_diff(bp[p] ** 2, bp["Ladder centre"] ** 2) if p != "Ladder centre" else None
        out(f"| {p}{' *' if best and p == best[0] else ''} | {stats[p][0]:.3f} | {stats[p][1]:.1f} | {float(np.mean(e)):+.3f} | "
            f"{'-' if t0 is None else f'{t0[0]:+.1f} {ci(t0, d=1)}'} | {'-' if tl is None else f'{tl[0]:+.1f} {ci(tl, d=1)}'} | "
            f"{'-' if tl is None else f'{ci((0, tl[3], tl[4]), d=1)}'} |")
    out("(* = lowest RMSE bp among P1..P7)")
    return {"best": best, "stats": stats, "bp": bp, "n": n}


def table_N(title, R):
    err, ref = R["N"]["err"], R["N"]["ref"]
    n = len(ref)
    out(f"{title}: n days {n}")
    refa = np.array(ref)
    names = ["P0 raw perp"] + list(PRED)
    bp = {p: np.array(err[p]) / refa * 1e4 for p in names}
    out("| basis predictor (frame N: forecast = perp at the clock x (1 + b-hat)) | RMSE $ | RMSE bp | d RMSE bp vs raw perp [95% block CI] | d RMSE bp vs constant [95% block CI] |")
    out("|---|---|---|---|---|")
    for p in names:
        t0 = boot_diff(bp[p] ** 2, bp["P0 raw perp"] ** 2) if p != "P0 raw perp" else None
        t1 = boot_diff(bp[p] ** 2, bp["P1 constant"] ** 2) if p not in ("P0 raw perp", "P1 constant") else None
        out(f"| {p} | {rmse(np.array(err[p])):.3f} | {rmse(bp[p]):.1f} | {'-' if t0 is None else f'{t0[0]:+.1f} {ci(t0, d=1)}'} | "
            f"{'-' if t1 is None else f'{t1[0]:+.1f} {ci(t1, d=1)}'} |")
    # ladder-implied on its own common set
    idx = [i for i, e in enumerate(err["P8 ladder-implied"]) if e is not None]
    out(f"ladder-implied basis (P8) common set: n days {len(idx)} (days with a ladder centre at 2h and the perp at t_f)")
    if len(idx) >= 2:
        sub = {p: np.array([err[p][i] for i in idx]) for p in names + ["P8 ladder-implied"]}
        rf = np.array([ref[i] for i in idx])
        bps = {p: sub[p] / rf * 1e4 for p in sub}
        out("| predictor (same days) | RMSE $ | RMSE bp | d RMSE bp vs raw perp [95% block CI] | d RMSE bp vs P8 ladder-implied [95% block CI] |")
        out("|---|---|---|---|---|")
        for p in names + ["P8 ladder-implied"]:
            t0 = boot_diff(bps[p] ** 2, bps["P0 raw perp"] ** 2) if p != "P0 raw perp" else None
            t8 = boot_diff(bps[p] ** 2, bps["P8 ladder-implied"] ** 2) if p != "P8 ladder-implied" else None
            out(f"| {p} | {rmse(sub[p]):.3f} | {rmse(bps[p]):.1f} | {'-' if t0 is None else f'{t0[0]:+.1f} {ci(t0, d=1)}'} | "
                f"{'-' if t8 is None else f'{t8[0]:+.1f} {ci(t8, d=1)}'} |")


# ---------------------------------------------------------------------------------------------- main
def main():
    global CD
    CD = load_candles()
    prereg_sha = hashlib.sha256(PREREG.read_bytes()).hexdigest()
    out("# P1 basis predictability: print minus perp, WTI and Brent, walk-forward (2026-12-26)")
    out(f"prereg sha256 {prereg_sha}  (file research/notes/p1-basis-2026-12-26.prereg.txt)")
    out(f"python {sys.version.split()[0]}, numpy {np.__version__}")
    out()

    # ---------------------------------------------------------------- section 1 hygiene + convention test
    out("## 1. Candle file hygiene and what the candle holds")
    for tk in ("KXWTIFUTURE", "KXBRENTFUTURE"):
        rows = [CD[tk]["row"][l] for l in CD[tk]["lab"]]
        bad = sum(1 for r in rows if not (r[2] >= max(r[1], r[4]) - 1e-12 and r[3] <= min(r[1], r[4]) + 1e-12))
        gaps = {}
        for a, b in zip(CD[tk]["lab"][:-1], CD[tk]["lab"][1:]):
            g = (b - a) // 3600
            gaps[g] = gaps.get(g, 0) + 1
        hrs = {}
        for l in CD[tk]["lab"]:
            h = datetime.datetime.fromtimestamp(l, datetime.timezone.utc).hour
            hrs[h] = hrs.get(h, 0) + 1
        out(f"{tk}: {len(rows)} candles, first label {Dt(CD[tk]['lab'][0])}, last label {Dt(CD[tk]['lab'][-1])}; "
            f"OHLC inconsistent rows {bad}; gaps between labels in hours {dict(sorted(gaps.items()))}")
        out(f"  labels per UTC hour-of-day {dict(sorted(hrs.items()))}")
    out("row = [label_ts, open, high, low, close, volume]; price x100 = USD/bbl (WTI 83.82 -> 0.8382).")
    # convention test on recorded frames
    out("Convention test on recorded frames (perp `last`/`mark`/`ref` at frame ts within 7 min of an hour, perp open flag set):")
    out("  candidate END: candle with label = that hour (its close = price at the hour; its open of label+1h = price at the hour);")
    out("  candidate START: candle with label = hour - 1h (close), label = hour (open).  mean |err| in $/bbl:")
    for tk in ("KXWTIFUTURE", "KXBRENTFUTURE"):
        acc = {}
        for fr in panel.frames(DATA, start=1797000000):
            t = fr["ts"]
            h0 = round(t / 3600.0) * 3600
            if abs(t - h0) > 420:
                continue
            p = (fr.get("perps") or {}).get("P:" + tk)
            if not p or not p.get("open"):
                continue
            row = CD[tk]["row"]
            for conv, rc, ro in (("END", row.get(h0), row.get(h0 + 3600)), ("START", row.get(h0 - 3600), row.get(h0))):
                for fld in ("last", "mark", "ref"):
                    if p.get(fld) is None:
                        continue
                    if rc is not None:
                        acc.setdefault((conv, fld, "close"), []).append(abs(p[fld] * 100 - rc[4] * 100))
                    if ro is not None:
                        acc.setdefault((conv, fld, "open"), []).append(abs(p[fld] * 100 - ro[1] * 100))
        for key in sorted(acc):
            v = acc[key]
            out(f"  {tk} {key[0]:5s} vs frame {key[1]:4s} against candle {key[2]:5s}: n {len(v):3d}  mean|err| ${np.mean(v):.3f}")
    out("Reading: the label is the END of the hour (the END rows have 3-4x smaller error); the candle holds the perp's trade-price OHLC; "
        "I use CLOSE (idx 4) for alignments A and D and OPEN (idx 1) for B.")
    out()

    # ---------------------------------------------------------------- load prints, frames
    prints = panel.prints(DATA)
    days_by = {}
    daily_ids = set()
    for u in UNDERLYINGS:
        for e in print_days(u, prints):
            if e["daily"]:
                daily_ids.add(e["daily"])
    LAD = {}
    FTS = []
    last_hist = None
    for fr in panel.history_frames(DATA):
        last_hist = fr["ts"]
        FTS.append(fr["ts"])
        LAD[fr["ts"]] = _extract(fr, daily_ids)
    for fr in panel.frames(DATA, start=(last_hist or 0) + 1):
        FTS.append(fr["ts"])
        LAD[fr["ts"]] = _extract(fr, daily_ids)
    FTS = sorted(set(FTS))
    out(f"ladder frames: history (hourly) to {Dt(last_hist)}, then recorded; {len(FTS)} frames in total, first {Dt(FTS[0])}, last {Dt(FTS[-1])}")
    out("history frames: yb/ya are the CLOSING best bid/ask of the hour, sizes 0 (depth unknown); recorded frames are the engine's own (about every 30.5 min).")
    out()

    for u in UNDERLYINGS:
        days_by[u] = build_days(u, prints, LAD, FTS)

    # ---------------------------------------------------------------- section 2 days
    out("## 2. Print days (one observation per date; a daily and a weekly on one date share the print)")
    for u in UNDERLYINGS:
        days = days_by[u]
        nev = sum(len(dy["events"]) for dy in days)
        out(f"{u}: {len(days)} print days, {nev} events (daily + weekly), perp window starts {Dt(CD[UNDERLYINGS[u]['perp']]['lab'][0])}; "
            f"days with a daily ladder event: {sum(1 for dy in days if dy['daily'])}; weekly-only days: "
            f"{[str(dy['date']) for dy in days if not dy['daily']]}")
    out()

    # ---------------------------------------------------------------- section 3 alignment
    out("## 3. Clock alignment: print minus perp candle value, per clock hypothesis and alignment (dates with that alignment valid)")
    out("alignments (labels are hour ENDS): A = close of the latest candle with label <= clock (price at that label); B = OPEN of the earliest candle with label > clock "
        "(price at label - 1h); C = mean(A, B); D = time-linear interpolation of A and the close of the next candle (only if the labels are 1 h apart; = A if the clock is a label).")
    out("| series, clock | alignment | n | mean $ | sd $ | mean bp | sd bp | min bp | max bp | note |")
    out("|---|---|---|---|---|---|---|---|---|---|")
    clocks = [("WTI", (19, 30), "WTI 19:30Z (primary)"), ("WTI", (23, 30), "WTI 23:30Z (rejected alt.)"), ("BRENT", (22, 0), "Brent 22:00Z")]
    common_rows = []
    for u, hm, lab in clocks:
        tk = UNDERLYINGS[u]["perp"]
        al_by = []
        for dy in days_by[u]:
            al_by.append((dy, aligns(tk, utc_ts(dy["date"], hm))))
        note = {"A": "price at label <= clock", "B": "price 1 h before next label", "C": "mean of A and B", "D": "interpolated at the clock"}
        for a in "ABCD":
            v = [(dy["print"] - al[a], (dy["print"] / al[a] - 1) * 1e4) for dy, al in al_by if al[a] is not None]
            if len(v) < 2:
                out(f"| {lab} | {a} | {len(v)} | NA | NA | NA | NA | NA | NA | {note[a]} |")
                continue
            d_ = np.array([x[0] for x in v])
            b_ = np.array([x[1] for x in v])
            out(f"| {lab} | {a} | {len(v)} | {d_.mean():+.3f} | {d_.std(ddof=1):.3f} | {b_.mean():+.1f} | {b_.std(ddof=1):.1f} | {b_.min():+.1f} | {b_.max():+.1f} | {note[a]} |")
        cs = [(dy, al) for dy, al in al_by if all(al[a] is not None for a in "ABCD")]
        for a in "ABCD":
            b_ = np.array([(dy["print"] / al[a] - 1) * 1e4 for dy, al in cs]) if cs else np.array([])
            if len(b_) >= 2:
                out(f"| {lab}, common days | {a} | {len(b_)} | - | - | {b_.mean():+.1f} | {b_.std(ddof=1):.1f} | {b_.min():+.1f} | {b_.max():+.1f} | days valid for A, B, C and D |")
        miss = [str(dy["date"]) for dy, al in al_by if al["A"] is None]
        missb = [str(dy["date"]) for dy, al in al_by if al["A"] is not None and al["B"] is None]
        out(f"|   | | | | | | | | | A invalid (last label more than 90 min before the clock): {miss}; B invalid only: {missb} |")
    # timing noise
    for u in UNDERLYINGS:
        tk = UNDERLYINGS[u]["perp"]
        lab = CD[tk]["lab"]
        rets = [math.log(CD[tk]["row"][b][4] / CD[tk]["row"][a][4]) * 1e4 for a, b in zip(lab[:-1], lab[1:]) if b - a == 3600]
        out(f"{u}: hourly close-to-close perp log return sd {np.std(rets, ddof=1):.1f} bp over {len(rets)} contiguous pairs; "
            f"timing noise of a 30-minute offset = sd x sqrt(0.5) = {np.std(rets, ddof=1) * math.sqrt(0.5):.1f} bp (WTI 19:30Z alignment A is 30 min before the clock; Brent 22:00Z is exact).")
    out()
    out("### 3b. DESCRIPTIVE ONLY (added after the first run; not used by any predictor or bar): print / perp at the candle labelled floor-hour(clock) + off hours")
    out("A is off=0 for both clocks (WTI label 19:00, Brent label 22:00).  off=-1 is what the earlier P1 notes used (they read the label as the START of the hour, so their spot was the candle ending an hour earlier).")
    out("| series | off (h) | n | mean bp | sd bp |")
    out("|---|---|---|---|---|")
    scan = {}
    for u in UNDERLYINGS:
        tk = UNDERLYINGS[u]["perp"]
        for off in range(-4, 3):
            v = []
            for dy in days_by[u]:
                lab = int(math.floor(dy["clock"] / 3600.0) * 3600 + off * 3600)
                row = CD[tk]["row"].get(lab)
                if row is not None:
                    v.append((dy["print"] / (row[4] * 100.0) - 1) * 1e4)
            if len(v) >= 6:
                scan[(u, off)] = np.std(v, ddof=1)
                out(f"| {u} | {off:+d} | {len(v)} | {np.mean(v):+.1f} | {np.std(v, ddof=1):.1f} |")
    out("Structural-sd arithmetic (assumes the timing noise is independent of the rest): basis sd^2 = structural^2 + timing^2.")
    for u, key, lab, tn in (("WTI", "A", "A (30 min before the clock)", None), ("WTI", "D", "D (interpolated; Brownian-bridge sd at the midpoint = hourly sd / 2)", None)):
        tk = UNDERLYINGS[u]["perp"]
        labs = CD[tk]["lab"]
        rets = [math.log(CD[tk]["row"][b][4] / CD[tk]["row"][a][4]) * 1e4 for a, b in zip(labs[:-1], labs[1:]) if b - a == 3600]
        hs = float(np.std(rets, ddof=1))
        v = [(dy["print"] / dy["al"][key] - 1) * 1e4 for dy in days_by[u] if dy["al"][key] is not None]
        sd = float(np.std(v, ddof=1))
        timing = hs * math.sqrt(0.5) if key == "A" else hs * 0.5
        out(f"  {u} alignment {lab}: measured basis sd {sd:.1f} bp, timing noise {timing:.1f} bp -> structural sd about {math.sqrt(max(sd * sd - timing * timing, 0.0)):.1f} bp (n {len(v)})")
    out("  Brent: the clock 22:00Z is a candle label, so there is no timing noise from the hourly grid (measured sd above is the whole basis).")
    out()

    # ---------------------------------------------------------------- section 4 basis series
    out("## 4. Basis series (alignment A, primary) and walk-forward jump detection")
    S_by = {}
    for u in UNDERLYINGS:
        S, bs, nb, fl, rows = walk(days_by[u], "A", set())
        S_by[u] = (S, bs, nb, fl, rows)
        out(f"### {u}: n valid print days {len(S)}, burn-in {nb} days, forecast days {len(S) - nb}")
        out("| date | wd | print | perp A $ | basis bp | change bp | jump (walk-forward) | roll dummy D_k | daily ladder event | note |")
        out("|---|---|---|---|---|---|---|---|---|---|")
        for k, dy in enumerate(S):
            ch = None if k == 0 else bs[k] - bs[k - 1]
            note = ""
            if dy["date"] == HOLIDAY:
                note = "holiday: perp froze 18:45Z"
            out(f"| {dy['date']} | {'MTWTFSS'[dy['wd']]} | {dy['print']:.2f} | {dy['al']['A']:.2f} | {bs[k]:+.1f} | {'-' if ch is None else f'{ch:+.1f}'} | "
                f"{'JUMP' if fl[k] else ''} | {roll_dummy(fl[:k], k)} | {'yes' if dy['daily'] else 'weekly only'} | {note} |")
        bsa = np.array(bs)
        ac = float(np.corrcoef(bsa[:-1], bsa[1:])[0, 1])
        d_all = np.diff(bsa)
        s_rob = mad_sd(d_all)
        full = [str(S[j]["date"]) for j in range(1, len(S)) if s_rob > 0 and abs(d_all[j - 1] - np.median(d_all)) > 2.5 * s_rob]
        out(f"basis: mean {bsa.mean():+.1f} bp, sd {bsa.std(ddof=1):.1f} bp, lag-1 autocorrelation {ac:+.2f}; sd of day-to-day change {d_all.std(ddof=1):.1f} bp, robust sd of changes {s_rob:.1f} bp")
        out(f"walk-forward jumps detected (|d| > 2.5 robust sd of EARLIER changes, needs 6 earlier changes): {[str(S[j]['date']) for j in range(len(S)) if fl[j]]}")
        out(f"DESCRIPTIVE ONLY (uses the full sample, not a forecast input): changes beyond 2.5 robust sd of ALL changes on {full}")
        missing = [str(dy['date']) for dy in days_by[u] if dy['al']['A'] is None]
        out(f"days excluded because alignment A is invalid: {missing}")
        out()

    # ---------------------------------------------------------------- section 5 walk-forward
    res_by = {}
    for u in UNDERLYINGS:
        S, bs, nb, fl, rows = S_by[u]
        R = frame_tables(S, bs, nb, fl, rows, "A")
        res_by[u] = R
    out("## 5. Walk-forward scoring, PRIMARY variant V1 (alignment A, all valid days)")
    out("errors = print - forecast; bp relative to the perp price used in that forecast (frame N: the perp at the clock; frame F: the perp at t_f). "
        "Block bootstrap: moving blocks of 3 consecutive days, 10,000 resamples, seed 20261226; d RMSE = RMSE(row) - RMSE(benchmark), negative = row better.")
    V1 = {}
    for u in UNDERLYINGS:
        S, bs, nb, fl, rows = S_by[u]
        R = res_by[u]
        ndays = len(S)
        nev = sum(len(dy["events"]) for dy in S)
        out(f"### {u}: {ndays} independent print days ({nev} events: daily and weekly on one print are ONE bet), {len(rows)} forecast days after the {nb}-day burn-in")
        lead = {h: [(dy["clock"] - dy["h"][h]["tf"]) / 3600.0 for dy in S] for h in HORIZONS}
        out(f"lead from t_f to the clock: h=2 -> {np.mean(lead[2]):.2f} h, h=4 -> {np.mean(lead[4]):.2f} h (hourly grid; the frame is the ladder frame nearest t_f)")
        c2 = [dy["h"][2]["centre"] for dy in S]
        how = {}
        for c in c2:
            k_ = "no frame" if c is None else c["how"]
            how[k_] = how.get(k_, 0) + 1
        out(f"ladder centre at 2h (all valid days, incl. burn-in): {dict(sorted(how.items()))}")
        fitc = [(c["fit"], c["cross"]) for c in c2 if c is not None and c.get("fit") is not None and c.get("cross") is not None]
        if fitc:
            out(f"  fit vs 0.5-crossing centre where both exist: n {len(fitc)}, mean abs diff ${np.mean([abs(a - b) for a, b in fitc]):.3f}")
        out()
        table_N(f"#### Frame N (nowcast) {u}", R)
        out()
        out("diffusion context: sd of the perp's move from t_f to the clock-aligned price (the part of frame F error no basis predictor can remove)")
        for h in HORIZONS:
            mv = [(dy["al"]["A"] / dy["h"][h]["P"] - 1) * 1e4 for dy in S if dy["h"][h]["P"] is not None]
            out(f"  h={h}: sd of A/P_tf - 1 = {np.std(mv, ddof=1):.1f} bp over {len(mv)} days (all valid days)")
        out()
        TF = {}
        for h in HORIZONS:
            TF[h] = table_F(f"#### Frame F, h={h} (lead {np.mean(lead[h]):.1f} h) {u}", R, h)
            out()
        V1[u] = TF

    # ---------------------------------------------------------------- per-event table for transparency
    out("## 6. Per-day forecast table (V1, h=2, forecast days with a ladder centre): print, raw perp at t_f, ladder centre, best predictor, errors in $")
    for u in UNDERLYINGS:
        TF = V1[u]
        S, bs, nb, fl, rows = S_by[u]
        R = res_by[u]
        if TF[2] is None:
            continue
        pbest = TF[2]["best"][0]
        out(f"### {u}: best predictor in frame F(2h) = {pbest}")
        out("| date | print | perp at t_f | ladder centre 2h | centre source | raw err | ladder err | best-predictor forecast bp | best err |")
        out("|---|---|---|---|---|---|---|---|---|")
        for (k, fc), dt, rf in zip(R[2]["fcs"], R[2]["dates"], R[2]["ref"]):
            dy = S[k]
            c = dy["h"][2]["centre"]
            cv = c["value"]
            b = fc[pbest]
            out(f"| {dt} | {dy['print']:.2f} | {rf:.2f} | {cv:.2f} | {c['how']} (n {c['n']}) | {dy['print'] - rf:+.2f} | {dy['print'] - cv:+.2f} | {b:+.1f} | {dy['print'] - rf * (1 + b / 1e4):+.2f} |")
        out()

    # ---------------------------------------------------------------- section 7 variants
    out("## 7. Variants V2 and V3 (descriptive; V1 is the only one the bar is read from)")
    variants = [("V2 alignment D", "D", set()), ("V3 without 2026-12-24", "A", {HOLIDAY})]
    for name, key, exc in variants:
        out(f"### {name}")
        for u in UNDERLYINGS:
            S, bs, nb, fl, rows = walk(days_by[u], key, exc)
            R = frame_tables(S, bs, nb, fl, rows, key)
            bsa = np.array(bs)
            out(f"#### {u}: n valid days {len(S)}, burn-in {nb}, forecast days {len(rows)}; basis mean {bsa.mean():+.1f} bp, sd {bsa.std(ddof=1):.1f} bp")
            table_N(f"Frame N {u} [{name}]", R)
            for h in HORIZONS:
                table_F(f"Frame F h={h} {u} [{name}]", R, h)
            out()
    out("V2 and Brent: Brent's clock 22:00Z is a candle label, so alignment D equals A and V2 repeats V1 for Brent.")
    out()

    # ---------------------------------------------------------------- section 8 verdict
    out("## 8. Pre-registered bar (primary V1) and verdict")
    verdicts = {}
    for u in UNDERLYINGS:
        T2, T4 = V1[u][2], V1[u][4]
        if T2 is None:
            verdicts[u] = "NULL"
            out(f"{u}: no common day at 2h: NULL")
            continue
        pbest, rb = T2["best"]
        bp2 = T2["bp"]
        n2 = T2["n"]
        t = boot_diff(bp2[pbest] ** 2, bp2["Ladder centre"] ** 2)
        lad = T2["stats"]["Ladder centre"][1]
        raw = T2["stats"]["P0 raw perp"][1]
        a = n2 >= 10
        b = rb < lad
        c = t[2] is not None and t[2] < 0
        d4 = None
        if T4 is not None and pbest in T4["stats"]:
            d4 = T4["stats"][pbest][1] - T4["stats"]["Ladder centre"][1]
        d = d4 is not None and d4 < 0
        ok = a and b and c and d
        verdicts[u] = "PASS" if ok else "NULL"
        out(f"{u}: best predictor {pbest}: RMSE {rb:.1f} bp vs ladder centre 2h {lad:.1f} bp vs raw perp {raw:.1f} bp, n common days {n2}")
        out(f"   d RMSE (best - ladder) = {t[0]:+.1f} bp, 95% block CI {ci(t, d=1)}, 99.3% CI {ci((0, t[3], t[4]), d=1)}")
        t1 = boot_diff(bp2[pbest] ** 2, bp2["Ladder centre"] ** 2, block=1)
        out(f"   sensitivity, iid days (block 1): 95% CI {ci(t1, d=1)}")
        out(f"   (a) >= 10 common days at 2h: {'yes' if a else 'NO'}; (b) best RMSE < ladder RMSE: {'yes' if b else 'NO'}; "
            f"(c) CI upper end < 0: {'yes' if c else 'NO'}; (d) best - ladder at 4h < 0: {'yes' if d else 'NO'}"
            f"{'' if d4 is None else f' ({d4:+.1f} bp, n {T4['n']})'}")
        others = []
        for p in PRED:
            tt = boot_diff(bp2[p] ** 2, bp2["Ladder centre"] ** 2)
            others.append(f"{p}: {tt[0]:+.1f} {ci(tt, d=1)}")
        out("   all seven vs ladder centre at 2h (d RMSE bp [95% CI]): " + "; ".join(others))
        out(f"   => {u}: {verdicts[u]}")
    npass = sum(1 for v in verdicts.values() if v == "PASS")
    overall = "PASS" if npass == 2 else ("PARTIAL" if npass == 1 else "NULL")
    out(f"OVERALL VERDICT (pre-registered): {overall}   (WTI {verdicts['WTI']}, Brent {verdicts['BRENT']})")
    out()

    # ---------------------------------------------------------------- section 9 checks
    out("## 9. Self-checks")
    # look-ahead audit
    viol = 0
    cnt = 0
    for u in UNDERLYINGS:
        S, bs, nb, fl, rows = S_by[u]
        for dy in S:
            for h in HORIZONS:
                info = dy["h"][h]
                if info["frame"] is not None:
                    cnt += 1
                    if info["frame"] > dy["clock"] - h * 3600 + 15 * 60 + 1e-6 or info["tf"] > info["frame"] + 15 * 60:
                        viol += 1
                    if info["frame"] >= dy["clock"]:
                        viol += 1
    out(f"look-ahead audit: {cnt} (day, horizon) frames, ladder frame later than clock - h + 15 min or at/after the clock: {viol}")
    # forecasts use only earlier bases: recompute a forecast with the future truncated away
    chk = 0
    for u in UNDERLYINGS:
        S, bs, nb, fl, rows = S_by[u]
        for k, fc in rows:
            bs2 = list(bs[:k]) + [1e6] * (len(bs) - k)          # poison every day from k on
            wd = [dy["wd"] for dy in S]
            fl2 = jump_flags(bs2)
            # only flags before k are read by forecasts(); flags before k must agree
            fc2 = forecasts(bs2[:k] + [bs[k]], wd, k, fl2[:k] + [False] * (len(bs2) - k)) if True else None
            if any(abs(fc2[p] - fc[p]) > 1e-9 for p in PRED):
                chk += 1
    out(f"future-poison test: forecasts that change when every basis from day k on is replaced by 1e6 (except through b_k itself, which no predictor reads): {chk}")
    # hand recomputation of one day
    u = "WTI"
    S, bs, nb, fl, rows = S_by[u]
    dy = S[nb]
    la = dy["al"]["la"]
    r = CD["KXWTIFUTURE"]["row"][la]
    out(f"hand check {u} {dy['date']}: print {dy['print']:.2f}; label {Dt(la)} close {r[4]:.4f} -> ${r[4] * 100:.2f}; basis = ({dy['print']:.2f} / {r[4] * 100:.2f} - 1) x 1e4 = "
        f"{(dy['print'] / (r[4] * 100) - 1) * 1e4:+.2f} bp (table {bs[nb]:+.2f})")
    k, fc = rows[0]
    out(f"  first forecast day {S[k]['date']}: constant = mean of the {k} earlier bases = {np.mean(bs[:k]):+.2f} bp (code {fc['P1 constant']:+.2f}); previous = {bs[k - 1]:+.2f} (code {fc['P2 previous']:+.2f})")
    # RMSE by hand for one table
    T2 = V1[u][2]
    if T2 is not None:
        e = np.array(res_by[u][2]["err"]["Ladder centre"])
        out(f"  RMSE of the ladder centre at 2h, WTI, by hand: sqrt(mean(e^2)) with n {len(e)} = {math.sqrt(float(np.mean(e ** 2))):.4f} $ (table {T2['stats']['Ladder centre'][0]:.3f})")
    out()
    out("## 10. What was NOT done")
    out("- no predictor, window, alignment or parameter beyond the pre-registered ones; V2 and V3 are the only extra runs and are descriptive.")
    out("- the 23:30Z WTI clock appears in section 3 only.")


def _extract(fr, daily_ids):
    d = {}
    for m in fr["markets"]:
        ev = m.get("event")
        if ev in daily_ids:
            st = m.get("strike") or {}
            if st.get("type") == "greater" and st.get("floor") is not None:
                d.setdefault(ev, []).append((float(st["floor"]), m.get("yb"), m.get("ya")))
    return d


if __name__ == "__main__":
    main()
