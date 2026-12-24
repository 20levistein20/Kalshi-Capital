#!/usr/bin/env python3
"""P8 research: variance over weekend / holiday closures vs one normal trading day (perp candles),
and width check of the KXWTI 12-28 ladder. PAPER fund, read-only on data/.

PRE-DECLARED (written before computing any variance; data layout was inspected first):
 * Candle stamp = END of the hour (engine/adapters/perps.py takes end_period_ts; it also matches the
   perp_bars mids at offset -30 min). "Last candle at or before T" is the last stamp <= T.
 * Daily reference: energy (WTI, Brent, HH) T=18:30Z -> hourly stamp 18:00; metals (gold, silver, copper)
   T=17:30Z -> stamp 17:00. Weekdays only. Candle must be at most 2 h older than T.
 * 12-24: candles end 12-24 00:00, so the 12-24 reference is the data/meta/perp_bars.json mid, open flag 1,
   of the 30-min slot ending on the same clock (18:00Z energy, 17:00Z metals).
 * r = ln(P_d / P_prev), consecutive reference days. Classes: holiday = either endpoint is 11-26 or 11-27
   (11-25>26, 26>27, 27>30); weekend = other changes spanning Sat/Sun; normal = the rest.
   Secondary class fri_mon = every change spanning a weekend (includes 27>30).
 * PRIMARY dispersion = zero-mean RMS (no mean removed; n is tiny). Sample sd (ddof=1) printed too.
   ratio = MS_class / MS_normal (variance ratio). 90% intervals: F (df = number of DATES) and a
   date-cluster bootstrap (dates resampled within class, all symbols move together, 20000 reps, seed 8).
 * Gap: closures > 6 h between candle stamps; jump = ln(open first candle after / close last candle before).
   g = MS(jump)/MS_normal_day; also jump vs MS of one open hour (consecutive-stamp close-to-close).
   Robustness: close of the first candle after the gap instead of its open.
 * Pooled: z = r / RMS_normal(symbol); pooled ratio = mean z^2 class / mean z^2 normal.
 * Ladder: rungs with yb and ya and 0.05 <= mid <= 0.95; OLS strike = mu + sd*z, z = Phi^-1(1-mid).
 * Model width for 12-24 18:30Z -> 12-28 settle. Units = normal days. The Fri>Mon change ALREADY contains
   the Monday session, so no "+1" is added to R: PRIMARY sd_model = level * s_WTI_normal * sqrt(R_weekend_pooled).
   Alternatives: sqrt(R) for WTI own weekend, pooled fri_mon, pooled holiday; sqrt(1+g) from the gap
   (closure jump + one normal day); R=1. 12-25 is one more closed day than an ordinary weekend and is
   NOT modelled separately (no data).
"""
import gzip, json, math, datetime as dt
import numpy as np
from scipy import stats

ROOT = "/home/claude/kalshi-capital/"
UTC = dt.timezone.utc
SYMS = {"KXWTIFUTURE": "E", "KXBRENTFUTURE": "E", "KXHHGASFUTURE": "E",
        "KXGOLDPERP": "M", "KXSILVERPERP": "M", "KXCOPPERPERP": "M"}
T_REF = {"E": (18, 30), "M": (17, 30)}
BAR_END = {"E": 18, "M": 17}
B, SEED = 20000, 8

C = json.load(open(ROOT + "data/cache/perp_candles.json"))["candles"]
BARS = json.load(open(ROOT + "data/meta/perp_bars.json"))
D = lambda t: dt.datetime.fromtimestamp(t, UTC)
ts = lambda d, h, m=0: dt.datetime(d.year, d.month, d.day, h, m, tzinfo=UTC).timestamp()
md = lambda d: d.strftime("%m-%d")
HOL = {dt.date(2026, 11, 26), dt.date(2026, 11, 27)}


def refs(sym):
    grp, rows = SYMS[sym], C[sym]
    out = {}
    d = dt.date(2026, 11, 24)
    while d <= dt.date(2026, 12, 23):
        if d.weekday() < 5:
            T = ts(d, *T_REF[grp])
            c = [r for r in rows if r[0] <= T]
            if c and T - c[-1][0] <= 7200:
                out[d] = c[-1][4]
        d += dt.timedelta(1)
    d = dt.date(2026, 12, 24)
    slot = ts(d, BAR_END[grp]) - 1800
    b = [r for r in BARS[sym] if r[0] == slot and r[4] == 1]
    if b:
        out[d] = b[0][1]
    return out


def classify(a, b):
    wk = b.isocalendar()[:2] != a.isocalendar()[:2]
    if a in HOL or b in HOL:
        return "holiday", wk
    return ("weekend" if wk else "normal"), wk


