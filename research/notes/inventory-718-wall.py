"""INVENTORY-718: how much can the ledger learn about inventory / scheduled-release ladders, and what does it cost to trade them?
Run from the repo root:  python3 research/notes/inventory-718-wall.py        (read-only: data/ is only read, nothing is written)
Parts
 A. fee + spread wall on every two-sided inventory rung of the newest frame (hold to settlement, taker at the ask)
 B. independent settlements per series from 2027-01-01 to 2027-06-30 (nested rungs of one release = ONE bet) and the
    sample a binary hold-to-settlement edge needs (n = (z_a + z_b)^2 p(1-p) / delta^2, one-sided 5%, power 80%)
 C. the same question for a CONTINUOUS scorer of the weekly crude seed (variance of the standardised print) by simulation
 D. dry run of that scorer on the one settled KXEIACRUDEW event the ledger holds (n = 1: shows the code runs, proves nothing)
 E. ledger facts quoted in the idea (KXBARRELS path, KXOILRIGS-26-480 path)
All numbers printed come from the ledger (engine.panel) or arithmetic on the declared inputs below."""
import math, datetime, random, collections, json
from statistics import NormalDist
from engine import panel

DATA = "data"
INV = ("KXEIACRUDEW", "KXSPRLVL", "KXOILRIGS", "KXBARRELS", "KXEIAGASINVM", "KXEIAREFUTILM", "KXEIACRUDEXPM",
       "KXPAGAS", "KXNDKOIL", "KXMARCELLUSGAS", "KXERCOTNORTHM", "KXERCOTHOUM", "KXERCOTWESTM")
N = NormalDist()
utc = datetime.timezone.utc
def hhmm(ts): return datetime.datetime.fromtimestamp(ts, utc).strftime("%m-%d %H:%MZ")
def fee_c(p, C=100):
    """taker fee per contract in cents: ceil(0.07*C*p*(1-p)) dollars to the cent, spread over C contracts"""
    return math.ceil(round(0.07 * C * p * (1 - p) * 100, 9)) / C

# ---------------------------------------------------------------- A
frames = list(panel.frames(DATA, start=datetime.datetime(2026, 12, 19, tzinfo=utc).timestamp()))
last = frames[-1]
print(f"== A. newest frame {hhmm(last['ts'])} ({len(frames)} frames since 12-19; inventory rungs shown only if the recorder kept them)")
print(f"{'rung':44s} {'bid':>5s} {'ask':>5s} {'sprd c':>6s} {'fee c@ask':>9s} {'hurdle c':>8s}  vol24")
rows = []
for m in last["markets"]:
    if m.get("series") in INV:
        yb, ya = m.get("yb"), m.get("ya")
        rows.append((m["id"].replace("K:", ""), yb, ya, m.get("vol24")))
for rid, yb, ya, v in sorted(rows):
    if yb is None or ya is None:
        print(f"{rid:44s} {str(yb):>5s} {str(ya):>5s}   one-sided (no two-sided quote: nothing to hold-to-settle against)   {v}")
        continue
    sp = (ya - yb) * 100
    f = fee_c(ya)
    print(f"{rid:44s} {yb:5.2f} {ya:5.2f} {sp:6.1f} {f:9.2f} {sp/2+f:8.2f}  {v}")
print("hurdle = half the spread (vs the mid) + the taker fee at the ask: the edge versus the MID that a take-and-hold must beat before model error")

# ---------------------------------------------------------------- B
def wednesdays(a, b):
    d = a; out = []
    while d <= b:
        if d.weekday() == 2: out.append(d)
        d += datetime.timedelta(days=1)
    return out
a, b = datetime.date(2027, 1, 1), datetime.date(2027, 6, 30)
wed = wednesdays(a, b)
cal = collections.OrderedDict([
    ("KXEIACRUDEW (weekly crude, one event per print)", (len(wed), "Wednesdays 2027-01-06..06-30; holiday shifts do not change the count; ASSUMES a new event is listed every week (seen: 12-23, 12-30)")),
    ("KXSPRLVL (weekly SPR)", (len(wed), "same calendar; ASSUMES weekly relisting (seen 12-23, 12-30); rungs mostly one-sided")),
    ("KXEIAGASINVM / REFUTILM / CRUDEXPM (monthly EIA first prints)", (6, "Jan-29 .. Jun-30 prints, one per month per series; ONLY the Nov-2026 events are listed today, later months are ASSUMED; three series on the same release dates are correlated, not 3x")),
    ("KXOILRIGS-26", (1, "one settlement (final 2026 print, 12-30)")),
    ("KXBARRELS-26", (1, "one settlement (October PSM first print, expected 12-31)")),
    ("KXPAGAS / KXNDKOIL / KXMARCELLUSGAS (annual state / STEO ladders)", (3, "one settlement each (2027-02-26, 02-26, 03-31), different numbers")),
    ("KXERCOT*M (monthly power hubs)", (7, "Dec-2026 .. Jun-2027 months; the three hubs of one month move together (one bet); ASSUMES monthly relisting")),
])
print("\n== B. independent settlements available 2027-01-01..2027-06-30 (nested rungs of one release = one bet)")
for k, (n, why) in cal.items():
    print(f"  {n:3d}  {k:68s} {why}")
