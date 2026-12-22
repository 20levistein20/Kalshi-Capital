#!/usr/bin/env python3
"""INVENTORY-712 (researcher, 2026-12-22): weekly SPR-level ladder (KXSPRLVL) priced at a knife-edge of the
persistence forecast, plus the three null checks run in the same census (weekly crude ladder, Hormuz
PEAK vs WEEKLY, monthly crude exports).  Stdlib only, deterministic, no network, no files read except
the committed ledger frames named below.  Run:  python3 -I research/notes/inventory_712_spr_weekly_2026-12-22.py

Every typed number carries its source in the comment next to it.  Nothing is fitted to the outcome.
"""
import gzip, glob, json, math, os, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def fee(c, p):
    """Kalshi taker fee, quadratic series, multiplier 1.0: ceil(0.07*C*P*(1-P)) rounded UP to the cent, dollars."""
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100.0


print("=" * 78)
print("PART 1  KXSPRLVL-26DEC23 (week ending 2026-12-18; EIA WPSR Table 1, SPR row, Current Week)")
print("=" * 78)
# --- inputs ---------------------------------------------------------------------------------
# fedprimerate.com copy of WPSR Table 1, week ending 12/11/26 (WebFetch, stored copy retrieved 2026-12-22 08:13 UTC):
LEVEL = 263.1          # SPR 12/11/26
PREV = 267.1           # SPR 12/4/26  (change -4.0)
FLOW_LAST = -566.0     # Table 1 line 15 "SPR Stock Change" thousand b/d, week ending 12/11
FLOW_PREV = -484.0     # same line, week ending 12/4
# Morningstar/OPIS 2026-11-30: level 270.5, "3 million barrels released last week".
DRAWS = [3.0, 3.4, 4.0]        # 3.0 (OPIS, approximate wording), 270.5-267.1, 267.1-263.1
print("draws (Mbbl/wk, last three):", DRAWS, " flow x7 check: %.2f, %.2f" % (-FLOW_PREV * 7 / 1000, -FLOW_LAST * 7 / 1000))
d_prev = DRAWS[-1]
pers_level = LEVEL - d_prev
print("persistence level for week ending 12/18 = %.1f - %.1f = %.1f ; margin above the 259 rung = %.1f" % (LEVEL, d_prev, pers_level, pers_level - 259))
print("a draw of d gives level %.1f - d; 'above 259' needs level > 259.0 i.e. d <= 4.0 (tenths); d >= 4.1 settles NO." % LEVEL)

# connector get_event_odds KXSPRLVL-26DEC23, fetched 2026-12-22T11:30:51Z (rules: Table 1 SPR row, Current Week column,
# released Wednesday morning; close 2026-12-23T15:29Z; expected expiration 2026-12-30T15:00Z; fee quadratic m 1.0 in
# data/cache/kalshi_series.json, maker fee 0 in the frames' fee field ["k",1.0,0])
Q = {  # rung: (yes_bid, size, yes_ask, size)
    258: (0.92, 200, None, 0), 259: (0.91, 200, None, 0), 260: (None, 0, 0.08, 5), 261: (None, 0, 0.02, 116),
    262: (None, 0, 0.01, 80),
}
print("quotes 11:30:51Z:", Q)
no259_ask = 1 - Q[259][0]
print("NO on T259 = hit the YES bid: pay %.2f (size %d); implied P(level<=259) <= %.2f" % (no259_ask, Q[259][1], no259_ask))

print("\nledger frames (data/snaps), T259 YES bid/ask and vol24 over time:")
tl = []
for f in sorted(glob.glob(os.path.join(ROOT, "data/snaps/2026-12-2*/*.json.gz"))):
    try:
        d = json.load(gzip.open(f))
    except Exception:
        continue
    for m in d["markets"]:
        if m.get("id", "").startswith("K:KXSPRLVL-26DEC23-T259"):
            t = datetime.datetime.fromtimestamp(d["ts"], datetime.timezone.utc).strftime("%m-%d %H:%MZ")
            tl.append((t, m.get("yb"), m.get("ya"), m.get("vol24")))
if tl:
    pick = [x for i, x in enumerate(tl) if i % 8 == 0 or x is tl[-1]]
    for x in pick:
        print("  ", x)
    # the step: first frame whose bid >= 0.8
    step = next((i for i, x in enumerate(tl) if x[1] is not None and x[1] >= 0.8), None)
    if step is not None:
        print("  first frame with bid >= .80:", tl[step], "  previous:", tl[step - 1])
