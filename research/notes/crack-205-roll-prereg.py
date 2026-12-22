"""CRACK-205 PRE-REGISTERED measurement: does the Dec 31 index roll (RDIESEL/RRBOB product indices) fake a crack z-score?
Read-only on data/cache/perp_candles.json.  Run from the repo root:
   python3 -I research/notes/crack-205-roll-prereg.py                      # the registered window 2026-12-30 .. 2027-01-02 (UTC, bar stamps)
   python3 -I research/notes/crack-205-roll-prereg.py 2026-12-17 2026-12-21   # a placebo window (dry run of the same code on data that exist)
Registered 2026-12-22 (before any data in the window exist). Kill date 2027-01-09.
Definitions (fixed now):
  crack_t = 42 x product perp price (cs 1, $/gal) - WTI perp price / 0.01 ($/bbl), hourly candle closes, common grid; consecutive = gap <= 2 h.
  sigma_h = sd of hourly crack changes over consecutive bars from 2026-12-10 to the day before the window (placebo: same rule, before the window).
  STEP    = a bar with |d crack| >= 5 sigma_h whose WTI leg move |d WTI| <= 2 sigma_WTI_h (a product-leg-only step), PERSISTENT if |crack_{t+6} - crack_{t-1}| >= 0.5 |d crack|.
  FAKE-Z  = a persistent STEP followed within 3 bars by |z| >= 2 of the bots' trailing 96-bar OU fit (OLS dx on x, b<0, t<=-1, hl 3..240 bars; z = (x-mu)/stat_sd).
  Verdict: FAKES   = at least one FAKE-Z in either product's crack inside the window.
           CLEAN   = zero persistent product-only STEPs in both products (so nothing for a z to be faked by).
           OTHER   = a persistent product-only STEP exists but no |z| >= 2 followed it within 3 bars (reported with the numbers). INCONCLUSIVE if either product has fewer than 60% of the window's expected weekday hourly bars.
  Control: the same statistic for Brent minus WTI (constant-maturity indices: no roll expected) and for the placebo window.
"""
import json, os, sys, math, datetime as dt
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
cand = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))["candles"]
args = sys.argv[1:]
def ts_of(d, end=False):
    x = dt.datetime.strptime(d, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc)
    return int(x.timestamp()) + (86400 if end else 0)
