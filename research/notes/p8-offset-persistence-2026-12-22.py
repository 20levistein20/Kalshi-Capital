#!/usr/bin/env python3
"""P8 offset-persistence test (2026-12-22). READ-ONLY research script.

Question: the daily ladders' fitted centre c differs from the perp ref/cs by a series-specific offset
(b = c - ref/cs).  Does that offset persist from the 12-21-close event to the 12-22-close event, and can a
strictly causal trailing median of past offsets predict the next frame's offset better than "zero offset"?

Run from anywhere:  python3 -I research/notes/p8-offset-persistence-2026-12-22.py
Reads only data/snaps/*/*.json.gz, data/meta/{perp_tape,settled,rules}.json.  Writes nothing, no network, no Kalshi tool,
imports nothing from engine/, strategies/ or fund/.  Deterministic (every bootstrap is seeded).  The ladder-fit and
loading code is COPIED from research/notes/p8-basis-audit-2026-12-22.py (fit_ladder, good_rungs, same gates).

Causality bookkeeping:
  * every offset b_t = c_t - ref_t/cs comes from ONE snapshot file (that frame's ladder quotes and perp quote).
  * Predictors at target frame t use ONLY fits from frames with index strictly < t (Section 2).  The target's own
    contemporaneous ref S_t = ref_t/cs is available at t (the perp ref is known at the stamp) and is the base of
    both predictors:   zero-offset: c_hat = S_t ;   corrected: c_hat = S_t + median(past offsets).
  * Section 4 uses settled outcomes (information from after the frame) and is labelled HINDSIGHT.
  * Section 1 / 3 are descriptive (whole-event statistics), not forecasts.
"""
import bisect
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import re
import warnings

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm, spearmanr

warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)

SER = {"KXBRENTD": "KXBRENTFUTURE", "KXWTI": "KXWTIFUTURE", "KXGOLDD": "KXGOLDPERP",
       "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE"}
ORDER = ["KXBRENTD", "KXWTI", "KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"]
Z = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M:%S")
Zm = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M")
T_ASSUMED_WTI_PRINT_UTC = (19, 30)  # ASSUMPTION carried from the earlier audit's brief, used only in Section 4
AUDIT_END_TS = dt.datetime(2026, 12, 22, 0, 21, 14, tzinfo=dt.timezone.utc).timestamp()  # [read] last frame of the earlier audit is 00:21:13.47Z; +0.53 s so it is not counted as 'after'

# fixed analysis rules, same as the earlier audit (decided before looking at results)
MID_LO, MID_HI, MAX_SPREAD, MIN_RUNGS = 0.03, 0.97, 0.05, 5
PERP_MAX_SPREAD_BPS, PERP_MAX_DEV = 60.0, 0.01
HIST_MAX_AGE_H, MAX_FRAME_GAP_S = 8.0, 50 * 60
KS = (4, 8, 12)
BOOT_B, BOOT_BLOCK, BOOT_SEED = 3000, 4, 20261222
ATM = 0.3989422804  # phi(0): d P(YES)/d c at the money = phi(0)/w  (P(YES) = Phi((c-K)/w), so dP = (dc/w)*0.4)


def hdr(s):
    print("\n" + "=" * 110 + "\n" + s + "\n" + "=" * 110)


def f(x, nd=3):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


def pct(a, q):
    return float(np.percentile(a, q)) if len(a) else float("nan")


def med(a):
    return float(np.median(a)) if len(a) else float("nan")


def evlabel(e):  # 'K:KXBRENTD-26DEC2217' -> '12-22'
    m = re.search(r"-26([A-Z]{3})(\d\d)", e)
    mon = {"DEC": "12", "JAN": "01"}[m.group(1)]
    return f"{mon}-{m.group(2)}"


# ------------------------------------------------------------------------------------------------ load
FILES = sorted(glob.glob(D("snaps", "*", "*.json.gz")))
FR = []
for fn in FILES:
    d = json.load(gzip.open(fn))
    FR.append({"ts": d["ts"], "ok": d["ok"], "markets": d["markets"], "perps": {p["ticker"]: p for p in d["perps"].values()}})
TAPE = json.load(open(D("meta", "perp_tape.json")))
SETTLED = json.load(open(D("meta", "settled.json")))
RULES = json.load(open(D("meta", "rules.json")))


def good_rungs(markets, event):
    out = []
    for m in markets:
        if m["event"] != event or not m.get("strike") or m["strike"]["type"] != "greater":
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or yb <= 0 or ya <= 0 or ya < yb:
            continue
        mid = (yb + ya) / 2
        if MID_LO - 1e-9 <= mid <= MID_HI + 1e-9 and ya - yb <= MAX_SPREAD + 1e-9:
            out.append((float(m["strike"]["floor"]), mid))
    return sorted(out)


