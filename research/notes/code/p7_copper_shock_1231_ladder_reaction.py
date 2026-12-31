#!/usr/bin/env python3
"""P7 event study (n = 1): how the open copper ladders (KXCOPPERD, KXCOPPERW, KXCOPPERMON, event suffix 26DEC3117, all
close 2026-12-31 22:00Z) reacted to the copper perp index jump of 2026-12-31 (about 5.53 -> 6.38 and then 6.02 at the print).
Research only: paper, reads the ledger through engine.panel (recorded frames only), never touches the hold-out, never edits data/.

Run from anywhere:  python3 -I research/notes/code/p7_copper_shock_1231_ladder_reaction.py > research/notes/code/p7_copper_shock_1231_ladder_reaction.out.txt
Writes (deterministic, byte-identical on a re-run): the .out.txt above (stdout) and research/notes/code/p7_copper_shock_1231_rungs.csv.

CONVENTIONS REUSED from this desk's ladder reading (research/notes/code/p7_coppermon_ladder_study.py; its module runs a whole
study at import so the functions are COPIED here, not imported; p7_cuau_lib.py and p7_scorekit_copper_horizon.py were read for
the rest):
  * contract rule: "above K" on a value rounded to 2 dp  =>  YES <=> round(S,2) > K  <=>  S >= K + 0.005. Fits and fairs use K + 0.005.
  * ladder fit: P(S>K) = N((u - ln K' - s^2/2)/s), u = ln S* (driftless lognormal, S* = implied spot / forward), s = total log sd to
    the settle; least squares on rung MIDS (yb+ya)/2 of rungs with 0.03 <= mid <= 0.97, Nelder-Mead from a probit start (fit2);
    needs >= 3 usable rungs. Offset = 1e4 * ln(S*/perp ref). The coppermon study applies NO spread filter (variant A, primary);
    p7_scorekit_copper_horizon.py's rung-frame filter keeps spread <= 10c (variant B, reported next to it).
  * vol of the perp REF: engine.sdk.realized_vol_bars on the engine's 30-minute perp bars (data/meta/perp_bars.json), open and
    not-stale bars only (engine.perptape.bar_flags), the last 192 usable bars, gaps > 2 bars dropped (gap='exclude'), a bar counts only when its
    slot has ENDED at the instant used (slot + 1800 <= t; the stored bar is the last tick of its slot).
  * fee: engine.fees.fee(cfg, market, px, qty) = round_up_to_cent(0.07 * mult * qty * px * (1-px)) for the whole order (the broker's
    rounding); per contract = order fee / qty.

PRE-DECLARED CHOICES (written before the first run; nothing below was tuned on a result)
  Frames: every recorded frame (panel.frames(..., fine=True): the 30-minute full frames and the two-minute near-close frames)
    with ts <= 22:00:00Z (the close) from 2026-12-30 23:00Z; a LADDER FRAME is a distinct ts at which at least one row of the three
    ladders of event 26DEC3117 is recorded (a raw and a fine frame with the same ts are merged by market id; their shared rows agree).
    Fine frames are PARTIAL (only markets within 3 h of close, and only quoted ones), the 30-minute raw frames are the whole ladder.
  Pairing: a quote is paired with the perp ref of the PREVIOUS frame of the combined stream (the last frame with a smaller ts that
    carries the copper perp), never the same frame's. Between 00:00Z and 19:00Z that previous frame is the two-minute near-close
    frame in which the engine recorded only the perps (about 2 min old) except where the recorder skipped a stretch (08:08Z..10:02Z).
  Jump clocks: ref0 = ref of the 02:27:19Z frame; onset = first frame with ref >= 1.01 * ref0; half = first frame >= 1.075 * ref0;
    full = the first frame >= 1.15 * ref0 (the +15% of the brief).
  Within-X test: |ln(S*/ref_prev)| < X, X = 1% and 0.3% (log, not simple, return; the difference is below 0.01 percentage points).
  Informed bound (hindsight): at each ladder frame, for EVERY rung with a displayed ask on the side the settlement result says won, buy
    q = min(100, displayed size) contracts at that ask. Filters: displayed size >= 1 contract, 0 < price < 1. P&L = q*(1 - px) - order fee.
  Rule (no ladder input): fair_yes = N((ln(ref_prev) - ln(K + 0.005) - s^2/2)/s), s = sigma_b * sqrt((settle - ref_ts_prev)/year),
    sigma_b = the perp-ref vol above as of ref_ts_prev. Buy YES when fair_yes - ya - fee/contract > 0.03, buy NO when
    (1 - fair_yes) - na - fee/contract > 0.03, na = 1 - yb, fee on the same q = min(100, displayed size) order, same filters (size >= 1,
    0 < px < 1). No spread filter, no rung-count filter, no age filter on ref_prev. One vol only (sigma_b, multiplier 1).
  Sensitivities (reported next to it, never replacing it): sigma_b x0.75, x1.25; ref lagged to the previous LADDER frame (about 30 min);
    edge threshold 0.05 and 0.00. The hourly candle cache ends 2026-12-31 01:00Z, so a candle vol is NOT used.
  Independent bets: all three ladders and every rung close at the same instant on the same print: ONE bet. Everything per frame, per rung or
    per ladder below is the same bet seen many times; sums are not independent P&L. "Total over frames" re-runs the rule at every frame
    (each order hypothetical, rungs can repeat); "first fire per rung" holds one position per rung (a bot that buys a rung once).
  One tick later: the same order (same side, same q) at the market's NEXT recorded row (any later frame carrying the market with an ask on that side);
    a row is a 'tick later' when it is <= 200 s on (late.py convention), otherwise its gap is printed. A row with no quote leaves the result.
Not checked here: the broker's 50% fill fraction (execution.fill_fraction) is NOT applied, orders are the full displayed size up to 100 contracts.
"""
import sys
sys.dont_write_bytecode = True
import os, json, math, csv, datetime as dt, bisect
from statistics import NormalDist, median

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
from engine import panel                                   # noqa: E402
from engine.fees import fee as engine_fee                  # noqa: E402
from engine.perptape import bar_flags                      # noqa: E402
from engine.sdk import realized_vol_bars                   # noqa: E402

ND = NormalDist()
N = ND.cdf
DATA = "data"
PERP = "P:KXCOPPERPERP"
TKR = "KXCOPPERPERP"
EVENT_SUFFIX = "26DEC3117"
SERIES = ("KXCOPPERD", "KXCOPPERW", "KXCOPPERMON")
SHORT = {"KXCOPPERD": "D", "KXCOPPERW": "W", "KXCOPPERMON": "MON"}
SETTLE = 1798754400.0                      # 2026-12-31 22:00:00Z
YEAR_S = 365.0 * 86400.0
ROUND = 0.005
EDGE_MIN = 0.03
BAR_S = 1800.0
CFG = json.load(open("config/fund.json"))


def utc(ts, secs=True):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%H:%M:%S" if secs else "%H:%M") + "Z"


def U(h, m=0, s=0, d=31, mo=12):
    return dt.datetime(2026, mo, d, h, m, s, tzinfo=dt.timezone.utc).timestamp()


# ------------------------------------------------------------------ ladder fit (copied from p7_coppermon_ladder_study.py)
def pabove(u, lnK, s):
    return N((u - lnK - 0.5 * s * s) / s)


def sse2(u, s, pts):
    return sum((pabove(u, lk, s) - p) ** 2 for lk, p in pts)