R = {}      # sym -> {(a,b): r}
print("== DAILY REFERENCES AND CHANGES (log, %)")
for s in SYMS:
    p = refs(s)
    days = sorted(p)
    R[s] = {(a, b): math.log(p[b] / p[a]) for a, b in zip(days, days[1:])}
    print(f"{s} n_ref={len(days)} n_chg={len(R[s])} level_12-24={p[days[-1]]:.5f}")
    print("   " + " ".join(f"{md(b)}{classify(a,b)[0][0]}:{100*r:+.2f}" for (a, b), r in R[s].items()))

PAIRS = sorted(set.intersection(*[set(R[s]) for s in SYMS]))
assert all(len(R[s]) == len(PAIRS) for s in SYMS), "reference dates differ across symbols"
CLS = {c: [p for p in PAIRS if classify(*p)[0] == c] for c in ("normal", "weekend", "holiday")}
CLS["fri_mon"] = [p for p in PAIRS if classify(*p)[1]]
for c, v in CLS.items():
    print(f"class {c} n={len(v)}: " + " ".join(f"{md(a)}>{md(b)}" for a, b in v))
X = {c: np.array([[R[s][p] for p in CLS[c]] for s in SYMS]) for c in CLS}   # sym x date
ms = lambda x: (x ** 2).mean(axis=-1)

rng = np.random.default_rng(SEED)
IDX = {c: rng.integers(0, len(CLS[c]), (B, len(CLS[c]))) for c in CLS}
# bootstrap mean squares, sym x B
BMS = {c: np.array([(X[c][i] ** 2)[IDX[c]].mean(axis=1) for i in range(len(SYMS))]) for c in CLS}


def fci(ratio, dfn, dfd):
    return ratio / stats.f.ppf(0.95, dfn, dfd), ratio / stats.f.ppf(0.05, dfn, dfd)


def q(a):
    return tuple(np.quantile(a, [0.05, 0.95]))


print("\n== TABLE 1: daily-change dispersion and variance ratio vs normal (90% intervals)")
print("symbol class n rms% sample_sd% ratio F90 boot90")
POOL = {}
for i, s in enumerate(SYMS):
    for c in ("normal", "weekend", "holiday", "fri_mon"):
        x = X[c][i]
        line = f"{s} {c} n={len(x)} rms={100*math.sqrt(ms(x)):.3f} sd1={100*x.std(ddof=1):.3f}"
        if c != "normal":
            rat = ms(x) / ms(X["normal"][i])
            lo, hi = fci(rat, len(x), X["normal"].shape[1])
            bl, bh = q(BMS[c][i] / BMS["normal"][i])
            line += f" ratio={rat:.2f} F90=[{lo:.2f},{hi:.2f}] boot90=[{bl:.2f},{bh:.2f}]"
        print(line)

print("\n== TABLE 2: POOLED six symbols (standardised by each symbol's normal RMS; F df = dates)")
nn = len(CLS["normal"])
for c in ("weekend", "holiday", "fri_mon"):
    rat = float(np.mean(ms(X[c]) / ms(X["normal"])))
    lo, hi = fci(rat, len(CLS[c]), nn)
    boot = (BMS[c] / BMS["normal"]).mean(axis=0)
    POOL[c] = (rat, boot)
    bl, bh = q(boot)
    print(f"pooled {c} n_dates={len(CLS[c])} n_obs={X[c].size} (normal {X['normal'].size}) ratio={rat:.2f} "
          f"F90=[{lo:.2f},{hi:.2f}] boot90=[{bl:.2f},{bh:.2f}] sd_mult={math.sqrt(rat):.2f}")
    for name, sub in (("energy", slice(0, 3)), ("metals", slice(3, 6))):
        print(f"   {name} ratio={np.mean(ms(X[c][sub]) / ms(X['normal'][sub])):.2f} n_dates={len(CLS[c])}")
    for k, p in enumerate(CLS[c]):
        print(f"   {md(p[0])}>{md(p[1])} mean z^2 across 6 = {np.mean(X[c][:,k]**2 / ms(X['normal'])):.2f}")