else:
    print("  (no ledger frames found; the committed snapshots were not on disk)")

print("\nFair P(NO on T259 wins) = P(d >= 4.1) with d ~ N(mu, s) on a 0.1 grid (continuity cut at 4.05):")
mus = [3.4, 3.7, 4.0, 4.3, 4.6]
ss = [0.2, 0.3, 0.5, 0.8]
print("      s:" + "".join("%9.1f" % s for s in ss))
for mu in mus:
    print("  mu %.1f:" % mu + "".join("%9.3f" % (1 - phi((4.05 - mu) / s)) for s in ss))
print("\nEdge of buying NO259 at %.2f (taker, C=100 fee $%.2f = %.2fc/ct): fair - cost - fee" % (no259_ask, fee(100, no259_ask), fee(100, no259_ask) * 100 / 100))
fc = fee(100, no259_ask) / 100.0
print("      s:" + "".join("%9.1f" % s for s in ss))
for mu in mus:
    print("  mu %.1f:" % mu + "".join("%+9.3f" % ((1 - phi((4.05 - mu) / s)) - no259_ask - fc) for s in ss))
# break-even: smallest fair that pays
be = no259_ask + fc
def _inv_phi(p):
    lo, hi = -8.0, 8.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


print("break-even fair for NO259 = %.3f" % be)
for mu in (4.0, 3.7, 3.4):
    # fair >= be  <=>  1-phi((4.05-mu)/s) >= be  <=>  (4.05-mu)/s <= z(1-be)
    z = _inv_phi(1 - be)
    if mu >= 4.05:
        print("  mu %.1f: fair >= break-even for any s" % mu)
    else:
        s_need = (4.05 - mu) / z if z > 0 else float("inf")
        print("  mu %.1f: fair >= break-even needs s >= %.2f (z=%.2f)" % (mu, s_need, z))
print("  the market-implied P(level<=259) <= %.2f is the fair of a draw model with s <= %.2f at mu = 4.0" % (no259_ask, 0.05 / _inv_phi(1 - no259_ask)))

print("\nIn-bin probability of the one-Mbbl bin (259,260] (d in [3.1, 4.1)) under the same models vs market >= %.2f:" % (Q[259][0] - Q[260][2]))
print("      s:" + "".join("%9.1f" % s for s in ss))
for mu in mus:
    print("  mu %.1f:" % mu + "".join("%9.3f" % (phi((4.05 - mu) / s) - phi((3.05 - mu) / s)) for s in ss))

print("\nSample size warning: three draws, two first differences (+0.4, +0.6); rms of first difference = %.2f. s is NOT measured." % math.sqrt((0.4 ** 2 + 0.6 ** 2) / 2))
print("Pre-declared weekly rule (see idea file): eligible week if persistence level minus the rung below is <= 0.3; buy NO on that rung at <= 0.20.")
print("Settlement dates (EIA WPSR Wednesdays, ASSUMED, schedule page not opened): 12-23, 12-30, 01-06, 01-13, 01-20 (MLK Monday 01-18 may move it to 01-21), 01-27.")
# power of the 6-week count test
print("\nPower of the 6-set verdict (number of NO wins out of n=6 eligible weeks):")
for p, lab in ((0.09, "market (cost .09)"), (0.25, "model low"), (0.40, "model mid"), (0.55, "model high")):
    p0 = (1 - p) ** 6
    p3 = sum(math.comb(6, k) * p ** k * (1 - p) ** (6 - k) for k in range(3, 7))
    print("  win prob %.2f (%s): P(0 wins)=%.3f  P(>=3 wins)=%.3f" % (p, lab, p0, p3))

print()
print("=" * 78)
print("PART 2  null check: KXEIACRUDEW-26DEC23 vs consensus error")
print("=" * 78)
# connector get_event_odds KXEIACRUDEW-26DEC23 fetched 2026-12-22T11:20:05Z: (rung K: yes_bid, yes_ask)
L = {417: (.92, .93), 418: (.88, .89), 419: (.81, .82), 420: (.71, .73), 421: (.59, .63), 422: (.46, .51), 423: (.38, .40),
     424: (.28, .29), 425: (.19, .21), 426: (.12, .13), 427: (.07, .08), 428: (.03, .04)}