def fit_ladder(rungs):
    """least squares of mid on Phi((c-K)/w); free centre c and width w>0 (copied from the earlier audit)."""
    K = np.array([r[0] for r in rungs])
    y = np.array([r[1] for r in rungs])
    span = max(K.max() - K.min(), 1e-9)
    k0 = 0.5 * (K.max() + K.min())
    c_int = None
    for a in range(len(K) - 1):
        if (y[a] - 0.5) * (y[a + 1] - 0.5) <= 0 and y[a] != y[a + 1]:
            c_int = K[a] + (0.5 - y[a]) * (K[a + 1] - K[a]) / (y[a + 1] - y[a])
            break
    starts = []
    for cc in ([c_int] if c_int is not None else []) + [k0, K.min(), K.max()]:
        for ww in (0.15, 0.5, 1.5):
            starts.append((cc, ww * span))

    def res(p):
        c, lw = p
        return norm.cdf((c - K) / math.exp(lw)) - y

    best = None
    for cc, ww in starts:
        try:
            r = least_squares(res, [cc, math.log(ww)], bounds=([K.min() - 5 * span, math.log(span * 1e-3)], [K.max() + 5 * span, math.log(span * 20)]), x_scale=[span, 1.0])
        except Exception:
            continue
        if best is None or r.cost < best.cost - 1e-15:
            best = r
    if best is None:
        return None
    c, w = float(best.x[0]), math.exp(best.x[1])
    at_bound = (abs(best.x[1] - math.log(span * 1e-3)) < 1e-6) or (abs(best.x[1] - math.log(span * 20)) < 1e-6) or \
               (abs(c - (K.min() - 5 * span)) < 1e-6) or (abs(c - (K.max() + 5 * span)) < 1e-6)
    rms = math.sqrt(2 * best.cost / len(K))
    return dict(c=c, w=w, rms=rms, n=len(K), in_range=bool(K.min() <= c <= K.max()), bound=bool(at_bound), ok=bool(best.success))


# ------------------------------------------------------------------------------------------------ section 0
hdr("0. DATA INVENTORY, SESSIONS AND THE FIT FUNNEL")
print(f"repo root: {ROOT}")
print(f"snapshot frames: {len(FR)}  first {Z(FR[0]['ts'])}Z  last {Z(FR[-1]['ts'])}Z  ok=True in {sum(1 for x in FR if x['ok'])}")
gaps = [round((b["ts"] - a["ts"]) / 60, 1) for a, b in zip(FR, FR[1:])]
print(f"frame spacing minutes: min {min(gaps)} median {med(gaps)} max {max(gaps)}; spacings > 40 min: {[g for g in gaps if g > 40]}")
print(f"perp_tape last row {Z(TAPE['KXBRENTFUTURE'][-1][0])}Z; settled.json ids: {len(SETTLED)}; earlier audit's last frame (hard-coded from its note): {Z(AUDIT_END_TS)}Z; frames after it: {sum(1 for x in FR if x['ts'] > AUDIT_END_TS)}")

# tape ref == snapshot ref check (the base S is the snapshot's perp ref)
tape_ts = {k: [r[0] for r in v] for k, v in TAPE.items() if k != "_spread"}
nchk = nok = 0
for x in FR:
    for s in ORDER:
        tk = SER[s]
        p = x["perps"][tk]
        i = bisect.bisect_left(tape_ts[tk], x["ts"] - 1.0)
        if i < len(tape_ts[tk]) and abs(tape_ts[tk][i] - x["ts"]) < 1.0:
            nchk += 1
            nok += abs(TAPE[tk][i][4] - p["ref"]) < 1e-9
print(f"snapshot perp ref vs tape col 4 at the same second (six perps, all frames): {nok}/{nchk} equal")

ev_close = {}
for x in FR:
    for m in x["markets"]:
        if m["series"] in SER:
            ev_close[m["event"]] = m["close"]

# perp open sessions per series: a session id increments on every closed -> open transition
SESS = {}
print("\nperp open/closed per frame and sessions (session = run of open frames; a reopen starts a new session and resets Version-A windows):")
for s in ORDER:
    sess, cur, prev = [], -1, None
    for x in FR:
        o = x["perps"][SER[s]]["open"]
        if o == 1 and prev != 1:
            cur += 1
        sess.append(cur if o == 1 else None)
        prev = o
    SESS[s] = sess
    runs = []
    for k in sorted({v for v in sess if v is not None}):
        idx = [i for i, v in enumerate(sess) if v == k]
        runs.append(f"session {k}: {Zm(FR[idx[0]]['ts'])}Z..{Zm(FR[idx[-1]]['ts'])}Z ({len(idx)} frames)")
    nclosed = sum(1 for v in sess if v is None)
    print(f"  {s:10s} {SER[s]:14s} closed frames {nclosed:3d}; " + "; ".join(runs))

# fits, one per (series, event, frame)
FITS = []
cnt = collections.Counter()
for fi, x in enumerate(FR):
    evs = collections.defaultdict(list)
    for m in x["markets"]:
        if m["series"] in SER:
            evs[(m["series"], m["event"])].append(m)
    for (s, e), ms in evs.items():
        p = x["perps"][SER[s]]
        rg = good_rungs(ms, e)
        cnt[(s, evlabel(e), "event-frames seen")] += 1
        if len(rg) < MIN_RUNGS:
            cnt[(s, evlabel(e), "< 5 qualifying rungs")] += 1
            continue
        mid_p = (p["bid"] + p["ask"]) / 2
        spb = (p["ask"] - p["bid"]) / mid_p * 1e4
        dev = abs(mid_p - p["ref"]) / p["ref"]
        cls = "closed" if p["open"] == 0 else ("open-ok" if (spb < PERP_MAX_SPREAD_BPS and dev < PERP_MAX_DEV) else "open-failing")
        ft = fit_ladder(rg)
        if ft is None or not ft["ok"] or ft["bound"]:
            cnt[(s, evlabel(e), "fit failed or at bound")] += 1
            continue
        ref_u = p["ref"] / p["cs"]
        FITS.append(dict(in_range=ft["in_range"], fi=fi, ts=x["ts"], s=s, e=e, ev=evlabel(e), cls=cls, c=ft["c"], w=ft["w"], rms=ft["rms"], n=ft["n"], ref=ref_u,
                         b=ft["c"] - ref_u, bps=(ft["c"] - ref_u) / ref_u * 1e4, hrs=(ev_close[e] - x["ts"]) / 3600.0,
                         close=ev_close[e], sess=SESS[s][fi]))
        cnt[(s, evlabel(e), "fit kept " + cls)] += 1
