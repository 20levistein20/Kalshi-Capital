#!/usr/bin/env python3
"""OVERREACT-834: the year-end head-to-head KXWTIVSBRENT-26DEC31 (WTI vs Brent 2026 return).  Is the WTI side (YES ask 0.09,
bid 0.06 at 2026-12-24T00:33Z) rich against a plain model of the WTI/Brent ratio over the remaining sessions?
Deterministic, stdlib only, no network, no Kalshi tool, writes nothing (stdout).  Run from the repo root:
    python3 -I research/notes/overreact-834-wti-brent-race.py > research/notes/overreact-834-wti-brent-race.out.txt

INPUTS (read only): data/cache/perp_candles.json (hourly candles, 30 days), data/meta/perp_tape.json (2-min tape, last row),
data/snaps/*/*.json.gz (30-min ladder frames; KXWTI and KXBRENTD ladder medians).  HAND-ENTERED CONSTANTS (each with its source,
none from a computation):  the Jan-2-2026 reference prices (Reuters via streetinsider: Jan-2 settle WTI 57.32, Brent 60.75;
shafaq.com / Reuters 0409 GMT Jan-2: WTI 57.76, Brent 61.20) and the quotes read through the Kalshi connector (get_market,
2026-12-24T00:33Z): WTI YES bid 0.06 ask 0.09 (ask size 200, bid size 48.14), Brent YES bid 0.91 (size 219.6) ask 0.95 (size 53).

PRE-REGISTRATION (written before the first scoring run; nothing below was tuned after a result)
  Event.   WTI side wins iff WTI_T/WTI_0 > Brent_T/Brent_0, i.e. R_T = WTI_T/Brent_T > R* = WTI_0/Brent_0 (rules text, connector).
  R*.      nine combinations WTI_0 in {57.32, 57.60, 57.76} x Brent_0 in {60.75, 61.00, 61.20}: the grid min/median/max is reported.
  R_now.   (a) perp mids from the last tape row; (b) ladder-implied: median of the soonest unexpired KXWTI and KXBRENTD ladders in
           the last frame (the Brent ladder sits on the March contract, not the perp's constant-one-month blend: OVERREACT-812).
           Both are carried as separate cells.
  Vol.     sigma_day = sd of daily log-R changes (last open candle of each Mon-Fri session; 21 changes; mean NOT removed =
           zero-drift stance), and an hourly-sum cross-check (sum of squared hourly log-R changes between consecutive hourly
           candles, per session, plus the squared close-to-open gaps, divided by the session count).
  Horizon. D sessions in {4.0, 4.6, 5.2}: 12-24 to the early halt (about 0.6), 12-28, 12-29, 12-30, 12-31.
  Extra.   sd_meas in {0, 1.0%} added in quadrature on log R (index/roll/open-price ambiguity: Pyth vs ICE, constant-1M blend).
  Laws.    normal; Student-t(4) scaled to the same sd; empirical (all overlapping D-session sums of the 21 daily changes,
           D rounded to 4 or 5 sessions: heavy overlap, so only ~5 independent windows: shown, never used for a decision).
  Decision (declared).  Market cost of the WTI side: buy WTI NO at 1 - 0.06 = 0.94 (equivalently sell WTI YES at its bid), fee
           ceil_cent(0.07*C*0.94*0.06) at C = 100 (= $0.37).  Edge per contract = (1 - p_W) - 0.94 - 0.0037.
           ALIVE (as an open one-shot probe) only if the MAX of p_W over the whole grid (R*, R_now, D, sigma, sd_meas, law)
           is <= 0.04 (edge >= +1.6c even in the worst cell).  REJECTED-FAIRLY-PRICED if the grid brackets the 0.06 bid.
           REJECTED-WTI-CHEAP (reverse side) if the MIN of p_W over the grid exceeds 0.09 (the WTI ask).
  Independence.  The settlement is ONE event: whatever the outcome it is one episode and proves nothing about edge; the model's
           calibration is what is scored.
"""
import bisect
import datetime
import glob
import gzip
import json
import math
import statistics

UTC = datetime.timezone.utc
OPENS_W = [57.32, 57.60, 57.76]
OPENS_B = [60.75, 61.00, 61.20]
W_BID, W_ASK, B_BID, B_ASK = 0.06, 0.09, 0.91, 0.95


def ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def t4_sf(x):
    """P(T4 > x) for Student-t with 4 dof (closed form)."""
    t = x
    s = 0.5 + (3.0 * (t / 2.0) / (1 + t * t / 4.0) ** 0.5 / 2.0) * 0 + 0.0
    # exact CDF for nu = 4:  F = 1/2 + 3/8 * (t/sqrt(1+t^2/4)) * (1 - (t^2/(12*(1+t^2/4))))
    u = t / math.sqrt(1.0 + t * t / 4.0)
    F = 0.5 + 0.375 * u * (1.0 - u * u / 12.0)
    return 1.0 - F


def fee(c, p):
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100.0


# ---------------------------------------------------------------- 1. levels
tape = json.load(open("data/meta/perp_tape.json"))
rw, rb = tape["KXWTIFUTURE"][-1], tape["KXBRENTFUTURE"][-1]
ts_last = datetime.datetime.fromtimestamp(rw[0], UTC)
w_mid, b_mid = (rw[1] + rw[2]) / 2 * 100, (rb[1] + rb[2]) / 2 * 100
print("== 1. levels")
print("last tape row %s  WTI perp mid %.3f (ref %.3f)  Brent perp mid %.3f (ref %.3f)" % (
    ts_last.strftime("%Y-%m-%d %H:%MZ"), w_mid, rw[4] * 100, b_mid, rb[4] * 100))
R_perp = w_mid / b_mid
print("perp ratio R = %.5f" % R_perp)


def median_level(rungs):
    """rungs: list of (strike, mid) two-sided.  Strike where mid crosses 0.5 (linear), None if not bracketed."""
    rungs = sorted(rungs)
    for (k1, p1), (k2, p2) in zip(rungs, rungs[1:]):
        if p1 >= 0.5 >= p2 and p1 > p2:
            return k1 + (p1 - 0.5) / (p1 - p2) * (k2 - k1)
    return None


def frame_levels(f):
    d = json.load(gzip.open(f))
    ts = d["ts"]
    out = {}
    for ser in ("KXWTI", "KXBRENTD"):
        ev = {}
        for m in d["markets"]:
            if m["series"] != ser or (m.get("strike") or {}).get("type") != "greater":
                continue
            if m.get("close", 0) <= ts or m.get("yb") is None or m.get("ya") is None or m["ya"] - m["yb"] > 0.10:
                continue
            k = m["strike"]["floor"]
            r = round(k * 100)
            k = (r + 1) / 100.0 if r % 10 == 9 else k          # x.49 / x.99 means "at least x.50 / x+1"
            ev.setdefault((m["close"], m["event"]), []).append((k, (m["yb"] + m["ya"]) / 2))
        for (cl, e), rr in sorted(ev.items()):
            lv = median_level(rr)
            if lv is not None and len(rr) >= 6:
                out[ser] = (lv, e, cl)
                break
    return ts, out


files = sorted(glob.glob("data/snaps/*/*.json.gz"))
rows = []
perp_by_ts = {}
for k in ("KXWTIFUTURE", "KXBRENTFUTURE"):
    perp_by_ts[k] = tape[k]
for f in files[-14:]:                                       # last ~7 hours of frames
    ts, lv = frame_levels(f)
    if "KXWTI" in lv and "KXBRENTD" in lv:
        rows.append((ts, lv["KXWTI"][0], lv["KXBRENTD"][0], lv["KXWTI"][1], lv["KXBRENTD"][1]))
