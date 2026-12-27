#!/usr/bin/env python3 -I
"""p3-quiet-day-2026-12-27: does the movement of the KXNATGASD ladder's own centre earlier the same day (relative to the
ladder's quoted width) predict how far the print lands from the centre at ~1 h, and does the P3-03 cell pay more on quiet
days?  Implements p3-quiet-day-2026-12-27.prereg.txt (read it first). Read only. From the repo root:
    python3 -I research/notes/p3-quiet-day-2026-12-27.py > research/notes/p3-quiet-day-2026-12-27.out.txt
History frames are Kalshi's hourly candles: closing best bid and ask of the hour, one quote an hour, sizes unknown (0)."""
import sys, math, pathlib, random, statistics, collections, time
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import cell
from engine import panel
D = str(ROOT / "data")
SERIES = "KXNATGASD"
SEED = 20261227
B = 20000
prints = panel.prints(D)
results = cell.binary(panel.outcomes(D))

# ---------------------------------------------------------------- estimator (the centre script's, unchanged)
def qs(pts, q):
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= q >= p1 and p0 > p1:
            return k0 + (k1 - k0) * (p0 - q) / (p0 - p1)
    return None

def fit(rows):
    pts = sorted((r["k"], (r["yb"] + r["ya"]) / 2) for r in rows if round((r["ya"] - r["yb"]) * 100, 6) <= 5.0 + 1e-9)
    out, lo = [], 1.0
    for k, p in pts:
        lo = min(lo, p); out.append((k, lo))
    if len(out) < 5:
        return None
    med = qs(out, .5)
    if med is None:
        return None
    a, b = qs(out, .75), qs(out, .25)
    return med, ((b - a) / 1.349 if a is not None and b is not None and b > a else None)