print("\nfunnel per (series, event close): event-frames seen / < 5 rungs / fit failed / kept closed-perp / kept open-ok / kept open-failing")
for s in ORDER:
    for ev in sorted({k[1] for k in cnt if k[0] == s}):
        g = lambda t: cnt.get((s, ev, t), 0)
        print(f"  {s:10s} {ev}  seen {g('event-frames seen'):3d} | <5 rungs {g('< 5 qualifying rungs'):3d} | failed {g('fit failed or at bound')} | closed {g('fit kept closed'):3d} | open-ok {g('fit kept open-ok'):3d} | open-failing {g('fit kept open-failing')}")
print(f"open-failing fits (perp open but spread >= {PERP_MAX_SPREAD_BPS:g} bps or |mid-ref|/ref >= {PERP_MAX_DEV:.0%}): {sum(1 for r in FITS if r['cls']=='open-failing')} (excluded from every table below); closed-perp fits excluded too")
print(f"fit rms (cents), all kept fits: median {med([r['rms']*100 for r in FITS]):.2f} p90 {pct([r['rms']*100 for r in FITS],90):.2f}; centres outside the rung strike range: {sum(1 for r in FITS if not r['in_range'])} of {len(FITS)}")

OK = [r for r in FITS if r["cls"] == "open-ok"]
EVS = {s: sorted({r["ev"] for r in OK if r["s"] == s}) for s in ORDER}
for s in ORDER:
    print(f"  events with open-ok fits, {s}: " + ", ".join(f"{ev} (close {Zm(next(r['close'] for r in OK if r['s']==s and r['ev']==ev))}Z)" for ev in EVS[s]))
E1, E2 = "12-21", "12-22"


def sel(s, ev, own=False, post=False):
    out = [r for r in OK if r["s"] == s and r["ev"] == ev]
    if own:  # frames at or after the previous event's close (the event's own trading day)
        pc = [r["close"] for r in OK if r["s"] == s and r["ev"] == E1][0]
        out = [r for r in out if r["ts"] >= pc]
    if post:
        out = [r for r in out if r["ts"] > AUDIT_END_TS]
    return sorted(out, key=lambda r: r["fi"])


# ------------------------------------------------------------------------------------------------ stats helpers
def acf1(seqs):
    """pooled lag-1 autocorrelation of several sequences (each demeaned by the pooled mean)."""
    allv = np.concatenate([np.asarray(q, float) for q in seqs if len(q)]) if seqs else np.array([])
    if len(allv) < 4:
        return float("nan")
    m = allv.mean()
    den = float(((allv - m) ** 2).sum())
    if den == 0:
        return float("nan")
    num = 0.0
    for q in seqs:
        q = np.asarray(q, float) - m
        if len(q) > 1:
            num += float((q[:-1] * q[1:]).sum())
    return num / den


def neff(n, rho):
    if n == 0:
        return 0.0
    if rho != rho or rho <= 0:
        return float(n)
    return n * (1 - rho) / (1 + rho)


def block_idx(lens, L, rng):
    """moving-block resample indices over concatenated sequences of the given lengths (blocks never cross a sequence boundary)."""
    starts = []
    off = 0
    for n in lens:
        if n >= L:
            starts += [off + i for i in range(n - L + 1)]
        off += n
    total = sum(lens)
    if not starts:
        return None
    nb = int(math.ceil(total / L))
    st = rng.choice(starts, size=nb)
    return np.concatenate([np.arange(a, a + L) for a in st])[:total]


def boot_ratio(abs0, absp, lens, seed):
    """90% block-bootstrap interval of mean(absp)/mean(abs0) and of mean(abs0 - absp)."""
    if sum(lens) < 2 * BOOT_BLOCK:
        return (float("nan"),) * 4
    rng = np.random.default_rng(seed)
    ratios, diffs = np.empty(BOOT_B), np.empty(BOOT_B)
    for i in range(BOOT_B):
        idx = block_idx(lens, BOOT_BLOCK, rng)
        if idx is None:
            return (float("nan"),) * 4
        a0, ap = abs0[idx].mean(), absp[idx].mean()
        ratios[i] = ap / a0 if a0 > 0 else np.nan
        diffs[i] = a0 - ap
    return (float(np.nanpercentile(ratios, 5)), float(np.nanpercentile(ratios, 95)), float(np.percentile(diffs, 5)), float(np.percentile(diffs, 95)))


def boot_median_diff(seq_a, seq_b, seed):
    """90% interval of median(B) - median(A) with independent moving-block bootstraps of each sequence."""
    a, b = np.asarray(seq_a, float), np.asarray(seq_b, float)
    if len(a) < 2 * BOOT_BLOCK or len(b) < 2 * BOOT_BLOCK:
        return float("nan"), float("nan")
    rng = np.random.default_rng(seed)
    out = np.empty(BOOT_B)
    for i in range(BOOT_B):
        ia, ib = block_idx([len(a)], BOOT_BLOCK, rng), block_idx([len(b)], BOOT_BLOCK, rng)
        out[i] = np.median(b[ib]) - np.median(a[ia])
    return float(np.percentile(out, 5)), float(np.percentile(out, 95))


