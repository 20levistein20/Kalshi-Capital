"""PASSTHROUGH-405 scored on the new days (research, read-only; engine.panel + data/cache/perp_candles.json).
Run from the repo root:  python3 -I research/notes/code/passthrough_405_score_2026-12-31.py > research/notes/code/passthrough_405_score_2026-12-31.out.txt

Scores the idea's own pre-declared kill condition EXACTLY as written (2026-12-22 file, section "Kill condition"):
  x = settled bracket midpoint of KXAAAGASD-26DEC28; S beats L iff x > 3.393; S supported iff x >= 3.405;
  S falsified iff x <= 3.380; rockets r = ((x - p22)/6)/1.11c, defined only if x - p22 >= 0; continuation on Mondays
  Jan 4, 11, 18 (excluded ex ante if |S - L| < 1c or RBOB moved < 5c over its 6-day lag window); S dropped if it beats L
  in fewer than 3 of the scorable Mondays (Dec 28 included) or its MAE is not below L's.
Rule definitions are copied from research/notes/passthrough-405-slew-2026-12-22.py (section 5): target T(d) = RBOB22(d-6)
+ margin, slew: a = min(a + 0.0115, T) if T > a else max(a - 0.0115, T); exponential E: a += k (T - a), k_up .05 k_dn .022.
No venue call, no account tool, nothing written outside this file's own output. Hold-out months are hidden by the default readers.
"""
import bisect
import datetime as dt
import json
import math
import sys
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
UTC = dt.timezone.utc
N = NormalDist()


def probit(p):
    return N.inv_cdf(min(max(p, 1e-4), 1 - 1e-4))


def ts_of(y, m, d, h=0, mi=0):
    return dt.datetime(y, m, d, h, mi, tzinfo=UTC).timestamp()


def D(ts):
    return dt.datetime.fromtimestamp(ts, UTC)