# fxempire.com economic calendar (WebFetch): actual - forecast (million bbl), releases 12-16 .. 11-12 2026
ERR = [-2.074 - 0.9, 2.362 - 1.3, 3.288 - (-0.4), 1.11 - 1.5, 3.38 - (-0.5), 4.657 - (-1.1)]
rms = math.sqrt(sum(e * e for e in ERR) / len(ERR))
print("consensus errors (actual - forecast) n=%d:" % len(ERR), ["%+.2f" % e for e in ERR], " rms %.2f" % rms)
# fit normal to mids by least squares on z = inv_phi(mid)
xs, zs = [], []
for k, (b, a) in sorted(L.items()):
    m = (b + a) / 2
    xs.append(k + 0.0)
    zs.append(_inv_phi(1 - m))   # P(X<=k) = 1-m
n = len(xs)
mx, mz = sum(xs) / n, sum(zs) / n
slope = sum((x - mx) * (z - mz) for x, z in zip(xs, zs)) / sum((x - mx) ** 2 for x in xs)
sd = 1 / slope
mu = mx - mz * sd
print("ladder normal fit (mids): centre %.2f sd %.2f  (last print 422.5, week ending 12/11: fedprimerate copy)" % (mu, sd))
print("ladder sd %.2f vs consensus-error rms %.2f (n=6; 2026 weekly-change sd 5.66 n=50 is CITED from INVENTORY-705, not opened by me)" % (sd, rms))
for s_alt in (rms, 4.5, 5.66):
    # edge of buying YES at 428 (ask .04) and NO at 417 (pay 1-.92=.08), net of fee, centre = ladder centre
    p428 = 1 - phi((428.0 - mu) / s_alt)
    p417 = phi((417.0 - mu) / s_alt)
    e1 = p428 - 0.04 - fee(100, 0.04) / 100
    e2 = p417 - 0.08 - fee(100, 0.08) / 100
    print("  s=%.2f: YES>428 fair %.3f edge %+.3f ; NO>417 fair %.3f edge %+.3f" % (s_alt, p428, e1, p417, e2))

print()
print("=" * 78)
print("PART 3  null check: Hormuz PEAK ladder vs WEEKLY ladder under iid-days (multinomial) model, week 12/21-12/27")
print("=" * 78)
W = {5: (.98, .99), 10: (.95, .96), 12: (.91, .93), 13: (.88, .90), 14: (.81, .83), 15: (.76, .78), 17: (.57, .59),
     18: (.57, .59), 20: (.48, .51), 21: (.44, .46), 23: (.35, .36), 25: (.25, .27), 27: (.18, .20), 30: (.08, .09),
     35: (.02, .03), 40: (.01, .02), 50: (.01, .02)}  # data/snaps/2026-12-22/1105.json.gz, KXHORMUZWEEKLY-26DEC27 yes bid/ask
P = {2: (.98, .99), 4: (.74, .75), 5: (.58, .59), 6: (.42, .43), 7: (.23, .25), 8: (.13, .14), 14: (.01, .02)}  # same frame, KXHORMUZPEAK-26DEC27
ks = sorted(W)
S = {k: sum(W[k]) / 2 for k in ks}


def surv(k):
    if k < ks[0]:
        return 1.0
    if k >= ks[-1]:
        return max(S[ks[-1]] * (1 - (k - ks[-1]) / 30.0), 0.0)
    for a, b in zip(ks, ks[1:]):
        if a <= k <= b:
            return S[a] + (S[b] - S[a]) * (k - a) / (b - a)


pmf = {T: max(surv(T - 1) - surv(T), 0.0) for T in range(0, 81)}
tot = sum(pmf.values())
pmf = {t: p / tot for t, p in pmf.items()}


def p_max_le(T, m, n=7):
    poly = [1.0]
    base = [1 / math.factorial(i) for i in range(m + 1)]
    for _ in range(n):
        new = [0.0] * min(len(poly) + m, T + 1)
        for i, a in enumerate(poly):
            for j, b in enumerate(base):
                if i + j <= T:
                    new[i + j] += a * b
        poly = new
    c = poly[T] if T < len(poly) else 0.0
    return c * math.factorial(T) / n ** T


print("weekly total implied by the WEEKLY ladder: mean %.1f, median %d" % (sum(t * p for t, p in pmf.items()), next(t for t in range(81) if sum(pmf[u] for u in range(t + 1)) >= .5)))
for m in (2, 4, 5, 6, 7, 8, 14):
    mod = sum(pmf[T] * (1 - p_max_le(T, m)) for T in pmf)
    q = P[m]
    print("  P(max day > %d): iid model %.3f   PEAK market mid %.3f (bid %.2f ask %.2f)   market - model %+.3f" % (m, mod, sum(q) / 2, q[0], q[1], sum(q) / 2 - mod))