# ------------------------------------------------------------------------------------------------ section 1
hdr("1. PERSISTENCE TEST: offset b = c - ref/cs, 12-21-close event vs 12-22-close event (open-ok perp frames only)")
print("b in dollars of underlying (bps of ref in brackets).  IQR = p25..p75 of b within the event.  'agree' = |median(E2) - median(E1)| <= mean of the two within-event IQR widths.")
print("E1 = 12-21-close event, all its open-ok fits (it is the front event from the weekend; Brent/WTI/natgas/copper perps reopened 12-20 22:59Z).")
print("E2-all = 12-22-close event, every open-ok fit (listed as a BACK event during 12-21, front event after 12-21 close).")
print("E2-own = E2 fits at/after E1's close (E2's own trading day).  E2-post = E2 fits strictly after the earlier audit's last frame (the only fully fresh frames).")
print("diff cents = (median E2 - median E1) / median w(E2) * 0.4 * 100 = the P(YES) shift at the money implied by the difference.\n")
print("series     | sample    | n fits | frames | median b $ (bps) | IQR p25..p75 $ | IQR width | min..max $ | median w $ | lag-1 acf of b | n_eff | IQR excludes 0?")
P1 = {}
for s in ORDER:
    for lab, rows in (("E1", sel(s, E1)), ("E2-all", sel(s, E2)), ("E2-own", sel(s, E2, own=True) if sel(s, E1) else []), ("E2-post", sel(s, E2, post=True))):
        if not rows:
            print(f"{s:10s} | {lab:9s} | 0")
            continue
        b = [r["b"] for r in rows]
        rho = acf1([b])
        P1[(s, lab)] = rows
        print(f"{s:10s} | {lab:9s} | {len(rows):4d} | {len({r['fi'] for r in rows}):4d} | {f(med(b),4):>8s} ({f(med([r['bps'] for r in rows]),1):>6s}) | {f(pct(b,25),4):>8s}..{f(pct(b,75),4):<8s} | {f(pct(b,75)-pct(b,25),4):>7s} | "
              f"{f(min(b),4):>8s}..{f(max(b),4):<8s} | {f(med([r['w'] for r in rows]),4):>7s} | {f(rho,2):>5s} | {neff(len(b), rho):.0f} | {'yes' if (pct(b,25) > 0 or pct(b,75) < 0) else 'NO'}")

print("\nthe test: difference of medians (E2 - E1), its 90% block-bootstrap interval (block 4, seeded, E1 and E2 resampled independently), and the verdict 'agree'")
print("series     | E2 sample | med E1 $ | med E2 $ | diff $ | diff bps | 90% CI of diff $ | mean IQR width $ | |diff|/IQR | agree | diff in cents at the money | paired same-frame median(b2-b1) $ [n frames] IQR")
PERS = {}
for s in ORDER:
    r1 = P1.get((s, "E1"))
    for lab in ("E2-all", "E2-own", "E2-post"):
        r2 = P1.get((s, lab))
        if not r1 or not r2:
            print(f"{s:10s} | {lab:9s} | n/a (E1 {len(r1) if r1 else 0}, E2 {len(r2) if r2 else 0} fits)")
            continue
        b1, b2 = [r["b"] for r in r1], [r["b"] for r in r2]
        m1, m2 = med(b1), med(b2)
        i1, i2 = pct(b1, 75) - pct(b1, 25), pct(b2, 75) - pct(b2, 25)
        im = 0.5 * (i1 + i2)
        ci = boot_median_diff(b1, b2, BOOT_SEED + ORDER.index(s))
        w2 = med([r["w"] for r in r2])
        # paired same-frame difference
        d1 = {r["fi"]: r["b"] for r in r1}
        pr = [r["b"] - d1[r["fi"]] for r in r2 if r["fi"] in d1]
        ref2 = med([r["ref"] for r in r2])
        PERS[(s, lab)] = dict(diff=m2 - m1, ratio=abs(m2 - m1) / im if im > 0 else float("nan"))
        print(f"{s:10s} | {lab:9s} | {m1:+.4f} | {m2:+.4f} | {m2-m1:+.4f} | {(m2-m1)/ref2*1e4:+7.1f} | [{f(ci[0],4)}, {f(ci[1],4)}] | {im:.4f} | {abs(m2-m1)/im:5.2f} | {'YES' if abs(m2-m1) <= im else 'NO ':3s} | "
              f"{(m2-m1)/w2*ATM*100:+6.2f}c | {f(med(pr),4) if pr else 'n/a'} [{len(pr)}] {f(pct(pr,25),4) if pr else ''}..{f(pct(pr,75),4) if pr else ''}")