# ---------------------------------------------------------------- data
pr = panel.prints(DATA)
AAA = {}
for k, v in pr.items():
    if v.get("series") != "KXAAAGASD" or v.get("v") is None:
        continue
    tag = k.split("-")[1]                        # 26DEC28 -> 2026-12-28
    day = dt.date(2000 + int(tag[:2]), {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8,
                                        "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}[tag[2:5]], int(tag[5:]))
    AAA[day] = (v["v"], v.get("src", "settle_values"))
DAYS = sorted(d for d in AAA if dt.date(2026, 12, 10) <= d <= dt.date(2026, 12, 31))
cache = json.load(open(DATA / "cache" / "perp_candles.json"))
rb = [(c[0], c[4]) for c in cache["candles"]["KXRBOBFUTURE"]]
rb_all = panel.perp_candles(DATA)["KXRBOBFUTURE"]
RB_TS = [t for t, _ in rb]
LAST_CANDLE = rb[-1][0]


def rbob_at(ts, cap=None):
    """last hourly close at or before ts (candle ts = period END); cap = the latest instant the reader may know."""
    if cap is not None:
        ts = min(ts, cap)
    i = bisect.bisect_right(RB_TS, ts) - 1
    return rb[i][1] if i >= 0 else None


def r22(day, cap=None):
    return rbob_at(ts_of(day.year, day.month, day.day, 22), cap)


def c100(x):
    return f"{100 * x:+.2f}c"


print("## 0. Inputs")
print(f"  AAA prints: panel.prints series KXAAAGASD (Kalshi expiration_value, 4 dp), {len(DAYS)} days "
      f"{DAYS[0]} to {DAYS[-1]}; source tags: {sorted({AAA[d][1] for d in DAYS})}")
print(f"  RBOB perp candles: cache {len(rb)} rows {D(rb[0][0])} -> {D(LAST_CANDLE)}; "
      f"panel.perp_candles (archive+cache) {len(rb_all)} rows, identical ts/close: "
      f"{[(a[0], a[4]) for a in rb_all] == rb}")
gaps = []
for d in DAYS:
    t1 = ts_of(d.year, d.month, d.day, 22)
    n = sum(1 for t, _ in rb if t1 - 86400 < t <= t1)
    if n < 20:
        gaps.append((str(d), n))
print(f"  days with fewer than 20 hourly RBOB candles in the 24 h to 22Z (weekend / holiday / last partial day): {gaps}")

print("\n## 1. AAA print path (KXAAAGASD settlement print, dollars) and RBOB 22Z close, lag-6 RBOB, margin")
print("  date        print    chg(c)   RBOB22   RBOB22(d-6)  margin(print-RBOB22(d-6))")
chg = {}
for a, b in zip(DAYS, DAYS[1:]):
    chg[b] = 100 * (AAA[b][0] - AAA[a][0])
for d in DAYS:
    lag6 = r22(d - dt.timedelta(days=6))
    mg = AAA[d][0] - lag6 if lag6 is not None and d - dt.timedelta(days=6) >= dt.date(2026, 12, 10) else None
    print(f"  {d}  {AAA[d][0]:.4f}  {chg.get(d, float('nan')):+6.2f}   {r22(d):.4f}   "
          f"{lag6 if lag6 is None else format(lag6, '.4f')}       "
          f"{'' if mg is None else format(mg, '.4f')}")
new = [d for d in DAYS if d >= dt.date(2026, 12, 22)]
ups = [d for d in new if chg[d] > 0]
print(f"  new days 12-22..12-31 (n={len(new)}): print {AAA[dt.date(2026,12,21)][0]:.4f} -> {AAA[new[-1]][0]:.4f}, "
      f"net {100*(AAA[new[-1]][0]-AAA[dt.date(2026,12,21)][0]):+.2f}c, up-days {[str(d)[5:] for d in ups]} "
      f"(+{sum(chg[d] for d in ups):.2f}c), down-days {sum(chg[d] < 0 for d in new)}, peak {max(AAA[d][0] for d in new):.4f} "
      f"on {max(new, key=lambda d: AAA[d][0])}")
reg = [d for d in DAYS if dt.date(2026, 12, 17) <= d <= dt.date(2026, 12, 21)]
print(f"  registration-window check: 12-21 print {AAA[dt.date(2026,12,21)][0]:.4f} (the idea started its paths from 3.3424, "
      f"which is the 12-20 print {AAA[dt.date(2026,12,20)][0]:.4f}; the idea's 12-21 +0.01c was a bracket-mid artefact, "
      f"exact change {chg[dt.date(2026,12,21)]:+.2f}c); 12-17 -> 12-18 exact change {chg[dt.date(2026,12,18)]:+.2f}c "
      f"(the idea had -1.00c)")
print(f"  RBOB22 moves after 12-21 (c): " + ", ".join(
    f"{d.strftime('%m-%d')} {100*(r22(d)-r22(d-dt.timedelta(days=1))):+.1f}" for d in new))
print(f"  RBOB22 12-21 {r22(dt.date(2026,12,21)):.4f} -> 12-30 {r22(dt.date(2026,12,30)):.4f} "
      f"({100*(r22(dt.date(2026,12,30))-r22(dt.date(2026,12,21))):+.2f}c); peak {max(r22(d) for d in new):.4f} on "
      f"{max(new, key=r22)}")

# ---------------------------------------------------------------- rule paths
A0 = 3.3424          # the start the idea declared (it is the 12-20 print)
MARG = 1.014


def path(start, start_day, kind, margin=MARG, up=0.0115, dn=0.0115, L=6, cap=None, days=10, kup=0.05, kdn=0.022):
    a, out = start, {}
    for n in range(1, days + 1):
        d = start_day + dt.timedelta(days=n)
        tgt = r22(d - dt.timedelta(days=L), cap) + margin
        if kind == "slew":
            a = min(a + up, tgt) if tgt > a else max(a - dn, tgt)
        elif kind == "exp":
            a += (kup if tgt > a else kdn) * (tgt - a)
        elif kind == "full":
            a = tgt
        elif kind == "rw":
            pass
        out[d] = a
    return out


D21 = dt.date(2026, 12, 21)
REG_CAP = ts_of(2026, 12, 22, 0)        # the registration held RBOB flat at the 12-22 00Z candle
print("\n## 2. The registered paths and the same rules with the RBOB that actually printed (start 3.3424, as declared)")
print("  (a) as registered (RBOB held flat after 12-22 00Z): reproduces the idea's section-5 table")
rules = [("random walk", dict(kind="rw")), ("E exp margin 0.75", dict(kind="exp", margin=0.75)),
         ("E exp margin 0.93", dict(kind="exp", margin=0.93)), ("E exp margin 1.014", dict(kind="exp")),
         ("S slew 1.15c/day", dict(kind="slew")), ("slew 2.3c/day", dict(kind="slew", up=0.023)),
         ("full lag-6 pass-through", dict(kind="full"))]
hdr = "  {:28s}".format("rule") + "".join(f"{str(D21 + dt.timedelta(days=n))[5:]:>9s}" for n in range(1, 11))
print(hdr)
regp = {}
for name, kw in rules:
    p = path(A0, D21, cap=REG_CAP, **kw)
    regp[name] = p
    print("  {:28s}".format(name) + "".join(f"{p[D21 + dt.timedelta(days=n)]:9.4f}" for n in range(1, 11)))
print("  (b) with realised RBOB (RBOB22(d-6) as it printed)")
print(hdr)
relp = {}
for name, kw in rules:
    p = path(A0, D21, **kw)
    relp[name] = p
    print("  {:28s}".format(name) + "".join(f"{p[D21 + dt.timedelta(days=n)]:9.4f}" for n in range(1, 11)))
print("  {:28s}".format("ACTUAL print") + "".join(f"{AAA[D21 + dt.timedelta(days=n)][0]:9.4f}" for n in range(1, 11)))
print("  realised lagged target T(d)=RBOB22(d-6)+1.014: " + ", ".join(
    f"{str(D21 + dt.timedelta(days=n))[5:]} {r22(D21 + dt.timedelta(days=n - 6)) + MARG:.4f}" for n in range(1, 11)))

print("\n  path errors (print - rule, cents) over the 10 new days, start 3.3424 as declared; paths accumulate, so the 10 days "
      "are ONE episode, not 10 observations")
print("  {:28s} {:>8s} {:>8s} {:>8s}   {:>8s} {:>8s} {:>8s}".format("rule", "regMAE", "regRMSE", "regBias", "relMAE", "relRMSE", "relBias"))
for name, _ in rules:
    cols = []
    for P in (regp, relp):
        e = [100 * (AAA[D21 + dt.timedelta(days=n)][0] - P[name][D21 + dt.timedelta(days=n)]) for n in range(1, 11)]
        cols += [sum(abs(x) for x in e) / len(e), math.sqrt(sum(x * x for x in e) / len(e)), sum(e) / len(e)]
    print("  {:28s} {:8.2f} {:8.2f} {:+8.2f}   {:8.2f} {:8.2f} {:+8.2f}".format(name, *cols))

# ---------------------------------------------------------------- 3. kill condition
print("\n## 3. The pre-declared kill condition, scored as written")
oc = panel.outcomes(DATA)
rungs = {}
for mid, (res, ts) in oc.items():
    if mid.startswith("K:KXAAAGASD-26DEC28-"):
        rungs[float(mid.rsplit("-", 1)[1])] = res
ks = sorted(rungs)
yes = [k for k in ks if rungs[k] == 1 or rungs[k] == 1.0]
no = [k for k in ks if not (rungs[k] == 1 or rungs[k] == 1.0)]
print(f"  KXAAAGASD-26DEC28 rung results held by the panel: {len(ks)} rungs, strikes {ks[0]}..{ks[-1]}; "
      f"highest YES {max(yes) if yes else None}, lowest NO {min(no) if no else None}")
lo, hi = max(yes), min(no)
x_mid = (lo + hi) / 2
x_print = AAA[dt.date(2026, 12, 28)][0]
print(f"  settle in ({lo}, {hi}]  bracket midpoint x = {x_mid:.4f}; settlement print {x_print:.4f}; W-28 print "
      f"{pr['K:KXAAAGASW-26DEC28']['v']:.4f} (same number, as the idea says: Monday)")
S_reg = regp["S slew 1.15c/day"][dt.date(2026, 12, 28)]
S_rel = relp["S slew 1.15c/day"][dt.date(2026, 12, 28)]
# L = the W ladder's own 0.5 crossing (probit interpolation between the bracketing rungs, exactly the idea's cross()), from
# the frame the idea used (12-22 05:58Z) and from the last frame at least 6 days (to the 04:59Z close) earlier
def mid_q(m):
    yb, ya = m.get("yb"), m.get("ya")
    return (yb + ya) / 2 if yb is not None and ya is not None else None


def cross405(rows):
    rows = sorted(rows)
    for i, (k, v) in enumerate(rows):
        if v is None or v >= 0.5:
            continue
        if i == 0 or rows[i - 1][1] is None or rows[i - 1][1] < 0.5:
            return None
        ka, va = rows[i - 1]
        za, zb = probit(va), probit(v)
        return ka + (k - ka) * za / (za - zb)
    return None


def wframes(event, t0, t1):
    out = []
    for fr in panel.frames(DATA, start=t0, end=t1):
        rows = [(m["strike"]["floor"], mid_q(m)) for m in fr.get("markets") or []
                if m.get("event") == event and m.get("status") == "active" and (m.get("strike") or {}).get("floor") is not None]
        if rows:
            out.append((fr["ts"], rows))
    return out


close28 = pr["K:KXAAAGASW-26DEC28"]["close"]
fw = wframes("K:KXAAAGASW-26DEC28", ts_of(2026, 12, 21, 12), ts_of(2026, 12, 22, 12))
L_idea = None
for t, rows in fw:
    if abs(t - ts_of(2026, 12, 22, 5, 58)) < 120:
        L_idea = cross405(rows)
        print(f"  L as in the idea: frame {D(t):%m-%d %H:%M}Z probit crossing {L_idea:.4f}  (idea: 3.3633)")
strict = [(t, r) for t, r in fw if t <= close28 - 6 * 86400]
if strict:
    t, rows = strict[-1]
    L_strict = cross405(rows)
    print(f"  L strict (last W-28 frame at least 6 days before the 04:59Z close, {D(t):%m-%d %H:%M}Z): "
          f"{L_strict if L_strict is None else round(L_strict, 4)}")
else:
    L_strict = None
    print(f"  L strict: no W-28 frame at least 6 days before the close (first W-28 frame {D(fw[0][0]):%m-%d %H:%M}Z)")
print("  frames used: " + ", ".join(f"{D(t):%m-%d %H:%M}Z={cross405(r) if cross405(r) is None else round(cross405(r), 4)}" for t, r in fw))
print()
print(f"  x = {x_mid:.4f}   (S registered {S_reg:.4f}; S with realised RBOB {S_rel:.4f}; L {L_idea:.4f})")
print(f"  (1) S beats L iff x > 3.393: x = {x_mid:.4f} -> {'YES' if x_mid > 3.393 else 'NO'}.  "
      f"S supported iff x >= 3.405: {'YES' if x_mid >= 3.405 else 'NO'}.  "
      f"S falsified iff x <= 3.380: {'YES' if x_mid <= 3.380 else 'NO'}.")
print(f"      absolute errors at the print {x_print:.4f}: S {100*abs(S_reg-x_print):.2f}c (registered path) / "
      f"{100*abs(S_rel-x_print):.2f}c (realised RBOB), L {100*abs(L_idea-x_print):.2f}c, random walk from 12-21 print "
      f"{100*abs(AAA[D21][0]-x_print):.2f}c, E(1.014) {100*abs(regp['E exp margin 1.014'][dt.date(2026,12,28)]-x_print):.2f}c; "
      f"S closer than L: {abs(S_reg-x_print) < abs(L_idea-x_print)}")
p22 = AAA[dt.date(2026, 12, 22)][0]
print(f"  (2) rockets: p22 = {p22:.4f}; x - p22 = {100*(x_mid-p22):+.2f}c; "
      f"{'defined' if x_mid - p22 >= 0 else 'NOT DEFINED (x - p22 < 0: AAA fell again, the idea says the lag-6 premise is dead)'}")
up_run = [d for d in new if d <= dt.date(2026, 12, 23)]
rr = (AAA[dt.date(2026, 12, 23)][0] - AAA[D21][0]) * 100 / 2
print(f"      descriptive only (not the registered r): the 2 rising days 12-22, 12-23 averaged {rr:+.2f}c/day = "
      f"{rr/1.11:.2f} x the 1.11c/day fall speed, against S's 1.15c/day for 6+ days; then "
      f"{sum(chg[d] < 0 for d in new if d > dt.date(2026,12,23))} down-days of 8 (12-24..12-31)")
reg_win = 100 * (r22(dt.date(2026, 12, 21)) - r22(dt.date(2026, 12, 15)))
print(f"  exclusion test for the 12-28 event: |S - L| = {100*abs(S_reg-L_idea):.2f}c (>= 1c: scorable); RBOB22 over the "
      f"6-day lag window at registration 12-15 -> 12-21 {reg_win:+.2f}c (>= 5c: scorable); lagged RBOB22(12-22) - RBOB22(12-15) "
      f"{100*(r22(dt.date(2026,12,22))-r22(dt.date(2026,12,15))):+.2f}c")
print("  VERDICT on (1): S falsified (x <= 3.380) and S did not beat L. (2): undefined. The realised-RBOB path is further from the print, not closer.")

# ---------------------------------------------------------------- 4. the implied lag
print("\n## 4. Which lag the new days imply: margin = print(d) - RBOB22(d - L); lower sd = steadier margin (descriptive, ONE episode)")
def margin_stats(days, L):
    ms = [AAA[d][0] - r22(d - dt.timedelta(days=L)) for d in days if d - dt.timedelta(days=L) >= dt.date(2026, 12, 10)]
    if len(ms) < 3:
        return None
    mu = sum(ms) / len(ms)
    return len(ms), mu, 100 * math.sqrt(sum((m - mu) ** 2 for m in ms) / len(ms))
win_reg = [d for d in DAYS if dt.date(2026, 12, 17) <= d <= dt.date(2026, 12, 21)]
win_new = new
win_all = [d for d in DAYS if d >= dt.date(2026, 12, 17)]
print("  L | 12-17..21 (n=5) mean sd(c) | 12-22..31 (n=10) mean sd(c) | 12-17..31 (n=15) mean sd(c)")
best = {}
for L in range(0, 11):
    cells = []
    for nm, w in (("reg", win_reg), ("new", win_new), ("all", win_all)):
        s = margin_stats(w, L)
        cells.append("   n/a          " if s is None else f"{s[1]:.3f} {s[2]:6.2f}      ")
        if s:
            best.setdefault(nm, []).append((s[2], L))
    print(f"  {L:2d}|  " + " | ".join(cells))
for nm in ("reg", "new", "all"):
    print(f"  lag with the smallest margin sd, window {nm}: {min(best[nm])[1]} (sd {min(best[nm])[0]:.2f}c); "
          f"lag 6 sd {dict((l, s) for s, l in best[nm])[6]:.2f}c")

print("\n  Daily changes: corr(dPrint(d), dRBOB22(d-L)) over d = 12-11..12-31 (n=21; the RBOB22 change is 0 on weekend and holiday days)")
dP = {d: AAA[d][0] - AAA[d - dt.timedelta(days=1)][0] for d in DAYS if d - dt.timedelta(days=1) in AAA}


def corr(xs, ys):
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    return sxy / math.sqrt(sxx * syy) if sxx and syy else float("nan")


cs = []
for L in range(0, 11):
    ds = [d for d in sorted(dP) if d - dt.timedelta(days=L + 1) >= dt.date(2026, 12, 10)]
    xs = [dP[d] for d in ds]
    ys = [r22(d - dt.timedelta(days=L)) - r22(d - dt.timedelta(days=L + 1)) for d in ds]
    cs.append((L, len(ds), corr(xs, ys)))
print("  L: " + "  ".join(f"{L}:{c:+.2f}(n{n})" for L, n, c in cs) + f"    (1/sqrt(n) = {1/math.sqrt(21):.2f})")
ds_new = [d for d in new]
cn = []
for L in range(0, 7):
    xs = [dP[d] for d in ds_new]
    ys = [r22(d - dt.timedelta(days=L)) - r22(d - dt.timedelta(days=L + 1)) for d in ds_new]
    cn.append((L, corr(xs, ys)))
print("  new days only (n=10): " + "  ".join(f"{L}:{c:+.2f}" for L, c in cn) + f"    (1/sqrt(n) = {1/math.sqrt(10):.2f})")
print("  the two rise days 12-22/12-23 sit exactly 6 days after the two rebound sessions 12-16 (+8.8c) and 12-17 (+4.2c): "
      "lag 6 at one episode; the retail margin then fell from 1.014 to "
      f"{min(AAA[d][0]-r22(d-dt.timedelta(days=6)) for d in new):.3f} (lag-6 margin, minimum over the new days)")

# ---------------------------------------------------------------- 5. ladder benchmark
print("\n## 5. The benchmark that beat every level/momentum model: the ladder's own centre (fuel-centre note protocol: 17:00Z of the decision day,")
print("##    first frame in [T, T+3h], linear 0.5 crossing of YES mids, rungs with spread <= 30c)")


def centre(rs):
    pts = []
    for k, yb, ya in sorted(rs):
        if yb is None and ya is None:
            continue
        b = yb if yb is not None else 0.0
        a = ya if ya else 1.0
        pts.append((k, (a + b) / 2, a - b))
    for (k0, p0, s0), (k1, p1, s1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1 and s0 <= 0.3 and s1 <= 0.3:
            return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1)
    return None


def ladder_centre(event, t):
    fr = None
    for f in panel.frames(DATA, start=t, end=t + 3 * 3600):
        rs = [(m["strike"]["floor"], m.get("yb"), m.get("ya")) for m in f.get("markets") or []
              if m.get("event") == event and (m.get("strike") or {}).get("floor") is not None]
        if rs:
            return f["ts"], centre(rs)
    return None, None


def ar_forecast(vals, h, kind="ar"):
    dd = [b - a for a, b in zip(vals, vals[1:])]
    den = sum(a * a for a in dd[:-1]) or 1.0
    phi = max(0.0, min(0.95, sum(a * b for a, b in zip(dd, dd[1:])) / den))
    state = dd[-1] if kind == "ar" else sum(dd[-3:]) / 3
    return vals[-1] + state * sum(phi ** j for j in range(1, h + 1))


allv = {}
for k, v in pr.items():
    if v.get("series") == "KXAAAGASD" and v.get("v") is not None and v.get("close"):
        allv[D(v["close"]).date()] = v["v"]
allv = dict(sorted(allv.items()))


def horizon_table(event, close_day, hs):
    tgt = pr[event]["v"]
    print(f"  {event} (print {tgt:.4f}); errors = print - forecast, cents")
    print("   h  decision      ladder centre   RW      AR      S(reanchored)  E1.014(reanchored)   | errors: ladder    RW      AR      S       E")
    rows = []
    for h in hs:
        d = close_day - dt.timedelta(days=h)
        t = ts_of(d.year, d.month, d.day, 17)
        vals = [v for dd_, v in allv.items() if dd_ <= d]
        ft, c = ladder_centre(event, t)
        rw = vals[-1]
        ar = ar_forecast(vals, h)
        cap = t
        s = path(rw, d, "slew", cap=cap, days=h)[close_day]
        e = path(rw, d, "exp", cap=cap, days=h)[close_day]
        errs = [None if c is None else 100 * (tgt - c)] + [100 * (tgt - f) for f in (rw, ar, s, e)]
        rows.append((h, c, errs))
        print(f"  {h:2d}  {d} 17Z  " + ("   none       " if c is None else f"   {c:.4f}      ") +
              f"{rw:.4f}  {ar:.4f}  {s:.4f}        {e:.4f}            | " +
              "".join(f"{'   n/a  ' if v is None else f'{v:+7.2f} '}" for v in errs))
    for j, nm in enumerate(("ladder", "RW", "AR", "S", "E")):
        es = [r[2][j] for r in rows if r[2][j] is not None]
        if es:
            print(f"   {nm:7s} mean abs error {sum(abs(x) for x in es)/len(es):5.2f}c  rmse {math.sqrt(sum(x*x for x in es)/len(es)):5.2f}c  "
                  f"bias {sum(es)/len(es):+5.2f}c  (n horizons {len(es)}; horizons of one event are NOT independent)")


horizon_table("K:KXAAAGASW-26DEC28", dt.date(2026, 12, 28), range(1, 8))
print()
horizon_table("K:KXAAAGASM-26DEC31", dt.date(2026, 12, 31), range(1, 11))

print("\n  One-day-ahead on the 10 new daily prints: daily ladder (KXAAAGASD) centre at 17:00Z the day before vs re-anchored rules")
print("   date     print   ladder-centre  RW(prev print)  S1(prev print)  E1(prev print) | errors: ladder    RW      S1      E1")
er = {k: [] for k in ("ladder", "RW", "S1", "E1")}
for d in new:
    prev = d - dt.timedelta(days=1)
    t = ts_of(prev.year, prev.month, prev.day, 17)
    ft, c = ladder_centre(f"K:KXAAAGASD-{d.strftime('%y%b%d').upper()}", t)
    a = AAA[prev][0]
    s1 = path(a, prev, "slew", cap=t, days=1)[d]
    e1 = path(a, prev, "exp", cap=t, days=1)[d]
    x = AAA[d][0]
    errs = {"ladder": None if c is None else 100 * (x - c), "RW": 100 * (x - a), "S1": 100 * (x - s1), "E1": 100 * (x - e1)}
    for k in er:
        if errs[k] is not None:
            er[k].append(errs[k])
    print(f"   {d}  {x:.4f}  {'  none   ' if c is None else format(c, '9.4f')}      {a:.4f}          {s1:.4f}          {e1:.4f}   | "
          + "".join(f"{'    n/a ' if errs[k] is None else format(errs[k], '+8.2f')}" for k in ("ladder", "RW", "S1", "E1")))
lad_vs = {k: sum(abs(a) < abs(b) for a, b in zip(er["ladder"], er[k])) for k in ("RW", "S1", "E1")}
print(f"   ladder closer than: RW {lad_vs['RW']} of 10 days, S1 {lad_vs['S1']} of 10, E1 {lad_vs['E1']} of 10 (same 10 days; one episode)")
for k, es in er.items():
    print(f"   {k:6s} n {len(es):2d}  mean abs {sum(abs(x) for x in es)/len(es):.2f}c  rmse {math.sqrt(sum(x*x for x in es)/len(es)):.2f}c  bias {sum(es)/len(es):+.2f}c")

# ---------------------------------------------------------------- 6. continuation: what exists for Jan 4
print("\n## 5b. PASSTHROUGH-407's model-free date-1 score for the 12-28 W (gas only; 407 averages KXAAAGASW with KXDIESELW)")
def fit407(rungs):
    pts = [(k, N.inv_cdf(min(.97, max(.03, 1 - m)))) for k, m in rungs if .05 <= m <= .95]
    if len(pts) < 3:
        return None
    xs, zs = [p[0] for p in pts], [p[1] for p in pts]
    mx, mz = sum(xs) / len(xs), sum(zs) / len(zs)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    sl = sum((x - mx) * (z - mz) for x, z in zip(xs, zs)) / sxx
    return None if sl <= 0 else mx - mz / sl
t96 = close28 - 96 * 3600
got = None
for f in panel.frames(DATA, start=t96, end=t96 + 6 * 3600):
    rr = [(m["strike"]["floor"], (m["yb"] + m["ya"]) / 2) for m in f.get("markets") or []
          if m.get("event") == "K:KXAAAGASW-26DEC28" and m.get("yb") is not None and m.get("ya") is not None
          and (m["ya"] - m["yb"]) <= .04 + 1e-9 and (m.get("strike") or {}).get("floor") is not None]
    c = fit407(rr)
    if c is not None:
        got = (f["ts"], c, len(rr))
        break
if got:
    print(f"  first frame at least 96 h before the close with a probit centre: {D(got[0]):%m-%d %H:%M}Z centre {got[1]:.4f} "
          f"({got[2]} rungs); e = print - centre = {100*(x_print-got[1]):+.2f}c (407 rejects the family on 11 dates if |mean e| < 1.0c; this is date 1 of 11)")
else:
    print("  no usable frame")

print("\n## 6. Continuation (condition 3 and 4): what is scorable today (2026-12-31)")
print("  Monday events Jan 4, 11, 18 settle on prints dated 2027-01-04, 01-11, 01-18 (none exists yet). Scorable Mondays so far: 12-28 only.")
print("  Condition 4 arithmetic: S beat L on 0 of 1. 'Fewer than 3 of the scorable Mondays (Dec 28 included)' can still be avoided only by")
print("  winning all three of Jan 4, 11, 18 (3 of 4); one loss makes 2 of 4 at most. MAE condition: S's 12-28 error is "
      f"{100*abs(S_reg-x_print):.2f}c against L's {100*abs(L_idea-x_print):.2f}c.")
jan4 = dt.date(2027, 1, 4)
o = dt.date(2026, 12, 28)
A28 = AAA[o][0]
capJ = ts_of(2026, 12, 31, 1)     # last RBOB candle
print(f"  Jan 4 forecasts, origin = the 12-28 print {A28:.4f}, RBOB22(d-6) realised to {D(LAST_CANDLE):%m-%d %H}Z (lags for 12-29..01-04 are 12-23..12-29, all known):")
S4 = path(A28, o, "slew", cap=capJ, days=7)[jan4]
E4 = path(A28, o, "exp", cap=capJ, days=7)[jan4]
S4c = path(A28, o, "slew", cap=ts_of(2026, 12, 28, 17), days=7)[jan4]
E4c = path(A28, o, "exp", cap=ts_of(2026, 12, 28, 17), days=7)[jan4]
print(f"    S {S4:.4f}   E(1.014) {E4:.4f}   R {A28:.4f}     (with RBOB known only to the 12-28 17Z decision instant held flat after: S {S4c:.4f}, E {E4c:.4f})")
print(f"    CAUTION: computed on 12-31 with the 12-29..12-31 prints ({AAA[dt.date(2026,12,29)][0]:.4f}, {AAA[dt.date(2026,12,30)][0]:.4f}, "
      f"{AAA[dt.date(2026,12,31)][0]:.4f}) already public to me, so this is a log of the rules' numbers, not a clean pre-registration; "
      f"re-anchored S on 12-31 is {path(A28, o, 'slew', cap=capJ, days=3)[dt.date(2026,12,31)]:.4f} against the print {AAA[dt.date(2026,12,31)][0]:.4f}")
fw4 = wframes("K:KXAAAGASW-27JAN04", ts_of(2026, 12, 27, 12), ts_of(2026, 12, 31, 23))
if fw4:
    c4 = [(t, cross405(r)) for t, r in fw4]
    close4 = ts_of(2027, 1, 4, 4, 59)
    sel = [(t, c) for t, c in c4 if t <= close4 - 6 * 86400 and c is not None]
    lastc = [(t, c) for t, c in c4 if c is not None]
    print(f"    W-04JAN frames {len(fw4)} from {D(fw4[0][0]):%m-%d %H:%M}Z; first crossing "
          f"{lastc[0][1] if lastc else None} at {D(lastc[0][0]):%m-%d %H:%M}Z" if lastc else "    W-04JAN frames with a crossing: none")
    print(f"    L = last W-04JAN crossing at least 6 days before the 04:59Z close (cutoff 12-29 04:59Z): "
          f"{sel[-1][1] if sel else 'none (the ladder was not yet listed or had no crossing)'}")
    if lastc:
        print(f"    for reference, the latest W-04JAN crossing {lastc[-1][1]:.4f} at {D(lastc[-1][0]):%m-%d %H:%M}Z (NOT the registered L, a 7-day-old ladder is what the rule asks)")
else:
    print("    no W-04JAN frames recorded yet")
print(f"    RBOB22 change over the 6-day lag window for Jan 4: RBOB22(12-29) - RBOB22(12-22) = "
      f"{100*(r22(dt.date(2026,12,29))-r22(dt.date(2026,12,22))):+.2f}c (>= 5c needed to be scorable; the text is in cents)")
print("  Jan 4 becomes scoreable when the 2027-01-04 print exists (about 2027-01-04 05:00Z, engine file meta/settle_values.json); "
      "Jan 18 is the last registered date; Jan 25 the fifth.")
