"""P8 quant 2026-12-24: noise band of the WTI basis (ladder centre minus perp ref) and SE of the roll-shift S_hat.
Read-only: data/snaps (and rules.json via the imported loader), no network, writes nothing.
Run: python3 -I research/notes/p8-wti-basis-noise-2026-12-24.py
Frame loader and fit = research/notes/p8-session-basis-log-2026-12-24.py (the module p8-roll-basis-model imports), unedited.
  fit A (primary): least squares of mid on Phi((c-K)/s); two-sided 'greater' rungs, mid .03-.97, spread <= 5c; same-day event.
  fit B (check)  : probit-OLS as in p8_perp_ladder_maker_m6.roll_shift (mid .10-.90, spread <= 5c, nearest close).
MIN rungs lowered from 5 to 2 here so that thin fits can be measured. Perp must be open. b = centre - ref/cs, same frame.
Session = one UTC date / one same-day KXWTI event. r = b - w(t) * S_day, S_day = median(b/w) over that session's frames
with w > 0.02; if fewer than 8 such frames (12-21, w near 0) r = b - median(b) instead (marked *).
"""
import contextlib, datetime as dt, glob, gzip, importlib.util, io, json, math, os, statistics as st
from scipy.stats import norm
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("bl", os.path.join(ROOT, "research/notes/p8-session-basis-log-2026-12-24.py"))
bl = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(bl)
U = lambda s: dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp()
E1, E2 = U("2027-01-20 00:00"), U("2027-02-22 00:00")
wt = lambda t: min(1.0, max(0.0, (t + 30 * 86400 - E1) / (E2 - E1)))
Z = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc)

def fit_bot(ms):
    xs, ys = [], []
    for m in ms:
        yb, ya, k = m.get("yb"), m.get("ya"), m.get("strike") or {}
        if yb is None or ya is None or k.get("type") != "greater" or k.get("floor") is None: continue
        mid = 0.5 * (yb + ya)
        if ya < yb or ya - yb > 0.05 + 1e-9 or not (0.10 <= mid <= 0.90): continue
        ys.append(float(k["floor"])); xs.append(norm.ppf(1 - mid))
    n = len(xs)
    if n < 2: return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 1e-9: return None
    sl = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return (my - sl * mx, sl, n) if sl > 0 else None

files = sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "2026-12-2*", "*.json.gz")))
A, B = [], []
nopen = 0
skip = {"A": {}, "B": {}}
for fn in files:
    d = json.load(gzip.open(fn)); ts = float(d["ts"])
    p = next((p for p in d["perps"].values() if p["ticker"] == "KXWTIFUTURE"), None)
    if not p or not p.get("open") or not p.get("ref"): continue
    nopen += 1
    ref = p["ref"] / p["cs"]
    ms = [m for m in d["markets"] if m["series"] == "KXWTI" and m.get("close")]
    day = Z(ts).strftime("%m-%d"); tag = Z(ts).strftime("%y%b%d").upper()
    base = dict(ts=ts, day=day, w=wt(ts), ref=ref, fn=os.path.relpath(fn, ROOT))
    evs = sorted({m["event"] for m in ms if bl.evdate(m["event"]) == tag})
    rs = bl.rungs(d["markets"], evs[0]) if len(evs) == 1 else []
    if len(rs) >= 2:
        c, s, rms = bl.fit(rs)
        close = max(m["close"] for m in ms if m["event"] == evs[0])
        A.append(dict(base, n=len(rs), c=c, width=s, b=c - ref, h=(close - ts) / 3600))
    else:
        skip["A"][day] = skip["A"].get(day, 0) + 1
    fut = [m for m in ms if m["close"] > ts]
    f = None
    if fut:
        c0 = min(m["close"] for m in fut); near = [m for m in fut if m["close"] == c0]
        if len({m["event"] for m in near}) == 1: f = fit_bot(near)
    if f and abs(f[0] - ref) <= 0.05 * ref:
        B.append(dict(base, n=f[2], c=f[0], width=f[1], b=f[0] - ref, h=(c0 - ts) / 3600))
    else:
        skip["B"][day] = skip["B"].get(day, 0) + 1

def residuals(R):
    S = {}
    for day in sorted({r["day"] for r in R}):
        D = [r for r in R if r["day"] == day]
        q = [r["b"] / r["w"] for r in D if r["w"] > 0.02]
        if len(q) >= 8:
            S[day] = (st.median(q), False)
            for r in D: r["r"] = r["b"] - r["w"] * S[day][0]
        else:
            m = st.median([r["b"] for r in D]); S[day] = (m, True)
            for r in D: r["r"] = r["b"] - m
        mu = st.mean([r["r"] for r in D])
        for r in D: r["x"] = r["r"] - mu
    return S

