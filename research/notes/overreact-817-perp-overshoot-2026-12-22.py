#!/usr/bin/env python3
"""OVERREACT-817: does a commodity PERP itself overshoot and mean-revert after a large short-horizon move, net of the
paper broker's cost?  Deterministic, stdlib only, no network, no Kalshi tool, writes nothing (stdout only).
Run from the repo root:  python3 -I research/notes/overreact-817-perp-overshoot-2026-12-22.py > research/notes/overreact-817-perp-overshoot-2026-12-22.out.txt

INPUTS (frozen at ASOF; the in-repo files are the only inputs besides config/fund.json; data/ is read only for two optional
cross-checks and for displayed depth):
  research/notes/overreact-817-tape-merged-2026-12-22.json.gz   built by overreact-817-build-tape-2026-12-22.py from
      every commit of the `data` branch: the union of the rolling-24h meta/perp_tape.json files ([ts,bid,ask,last,ref]
      per 2-minute tick), meta/perp_bars.json (30-min bars [slot,mid,ref,spread,open]) and cache/perp_candles.json
      (hourly candles [label = hour END, o,h,l,c,volume]).
  config/fund.json  (perps.fees, group_shock, idio, funding rules).

PRE-REGISTRATION (declared in this header BEFORE the first scoring run; nothing below was tuned after seeing a result)
  Split.   Hourly candles: estimation half = candle labels < CUT_CANDLES (2026-12-07 00:00Z), held-out = labels >= CUT.
           2-minute tape: estimation = trigger rows < CUT_TAPE (2026-12-21 12:00Z), held-out = rows >= CUT_TAPE.
  Trigger. move over the trailing W minutes (tape W in {10, 30}; candles W = 1 h) with |move| >= k x trailing vol, k in
           {3, 4}.  Tape vol = RMS of the 2-minute mid returns whose both ends are <= t - W (never the trigger's own
           return), last 240 returns within 12 h, need >= 120, scaled by sqrt(W/2 min).  Candle vol = RMS of the previous
           48 consecutive-hour non-flat returns (need >= 24), strictly earlier.
  Fade.    sign = -sign(move); forward horizon F: tape {10, 30, 120} min, candles {1, 2, 4} h.  Tape entry = the trigger
           row's far-side quote (the paper broker fills at the quotes displayed in the tick the bot acts in, so this is the
           paper timing; a one-row-later entry is the latency sensitivity), exit = first valid row >= entry + F at the far
           side; net = gross - 2 x 12 bps fee - funding (engine rule).  Candles: close-to-close, cost =
           24 bps + the perp's median open-row tape spread (a favourable zero-latency fill).
  Cluster. one INDEPENDENT episode = triggers of one risk group (CRUDE, NATGAS, PRECIOUS, INDMET: config/fund.json) chained
           with gaps <= 30 min; the first trigger is the trade (no look-ahead).  Per-perp clusters are also printed.
  Selection rule (declared): in each dataset the (k, W, F) cell with the highest estimation-half net t-stat over group
           clusters (>= 5 clusters) is the CHOSEN cell and is the only one scored on the held-out half as a test; the
           headline cells for the thin-hour / boundary split are fixed in advance: candles k=3 F=2h, tape W=30 k=3 F=30m.
  Decision (declared): the idea stays alive only if the CHOSEN cell's held-out net mean is > 0 with one-sided t >= 1.645 on
           >= 20 independent clusters, AND its estimation half is also net positive.  Otherwise REJECTED.
  Bootstrap seed 817.  Open row (tape) = bar open flag 1 in its 30-min slot AND quoted spread <= 60 bps AND bid, ask, ref.
"""
import bisect
import datetime
import gzip
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UTC = datetime.timezone.utc


def T(y, m, d, hh=0, mm=0):
    return datetime.datetime(y, m, d, hh, mm, tzinfo=UTC).timestamp()


ASOF = T(2026, 12, 22, 6, 20)
CUT_CANDLES = T(2026, 12, 7)
CUT_TAPE = T(2026, 12, 21, 12)
CFG = json.load(open(ROOT / "config" / "fund.json"))["perps"]
FEE_BPS = float(CFG["fees"]["taker_bps"])          # per fill
GRP = {t: s["grp"] for t, s in CFG["tickers"].items()}
SHORT = {"KXWTIFUTURE": "WTI", "KXBRENTFUTURE": "BRENT", "KXRBOBFUTURE": "RBOB", "KXDIESELFUTURE": "DIESEL",
         "KXHHGASFUTURE": "HHGAS", "KXGOLDPERP": "GOLD", "KXSILVERPERP": "SILVER", "KXPLATINUMPERP": "PLAT",
         "KXPALLADIUMPERP": "PALL", "KXCOPPERPERP": "COPPER", "KXALUMINUMPERP": "ALUM"}
PERPS = ["KXWTIFUTURE", "KXBRENTFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE", "KXHHGASFUTURE", "KXGOLDPERP",
         "KXSILVERPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP", "KXCOPPERPERP", "KXALUMINUMPERP"]
SPREAD_OPEN_MAX_BPS = 60.0
BLOCK_DT = 200.0           # seconds: consecutive valid rows further apart than this start a new block
CLUSTER_GAP = 1800.0
K_LIST = (3, 4)
W_LIST = (10, 30)
F_TAPE = (10, 30, 120)
F_CAND = (1, 2, 4)
HEAD_TAPE = (30, 3, 30)    # W, k, F
HEAD_CAND = (3, 2)         # k, F
SEED = 817


def pr(s=""):
    print(s)


def ts_s(t):
    return datetime.datetime.fromtimestamp(t, UTC).strftime("%m-%d %H:%MZ")


def mean(x):
    return sum(x) / len(x) if x else float("nan")


def sd(x):
    n = len(x)
    if n < 2:
        return float("nan")
    m = mean(x)
    return math.sqrt(sum((v - m) ** 2 for v in x) / (n - 1))


def stats(x, B=2000):
    """n, mean, sd, t, 90% bootstrap interval of the mean, MDE at 80% power / 5% two-sided (2.8 sd / sqrt n)."""
    n = len(x)
    nan = float("nan")
    if n == 0:
        return dict(n=0, mean=nan, sd=nan, t=nan, lo=nan, hi=nan, mde=nan)
    m = mean(x)
    s = sd(x) if n > 1 else nan
    t = m / (s / math.sqrt(n)) if n > 1 and s > 0 else nan
    lo = hi = nan
    if n >= 3:
        r = random.Random(SEED)
        ms = sorted(mean([x[r.randrange(n)] for _ in range(n)]) for _ in range(B))
        lo, hi = ms[int(0.05 * B)], ms[int(0.95 * B) - 1]
    return dict(n=n, mean=m, sd=s, t=t, lo=lo, hi=hi, mde=(2.8 * s / math.sqrt(n) if n > 1 else nan))


def fm(v, f="%.2f"):
    return "n/a" if v is None or (isinstance(v, float) and math.isnan(v)) else f % v


# ------------------------------------------------------------------------------------------------- load
MERGED = json.load(gzip.open(ROOT / "research" / "notes" / "overreact-817-tape-merged-2026-12-22.json.gz", "rt"))
TAPE, BARS, CAND = MERGED["tape"], MERGED["bars"], MERGED["candles"]["candles"]
pr("OVERREACT-817 perp overshoot study.  ASOF %s  CUT_CANDLES %s  CUT_TAPE %s  fee %.1f bps/fill  seed %d" % (
    ts_s(ASOF), ts_s(CUT_CANDLES), ts_s(CUT_TAPE), FEE_BPS, SEED))