def collect(frames):
    ev = collections.defaultdict(list)
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]; per = collections.defaultdict(list); cl = {}
        for m in fr.get("markets") or []:
            if m.get("series") != SERIES:
                continue
            c = m.get("close")
            if not c or c <= ts:
                continue
            s = m.get("strike") or {}
            if s.get("type") != "greater":
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0 < yb < ya < 1:
                continue
            f = m.get("fee") or []
            per[m["event"]].append({"id": m["id"], "k": s["floor"], "yb": yb, "ya": ya,
                                    "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0})
            cl[m["event"]] = c
        for e, rows in per.items():
            ev[e].append({"h": (cl[e] - ts) / 3600.0, "ts": ts, "rows": rows, "close": cl[e]})
    return ev

def pick(fl, k, tol=0.3):
    c = [f for f in fl if abs(f["h"] - k) <= tol]
    return min(c, key=lambda f: abs(f["h"] - k)) if c else None

# ---------------------------------------------------------------- statistics
def ranks(x):
    order = sorted(range(len(x)), key=lambda i: x[i]); r = [0.0] * len(x); i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and x[order[j + 1]] == x[order[i]]:
            j += 1
        for t in range(i, j + 1):
            r[order[t]] = (i + j) / 2.0 + 1.0
        i = j + 1
    return r

def pearson(a, b):
    ma, mb = statistics.fmean(a), statistics.fmean(b)
    sa = math.sqrt(sum((x - ma) ** 2 for x in a)); sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb) if sa > 0 and sb > 0 else float("nan")

def spearman(x, y):
    return pearson(ranks(x), ranks(y))

def perm_rho(x, y, seed, b=B):
    rng = random.Random(seed); obs = spearman(x, y); ry = list(y); cnt = cnt2 = 0
    for _ in range(b):
        rng.shuffle(ry)
        r_ = spearman(x, ry)
        if r_ >= obs - 1e-12:
            cnt += 1
        if abs(r_) >= abs(obs) - 1e-12:
            cnt2 += 1
    return obs, (cnt + 1) / (b + 1), (cnt2 + 1) / (b + 1)

def fisher(rho, n):
    se = math.sqrt(1.06 / (n - 3)); z = math.atanh(rho)
    return math.tanh(z - 1.96 * se), math.tanh(z + 1.96 * se), se

def tstat(xs):
    if len(xs) < 3:
        return None
    sd = statistics.stdev(xs)
    return statistics.fmean(xs) / (sd / math.sqrt(len(xs))) if sd > 0 else None

def f(x, spec="{:+.3f}"):
    return "n/a" if x is None else spec.format(x)

# ---------------------------------------------------------------- build the sample
hist = collect(panel.history_frames(D)); rec = collect(panel.frames(D))
both = sorted(set(hist) & set(rec))
src, srcname = {}, {}
for e in rec:
    src[e] = rec[e]; srcname[e] = "recorded"
for e in hist:
    src[e] = hist[e]; srcname[e] = "history"     # history wins for an event in both sources
print("P3 quiet-day study (prereg p3-quiet-day-2026-12-27.prereg.txt). Series", SERIES)
print("Frames: history = hourly candle closes (closing bid/ask of the hour, size unknown); recorded = engine frames (~30 min, real size).")
print(f"events with a two-sided 'greater' ladder: history {len(hist)}, recorded {len(rec)}, in both {len(both)} (dedupe: history frames only for those)")

ev_rows, funnel = [], collections.Counter()
for e in sorted(src, key=lambda e: src[e][0]["close"]):
    fl = src[e]
    if e not in prints:
        funnel["no settlement print"] += 1; continue
    funnel["has a print"] += 1
    f1s = [x for x in fl if 0.5 <= x["h"] <= 1.5]
    if not f1s:
        funnel["no frame 0.5-1.5 h"] += 1; continue
    d1 = max(f1s, key=lambda x: x["ts"]); F1 = fit(d1["rows"])
    if F1 is None or F1[1] is None:
        funnel["no centre/sd at D1"] += 1; continue
    fr = {k: pick(fl, k) for k in (6, 5, 4, 3, 2)}
    for k, x in fr.items():
        if x is not None:
            assert x["ts"] < d1["ts"], "look-ahead guard"
    F2 = fit(fr[2]["rows"]) if fr[2] else None
    if F2 is None or F2[1] is None:
        funnel["no centre/sd at 2 h"] += 1; continue
    cen = {k: (fit(fr[k]["rows"]) if fr[k] else None) for k in fr}
    ch = []
    for a, b in ((6, 5), (5, 4), (4, 3), (3, 2)):
        if cen[a] is not None and cen[b] is not None:
            dt = fr[a]["h"] - fr[b]["h"]
            ch.append((cen[b][0] - cen[a][0]) / math.sqrt(dt))
    if len(ch) < 3:
        funnel["fewer than 3 hourly centre changes"] += 1; continue
    N = statistics.stdev(ch)
    W2 = F2[1] / math.sqrt(fr[2]["h"])
    pr = prints[e]["v"]
    # P3-03 cell at D1
    nets, hits = [], []
    for r in d1["rows"]:
        pay = results.get(r["id"])
        if pay is None or round((r["ya"] - r["yb"]) * 100, 6) > 5.0 + 1e-9:
            continue
        mid = (r["yb"] + r["ya"]) * 50.0
        if not 10.0 - 1e-9 <= mid < 25.0 - 1e-9:
            continue
        px = 1.0 - r["yb"]
        nets.append(((1.0 - pay) - px - cell.fee_per_contract(px, r["mult"])) * 100.0)
        hits.append(((1.0 - pay) - px - 0.07 * r["mult"] * px * (1 - px)) * 100.0)
    ev_rows.append({"ev": e, "day": cell.day_of(d1["close"]), "src": srcname[e], "h1": d1["h"], "c1": F1[0], "s1": F1[1],
                    "s2": F2[1], "N": N, "W2": W2, "Q": N / W2, "nch": len(ch), "print": pr, "d1": pr - F1[0],
                    "z1": (pr - F1[0]) / F1[1], "net": statistics.fmean(nets) if nets else None,
                    "net_unrounded": statistics.fmean(hits) if hits else None, "rungs": len(nets)})
    funnel["IN SAMPLE (Q and z1 defined)"] += 1
for k, v in sorted(funnel.items()):
    print(f"  funnel: {k}: {v}")
n = len(ev_rows)
days = sorted({r["day"] for r in ev_rows})
assert len(days) == n, "more than one event per close date"
print(f"test-1 sample: {n} events on {len(days)} distinct close days ({days[0]} to {days[-1]}); sources: " +
      ", ".join(f"{k} {v}" for k, v in sorted(collections.Counter(r['src'] for r in ev_rows).items())))
span_weeks = (time.mktime(time.strptime(days[-1], "%Y-%m-%d")) - time.mktime(time.strptime(days[0], "%Y-%m-%d"))) / 86400.0 / 7.0
events_per_week = n / span_weeks
print(f"events per calendar week over the span: {events_per_week:.2f}")

print("\nper-event rows (time order): day src hours-to-close of D1, rungs-in-cell | N ($/sqrt h) W2 ($/sqrt h) Q | s2 s1 | d1 ($) z1 | cell net (c)")
for r in ev_rows:
    print(f"  {r['day']} {r['src']:>8} h1 {r['h1']:.2f} {r['rungs']:>2} | N {r['N']:.4f} W2 {r['W2']:.4f} Q {r['Q']:.3f} nchg {r['nch']} | s2 {r['s2']:.4f} s1 {r['s1']:.4f} | d1 {r['d1']:+.4f} z1 {r['z1']:+.2f} | net {f(r['net'], '{:+.2f}')}")

Qs = [r["Q"] for r in ev_rows]; az = [abs(r["z1"]) for r in ev_rows]
print(f"\nDESCRIPTIVE: Q min {min(Qs):.3f} median {statistics.median(Qs):.3f} max {max(Qs):.3f}; sample rms z1 {math.sqrt(statistics.fmean([r['z1'] ** 2 for r in ev_rows])):.3f}; mean z1 {statistics.fmean([r['z1'] for r in ev_rows]):+.3f}")

# ---------------------------------------------------------------- LOOK 1
print("\n=== LOOK 1: Spearman rho(Q, |z1|), direction pre-declared positive ===")
rho, p1, p1two = perm_rho(Qs, az, SEED)
lo, hi, se = fisher(rho, n)
print(f"n {n}  rho {rho:+.3f}  one-sided permutation p {p1:.4f}, two-sided p {p1two:.4f} (same {B} shuffles, seed {SEED}; the two-sided p was added to the printout after the first run, it is not used by the rule)  95% interval (Fisher, se {se:.3f}) [{lo:+.3f}, {hi:+.3f}]")
k = n // 2
for lab, sl in (("first half", slice(0, k)), ("second half", slice(k, n))):
    xs, ys = Qs[sl], az[sl]
    r_ = spearman(xs, ys)
    print(f"  {lab}: n {len(xs)} ({ev_rows[sl][0]['day']} to {ev_rows[sl][-1]['day']}) rho {r_:+.3f}")
order = sorted(range(n), key=lambda i: (Qs[i], ev_rows[i]["day"]))
print("  rms z1 by Q tercile of this sample (descriptive of the same statistic):")
for t in range(3):
    idx = order[t * n // 3:(t + 1) * n // 3]
    z = [ev_rows[i]["z1"] for i in idx]
    print(f"    tercile {t + 1}: n {len(idx)} Q mean {statistics.fmean([Qs[i] for i in idx]):.3f} rms z1 {math.sqrt(statistics.fmean([x * x for x in z])):.3f} mean |z1| {statistics.fmean([abs(x) for x in z]):.3f}")
print("  power arithmetic (Fisher z with Bonett-Wright se = sqrt(1.06/(n-3)), two-sided 5%):")
se_n = math.sqrt(1.06 / (n - 3))
print(f"    n {n}: se {se_n:.3f}; smallest rho that is significant {math.tanh(1.96 * se_n):.3f}; rho detected with 50% power {math.tanh(1.96 * se_n):.3f}, 80% power {math.tanh((1.96 + 0.8416) * se_n):.3f}")
for r0 in (0.2, 0.3, 0.4, 0.5):
    nn = 3 + 1.06 * ((1.96 + 0.8416) / math.atanh(r0)) ** 2
    print(f"    events needed for 80% power at rho {r0:.1f}: {math.ceil(nn)} in all, {max(0, math.ceil(nn) - n)} more than the {n} here (about {max(0, math.ceil(nn) - n) / events_per_week:.0f} more weeks of listings at {events_per_week:.2f} events a week)")

# ---------------------------------------------------------------- LOOK 2
print("\n=== LOOK 2: P3-03 cell net (cents a contract, per event) by Q tercile ===")
cs = [r for r in ev_rows if r["net"] is not None]
m = len(cs)
cq = [r["Q"] for r in cs]
cord = sorted(range(m), key=lambda i: (cq[i], cs[i]["day"]))
terc = [[cs[i] for i in cord[t * m // 3:(t + 1) * m // 3]] for t in range(3)]
allnet = [r["net"] for r in cs]
print(f"cell events (a rung with YES mid 10-25c, spread <= 5c at D1) {m} on {len({r['day'] for r in cs})} close days; rungs {sum(r['rungs'] for r in cs)}; pooled mean {statistics.fmean(allnet):+.2f}c, t {f(tstat(allnet), '{:.2f}')}, losing events {sum(1 for x in allnet if x < 0)}, worst {min(allnet):+.2f}c")
print(f"  check, unrounded fee 0.07 p (1-p): pooled mean {statistics.fmean([r['net_unrounded'] for r in cs]):+.2f}c")
print(f"  {'tercile':>8} {'n':>3} {'Q mean':>7} {'net mean':>9} {'t':>6} {'losing':>6} {'worst':>8} {'1st half':>9} {'2nd half':>9}")
for t, g in enumerate(terc):
    nets = [r["net"] for r in sorted(g, key=lambda r: r["day"])]
    h = len(nets) // 2
    print(f"  {t + 1:>8} {len(nets):>3} {statistics.fmean([r['Q'] for r in g]):>7.3f} {statistics.fmean(nets):>+9.2f} {f(tstat(nets), '{:.2f}'):>6} {sum(1 for x in nets if x < 0):>6} {min(nets):>+8.2f} {statistics.fmean(nets[:h]):>+9.2f} {statistics.fmean(nets[h:]):>+9.2f}")
print(f"  Q boundaries among the cell events: tercile 1 max {max(r['Q'] for r in terc[0]):.3f}, tercile 2 min {min(r['Q'] for r in terc[1]):.3f} max {max(r['Q'] for r in terc[1]):.3f}, tercile 3 min {min(r['Q'] for r in terc[2]):.3f} max {max(r['Q'] for r in terc[2]):.3f}")
print("  losing events (day, Q, tercile, net):")
for t, g in enumerate(terc):
    for r in g:
        if r["net"] < 0:
            print(f"    {r['day']} Q {r['Q']:.3f} tercile {t + 1} net {r['net']:+.2f}c z1 {r['z1']:+.2f}")
sizes = [len(g) for g in terc]
diff = statistics.fmean([r["net"] for r in terc[0]]) - statistics.fmean([r["net"] for r in terc[2]])
rng = random.Random(SEED + 1); pool = list(allnet); cnt = 0
for _ in range(B):
    rng.shuffle(pool)
    d = statistics.fmean(pool[:sizes[0]]) - statistics.fmean(pool[sizes[0] + sizes[1]:])
    if d >= diff - 1e-12:
        cnt += 1
print(f"  lowest-Q minus highest-Q tercile mean net: {diff:+.2f}c, one-sided permutation p {(cnt + 1) / (B + 1):.4f} ({B} shuffles, seed {SEED + 1})")
sdn = statistics.stdev(allnet)
mde = (1.2816 + 0.8416) * sdn * math.sqrt(1 / sizes[0] + 1 / sizes[2])
print(f"  resolution (post hoc, from the observed sd {sdn:.2f}c of event nets): smallest tercile difference seen with 80% power at one-sided 10%: {mde:.2f}c")
lost = sum(1 for x in allnet if x < 0); ph = lost / m
if 0 < ph < 1:
    p1_, p2_ = ph, ph / 2
    pb = (p1_ + p2_) / 2
    nn = ((1.645 * math.sqrt(2 * pb * (1 - pb)) + 0.8416 * math.sqrt(p1_ * (1 - p1_) + p2_ * (1 - p2_))) / (p1_ - p2_)) ** 2
    print(f"  losing-event rate {lost}/{m} = {ph:.4f}; events per arm needed to see it halve ({p1_:.4f} to {p2_:.4f}) with 80% power, one-sided 5% (normal approximation): {math.ceil(nn)}")
else:
    print(f"  losing-event rate {lost}/{m}: no halving can be sized from it")

# ---------------------------------------------------------------- LOOK 3
print("\n=== LOOK 3: artefact control (no ladder width in either variable) ===")
Ns = [r["N"] for r in ev_rows]; ad = [abs(r["d1"]) for r in ev_rows]
rho3, p3, p3two = perm_rho(Ns, ad, SEED + 2)
lo3, hi3, _ = fisher(rho3, n)
print(f"rho(N, |d1|), raw dollars: n {n} rho {rho3:+.3f}  one-sided permutation p {p3:.4f}, two-sided p {p3two:.4f} (seed {SEED + 2})  95% interval [{lo3:+.3f}, {hi3:+.3f}]")
for lab, sl in (("first half", slice(0, k)), ("second half", slice(k, n))):
    print(f"  {lab}: rho(N, |d1|) {spearman(Ns[sl], ad[sl]):+.3f}")
rw = spearman([r["s2"] for r in ev_rows], [r["s1"] for r in ev_rows])
print(f"rho(s at 2 h, s at 1 h) between the two ladder widths: {rw:+.3f}  (shared-denominator coupling of Look 1)")
print(f"rho(Q, |z1|) from Look 1 {rho:+.3f} against rho(N, |d1|) {rho3:+.3f}")

# ---------------------------------------------------------------- verdict, by the rule fixed in the prereg
print("\n=== VERDICT RULE (prereg) ===")
c1 = rho > 0 and p1 <= 0.05
c2 = rho3 > 0
h_t1 = sorted(terc[0], key=lambda r: r["day"]); hh = len(h_t1) // 2
t1a, t1b = statistics.fmean([r["net"] for r in h_t1[:hh]]), statistics.fmean([r["net"] for r in h_t1[hh:]])
pc = (cnt + 1) / (B + 1)
c3 = diff > 0 and pc <= 0.10 and t1a > 0 and t1b > 0
print(f"(1) Look 1 rho > 0 and one-sided p <= 0.05: {c1}  (rho {rho:+.3f}, p {p1:.4f})")
print(f"(2) Look 3 rho(N, |d1|) > 0: {c2}  (rho {rho3:+.3f})")
print(f"(3) Look 2 lowest-Q net > highest-Q net with one-sided p <= 0.10 and both halves of the lowest tercile > 0: {c3}  (diff {diff:+.2f}c, p {pc:.4f}, halves {t1a:+.2f}c / {t1b:+.2f}c)")
excl = hi < 0.30
print(f"upper end of the 95% interval of Look 1 rho below +0.30: {excl}  ({hi:+.3f})")
if c1 and c2 and c3:
    print("VERDICT: predicts: usable as a filter")
elif excl:
    print("VERDICT: no relation")
else:
    print("VERDICT: unreadable at this n   (held: " + ", ".join(lab for lab, ok in (("(1)", c1), ("(2)", c2), ("(3)", c3)) if ok) + "; did not hold: " + ", ".join(lab for lab, ok in (("(1)", c1), ("(2)", c2), ("(3)", c3)) if not ok) + ")")
print("looks used: 3 of 4 (look 4 unused)")