def acf(R, lo, hi, key="x"):
    num, den, k = 0.0, 0.0, 0
    for day in {r["day"] for r in R}:
        D = sorted([r for r in R if r["day"] == day], key=lambda r: r["ts"])
        for i, a in enumerate(D):
            for b in D[i + 1:]:
                if lo <= (b["ts"] - a["ts"]) / 60 <= hi:
                    num += a[key] * b[key]; den += (a[key] ** 2 + b[key] ** 2) / 2; k += 1
                    break
    return (num / den if den else float("nan")), k

def psd(R):
    days = {r["day"] for r in R}
    return math.sqrt(sum(r["x"] ** 2 for r in R) / (len(R) - len(days))) if len(R) > len(days) else float("nan")
def rsd(v):
    m = st.median(v); return 1.4826 * st.median([abs(a - m) for a in v])

def report(name, R):
    S = residuals(R)
    print(f"\n================ {name}: n = {len(R)} frames")
    print("session   n   w range       med b     sd(b)    S_day     sd(r)   robust  rho1(pairs)    rho@1h(pairs)  n_eff/h  rungs med")
    for day, (s, alt) in S.items():
        D = [r for r in R if r["day"] == day]
        r1, k1 = acf(D, 20, 40); r2, k2 = acf(D, 50, 70)
        ws = [r["w"] for r in D]
        print(f"{day}{'*' if alt else ' '} {len(D):4d}  {min(ws):.3f}-{max(ws):.3f}  {st.median([r['b'] for r in D]):+.4f}  "
              f"{st.stdev([r['b'] for r in D]):.4f}  {('--    ' if alt else f'{s:+.3f}')}  {psd(D):.4f}  {rsd([r['r'] for r in D]):.4f}  "
              f"{r1:+.3f} ({k1:2d})     {r2:+.3f} ({k2:2d})     {2*(1-r1)/(1+r1):.2f}     {st.median([r['n'] for r in D]):.0f}")
    r1, k1 = acf(R, 20, 40); r2, k2 = acf(R, 50, 70)
    sd, mad = psd(R), rsd([r["x"] for r in R])
    print(f"POOLED  n {len(R)}: within-session sd(r) {sd:.4f}  robust {mad:.4f}  max|r| {max(abs(r['r']) for r in R):.4f}  "
          f"rho(30m) {r1:+.3f} ({k1} pairs)  rho(1h) {r2:+.3f} ({k2} pairs)")
    print(f"  independent obs per hour = 2(1-rho30)/(1+rho30) = {2*(1-r1)/(1+r1):.2f};  from hourly spacing (1-rho1h)/(1+rho1h) = {(1-r2)/(1+r2):.2f}")
    full = [r for r in R if S[r["day"]][1] is False]
    f1, fk1 = acf(full, 20, 40); f2, fk2 = acf(full, 50, 70)
    print(f"  without starred sessions: n {len(full)} sd(r) {psd(full):.4f} rho30 {f1:+.3f} ({fk1}) rho1h {f2:+.3f} ({fk2})")
    print("  by rungs in fit (sd about the session mean of r; median |r|):")
    ns = [r["n"] for r in R]
    print("   rung counts: " + ", ".join(f"{k}:{ns.count(k)}" for k in sorted(set(ns))))
    for lab, f in (("2-3", lambda r: r["n"] <= 3), ("4+", lambda r: r["n"] >= 4), ("4", lambda r: r["n"] == 4), ("5+", lambda r: r["n"] >= 5)):
        G = [r for r in R if f(r)]
        if len(G) > 1:
            print(f"   {lab:4s} n {len(G):3d}  sd {math.sqrt(sum(r['x']**2 for r in G)/len(G)):.4f}  robust {rsd([r['x'] for r in G]):.4f}  med|r| {st.median([abs(r['r']) for r in G]):.4f}  med width {st.median([r['width'] for r in G]):.3f}")
    print("  by hours to close (market close field):")
    for lo, hi in ((0, 3), (3, 6), (6, 12), (12, 18), (18, 48)):
        G = [r for r in R if lo <= r["h"] < hi]
        if len(G) > 1:
            print(f"   [{lo:2d},{hi:2d}) h  n {len(G):3d}  sd {math.sqrt(sum(r['x']**2 for r in G)/len(G)):.4f}  robust {rsd([r['x'] for r in G]):.4f}  med|r| {st.median([abs(r['r']) for r in G]):.4f}  med width {st.median([r['width'] for r in G]):.3f}  med rungs {st.median([r['n'] for r in G]):.0f}")
    return S, sd, mad, r1, r2

def vif(N, rho):
    return 1 + 2 * sum((1 - k / N) * rho ** k for k in range(1, N))