print("\nthe offset drifts within E1 (see section 3), so also compare E2's own-day offsets with E1's LATE offsets (the last 8 and 4 open-ok E1 fits, which are the freshest information a trader holds when E1 closes):")
print("series     | E1 last-8 median $ [ages h of oldest..newest before E1 close] | E1 last-4 median $ | E2-own median $ [n] | E2-own - E1last8 $ | in cents at the money (median w of E2-own) | E2-own IQR width $ | |diff|/E2-own IQR")
for s in ORDER:
    r1 = sel(s, E1)
    r2 = P1.get((s, "E2-own"))
    if not r1 or not r2:
        continue
    pc_ = [r["close"] for r in r1][0]
    l8, l4 = r1[-8:], r1[-4:]
    m8, m4, m2 = med([r["b"] for r in l8]), med([r["b"] for r in l4]), med([r["b"] for r in r2])
    iq2 = pct([r["b"] for r in r2], 75) - pct([r["b"] for r in r2], 25)
    w2 = med([r["w"] for r in r2])
    print(f"{s:10s} | {m8:+.4f} [{(pc_-l8[0]['ts'])/3600:.1f}..{(pc_-l8[-1]['ts'])/3600:.1f}] | {m4:+.4f} | {m2:+.4f} [{len(r2)}] | {m2-m8:+.4f} | {(m2-m8)/w2*ATM*100:+.2f}c | {iq2:.4f} | {abs(m2-m8)/iq2 if iq2>0 else float('nan'):.2f}")

# ------------------------------------------------------------------------------------------------ section 2
hdr("2. STRICTLY CAUSAL PREDICTION OF THE OFFSET FROM PAST OFFSETS")
print(f"""Target = every open-ok fit (series s, event e, frame t).  Predictor of b_t uses fits from frames with index STRICTLY < t only.
  zero-offset  : c_hat = S_t                         -> error |b_t|
  corrected    : c_hat = S_t + median(history)       -> error |b_t - median(history)|,    S_t = perp ref/cs of frame t
History versions (windows of K = 4, 8, 12 fits, each window full, newest frame <= {MAX_FRAME_GAP_S//60} min before t, oldest <= {HIST_MAX_AGE_H:g} h before t, open-ok perp frames only):
  A  same event, same perp session  (window RESETS on a perp reopen; other events' fits never enter)
  B  series front-event offsets (the earliest-close event with an open-ok fit in each frame), across events AND across reopens (reaches into the previous event day)
  C  frozen prior-event median: for event e with previous event e' of the same series, targets are e's fits at/after e' close; predictor = median of e''s last K open-ok fits (nothing newer is used; the age limits do not apply, the median age is printed)
MAE in $ (and bps of ref), and as the implied error of P(YES) at the money in cents: mean over targets of |offset error|/w_t * 0.4 * 100 (w_t = that frame's fitted width).
Ratio = MAE corrected / MAE zero on the SAME targets; reduction = 1 - ratio.  CI = 90% moving-block bootstrap (block {BOOT_BLOCK}, {BOOT_B} draws, seeded, blocks never cross events).
n_eff = n (1-rho)/(1+rho) with rho the lag-1 autocorrelation of d_t = |b_t| - |b_t - median| pooled within events (no reduction if rho <= 0).  d_t > 0 means the correction helped.
Groups: E1 targets (12-21 close), E2-all (12-22 close, every open-ok frame), E2-own (E2 frames after E1's close), E2-post (E2 frames after {Zm(AUDIT_END_TS)}Z).\n""")

OKBY = collections.defaultdict(list)
for r in OK:
    OKBY[(r["s"], r["e"])].append(r)
for k in OKBY:
    OKBY[k].sort(key=lambda r: r["fi"])
FRONTFIT = {}  # (series, fi) -> front event fit
for r in sorted(OK, key=lambda r: (r["close"], r["fi"])):
    FRONTFIT.setdefault((r["s"], r["fi"]), r)
FRONTSEQ = {s: sorted([v for (ss, _), v in FRONTFIT.items() if ss == s], key=lambda r: r["fi"]) for s in ORDER}


def window_ok(hist, t, K):
    if len(hist) < K:
        return False
    h = hist[-K:]
    return t["ts"] - h[-1]["ts"] <= MAX_FRAME_GAP_S and t["ts"] - h[0]["ts"] <= HIST_MAX_AGE_H * 3600


def build(version, K):
    """list of (target fit, median offset prediction, hist) for all series."""
    out = []
    gate = collections.Counter()
    for s in ORDER:
        if version in ("A", "B"):
            for e in sorted({r["e"] for r in OK if r["s"] == s}, key=lambda e: ev_close[e]):
                seq = OKBY[(s, e)]
                for t in seq:
                    if version == "A":
                        hist = [h for h in seq if h["fi"] < t["fi"] and h["sess"] == t["sess"]]
                    else:
                        hist = [h for h in FRONTSEQ[s] if h["fi"] < t["fi"]]
                    gate[(s, "targets considered")] += 1
                    if not window_ok(hist, t, K):
                        gate[(s, "window not full / too old / newest frame > 50 min back")] += 1
                        continue
                    h = hist[-K:]
                    out.append((t, med([x["b"] for x in h]), h))
                    gate[(s, "targets kept")] += 1
        else:  # C
            evs = sorted({r["e"] for r in OK if r["s"] == s}, key=lambda e: ev_close[e])
            for e_prev, e in zip(evs, evs[1:]):
                pc = ev_close[e_prev]
                prev = [h for h in OKBY[(s, e_prev)] if h["ts"] < pc]
                for t in OKBY[(s, e)]:
                    if t["ts"] < pc:
                        continue
                    gate[(s, "targets considered")] += 1
                    if len(prev) < K:
                        gate[(s, "previous event has fewer than K fits")] += 1
                        continue
                    h = prev[-K:]
                    out.append((t, med([x["b"] for x in h]), h))
                    gate[(s, "targets kept")] += 1
    return out, gate