W0, W1 = (ts_of(args[0]), ts_of(args[1], True)) if len(args) == 2 else (ts_of("2026-12-30"), ts_of("2027-01-02", True))
PLACEBO = len(args) == 2
now_last = max(int(r[0]) for r in cand["KXWTIFUTURE"])
fmt = lambda x: dt.datetime.fromtimestamp(int(x), dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
print(f"window {fmt(W0)} .. {fmt(W1)}Z ({'PLACEBO' if PLACEBO else 'REGISTERED'}); newest WTI candle in the cache {fmt(now_last)}Z")
if now_last < W1 - 3600 and not PLACEBO:
    print(f"NOT YET: the window is not complete in the cache (newest candle {fmt(now_last)}Z). Re-run on or after 2027-01-03. Kill date 2027-01-09: if the product candles for the window are not in the cache by then, the check lapses as INCONCLUSIVE.")
    sys.exit(0)
def ser(t): return {int(r[0]): r[4] for r in cand[t] if r[4] is not None}
wti = ser("KXWTIFUTURE"); brent = ser("KXBRENTFUTURE")
def fit(x, ok):
    u = x[:-1][ok]; y = np.diff(x)[ok]; n = len(u)
    if n < 20: return None
    um, ym = u.mean(), y.mean(); suu = ((u - um) ** 2).sum()
    if suu <= 0: return None
    b = ((u - um) * (y - ym)).sum() / suu; a = ym - b * um; r = y - a - b * u; s2 = (r ** 2).sum() / (n - 2)
    if b >= 0 or b <= -1.999: return None
    t = b / math.sqrt(s2 / suu); phi = 1 + b
    hl = math.log(2) / -math.log(phi) if phi > 0 else float("nan")
    return t, hl, -a / b, math.sqrt(s2) / math.sqrt(1 - phi * phi)
def analyse(name, S, T, W):
    ok = np.diff(T) <= 7200
    dS = np.diff(S); inw = (T[1:] >= W0) & (T[1:] < W1)
    pre = ok & (T[1:] < W0) & (T[1:] >= ts_of("2026-12-10"))
    sig = dS[pre].std() if pre.sum() > 30 else float("nan")
    z = np.full(len(S), np.nan)
    for i in range(95, len(S)):
        lo = i - 95; f = fit(S[lo:i + 1], ok[lo:i])
        if f and f[0] <= -1.0 and 3 <= f[1] <= 240: z[i] = (S[i] - f[2]) / f[3]
    wb = [i for i in range(len(S)) if W0 <= T[i] < W1]
    exp = sum(1 for d in range(int((W1 - W0) // 86400)) if dt.datetime.fromtimestamp(W0 + d * 86400, dt.timezone.utc).weekday() < 5) * 23
    print(f"\n{name}: bars in window {len(wb)} (expected about {exp} weekday hourly bars), sigma_h(pre) ${sig:.3f}/bbl")
    steps = []
    for i in wb:
        if i == 0 or not ok[i - 1]: continue
        d = S[i] - S[i - 1]
        if abs(d) >= 5 * sig:
            steps.append(i)
    return z, steps, sig, len(wb), exp, ok
res = {}
for prod in ("KXDIESELFUTURE", "KXRBOBFUTURE", "BRENT"):
    if prod == "BRENT": other, mult, cs, nm = wti, 1.0, 0.01, "Brent-WTI (control, constant maturity)"; pr = brent
    else: pr = ser(prod); nm = {"KXDIESELFUTURE": "diesel crack", "KXRBOBFUTURE": "RBOB crack"}[prod]; mult, cs = 42.0, 1.0
    T = np.array(sorted(set(pr) & set(wti)), dtype=np.int64)
    if len(T) < 120: print(f"\n{nm}: only {len(T)} common bars -> INCONCLUSIVE"); res[prod] = ("INCONCLUSIVE", 0, 0); continue
    P = np.array([pr[t] for t in T]); Wv = np.array([wti[t] for t in T])
    S = mult * P / cs - Wv / 0.01
    z, steps, sig, nb, exp, ok = analyse(nm, S, T, None)
    if not np.isfinite(sig): print("  pre-window sample too short for sigma_h -> INCONCLUSIVE"); res[prod] = ("INCONCLUSIVE", 0, 0); continue
    sw = np.diff(Wv / 0.01)[(np.diff(T) <= 7200) & (T[1:] < W0)].std()
    fake = 0; pers = 0
    for i in steps:
        d = S[i] - S[i - 1]; wmove = abs(Wv[i] / 0.01 - Wv[i - 1] / 0.01)
        prod_only = wmove <= 2 * sw
        persistent = i + 6 < len(S) and abs(S[i + 6] - S[i - 1]) >= 0.5 * abs(d)
        zz = np.nanmax(np.abs(z[i:i + 4])) if np.isfinite(z[i:i + 4]).any() else float("nan")
        print(f"  step {fmt(T[i])}Z d crack {d:+.2f} ({d / sig:+.1f} sigma_h) WTI move {wmove:.2f} product-only {prod_only} persistent {persistent} max|z| in next 3 bars {zz:.2f}")
        if prod_only and persistent:
            pers += 1
            if zz >= 2: fake += 1
    inw = [i for i in range(len(T)) if W0 <= T[i] < W1 and np.isfinite(z[i])]
    prez = [i for i in range(len(T)) if T[i] < W0 and np.isfinite(z[i])]
    mw = max((abs(z[i]) for i in inw), default=float("nan")); mp = max((abs(z[i]) for i in prez), default=float("nan"))
    print(f"  steps >= 5 sigma_h in window {len(steps)}; product-only AND persistent {pers}; of those with |z|>=2 within 3 bars {fake}; max|z| in window {mw:.2f} vs before {mp:.2f}")
    res[prod] = ("INCONCLUSIVE" if (nb < 0.6 * exp or not np.isfinite(sig) or not np.isfinite(mp)) else "OK", pers, fake, mw, mp)
v = []
for prod in ("KXDIESELFUTURE", "KXRBOBFUTURE"):
    r = res[prod]
    if r[0] == "INCONCLUSIVE": v.append("INCONCLUSIVE")
    elif r[2] >= 1: v.append("FAKES")
    elif r[1] == 0: v.append("CLEAN")
    else: v.append("OTHER")
print("\nVERDICT per product (diesel, RBOB):", v, "->", "FAKES" if "FAKES" in v else ("INCONCLUSIVE" if "INCONCLUSIVE" in v else ("CLEAN" if v == ["CLEAN", "CLEAN"] else "OTHER")))