print("\n== STEP 2: closed-gap jump (closures > 6 h)")
gapz, gapz_c = {}, {}
for i, s in enumerate(SYMS):
    rows = C[s]
    hourly = np.array([math.log(b[4] / a[4]) for a, b in zip(rows, rows[1:]) if b[0] - a[0] == 3600])
    gaps = [(a, b) for a, b in zip(rows, rows[1:]) if b[0] - a[0] > 6 * 3600]
    day = ms(X["normal"][i])
    hr = ms(hourly)
    print(f"{s} open_hour_rms={100*math.sqrt(hr):.3f}% (n={len(hourly)}) normal_day_rms={100*math.sqrt(day):.3f}% "
          f"day/hour={day/hr:.1f} n_gaps={len(gaps)}")
    if not gaps:
        continue
    j = np.array([math.log(b[1] / a[4]) for a, b in gaps])
    j1 = np.array([math.log(b[4] / a[4]) for a, b in gaps])
    for (a, b), x, y in zip(gaps, j, j1):
        print(f"   {D(a[0]):%m-%d %H:%M} > {D(b[0]):%m-%d %H:%M} ({(b[0]-a[0])/3600:.0f}h) jump={100*x:+.3f}% incl_first_hour={100*y:+.3f}%")
    n = len(j)
    g = ms(j) / day
    lo, hi = g * n / stats.chi2.ppf(0.95, n), g * n / stats.chi2.ppf(0.05, n)
    gapz[s], gapz_c[s] = j ** 2 / day, j1 ** 2 / day
    print(f"   n={n} jump_rms={100*math.sqrt(ms(j)):.3f}% var/open_hour={ms(j)/hr:.2f} var/normal_day g={g:.3f} "
          f"chi2_90(day var taken as known)=[{lo:.3f},{hi:.3f}] | first-candle-close version g={ms(j1)/day:.3f}")
G = np.array([gapz[s] for s in gapz])
g_pool = float(G.mean())
g_pool_c = float(np.array([gapz_c[s] for s in gapz_c]).mean())
k = G.shape[1]
gi = rng.integers(0, k, (B, k))
idx_sym = [list(SYMS).index(s) for s in gapz]
gboot = np.array([G[n][gi].mean(axis=1) * ms(X["normal"][i]) / BMS["normal"][i] for n, i in enumerate(idx_sym)]).mean(axis=0)
print(f"POOLED gap symbols={list(gapz)} n_closures={k} n_obs={G.size} g={g_pool:.3f} boot90=[{q(gboot)[0]:.3f},{q(gboot)[1]:.3f}] "
      f"first-candle-close g={g_pool_c:.3f} -> sqrt(1+g)={math.sqrt(1+g_pool):.3f}")

print("\n-- extra (not in the gap pool): gold/silver perps trade through the CME weekend; Fri 22:00 -> Sun 23:00 stamps")
for s in ("KXGOLDPERP", "KXSILVERPERP"):
    m = {r[0]: r[4] for r in C[s]}
    v = []
    for d in (dt.date(2026, 11, 27), dt.date(2026, 12, 4), dt.date(2026, 12, 11), dt.date(2026, 12, 18)):
        a, b = ts(d, 22), ts(d + dt.timedelta(2), 23)
        if a in m and b in m:
            v.append(math.log(m[b] / m[a]))
    v = np.array(v)
    i = list(SYMS).index(s)
    print(f"{s} n={len(v)} moves%={[round(float(100*x),3) for x in v]} var/normal_day={ms(v)/ms(X['normal'][i]):.3f}")

print("\n== STEP 4: KXWTI-26DEC2818 ladder")


def ladder(tag, field="mid"):
    d = json.load(gzip.open(ROOT + f"data/snaps/2026-12-24/{tag}.json.gz"))
    rows = []
    for m in d["markets"]:
        if not m["id"].startswith("K:KXWTI-26DEC2818-T") or m.get("yb") is None or m.get("ya") is None:
            continue
        mid = (m["yb"] + m["ya"]) / 2
        if 0.05 <= mid <= 0.95:
            px = {"mid": mid, "bid": m["yb"], "ask": m["ya"]}[field]
            rows.append((float(m["id"].split("-T")[1]), m["yb"], m["ya"], px, m.get("vol"), m.get("vol24"), m["title"], m["close"]))
    rows.sort()
    z = np.array([stats.norm.ppf(1 - r[3]) for r in rows])
    K = np.array([r[0] for r in rows])
    sd, mu = np.polyfit(z, K, 1)
    res = K - (mu + sd * z)
    return d["ts"], rows, float(mu), float(sd), float(np.sqrt((res ** 2).mean()))


for tag in ("1918", "1848", "1817"):
    t, rows, mu, sd, rm = ladder(tag)
    print(f"snap {tag} ts={D(t):%m-%d %H:%M:%S}Z n_rungs={len(rows)} mu=${mu:.3f} sd=${sd:.3f} strike_resid_rms=${rm:.3f}")
    for f in ("bid", "ask"):
        _, _, m2, s2, _ = ladder(tag, f)
        print(f"   fit on YES {f}s (n={len(rows)}): mu=${m2:.3f} sd=${s2:.3f}")
t, rows, mu, sd, _ = ladder("1918")
print(f"market close field={D(rows[0][7]):%m-%d %H:%M}Z ; title: {rows[0][6]}")