pr("merged tape: %d commits of the data branch read; candles cache ts %s" % (MERGED["commits_read"], ts_s(MERGED["candles"]["ts"])))
OPEN = {k: {int(r[0]): r[4] for r in v} for k, v in BARS.items()}


# ------------------------------------------------------------------------------------------------- tape -> valid rows
class Row:
    __slots__ = ("ts", "bid", "ask", "mid", "last", "ref", "spr", "blk", "bstart", "bgap")


def build_rows(k):
    first_ts = TAPE[k][0][0]
    prev_ts, blk, out = None, -1, []
    bstart = bgap = 0.0
    for ts, bid, ask, last, ref in TAPE[k]:
        if ts > ASOF:
            continue
        slot = int(ts // 1800) * 1800
        ok = bool(bid and ask and ref and ask > bid and OPEN[k].get(slot, 0) == 1)
        if ok:
            mid = (bid + ask) / 2.0
            spr = (ask - bid) / mid * 1e4
            ok = spr <= SPREAD_OPEN_MAX_BPS
        if not ok:
            continue
        x = Row()
        x.ts, x.bid, x.ask, x.mid, x.last, x.ref, x.spr = ts, bid, ask, mid, last, ref, spr
        if prev_ts is None or ts - prev_ts > BLOCK_DT:
            blk += 1
            bstart = ts
            bgap = (ts - first_ts) if prev_ts is None else (ts - prev_ts)
        x.blk, x.bstart, x.bgap = blk, bstart, bgap
        prev_ts = ts
        out.append(x)
    return out


ROWS = {k: build_rows(k) for k in PERPS}
TL = {k: [x.ts for x in ROWS[k]] for k in PERPS}

pr("")
pr("=== 0. DATA CHECKS ===")
pr("perp | tape rows | open rows | blocks | median spread bps (open) | p90 | open rows whose ref equals the previous row's ref %")
SPR_MED = {}
for k in PERPS:
    R = ROWS[k]
    sp = sorted(x.spr for x in R)
    SPR_MED[k] = sp[len(sp) // 2]
    same = sum(1 for a, b in zip(R, R[1:]) if a.ref == b.ref and b.blk == a.blk)
    pr("%-7s | %4d | %4d | %2d | %5.2f | %5.2f | %4.1f" % (SHORT[k], len(TAPE[k]), len(R), R[-1].blk + 1, SPR_MED[k],
                                                          sp[int(0.9 * len(sp))], 100.0 * same / max(1, len(R) - 1)))
match = tot = 0
for k in PERPS:
    last_in_slot = {}
    for r in TAPE[k]:
        if r[0] <= ASOF:
            last_in_slot[int(r[0] // 1800) * 1800] = r
    for b in BARS[k]:
        r = last_in_slot.get(int(b[0]))
        if r and r[1] and r[2]:
            tot += 1
            match += abs((r[1] + r[2]) / 2.0 - b[1]) < 1e-5
pr("engine bars vs tape: bar mid equals the mid of the last tape row in its 30-min slot in %d of %d bars (the bars are a decimation of the tape: no extra information at 30 min)" % (match, tot))


def mid_at(k, t):
    tl = TL[k]
    i = bisect.bisect_left(tl, t)
    c = [j for j in (i - 1, i) if 0 <= j < len(tl) and abs(tl[j] - t) <= 150]
    return ROWS[k][min(c, key=lambda j: abs(tl[j] - t))].mid if c else None


near_l = near_n = 0
for k in PERPS:
    for c in CAND[k]:
        a, b = mid_at(k, c[0]), mid_at(k, c[0] + 3600)
        if a is None or b is None:
            continue
        if abs(c[4] - a) < abs(c[4] - b):
            near_l += 1
        elif abs(c[4] - a) > abs(c[4] - b):
            near_n += 1
pr("candle label check over all perps: close nearer the tape mid AT the label in %d candles, nearer the mid one hour LATER in %d -> label = hour END %s" % (
    near_l, near_n, "(confirmed)" if near_l > 3 * near_n else "(NOT confirmed: re-read the label convention)"))
lp = ROOT / "data" / "meta" / "perp_tape.json"
if lp.exists():
    live = json.load(open(lp))
    bad = 0
    for k in PERPS:
        m = {r[0]: r for r in TAPE[k]}
        for r in live.get(k, []):
            if r[0] in m and m[r[0]] != r:
                bad += 1
    pr("live data/meta/perp_tape.json vs the merged file: %d mismatching rows among the overlapping timestamps" % bad)
pr("blocks that start after a closure >= 30 min (daily) / >= 20 h (long), per perp: " + ", ".join(
    "%s %d/%d" % (SHORT[k], len({x.blk for x in ROWS[k] if 1800 <= x.bgap < 20 * 3600}), len({x.blk for x in ROWS[k] if x.bgap >= 20 * 3600}))
    for k in PERPS))

# ------------------------------------------------------------------------------------------------- candles
CS = {}
for k in PERPS:
    rows = []
    for c in sorted(CAND[k], key=lambda r: r[0]):
        rows.append(dict(ts=c[0], o=c[1], h=c[2], l=c[3], c=c[4], v=c[5], flat=(c[1] == c[2] == c[3] == c[4])))
    CS[k] = rows
HR = {}
for k in PERPS:
    out = []
    rows = CS[k]
    for i in range(1, len(rows)):
        a, b = rows[i - 1], rows[i]
        if b["ts"] - a["ts"] == 3600 and not a["flat"] and not b["flat"]:
            out.append(dict(ts=b["ts"], r=math.log(b["c"] / a["c"]) * 1e4, i=i))
    HR[k] = out
pr("hourly candle returns (consecutive hours, non-flat): " + ", ".join("%s %d" % (SHORT[k], len(HR[k])) for k in PERPS))
pr("candle span: %s .. %s ; held-out (labels >= CUT) share of returns: %s" % (
    ts_s(min(CS[k][0]["ts"] for k in PERPS)), ts_s(max(CS[k][-1]["ts"] for k in PERPS)),
    ", ".join("%s %.0f%%" % (SHORT[k], 100.0 * sum(1 for x in HR[k] if x["ts"] >= CUT_CANDLES) / len(HR[k])) for k in PERPS)))
THIN = {}
for k in PERPS:
    by = {}
    for c in CS[k]:
        if c["ts"] < CUT_CANDLES and not c["flat"]:
            by.setdefault(int(((c["ts"] - 3600) // 3600) % 24), []).append(c["v"])
    med = {h: sorted(v)[len(v) // 2] for h, v in by.items() if len(v) >= 3}
    srt = sorted(med.values())
    cut = srt[len(srt) // 3] if srt else 0
    THIN[k] = {h for h, m in med.items() if m <= cut}
pr("thin UTC start-hours (bottom third of median candle volume by hour of day, estimation half only): " + "; ".join(
    "%s %s" % (SHORT[k], ",".join(str(h) for h in sorted(THIN[k]))) for k in ("KXWTIFUTURE", "KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXHHGASFUTURE")))


# ------------------------------------------------------------------------------------------------- 1. autocorrelation / variance ratio
def boot_ratio(chunks, f, B=1000):
    n = len(chunks)
    nan = float("nan")
    if n == 0:
        return nan, nan, nan
    m = len(chunks[0])

    def tot(sel):
        return [sum(chunks[i][j] for i in sel) for j in range(m)]
    pt = f(tot(range(n)))
    r = random.Random(SEED)
    vals = []
    for _ in range(B):
        v = f(tot([r.randrange(n) for _ in range(n)]))
        if v == v:
            vals.append(v)
    vals.sort()
    if len(vals) < 20:
        return pt, nan, nan
    return pt, vals[int(0.05 * len(vals))], vals[int(0.95 * len(vals)) - 1]


def rho_f(s):
    sxy, sxx, syy, n = s
    return sxy / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else float("nan")


def vr_f(q):
    def f(s):
        sq, nq, s1, n1 = s
        return (sq / nq) / (q * s1 / n1) if nq > 0 and n1 > 0 and s1 > 0 else float("nan")
    return f


def rho_chunks(blocks, chunk, m):
    """lag-1 pair statistics of NON-overlapping m-step log returns inside chunks of `chunk` steps."""
    out = []
    for lp in blocks:
        for s in range(0, len(lp) - 1, chunk):
            seg = lp[s:s + chunk + 1]
            rs = [seg[j + m] - seg[j] for j in range(0, len(seg) - m, m)]
            if len(rs) >= 2:
                out.append((sum(rs[j] * rs[j + 1] for j in range(len(rs) - 1)), sum(x * x for x in rs[:-1]),
                            sum(x * x for x in rs[1:]), len(rs) - 1))
    return out


def vr_chunks(blocks, chunk, q):
    out = []
    for lp in blocks:
        for s in range(0, len(lp) - 1, chunk):
            seg = lp[s:s + chunk + 1]
            if len(seg) <= q + 1:
                continue
            rq = [seg[j + q] - seg[j] for j in range(len(seg) - q)]
            r1 = [seg[j + 1] - seg[j] for j in range(len(seg) - 1)]
            out.append((sum(x * x for x in rq), len(rq), sum(x * x for x in r1), len(r1)))
    return out


def tape_blocks(k, field):
    out, cur, b = [], [], None
    for x in ROWS[k]:
        v = {"mid": x.mid, "ref": x.ref, "last": x.last}[field]
        if x.blk != b:
            if len(cur) > 1:
                out.append(cur)
            cur, b = [], x.blk
        if v and v > 0:
            cur.append(math.log(v))
    if len(cur) > 1:
        out.append(cur)
    return out


pr("")
pr("=== 1. AUTOCORRELATION AND VARIANCE RATIOS (90% chunk-bootstrap intervals; perps in a group are NOT independent) ===")
pr("1a. 2-minute tape, open rows only.  rho(h) = lag-1 autocorrelation of NON-OVERLAPPING h-minute returns (m = h/2 ticks); n = pairs.")
pr("    VR(q) = var(q-tick return) / (q x var(1-tick return)), overlapping.  Bootstrap unit = chunks of 90 ticks (3 h).  rho < 0 and VR < 1 = reversal.")
pr("    'mid' = book midpoint, 'ref' = the index the perp tracks (no bid/ask), 'last' = last trade (carries the bounce).")
pr("perp   field | rho(2m) [90%] n | rho(10m) [90%] n | rho(30m) [90%] n | VR(5)=10m [90%] | VR(15)=30m [90%]")
RS = {}
for k in PERPS:
    for fld in ("mid", "ref", "last"):
        blocks = tape_blocks(k, fld)
        cells = []
        for m in (1, 5, 15):
            ch = rho_chunks(blocks, 90, m)
            pt, lo, hi = boot_ratio(ch, rho_f)
            n = sum(c[3] for c in ch)
            cells.append("%+.3f [%+.2f,%+.2f] %d" % (pt, lo, hi, n))
            RS[(k, fld, m)] = (pt, lo, hi, n)
        vrs = []
        for q in (5, 15):
            pt, lo, hi = boot_ratio(vr_chunks(blocks, 90, q), vr_f(q))
            vrs.append("%.2f [%.2f,%.2f]" % (pt, lo, hi))
            RS[(k, fld, "vr%d" % q)] = (pt, lo, hi, 0)
        pr("%-7s %-4s | %s | %s | %s | %s | %s" % (SHORT[k], fld, cells[0], cells[1], cells[2], vrs[0], vrs[1]))
pr("")
pr("1b. Bid-ask bounce: Roll implied spread 2 x sqrt(-cov(dLast_t, dLast_t-1)) from the 2-minute last-trade changes (cov < 0) vs the median quoted spread; rho(2m) of mid vs last vs ref.")
for k in PERPS:
    num = den = 0.0
    for b in tape_blocks(k, "last"):
        p = [math.exp(v) for v in b]
        d = [p[j + 1] - p[j] for j in range(len(p) - 1)]
        for j in range(len(d) - 1):
            num += d[j] * d[j + 1]
            den += 1
    c = num / den if den else float("nan")
    midp = mean([x.mid for x in ROWS[k]])
    roll = 2 * math.sqrt(-c) / midp * 1e4 if c < 0 else float("nan")
    pr("%-7s Roll implied %s bps | quoted median %.2f bps | rho(2m) mid %+.3f, last %+.3f, ref %+.3f" % (
        SHORT[k], fm(roll), SPR_MED[k], RS[(k, "mid", 1)][0], RS[(k, "last", 1)][0], RS[(k, "ref", 1)][0]))
pr("")
pr("1c. Overshoot of the perp against its OWN index: basis = (mid - ref)/ref in bps; rho of non-overlapping changes in the basis (negative = basis shocks revert).")
for k in PERPS:
    bl, cur, b = [], [], None
    for x in ROWS[k]:
        if x.blk != b:
            if len(cur) > 2:
                bl.append(cur)
            cur, b = [], x.blk
        cur.append((x.mid - x.ref) / x.ref * 1e4)
    if len(cur) > 2:
        bl.append(cur)
    res = []
    for m in (1, 5):
        sx = sxx = syy = n = 0
        for lp_ in bl:
            ds = [lp_[j + m] - lp_[j] for j in range(0, len(lp_) - m, m)]
            for j in range(len(ds) - 1):
                sx += ds[j] * ds[j + 1]
                sxx += ds[j] ** 2
                syy += ds[j + 1] ** 2
                n += 1
        res.append((sx / math.sqrt(sxx * syy) if sxx > 0 and syy > 0 else float("nan"), n))
    allb = [v for lp_ in bl for v in lp_]
    pr("%-7s basis mean %+8.1f bps sd %6.1f | rho(dBasis, 2m) %+.3f n %d | rho(dBasis, 10m) %+.3f n %d" % (
        SHORT[k], mean(allb), sd(allb), res[0][0], res[0][1], res[1][0], res[1][1]))


def runs_of(k, lo=None, hi=None):
    runs, cur = [], []
    rows = CS[k]
    for i, c in enumerate(rows):
        if c["flat"] or (lo is not None and c["ts"] < lo) or (hi is not None and c["ts"] >= hi):
            if len(cur) > 1:
                runs.append(cur)
            cur = []
            continue
        if cur and c["ts"] - rows[i - 1]["ts"] != 3600:
            if len(cur) > 1:
                runs.append(cur)
            cur = []
        cur.append(math.log(c["c"]))
    if len(cur) > 1:
        runs.append(cur)
    return runs


pr("")
pr("1d. Hourly candles (30 days), consecutive-hour non-flat closes.  Chunks of 24 hours are the bootstrap unit.  Split at CUT_CANDLES.")
pr("perp   | rho(1h) all [90%] n | est half | held-out | VR(2) [90%] | VR(4) [90%] | VR(8) [90%]")
HRHO = {}
for k in PERPS:
    cells = []
    for lo, hi in ((None, None), (None, CUT_CANDLES), (CUT_CANDLES, None)):
        ch = rho_chunks(runs_of(k, lo, hi), 24, 1)
        pt, a, b = boot_ratio(ch, rho_f)
        cells.append((pt, a, b, sum(c[3] for c in ch)))
    vrs = []
    for q in (2, 4, 8):
        pt, a, b = boot_ratio(vr_chunks(runs_of(k), 24, q), vr_f(q))
        vrs.append("%.2f [%.2f,%.2f]" % (pt, a, b))
    HRHO[k] = cells
    pr("%-7s| %+.3f [%+.2f,%+.2f] %d | %+.3f (n %d) | %+.3f (n %d) | %s | %s | %s" % (
        SHORT[k], cells[0][0], cells[0][1], cells[0][2], cells[0][3], cells[1][0], cells[1][3], cells[2][0], cells[2][3], vrs[0], vrs[1], vrs[2]))
pr("hourly rho(1h) < 0 for %d of 11 perps; 90%% interval entirely below zero for %d, entirely above zero for %d (about 0.55 each by chance).  Mean rho(1h) = %+.3f." % (
    sum(1 for k in PERPS if HRHO[k][0][0] < 0), sum(1 for k in PERPS if HRHO[k][0][2] < 0), sum(1 for k in PERPS if HRHO[k][0][1] > 0),
    mean([HRHO[k][0][0] for k in PERPS])))
for m_, nm in ((1, "rho(2m) mid"), (5, "rho(10m) mid"), (15, "rho(30m) mid")):
    v = [RS[(k, "mid", m_)] for k in PERPS]
    pr("tape %s: negative for %d of 11, 90%% interval entirely below zero for %d, entirely above zero for %d; mean %+.3f" % (
        nm, sum(1 for x in v if x[0] < 0), sum(1 for x in v if x[2] < 0), sum(1 for x in v if x[1] > 0), mean([x[0] for x in v])))
vv = [RS[(k, "mid", "vr5")] for k in PERPS]
pr("tape VR(5) mid: below 1 for %d of 11 (interval entirely below 1 for %d, above 1 for %d); VR(15): below 1 for %d (entirely below %d, above %d)" % (
    sum(1 for x in vv if x[0] < 1), sum(1 for x in vv if x[2] < 1), sum(1 for x in vv if x[1] > 1),
    sum(1 for k in PERPS if RS[(k, "mid", "vr15")][0] < 1), sum(1 for k in PERPS if RS[(k, "mid", "vr15")][2] < 1), sum(1 for k in PERPS if RS[(k, "mid", "vr15")][1] > 1)))


# ------------------------------------------------------------------------------------------------- 2. tape event machinery
def est_instants(t0, t1):
    """US-Eastern 00:00 / 08:00 / 16:00 funding instants in (t0, t1]; the sample is all EST (UTC-5): 05:00, 13:00, 21:00Z."""
    out = []
    d = math.floor(t0 / 86400.0) * 86400.0 - 86400.0
    while d <= t1 + 86400.0:
        for h in (5, 13, 21):
            t = d + h * 3600.0
            if t0 < t <= t1:
                out.append(t)
        d += 86400.0
    return out


def funding_rate_row(x):
    prem = (x.mid - x.ref) / x.ref
    if abs(prem) <= float(CFG["funding_deadband"]):
        return 0.0
    cap = float(CFG["funding_cap_frac"])
    return max(-cap, min(cap, prem))


RET = {}
for k in PERPS:
    R = ROWS[k]
    ev_t, ev_r = [], []
    for a, b in zip(R, R[1:]):
        if b.blk == a.blk:
            ev_t.append(b.ts)
            ev_r.append(math.log(b.mid / a.mid))
    cs = [0.0]
    for v in ev_r:
        cs.append(cs[-1] + v * v)
    RET[k] = (ev_t, ev_r, cs)


def tape_events(k, W, kk, F, lat):
    R, tl = ROWS[k], TL[k]
    et, er, cs = RET[k]
    res = []
    for i, x in enumerate(R):
        jt = x.ts - W * 60.0
        j = bisect.bisect_right(tl, jt) - 1
        if j < 0 or R[j].blk != x.blk or jt - R[j].ts > 150.0:
            continue
        e1 = bisect.bisect_right(et, R[j].ts)
        e0 = max(e1 - 240, bisect.bisect_left(et, R[j].ts - 43200.0))
        nwin = e1 - e0
        if nwin < 120:
            continue
        s2 = math.sqrt((cs[e1] - cs[e0]) / nwin)
        sig = s2 * math.sqrt(W / 2.0) * 1e4
        mv = math.log(x.mid / R[j].mid) * 1e4
        if sig <= 0 or abs(mv) < kk * sig:
            continue
        d = -1 if mv > 0 else 1
        ie = i + lat
        if ie >= len(R) or R[ie].blk != x.blk:
            continue
        e = R[ie]
        tx = e.ts + F * 60.0
        ix = bisect.bisect_left(tl, tx)
        if ix >= len(R) or R[ix].ts - tx > 240.0 or R[ix].blk != e.blk:
            res.append(dict(k=k, ts=x.ts, noexit=True))
            continue
        xr = R[ix]
        gross = d * math.log(xr.mid / e.mid) * 1e4
        net_px = ((xr.bid / e.ask - 1.0) if d > 0 else (e.bid / xr.ask - 1.0)) * 1e4
        fund = 0.0
        for inst in est_instants(e.ts, xr.ts):
            q = bisect.bisect_left(tl, inst)
            if q < len(R) and R[q].ts - inst <= 600.0:
                fund += d * funding_rate_row(R[q]) * 1e4
        refmv = math.log(x.ref / R[j].ref) * 1e4
        res.append(dict(k=k, ts=x.ts, d=d, mv=mv, sig=sig, gross=gross, net_nf=net_px - 2 * FEE_BPS, fund=fund,
                        net=net_px - 2 * FEE_BPS - fund, spr=x.spr, conf=(refmv * mv > 0 and abs(refmv) >= 0.5 * abs(mv)),
                        noexit=False, since=x.ts - x.bstart, gap=x.bgap))
    return res


def cluster_first(evs, gap=CLUSTER_GAP):
    out, last_t, cur = [], None, None
    for e in sorted(evs, key=lambda z: z["ts"]):
        if last_t is None or e["ts"] - last_t > gap:
            cur = dict(e)
            cur["size"] = 1
            out.append(cur)
        else:
            cur["size"] += 1
        last_t = e["ts"]
    return out


def clusters(evs, by):
    keyf = (lambda e: e["k"]) if by == "perp" else (lambda e: GRP[e["k"]])
    d = {}
    for e in evs:
        if not e.get("noexit"):
            d.setdefault(keyf(e), []).append(e)
    out = []
    for key in sorted(d):
        out.extend(cluster_first(d[key]))
    return sorted(out, key=lambda z: (z["ts"], z["k"]))


def halves(xs, cut):
    return [x for x in xs if x["ts"] < cut], [x for x in xs if x["ts"] >= cut]


def pick(cells):
    cands = [(c, v["sg"]["net"][0]) for c, v in cells.items() if v["sg"]["net"][0]["n"] >= 5 and v["sg"]["net"][0]["t"] == v["sg"]["net"][0]["t"]]
    return (max(cands, key=lambda z: (z[1]["t"], z[0]))[0] if cands else None), len(cands)


pr("")
pr("=== 2. TAPE EVENT STUDY: FADE A k-SIGMA MOVE (far-side quote at the trigger row = paper timing; 2 x %.0f bps fees; funding by the engine's premium rule) ===" % FEE_BPS)
pr("trig rows = trigger rows with an exit; no-exit = trigger rows whose exit fell outside the open block.  cl = independent group clusters (the trade is the first trigger).")
pr("gross = mid-to-mid fade return (bps); net = far-side quotes - 24 bps - funding.  t = mean / se over clusters.  Estimation = triggers before %s, held-out after." % ts_s(CUT_TAPE))
pr("W k F | trig rows | no-exit | grp cl (est/ho) | mean |move| bps | gross est [t] | net est [t] | gross ho | net ho | mean spread bps | per-perp clusters: n, net mean, t")
TAPE_CELLS = {}
for W in W_LIST:
    for kk in K_LIST:
        for F in F_TAPE:
            evs = []
            for k in PERPS:
                evs.extend(tape_events(k, W, kk, F, 0))
            trig = [e for e in evs if not e.get("noexit")]
            gcl, pcl = clusters(evs, "group"), clusters(evs, "perp")
            ge, gh = halves(gcl, CUT_TAPE)
            sg = {f: (stats([x[f] for x in ge]), stats([x[f] for x in gh])) for f in ("gross", "net")}
            sp = stats([x["net"] for x in pcl])
            TAPE_CELLS[(W, kk, F)] = dict(evs=evs, gcl=gcl, pcl=pcl, sg=sg)
            pr("%d %d %3d | %4d | %3d | %2d (%2d/%2d) | %6.1f | %s [%s] | %s [%s] | %s | %s | %s | %d, %s, %s" % (
                W, kk, F, len(trig), len(evs) - len(trig), len(gcl), len(ge), len(gh), mean([abs(x["mv"]) for x in gcl]),
                fm(sg["gross"][0]["mean"]), fm(sg["gross"][0]["t"]), fm(sg["net"][0]["mean"]), fm(sg["net"][0]["t"]),
                fm(sg["gross"][1]["mean"]), fm(sg["net"][1]["mean"]), fm(mean([x["spr"] for x in gcl]), "%.1f"),
                sp["n"], fm(sp["mean"]), fm(sp["t"])))
chosen_t, ne_t = pick(TAPE_CELLS)
pr("")
pr("TAPE selection rule (highest estimation-half net t over group clusters, >= 5 clusters): chosen cell = %s of %d eligible cells" % (
    "W=%d k=%d F=%d" % chosen_t if chosen_t else "none", ne_t))
if chosen_t:
    se_g, sh_g = TAPE_CELLS[chosen_t]["sg"]["gross"]
    se_n, sh_n = TAPE_CELLS[chosen_t]["sg"]["net"]
    pr("  chosen cell estimation half: gross %s bps (n %d, t %s), net %s bps (90%% boot [%s, %s])" % (
        fm(se_g["mean"]), se_g["n"], fm(se_g["t"]), fm(se_n["mean"]), fm(se_n["lo"]), fm(se_n["hi"])))
    pr("  chosen cell HELD-OUT half: n %d clusters, gross %s bps, net %s bps (t %s, 90%% boot [%s, %s]), sd %s, MDE80 %s bps" % (
        sh_n["n"], fm(sh_g["mean"]), fm(sh_n["mean"]), fm(sh_n["t"]), fm(sh_n["lo"]), fm(sh_n["hi"]), fm(sh_n["sd"]), fm(sh_n["mde"])))
pr("")
pr("2b. All-sample (est + held-out) by cell, group clusters: n, mean gross, mean net, t, sd of net, MDE80 (bps), wall = 24 bps + mean spread, n of clusters needed for MDE80 = wall:")
for c in sorted(TAPE_CELLS):
    cl = TAPE_CELLS[c]["gcl"]
    sn, sgx = stats([x["net"] for x in cl]), stats([x["gross"] for x in cl])
    wall = 2 * FEE_BPS + mean([x["spr"] for x in cl])
    need = (2.8 * sn["sd"] / wall) ** 2 if sn["sd"] == sn["sd"] else float("nan")
    pr("  W=%d k=%d F=%3d: n %2d gross %s net %s [t %s] sd %s MDE80 %s | wall %s -> n for MDE = wall %s" % (
        c[0], c[1], c[2], sn["n"], fm(sgx["mean"]), fm(sn["mean"]), fm(sn["t"]), fm(sn["sd"]), fm(sn["mde"]), fm(wall), fm(need, "%.0f")))
pr("")
pr("2c. LATENCY sensitivity, headline cell W=%d k=%d F=%d, group clusters (lat 0 = enter at the trigger row; lat 1 = one row, about 2 min, later):" % HEAD_TAPE)
for lat in (0, 1):
    evs = []
    for k in PERPS:
        evs.extend(tape_events(k, HEAD_TAPE[0], HEAD_TAPE[1], HEAD_TAPE[2], lat))
    cl = clusters(evs, "group")
    pr("  lat %d: n %d, gross mid-to-mid %s bps [t %s]; after the quoted spread, before fees %s; after fees and funding %s [t %s]" % (
        lat, len(cl), fm(mean([x["gross"] for x in cl])), fm(stats([x["gross"] for x in cl])["t"]),
        fm(mean([x["net_nf"] + 2 * FEE_BPS for x in cl])), fm(mean([x["net"] for x in cl])), fm(stats([x["net"] for x in cl])["t"])))
pr("")
pr("2d. Does the ref (index) CONFIRM the move?  headline cell, perp clusters; confirmed = ref moved the same way by >= 50% of the mid move.")
hc = TAPE_CELLS[HEAD_TAPE]["pcl"]
for nm, sel in (("confirmed by ref", [x for x in hc if x["conf"]]), ("mid-only (ref did not follow)", [x for x in hc if not x["conf"]])):
    s_, n_ = stats([x["gross"] for x in sel]), stats([x["net"] for x in sel])
    pr("  %-30s n %2d gross %s [t %s] net %s [t %s]" % (nm, s_["n"], fm(s_["mean"]), fm(s_["t"]), fm(n_["mean"]), fm(n_["t"])))
pr("")
pr("2e. Funding by the engine's rule (premium of mid over ref beyond the %.2f%% deadband, clamp %.1f%%): median |premium| and share of open rows beyond the deadband:" % (
    100 * float(CFG["funding_deadband"]), 100 * float(CFG["funding_cap_frac"])))
for k in PERPS:
    pm = [abs((x.mid - x.ref) / x.ref) * 1e4 for x in ROWS[k]]
    over = sum(1 for v in pm if v > 100 * float(CFG["funding_deadband"]))
    pr("  %-7s median |premium| %7.1f bps, beyond deadband %5.1f%% of open rows" % (SHORT[k], sorted(pm)[len(pm) // 2], 100.0 * over / len(pm)))


# ------------------------------------------------------------------------------------------------- 3. candle event study
def gap_info(rows, i):
    """(candles since the first candle after a closure, length of that closure in hours) for the nearest closure within 5 candles."""
    for m in range(i, max(0, i - 5) - 1, -1):
        if m > 0 and rows[m]["ts"] - rows[m - 1]["ts"] > 3600:
            return i - m, (rows[m]["ts"] - rows[m - 1]["ts"]) / 3600.0
    return None


def in_eia(k, ts):
    dow = datetime.datetime.fromtimestamp(ts - 1, UTC).weekday()
    hs = int(((ts - 3600) // 3600) % 24)
    return (GRP[k] == "CRUDE" and dow == 2 and hs in (14, 15, 16)) or (GRP[k] == "NATGAS" and dow == 3 and hs in (14, 15, 16))


def candle_events(k, kk, F):
    rows, hr = CS[k], HR[k]
    byts = {c["ts"]: i for i, c in enumerate(rows)}
    rs = [h["r"] for h in hr]
    res = []
    for n, h in enumerate(hr):
        win = rs[max(0, n - 48):n]
        if len(win) < 24:
            continue
        sig = math.sqrt(sum(v * v for v in win) / len(win))
        if sig <= 0 or abs(h["r"]) < kk * sig:
            continue
        ix = byts.get(h["ts"] + F * 3600)
        if ix is None or rows[ix]["flat"]:
            res.append(dict(k=k, ts=h["ts"], noexit=True))
            continue
        d = -1 if h["r"] > 0 else 1
        gross = d * math.log(rows[ix]["c"] / rows[h["i"]]["c"]) * 1e4
        gi = gap_info(rows, h["i"])
        hs = int(((h["ts"] - 3600) // 3600) % 24)
        res.append(dict(k=k, ts=h["ts"], d=d, mv=h["r"], sig=sig, gross=gross, net=gross - 2 * FEE_BPS - SPR_MED[k], spr=SPR_MED[k],
                        noexit=False, thin=(hs in THIN[k]), post_gap=(gi is not None and gi[0] <= 2),
                        post_long=(gi is not None and gi[0] <= 2 and gi[1] >= 24), preclose=(h["ts"] % 86400 == 22 * 3600), eia=in_eia(k, h["ts"])))
    return res


pr("")
pr("=== 3. HOURLY-CANDLE EVENT STUDY (30 days; close-to-close; cost = 24 bps + the perp's median open-row spread; no funding; zero-latency fill = favourable) ===")
pr("Split at %s.  Same statistics as section 2.  For reference OVERREACT-806 test A (k 1.5-3, trailing 24 h sd, all perps, overlapping triggers): k=3 H=2 gross +12.07 bps, t 1.48, n 118." % ts_s(CUT_CANDLES))
pr("k F | trig | no-exit | grp cl (est/ho) | mean |move| bps | gross est [t] | net est [t] | gross ho | net ho [t] | per-perp clusters: n, net mean, t")
CAND_CELLS = {}
for kk in K_LIST:
    for F in F_CAND:
        evs = []
        for k in PERPS:
            evs.extend(candle_events(k, kk, F))
        trig = [e for e in evs if not e.get("noexit")]
        gcl, pcl = clusters(evs, "group"), clusters(evs, "perp")
        ge, gh = halves(gcl, CUT_CANDLES)
        sg = {f: (stats([x[f] for x in ge]), stats([x[f] for x in gh])) for f in ("gross", "net")}
        sp = stats([x["net"] for x in pcl])
        CAND_CELLS[(kk, F)] = dict(evs=evs, gcl=gcl, pcl=pcl, sg=sg)
        pr("%d %d | %4d | %3d | %3d (%3d/%3d) | %6.1f | %s [%s] | %s [%s] | %s | %s [%s] | %d, %s, %s" % (
            kk, F, len(trig), len(evs) - len(trig), len(gcl), len(ge), len(gh), mean([abs(x["mv"]) for x in gcl]),
            fm(sg["gross"][0]["mean"]), fm(sg["gross"][0]["t"]), fm(sg["net"][0]["mean"]), fm(sg["net"][0]["t"]),
            fm(sg["gross"][1]["mean"]), fm(sg["net"][1]["mean"]), fm(sg["net"][1]["t"]), sp["n"], fm(sp["mean"]), fm(sp["t"])))
chosen_c, ne_c = pick(CAND_CELLS)
pr("")
pr("CANDLE selection rule (highest estimation-half net t over group clusters, >= 5 clusters): chosen cell = %s of %d eligible cells" % (
    "k=%d F=%dh" % chosen_c if chosen_c else "none", ne_c))
if chosen_c:
    se_g, sh_g = CAND_CELLS[chosen_c]["sg"]["gross"]
    se_n, sh_n = CAND_CELLS[chosen_c]["sg"]["net"]
    pr("  chosen cell estimation half: gross %s bps (n %d, t %s), net %s bps (90%% boot [%s, %s])" % (
        fm(se_g["mean"]), se_g["n"], fm(se_g["t"]), fm(se_n["mean"]), fm(se_n["lo"]), fm(se_n["hi"])))
    pr("  chosen cell HELD-OUT half: n %d clusters, gross %s bps, net %s bps (t %s, 90%% boot [%s, %s]), sd %s, MDE80 %s bps" % (
        sh_n["n"], fm(sh_g["mean"]), fm(sh_n["mean"]), fm(sh_n["t"]), fm(sh_n["lo"]), fm(sh_n["hi"]), fm(sh_n["sd"]), fm(sh_n["mde"])))
pr("")
pr("3b. All-sample by cell, group clusters: n, gross, net [t], sd, MDE80; fraction of the move retraced vs the break-even fraction (wall / |move|); n needed for MDE80 = wall:")
for c in sorted(CAND_CELLS):
    cl = CAND_CELLS[c]["gcl"]
    sn, sgx = stats([x["net"] for x in cl]), stats([x["gross"] for x in cl])
    wall = 2 * FEE_BPS + mean([x["spr"] for x in cl])
    mvm = mean([abs(x["mv"]) for x in cl])
    need = (2.8 * sn["sd"] / wall) ** 2 if sn["sd"] == sn["sd"] else float("nan")
    pr("  k=%d F=%dh: n %3d gross %s net %s [t %s] sd %s MDE80 %s | |move| %s -> retraced %s%% vs break-even %s%% | n for MDE = wall %s" % (
        c[0], c[1], sn["n"], fm(sgx["mean"]), fm(sn["mean"]), fm(sn["t"]), fm(sn["sd"]), fm(sn["mde"]), fm(mvm, "%.0f"),
        fm(100 * sgx["mean"] / mvm, "%.1f"), fm(100 * wall / mvm, "%.0f"), fm(need, "%.0f")))
pr("")
pr("3c. By perp (k=3, F=2h, per-perp clusters, est + held-out): n, gross mean, net mean, mean |move| bps, wall bps")
for k in PERPS:
    cl = [x for x in CAND_CELLS[(3, 2)]["pcl"] if x["k"] == k]
    pr("  %-7s n %2d gross %s net %s | |move| %s | wall %.1f" % (SHORT[k], len(cl), fm(mean([x["gross"] for x in cl])), fm(mean([x["net"] for x in cl])),
                                                              fm(mean([abs(x["mv"]) for x in cl]), "%.0f"), 2 * FEE_BPS + SPR_MED[k]))

# ------------------------------------------------------------------------------------------------- 3d. robustness diagnostics
pr("")
pr("3d. ROBUSTNESS DIAGNOSTICS (added after the first scoring run to look at outliers; they do not change the declared rule, the chosen cells or the verdict).")
pr("    Per cell, group clusters: median net, share of clusters with gross > 0 (sign test z = (pos - n/2)/(sqrt(n)/2)), 10%-trimmed mean net, mean net without the single largest-|gross| cluster,")
pr("    and DAY clusters (one observation per group per UTC day, mean of that day's clusters): n, mean net, t.")


def diag(label, cl):
    if not cl:
        pr("  %-22s no clusters" % label)
        return
    nets = sorted(x["net"] for x in cl)
    n = len(nets)
    pos = sum(1 for x in cl if x["gross"] > 0)
    tr = nets[int(0.1 * n):n - int(0.1 * n)] or nets
    big = max(cl, key=lambda z: abs(z["gross"]))
    rest = [x["net"] for x in cl if x is not big]
    days = {}
    for x in cl:
        days.setdefault((GRP[x["k"]], int(x["ts"] // 86400)), []).append(x["net"])
    dn = [mean(v) for _, v in sorted(days.items())]
    ds = stats(dn)
    pr("  %-22s n %3d | median net %s | gross>0 in %d (z %+.2f) | trimmed mean net %s | without largest (%s %s gross %+.0f) net %s | day clusters n %d mean %s t %s" % (
        label, n, fm(nets[n // 2]), pos, (pos - n / 2.0) / (math.sqrt(n) / 2.0), fm(mean(tr)), SHORT[big["k"]], ts_s(big["ts"]), big["gross"],
        fm(mean(rest)), ds["n"], fm(ds["mean"]), fm(ds["t"])))


for c in ((3, 1), (3, 2), (3, 4), (4, 2), (4, 4)):
    diag("candles k=%d F=%dh" % c, CAND_CELLS[c]["gcl"])
for c in ((10, 3, 30), (30, 3, 30), (30, 3, 120), (10, 3, 120)):
    diag("tape W=%d k=%d F=%d" % c, TAPE_CELLS[c]["gcl"])
pr("  largest 12 candle triggers by |move| (k=3 F=2h, per-perp clusters): time, perp, move bps, trailing sigma bps, gross fade bps")
for x in sorted(CAND_CELLS[(3, 2)]["pcl"], key=lambda z: -abs(z["mv"]))[:12]:
    pr("    %s %-7s move %+7.0f  sigma %4.0f  gross %+7.0f" % (ts_s(x["ts"]), SHORT[x["k"]], x["mv"], x["sig"], x["gross"]))

# ------------------------------------------------------------------------------------------------- 4. thin hours and boundaries
pr("")
pr("=== 4. WHERE DOES ANY REVERSAL LIVE?  thin hours and session boundaries (headline cells, per-perp clusters, est + held-out) ===")
pr("4a. Hourly candles k=%d F=%dh.  share of ALL return-hours in the class vs the triggers in it; net mean after the full wall per class and for the rest." % HEAD_CAND)
tot_h = sum(len(HR[k]) for k in PERPS)
cl = CAND_CELLS[HEAD_CAND]["pcl"]
gcl_ = CAND_CELLS[HEAD_CAND]["gcl"]
classes = [("thin hour (bottom third by volume)", "thin"), ("2nd/3rd candle after a closure >= 2 h", "post_gap"),
           ("2nd/3rd candle after a closure >= 24 h", "post_long"), ("last hour before the 22:00Z break", "preclose"),
           ("EIA window (Wed crude / Thu gas, 14-17Z)", "eia")]
pr("class | share of return-hours | triggers (perp cl, share) | group cl | gross mean | net mean [t] | net of the rest (n)")
for nm, f in classes:
    inc = [x for x in cl if x[f]]
    out_ = [x for x in cl if not x[f]]
    share = 0
    for k in PERPS:
        rows = CS[k]
        for h in HR[k]:
            hs = int(((h["ts"] - 3600) // 3600) % 24)
            if f == "thin":
                share += hs in THIN[k]
            elif f == "preclose":
                share += h["ts"] % 86400 == 22 * 3600
            elif f in ("post_gap", "post_long"):
                gi = gap_info(rows, h["i"])
                share += gi is not None and gi[0] <= 2 and (gi[1] >= 24 if f == "post_long" else True)
            else:
                share += in_eia(k, h["ts"])
    si, so = stats([x["net"] for x in inc]), stats([x["net"] for x in out_])
    pr("%-42s | %5.1f%% | %3d (%4.1f%% of %d) | %2d | %s | %s [%s] | %s (n %d)" % (
        nm, 100.0 * share / tot_h, len(inc), 100.0 * len(inc) / max(1, len(cl)), len(cl), len([x for x in gcl_ if x[f]]),
        fm(mean([x["gross"] for x in inc])), fm(si["mean"]), fm(si["t"]), fm(so["mean"]), so["n"]))
pr("")
pr("4b. Hourly candles, GAP events: the return across a closure (last close before it to the first close after it); fade it from the first post-gap close, hold 2 h.")
pr("    trigger |gap move| >= k x the 48-hour trailing hourly RMS (k in {3, 4}).  Per group cluster.")
for kk in K_LIST:
    for nm, lo_h in (("closure >= 2 h", 2), ("closure >= 24 h (weekend or holiday)", 24)):
        res = []
        for k in PERPS:
            rows = CS[k]
            for i in range(1, len(rows)):
                gap_h = (rows[i]["ts"] - rows[i - 1]["ts"]) / 3600.0
                if gap_h < max(lo_h, 1.5) or rows[i]["flat"] or rows[i - 1]["flat"]:
                    continue
                prior = [h["r"] for h in HR[k] if h["ts"] <= rows[i - 1]["ts"]][-48:]
                if len(prior) < 24:
                    continue
                sig = math.sqrt(sum(v * v for v in prior) / len(prior))
                g = math.log(rows[i]["c"] / rows[i - 1]["c"]) * 1e4
                if abs(g) < kk * sig:
                    continue
                ix = i + 2
                if ix >= len(rows) or rows[ix]["ts"] - rows[i]["ts"] != 7200 or rows[ix]["flat"]:
                    continue
                d = -1 if g > 0 else 1
                gr = d * math.log(rows[ix]["c"] / rows[i]["c"]) * 1e4
                res.append(dict(k=k, ts=rows[i]["ts"], gross=gr, net=gr - 2 * FEE_BPS - SPR_MED[k], mv=g))
        gc = clusters(res, "group")
        s_, n_ = stats([x["gross"] for x in gc]), stats([x["net"] for x in gc])
        pr("  k=%d %-37s: %2d events, %2d group clusters, mean |gap| %s bps, +2h fade gross %s [t %s], net %s [t %s]" % (
            kk, nm, len(res), len(gc), fm(mean([abs(x["mv"]) for x in gc]), "%.0f"), fm(s_["mean"]), fm(s_["t"]), fm(n_["mean"]), fm(n_["t"])))
pr("")
pr("4c. 2-minute tape, headline cell W=%d k=%d F=%d, per-perp clusters.  thin = UTC hour in the estimation-half thin set; reopen = within 60 min of the first valid row after a closure >= 30 min;" % HEAD_TAPE)
pr("    long reopen = within 3 h of a reopen after >= 20 h; pre-close = 21:00-22:00Z.")
hc = TAPE_CELLS[HEAD_TAPE]["pcl"]
for nm, fn in (("thin hour", lambda x: int((x["ts"] % 86400) // 3600) in THIN[x["k"]]),
               ("reopen within 60 min (closure >= 30 min)", lambda x: x["since"] <= 3600 and x["gap"] >= 1800),
               ("long reopen within 3 h (closure >= 20 h)", lambda x: x["since"] <= 3 * 3600 and x["gap"] >= 20 * 3600),
               ("21:00-22:00Z pre-close", lambda x: 21 * 3600 <= x["ts"] % 86400 < 22 * 3600)):
    a = [x for x in hc if fn(x)]
    b = [x for x in hc if not fn(x)]
    sa, sb = stats([x["net"] for x in a]), stats([x["net"] for x in b])
    pr("  %-44s: n %2d, gross %s, net %s [t %s] | rest n %2d net %s" % (nm, len(a), fm(mean([x["gross"] for x in a])), fm(sa["mean"]), fm(sa["t"]), len(b), fm(sb["mean"])))
pr("  (the tape holds no Wednesday, so the EIA window is scored on the candles only, section 4a)")

# ------------------------------------------------------------------------------------------------- 5. rate, capacity, sizing
pr("")
pr("=== 5. HOW MANY INDEPENDENT OBSERVATIONS CAN THE LEDGER GIVE, AND WHAT COULD IT TRADE ===")
days = 0
dd = datetime.date(2026, 12, 23)
hol = {datetime.date(2026, 12, 25), datetime.date(2027, 1, 1), datetime.date(2027, 1, 18)}
while dd <= datetime.date(2027, 1, 21):
    if dd.weekday() < 5 and dd not in hol:
        days += 1
    dd += datetime.timedelta(days=1)
sample_days = len({int(h["ts"] // 86400) for k in PERPS for h in HR[k] if datetime.datetime.fromtimestamp(h["ts"] - 1, UTC).weekday() < 5})
pr("weekdays 2026-12-23 .. 2027-01-21 excluding 12-25, 01-01, 01-18: %d trading days; weekdays in the candle sample: %d" % (days, sample_days))
for kk in K_LIST:
    cl_ = CAND_CELLS[(kk, 2)]["gcl"]
    rate = len(cl_) / sample_days
    ex = rate * days
    pr("candles k=%d F=2h: %d group clusters in %d weekdays = %.2f per weekday -> expected by 2027-01-21: %.1f (90%% Poisson range %d-%d)" % (
        kk, len(cl_), sample_days, rate, ex, max(0, int(ex - 1.645 * math.sqrt(ex))), int(ex + 1.645 * math.sqrt(ex)) + 1))
tape_days = (max(ROWS[k][-1].ts for k in PERPS) - T(2026, 12, 20, 23)) / 86400.0
for c in sorted(TAPE_CELLS):
    if c[2] == 30:
        n_ = len(TAPE_CELLS[c]["gcl"])
        pr("tape W=%d k=%d F=30: %d group clusters in about %.1f days of open-market tape = %.1f per day -> by 2027-01-21 about %.0f" % (
            c[0], c[1], n_, tape_days, n_ / tape_days, n_ / tape_days * days))
pr("")
pr("5b. Stress sizing for a P8 desk (capital $100,000): per-market limit = 0.5% x capital / idio shock; per-subject (group) limit = 1.5% x capital / (group + idio) shock (the 0.30 x room term is >= $1,500 only in Green);")
pr("    perps are cash-collateralised at 1x and a bot slot is $2,500-$30,000, so a $10,000 slot caps the notional.  Round-trip cost at the binding size uses the median open-row spread.")
for k in PERPS:
    g, i = float(CFG["group_shock"][GRP[k]]), float(CFG["tickers"][k]["idio"])
    mk, sj = 500.0 / i, 1500.0 / (g + i)
    bind = min(mk, sj, 10000.0)
    pr("  %-7s %-8s group %2.0f%% idio %2.0f%%: market limit $%6.0f, subject limit $%6.0f, binding $%6.0f ; round-trip cost at that size $%.2f (%.1f bps)" % (
        SHORT[k], GRP[k], 100 * g, 100 * i, mk, sj, bind, bind * (2 * FEE_BPS + SPR_MED[k]) / 1e4, 2 * FEE_BPS + SPR_MED[k]))
sdir = ROOT / "data" / "snaps"
snaps = sorted(sdir.glob("*/*.json.gz")) if sdir.exists() else []
if snaps:
    sz = {k: [] for k in PERPS}
    nfr = 0
    for f in snaps:
        try:
            d = json.load(gzip.open(f, "rt"))
        except Exception:
            continue
        if d.get("ts", 0) > ASOF:
            continue
        nfr += 1
        for pid, q in (d.get("perps") or {}).items():
            k = pid[2:]
            if k in sz and q.get("open") and q.get("bid") and q.get("ask") and q.get("bs") and q.get("as"):
                sz[k].append(min(q["bs"] * q["bid"], q["as"] * q["ask"]))
    pr("5c. Displayed top-of-book notional ($, min of the two sides, contracts x price) over %d recorded frames while open: median / p10" % nfr)
    for k in PERPS:
        v = sorted(sz[k])
        if v:
            pr("  %-7s median $%8.0f  p10 $%8.0f (n %d)" % (SHORT[k], v[len(v) // 2], v[len(v) // 10], len(v)))
pr("")
pr("=== 6. VERDICT AGAINST THE PRE-DECLARED RULE ===")
for nm, ch, cells in (("tape", chosen_t, TAPE_CELLS), ("candles", chosen_c, CAND_CELLS)):
    if ch is None:
        pr("%s: no eligible cell (fewer than 5 estimation clusters everywhere)" % nm)
        continue
    se_n, sh_n = cells[ch]["sg"]["net"]
    ok = sh_n["n"] >= 20 and sh_n["mean"] > 0 and sh_n["t"] >= 1.645 and se_n["mean"] > 0
    pr("%s: chosen %s | estimation net %s bps (n %d) | held-out net %s bps (n %d, t %s) | rule passes: %s" % (
        nm, ch, fm(se_n["mean"]), se_n["n"], fm(sh_n["mean"]), sh_n["n"], fm(sh_n["t"]), "YES" if ok else "NO"))
allc = list(TAPE_CELLS.values()) + list(CAND_CELLS.values())
pr("best estimation-half group-cluster mean over the %d cells with >= 5 clusters: gross %s bps, net %s bps (a maximum over noisy cells, not an estimate)" % (
    sum(1 for c in allc if c["sg"]["gross"][0]["n"] >= 5),
    fm(max([c["sg"]["gross"][0]["mean"] for c in allc if c["sg"]["gross"][0]["n"] >= 5] or [float("nan")])),
    fm(max([c["sg"]["net"][0]["mean"] for c in allc if c["sg"]["net"][0]["n"] >= 5] or [float("nan")]))))