def se_table(label, sd, rho, between=0.0):
    print(f"\n-- {label}: sd(r) {sd:.4f}, rho(1h) {rho:+.3f}")
    print("   SE(shift) = w_apply * SE(S_hat);  SE(S_hat) = 1.25 * (sd/w_fit) * sqrt(VIF_N / N);  VIF_N = 1 + 2*sum_{k<N} (1-k/N) rho^k")
    print("   columns: basis dollars for w_fit -> w_apply. 'same w' = fits taken at the w where applied")
    print("    N   VIF    same w   .10->.10  .10->.25  .25->.25 | SE(S_hat) at w_fit .10  .25 | 2SE<0.19 (.10->.25)  2SE<0.08 (.10->.25)")
    for N in (4, 8, 12, 24):
        v = vif(N, rho); u = 1.25 * sd * math.sqrt(v / N)
        x = u * 2.5
        print(f"   {N:2d}  {v:.3f}  {u:.4f}   {u:.4f}    {x:.4f}    {u:.4f}  |       {u/.10:.3f}  {u/.25:.3f}      |      {'yes' if 2*x < .19 else 'no':3s}                 {'yes' if 2*x < .08 else 'no'}")
    for target in (0.19, 0.23, 0.08):
        out = []
        for ratio, lab in ((1.0, "same w"), (2.5, ".10->.25")):
            N = next((N for N in range(1, 5001) if 2 * ratio * 1.25 * sd * math.sqrt(vif(N, rho) / N) < target), None)
            out.append(f"{lab}: N >= {N}")
        print(f"   smallest N with 2 SE < {target:.2f}: " + "; ".join(out))

print(f"snapshot files {len(files)} ({Z(json.load(gzip.open(files[0]))['ts']):%m-%d %H:%MZ} .. {Z(json.load(gzip.open(files[-1]))['ts']):%m-%d %H:%MZ}); WTI perp open in {nopen}")
print(f"perp-open frames with no usable fit, by day: A {skip['A']}  B {skip['B']}")
res = {}
for key, name, R in (("A", "FIT A (imported least-squares fit, mid .03-.97)", A), ("B", "FIT B (bot probit-OLS, mid .10-.90)", B)):
    res[key] = report(name, R)
R5 = [dict(r) for r in A if r["n"] >= 5]
res["A5"] = report("FIT A, >= 5 rungs only (the original script's filter)", R5)

print("\n================ SE of S_hat as a median of N kept fits >= 1 h apart")
print("Negative measured rho(1h) is floored at 0 (no credit for anticorrelation).")
for key, lab in (("A", "fit A, all rungs, sd"), ("B", "fit B, sd"), ("A5", "fit A >=5 rungs, sd")):
    S, sd, mad, r1, r2 = res[key]
    se_table(lab, sd, max(0.0, r2))
se_table("fit A, robust sd (MAD)", res["A"][2], max(0.0, res["A"][4]))

print("\n-- session-level offset (more fits inside one session do not remove it)")
for key, R in (("A", A), ("B", B)):
    S = res[key][0]
    print(f"   fit {key} S_day (b/w median; meaningless on 12-21 where w <= .03): " + ", ".join(f"{d} {v:+.3f}" for d, (v, alt) in S.items() if not alt))
    Sref = st.median([r["b"] / r["w"] for r in R if r["day"] in ("12-23", "12-24")])
    print(f"   fit {key} S_ref (12-23 + 12-24 frames) {Sref:+.3f}; session median of b - w*S_ref: " + ", ".join(
        f"{d} {st.median([r['b'] - r['w'] * Sref for r in R if r['day'] == d]):+.4f}" for d in sorted({r['day'] for r in R}) if d != "12-20"))
    mu = {d: st.mean([r["b"] for r in R if r["day"] == d]) for d in {r["day"] for r in R}}
    print(f"   fit {key} sensitivity, sd of b - session mean (no w term): {math.sqrt(sum((r['b'] - mu[r['day']]) ** 2 for r in R) / (len(R) - len(mu))):.4f}")
print("   an offset c present when the fits are kept moves the applied shift by c * w_apply / w_fit: c = 0.045 -> 0.045 (same w), 0.11 (.10->.25)")
print("   2c of centre-rung fair in basis = 0.02 * s / phi(0) = 0.050 * s: 0.057 at s = 1.15 (median width, long horizon); 0.08 needs s = 1.6")
print("   autocorrelation sampling error is about 1/sqrt(pairs) = 0.08-0.09: every pooled rho above is within 1 SE of zero")