def nm(f, x0, step, iters=220):
    n = len(x0)
    sim = [list(x0)]
    for i in range(n):
        x = list(x0)
        x[i] += step[i]
        sim.append(x)
    fv = [f(x) for x in sim]
    for _ in range(iters):
        order = sorted(range(n + 1), key=lambda i: (fv[i], i))
        sim = [sim[i] for i in order]
        fv = [fv[i] for i in order]
        c = [sum(sim[i][j] for i in range(n)) / n for j in range(n)]
        xr = [c[j] + (c[j] - sim[-1][j]) for j in range(n)]
        fr = f(xr)
        if fr < fv[0]:
            xe = [c[j] + 2 * (c[j] - sim[-1][j]) for j in range(n)]
            fe = f(xe)
            sim[-1], fv[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < fv[-2]:
            sim[-1], fv[-1] = xr, fr
        else:
            xc = [c[j] + 0.5 * (sim[-1][j] - c[j]) for j in range(n)]
            fc = f(xc)
            if fc < fv[-1]:
                sim[-1], fv[-1] = xc, fc
            else:
                for i in range(1, n + 1):
                    sim[i] = [sim[0][j] + 0.5 * (sim[i][j] - sim[0][j]) for j in range(n)]
                    fv[i] = f(sim[i])
    i = min(range(n + 1), key=lambda i: (fv[i], i))
    return sim[i], fv[i]


def fit2(pts):
    """pts [(lnK, p)] -> (u, s, rmse) or None."""
    if len(pts) < 3:
        return None
    zs = [(lk, ND.inv_cdf(min(0.995, max(0.005, p)))) for lk, p in pts]
    mx = sum(a for a, _ in zs) / len(zs)
    mz = sum(b for _, b in zs) / len(zs)
    sxx = sum((a - mx) ** 2 for a, _ in zs)
    sl = sum((a - mx) * (b - mz) for a, b in zs) / sxx if sxx > 0 else 0.0
    s0 = (-1.0 / sl) if sl < -1e-9 else 0.05
    s0 = min(max(s0, 0.01), 0.5)
    ic = mz - sl * mx
    u0 = ic * s0 + 0.5 * s0 * s0
    f = lambda x: sse2(x[0], math.exp(max(-7.0, min(0.0, x[1]))), pts)
    x, v = nm(f, [u0, math.log(s0)], [0.002, 0.2])
    s = math.exp(max(-7.0, min(0.0, x[1])))
    return x[0], s, math.sqrt(v / len(pts))


def mid_of(m):
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None:
        return None
    return 0.5 * (yb + ya)


def usable(rows, spread_max=None):
    out = []
    for m in rows:
        md = mid_of(m)
        if md is None or not (0.03 <= md <= 0.97):
            continue
        if spread_max is not None and m["ya"] - m["yb"] > spread_max + 1e-9:
            continue
        out.append(m)
    return out


def ladder_fit(rows, spread_max=None):
    use = usable(rows, spread_max)
    pts = [(math.log(m["strike"]["floor"] + ROUND), mid_of(m)) for m in use]
    fit = fit2(pts)
    mids = [mid_of(m) for m in use]
    br = bool(mids) and min(mids) <= 0.5 <= max(mids)
    if fit is None:
        return {"n": len(use), "fit": None, "br": br}
    u, s, rm = fit
    return {"n": len(use), "fit": (u, s, rm), "br": br}


# ------------------------------------------------------------------ data
def load_frames():
    frames = []
    for fr, src in panel.frames(DATA, start=int(U(23, d=30)), end=int(SETTLE), fine=True, with_source=True):
        ts = fr.get("ts")
        if ts is None or ts > SETTLE:
            continue
        p = (fr.get("perps") or {}).get(PERP)
        rows = {}
        for m in fr.get("markets") or []:
            if m.get("series") in SERIES and str(m.get("event", "")).endswith(EVENT_SUFFIX) and m.get("close") == SETTLE:
                rows[m["id"]] = m
        frames.append((ts, p, rows, src))
    return frames


def merge(frames):
    """Distinct ts; rows merged by market id (a raw and a fine frame with one ts); the perp from either."""
    out = {}
    disagree = 0
    for ts, p, rows, src in frames:
        e = out.setdefault(ts, {"ts": ts, "perp": None, "rows": {}, "full": False})
        if src != "fine":
            e["full"] = True
        if p is not None and e["perp"] is None:
            e["perp"] = p
        for k, m in rows.items():
            if k in e["rows"]:
                a = e["rows"][k]
                if any(a.get(f) != m.get(f) for f in ("yb", "ya", "ybs", "yas")):
                    disagree += 1
                continue
            e["rows"][k] = m
    return [out[t] for t in sorted(out)], disagree


FRAMES_RAW = load_frames()
FR, DISAGREE = merge(FRAMES_RAW)
TS = [f["ts"] for f in FR]
OUT = panel.outcomes(DATA)
PRINTS = json.load(open("data/meta/settle_values.json"))
PRINT = {s: PRINTS["K:%s-%s" % (s, EVENT_SUFFIX)]["v"] for s in SERIES}

BARS = json.load(open("data/meta/perp_bars.json"))[TKR]
FLAGS = bar_flags(BARS)
USABLE = [(r[0], r[2]) for r, f in zip(BARS, FLAGS) if tuple(f) == (1, 0)]    # (slot_start, ref)


def sigma_b(t, n=192):
    s = [(a, c) for a, c in USABLE if a + BAR_S <= t][-n:]
    return realized_vol_bars(s, BAR_S, "exclude"), len(s)


def prev_perp(i):
    """The previous frame (smaller ts) that carries the perp: (ts, ref, ref_ts) or None."""
    for j in range(i - 1, -1, -1):
        p = FR[j]["perp"]
        if p is not None and p.get("ref") is not None:
            return FR[j]["ts"], p["ref"], p.get("ref_ts") or FR[j]["ts"]
    return None


def no_ask(m):
    yb = m.get("yb")
    if yb is None or yb <= 0:
        return None, 0.0
    return round(1.0 - yb, 6), (m.get("ybs") or 0.0)


def yes_ask(m):
    ya = m.get("ya")
    if ya is None or ya <= 0 or ya >= 1:
        return None, 0.0
    return ya, (m.get("yas") or 0.0)


def side_quote(m, side):
    return yes_ask(m) if side == "Y" else no_ask(m)


def order(m, side, px, size):
    """(q, fee) of the order for the displayed size, or None when the quote is not takeable under the declared filters."""
    if px is None or not (0 < px < 1) or size < 1.0:
        return None
    q = min(100.0, size)
    return q, engine_fee(CFG, m, px, q)


def result_yes(m):
    r = OUT.get(m["id"])
    return None if r is None else int(round(r[0]))


def won(m, side):
    ry = result_yes(m)
    return None if ry is None else (ry if side == "Y" else 1 - ry)


# ------------------------------------------------------------------ clocks of the jump (from the perp stream, every frame)
PERP_STREAM = [(f["ts"], f["perp"]["ref"]) for f in FR if f["perp"] is not None and f["perp"].get("ref") is not None]
ref0 = None
for t, r in PERP_STREAM:
    if t <= U(2, 27, 19) + 0.5:
        ref0 = (t, r)
T_ON = next(t for t, r in PERP_STREAM if t > ref0[0] and r >= 1.01 * ref0[1])
T_HALF = next(t for t, r in PERP_STREAM if t > ref0[0] and r >= 1.075 * ref0[1])
T_FULL = next(t for t, r in PERP_STREAM if t > ref0[0] and r >= 1.15 * ref0[1])
REF_FINAL = PERP_STREAM[-1]

LF = [i for i, f in enumerate(FR) if f["rows"] and f["ts"] >= U(0)]            # ladder frames 00:00Z..22:00Z


def hdr(t):
    print("\n" + "=" * 118 + "\n" + t + "\n" + "=" * 118)


print(__doc__.split("PRE-DECLARED")[0].strip().split("\n")[0])
print("frames in stream (distinct ts, 12-30 23:00Z..12-31 22:00Z, used only as 'previous frame' before 00:00Z): %d; raw/fine duplicates with a disagreeing quote: %d; ladder frames (>= 00:00Z): %d, of which full 30-minute frames: %d" % (len(FR), DISAGREE, len(LF), sum(1 for i in LF if FR[i]["full"])))
print("first ladder frame %s, last %s" % (utc(FR[LF[0]]["ts"]), utc(FR[LF[-1]]["ts"])))
print("prints (settle_values.json): %s" % PRINT)
print("jump clocks from the perp ref stream: ref0 %.4f at %s | onset (>= +1%%) %s ref %.4f | half (>= +7.5%%) %s | full (>= +15%%) %s | last frame %s ref %.4f" % (
    ref0[1], utc(ref0[0]), utc(T_ON), dict(PERP_STREAM)[T_ON], utc(T_HALF), utc(T_FULL), utc(REF_FINAL[0]), REF_FINAL[1]))

hdr("0a. PERP REF STREAM (every recorded frame carries the copper perp; ref and the age of the ref at the frame)")
_ps = [(f["ts"], f["perp"]["ref"], f["perp"].get("ref_ts")) for f in FR if f["perp"] is not None and f["perp"].get("ref") is not None and f["ts"] >= U(0)]
_mx = max(_ps, key=lambda x: x[1]); _mn = min(_ps, key=lambda x: x[1])
print("perp frames 00:00Z..22:00Z: %d; max ref %.4f at %s; min ref %.4f at %s; first %.4f at %s; last %.4f at %s; ref age (ts - ref_ts) max %.0f s" % (
    len(_ps), _mx[1], utc(_mx[0]), _mn[1], utc(_mn[0]), _ps[0][1], utc(_ps[0][0]), _ps[-1][1], utc(_ps[-1][0]), max(t - (rt or t) for t, _, rt in _ps)))
print("every perp frame from 02:25Z to 03:35Z: " + " ".join("%s=%.4f" % (utc(t, False)[:5] + ":" + utc(t)[6:8], r) for t, r, _ in _ps if U(2, 25) <= t <= U(3, 35)))
_gaps = [(a[0], b[0]) for a, b in zip(_ps, _ps[1:]) if b[0] - a[0] > 300]
print("gaps between consecutive perp frames above 5 min (start, minutes): " + ", ".join("%s %.0f" % (utc(a), (b - a) / 60.0) for a, b in _gaps))
# result check against the print
bad = 0
nres = 0
for f in FR:
    for m in f["rows"].values():
        ry = result_yes(m)
        if ry is None:
            continue
        nres += 1
        s = m["series"]
        exp = int(round(PRINT[s] * 100)) > int(round(m["strike"]["floor"] * 100))
        if int(exp) != ry:
            bad += 1
ids = {m["id"] for f in FR for m in f["rows"].values()}
print("result vs print rule (YES <=> round(print,2) > K), over every recorded row (%d market ids, %d rows): %d mismatches; markets with no result: %d" % (
    len(ids), nres, bad, sum(1 for k in ids if k not in OUT)))

hdr("0. FRAME CENSUS (every ladder frame used; rows = recorded rows of the event; q2 = rows with both sides quoted; q1 = rows with one side only)")
print("%-9s %-5s %-5s | %-22s | %-22s | %-22s | prev frame age s" % ("frame", "full", "perp", "D rows q2 q1", "W rows q2 q1", "MON rows q2 q1"))
def census_cell(f, sr):
    rr = [m for m in f["rows"].values() if m["series"] == sr]
    q2 = sum(1 for m in rr if m.get("yb") is not None and m.get("ya") is not None)
    q1 = sum(1 for m in rr if (m.get("yb") is None) != (m.get("ya") is None))
    return "%3d %3d %3d" % (len(rr), q2, q1)
for i in LF:
    f = FR[i]
    pp = prev_perp(i)
    print("%-9s %-5s %-5s | %-22s | %-22s | %-22s | %.0f" % (utc(f["ts"]), "full" if f["full"] else "fine", "yes" if f["perp"] else "no", census_cell(f, "KXCOPPERD"), census_cell(f, "KXCOPPERW"), census_cell(f, "KXCOPPERMON"), f["ts"] - pp[0]))
fine_ladder = [FR[i]["ts"] for i in LF if not FR[i]["full"]]
print("near-close (fine, two-minute) ladder frames: %d, from %s to %s; full ladder frames: %d" % (len(fine_ladder), utc(fine_ladder[0]), utc(fine_ladder[-1]), sum(1 for i in LF if FR[i]["full"])))
_full_rows = [sum(len([m for m in FR[i]["rows"].values() if m["series"] == sr]) for sr in SERIES) for i in LF if FR[i]["full"]]
print("rows per full ladder frame (D+W+MON): min %d, max %d; first full frame %d rows; frames from 19:00:00Z to 20:00:00Z in the stream: %d, of which carrying copper ladder rows: %d (full ones: %d)" % (
    min(_full_rows), max(_full_rows), _full_rows[0], sum(1 for f in FR if U(19) <= f["ts"] < U(20)), sum(1 for f in FR if U(19) <= f["ts"] < U(20) and f["rows"]), sum(1 for f in FR if U(19) <= f["ts"] < U(20) and f["rows"] and f["full"])))
# the 'na' field vs 1 - yb consistency where recorded
chk = [(m.get("na"), m.get("yb")) for f in FR for m in f["rows"].values() if m.get("na") is not None and m.get("yb") is not None]
print("rows carrying both 'na' and 'yb': %d, with |na - (1 - yb)| > 1e-6: %d" % (len(chk), sum(1 for a, b in chk if abs(a - (1 - b)) > 1e-6)))
# strikes common to the ladders at all (any frame)
sk = {sr: {round(m["strike"]["floor"], 2) for f in FR for m in f["rows"].values() if m["series"] == sr} for sr in SERIES}
print("distinct strikes recorded: D %d, W %d, MON %d; strikes in common: D&W %d, D&MON %d, W&MON %d" % (
    len(sk["KXCOPPERD"]), len(sk["KXCOPPERW"]), len(sk["KXCOPPERMON"]), len(sk["KXCOPPERD"] & sk["KXCOPPERW"]), len(sk["KXCOPPERD"] & sk["KXCOPPERMON"]), len(sk["KXCOPPERW"] & sk["KXCOPPERMON"])))

# ================================================================ 1. ladder centre vs the previous frame's perp ref
REC = []
for i in LF:
    f = FR[i]
    pp = prev_perp(i)
    ts = f["ts"]
    rec = {"i": i, "ts": ts, "prev": pp}
    sb, nb = sigma_b(pp[2]) if pp else (None, 0)
    rec["sigma_b"], rec["nbars"] = sb, nb
    T = SETTLE - ts
    for s in SERIES:
        rows = [m for m in f["rows"].values() if m["series"] == s]
        rec[s] = {"nrows": len(rows)}
        for tag, sp in (("A", None), ("B", 0.10)):
            lf = ladder_fit(rows, sp)
            d = {"n": lf["n"], "fit": lf["fit"], "br": lf["br"]}
            if lf["fit"] and pp:
                u, sd, rm = lf["fit"]
                d.update(Sstar=math.exp(u), s=sd, rmse=rm, sig_impl=sd / math.sqrt(T / YEAR_S) if T > 0 else None,
                         off_bp=1e4 * (u - math.log(pp[1])), off_print_bp=1e4 * (u - math.log(PRINT[s])),
                         med=math.exp(u - 0.5 * sd * sd))
            rec[s][tag] = d
            rec[s][tag + "br"] = d if d["br"] else {"n": d["n"], "fit": None, "br": False}     # bracketed: usable mids on both sides of 0.5
    REC.append(rec)

hdr("1. LADDER CENTRE vs THE PERP REF OF THE PREVIOUS FRAME (S* = fitted implied spot, s = fitted total log sd, sig = s/sqrt(T) annualised, off = 1e4 ln(S*/ref_prev))")
print("variant A = coppermon convention (no spread filter); variant B = spread <= 10c. n = usable rungs (0.03 <= mid <= 0.97, both sides quoted); rmse = fit rmse in cents of probability;")
print("off = 1e4 ln(S*/ref_prev); offP = 1e4 ln(S*/6.02 print) (hindsight, for reference only); '*' = usable mids do not bracket 0.5 (extrapolated fit), '!' = s at a fit bound.")
print("%-9s %-8s %-8s %-5s | %-39s | %-39s | %-39s" % ("frame", "prev ts", "ref_prev", "age_s", "D    n    S*   sig   off  offP  rmse", "W    n    S*   sig   off  offP  rmse", "MON  n    S*   sig   off  offP  rmse"))


def cell(d):
    if d["fit"] is None:
        return "n=%-2d  no fit" % d["n"]
    flag = ("!" if (d["s"] >= 0.99 or d["s"] <= 0.0009) else " ") + ("*" if not d["br"] else " ")
    return "n=%-2d %6.3f %5.2f %+6.0f %+6.0f %5.1f%s" % (d["n"], d["Sstar"], d["sig_impl"], d["off_bp"], d["off_print_bp"], 100.0 * d["rmse"], flag)


for r in REC:
    pp = r["prev"]
    print("%-9s %-8s %-8.4f %-5.0f | %-39s | %-39s | %-39s" % (
        utc(r["ts"]), utc(pp[0]), pp[1], r["ts"] - pp[0], cell(r["KXCOPPERD"]["A"]), cell(r["KXCOPPERW"]["A"]), cell(r["KXCOPPERMON"]["A"])))
print("(variant B rows are in the rungs section of the note's table; here only the frames where B differs from A by more than 25 bp or B has no fit are listed)")
for r in REC:
    diff = []
    for s_ in SERIES:
        a, b = r[s_]["A"], r[s_]["B"]
        if (a["fit"] is None) != (b["fit"] is None) or (a["fit"] and b["fit"] and abs(a["off_bp"] - b["off_bp"]) > 25):
            diff.append("%s A %s | B %s" % (SHORT[s_], cell(a), cell(b)))
    if diff:
        print("  %s  " % utc(r["ts"]) + " ;; ".join(diff))


def first_within(series, tag, x_pct, t_from, label):
    """Returns dict: hit = (r, d, n ladder frames from the clock up to and including it, n fitted among them) of the first fitted ladder frame with ts >= t_from and
    |ln(S*/ref_prev)| < x_pct %; stay19 / stayclose = the first fitted frame from which EVERY later fitted frame (to 19:00Z exclusive / to the close) stays within."""
    cand = [r for r in REC if r["ts"] >= t_from]
    fitted = [(r, r[series][tag]) for r in cand if r[series][tag].get("fit")]
    ok = lambda d: abs(d["off_bp"]) < x_pct * 100.0
    out = {"t_from": t_from, "x": x_pct}
    for key, lim in (("hit", None), ("stay19", U(19)), ("stayclose", SETTLE + 1)):
        res = None
        if key == "hit":
            h = next(((r, d) for r, d in fitted if ok(d)), None)
        else:
            sub = [(r, d) for r, d in fitted if r["ts"] < lim]
            h = None
            for k, (r, d) in enumerate(sub):
                if all(ok(dd) for _, dd in sub[k:]):
                    h = (r, d)
                    break
        if h:
            r, d = h
            nfr = sum(1 for x in cand if x["ts"] <= r["ts"])
            nfit = sum(1 for x, _ in fitted if x["ts"] <= r["ts"])
            res = (r, d, nfr, nfit)
        out[key] = res
    return out


def fmt_fw(h, t_from):
    if h is None:
        return "never"
    r, d, nfr, nfit = h
    return "%s (%+.0f bp; %d ladder frames from the clock, %d fitted; %.0f min after)" % (utc(r["ts"]), d["off_bp"], nfr, nfit, (r["ts"] - t_from) / 60.0)


for tag in ("A", "Abr", "B", "Bbr"):
    hdr("1b. TIME TO WITHIN X OF THE PERP REF (variant %s%s)  -- clocks: onset %s | half %s | full %s; a ladder frame counts when its ts >= the clock" % (tag[0], " bracketed fits only" if tag.endswith("br") else "", utc(T_ON), utc(T_HALF), utc(T_FULL)))
    for s in SERIES:
        for lab, t0 in (("onset", T_ON), ("half", T_HALF), ("full", T_FULL)):
            for x in (1.0, 0.3):
                fw = first_within(s, tag, x, t0, lab)
                print("%-4s from %-5s within %.1f%%: first %s | stays within through the frames before 19:00Z: %s | stays within to the close: %s" % (
                    SHORT[s], lab, x, fmt_fw(fw["hit"], t0), fmt_fw(fw["stay19"], t0), fmt_fw(fw["stayclose"], t0)))
    # frames before the jump for reference
    pre = [r for r in REC if r["ts"] <= ref0[0] + 0.5]
    print("pre-jump reference (ladder frames from 00:00Z up to %s): " % utc(ref0[0]) + "; ".join("%s |off| bp %s" % (SHORT[s], ",".join("%.0f" % abs(r[s][tag]["off_bp"]) for r in pre if r[s][tag].get("fit"))) for s in SERIES))

PERIODS = [("A pre-jump (00:00Z..02:45Z)", U(0), T_ON), ("B onset..full (02:45Z..03:29Z)", T_ON, T_FULL), ("C 03:29Z..06:00Z", T_FULL, U(6)), ("D 06:00Z..19:00Z", U(6), U(19)), ("E last 3 h 19:00Z..22:00Z", U(19), SETTLE + 1)]
hdr("1c. HOW FAR WAS EACH CENTRE FROM THE PERP REF (previous frame) vs FROM THE 6.02 PRINT (hindsight), mean absolute bp, by period; variant A fits that bracket 0.5 and have rmse <= 10c")
print("%-30s %-4s %4s | %-9s %-9s | %-9s  (last column: the perp ref_prev itself vs the print, same frames)" % ("period", "lad", "n", "|S*-ref|", "|S*-prt|", "|ref-prt|"))
for lab, a, b in PERIODS:
    for sr in SERIES:
        rr = [r for r in REC if a <= r["ts"] < b and r[sr]["A"].get("fit") and r[sr]["A"]["br"] and r[sr]["A"]["rmse"] <= 0.10]
        if rr:
            print("%-30s %-4s %4d | %9.0f %9.0f | %9.0f" % (lab, SHORT[sr], len(rr), sum(abs(r[sr]["A"]["off_bp"]) for r in rr) / len(rr), sum(abs(r[sr]["A"]["off_print_bp"]) for r in rr) / len(rr),
                                                         sum(abs(1e4 * math.log(r["prev"][1] / PRINT[sr])) for r in rr) / len(rr)))

_r4 = next(r for r in REC if abs(r["ts"] - U(4, 0, 1)) < 5)
_sg = _r4["sigma_b"]
_T = max(SETTLE - _r4["prev"][2], 1)
_srule = _sg * math.sqrt(_T / YEAR_S)
print("\nAT THE 04:00:01Z FRAME: ref_prev %.4f, print %.2f, ln(print/ref_prev) = %+.4f; rule s = sigma_b %.3f x sqrt(%.0f s / year) = %.4f (move = %.2f rule s.d.); ladder-implied s (A fit) and the same move in its s.d.: %s" % (
    _r4["prev"][1], PRINT["KXCOPPERD"], math.log(PRINT["KXCOPPERD"] / _r4["prev"][1]), _sg, _T, _srule, math.log(PRINT["KXCOPPERD"] / _r4["prev"][1]) / _srule,
    "; ".join("%s s %.4f (%.2f s.d.)" % (SHORT[sr], _r4[sr]["A"]["s"], math.log(PRINT[sr] / _r4["prev"][1]) / _r4[sr]["A"]["s"]) for sr in SERIES if _r4[sr]["A"].get("fit"))))

# ================================================================ 2. informed bound and the rule
def fair_yes(ref, K, sig, ref_ts, ts, mult=1.0):
    T = max(SETTLE - ref_ts, 1.0)
    s = mult * sig * math.sqrt(T / YEAR_S)
    return pabove(math.log(ref), math.log(K + ROUND), s)


ROWS = []             # every (frame, ladder, rung) record


def next_row(mid, i, side, maxgap=None):
    """next later frame carrying market `mid` with a takeable ask on `side`: (ts, px, size) or None (first later row only: if that row has no ask, None)."""
    for j in range(i + 1, len(FR)):
        m = FR[j]["rows"].get(mid)
        if m is None:
            continue
        px, sz = side_quote(m, side)
        return FR[j]["ts"], px, sz, m
    return None


LAGREF = {}
for k, r in enumerate(REC):
    LAGREF[r["i"]] = REC[k - 1]["prev"] if k > 0 else None
# lagged ref variant: the previous LADDER frame's previous-frame ref (about 30 min older)
for k, r in enumerate(REC):
    if k > 0:
        pp = REC[k - 1]["prev"]
        LAGREF[r["i"]] = pp

for r in REC:
    i = r["i"]
    f = FR[i]
    ts = f["ts"]
    pts_, ref, ref_ts = r["prev"]
    sig = r["sigma_b"]
    lag = LAGREF.get(i)
    sig_lag = sigma_b(lag[2])[0] if lag else None
    for m in sorted(f["rows"].values(), key=lambda m: (m["series"], m["strike"]["floor"])):
        K = m["strike"]["floor"]
        ry = result_yes(m)
        rec = {"ts": ts, "ser": m["series"], "id": m["id"], "K": K, "res": ry, "i": i}
        # informed bound: right side
        rs = "Y" if ry == 1 else "N"
        px, sz = side_quote(m, rs)
        o = order(m, rs, px, sz)
        rec.update(rs=rs, rpx=px, rsz=sz)
        if o:
            q, fee = o
            rec.update(rq=q, rfee=fee, rpnl=q * (1.0 - px) - fee, rcpc=100.0 * ((1.0 - px) - fee / q))
            nx = next_row(m["id"], i, rs)
            if nx:
                nts, npx, nsz, nm_ = nx
                if npx is not None and 0 < npx < 1:
                    nfee = engine_fee(CFG, nm_, npx, q)
                    rec.update(r_nts=nts, r_npx=npx, r_nsz=nsz, r_npnl=q * (1.0 - npx) - nfee, r_ncpc=100.0 * ((1.0 - npx) - nfee / q))
                else:
                    rec.update(r_nts=nts, r_npx=None)
        # rule (several variants)
        for tag, (sg, rf, rfts, thr) in {
            "P": (sig, ref, ref_ts, EDGE_MIN),
            "v75": (sig * 0.75 if sig else None, ref, ref_ts, EDGE_MIN),
            "v125": (sig * 1.25 if sig else None, ref, ref_ts, EDGE_MIN),
            "lag": (sig_lag, lag[1] if lag else None, lag[2] if lag else None, EDGE_MIN),
            "t05": (sig, ref, ref_ts, 0.05),
            "t00": (sig, ref, ref_ts, 0.0),
        }.items():
            if sg is None or rf is None:
                continue
            mult = 1.0
            fy = fair_yes(rf, K, sg, rfts, ts)
            rec["fy_" + tag] = fy
            best = None
            for side in ("Y", "N"):
                px, sz = side_quote(m, side)
                o = order(m, side, px, sz)
                if not o:
                    continue
                q, fee = o
                fair = fy if side == "Y" else 1.0 - fy
                edge = fair - px - fee / q
                if edge > thr and (best is None or edge > best[0]):
                    best = (edge, side, px, sz, q, fee, fair)
            if best:
                edge, side, px, sz, q, fee, fair = best
                w = won(m, side)
                pnl = q * (w - px) - fee
                d = dict(side=side, px=px, size=sz, q=q, fee=fee, fair=fair, edge=edge, won=w, pnl=pnl, cpc=100.0 * (w - px - fee / q))
                nx = next_row(m["id"], i, side)
                if nx:
                    nts, npx, nsz, nm_ = nx
                    d.update(nts=nts, npx=npx, nsz=nsz)
                    if npx is not None and 0 < npx < 1:
                        nfee = engine_fee(CFG, nm_, npx, q)
                        d.update(npnl=q * (w - npx) - nfee, ncpc=100.0 * (w - npx - nfee / q))
                rec["rule_" + tag] = d
        ROWS.append(rec)


def agg(rs, key="rpnl"):
    return sum(x[key] for x in rs)


# ---- 2a informed bound per frame
hdr("2a. HINDSIGHT BOUND: buy the RIGHT side of every rung with a displayed ask (q = min(100, size), size >= 1), net of the engine taker fee, per frame and ladder")
print("pnl$ = sum over rungs of q*(1-px) - order fee; c/ct = size-weighted cents per contract; n = rungs bought; rungs without a takeable right-side ask are not counted.")
print("%-9s | %-30s | %-30s | %-30s | %-9s" % ("frame", "D  n  contracts pnl$  c/ct", "W  n  contracts pnl$  c/ct", "MON n contracts pnl$  c/ct", "all pnl$"))
tot = {s: [0, 0.0, 0.0] for s in SERIES}
for r in REC:
    cells = []
    allp = 0.0
    for s in SERIES:
        rs = [x for x in ROWS if x["i"] == r["i"] and x["ser"] == s and "rpnl" in x]
        q = sum(x["rq"] for x in rs)
        p = agg(rs)
        allp += p
        tot[s][0] += len(rs); tot[s][1] += q; tot[s][2] += p
        cells.append("%3d %9.0f %8.2f %6.2f" % (len(rs), q, p, (100.0 * p / q) if q else float("nan")))
    print("%-9s | %-30s | %-30s | %-30s | %9.2f" % (utc(r["ts"]), cells[0], cells[1], cells[2], allp))
print("SUM over frames (every frame's orders are separate hypothetical orders; the SAME rung is re-bought at each frame): " + "; ".join(
    "%s %d rung-frames, %.0f contracts, $%.2f (%.2f c/ct)" % (SHORT[s], tot[s][0], tot[s][1], tot[s][2], 100.0 * tot[s][2] / tot[s][1]) for s in SERIES))
for lab, sel in (("frames BEFORE onset (<= %s)" % utc(T_ON), lambda x: x["ts"] < T_ON), ("frames from onset to the full frame", lambda x: T_ON <= x["ts"] < T_FULL),
                 ("frames from the full frame to the close", lambda x: x["ts"] >= T_FULL)):
    rs = [x for x in ROWS if "rpnl" in x and sel(x)]
    q = sum(x["rq"] for x in rs)
    print("  %-42s %5d rung-frames, %9.0f contracts, $%10.2f, %.2f c/ct" % (lab, len(rs), q, agg(rs), 100.0 * agg(rs) / q if q else float("nan")))
# first-ask-per-rung portfolio: buy each (ladder, rung) once, at its FIRST recorded takeable right-side ask after the full frame
seen = set()
fp = []
for x in ROWS:
    if "rpnl" in x and x["id"] not in seen and x["ts"] >= T_FULL:
        seen.add(x["id"]); fp.append(x)
q = sum(x["rq"] for x in fp)
print("  one purchase per rung at its first takeable right-side ask at or after the full frame %s: %d rungs, %.0f contracts, $%.2f, %.2f c/ct" % (utc(T_FULL), len(fp), q, agg(fp), 100.0 * agg(fp) / q if q else float("nan")))
seen = set(); fp = []
for x in ROWS:
    if "rpnl" in x and x["id"] not in seen:
        seen.add(x["id"]); fp.append(x)
q = sum(x["rq"] for x in fp)
print("  one purchase per rung at its first takeable right-side ask of the day: %d rungs, %.0f contracts, $%.2f, %.2f c/ct" % (len(fp), q, agg(fp), 100.0 * agg(fp) / q))
# one tick later
for lab, key in (("next recorded row, any gap", None), ("next recorded row within 200 s", 200.0)):
    rs = [x for x in ROWS if "rpnl" in x]
    got = [x for x in rs if x.get("r_npx") is not None and (key is None or x["r_nts"] - x["ts"] <= key)]
    nq = sum(1 for x in rs if x.get("r_nts") is not None and x.get("r_npx") is None and (key is None or x["r_nts"] - x["ts"] <= key))
    if got:
        same = sum(1 for x in got if abs(x["r_npx"] - x["rpx"]) < 1e-9)
        cheap = sum(1 for x in got if x["r_npx"] < x["rpx"] - 1e-9)
        dear = sum(1 for x in got if x["r_npx"] > x["rpx"] + 1e-9)
        q = sum(x["rq"] for x in got)
        print("  hindsight bound at the %s: %d of %d orders have a later row with a quote (%d later row without a quote on that side); price same %d, cheaper %d, dearer %d; "
              "those orders: $%.2f now vs $%.2f later (%.2f vs %.2f c/ct); median gap %.1f min" % (
                  lab, len(got), len(rs), nq, same, cheap, dear, sum(x["rpnl"] for x in got), sum(x["r_npnl"] for x in got),
                  100.0 * sum(x["rpnl"] for x in got) / q, 100.0 * sum(x["r_npnl"] for x in got) / q, median([(x["r_nts"] - x["ts"]) / 60.0 for x in got])))

# ---- 2b the rule
for tag, lab in (("P", "PRIMARY rule: sigma_b x1, ref_prev, edge > 3c"), ("v75", "sigma_b x0.75"), ("v125", "sigma_b x1.25"), ("lag", "ref lagged to the previous LADDER frame's ref_prev (about 30 min older), its own sigma_b"),
                 ("t05", "edge > 5c"), ("t00", "edge > 0c")):
    k = "rule_" + tag
    fires = [x for x in ROWS if k in x]
    hdr("2b. RULE %s" % lab if tag != "P" else "2b. %s" % lab)
    if tag == "P":
        print("%-9s %-8s %-8s %-7s %-9s | %-30s | %-30s | %-30s | %-9s" % ("frame", "ref_prev", "ref_ts", "sig_b", "s(T)", "D  fills contracts pnl$ c/ct", "W  fills contracts pnl$ c/ct", "MON fills contracts pnl$ c/ct", "all pnl$"))
    totp = 0.0
    for r in REC:
        cells = []
        allp = 0.0
        for s in SERIES:
            rs = [x for x in fires if x["i"] == r["i"] and x["ser"] == s]
            q = sum(x[k]["q"] for x in rs)
            p = sum(x[k]["pnl"] for x in rs)
            allp += p
            cells.append("%3d %9.0f %8.2f %6.2f" % (len(rs), q, p, 100.0 * p / q if q else float("nan")))
        totp += allp
        if tag == "P":
            pp = r["prev"]
            sg = r["sigma_b"]
            print("%-9s %-8.4f %-8s %-7s %-9s | %-30s | %-30s | %-30s | %9.2f" % (
                utc(r["ts"]), pp[1], utc(pp[2]), "%.3f" % sg if sg else "n/a", "%.4f" % (sg * math.sqrt(max(SETTLE - pp[2], 1) / YEAR_S)) if sg else "n/a",
                cells[0], cells[1], cells[2], allp))
    q = sum(x[k]["q"] for x in fires)
    nb = len([x for x in fires if x[k]["pnl"] > 0])
    print("TOTAL over frames (rule re-run at every frame): %d fills in %d frames, %.0f contracts, $%.2f (%.2f c/ct), %d winning fills, %d losing fills; ladders: %s" % (
        len(fires), len({x["ts"] for x in fires}), q, sum(x[k]["pnl"] for x in fires), 100.0 * sum(x[k]["pnl"] for x in fires) / q if q else float("nan"),
        nb, len(fires) - nb, "; ".join("%s %d fills $%.2f" % (SHORT[s], len([x for x in fires if x["ser"] == s]), sum(x[k]["pnl"] for x in fires if x["ser"] == s)) for s in SERIES)))
    seen = set(); fp = []
    for x in fires:
        if x["id"] not in seen:
            seen.add(x["id"]); fp.append(x)
    q = sum(x[k]["q"] for x in fp)
    print("FIRST FIRE PER RUNG (one position per rung): %d rungs, %.0f contracts, $%.2f (%.2f c/ct), %d winners, %d losers" % (
        len(fp), q, sum(x[k]["pnl"] for x in fp), 100.0 * sum(x[k]["pnl"] for x in fp) / q if q else float("nan"),
        len([x for x in fp if x[k]["pnl"] > 0]), len([x for x in fp if x[k]["pnl"] <= 0])))
    print("  by side of the fill: " + "; ".join("%s %d fills $%.2f" % (sd, len([x for x in fires if x[k]["side"] == sd]), sum(x[k]["pnl"] for x in fires if x[k]["side"] == sd)) for sd in ("Y", "N")))
    print("  independent bets: %d (every ladder and rung closes at %s on one print; %d ladder-frames and %d fills are one bet seen repeatedly)" % (1 if fires else 0, utc(SETTLE), len({x['ts'] for x in fires}), len(fires)))
    if fires:
        sz = [x[k]["size"] for x in fires]
        print("  displayed size at the fills: min %.2f, median %.2f, max %.2f; fills with size < 10: %d, < 100: %d; orders filled at the 50%% broker fraction would be half" % (min(sz), median(sz), max(sz), sum(1 for v in sz if v < 10), sum(1 for v in sz if v < 100)))
    for lab2, key in (("next recorded row, any gap", None), ("next recorded row within 200 s", 200.0)):
        got = [x for x in fires if x[k].get("npx") is not None and (key is None or x[k]["nts"] - x["ts"] <= key)]
        noq = [x for x in fires if x[k].get("nts") is not None and x[k].get("npx") is None and (key is None or x[k]["nts"] - x["ts"] <= key)]
        nonext = [x for x in fires if x[k].get("nts") is None]
        if got:
            q = sum(x[k]["q"] for x in got)
            print("  one tick later (%s): %d of %d fills have a later row with a quote on that side (%d later row has none; %d have no later row at all); price same %d, cheaper %d, dearer %d; "
                  "those fills $%.2f at the fill vs $%.2f later (%.2f vs %.2f c/ct); median gap %.1f min" % (
                      lab2, len(got), len(fires), len(noq), len(nonext), sum(1 for x in got if abs(x[k]["npx"] - x[k]["px"]) < 1e-9), sum(1 for x in got if x[k]["npx"] < x[k]["px"] - 1e-9),
                      sum(1 for x in got if x[k]["npx"] > x[k]["px"] + 1e-9), sum(x[k]["pnl"] for x in got), sum(x[k]["npnl"] for x in got),
                      100.0 * sum(x[k]["pnl"] for x in got) / q, 100.0 * sum(x[k]["npnl"] for x in got) / q, median([(x[k]["nts"] - x["ts"]) / 60.0 for x in got])))
        else:
            print("  one tick later (%s): no fill has a later row with a quote (%d later row without a quote, %d without a later row)" % (lab2, len(noq), len(nonext)))

PERIODS = [("A pre-jump (00:00Z..02:45Z)", U(0), T_ON), ("B onset..full (02:45Z..03:29Z)", T_ON, T_FULL), ("C 03:29Z..06:00Z", T_FULL, U(6)), ("D 06:00Z..19:00Z", U(6), U(19)), ("E last 3 h 19:00Z..22:00Z", U(19), SETTLE + 1)]
FULLTS = {FR[i]["ts"] for i in LF if FR[i]["full"]}
hdr("2d. BY PERIOD (periods fixed after the per-frame tables were seen: descriptive splits, not tests). 'full' = the 30-minute full frames only (%d frames), 'all' = every ladder frame incl. the two-minute near-close ones" % len(FULLTS))
print("%-30s | %-38s | %-38s | %-38s" % ("period", "PRIMARY RULE all: fills contracts $ c/ct", "PRIMARY RULE full frames", "HINDSIGHT BOUND full frames: rungs contracts $ c/ct"))
for lab, a, b in PERIODS + [("TOTAL 00:00Z..22:00Z", U(0), SETTLE + 1)]:
    fa = [x for x in ROWS if "rule_P" in x and a <= x["ts"] < b]
    ff = [x for x in fa if x["ts"] in FULLTS]
    hb = [x for x in ROWS if "rpnl" in x and a <= x["ts"] < b and x["ts"] in FULLTS]
    def c(fs):
        q = sum(x["rule_P"]["q"] for x in fs)
        pn = sum(x["rule_P"]["pnl"] for x in fs)
        return "%5d %9.0f %9.2f %7.2f" % (len(fs), q, pn, 100.0 * pn / q if q else float("nan"))
    qh = sum(x["rq"] for x in hb)
    print("%-30s | %-38s | %-38s | %5d %9.0f %10.2f %7.2f" % (lab, c(fa), c(ff), len(hb), qh, agg(hb), 100.0 * agg(hb) / qh if qh else float("nan")))
fa = [x for x in ROWS if "rule_P" in x and x["ts"] in FULLTS]
seen = set(); fp = []
for x in fa:
    if x["id"] not in seen:
        seen.add(x["id"]); fp.append(x)
print("primary rule on the full 30-minute frames only: %d fills, $%.2f; first fire per rung: %d rungs, %.0f contracts, $%.2f, winners %d, losers %d" % (
    len(fa), sum(x["rule_P"]["pnl"] for x in fa), len(fp), sum(x["rule_P"]["q"] for x in fp), sum(x["rule_P"]["pnl"] for x in fp), sum(1 for x in fp if x["rule_P"]["pnl"] > 0), sum(1 for x in fp if x["rule_P"]["pnl"] <= 0)))
for lab, sel in (("by ladder", None),):
    print("  first fire per rung by ladder: " + "; ".join("%s %d rungs $%.2f" % (SHORT[sr], sum(1 for x in fp if x["ser"] == sr), sum(x["rule_P"]["pnl"] for x in fp if x["ser"] == sr)) for sr in SERIES))
# the single largest fills (dollar impact) and size distribution of all primary fills
allf = [x for x in ROWS if "rule_P" in x]
szs = sorted(x["rule_P"]["size"] for x in allf)
def pct(v, q):
    return v[min(len(v) - 1, int(q * len(v)))]
print("displayed size at the %d primary fills: p10 %.1f, p25 %.1f, median %.1f, p75 %.1f, p90 %.1f, max %.1f; share of fills with size < 10: %.0f%%; share of the total P&L earned by fills with displayed size >= 100: %.0f%%" % (
    len(allf), pct(szs, 0.1), pct(szs, 0.25), pct(szs, 0.5), pct(szs, 0.75), pct(szs, 0.9), szs[-1], 100.0 * sum(1 for v in szs if v < 10) / len(szs),
    100.0 * sum(x["rule_P"]["pnl"] for x in allf if x["rule_P"]["size"] >= 100) / sum(x["rule_P"]["pnl"] for x in allf)))
print("the 12 largest P&L fills (any sign) of the primary rule:")
for x in sorted(allf, key=lambda x: -abs(x["rule_P"]["pnl"]))[:12]:
    d = x["rule_P"]
    print("  %-4s %s K=%.2f %s ask %.2f size %.1f q %.0f fair %.3f won %d pnl $%.2f" % (SHORT[x["ser"]], utc(x["ts"]), x["K"], d["side"], d["px"], d["size"], d["q"], d["fair"], d["won"], d["pnl"]))
# the rule's fill count on the full frames at 03:29 / 04:00 etc: first post-jump fills
print("primary rule fills by full frame between 02:27Z and 06:30Z (n fills, contracts, $, sizes median):")
for t in sorted(FULLTS):
    if U(2, 20) <= t <= U(6, 30):
        fs = [x for x in ROWS if "rule_P" in x and x["ts"] == t]
        print("  %s  %3d fills %6.0f ct $%8.2f  size median %s" % (utc(t), len(fs), sum(x["rule_P"]["q"] for x in fs), sum(x["rule_P"]["pnl"] for x in fs), "%.1f" % median([x["rule_P"]["size"] for x in fs]) if fs else "n/a"))

_g = [x for x in ROWS if "rule_P" in x and x["rule_P"].get("npx") is not None and x["rule_P"]["nts"] - x["ts"] <= 200.0]
print("PRIMARY RULE fills whose next recorded row of that market is within 200 s: %d, from frame %s to %s, in %d distinct frames; all primary fills: %d in %d frames, of which before 20:00Z: %d" % (
    len(_g), utc(min(x["ts"] for x in _g)), utc(max(x["ts"] for x in _g)), len({x["ts"] for x in _g}), len([x for x in ROWS if "rule_P" in x]), len({x["ts"] for x in ROWS if "rule_P" in x}),
    len([x for x in ROWS if "rule_P" in x and x["ts"] < U(20)])))
_h = [x for x in ROWS if "rpnl" in x and x.get("r_npx") is not None and x["r_nts"] - x["ts"] <= 200.0]
print("HINDSIGHT orders whose next recorded row is within 200 s: %d, from frame %s to %s" % (len(_h), utc(min(x["ts"] for x in _h)), utc(max(x["ts"] for x in _h))))
hdr("2c. EVERY FILL OF THE PRIMARY RULE (rung by rung): ladder, frame, K, side, ask, displayed size, q, fair, edge, outcome, pnl$, c/ct, next-row price (gap)")
fires = [x for x in ROWS if "rule_P" in x]
print("%-4s %-9s %-5s %-4s %-5s %8s %6s %-6s %-6s %-4s %8s %7s | next row: px (gap min, size)" % ("lad", "frame", "K", "side", "ask", "size", "q", "fair", "edge", "won", "pnl$", "c/ct"))
for x in fires:
    d = x["rule_P"]
    nx = "none" if d.get("nts") is None else ("%s (%.1f, %.1f)" % ("%.2f" % d["npx"] if d.get("npx") is not None else "no ask", (d["nts"] - x["ts"]) / 60.0, d["nsz"]))
    print("%-4s %-9s %-5.2f %-4s %-5.2f %8.2f %6.2f %-6.3f %-6.3f %-4d %8.2f %7.2f | %s" % (SHORT[x["ser"]], utc(x["ts"]), x["K"], d["side"], d["px"], d["size"], d["q"], d["fair"], d["edge"], d["won"], d["pnl"], d["cpc"], nx))

# ================================================================ 3/4 cross-ladder comparison
hdr("4. DAILY vs WEEKLY vs MONTHLY: centre differences (bp, S* of each ladder, variant A), and common-strike mid / cross-ladder locks")
print("All three settle on the same print at the same instant (%s); at a common strike the three contracts pay the same. A LOCK = buy YES on one ladder at its ask and NO on another at 1-bid when ask_yes + (1-bid_other) < 1." % utc(SETTLE))
print("%-9s | %-8s %-8s %-8s | %-9s %-9s %-9s | common strikes with 2-sided quotes in >= 2 ladders: n, mean |mid diff| c, max c | locks (pairs net>0 after fees), best net c/ct, size" % ("frame", "S*_D", "S*_W", "S*_MON", "D-W bp", "D-MON bp", "W-MON bp"))
lock_rows = []
MIDD = {}
for r in REC:
    f = FR[r["i"]]
    S = {s: r[s]["A"].get("Sstar") for s in SERIES}
    def dbp(a, b):
        return "%+9.0f" % (1e4 * math.log(S[a] / S[b])) if S[a] and S[b] else "      n/a"
    bystrike = {}
    for m in f["rows"].values():
        bystrike.setdefault(round(m["strike"]["floor"], 2), {})[m["series"]] = m
    diffs = []
    locks = []
    for K, d in bystrike.items():
        ser = [s for s in SERIES if s in d]
        for a in range(len(ser)):
            for b in range(a + 1, len(ser)):
                ma, mb = d[ser[a]], d[ser[b]]
                if mid_of(ma) is not None and mid_of(mb) is not None:
                    diffs.append(abs(mid_of(ma) - mid_of(mb)) * 100.0)
                    pl = [lab for lab, a_, b_ in PERIODS if a_ <= r["ts"] < b_][0]
                    MIDD.setdefault((pl, SHORT[ser[a]] + "-" + SHORT[ser[b]]), []).append(abs(mid_of(ma) - mid_of(mb)) * 100.0)
        for sa in ser:
            for sb_ in ser:
                if sa == sb_:
                    continue
                pa, za = yes_ask(d[sa])
                pn, zn = no_ask(d[sb_])
                if pa is None or pn is None:
                    continue
                q = min(100.0, za, zn)
                if q < 1.0 or pa + pn >= 1.0:
                    continue
                net = q * (1.0 - pa - pn) - engine_fee(CFG, d[sa], pa, q) - engine_fee(CFG, d[sb_], pn, q)
                if net > 0:
                    locks.append((net / q * 100.0, net, q, K, sa, sb_, pa, pn))
                    lock_rows.append((r["ts"], K, sa, sb_, pa, pn, q, net))
    best = max(locks) if locks else None
    print("%-9s | %-8s %-8s %-8s | %s %s %s | n %2d  mean %5.2f  max %5.2f | locks %d%s" % (
        utc(r["ts"]), *("%.4f" % S[s] if S[s] else "n/a" for s in SERIES), dbp("KXCOPPERD", "KXCOPPERW"), dbp("KXCOPPERD", "KXCOPPERMON"), dbp("KXCOPPERW", "KXCOPPERMON"),
        len(diffs), (sum(diffs) / len(diffs)) if diffs else float("nan"), max(diffs) if diffs else float("nan"), len(locks),
        ("  best %.2f c/ct ($%.2f on %.1f ct) K=%.2f YES@%s NO@%s %.2f+%.2f" % (best[0], best[1], best[2], best[3], SHORT[best[4]], SHORT[best[5]], best[6], best[7])) if best else ""))
print("\nabsolute difference of the mids at the same strike, cents, by period and pair (pairs of rungs with both sides quoted on both ladders; all ladder frames; rungs repeat frame after frame):")
for lab, _, _ in PERIODS:
    for pr in ("D-W", "D-MON", "W-MON"):
        v = sorted(MIDD.get((lab, pr), []))
        if v:
            print("  %-30s %-6s n %4d mean %5.2f median %5.2f p90 %5.2f max %5.2f" % (lab, pr, len(v), sum(v) / len(v), median(v), pct(v, 0.9), v[-1]))
print("lock pairs recorded in all frames: %d; total net if every one were taken once per frame: $%.2f (pairs are not independent: same rungs repeat frame after frame)" % (len(lock_rows), sum(x[7] for x in lock_rows)))

# ladder-implied sigma vs realised
hdr("4b. IMPLIED vs REALISED VOL (annualised): ladder-implied sig (variant A, from s and calendar T to the close) vs sigma_b (192 bars up to the ref time) -- frames around the jump")
print("%-9s %-7s | %-7s %-7s %-7s" % ("frame", "sigma_b", "D sig", "W sig", "MON sig"))
for r in REC:
    if U(2, 0) <= r["ts"] <= U(6, 0) or r is REC[-1]:
        print("%-9s %-7s | %s" % (utc(r["ts"]), "%.3f" % r["sigma_b"] if r["sigma_b"] else "n/a", " ".join("%-7s" % ("%.3f" % r[s]["A"]["sig_impl"] if r[s]["A"].get("fit") else "n/a") for s in SERIES)))

# CSV (rung by rung)
with open("research/notes/code/p7_copper_shock_1231_rungs.csv", "w", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["frame_utc", "ladder", "K", "result_yes", "right_side", "right_ask", "right_size", "q", "fee_order_usd", "pnl_order_usd", "pnl_c_per_contract", "next_row_gap_s", "next_row_ask", "next_row_c_per_contract",
                "fair_yes_primary", "rule_side", "rule_ask", "rule_size", "rule_q", "rule_edge", "rule_pnl_usd", "rule_c_per_contract"])
    for x in ROWS:
        d = x.get("rule_P")
        w.writerow([utc(x["ts"]), SHORT[x["ser"]], "%.2f" % x["K"], x["res"], x["rs"], "" if x["rpx"] is None else "%.2f" % x["rpx"], "%.2f" % x["rsz"], "%.2f" % x["rq"] if "rq" in x else "",
                    "%.2f" % x["rfee"] if "rfee" in x else "", "%.4f" % x["rpnl"] if "rpnl" in x else "", "%.3f" % x["rcpc"] if "rcpc" in x else "",
                    "%.0f" % (x["r_nts"] - x["ts"]) if x.get("r_nts") else "", "" if x.get("r_npx") is None else "%.2f" % x["r_npx"], "%.3f" % x["r_ncpc"] if "r_ncpc" in x else "",
                    "%.4f" % x["fy_P"] if "fy_P" in x else "",
                    d["side"] if d else "", "%.2f" % d["px"] if d else "", "%.2f" % d["size"] if d else "", "%.2f" % d["q"] if d else "", "%.4f" % d["edge"] if d else "",
                    "%.4f" % d["pnl"] if d else "", "%.3f" % d["cpc"] if d else ""])

# ================================================================ markdown fragments for the note (numbers copied by machine, not by hand)
MD = []
def md(t=""):
    MD.append(t)

FULLREC = [r for r in REC if r["ts"] in FULLTS]
md("### F1. Ladder centre vs the previous frame's perp ref, every full 30-minute ladder frame (variant A; `*` = usable mids do not bracket 0.5; `x` = failed fit, rmse above 10c of probability)")
md("| frame | ref_prev | D n | D S* | D off bp | D rmse c | W n | W S* | W off bp | W rmse c | MON n | MON S* | MON off bp | MON rmse c |")
md("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in FULLREC:
    cells = []
    for sr in SERIES:
        d = r[sr]["A"]
        if d["fit"] is None:
            cells += [str(d["n"]), "no fit", "", ""]
        else:
            cells += [str(d["n"]), "%.3f" % d["Sstar"], "%+.0f%s%s" % (d["off_bp"], "" if d["br"] else "*", "x" if d["rmse"] > 0.10 else ""), "%.1f" % (100.0 * d["rmse"])]
    md("| %s | %.4f | %s |" % (utc(r["ts"], False), r["prev"][1], " | ".join(cells)))
md()
md("### F2. Time until the fitted ladder centre is within X of the previous frame's perp ref (first frame; and the frame from which every later fitted frame before 19:00Z stays within)")
md("Clocks: onset %s (first frame >= +1%% on %.4f), full %s (first frame >= +15%%). Minutes are from the clock to the ladder frame's ts; 'frames' counts ladder frames from the onset clock up to and including the hit (fitted or not)." % (utc(T_ON, False), ref0[1], utc(T_FULL, False)))
md("| variant | ladder | X | first frame within X | min after onset | frames from onset (incl.) | min after the 03:29 frame | stays within (before 19:00Z) from |")
md("|---|---|---|---|---|---|---|---|")
for tag, tl in (("A", "A all fits"), ("Abr", "A bracketed"), ("B", "B spread<=10c")):
    for sr in SERIES:
        for x in (1.0, 0.3):
            fo = first_within(sr, tag, x, T_ON, "onset")
            ff = first_within(sr, tag, x, T_FULL, "full")
            h = fo["hit"]
            hf = ff["hit"]
            st = fo["stay19"]
            md("| %s | %s | %.1f%% | %s | %s | %s | %s | %s |" % (
                tl, SHORT[sr], x, utc(h[0]["ts"], False) + " (%+.0f bp)" % h[1]["off_bp"] if h else "never",
                "%.0f" % ((h[0]["ts"] - T_ON) / 60.0) if h else "", h[2] if h else "",
                "%.0f" % ((hf[0]["ts"] - T_FULL) / 60.0) if hf else "never", utc(st[0]["ts"], False) + " (%+.0f bp)" % st[1]["off_bp"] if st else "never"))
md()
md("### F3. Hindsight bound per full frame: buy the right side of every rung with a displayed ask (q = min(100, size)), net of the engine fee")
md("| frame | D rungs | D $ | D c/ct | W rungs | W $ | W c/ct | MON rungs | MON $ | MON c/ct | all $ |")
md("|---|---|---|---|---|---|---|---|---|---|---|")
for r in FULLREC:
    cells = []
    allp = 0.0
    for sr in SERIES:
        rs = [x for x in ROWS if x["i"] == r["i"] and x["ser"] == sr and "rpnl" in x]
        q = sum(x["rq"] for x in rs)
        pn = agg(rs)
        allp += pn
        cells += [str(len(rs)), "%.2f" % pn, "%.1f" % (100.0 * pn / q) if q else "n/a"]
    md("| %s | %s | %.2f |" % (utc(r["ts"], False), " | ".join(cells), allp))
md()
md("### F4. Primary rule per full frame (fair = lognormal around the previous frame's ref, sigma_b; buy when fair - ask - fee > 3c)")
md("| frame | ref_prev | sigma_b | s to close | D fills | D $ | W fills | W $ | MON fills | MON $ | all $ | median displayed size at the fills |")
md("|---|---|---|---|---|---|---|---|---|---|---|---|")
for r in FULLREC:
    cells = []
    allp = 0.0
    allsz = []
    for sr in SERIES:
        rs = [x for x in ROWS if x["i"] == r["i"] and x["ser"] == sr and "rule_P" in x]
        pn = sum(x["rule_P"]["pnl"] for x in rs)
        allp += pn
        allsz += [x["rule_P"]["size"] for x in rs]
        cells += [str(len(rs)), "%.2f" % pn]
    pp = r["prev"]
    sg = r["sigma_b"]
    md("| %s | %.4f | %.3f | %.4f | %s | %.2f | %s |" % (utc(r["ts"], False), pp[1], sg, sg * math.sqrt(max(SETTLE - pp[2], 1) / YEAR_S), " | ".join(cells), allp, "%.1f" % median(allsz) if allsz else "n/a"))
md()
md("### F5. Rule variants (every run re-runs the rule at every ladder frame; 'first fire' = one position per rung)")
md("| variant | fills | contracts | $ all frames | c/ct | $ full frames only | first-fire rungs | first-fire $ | Y-side $ | N-side $ | $ at the 03:29 and 04:00 frames |")
md("|---|---|---|---|---|---|---|---|---|---|---|")
for tag, lab in (("P", "PRIMARY sigma_b x1, edge>3c"), ("v75", "sigma_b x0.75"), ("v125", "sigma_b x1.25"), ("lag", "ref 30 min older"), ("t05", "edge>5c"), ("t00", "edge>0c")):
    k = "rule_" + tag
    fs = [x for x in ROWS if k in x]
    q = sum(x[k]["q"] for x in fs)
    pn = sum(x[k]["pnl"] for x in fs)
    ff_ = [x for x in fs if x["ts"] in FULLTS]
    seen = set(); fp = []
    for x in fs:
        if x["id"] not in seen:
            seen.add(x["id"]); fp.append(x)
    t0329 = sum(x[k]["pnl"] for x in fs if abs(x["ts"] - T_FULL) < 1 or abs(x["ts"] - U(4, 0, 1)) < 5)
    md("| %s | %d | %.0f | %.2f | %.2f | %.2f | %d | %.2f | %.2f | %.2f | %.2f |" % (lab, len(fs), q, pn, 100.0 * pn / q, sum(x[k]["pnl"] for x in ff_), len(fp), sum(x[k]["pnl"] for x in fp),
                                                                                  sum(x[k]["pnl"] for x in fs if x[k]["side"] == "Y"), sum(x[k]["pnl"] for x in fs if x[k]["side"] == "N"), t0329))
md()
md("### F6. By period (descriptive splits chosen after the per-frame tables were seen)")
md("| period | rule fills (all frames) | contracts | $ | c/ct | rule $ on full frames only | hindsight bound on full frames: rungs | $ | c/ct |")
md("|---|---|---|---|---|---|---|---|---|")
for lab, a, b in PERIODS + [("TOTAL 00:00Z..22:00Z", U(0), SETTLE + 1)]:
    fa = [x for x in ROWS if "rule_P" in x and a <= x["ts"] < b]
    ff_ = [x for x in fa if x["ts"] in FULLTS]
    hb = [x for x in ROWS if "rpnl" in x and a <= x["ts"] < b and x["ts"] in FULLTS]
    q = sum(x["rule_P"]["q"] for x in fa)
    pn = sum(x["rule_P"]["pnl"] for x in fa)
    qh = sum(x["rq"] for x in hb)
    md("| %s | %d | %.0f | %.2f | %.2f | %.2f | %d | %.2f | %.2f |" % (lab, len(fa), q, pn, 100.0 * pn / q if q else 0.0, sum(x["rule_P"]["pnl"] for x in ff_), len(hb), agg(hb), 100.0 * agg(hb) / qh if qh else 0.0))
md()
md("### F7. One tick later (primary rule; the same order at the market's next recorded row)")
md("| next row | fills with a later quote / all fills | price same / cheaper / dearer | $ at the fill | $ at the later row | c/ct now | c/ct later | median gap min |")
md("|---|---|---|---|---|---|---|---|")
fires = [x for x in ROWS if "rule_P" in x]
for lab, key in (("any later row", None), ("later row within 200 s", 200.0)):
    got = [x for x in fires if x["rule_P"].get("npx") is not None and (key is None or x["rule_P"]["nts"] - x["ts"] <= key)]
    q = sum(x["rule_P"]["q"] for x in got)
    md("| %s | %d / %d | %d / %d / %d | %.2f | %.2f | %.2f | %.2f | %.1f |" % (
        lab, len(got), len(fires), sum(1 for x in got if abs(x["rule_P"]["npx"] - x["rule_P"]["px"]) < 1e-9), sum(1 for x in got if x["rule_P"]["npx"] < x["rule_P"]["px"] - 1e-9),
        sum(1 for x in got if x["rule_P"]["npx"] > x["rule_P"]["px"] + 1e-9), sum(x["rule_P"]["pnl"] for x in got), sum(x["rule_P"]["npnl"] for x in got),
        100.0 * sum(x["rule_P"]["pnl"] for x in got) / q, 100.0 * sum(x["rule_P"]["npnl"] for x in got) / q, median([(x["rule_P"]["nts"] - x["ts"]) / 60.0 for x in got])))
hb_ = [x for x in ROWS if "rpnl" in x]
for lab, key in (("hindsight bound, any later row", None), ("hindsight bound, later row within 200 s", 200.0)):
    got = [x for x in hb_ if x.get("r_npx") is not None and (key is None or x["r_nts"] - x["ts"] <= key)]
    q = sum(x["rq"] for x in got)
    md("| %s | %d / %d | %d / %d / %d | %.2f | %.2f | %.2f | %.2f | %.1f |" % (
        lab, len(got), len(hb_), sum(1 for x in got if abs(x["r_npx"] - x["rpx"]) < 1e-9), sum(1 for x in got if x["r_npx"] < x["rpx"] - 1e-9), sum(1 for x in got if x["r_npx"] > x["rpx"] + 1e-9),
        sum(x["rpnl"] for x in got), sum(x["r_npnl"] for x in got), 100.0 * sum(x["rpnl"] for x in got) / q, 100.0 * sum(x["r_npnl"] for x in got) / q, median([(x["r_nts"] - x["ts"]) / 60.0 for x in got])))
md()
md("### F8. Daily vs weekly vs monthly, every full frame (S* variant A, a failed fit (rmse > 10c) shown as n/a; bp = 1e4 ln ratio; mid diff = |mid_a - mid_b| in cents at the same strike, pairs with both sides quoted)")
md("| frame | S*_D | S*_W | S*_MON | D-W bp | D-MON bp | W-MON bp | strike pairs | mean mid diff c | max mid diff c |")
md("|---|---|---|---|---|---|---|---|---|---|")
for r in FULLREC:
    f = FR[r["i"]]
    S = {sr: (r[sr]["A"].get("Sstar") if r[sr]["A"].get("fit") and r[sr]["A"]["rmse"] <= 0.10 else None) for sr in SERIES}
    bystrike = {}
    for m in f["rows"].values():
        bystrike.setdefault(round(m["strike"]["floor"], 2), {})[m["series"]] = m
    diffs = []
    for K, d in bystrike.items():
        ser = [sr for sr in SERIES if sr in d]
        for a_ in range(len(ser)):
            for b_ in range(a_ + 1, len(ser)):
                if mid_of(d[ser[a_]]) is not None and mid_of(d[ser[b_]]) is not None:
                    diffs.append(abs(mid_of(d[ser[a_]]) - mid_of(d[ser[b_]])) * 100.0)
    dbp2 = lambda a_, b_: "%+.0f" % (1e4 * math.log(S[a_] / S[b_])) if S[a_] and S[b_] else "n/a"
    md("| %s | %s | %s | %s | %s | %s | %s | %d | %s | %s |" % (utc(r["ts"], False), *("%.4f" % S[sr] if S[sr] else "n/a" for sr in SERIES), dbp2("KXCOPPERD", "KXCOPPERW"), dbp2("KXCOPPERD", "KXCOPPERMON"),
                                                           dbp2("KXCOPPERW", "KXCOPPERMON"), len(diffs), "%.2f" % (sum(diffs) / len(diffs)) if diffs else "n/a", "%.1f" % max(diffs) if diffs else "n/a"))
md()
md("### F9. Same-strike mid differences by period (all ladder frames)")
md("| period | pair | n | mean c | median c | p90 c | max c |")
md("|---|---|---|---|---|---|---|")
for lab, _, _ in PERIODS:
    for pr in ("D-W", "D-MON", "W-MON"):
        v = sorted(MIDD.get((lab, pr), []))
        if v:
            md("| %s | %s | %d | %.2f | %.2f | %.2f | %.1f |" % (lab, pr, len(v), sum(v) / len(v), median(v), pct(v, 0.9), v[-1]))
md()
md("Cross-ladder locks (YES on one ladder + NO on another at the same strike costing < $1 before fees, net positive after both fees, size >= 1): %d pairs in %d ladder frames." % (len(lock_rows), len({x[0] for x in lock_rows})))
with open("research/notes/code/p7_copper_shock_1231_tables.md", "w") as fh:
    fh.write("\n".join(MD) + "\n")
print("\nrungs csv: research/notes/code/p7_copper_shock_1231_rungs.csv, %d rows" % len(ROWS))