za, zb = N.inv_cdf(0.95), N.inv_cdf(0.80)
print(f"\nevents needed for a hold-to-settlement edge delta at entry price p (one contract type per event, one-sided 5%, power 80%): n = ({za:.3f}+{zb:.3f})^2 p(1-p)/delta^2")
print("p      " + "".join(f"d={d:>2d}c  " for d in (3, 5, 10, 20)))
for p in (0.05, 0.15, 0.30, 0.50, 0.85):
    print(f"{p:4.2f}  " + "".join(f"{math.ceil((za+zb)**2*p*(1-p)/(d/100)**2):6d}  " for d in (3, 5, 10, 20)))
print("minimum edge (cents/contract) detectable with the events above (p = 0.30 and p = 0.50 entry):")
for n in (1, 3, 6, 7, 26):
    print(f"  n={n:2d}: " + "  ".join(f"p={p:.2f}: {100*(za+zb)*math.sqrt(p*(1-p)/n):5.1f}c" for p in (0.30, 0.50)))

# ---------------------------------------------------------------- C
print("\n== C. continuous scorer of the weekly crude seed: z = (print - seed centre)/seed sd; if the seed is too narrow, Var(z) = (true sd/seed sd)^2")
from scipy.stats import chi2
print("seed sd 3.6 (the live fit, see 113/715) against true pre-API sd 5.2-5.4 (113 section 3: weekly change sd 5.19-5.40); variance ratio r^2:")
for true_sd in (4.4, 5.2, 5.4):
    r2 = (true_sd / 3.6) ** 2
    need = None
    for n in range(2, 200):
        crit = chi2.ppf(0.95, n) / n          # reject if mean(z^2) > crit (one-sided, mean z known = 0)
        power = 1 - chi2.cdf(crit * n / r2, n)
        if power >= 0.80: need = n; break
    print(f"  true sd {true_sd}: ratio of variances {r2:.2f}: events for 80% power at 5%: {need}  (mean(z^2) must exceed {chi2.ppf(0.95, need)/need:.2f})")
print("(the centre is assumed known; a centre bias adds to mean(z^2). 'Print' = the EIA first print, bracketed to 1 Mbbl by the settled rungs.)")

# ---------------------------------------------------------------- D
print("\n== D. dry run on the settled KXEIACRUDEW events in the ledger")
sv = json.load(open("data/meta/settle_values.json"))
oc = panel.outcomes(DATA)
def fit_ladder(ms):
    """least squares in probit space of P(level > K) = 1 - Phi((K-c)/s) on two-sided mids in (0.03, 0.97)"""
    pts = [(m["strike"]["floor"], (m["yb"] + m["ya"]) / 2) for m in ms
           if m.get("yb") is not None and m.get("ya") is not None and 0.03 < (m["yb"] + m["ya"]) / 2 < 0.97 and m["ya"] - m["yb"] <= 0.12]
    if len(pts) < 4: return None
    xs = [k for k, _ in pts]; ys = [N.inv_cdf(1 - p) for _, p in pts]   # (K-c)/s
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx      # 1/s
    c = mx - my / slope
    return c, 1 / slope, len(pts)
for ev, v in sv.items():
    if "KXEIACRUDEW" not in ev: continue
    close = v["close"]
    rungs = [k for k in oc if k.startswith(ev + "-T")]
    ks = sorted(float(k.rsplit("-T", 1)[1]) for k in rungs)
    yes = [k for k in ks if oc[f"{ev}-T{int(k)}"][0] == 1.0]
    print(f"  {ev}: settle value in ledger {v['v']} ; settled rungs {len(ks)}: YES up to T{int(max(yes))}, NO from T{int(max(yes))+1} => print in ({max(yes)}, {max(yes)+1}]")
    evframes = [fr for fr in frames if any(m["id"].startswith(ev) for m in fr["markets"]) and fr["ts"] < close]
    for label, pick in (("last frame >=24 h before close (pre-API seed)", [fr for fr in evframes if close - fr["ts"] >= 24 * 3600]),
                        ("last frame before close", evframes)):
        if not pick: print("   ", label, ": no frame"); continue
        fr = pick[-1]
        ms = [m for m in fr["markets"] if m["id"].startswith(ev)]
        f = fit_ladder(ms)
        if f is None: print("   ", label, f": {hhmm(fr['ts'])} too few two-sided rungs ({len(ms)} rungs)"); continue
        c, s, k = f
        z = (v["v"] - c) / s
        pit = N.cdf(z)
        print(f"    {label}: frame {hhmm(fr['ts'])} ({(close-fr['ts'])/3600:.1f} h before close), {k} rungs, fit centre {c:.2f} sd {s:.2f}; print {v['v']} -> z {z:+.2f}, PIT {pit:.2f}")

