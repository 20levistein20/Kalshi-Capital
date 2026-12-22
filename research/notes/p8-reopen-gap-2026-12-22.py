#!/usr/bin/env python3
"""P8 reopen-gap study (2026-12-22). READ-ONLY research script.

Run:  python3 -I research/notes/p8-reopen-gap-2026-12-22.py        (from anywhere inside the repo)

Reads only data/snaps/*/*.json.gz and data/meta/perp_tape.json. Writes nothing, no network, no Kalshi tool, no import
from engine/, fund/, strategies/.  Every number in research/notes/p8-reopen-gap-2026-12-22.md is printed here.

QUESTIONS
  (1) When a perp is closed, do the ladders on it already price the reopen gap?
  (2) Is the ladder-implied width over the closed duration consistent with the realised gap (z-scores)?
  (3) Would a taker who crosses the ladder in the LAST CLOSED frame, in the direction of a predictor visible in that
      frame, have made money after the 7%-of-P(1-P) taker fee, marked on the first post-reopen frame?

NO-LOOK-AHEAD BOOKKEEPING
  * Every predictor in section 3 is computed from frames with index <= L (the last closed frame) only.  The two lines
    labelled ORACLE use the realised post-reopen move on purpose; they are upper bounds, not rules.
  * Sections 1 and 2 are descriptive and use post-reopen frames by construction.
  * Reopen frames are defined by the snapshot `open` flag (FLAG reopens) or by the calendar (CAL reopens, perp flag
    stays 1); the rule is fixed below before any result is looked at.
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import warnings

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

warnings.filterwarnings("ignore")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)

SER = {"KXBRENTD": "KXBRENTFUTURE", "KXWTI": "KXWTIFUTURE", "KXGOLDD": "KXGOLDPERP",
       "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE"}
ORDER = list(SER)
NAME = {"KXBRENTD": "Brent", "KXWTI": "WTI", "KXGOLDD": "Gold", "KXSILVERD": "Silver", "KXCOPPERD": "Copper", "KXNATGASD": "Natgas"}
Z = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M:%S")
Zm = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M")
UTC = dt.timezone.utc


def ts_of(mo, d, h, mi=0):
    return dt.datetime(2026, mo, d, h, mi, tzinfo=UTC).timestamp()


# ---- fixed analysis rules (written before any result was looked at) -------------------------------------------
MID_LO, MID_HI, MAX_SPREAD, MIN_RUNGS = 0.03, 0.97, 0.05, 5      # ladder-fit gate (copied from p8-basis-audit)
TK_MID_LO, TK_MID_HI, TK_MAX_SPREAD = 0.10, 0.90, 0.05           # rungs a taker trades at L
MIN_HRS_TO_CLOSE = 2.0                                           # events closer than this at F1 are excluded (post-print / near-expiry)
NOISE_FRAC = 0.10                                                # |gap| < 0.10 widths -> share absorbed reported as n/m
PERP_MAX_SPREAD_BPS, PERP_MAX_DEV = 60.0, 0.01                   # open-ok gate (copied from the audit)
HIST_K, HIST_MAX_AGE_H = 8, 8.0                                  # offset history for predictor P2
FEE = lambda p: 0.07 * p * (1.0 - p)                             # taker fee per contract, dollars, no rounding


def hdr(s):
    print("\n" + "=" * 110 + "\n" + s + "\n" + "=" * 110)


def f(x, nd=3, sign=False):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:+.{nd}f}" if sign else f"{x:.{nd}f}"


def mean(a):
    a = [x for x in a if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return float(np.mean(a)) if a else float("nan")


def med(a):
    a = [x for x in a if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return float(np.median(a)) if a else float("nan")


def sdev(a):
    a = [x for x in a if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return float(np.std(a, ddof=1)) if len(a) >= 3 else float("nan")


def sgn(x, eps=1e-12):
    return 0 if x is None or abs(x) < eps else (1 if x > 0 else -1)


# ---- ladder fit (copied from research/notes/p8-basis-audit-2026-12-22.py) --------------------------------------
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
    """least squares of mid on Phi((c-K)/w); free centre c and width w>0."""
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
    if not best.success or at_bound:
        return None
    return dict(c=c, w=w, rms=rms, n=len(K))


# ---- load -----------------------------------------------------------------------------------------------------
FILES = sorted(glob.glob(D("snaps", "*", "*.json.gz")))
FR = []
for fn in FILES:
    d = json.load(gzip.open(fn))
    FR.append({"ts": d["ts"], "ok": d["ok"], "markets": d["markets"], "perps": {p["ticker"]: p for p in d["perps"].values()}})
TAPE = json.load(open(D("meta", "perp_tape.json")))
NF = len(FR)

# per-frame perp state per series
PERP = []
for x in FR:
    row = {}
    for s, tk in SER.items():
        p = x["perps"][tk]
        row[s] = dict(open=int(p["open"]), ref=p["ref"] / p["cs"], bid=p["bid"] / p["cs"], ask=p["ask"] / p["cs"], cs=p["cs"])
    PERP.append(row)

# event close times, per-frame per-event market rows, fits
EV_CLOSE = {}
EVMKT = [collections.defaultdict(list) for _ in range(NF)]  # frame -> (series,event) -> rows
for i, x in enumerate(FR):
    for m in x["markets"]:
        if m["series"] in SER:
            EVMKT[i][(m["series"], m["event"])].append(m)
            EV_CLOSE[(m["series"], m["event"])] = m["close"]
FIT = {}  # (frame, series, event) -> fit dict (None if < MIN_RUNGS or failed)
NQ = {}
for i in range(NF):
    for (s, e), ms in EVMKT[i].items():
        rg = good_rungs(ms, e)
        NQ[(i, s, e)] = len(rg)
        FIT[(i, s, e)] = fit_ladder(rg) if len(rg) >= MIN_RUNGS else None


# ================================================================================================================
hdr("0. DATA INVENTORY, REOPEN DEFINITIONS, CHECKS")
print(f"repo root {ROOT}")
print(f"snapshot frames {NF}: first {Z(FR[0]['ts'])}Z, last {Z(FR[-1]['ts'])}Z, ok=True in {sum(1 for x in FR if x['ok'])}")
gaps = [round((b["ts"] - a["ts"]) / 60, 1) for a, b in zip(FR, FR[1:])]
print(f"frame spacing minutes: min {min(gaps)} median {med(gaps)} max {max(gaps)}")
tt = TAPE["KXBRENTFUTURE"]
print(f"perp_tape: {len(tt)} rows per perp, {Z(tt[0][0])}Z .. {Z(tt[-1][0])}Z (24 h only: the Sunday 12-20 reopen is NOT in the tape)")
print("\nperp `open` flag transitions in the frames (series, frame time, old -> new, ref):")
FLAGEV = []
for s in ORDER:
    prev = None
    for i in range(NF):
        o = PERP[i][s]["open"]
        if prev is not None and o != prev:
            print(f"  {NAME[s]:7s} {Zm(FR[i]['ts'])}Z frame {i:3d}: {prev} -> {o}  ref {PERP[i][s]['ref']:.4f}")
            if o == 1:
                FLAGEV.append((s, i))
        prev = o
    n_closed = sum(1 for i in range(NF) if PERP[i][s]["open"] == 0)
    first = PERP[0][s]["open"]
    print(f"  {NAME[s]:7s} frames with open=0: {n_closed} of {NF}; open flag in first frame: {first}")
print("\n=> Observed closures in the sample (flag-defined): Brent, WTI, Copper, Natgas were closed at the first frame (Sat 12-19 23:36Z) and reopened between")
print("   12-20 22:29 and 22:59 frames; Brent and WTI had one daily break 12-21 (closed at the 22:17 frame, open at the 23:20 frame).  Gold and Silver")
print("   NEVER showed open=0; Copper and Natgas never closed after 12-20.  The 12-22 22:00-23:00Z break is after the last frame, and 12-20 (Sunday) has no daily break.")

# -- reopen records
CLOSE_WK = ts_of(12, 18, 22)   # Fri 22:00Z (calendar, brief)
REOPEN_WK = ts_of(12, 20, 23)  # Sun 23:00Z
CLOSE_D = ts_of(12, 21, 22)    # Mon daily break 22:00Z
REOPEN_D = ts_of(12, 21, 23)   # 23:00Z


def last_before(t):
    return max(i for i in range(NF) if FR[i]["ts"] < t)


def first_at_or_after(t):
    return min(i for i in range(NF) if FR[i]["ts"] >= t)


REOPENS = []
for s, i_open in FLAGEV:
    L = i_open - 1
    assert PERP[L][s]["open"] == 0
    wk = FR[i_open]["ts"] < ts_of(12, 21, 0)
    REOPENS.append(dict(kind="FLAG", s=s, tag="Sun 12-20" if wk else "Mon 12-21", wk=wk, L=L, F=[i_open + k for k in range(3)],
                        Tc=CLOSE_WK if wk else CLOSE_D, Tr=REOPEN_WK if wk else REOPEN_D))
for s in ("KXGOLDD", "KXSILVERD"):  # perp flag open throughout; calendar reopen
    REOPENS.append(dict(kind="CAL", s=s, tag="Sun 12-20", wk=True, L=last_before(REOPEN_WK), F=[first_at_or_after(REOPEN_WK) + k for k in range(3)], Tc=CLOSE_WK, Tr=REOPEN_WK))
for s in ("KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXNATGASD"):
    REOPENS.append(dict(kind="CAL", s=s, tag="Mon 12-21", wk=False, L=last_before(REOPEN_D), F=[first_at_or_after(REOPEN_D) + k for k in range(3)], Tc=CLOSE_D, Tr=REOPEN_D))
REOPENS.sort(key=lambda r: (r["kind"], r["tag"] != "Sun 12-20", ORDER.index(r["s"])))
for r in REOPENS:
    # P = last frame before the closure: last open frame (daily) or, for the weekend, the first frame of the sample (proxy)
    if r["wk"]:
        r["P"] = 0
        r["P_note"] = "first frame of the sample (Sat 12-19 23:36Z), NOT the Friday close"
    else:
        r["P"] = last_before(r["Tc"] - 60)
        r["P_note"] = "last frame before the 22:00Z break"
print("\nReopen list (FLAG: L = last frame with open=0, F1 = first frame with open=1; CAL: L = last frame stamped before 23:00:00Z, F1 = first frame stamped at/after 23:00:00Z; F1..F3 = first three frames from the reopen on; P = start frame):")
print(" kind  series  reopen     P (start)       L (last closed)  F1               F2               F3")
for r in REOPENS:
    print(f"  {r['kind']:4s} {NAME[r['s']]:7s} {r['tag']:9s}  {Zm(FR[r['P']]['ts'])} [{r['P']:3d}]   {Zm(FR[r['L']]['ts'])} [{r['L']:3d}]    " + "   ".join(f"{Zm(FR[j]['ts'])} [{j:3d}]" for j in r["F"]))
nflag = sum(1 for r in REOPENS if r["kind"] == "FLAG")
print(f"n reopens: FLAG (perp truly closed) = {nflag} ({sum(1 for r in REOPENS if r['kind']=='FLAG' and r['wk'])} weekend + {sum(1 for r in REOPENS if r['kind']=='FLAG' and not r['wk'])} daily); "
      f"CAL (perp flag stayed 1; calendar reopen, used as placebo/control) = {len(REOPENS)-nflag}")
print("Reopen clock: calendar 23:00Z.  Frame stamp vs data time: a frame's perp row is stamped at ts; the ladder rows were fetched some 85-160 s later (earlier audit, not re-verified here),")
print("so the frame stamped 22:59:37 on 12-20 holds a perp print from before 23:00 and ladder quotes from after it.")

# tape check of the 12-21 daily-break reopen (exact times)
print("\nTape (2-min rows) around the 12-21 break, first row with a tight book after the gap and last tight row before it (spread < 60 bps):")
for s in ("KXBRENTD", "KXWTI"):
    rows = TAPE[SER[s]]
    cs = FR[0]["perps"][SER[s]]["cs"]
    tight = lambda r: (r[2] - r[1]) / ((r[1] + r[2]) / 2) * 1e4 < PERP_MAX_SPREAD_BPS
    pre = [r for r in rows if CLOSE_D - 3600 <= r[0] <= CLOSE_D + 1200 and tight(r)]
    post = [r for r in rows if r[0] >= CLOSE_D + 600 and r[0] >= REOPEN_D - 300 and tight(r)]
    print(f"  {NAME[s]:6s} last tight row before the break {Z(pre[-1][0])}Z ref {pre[-1][4]/cs:.2f}; rows between 22:18 and first tight row after: "
          f"{sum(1 for r in rows if CLOSE_D + 1080 < r[0] < post[0][0])}; first tight row after {Z(post[0][0])}Z ref {post[0][4]/cs:.2f}")

# ================================================================================================================
hdr("1. DOES THE LADDER ALREADY PRICE THE GAP?  (one row per reopen)")
print("Definitions. c = ladder centre of the FRONT event (earliest close with hours-to-close at F1 >= %.0f h, >= %d qualifying rungs at L; fit as in p8-basis-audit)." % (MIN_HRS_TO_CLOSE, MIN_RUNGS))
print("ref_P = perp ref at the last OPEN print before the closure: tape last tight row for the 12-21 FLAG events; for the weekend FLAG events the perp ref in the closed frames is frozen")
print("  since Friday (identical in every closed frame, checked below) and is used as the Friday last print (INFERENCE that it is the last open print); for CAL events = ref at frame P.")
print("ref_L = ref in the last closed frame.  ref_F1 = ref in the first open frame; Fe = first of F1,F2,F3 stamped at least 15 min after the calendar 23:00Z reopen where the front event has a ladder fit (the first frame often has a wide/empty book, or a pre-jump print).")
print("gap G = ref_F1 - ref_P.  Ladder absorbed A = c_L - c_P.  w = fitted width ($, the sd of the terminal underlying implied by the ladder at that frame).")
print("share_G = A / G;  share_e = A / (c_Fe - c_P) (how much of the ladder's own eventual move had already happened by L).  Printed 'n/m' when |G| < %.2f w_L." % NOISE_FRAC)

# check the closed-window ref is frozen for weekend FLAG
for s in ("KXBRENTD", "KXWTI", "KXCOPPERD", "KXNATGASD"):
    refs = {round(PERP[i][s]["ref"], 6) for i in range(0, 46)}
    print(f"  {NAME[s]:7s} distinct perp ref values over frames 0-45 (all closed): {len(refs)}  {sorted(refs)[:3]}")


def pick_event(r):
    """front event: earliest close, alive at F1 with >= MIN_HRS_TO_CLOSE, with a fit at L and at P (if available) """
    L = r["L"]
    cands = []
    for (s, e), ms in EVMKT[L].items():
        if s != r["s"]:
            continue
        close = EV_CLOSE[(s, e)]
        if (close - FR[r["F"][0]]["ts"]) / 3600.0 < MIN_HRS_TO_CLOSE:
            continue
        if FIT.get((L, s, e)) is None:
            continue
        cands.append((close, e))
    cands.sort()
    return [e for _, e in cands]


for r in REOPENS:
    r["events"] = pick_event(r)
    L = r["L"]
    s = r["s"]
    r["ref_L"] = PERP[L][s]["ref"]
    # last open print
    if r["kind"] == "FLAG" and not r["wk"]:
        rows = TAPE[SER[s]]
        cs = PERP[0][s]["cs"]
        tight = lambda q: (q[2] - q[1]) / ((q[1] + q[2]) / 2) * 1e4 < PERP_MAX_SPREAD_BPS
        pre = [q for q in rows if r["Tc"] - 3600 <= q[0] <= r["Tc"] + 1200 and tight(q)]
        r["ref_P"] = pre[-1][4] / cs
        r["ref_P_src"] = "tape " + Zm(pre[-1][0])
    elif r["kind"] == "FLAG" and r["wk"]:
        r["ref_P"] = r["ref_L"]
        r["ref_P_src"] = "frozen closed ref"
    else:
        r["ref_P"] = PERP[r["P"]][s]["ref"]
        r["ref_P_src"] = "frame P"
    r["ref_F1"] = PERP[r["F"][0]][s]["ref"]


FE_MIN_AGE_S = 15 * 60  # Fe = first of F1..F3 stamped >= 15 min after the calendar reopen that has a ladder fit (the first-minutes book is wide / pre-jump)


def fe_frame(r, e):
    for j in r["F"]:
        if FR[j]["ts"] >= r["Tr"] + FE_MIN_AGE_S and FIT.get((j, r["s"], e)) is not None:
            return j
    return None


print("\n1a. FLAG reopens (the perp was closed)")
print("series  reopen     event(front)  hrs_to_close@L   ref_P(src)            ref_L    ref_F1   gap G   | c_P      c_L      c_Fe(frame)        w_L    | A=c_L-c_P  G/w_L  share_G   share_e  | dc=c_Fe-c_L  dref=ref_Fe-ref_L  dc-dref")
ROWS1 = []
for r in REOPENS:
    for k, e in enumerate(r["events"][:1]):
        L, s = r["L"], r["s"]
        fL = FIT[(L, s, e)]
        if r["wk"]:  # weekend: the earliest frame of the sample where this event has a fit (the event may be thin early on)
            r["P"] = next((i for i in range(0, L) if FIT.get((i, s, e)) is not None), r["P"])
            if r["kind"] == "CAL":
                r["ref_P"] = PERP[r["P"]][s]["ref"]
        fP = FIT.get((r["P"], s, e))
        j = fe_frame(r, e)
        if fP is None or j is None:
            r.setdefault("skip", []).append((e, "no fit at P" if fP is None else "no fit at F1..F3"))
            continue
        fE = FIT[(j, s, e)]
        refE = PERP[j][s]["ref"]
        G = r["ref_F1"] - r["ref_P"]
        A = fL["c"] - fP["c"]
        nm = abs(G) < NOISE_FRAC * fL["w"]
        shG = None if nm else A / G
        dcE = fE["c"] - fP["c"]
        she = None if abs(dcE) < NOISE_FRAC * fL["w"] else A / dcE
        row = dict(r=r, e=e, j=j, cP=fP["c"], cL=fL["c"], cE=fE["c"], wL=fL["w"], G=G, A=A, shG=shG, she=she, refE=refE,
                   hrs=(EV_CLOSE[(s, e)] - FR[L]["ts"]) / 3600.0, dc=fE["c"] - fL["c"], dref=refE - r["ref_L"])
        ROWS1.append(row)
        r["row1"] = row
for kind in ("FLAG", "CAL"):
    if kind == "CAL":
        print("\n1b. CAL reopens (PLACEBO: the perp flag stayed 1 all the time; the calendar 23:00Z reopen of the underlying; gold/silver weekend also the CME weekend close)")
        print("series  reopen     event(front)  hrs_to_close@L   ref_P(src)            ref_L    ref_F1   gap G   | c_P      c_L      c_Fe(frame)        w_L    | A=c_L-c_P  G/w_L  share_G   share_e  | dc=c_Fe-c_L  dref=ref_Fe-ref_L  dc-dref")
    for row in [x for x in ROWS1 if x["r"]["kind"] == kind]:
        r = row["r"]
        s = r["s"]
        dp = 4 if PERP[0][s]["ref"] < 100 else 2
        print(f"{NAME[s]:7s} {r['tag']:9s} {row['e'][-9:]:12s} {row['hrs']:6.1f}          {r['ref_P']:.{dp}f} ({r['ref_P_src']:16s}) {r['ref_L']:.{dp}f} {r['ref_F1']:.{dp}f} {f(row['G'],dp,True):>9s} | "
              f"{row['cP']:.{dp}f} {row['cL']:.{dp}f} {row['cE']:.{dp}f}({Zm(FR[row['j']]['ts'])}) {row['wL']:.{dp}f} | {f(row['A'],dp,True):>9s} {f(row['G']/row['wL'],2,True):>6s} {f(row['shG'],2) if row['shG'] is not None else 'n/m':>7s} {f(row['she'],2) if row['she'] is not None else 'n/m':>7s}  | "
              f"{f(row['dc'],dp,True):>9s}   {f(row['dref'],dp,True):>9s}        {f(row['dc']-row['dref'],dp,True):>9s}")
print("\nReopens with NO usable front-event pair (skipped from 1a/1b): ", end="")
sk = [(NAME[r['s']], r['tag'], r['kind'], r.get('skip'), len(r['events'])) for r in REOPENS if 'row1' not in r]
print(sk if sk else "none")
for r in REOPENS:
    if "row1" not in r:
        print(f"   {r['kind']} {NAME[r['s']]} {r['tag']}: candidate events at L {[(e[-9:], NQ.get((r['L'], r['s'], e))) for (s_, e) in EVMKT[r['L']] if s_ == r['s']]}; "
              f"qualifying rungs at F1/F2/F3 per candidate: " + "; ".join(f"{e[-9:]}: {[NQ.get((j, r['s'], e)) for j in r['F']]}" for (s_, e) in EVMKT[r['L']] if s_ == r['s']))

n1 = len(ROWS1)
print(f"\nn reopens with a front-event pair in 1a/1b: {n1} of {len(REOPENS)}  (FLAG {sum(1 for x in ROWS1 if x['r']['kind']=='FLAG')} of {nflag}; CAL {sum(1 for x in ROWS1 if x['r']['kind']=='CAL')} of {len(REOPENS)-nflag})")

print("\n1c. Summary of 1a (FLAG) in ladder widths: gap G/w_L, absorbed A/w_L, ladder move and ref move P -> Fe, and sign checks (does the absorbed part have the gap's sign; does the post-L ladder move have the sign of the un-absorbed remainder G - A)")
print("series  reopen     G/w_L    A/w_L    (c_Fe-c_P)/w_L   (ref_Fe-ref_P)/w_L   same sign(A,G)   sign(c_Fe-c_L) vs sign(G-A)")
for row in [x for x in ROWS1 if x["r"]["kind"] == "FLAG"]:
    r = row["r"]
    refEP = row["refE"] - r["ref_P"]
    print(f"{NAME[r['s']]:7s} {r['tag']:9s} {f(row['G']/row['wL'],2,True):>7s}  {f(row['A']/row['wL'],2,True):>7s}  {f((row['cE']-row['cP'])/row['wL'],2,True):>10s}      {f(refEP/row['wL'],2,True):>10s}        "
          f"{'yes' if sgn(row['A'])==sgn(row['G']) else 'no':>5s}            {'yes' if sgn(row['dc'])==sgn(row['G']-row['A']) else 'no'}")

# Offset b = c - ref : does the offset change across the reopen
print("\n1d. Basis b = c - ref (the ladder centre minus the perp ref), at P, L, Fe: a change in b across the reopen is what a ref-based fair gets wrong")
print("series  reopen     kind  b_P        b_L        b_Fe       b_Fe-b_L    b_Fe-b_L in widths")
for row in ROWS1:
    r = row["r"]
    s = r["s"]
    dp = 4 if PERP[0][s]["ref"] < 100 else 2
    bP = row["cP"] - r["ref_P"]
    bL = row["cL"] - r["ref_L"]
    bE = row["cE"] - row["refE"]
    print(f"{NAME[s]:7s} {r['tag']:9s} {r['kind']:4s}  {f(bP,dp,True):>9s}  {f(bL,dp,True):>9s}  {f(bE,dp,True):>9s}  {f(bE-bL,dp,True):>9s}   {f((bE-bL)/row['wL'],2,True):>6s}")

print("\n1f. Post-reopen catch-up: how much of the realised ref move L -> Fe did the ladder centre make AFTER L (i.e. not already absorbed)?  catch = (c_Fe - c_L) / (ref_Fe - ref_L), printed only when |ref_Fe - ref_L| >= %.2f w_L" % NOISE_FRAC)
print("series  reopen     kind  frame Fe        ref_Fe-ref_L   c_Fe-c_L     catch    (c_Fe-c_L)/w_L   (ref_Fe-ref_L)/w_L")
for row in ROWS1:
    r = row["r"]
    s = r["s"]
    dp = 4 if PERP[0][s]["ref"] < 100 else 2
    big = abs(row["dref"]) >= NOISE_FRAC * row["wL"]
    print(f"{NAME[s]:7s} {r['tag']:9s} {r['kind']:4s}  {Zm(FR[row['j']]['ts'])}   {f(row['dref'],dp,True):>10s}   {f(row['dc'],dp,True):>10s}   {f(row['dc']/row['dref'],2,True) if big else 'n/m':>7s}   {f(row['dc']/row['wL'],2,True):>8s}         {f(row['dref']/row['wL'],2,True):>8s}")

print("\n1e. Frame-by-frame around every reopen with a front-event pair (c, ref, c-ref, qualifying rungs).  P = start frame, L = last closed, F1..F3 = first frames from the reopen on")
for r in REOPENS:
    if "row1" not in r:
        continue
    e = r["row1"]["e"]
    s = r["s"]
    dp = 4 if PERP[0][s]["ref"] < 100 else 2
    print(f"  {r['kind']} {NAME[s]} {r['tag']} event {e[-9:]}")
    seq = [("P", r["P"])]
    seq += [("-", i) for i in range(max(r["P"] + 1, r["L"] - (3 if r["wk"] else 1)), r["L"])]
    seq += [("L", r["L"])] + [("F%d" % (k + 1), j) for k, j in enumerate(r["F"])]
    for lab, i in seq:
        ft = FIT.get((i, s, e))
        nq = NQ.get((i, s, e))
        pp = PERP[i][s]
        if ft is None:
            print(f"    {lab:2s} frame {i:3d} {Zm(FR[i]['ts'])}Z open={pp['open']} ref {pp['ref']:.{dp}f}  qualifying rungs {nq}  (no fit)")
        else:
            print(f"    {lab:2s} frame {i:3d} {Zm(FR[i]['ts'])}Z open={pp['open']} ref {pp['ref']:.{dp}f}  c {ft['c']:.{dp}f}  w {ft['w']:.{dp}f}  c-ref {ft['c']-pp['ref']:+.{dp}f}  rungs {ft['n']}  rms {ft['rms']*100:.2f}c")

# ================================================================================================================
hdr("2. IS THE LADDER-IMPLIED WIDTH OVER THE CLOSED DURATION CONSISTENT WITH THE REALISED GAP?")
print("sd_cal = w_L * sqrt(D / T_L): the ladder's width w_L is the implied sd to the event close, T_L = hours from frame L to that close; scaled to the closed duration D in CALENDAR time")
print("(D = calendar reopen - calendar closure = 49 h weekend, 1 h daily).  This assumes the ladder prices every calendar hour alike (an assumption, not a measurement).")
print("z_cal = G / sd_cal ;  z_w = G / w_L (gap in full ladder widths; no time scaling).  G = ref_F1 - ref_P as in section 1; Ge = ref_Fe - ref_P also shown.")
print("series  reopen     kind  D_h   T_L_h   w_L        sd_cal      G          z_cal    z_w     Ge         z_cal(Ge)  z_w(Ge)")
Z2 = []
for row in ROWS1:
    r = row["r"]
    s = r["s"]
    dp = 4 if PERP[0][s]["ref"] < 100 else 2
    Dh = (r["Tr"] - r["Tc"]) / 3600.0
    TL = row["hrs"]
    sdc = row["wL"] * math.sqrt(Dh / TL)
    Ge = row["refE"] - r["ref_P"]
    z = dict(row=row, G=row["G"], Ge=Ge, zc=row["G"] / sdc, zw=row["G"] / row["wL"], zce=Ge / sdc, zwe=Ge / row["wL"], Dh=Dh, TL=TL, sdc=sdc)
    Z2.append(z)
    print(f"{NAME[s]:7s} {r['tag']:9s} {r['kind']:4s} {Dh:5.1f} {TL:6.1f}  {row['wL']:.{dp}f}  {sdc:.{dp}f}  {f(row['G'],dp,True):>9s}  {f(z['zc'],2,True):>6s}  {f(z['zw'],2,True):>6s}  {f(Ge,dp,True):>9s}  {f(z['zce'],2,True):>6s}  {f(z['zwe'],2,True):>6s}")
for kind in ("FLAG", "CAL", "ALL"):
    zz = [z for z in Z2 if kind == "ALL" or z["row"]["r"]["kind"] == kind]
    if not zz:
        continue
    for lab, key in (("G (first open frame)", "zc"), ("Ge (first fitted frame)", "zce")):
        v = [z[key] for z in zz]
        vw = [z["zw" if key == "zc" else "zwe"] for z in zz]
        print(f"  {kind:4s} n={len(zz):2d}  {lab:24s}: z_cal rms {math.sqrt(mean([x*x for x in v])):.2f}  |z_cal|<1: {sum(1 for x in v if abs(x)<1)}  1-2: {sum(1 for x in v if 1<=abs(x)<2)}  >=2: {sum(1 for x in v if abs(x)>=2)}"
              f"   z_w rms {math.sqrt(mean([x*x for x in vw])):.2f}  |z_w|<0.5: {sum(1 for x in vw if abs(x)<0.5)}  0.5-1: {sum(1 for x in vw if 0.5<=abs(x)<1)}  >=1: {sum(1 for x in vw if abs(x)>=1)}")
print("(reference: for a gap drawn from the ladder's own sd, z_cal rms would be about 1; z_w rms is about sqrt(D/T_L) for a calendar-time ladder)")

# ================================================================================================================
hdr("3. TAKER: CROSS THE LADDER AT L, MARK AT F1 (and at Fe)")
print("Rungs: two-sided 'greater' rungs of every event alive at L with >= %.0f h to close at F1 and a fit at L (>= %d qualifying rungs); rung mid in [%.2f, %.2f], spread <= %.2fc at L." % (MIN_HRS_TO_CLOSE, MIN_RUNGS, TK_MID_LO, TK_MID_HI, TK_MAX_SPREAD * 100))
print("Direction s = +1: buy YES at the ask; s = -1: buy NO at 1 - yes_bid (= sell YES at the bid); s = 0: no trade.  All numbers are cents per contract, per rung unless 'cluster' (cluster = event x reopen;")
print("a cluster's value is the mean over its rungs).  fee = 0.07 p (1-p), no rounding, per contract per taker fill.")
print("  M0 gross mid-to-mid        = s (mid_F - mid_L)                                  (signal quality, no costs)")
print("  M1 cross at L, mark at F mid, entry fee only = s-side value at mid_F  - entry price - fee(entry)")
print("  M2 cross at L, mark at F BID of the held side (engine mark), entry fee only")
print("  M3 round trip: exit by crossing at F (sell the held side at its bid), both fees")
print("Frame F = F1 (first open frame) unless stated; Fe = first of F1..F3 stamped >= 15 min after 23:00Z with a ladder fit for the front event.")


def rung_table(i, s, e):
    out = {}
    for m in EVMKT[i].get((s, e), []):
        if not m.get("strike") or m["strike"]["type"] != "greater":
            continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or yb <= 0 or ya <= 0 or ya < yb:
            continue
        out[m["id"]] = (float(m["strike"]["floor"]), float(yb), float(ya))
    return out


def markouts(sig, yb0, ya0, yb1, ya1):
    """sig = +1 / -1; returns (M0, M1, M2, M3) in dollars per contract"""
    mid0, mid1 = (yb0 + ya0) / 2, (yb1 + ya1) / 2
    if sig > 0:
        entry = ya0
        m0 = mid1 - mid0
        m1 = mid1 - entry - FEE(entry)
        m2 = yb1 - entry - FEE(entry)
        m3 = yb1 - entry - FEE(entry) - FEE(yb1)
    else:
        entry = 1 - yb0           # buy NO
        mid0n, mid1n = 1 - mid0, 1 - mid1
        m0 = mid1n - mid0n
        m1 = mid1n - entry - FEE(entry)
        bid_no1 = 1 - ya1         # NO bid = 1 - YES ask
        m2 = bid_no1 - entry - FEE(entry)
        m3 = bid_no1 - entry - FEE(entry) - FEE(bid_no1)
    return m0, m1, m2, m3


CL = []   # clusters
excl = []
for r in REOPENS:
    s, L = r["s"], r["L"]
    for (s_, e), ms in sorted(EVMKT[L].items(), key=lambda t: EV_CLOSE[t[0]]):
        if s_ != s:
            continue
        hrs_F1 = (EV_CLOSE[(s, e)] - FR[r["F"][0]]["ts"]) / 3600.0
        if hrs_F1 < MIN_HRS_TO_CLOSE:
            excl.append((r["kind"], NAME[s], r["tag"], e[-9:], f"{hrs_F1:.1f} h to close at F1"))
            continue
        fL = FIT.get((L, s, e))
        if fL is None:
            excl.append((r["kind"], NAME[s], r["tag"], e[-9:], f"no ladder fit at L ({NQ.get((L, s, e))} qualifying rungs)"))
            continue
        tL = rung_table(L, s, e)
        sel = {k: v for k, v in tL.items() if TK_MID_LO <= (v[1] + v[2]) / 2 <= TK_MID_HI and v[2] - v[1] <= TK_MAX_SPREAD + 1e-9}
        if not sel:
            excl.append((r["kind"], NAME[s], r["tag"], e[-9:], "no rung passes the taker gate at L"))
            continue
        # predictors visible at L (indices <= L only)
        refL = r["ref_L"]
        x1 = fL["c"] - refL
        # P2: offset-corrected, history of same-event fits strictly before L, open-ok perp, last K, within 8 h
        hist = []
        for i in range(L - 1, -1, -1):
            if FR[L]["ts"] - FR[i]["ts"] > HIST_MAX_AGE_H * 3600:
                break
            ft = FIT.get((i, s, e))
            pp = PERP[i][s]
            mid_p = (pp["bid"] + pp["ask"]) / 2
            spb = (pp["ask"] - pp["bid"]) / mid_p * 1e4 if mid_p else 1e9
            if ft is not None and pp["open"] == 1 and spb < PERP_MAX_SPREAD_BPS and abs(mid_p - pp["ref"]) / pp["ref"] < PERP_MAX_DEV:
                hist.append(ft["c"] - pp["ref"])
            if len(hist) == HIST_K:
                break
        x2 = (x1 - med(hist)) if len(hist) == HIST_K else None
        # P3: ladder-centre drift over the last closed step (same event, previous frame)
        fprev = FIT.get((L - 1, s, e))
        x3 = (fL["c"] - fprev["c"]) if fprev is not None else None
        # P4: closed perp book mid minus ref
        pp = PERP[L][s]
        x4 = (pp["bid"] + pp["ask"]) / 2 - pp["ref"]
        # frames after
        F1 = r["F"][0]
        tF1 = rung_table(F1, s, e)
        j = fe_frame(r, e)
        tFe = rung_table(j, s, e) if j is not None else {}
        # oracle (LOOK-AHEAD)
        o1 = PERP[F1][s]["ref"] - refL
        o2 = (FIT[(j, s, e)]["c"] - fL["c"]) if j is not None else None
        CL.append(dict(r=r, s=s, e=e, L=L, fL=fL, sel=sel, tF1=tF1, tFe=tFe, j=j, x=dict(P1=x1, P2=x2, P3=x3, P4=x4), o=dict(O1=o1, O2=o2), nhist=len(hist), hrs=hrs_F1))
print(f"\nclusters (event x reopen) with >= 1 tradable rung at L: {len(CL)}  (FLAG {sum(1 for c in CL if c['r']['kind']=='FLAG')}, CAL {sum(1 for c in CL if c['r']['kind']=='CAL')});  distinct reopens {len({id(c['r']) for c in CL})}")
print("events/reopens excluded before the markout (kind, series, reopen, event, reason):")
for x in excl:
    print("   ", x)

print("\n3a. Cluster inventory: rungs tradable at L, rungs quoted two-sided at F1 / at Fe, F1 spread > 5c count, predictor values (units of the underlying)")
print("kind series  reopen     event      rungs_L  at_F1  at_Fe(frame)   F1 wide(>5c)  mean spread c: L / F1 / Fe  | P1=c_L-ref_L   P2=P1-med(b hist)[n]   P3=c_L-c_(L-1)   P4=perp mid-ref   | ORACLE ref_F1-ref_L   c_Fe-c_L")
for c in CL:
    r = c["r"]
    s = r["s"]
    dp = 4 if PERP[0][s]["ref"] < 100 else 2
    at1 = [k for k in c["sel"] if k in c["tF1"]]
    ate = [k for k in c["sel"] if k in c["tFe"]]
    wide = sum(1 for k in at1 if c["tF1"][k][2] - c["tF1"][k][1] > TK_MAX_SPREAD + 1e-9)
    spL = mean([(c["sel"][k][2] - c["sel"][k][1]) * 100 for k in c["sel"]])
    sp1 = mean([(c["tF1"][k][2] - c["tF1"][k][1]) * 100 for k in at1])
    spe = mean([(c["tFe"][k][2] - c["tFe"][k][1]) * 100 for k in ate])
    print(f"{r['kind']:4s} {NAME[s]:7s} {r['tag']:9s} {c['e'][-9:]:10s} {len(c['sel']):5d}  {len(at1):5d}  {len(ate):5d}({Zm(FR[c['j']]['ts']) if c['j'] is not None else '-'})   {wide:4d}      {spL:5.2f} / {sp1:5.2f} / {spe:5.2f}  | "
          f"{f(c['x']['P1'],dp,True):>9s}    {f(c['x']['P2'],dp,True):>9s}[{c['nhist']}]       {f(c['x']['P3'],dp,True):>9s}      {f(c['x']['P4'],dp,True):>9s}      | {f(c['o']['O1'],dp,True):>9s}   {f(c['o']['O2'],dp,True):>9s}")

PRED = [("P1", "sign(c_L - ref_L)  [the brief's example; includes the persistent basis]"),
        ("P2", "sign(c_L - ref_L - median basis of the last 8 open-ok fits of the event)  [needs history; none for the weekend]"),
        ("P3", "sign(c_L - c_(L-1))  [ladder drift over the last closed step]"),
        ("P4", "sign(perp book mid - ref) in the last closed frame  [closed perps show stale/wide books]"),
        ("P5", "per rung: buy YES if fitted P(YES)(K) > mid_L, else NO  [revert to the ladder's own fit; rung-level]"),
        ("O1", "ORACLE (look-ahead): sign(ref_F1 - ref_L)"),
        ("O2", "ORACLE (look-ahead): sign(c_Fe - c_L)")]


def rung_signal(c, key, K, mid0):
    if key in ("P1", "P2", "P3", "P4"):
        return sgn(c["x"][key])
    if key == "P5":
        p = norm.cdf((c["fL"]["c"] - K) / c["fL"]["w"])
        return sgn(p - mid0, 1e-12)
    if key == "O1":
        return sgn(c["o"]["O1"])
    if key == "O2":
        return sgn(c["o"]["O2"]) if c["o"]["O2"] is not None else 0
    raise KeyError(key)


def evaluate(key, frame_kind):
    """returns list of per-cluster dicts with per-rung markouts for the predictor `key` marked at F1 or Fe"""
    out = []
    for c in CL:
        tab = c["tF1"] if frame_kind == "F1" else c["tFe"]
        if frame_kind == "Fe" and c["j"] is None:
            continue
        tL = rung_table(c["L"], c["s"], c["e"])
        rr = []
        n_nosig, n_nomark = 0, 0
        for k, (K, yb0, ya0) in c["sel"].items():
            sig = rung_signal(c, key, K, (yb0 + ya0) / 2)
            if sig == 0:
                n_nosig += 1
                continue
            if k not in tab:
                n_nomark += 1
                continue
            _, yb1, ya1 = tab[k]
            rr.append(markouts(sig, yb0, ya0, yb1, ya1))
        out.append(dict(c=c, rr=rr, n_nosig=n_nosig, n_nomark=n_nomark))
    return out


def summarize(ev, label):
    """pooled over rungs and over clusters; counts"""
    cl = [x for x in ev if x["rr"]]
    n_rung = sum(len(x["rr"]) for x in cl)
    res = {}
    for mi, mn in enumerate(("M0", "M1", "M2", "M3")):
        rung_vals = [rr[mi] * 100 for x in cl for rr in x["rr"]]
        cl_vals = [np.mean([rr[mi] for rr in x["rr"]]) * 100 for x in cl]
        res[mn] = (mean(rung_vals), mean(cl_vals), sum(1 for v in cl_vals if v > 1e-9), sum(1 for v in cl_vals if v < -1e-9), sum(1 for v in cl_vals if abs(v) <= 1e-9), cl_vals)
    return len(cl), n_rung, res


print("\n3b. Sign table per predictor.  n_cl = clusters with >= 1 marked rung; n_rung = marked rungs; cells = mean over rungs / mean over clusters (cents per contract) [clusters >0 / <0 / =0]")
print("    FLAG = perp truly closed; CAL = placebo (perp flag stayed 1).  Marked at F1.")
for frame_kind in ("F1", "Fe"):
    print(f"\n  --- marked at {frame_kind} ---")
    for kind in ("FLAG", "CAL", "ALL"):
        print(f"  [{kind}]")
        print("   pred  n_cl n_rung | M0 gross mid-mid         | M1 mark mid, entry fee    | M2 mark bid, entry fee    | M3 round trip, both fees  | rungs with no signal / no F quote")
        for key, desc in PRED:
            ev = evaluate(key, frame_kind)
            if kind != "ALL":
                ev = [x for x in ev if x["c"]["r"]["kind"] == kind]
            ncl, nr, res = summarize(ev, key)
            cells = []
            for mn in ("M0", "M1", "M2", "M3"):
                a, b, pos, neg, zer, _ = res[mn]
                cells.append(f"{f(a,2,True):>7s}/{f(b,2,True):>7s} [{pos}/{neg}/{zer}]")
            ns = sum(x["n_nosig"] for x in ev)
            nm = sum(x["n_nomark"] for x in ev)
            print(f"   {key:4s} {ncl:4d} {nr:5d}  | " + " | ".join(cells) + f" | {ns} / {nm}")
print("\n  predictor definitions:")
for key, desc in PRED:
    print(f"   {key}: {desc}")

print("\n3c. Primary predictor P1 cluster by cluster (marked at F1; M-columns are cluster means in cents per contract; sign = direction taken)")
print("kind series  reopen     event      sign  rungs marked   M0      M1      M2      M3     | ORACLE O1 sign  agree?")
ev = evaluate("P1", "F1")
for x in ev:
    c = x["c"]
    r = c["r"]
    if x["rr"]:
        m = [np.mean([rr[i] for rr in x["rr"]]) * 100 for i in range(4)]
        print(f"{r['kind']:4s} {NAME[c['s']]:7s} {r['tag']:9s} {c['e'][-9:]:10s} {sgn(c['x']['P1']):+3d}   {len(x['rr']):4d}      {m[0]:+6.2f}  {m[1]:+6.2f}  {m[2]:+6.2f}  {m[3]:+6.2f}  |  {sgn(c['o']['O1']):+3d}            {'yes' if sgn(c['o']['O1'])==sgn(c['x']['P1']) else 'no'}")
    else:
        print(f"{r['kind']:4s} {NAME[c['s']]:7s} {r['tag']:9s} {c['e'][-9:]:10s} {sgn(c['x']['P1']):+3d}   none marked (rungs at L {len(c['sel'])}; no signal {x['n_nosig']}; not quoted two-sided at F1 {x['n_nomark']})")

print("\n3d. Direction table: how often did the predictor's sign equal the realised sign of the perp gap (ref_F1 - ref_L) and of the ladder move (c_Fe - c_L)?  clusters, not rungs")
print("   pred   sign vs sign(ref_F1-ref_L): agree / disagree / undefined      sign vs sign(c_Fe-c_L): agree / disagree / undefined")
for key in ("P1", "P2", "P3", "P4"):
    a1 = d1 = u1 = a2 = d2 = u2 = 0
    for c in CL:
        sg = sgn(c["x"][key])
        o1, o2 = sgn(c["o"]["O1"]), sgn(c["o"]["O2"]) if c["o"]["O2"] is not None else 0
        if sg == 0 or o1 == 0:
            u1 += 1
        elif sg == o1:
            a1 += 1
        else:
            d1 += 1
        if sg == 0 or o2 == 0:
            u2 += 1
        elif sg == o2:
            a2 += 1
        else:
            d2 += 1
    print(f"   {key}      {a1:3d} / {d1:3d} / {u1:3d}                                         {a2:3d} / {d2:3d} / {u2:3d}")

# ================================================================================================================
hdr("4. P8 MAKER SIDE: WHICH RESTING QUOTES WOULD HAVE BEEN PICKED OFF AT THE REOPEN")
print("Setup: a quote left resting at the touch of every tradable rung from frame L (YES bid at yb_L, YES ask at ya_L), never re-quoted until frame F1 (a 30-minute frame is the only clock the data has,")
print("so this is an UPPER BOUND on what a maker who re-quotes inside the half hour would suffer).  Two crossing tests, both from the frame-F1 two-sided book of the same rung:")
print("  MID test   : bid hit if mid_F1 < yb_L ; ask lifted if mid_F1 > ya_L   (our quote is beyond the new fair)  loss = distance to the new mid, cents")
print("  STRICT test: bid filled if ask_F1 <= yb_L ; ask filled if bid_F1 >= ya_L   (the whole new book has moved through our quote: a fill is certain)  loss = distance to the new mid")
print("Passive fills pay no fee.  per-rung P&L = loss on the crossed side only (0 if not crossed): mean over all rungs of the cluster = expected loss per resting rung-pair.")
print("kind series  reopen     event      rungs | MID: bid hit / ask lifted  mean loss when crossed  mean over all rungs | STRICT: bid / ask   mean loss when crossed | mean |dmid| c | share crossed (mid)")
agg = collections.defaultdict(list)
for c in CL:
    r = c["r"]
    both = [k for k in c["sel"] if k in c["tF1"]]
    if not both:
        print(f"{r['kind']:4s} {NAME[c['s']]:7s} {r['tag']:9s} {c['e'][-9:]:10s}  no rung quoted at F1")
        continue
    bh = al = sb = sa = 0
    loss_m, loss_s, allpl, absd = [], [], [], []
    for k in both:
        K, yb0, ya0 = c["sel"][k]
        _, yb1, ya1 = c["tF1"][k]
        mid1 = (yb1 + ya1) / 2
        absd.append(abs(mid1 - (yb0 + ya0) / 2) * 100)
        pl = 0.0
        if mid1 < yb0 - 1e-12:
            bh += 1
            loss_m.append((yb0 - mid1) * 100)
            pl = -(yb0 - mid1) * 100
        elif mid1 > ya0 + 1e-12:
            al += 1
            loss_m.append((mid1 - ya0) * 100)
            pl = -(mid1 - ya0) * 100
        allpl.append(pl)
        if ya1 <= yb0 + 1e-12:
            sb += 1
            loss_s.append((yb0 - mid1) * 100)
        elif yb1 >= ya0 - 1e-12:
            sa += 1
            loss_s.append((mid1 - ya0) * 100)
    agg[r["kind"]].append(dict(n=len(both), bh=bh, al=al, sb=sb, sa=sa, lm=loss_m, ls=loss_s, allpl=allpl))
    print(f"{r['kind']:4s} {NAME[c['s']]:7s} {r['tag']:9s} {c['e'][-9:]:10s} {len(both):4d} |  {bh:5d} / {al:5d}          {f(mean(loss_m),2) if loss_m else 'n/a':>7s}              {mean(allpl):+7.2f}        |  {sb:4d} / {sa:3d}         {f(mean(loss_s),2) if loss_s else 'n/a':>7s}           | {mean(absd):6.2f}   |  {(bh+al)/len(both):.2f}")
for kind, lst in agg.items():
    nr = sum(x["n"] for x in lst)
    lm = [v for x in lst for v in x["lm"]]
    ls = [v for x in lst for v in x["ls"]]
    ap = [v for x in lst for v in x["allpl"]]
    print(f"  {kind}: clusters {len(lst)}, rungs {nr}; MID test: bids hit {sum(x['bh'] for x in lst)}, asks lifted {sum(x['al'] for x in lst)}, crossed share {(sum(x['bh']+x['al'] for x in lst))/nr:.2f}, mean loss per crossed quote {f(mean(lm),2)}c, max {f(max(lm) if lm else None,2)}c, "
          f"mean over all rungs {mean(ap):+.2f}c; STRICT: bids {sum(x['sb'] for x in lst)}, asks {sum(x['sa'] for x in lst)}, mean loss when crossed {f(mean(ls),2)}c")

print("\n4b. Direction check: do the picked-off quotes line up with the sign of the PERP gap (ref_F1 - ref_L) or with the sign of the LADDER move (c_Fe - c_L)?  (MID test at F1, rungs)")
for kind in ("FLAG", "CAL"):
    for lab, key in (("perp gap sign", "O1"), ("ladder-centre move sign", "O2")):
        for dirn in (+1, -1):
            cc = [c for c in CL if c["r"]["kind"] == kind and c["o"][key] is not None and sgn(c["o"][key]) == dirn]
            nb = na = nr = 0
            for c in cc:
                for k in c["sel"]:
                    if k in c["tF1"]:
                        _, yb0, ya0 = c["sel"][k]
                        _, yb1, ya1 = c["tF1"][k]
                        m1 = (yb1 + ya1) / 2
                        nr += 1
                        nb += m1 < yb0 - 1e-12
                        na += m1 > ya0 + 1e-12
            print(f"   {kind:4s} {lab:24s} {dirn:+d}: clusters {len(cc)}, rungs {nr}, bids hit {nb}, asks lifted {na}")
print("   (a bid is hit when the YES price falls, an ask is lifted when it rises: with a perfect link, + gap -> asks lifted only, - gap -> bids hit only)")

print("\n4c. Same MID-test count at Fe (first fitted frame stamped >= 15 min after 23:00Z) instead of F1")
for kind in ("FLAG", "CAL"):
    nb = na = nr = 0
    for c in CL:
        if c["r"]["kind"] != kind or c["j"] is None:
            continue
        for k in c["sel"]:
            if k in c["tFe"]:
                _, yb0, ya0 = c["sel"][k]
                _, yb1, ya1 = c["tFe"][k]
                m1 = (yb1 + ya1) / 2
                nr += 1
                nb += m1 < yb0 - 1e-12
                na += m1 > ya0 + 1e-12
    print(f"   {kind:4s} at Fe: rungs {nr}, bids hit {nb}, asks lifted {na}, crossed share {(nb+na)/nr if nr else float('nan'):.2f}")

# ================================================================================================================
hdr("5. SAMPLE-SIZE ARITHMETIC FOR THE PRE-DECLARED TEST (from the sample's own cluster dispersion; no significance claim)")
ev = evaluate("P1", "F1")
cl_m2 = [np.mean([rr[2] for rr in x["rr"]]) * 100 for x in ev if x["rr"]]
cl_m1 = [np.mean([rr[1] for rr in x["rr"]]) * 100 for x in ev if x["rr"]]
cl_m0 = [np.mean([rr[0] for rr in x["rr"]]) * 100 for x in ev if x["rr"]]
for lab, v in (("M0", cl_m0), ("M1", cl_m1), ("M2", cl_m2)):
    s_ = sdev(v)
    print(f"  P1 {lab}: clusters n={len(v)}  mean {mean(v):+.2f}c  sd of cluster means {s_:.2f}c  -> clusters needed for a standard error of 1.0c: {math.ceil((s_/1.0)**2) if s_==s_ else 'n/a'};  of 0.5c: {math.ceil((s_/0.5)**2) if s_==s_ else 'n/a'}")
fee_e = [FEE(c["sel"][k][2]) * 100 for c in CL for k in c["sel"]]
spr = [(c["sel"][k][2] - c["sel"][k][1]) * 100 for c in CL for k in c["sel"]]
print(f"  cost anatomy at L over all {len(spr)} tradable rungs: mean spread {mean(spr):.2f}c (a taker pays half = {mean(spr)/2:.2f}c on entry), mean entry fee (at the ask) {mean(fee_e):.2f}c")
print(f"  break-even: a P1 follower needs the rung to move {mean(spr)/2 + mean(fee_e):.2f}c in its favour at the mid just to cover half-spread plus entry fee (M1), and {mean(spr)/2 + mean(fee_e) + mean(spr)/2:.2f}c at the bid (M2)")
for kind in ("FLAG", "CAL"):
    evk = [x for x in ev if x["rr"] and x["c"]["r"]["kind"] == kind]
    for mi, lab in ((1, "M1"), (2, "M2")):
        v = [np.mean([rr[mi] for rr in x["rr"]]) * 100 for x in evk]
        print(f"  P1 {lab} {kind}-only: clusters n={len(v)}  mean {mean(v):+.2f}c  sd of cluster means {sdev(v):.2f}c  -> clusters for SE 1.0c: {math.ceil(sdev(v)**2) if sdev(v)==sdev(v) else 'n/a'}")
evo = evaluate("O2", "Fe")
for kind in ("FLAG",):
    v = [np.mean([rr[1] for rr in x["rr"]]) * 100 for x in evo if x["rr"] and x["c"]["r"]["kind"] == kind]
    print(f"  O2 (oracle) M1 at Fe {kind}-only: clusters n={len(v)}  mean {mean(v):+.2f}c  sd {sdev(v):.2f}c  (the ceiling for any predictor of the ladder's own post-reopen move)")
nreop_flag = len({id(c['r']) for c in CL if c['r']['kind'] == 'FLAG'})
print(f"  distinct FLAG reopens in clusters: {nreop_flag}; distinct reopen DAYS: 2 (Sun 12-20, Mon 12-21); distinct series with a FLAG cluster: {len({c['s'] for c in CL if c['r']['kind']=='FLAG'})}")

hdr("6. PRE-DECLARATION FOR THE NEXT REOPENS (fixed now; nothing below was tuned on a result)")
print("""Scope.  Every snapshot-flag reopen (open 0 -> 1) of the six perps from frame 12-22 22:00Z on, i.e. each Mon-Fri daily break (energy; metals/copper/natgas count only if their flag closes) and the
  weekend reopen of 12-27 ~23:00Z.  CAL (flag stays 1, calendar 23:00Z) reopens are logged as placebo and never counted.  The 12-24 early close and any exchange holiday are logged and flagged, still counted.