def group_of(t, grp):
    if grp == "E1":
        return t["ev"] == E1
    if grp == "E2-all":
        return t["ev"] == E2
    if grp == "E2-own":
        return t["ev"] == E2 and t["ts"] >= pc_E1[t["s"]]
    if grp == "E2-post":
        return t["ev"] == E2 and t["ts"] > AUDIT_END_TS
    return True


pc_E1 = {s: ev_close[next(e for (ss, e) in OKBY if ss == s and evlabel(e) == E1)] for s in ORDER if any(ss == s and evlabel(e) == E1 for (ss, e) in OKBY)}
RES = {}


def evaluate(rows, seed):
    """rows: list of (t, med, hist) in a single group, sorted by (event, fi)."""
    rows = sorted(rows, key=lambda x: (x[0]["close"], x[0]["fi"]))
    b = np.array([x[0]["b"] for x in rows])
    w = np.array([x[0]["w"] for x in rows])
    ref = np.array([x[0]["ref"] for x in rows])
    pm = np.array([x[1] for x in rows])
    a0, ap = np.abs(b), np.abs(b - pm)
    d = a0 - ap
    seqs, lens, cur, lastk = [], [], [], None
    for x, dd in zip(rows, d):
        k = x[0]["e"]
        if k != lastk and cur:
            seqs.append(cur); lens.append(len(cur)); cur = []
        cur.append(dd); lastk = k
    if cur:
        seqs.append(cur); lens.append(len(cur))
    rho = acf1(seqs)
    ci = boot_ratio(a0, ap, lens, seed)
    return dict(n=len(rows), nfr=len({x[0]["fi"] for x in rows}), mae0=float(a0.mean()), maep=float(ap.mean()), ratio=float(ap.mean() / a0.mean()) if a0.mean() > 0 else float("nan"),
                bps0=float((a0 / ref * 1e4).mean()), bpsp=float((ap / ref * 1e4).mean()), c0=float((a0 / w * ATM * 100).mean()), cp=float((ap / w * ATM * 100).mean()),
                wins=int((ap < a0).sum()), rho=rho, neff=neff(len(rows), rho), ci=ci, age=med([(x[0]["ts"] - x[2][0]["ts"]) / 3600 for x in rows]),
                medpred=med(pm), medb=med(b))


GROUPS = ("E1", "E2-all", "E2-own", "E2-post")
hdrline = ("series     | group   | n tgt | MAE zero $ | MAE corr $ | ratio [90% CI] | reduction | wins | MAE zero bps | MAE corr bps | ATM P(YES) err zero c | corr c | lag1 rho | n_eff | mean(zero-corr) $ [90% CI]")
for version in ("A", "B", "C"):
    title = {"A": "VERSION A: same event, same perp session (window resets on reopen)",
             "B": "VERSION B: series front-event offsets across events and reopens (reaches into the previous event day)",
             "C": "VERSION C: frozen median of the previous event's last K offsets, applied to the next event's own-day frames"}[version]
    for K in KS:
        rows_all, gate = build(version, K)
        print(f"\n--- {title}; K = {K} ---")
        print("gate counts: " + " | ".join(f"{s}: " + ", ".join(f"{k[1]} {v}" for k, v in sorted(gate.items()) if k[0] == s) for s in ORDER))
        print(hdrline)
        for s in ORDER:
            for g in GROUPS:
                sub = [x for x in rows_all if x[0]["s"] == s and group_of(x[0], g)]
                if version == "C" and g == "E1":
                    continue
                if not sub:
                    print(f"{s:10s} | {g:7s} | 0")
                    continue
                r = evaluate(sub, BOOT_SEED + 17 * ORDER.index(s) + 3 * K + ord(version))
                RES[(version, K, s, g)] = r
                print(f"{s:10s} | {g:7s} | {r['n']:4d} | {r['mae0']:.4f} | {r['maep']:.4f} | {f(r['ratio'],2)} [{f(r['ci'][0],2)}, {f(r['ci'][1],2)}] | {(1-r['ratio'])*100:+5.0f}% | {r['wins']}/{r['n']} | "
                      f"{r['bps0']:.1f} | {r['bpsp']:.1f} | {r['c0']:.2f} | {r['cp']:.2f} | {f(r['rho'],2)} | {r['neff']:.0f} | {r['mae0']-r['maep']:+.4f} [{f(r['ci'][2],4)}, {f(r['ci'][3],4)}]" + (f" | median age of oldest hist {r['age']:.1f} h" if version == 'C' else ""))

# ------------------------------------------------------------------------------------------------ section 3
hdr("3. STABILITY WITHIN THE DAY: UTC hour buckets, drift, and hours to close (open-ok fits, per event)")
BK = [(0, 4), (4, 8), (8, 12), (12, 16), (16, 20), (20, 24)]
print("3a. median offset $ by 4-hour UTC bucket of the frame time [n fits], per event; 'range of bucket medians' / IQR(event) measures how far the buckets move relative to the event's own spread.")
print("series     | event | " + " | ".join(f"{a:02d}-{b:02d}Z" for a, b in BK) + " | max-min of bucket medians (buckets n>=3) | event IQR | ratio")
for s in ORDER:
    for ev in EVS[s]:
        rows = sel(s, ev)
        cells, meds_ = [], []
        for a, b in BK:
            sub = [r["b"] for r in rows if a <= dt.datetime.fromtimestamp(r["ts"], dt.timezone.utc).hour < b]
            cells.append(f"{med(sub):+.4f} [{len(sub):2d}]" if sub else "      -      ")
            if len(sub) >= 3:
                meds_.append(med(sub))
        iq = pct([r["b"] for r in rows], 75) - pct([r["b"] for r in rows], 25)
        rng_ = (max(meds_) - min(meds_)) if len(meds_) >= 2 else float("nan")
        print(f"{s:10s} | {ev} | " + " | ".join(cells) + f" | {f(rng_,4)} | {iq:.4f} | {f(rng_/iq if iq>0 else float('nan'),2)}")