# ---------------------------------------------------------------- E
print("\n== E. ledger facts quoted in the idea")
def path(sid, strike_ids, pts_h):
    base = datetime.datetime(2026, 12, 20, tzinfo=utc).timestamp()
    for sid_ in strike_ids:
        xs = []
        for fr in frames:
            for m in fr["markets"]:
                if m["id"] == sid_ and m.get("yb") is not None and m.get("ya") is not None:
                    xs.append((fr["ts"], (m["yb"] + m["ya"]) / 2, m["yb"], m["ya"]))
        out = []
        for h in pts_h:
            t = base + h * 3600
            c = min(xs, key=lambda r: abs(r[0] - t))
            out.append(f"{hhmm(c[0])} mid {c[1]:.3f} ({c[2]:.2f}/{c[3]:.2f})" if abs(c[0] - t) < 6 * 3600 else f"{hhmm(t)} no frame within 6 h")
        print(" ", sid_.replace("K:", ""), "|", " | ".join(out))
path("b", ["K:KXBARRELS-26-14.00", "K:KXBARRELS-26-14.10"], [0, 60, 132, 210])
path("r", ["K:KXOILRIGS-26-480"], [0, 132, 210])

# ---------------------------------------------------------------- F (not a new claim: the decision-time number INVENTORY-706 asked for)
import re
src = open("research/notes/inventory-706-oilrigs-2026-12-22.py").read()
blocks = re.findall(r'y2[56]\s*=\s*"""(.*?)"""', src, re.S)
def parse(s):
    out = []
    for ln in s.strip().splitlines():
        d, l, c = ln.split(); out.append((d, int(l), int(c)))
    return out[::-1]
rows_ = parse(blocks[0]) + parse(blocks[1])
lv = [r[1] for r in rows_]
bad = {i for i in range(1, len(rows_)) if lv[i] - lv[i - 1] != rows_[i][2]}
d = [(rows_[i][0], lv[i] - lv[i - 1]) for i in range(1, len(rows_)) if i not in bad]
mean = lambda x: sum(x) / len(x)
sd = lambda x: math.sqrt(sum((v - mean(x)) ** 2 for v in x) / (len(x) - 1))
allc = [x for _, x in d]; c26 = [x for t, x in d if t.endswith("2026")]
print("\n== F. KXOILRIGS-26-480 after the 12-23 print (oil rigs 477, +1: boereport 12-23, opened by this author); the last 2026 print needs a change >= +3")
print(f"  weekly changes (AOGR series copied from the INVENTORY-706 script, one inconsistent 2025 week dropped): all n={len(allc)} mean {mean(allc):+.2f} sd {sd(allc):.2f}; 2026 n={len(c26)} mean {mean(c26):+.2f} sd {sd(c26):.2f}")
print(f"  empirical P(change >= +3): all {sum(x>=3 for x in allc)}/{len(allc)} = {mean([x>=3 for x in allc]):.3f}; 2026 {sum(x>=3 for x in c26)}/{len(c26)} = {mean([x>=3 for x in c26]):.3f}; last 13 weeks {sum(x>=3 for x in allc[-13:])}/13")
hol = [(t, x) for t, x in d if t.startswith("12/2") or t.startswith("12/3")]
print("  Dec 20-31 prints in the series:", hol)
for name, mu, s in (("zero drift, 2026 sd", 0, sd(c26)), ("zero drift, all sd", 0, sd(allc)), ("2026 mean drift, 2026 sd", mean(c26), sd(c26)), ("half of 13-week drift (+0.9/wk)", 0.92, sd(c26))):
    print(f"  normal fair P(>= +3) {name:34s}: {1-N.cdf((2.5-mu)/s):.3f}")
ask, bid = 0.16, 0.15
print(f"  ladder: YES 480 bid {bid} / ask {ask}; taker fee at the ask {fee_c(ask):.2f}c => break-even fair {ask+fee_c(ask)/100:.4f}; NO side (hit the 0.15 bid) cost 0.85 + fee {fee_c(0.85):.2f}c => break-even P(YES) {1-0.85-fee_c(0.85)/100:.4f}")