Cluster.  One per (series x reopen): the FRONT event (earliest close) alive with >= 2 h to close at F1 and >= 5 qualifying rungs at L.  n counted = clusters, not rungs.
Taker rule T1 (fixed, primary).  At L (last frame with open=0): s = sign(c_L - ref_L - b_hist), b_hist = median of (c - ref) over the last 8 open-ok fits of the SAME event taken before the closure
  (the 8 h before the closure time, not before L: this repairs P2, which had no weekend history).  No b_hist -> no trade, counted.  Trade every two-sided rung with mid in [0.10, 0.90], spread <= 5c at L,
  cross at the touch.  Mark at Fe = first frame stamped >= 15 min after 23:00Z with a fit (primary; the F1 book is 5-54c wide on weekend reopens) and at F1 (secondary).  Measures M0-M3 exactly as above.
Pass (to propose a paper bot, not to trade): >= 30 FLAG clusters from >= 10 distinct reopen dates incl. 12-27, AND pooled cluster-mean M1 at Fe >= +1.0c, AND M2 at Fe >= 0,
  AND >= 60% of clusters with M1 > 0, AND the sign unchanged after dropping the single best cluster, AND the same sign in daily-only and weekend-only subsets.
Kill (stop, no bot): at >= 12 FLAG clusters, pooled cluster-mean M1 at Fe <= 0, OR share of clusters with M1 > 0 below 40%, OR the oracle O2 (M1 at Fe) <= +1.0c (then even knowing the ladder's own move
  does not pay and the whole class is dead whatever the predictor).  Re-evaluate P1/P3/P4/P5 as secondary readings only; picking whichever of them wins later is not allowed.
Maker rule M-pull (pre-declared, to be tested on the same clusters; split by reopen type because the daily breaks here were benign): leave-no-quotes-across-the-reopen is worth adopting for a reopen type if the
  pooled FLAG mean over all resting rungs of the section-4 MID-test loss is >= 1.0c for that type at >= 12 clusters of that type; drop it for that type if < 0.5c at >= 12 clusters.""")
print("\nEND")