print("\n3b. drift: Theil-Sen slope of b on time within (event, perp session), and first-half vs second-half medians (time-ordered halves). 'drift/day in IQRs' = slope*24 / IQR(event).")
print("series     | event | session | n | first-half median | second-half median | Theil-Sen slope $/h | slope*24/IQR")


def theil_sen(x, y):
    sl = [(y[j] - y[i]) / (x[j] - x[i]) for i in range(len(x)) for j in range(i + 1, len(x)) if x[j] != x[i]]
    return float(np.median(sl)) if sl else float("nan")


for s in ORDER:
    for ev in EVS[s]:
        rows = sel(s, ev)
        iq = pct([r["b"] for r in rows], 75) - pct([r["b"] for r in rows], 25)
        for ss in sorted({r["sess"] for r in rows}):
            sub = [r for r in rows if r["sess"] == ss]
            if len(sub) < 6:
                print(f"{s:10s} | {ev} | {ss} | {len(sub)} | too few")
                continue
            h = len(sub) // 2
            ts_h = [(r["ts"] - sub[0]["ts"]) / 3600 for r in sub]
            sl = theil_sen(ts_h, [r["b"] for r in sub])
            print(f"{s:10s} | {ev} | {ss} | {len(sub):3d} | {med([r['b'] for r in sub[:h]]):+.4f} | {med([r['b'] for r in sub[h:]]):+.4f} | {sl:+.5f} | {f(sl*24/iq if iq>0 else float('nan'),2)}" + ("   (n < 12 or span < 6 h: unreliable)" if len(sub) < 12 or ts_h[-1] < 6 else ""))

print("\n3c. offset vs hours to close (event close - frame stamp): Spearman rho per event; n_eff from the lag-1 autocorrelation of b; approx 90% null band = +-1.645/sqrt(n_eff) (rough: ignores that rank-rho on trending series is anti-conservative).")
print("series     | event | n | hrs range | Spearman rho(b, hrs-to-close) | n_eff | null band | outside band | medians by hrs bucket: >24h | 12-24h | 6-12h | 2-6h | <2h")
HB = [(24, 1e9), (12, 24), (6, 12), (2, 6), (0, 2)]
for s in ORDER:
    for ev in EVS[s]:
        rows = sel(s, ev)
        if len(rows) < 8:
            continue
        b = [r["b"] for r in rows]
        h = [r["hrs"] for r in rows]
        rho_s = float(spearmanr(h, b).correlation)
        ne = neff(len(b), acf1([b]))
        band = 1.645 / math.sqrt(max(ne, 3))
        cells = []
        for lo_, hi_ in HB:
            sub = [r["b"] for r in rows if lo_ <= r["hrs"] < hi_]
            cells.append(f"{med(sub):+.4f} [{len(sub)}]" if sub else "-")
        print(f"{s:10s} | {ev} | {len(rows):3d} | {min(h):.1f}..{max(h):.1f} | {rho_s:+.2f} | {ne:.0f} | {band:.2f} | {'YES' if abs(rho_s) > band else 'no '} | " + " | ".join(cells))

# ------------------------------------------------------------------------------------------------ section 4
hdr("4. HINDSIGHT CROSS-CHECK against the ledger's settled rungs (settled.json; outcomes are information from AFTER the frames)")
RX = re.compile(r"above \$?([0-9.]+)")
groups = collections.defaultdict(dict)
for mid_, (pay, ts_) in SETTLED.items():
    m = re.match(r"K:(KX[A-Z]+)-", mid_)
    ser = m.group(1)
    event = "K:" + mid_[2:].rsplit("-", 1)[0]
    groups[(ser, event)][float(RX.search(RULES[mid_]).group(1))] = pay