print("\n================ empirical check: sd of (median of N hourly r, consecutive, same session), fit A, non-overlapping blocks")
residuals(A)
for N in (4, 8):
    meds = []
    for day in sorted({r["day"] for r in A}):
        hourly, last = [], None
        for r in sorted([r for r in A if r["day"] == day], key=lambda r: r["ts"]):
            if last is None or r["ts"] - last >= 3540: hourly.append(r["x"]); last = r["ts"]
        meds += [st.median(hourly[i:i + N]) for i in range(0, len(hourly) - N + 1, N)]
    print(f"   N {N}: blocks {len(meds)}  rms of block median {math.sqrt(sum(m*m for m in meds)/len(meds)):.4f}")

print("\n================ today's three single-frame values")
SA, sdA = res["A"][0], res["A"][1]
allb = [r["b"] for r in A]
for hm, quoted, refq in (("05:32", 0.27, "80.65 (05:49Z connector)"), ("12:09", 0.58, "80.48 (12:28Z connector)"), ("18:17", 0.13, "80.42 (same frame)")):
    t = U("2026-12-24 " + hm)
    for key, R, S in (("A", A, SA), ("B", B, res["B"][0])):
        r = min((q for q in R if q["day"] == "12-24"), key=lambda q: abs(q["ts"] - t))
        print(f"  desk {quoted:+.2f} (ref {refq}) fit {key}: {r['fn']} {Z(r['ts']):%H:%M:%SZ} n={r['n']} c {r['c']:.4f} frame ref {r['ref']:.4f} "
              f"b {r['b']:+.4f}  w {r['w']:.4f}  w*S_day {r['w']*S['12-24'][0]:+.4f}")
w12 = wt(U("2026-12-24 12:09")); mid = w12 * SA["12-24"][0]
for k in (2, 3):
    print(f"  fit A {k}-sd band for a 12:09Z frame: {mid - k*sdA:+.4f} .. {mid + k*sdA:+.4f};  +0.58 inside: {mid - k*sdA <= 0.58 <= mid + k*sdA}  (+0.58 is {(0.58-mid)/sdA:.1f} sd from centre)")
print(f"  observed fit A b over all {len(A)} frames: min {min(allb):+.4f} max {max(allb):+.4f}; frames with b >= 0.58: {sum(b >= 0.58 for b in allb)}")
refs = [p for p in A if p["day"] == "12-24" and U("2026-12-24 11:50") <= p["ts"] <= U("2026-12-24 12:45")]
for r in refs: print(f"    12-24 {Z(r['ts']):%H:%MZ} centre {r['c']:.4f} ref {r['ref']:.4f} b {r['b']:+.4f}")

print("\n================ data checks")
for key, R in (("A", A), ("B", B)):
    top = sorted(R, key=lambda r: -abs(r.get("r", 0)))
    residuals(R); top = sorted(R, key=lambda r: -abs(r["r"]))[:5]
    for r in top:
        print(f"  fit {key} largest |r|: {r['fn']} {Z(r['ts']):%m-%d %H:%MZ} n={r['n']} c {r['c']:.3f} ref {r['ref']:.3f} b {r['b']:+.3f} r {r['r']:+.3f} h {r['h']:.1f}")
o = sorted(A, key=lambda r: r["ts"])
print(f"  frames where ref is identical to the previous fitted frame's ref (fit A): {sum(a['ref'] == b['ref'] and a['day'] == b['day'] for a, b in zip(o, o[1:]))} of {len(o)}")
g = [(b["ts"] - a["ts"]) / 60 for a, b in zip(o, o[1:]) if a["day"] == b["day"]]
print(f"  within-session spacing minutes: median {st.median(g):.1f} min {min(g):.1f} max {max(g):.1f}")

print("\nSUMMARY")
print("1. WTI basis noise, 151 perp-open frames 12-21..12-24: within-session sd(r) $0.065 (robust 0.052); rho 30 min +0.03, 1 h -0.06: white within a session, about 2 independent frames per hour. 2-3 rung fits 0.104 (n 8) vs 4+ 0.061 (n 143); bot-style fit 0.061 (n 23) vs 0.064 (n 128).")
print("2. SE of the applied shift, fits kept at w .10 and applied at w .25: N 4/8/12/24 = 0.101/0.072/0.058/0.041 (same w: 0.041/0.029/0.023/0.017). Against 0.19 it clears 2 SE from N = 5, so 8 is enough for that; a 0.08 (2c) resolution needs N = 26, more than the 24 kept.")
print("3. Those SEs are within-session only: 12-21 and 12-22 sit 0.04-0.05 below the 12-23/24 roll line; such an offset moves a .10->.25 shift by about 0.11 and more fits in one session do not remove it. Kept fits should span >= 2 sessions; four sessions cannot size this.")
print("4. +0.58 is not in the band (0 of 151 frames; observed -0.20..+0.26): it was a 12:09Z ladder against a 12:28Z ref, same frame +0.071. +0.27 was also cross-time (same frame 05:32Z +0.014); +0.13 is +0.11 same frame (n 3 rungs).")