print("\n== 2. ladder medians (soonest unexpired event, >= 6 two-sided rungs), last frames")
for ts, wl, bl, we, be in rows[-6:]:
    print("%s  WTI %.3f (%s)  Brent %.3f (%s)  ratio %.5f" % (
        datetime.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%MZ"), wl, we, bl, be, wl / bl))
if rows:
    R_lad = statistics.median([r[1] / r[2] for r in rows[-4:]])
    print("ladder-implied ratio (median of the last 4 frames) = %.5f" % R_lad)
else:
    R_lad = None
    print("no frame with both ladders")

# ---------------------------------------------------------------- 3. vol of the ratio
cand = json.load(open("data/cache/perp_candles.json"))["candles"]
W = {r[0]: r for r in cand["KXWTIFUTURE"]}
B = {r[0]: r for r in cand["KXBRENTFUTURE"]}
ts_all = sorted(set(W) & set(B))
lr = {t: math.log(W[t][4] / B[t][4]) for t in ts_all}
by_day = {}
for t in ts_all:
    d = datetime.datetime.fromtimestamp(t, UTC)
    if d.weekday() < 5 and d.hour >= 1 or (d.weekday() < 5 and d.hour == 0):
        by_day.setdefault(d.date(), []).append(t)
days = sorted(by_day)
closeR = [lr[max(by_day[d])] for d in days if d.weekday() < 5 and d <= datetime.date(2026, 12, 22)]
dd = [b - a for a, b in zip(closeR, closeR[1:])]
sig_day = math.sqrt(sum(x * x for x in dd) / len(dd))
sd_day = statistics.pstdev(dd)
# hourly-sum cross-check (includes gaps between non-consecutive candles)
tt = [t for t in ts_all if datetime.datetime.fromtimestamp(t, UTC).date() <= datetime.date(2026, 12, 22)]
h = [lr[b] - lr[a] for a, b in zip(tt, tt[1:])]
n_sessions = len(closeR) - 1
sig_hsum = math.sqrt(sum(x * x for x in h) / n_sessions)
print("\n== 3. volatility of ln(WTI/Brent) from the 30 days of hourly candles")
print("sessions %d (Mon-Fri %s .. %s), daily close-to-close changes n = %d" % (
    len(closeR), days[0], days[-2], len(dd)))
print("sigma_day RMS %.4f%%  sd (demeaned) %.4f%%  mean %.4f%%  max|d| %.3f%%" % (
    sig_day * 100, sd_day * 100, statistics.mean(dd) * 100, max(abs(x) for x in dd) * 100))
print("hourly-sum cross-check sigma_day %.4f%% (all consecutive and gapped candle pairs, %d pairs)" % (sig_hsum * 100, len(h)))
sig_last10 = math.sqrt(sum(x * x for x in dd[-10:]) / 10)
print("last-10-session RMS %.4f%%" % (sig_last10 * 100))
print("last 6 daily log-R changes (%%): " + " ".join("%.2f" % (x * 100) for x in dd[-6:]))

# ---------------------------------------------------------------- 3b. POST-HOC diagnostics (added AFTER the first run showed one 10.6% day)
print("\n== 3b. POST-HOC (added after the first scoring run; not part of the declared rule)")
big = [(days_i, x) for days_i, x in enumerate(dd) if abs(x) > 0.05]
for i, x in big:
    d0 = [d for d in days if d.weekday() < 5][i + 1]
    t0 = max(by_day[d0])
    print("  |daily change| > 5%%: session %s %+.2f%%; WTI close %.4f Brent close %.4f (candle label %s); low/high of that Brent candle %.4f/%.4f" % (
        d0, x * 100, W[t0][4], B[t0][4], datetime.datetime.fromtimestamp(t0, UTC).strftime("%m-%d %H:%MZ"), B[t0][3], B[t0][2]))
dd_rob = [x for x in dd if abs(x) <= 0.05]
sig_rob = math.sqrt(sum(x * x for x in dd_rob) / len(dd_rob))
mad = statistics.median([abs(x - statistics.median(dd)) for x in dd]) * 1.4826
print("  RMS excluding |d|>5%% (n = %d of %d): %.4f%%   MAD-based sigma (all %d): %.4f%%" % (len(dd_rob), len(dd), sig_rob * 100, len(dd), mad * 100))
bars = json.load(open("data/meta/perp_bars.json"))
bw = {r[0]: r for r in bars["KXWTIFUTURE"]}
bb = {r[0]: r for r in bars["KXBRENTFUTURE"]}
tb = sorted(t for t in set(bw) & set(bb) if bw[t][4] == 1 and bb[t][4] == 1)
lrb = [math.log(bw[t][2] / bb[t][2]) for t in tb]       # index REF ratio, open bars only (no trade-print artifacts)
hb = [lrb[i + 1] - lrb[i] for i in range(len(tb) - 1) if tb[i + 1] - tb[i] <= 1800 + 1]
nb = len(hb)
span_days = (tb[-1] - tb[0]) / 86400.0
open_bars_per_day = len(tb) / max(1, len({datetime.datetime.fromtimestamp(t, UTC).date() for t in tb}))
sig_ref_bar = math.sqrt(sum(x * x for x in hb) / nb)
sig_ref_day = sig_ref_bar * math.sqrt(open_bars_per_day)
print("  index-REF ratio, 30-min open bars: %d consecutive pairs over %.1f days (%.1f open bars/day): sigma_bar %.4f%%, implied sigma_day %.4f%% (random-walk scaling)" % (
    nb, span_days, open_bars_per_day, sig_ref_bar * 100, sig_ref_day * 100))
SIG_POST = {"rms_ex_flash": sig_rob, "mad_all": mad, "ref_bars": sig_ref_day}

# ---------------------------------------------------------------- 4. fair p_W grid
Rstar_grid = sorted(w0 / b0 for w0 in OPENS_W for b0 in OPENS_B)
print("\n== 4. R* grid (WTI_0/Brent_0): min %.5f  median %.5f  max %.5f" % (Rstar_grid[0], Rstar_grid[4], Rstar_grid[-1]))
cells = []
for rname, R0 in (("perp", R_perp), ("ladder", R_lad)):
    if R0 is None:
        continue
    for Rs in (Rstar_grid[0], Rstar_grid[4], Rstar_grid[-1]):
        need = math.log(Rs / R0)
        for D in (4.0, 4.6, 5.2):
            for sname, sg in (("full", sig_day), ("hsum", sig_hsum), ("last10", sig_last10)):
                for sm in (0.0, 0.01):
                    sd = math.sqrt(sg * sg * D + sm * sm)
                    pn = 1 - ncdf(need / sd)
                    pt = t4_sf(need / sd * 2.0 ** 0.5)       # t4 has variance 2: scale to unit variance
                    cells.append((rname, Rs, D, sname, sm, need, pn, pt))
print("%-7s %-8s %-4s %-7s %-5s %-8s %-8s %-8s" % ("R_now", "R*", "D", "vol", "meas", "need%", "p_norm", "p_t4"))
for c in cells:
    if c[3] == "full" and c[2] == 4.6:
        print("%-7s %.5f  %.1f  %-7s %.2f  %+7.3f  %.4f   %.4f" % (c[0], c[1], c[2], c[3], c[4], c[5] * 100, c[6], c[7]))
allp = [x for c in cells for x in (c[6], c[7])]
print("grid size %d cells x 2 laws: p_W min %.4f  median %.4f  max %.4f" % (len(cells), min(allp), statistics.median(allp), max(allp)))
for rname in ("perp", "ladder"):
    ps = [x for c in cells if c[0] == rname for x in (c[6], c[7])]
    if ps:
        print("  R_now=%s: min %.4f median %.4f max %.4f" % (rname, min(ps), statistics.median(ps), max(ps)))
mid_cells = [c for c in cells if c[3] == "full" and c[2] == 4.6 and abs(c[1] - Rstar_grid[4]) < 1e-12]
for c in mid_cells:
    print("  centre cell R_now=%s meas=%.2f: normal %.4f t4 %.4f" % (c[0], c[4], c[6], c[7]))

# empirical overlapping windows (shown, not used)
for nW in (4, 5):
    sums = [sum(dd[i:i + nW]) for i in range(len(dd) - nW + 1)]
    for rname, R0 in (("perp", R_perp), ("ladder", R_lad)):
        if R0 is None:
            continue
        need = math.log(Rstar_grid[4] / R0)
        k = sum(1 for s in sums if s >= need)
        print("empirical %d-session windows (overlapping, ~%d independent): %d of %d have a rise >= %.3f%% (R_now=%s, R* median); max window %.2f%% min %.2f%%" % (
            nW, len(dd) // nW, k, len(sums), need * 100, rname, max(sums) * 100, min(sums) * 100))

# ---------------------------------------------------------------- 5. edge arithmetic and decision
print("\n== 4b. POST-HOC robust-vol grid (R* 3 values x R_now 2 x D 3 x sd_meas {0,1%%,2%%} x vol {%s} x law 2)" % ", ".join("%s %.3f%%" % (k, v * 100) for k, v in SIG_POST.items()))
pc = []
for rname, R0 in (("perp", R_perp), ("ladder", R_lad)):
    for Rs in (Rstar_grid[0], Rstar_grid[4], Rstar_grid[-1]):
        need = math.log(Rs / R0)
        for D in (4.0, 4.6, 5.2):
            for sname, sg in SIG_POST.items():
                for sm in (0.0, 0.01, 0.02):
                    sd = math.sqrt(sg * sg * D + sm * sm)
                    pc.append((rname, Rs, D, sname, sm, need, 1 - ncdf(need / sd), t4_sf(need / sd * 2.0 ** 0.5)))
pp = [x for c in pc for x in (c[6], c[7])]
print("cells %d: p_W min %.5f  median %.5f  max %.5f" % (len(pc), min(pp), statistics.median(pp), max(pp)))
for sm in (0.0, 0.01, 0.02):
    q = [x for c in pc if c[4] == sm for x in (c[6], c[7])]
    print("  sd_meas %.0f%%: min %.5f median %.5f max %.5f" % (sm * 100, min(q), statistics.median(q), max(q)))
worst = max(pc, key=lambda c: max(c[6], c[7]))
print("  worst cell: R_now=%s R*=%.5f D=%.1f vol=%s meas=%.2f need=%.3f%% p_norm %.4f p_t4 %.4f" % (worst[0], worst[1], worst[2], worst[3], worst[4], worst[5] * 100, worst[6], worst[7]))
print("  edge (buy WTI NO at 0.94, fee 0.40c): at p_W max %.4f -> %+.2fc ; at median %.5f -> %+.2fc" % (
    max(pp), ((1 - max(pp)) - 0.94 - 0.004) * 100, statistics.median(pp), ((1 - statistics.median(pp)) - 0.94 - 0.004) * 100))

print("\n== 5. cost and decision")
f100 = fee(100, 1 - W_BID)
print("buy WTI NO at %.2f, C=100: fee $%.2f (%.2fc per contract); breakeven p_W = %.4f" % (1 - W_BID, f100, f100, 1 - (1 - W_BID) - f100 / 100))
print("buy Brent YES at %.2f, C=100: fee $%.2f; breakeven p_Brent = %.4f (p_W <= %.4f)" % (B_ASK, fee(100, B_ASK), B_ASK + fee(100, B_ASK) / 100, 1 - B_ASK - fee(100, B_ASK) / 100))
pmax, pmin = max(allp), min(allp)
print("edge per contract (buy WTI NO) at the worst-cell p_W %.4f: %+.2fc; at the median p_W %.4f: %+.2fc; at the best-cell %.4f: %+.2fc" % (
    pmax, ((1 - pmax) - 0.94 - f100 / 100) * 100, statistics.median(allp), ((1 - statistics.median(allp)) - 0.94 - f100 / 100) * 100,
    pmin, ((1 - pmin) - 0.94 - f100 / 100) * 100))
print("size available at the touch: WTI NO side = hitting the 0.06 YES bid, size 48.14; Brent YES ask size 53 -> about $50 of risk per side")
if pmax <= 0.04:
    verdict = "ALIVE"
elif pmin > W_ASK:
    verdict = "REJECTED-WTI-CHEAP"
elif pmin <= W_BID <= pmax:
    verdict = "REJECTED-FAIRLY-PRICED (the grid brackets the 0.06 bid)"
else:
    verdict = "INCONCLUSIVE"
print("VERDICT by the declared rule: %s" % verdict)

# ---------------------------------------------------------------- 6. capacity (POST-HOC arithmetic; book levels hand-entered from the connector)
print("\n== 6. capacity at the displayed WTI YES bids (get_market_orderbook 2026-12-24T00:3xZ: 0.06x48.14, 0.05x62.62, 0.04x324.80, 0.03x153.37)")
lv = [(0.06, 48.14), (0.05, 62.62), (0.04, 324.80), (0.03, 153.37)]
for label, p in (("post-hoc median p_W", statistics.median(pp)), ("post-hoc 75th pct p_W", sorted(pp)[int(0.75 * len(pp))]), ("post-hoc max p_W", max(pp))):
    tot = 0.0
    risk = 0.0
    for b, q in lv:
        no = 1 - b
        e = (1 - p) - no - fee(int(q), no) / q
        if e > 0:
            tot += e * q
            risk += no * q
    print("  %-22s p_W %.4f: positive-edge levels only -> expected gain $%.2f on $%.0f of NO bought (all fills assumed, no impact)" % (label, p, tot, risk))
print("  per-contract expected value at each bid for the post-hoc median: " + ", ".join("%.2f: %+.2fc" % (b, ((1 - statistics.median(pp)) - (1 - b) - 0.004) * 100) for b, q in lv))