print(f"settled.json ids: {len(SETTLED)}; settled (series, event) groups: " + ", ".join(f"{k[0]} {evlabel(k[1]) if k[0] in SER else k[1]}" for k in sorted(groups)))
print(f"12-22-close events with a settled rung in the ledger: {sum(1 for (s_, e_) in groups if s_ in SER and evlabel(e_) == E2)}  (the 12-22 event closes 12-22 22:00Z, after the data end, so section 4 can only look at 12-21)")
print("For each settled 12-21 event: predicted centre = ref(tape row at/before source time)/cs + median of the last 12 open-ok E1 offsets from frames at or before the source time (no later data); compare with the settled bracket.")
print("Source time = close field (22:00Z) except WTI = ASSUMED 19:30Z (as in the earlier audit; the rules text only says 'daily settlement price').")
print("series     | settled bracket | tape ref/cs at source time | zero-offset centre in bracket? | median offset used (n) | corrected centre | in bracket? | distance to bracket zero-offset $ / corrected $")
for s in ORDER:
    ev_keys = [k for k in groups if k[0] == s and evlabel(k[1]) == E1]
    if not ev_keys:
        print(f"{s:10s} | no settled rung in the ledger for the 12-21 event")
        continue
    k = ev_keys[0]
    g = groups[k]
    yes = sorted(t for t, p in g.items() if p == 1.0)
    no = sorted(t for t, p in g.items() if p == 0.0)
    lo = max(yes) if yes else None
    hi = min(no) if no else None
    close = ev_close[k[1]]
    t_src = close
    if s == "KXWTI":
        t_src = dt.datetime.fromtimestamp(close, dt.timezone.utc).replace(hour=T_ASSUMED_WTI_PRINT_UTC[0], minute=T_ASSUMED_WTI_PRINT_UTC[1], second=0, microsecond=0).timestamp()
    rows = TAPE[SER[s]]
    cs = FR[-1]["perps"][SER[s]]["cs"]
    tts = [r[0] for r in rows]
    ref_src = rows[bisect.bisect_right(tts, t_src) - 1][4] / cs
    hist = [r for r in sel(s, E1) if r["ts"] <= t_src][-12:]
    mo = med([h["b"] for h in hist])
    cen = ref_src + mo
    inside = lambda x: (lo is None or x > lo) and (hi is None or x <= hi)
    dist = lambda x: 0.0 if inside(x) else ((lo - x) if (lo is not None and x <= lo) else (x - hi))
    br = f"({lo}, {hi if hi is not None else 'inf'}]" if lo is not None else f"(-inf, {hi}]"
    print(f"{s:10s} | {br:16s} | {ref_src:.4f} | {'yes' if inside(ref_src) else 'NO '} | {mo:+.4f} ({len(hist)}) | {cen:.4f} | {'yes' if inside(cen) else 'NO '} | {dist(ref_src):.4f} / {dist(cen):.4f}   (hist frames {Zm(hist[0]['ts'])}Z..{Zm(hist[-1]['ts'])}Z)")
print("(one settlement day per series; gold and copper brackets are one-sided; silver and natgas have no settled rung)")

# ------------------------------------------------------------------------------------------------ section 5
hdr("5. THE BAR: median-over-K MAE reduction >= 40% AND effective n >= 10, on the 12-22 event")
print("Reading of the bar (stated in the script before results were looked at): reduction_K = 1 - MAE_corrected/MAE_zero on the same targets for K = 4, 8, 12 (dollar MAE);")
print("  'median reduction' = median of the three; n_eff (lag-1 corrected, section 2) must be >= 10 at EVERY K; a K with no targets counts as n_eff 0.")
print("  Version A (same event, same session, window resets on reopen) is the strictest predictor and was named primary; B (front-event offsets, may reach into the previous event day) is shown beside it.")
print("  'reduction only' = the median-reduction test ignoring n_eff.  'all K' = every one of the three reductions >= 40%.  Groups: E2-all (every open-ok 12-22 fit) and E2-own (12-22 fits after E1 closed).")
print("series     | version | group  | reductions K=4/8/12 | median | n at K=4/8/12 | n_eff at K=4/8/12 | reduction only | all K | BAR (median>=40% & n_eff>=10 at every K) | K=8 ratio 90% CI | ATM P(YES) err cents zero -> corrected (K=8)")
BAR = {}
nanf = lambda x: float("nan") if x is None else x
for version in ("A", "B", "C"):
    for g in ("E2-all", "E2-own"):
        for s in ORDER:
            rs = [RES.get((version, K, s, g)) for K in KS]
            red = [(1 - r["ratio"]) if r else float("nan") for r in rs]
            have = [x for x in red if x == x]
            mr = float(np.median(red)) if len(have) == 3 else float("nan")
            nn = [r["n"] if r else 0 for r in rs]
            ne = [r["neff"] if r else 0.0 for r in rs]
            red_only = (mr == mr and mr >= 0.40)
            strict = len(have) == 3 and all(x >= 0.40 for x in have)
            ok_ = red_only and min(ne) >= 10
            BAR[(version, g, s)] = dict(ok=ok_, red_only=red_only, strict=strict, mr=mr, ne=ne, n=nn)
            r8 = RES.get((version, 8, s, g))
            print(f"{s:10s} | {version}       | {g:6s} | " + "/".join(f"{x*100:+.0f}%" if x == x else "n/a" for x in red) + f" | {f(mr*100 if mr==mr else float('nan'),0)}% | " + "/".join(map(str, nn)) + " | " + "/".join(f"{x:.0f}" for x in ne)
                  + f" | {'yes' if red_only else 'no'} | {'yes' if strict else 'no'} | {'PASS' if ok_ else 'FAIL'} | " + (f"[{f(r8['ci'][0],2)}, {f(r8['ci'][1],2)}] | {r8['c0']:.2f} -> {r8['cp']:.2f}" if r8 else "n/a | n/a"))
for g in ("E2-all", "E2-own"):
    for version in ("A", "B", "C"):
        print(f"\nBAR RESULT (version {version}, {g}): " + "; ".join(f"{s} {'PASS' if BAR[(version, g, s)]['ok'] else 'FAIL'}" for s in ORDER))
        print(f"   reduction-only (ignoring n_eff)   : " + "; ".join(f"{s} {'yes' if BAR[(version, g, s)]['red_only'] else 'no'}" for s in ORDER))
print("\n[end of output]")