print("realised weeks (connector get_market results fetched 2026-12-22T11:30Z, finalised):")
print("  Dec 7-13: total in {26,27} (WEEKLY T25 yes, T27 no, per OVERREACT-822 file); peak > 8 (PEAK T8 'yes')   iid P(max>8 | T=26) = %.3f, T=27 %.3f" % (1 - p_max_le(26, 8), 1 - p_max_le(27, 8)))
print("  Nov 30-Dec 6: total in (15,20]; peak > 5 (PEAK-26DEC06-T5 'yes')     iid P(max>5 | T=16..20) = " + ", ".join("%.2f" % (1 - p_max_le(t, 5)) for t in (16, 18, 20)))
print("  Nov 23-29: total <= 15; peak <= 4 (PEAK-26NOV29-T4 'no')              iid P(max<=4 | T=10,12,15) = " + ", ".join("%.2f" % p_max_le(t, 4) for t in (10, 12, 15)))
print("=> realised peaks sit above the iid model (Dec 7-13 in a 5-7% tail), so the PEAK ladder's premium over iid is overdispersion the market already prices; no relative-value claim.")

print()
print("=" * 78)
print("PART 4  null check: KXEIACRUDEXPM (Nov US crude exports, first print 2027-01-29) vs EIA monthly history")
print("=" * 78)
# EIA MCREXUS2 monthly (WebFetch of LeafHandler.ashx?n=pet&s=mcrexus2&f=m, stored copy; release 11/30/2026, next 12/31/2026), kb/d
H = {
    2022: [3354, 3244, 3196, 3505, 3306, 3454, 3680, 3564, 3716, 4002, 4105, 3771],
    2023: [3409, 4113, 4413, 4137, 3846, 3913, 3923, 4406, 4137, 4128, 3929, 4622],
    2024: [3903, 4593, 4333, 3991, 4217, 4160, 4263, 3985, 3796, 3865, 4289, 3752],
    2025: [3968, 4263, 3985, 3835, 3610, 3761, 3499, 3998, 4356, 4401, 3818, 4068],
    2026: [3922, 4345, 4043, 5593, 5728, 4735, 3556, 3992, 4098],
}
seq = [v for y in sorted(H) for v in H[y]]
chg = [b - a for a, b in zip(seq, seq[1:])]
chg_ex = [c for i, c in enumerate(chg) if not (len(seq) - 9 + 2 <= i <= len(seq) - 9 + 5)]  # drop Mar->Apr .. Jun->Jul 2026 shock months
print("months %d; month-to-month change sd %.0f (all), %.0f (ex Apr-Jul 2026 shock)" % (len(seq), math.sqrt(sum(c * c for c in chg) / len(chg)), math.sqrt(sum(c * c for c in chg_ex) / len(chg_ex))))
nov = [H[y][10] for y in (2022, 2023, 2024, 2025)]
print("November values 2022-25:", nov, " mean %.0f ; Sep 2026 = 4098 ; mean of Jul-Sep 2026 = %.0f" % (sum(nov) / 4, sum(H[2026][6:9]) / 3))
sdm = math.sqrt(sum(c * c for c in chg_ex) / len(chg_ex))
for lab, c in (("persistence (Sep 4,098)", 4098), ("mean Jul-Sep 2026", sum(H[2026][6:9]) / 3), ("Nov 2022-25 mean", sum(nov) / 4)):
    print("  %-26s centre %5.0f -> P(Nov > 4,000) = %.2f  (sd %.0f, a month-to-month sd, not measured for a 2-month horizon)" % (lab, c, 1 - phi((4000 - c) / sdm), sdm))
print("The three centres give P(>4,000) from %.2f to %.2f against INVENTORY-705's quote reading .30/.35 (connector 2026-12-22T00:20Z, not re-read): the models disagree with each other, so no transparent model prices it; one settlement (2027-01-29) in any case." % (
    min(1 - phi((4000 - c) / sdm) for c in (4098, sum(H[2026][6:9]) / 3, sum(nov) / 4)),
    max(1 - phi((4000 - c) / sdm) for c in (4098, sum(H[2026][6:9]) / 3, sum(nov) / 4))))