iw = list(SYMS).index("KXWTIFUTURE")
level = 100 * refs("KXWTIFUTURE")[dt.date(2026, 12, 24)]
s_n = math.sqrt(ms(X["normal"][iw]))
s_boot = np.sqrt(BMS["normal"][iw])
print(f"\nWTI level (perp mid 12-24 18:00Z x100)=${level:.3f}; normal-day sd = {100*s_n:.3f}% = ${level*s_n:.3f} (n={nn})")
own_w = ms(X["weekend"][iw]) / ms(X["normal"][iw])
own_boot = BMS["weekend"][iw] / BMS["normal"][iw]
models = [("PRIMARY pooled weekend", POOL["weekend"][0], POOL["weekend"][1], len(CLS["weekend"])),
          ("WTI own weekend", own_w, own_boot, len(CLS["weekend"])),
          ("pooled fri_mon (incl Thanksgiving wkd)", POOL["fri_mon"][0], POOL["fri_mon"][1], len(CLS["fri_mon"])),
          ("pooled holiday", POOL["holiday"][0], POOL["holiday"][1], len(CLS["holiday"])),
          ("gap: 1+g", 1 + g_pool, 1 + gboot, k),
          ("one normal day, R=1", 1.0, np.ones(B), nn)]
print("model R(var units) n_dates sd_model$ boot90(sd_model$) ladder_sd/model_sd boot90(ratio)")
for name, Rv, boot, n in models:
    sm = level * s_n * math.sqrt(Rv)
    smb = level * s_boot * np.sqrt(boot)
    l, h = q(smb)
    rl, rh = q(sd / np.maximum(smb, 1e-9))
    print(f"{name}: R={Rv:.2f} n={n} sd_model=${sm:.3f} [{l:.3f},{h:.3f}] ratio={sd/sm:.2f} [{rl:.2f},{rh:.2f}]")

sm = level * s_n * math.sqrt(POOL["weekend"][0])
print(f"\nrung YES fair under PRIMARY model (sd=${sm:.3f}); mu_L = ladder mu ${mu:.3f} (width only), mu_P = perp ${level:.3f}")
print("strike yb ya mid vol vol24 fair_mu_L fair_mu_P fairL-mid")
d = json.load(gzip.open(ROOT + "data/snaps/2026-12-24/1918.json.gz"))
for m in sorted((m for m in d["markets"] if m["id"].startswith("K:KXWTI-26DEC2818-T")), key=lambda m: float(m["id"].split("-T")[1])):
    K, yb, ya = float(m["id"].split("-T")[1]), m.get("yb"), m.get("ya")
    fl, fp = stats.norm.cdf((mu - K) / sm), stats.norm.cdf((level - K) / sm)
    mid = (yb + ya) / 2 if yb is not None and ya is not None else None
    print(f"{K:.2f} {yb} {ya} {'-' if mid is None else round(mid,3)} {m.get('vol')} {m.get('vol24')} {fl:.3f} {fp:.3f} "
          f"{'-' if mid is None else format(fl-mid,'+.3f')}")

# POST-HOC (added after seeing the output): the 18:00Z reference sat in a dip; show the last OPEN perp bar too.
lo_bar = [r for r in BARS["KXWTIFUTURE"] if r[4] == 1][-1]
last = 100 * lo_bar[1]
print(f"\n[post-hoc] last open WTI perp bar: slot {D(lo_bar[0]):%m-%d %H:%M}Z mid=${last:.3f} (ladder mu - this = {mu-last:+.3f})")
print("strike fair_mu_last mid")
for r in rows:
    print(f"{r[0]:.2f} {stats.norm.cdf((last - r[0]) / sm):.3f} {r[3]:.3f}")

wk = POOL["weekend"]
print("\n== SUMMARY")
print(f"1) Pooled var ratio vs normal day: weekend {wk[0]:.2f} boot90 [{q(wk[1])[0]:.2f},{q(wk[1])[1]:.2f}] (n=3 dates); "
      f"fri_mon {POOL['fri_mon'][0]:.2f} (n=4); holiday {POOL['holiday'][0]:.2f} (n=3); normal n={nn}.")
print(f"2) Closure jump alone (4 symbols, 4 weekends, n=16 obs): g={g_pool:.3f} of a normal day, boot90 [{q(gboot)[0]:.3f},{q(gboot)[1]:.3f}].")
print(f"3) WTI 12-28 ladder 1918 (n={len(rows)} rungs): mu=${mu:.2f} sd=${sd:.3f}; primary model sd=${sm:.3f}; ratio {sd/sm:.2f}; one-day sd=${level*s_n:.3f}.")
print("4) No edge claimed: one event, thin book, 3-4 weekends of data, 12-25 extra closed day unmodelled.")
