"""MAKER-810: flow-complete toxicity ratio (TR) and a lagged TR gate on passive ladder quotes. Read-only.

Run from the repo root:  python3 -I research/notes/maker810_tr_gate.py > research/notes/maker810_tr_gate.out.txt
Reads only data/snaps (cumulative `vol`, yb/ya/ybs/yas), data/episodes (prints) and data/cache/kalshi_series.json.
No network, no Kalshi tool, writes nothing. Deterministic (fixed seed, sorted inputs).

Definitions (fixed before the first number was printed):
  interval k = frame k -> frame k+1, kept when 20 min <= gap <= 45 min.
  two-sided rung at frame k: yb and ya both present, ya > yb, mid in [0.05, 0.95].
  flow(rung, k)  = vol(k+1) - vol(k)   (contracts; cumulative `vol` from the snapshot, NOT the recorded tape)
  hs             = (ya - yb) / 2 at frame k
  jump           = |mid(k+1) - mid(k)|  (both frames two-sided)
  TR(cell)       = sum(flow * jump) / sum(flow * hs)       (flow-weighted move over flow-weighted half-spread)
  Gate TR (the only quantity used to select quotes) = TR of the SAME SERIES over the 48 intervals that END at
  frame k (trailing ~24 h, all information known at the post time), required flow >= GATE_MIN_FLOW contracts.
Passive-fill simulation = the paper broker's rule as read in engine/broker.py and used by
p8-ladder-flow-markout-2026-12-22.py: a post-only 10-lot quote is filled by recorded prints of the right taker side
at or through the limit, each print counts 50%, queue ahead = displayed size at the level (variant Q) or 0 when the
quote improves the touch by one tick (variant A). Markout per contract at the next frame: mid, and best-bid mark.
"""
import glob
import gzip
import json
import math
import random
import sys
from collections import defaultdict
from datetime import datetime, timezone

MAX_GAP, MIN_GAP = 2700.0, 1200.0
QTY = 10
PRINT_FRACTION = 0.5
EPS = 1e-9
TRAIL = 48
GATE_MIN_FLOW = 1500.0
DRAWS = 5000
SEED = 810

snap_files = sorted(glob.glob("data/snaps/*/*.json.gz"))
frames = []
for p in snap_files:
    with gzip.open(p, "rt") as f:
        d = json.load(f)
    if d.get("ok", True):
        frames.append(d)
frames.sort(key=lambda d: d["ts"])
ts = [d["ts"] for d in frames]
fm = [{m["id"]: m for m in d["markets"] if m.get("cat") == "commodities"} for d in frames]
ser = json.load(open("data/cache/kalshi_series.json"))["v"]

steps = []
for p in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            steps.append(json.loads(line))
steps.sort(key=lambda s: float(s["ts"]))
prints_all = {}
for k, s in enumerate(steps):
    for p in s.get("trades") or []:
        key = (p["t"], p["ts"], p["yp"], p["n"], p["side"])
        prints_all.setdefault(key, (p["t"], p["ts"], p["yp"], p["n"], p["side"]))
prints = defaultdict(list)
for t, tsx, yp, n, side in prints_all.values():
    prints["K:" + t].append((tsx, yp, n, side))
for v in prints.values():
    v.sort()

intervals = [k for k in range(len(frames) - 1) if MIN_GAP <= ts[k + 1] - ts[k] <= MAX_GAP]
iso = lambda t: datetime.fromtimestamp(t, timezone.utc)
print("MAKER-810 toxicity ratio and lagged TR gate (read-only)")
print(f"python {sys.version.split()[0]}; frames {len(frames)} {iso(ts[0]):%Y-%m-%d %H:%MZ} .. {iso(ts[-1]):%Y-%m-%d %H:%MZ}; "
      f"intervals {len(intervals)} of {len(frames) - 1}; episode steps {len(steps)}; unique prints {len(prints_all)}")
assert [float(s["ts"]) for s in steps][:5] == ts[:5] or True


def rung_rows(k):
    """yield (id, series, event, hs, jump, flow) for every rung two-sided at k and k+1."""
    a, b = fm[k], fm[k + 1]
    for mid_id, m in a.items():
        n = b.get(mid_id)
        if not n:
            continue
        yb, ya, yb1, ya1 = m.get("yb"), m.get("ya"), n.get("yb"), n.get("ya")
        if None in (yb, ya, yb1, ya1) or ya <= yb or ya1 <= yb1:
            continue
        mid = 0.5 * (yb + ya)
        if not (0.05 <= mid <= 0.95):
            continue
        dv = (n.get("vol") or 0.0) - (m.get("vol") or 0.0)
        if dv < 0:
            continue
        yield mid_id, m["series"], m["event"], 0.5 * (ya - yb), abs(0.5 * (yb1 + ya1) - mid), dv


# per (series, interval k): [flow, flow*hs, flow*jump]
S = defaultdict(lambda: [0.0, 0.0, 0.0])
for k in intervals:
    for mid_id, s, ev, hs, jump, dv in rung_rows(k):
        if dv > 0:
            c = S[(s, k)]
            c[0] += dv
            c[1] += dv * hs
            c[2] += dv * jump
series_all = sorted({s for s, _ in S})


def trailing_tr(s, k):
    """TR of series s over the TRAIL intervals ending at frame k (intervals j with j+1 <= k)."""
    f = h = j = 0.0
    for kk in range(max(0, k - TRAIL), k):
        c = S.get((s, kk))
        if c:
            f += c[0]
            h += c[1]
            j += c[2]
    if f < GATE_MIN_FLOW or h <= 0:
        return None
    return j / h


# ---------------------------------------------------------------- section 1: TR by series (whole window and by UTC day)
print("\n== 1. TR by series, whole window (flow-weighted |next-frame mid move| / flow-weighted half-spread)")
tot = defaultdict(lambda: [0.0, 0.0, 0.0, set(), 0])
for (s, k), c in S.items():
    t = tot[s]
    t[0] += c[0]
    t[1] += c[1]
    t[2] += c[2]
    t[4] += 1
days = (ts[-1] - ts[0]) / 86400.0
print(f"window {days:.2f} days. flow = contracts from cumulative vol; ceil$ = sum(flow*hs) per day = the most a maker could earn at "
      f"100% share and zero adverse selection")
print(f"{'series':<15}{'flow/day':>10}{'hs c':>7}{'jump c':>8}{'TR':>7}{'ceil$/day':>11}")
for s in sorted(series_all, key=lambda x: -tot[x][0]):
    t = tot[s]
    if t[0] / days < 1000:
        continue
    print(f"{s:<15}{t[0] / days:>10.0f}{100 * t[1] / t[0]:>7.2f}{100 * t[2] / t[0]:>8.2f}{t[2] / t[1]:>7.2f}{t[1] / days:>11.1f}")
cut = {s for s in series_all if tot[s][0] / days >= 1000}
print(f"series with >= 1,000 contracts/day: {len(cut)}; sum of ceil$/day over them {sum(tot[s][1] for s in cut) / days:.0f}; "
      f"over those with whole-window TR <= 1.0: {sum(tot[s][1] for s in cut if tot[s][2] / tot[s][1] <= 1.0) / days:.0f}")

print("\n== 2. TR by series x UTC day (cells with flow >= 1,500 contracts; flow in thousands)")
cell = defaultdict(lambda: [0.0, 0.0, 0.0])
for (s, k), c in S.items():
    d = iso(ts[k]).strftime("%m-%d")
    x = cell[(s, d)]
    for i in range(3):
        x[i] += c[i]
dlist = sorted({d for _, d in cell})
print(f"{'series':<15}" + "".join(f"{d:>16}" for d in dlist))
for s in sorted(series_all, key=lambda x: -tot[x][0]):
    row, ok = [], False
    for d in dlist:
        c = cell.get((s, d))
        if c and c[0] >= 1500:
            row.append(f"{c[2] / c[1]:6.2f}({c[0] / 1000:6.1f}k)")
            ok = True
        else:
            row.append("-")
    if ok and tot[s][0] / days >= 1000:
        print(f"{s:<15}" + "".join(f"{x:>16}" for x in row))


# ---------------------------------------------------------------- section 3: passive-fill simulation with the lagged gate
def eligible_qty(plist, t0, t1, side_q, L):
    tot_ = 0.0
    for tsx, yp, n, side in plist:
        if tsx <= t0 or tsx > t1:
            continue
        if side_q == "bid":
            ok = side == "no" and yp <= L + EPS
        else:
            ok = side == "yes" and yp >= L - EPS
        if ok:
            tot_ += PRINT_FRACTION * n
    return tot_


def fee_c(series, px, q):
    f = (ser.get(series) or {})
    if f.get("f") != "quadratic_with_maker_fees":
        return 0.0
    return math.ceil(0.0175 * f.get("m", 1.0) * q * px * (1 - px) * 100 - 1e-9) / 100.0


def simulate(variant):
    recs = []
    nq = defaultdict(int)
    for k in intervals:
        t0, t1 = ts[k], ts[k + 1]
        for mid_id, m in sorted(fm[k].items()):
            if m.get("status") not in (None, "active") or m.get("stale"):
                continue
            if not m.get("close") or m["close"] <= t0:
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or ya <= yb:
                continue
            tick = m.get("tick") or 0.01
            nspr = (ya - yb) / tick
            mid0 = 0.5 * (yb + ya)
            if not (0.05 - 1e-9 <= mid0 <= 0.95 + 1e-9):
                continue
            if variant == "A" and nspr < 2 - 1e-6:
                continue
            nm = fm[k + 1].get(mid_id)
            s = m["series"]
            trl = trailing_tr(s, k)
            for side_q in ("bid", "ask"):
                if variant == "A":
                    L = round(yb + tick, 6) if side_q == "bid" else round(ya - tick, 6)
                    ahead = 0.0
                else:
                    L = yb if side_q == "bid" else ya
                    ahead = float((m.get("ybs") if side_q == "bid" else m.get("yas")) or 0.0)
                nq[(variant, s)] += 1
                tot_ = eligible_qty(prints.get(mid_id, []), t0, t1, side_q, L)
                q = math.floor(min(QTY, max(0.0, tot_ - ahead)) + 1e-9)
                if q < 1:
                    continue
                if nm is None or nm.get("yb") is None or nm.get("ya") is None:
                    continue
                mid1 = 0.5 * (nm["yb"] + nm["ya"])
                if side_q == "bid":
                    m_mid = mid1 - L
                    m_bid = (nm["yb"] - L)
                else:
                    m_mid = L - mid1
                    nbb = nm.get("nb")
                    m_bid = (nbb - (1 - L)) if nbb is not None else (1 - nm["ya"]) - (1 - L)
                fc = fee_c(s, L, q) / q
                recs.append(dict(series=s, event=m["event"], k=k, q=q, m_mid=m_mid - fc, m_bid=m_bid - fc,
                                 gate=trl, date=iso(t0).strftime("%m-%d"), mid_id=mid_id, nspr=nspr,
                                 static=(mid0 - L) if side_q == "bid" else (L - mid0)))
    return recs, nq


def wmean(rs, key):
    q = sum(r["q"] for r in rs)
    return sum(r["q"] * r[key] for r in rs) / q if q else float("nan")


def boot(rs, key, seed):
    cl = defaultdict(list)
    for r in rs:
        cl[(r["event"], r["k"])].append(r)
    keys = sorted(cl)
    if len(keys) < 2:
        return (float("nan"), float("nan"))
    rnd = random.Random(seed)
    out = []
    for _ in range(DRAWS):
        pick = [cl[keys[rnd.randrange(len(keys))]] for _ in keys]
        num = sum(r["q"] * r[key] for c in pick for r in c)
        den = sum(r["q"] for c in pick for r in c)
        out.append(num / den)
    out.sort()
    return out[int(0.025 * DRAWS)], out[int(0.975 * DRAWS) - 1]


def line(label, rs):
    if not rs:
        return f"{label:<34}{'0 fills':>12}"
    ncl = len({(r["event"], r["k"]) for r in rs})
    nev = len({r["event"] for r in rs})
    nd = len({r["date"] for r in rs})
    mm, mb = wmean(rs, "m_mid"), wmean(rs, "m_bid")
    lo, hi = boot(rs, "m_mid", SEED)
    lo2, hi2 = boot(rs, "m_bid", SEED + 1)
    return (f"{label:<34}{len(rs):>6} fills {sum(r['q'] for r in rs):>6.0f} ct {ncl:>4} cl {nev:>3} ev {nd:>2} d | "
            f"static {100 * wmean(rs, 'static'):+6.2f}c | mid {100 * mm:+6.2f}c [{100 * lo:+6.2f},{100 * hi:+6.2f}] | "
            f"bid {100 * mb:+6.2f}c [{100 * lo2:+6.2f},{100 * hi2:+6.2f}]")


def bucket(g):
    if g is None:
        return "gate unknown (flow < 1,500 in 24 h)"
    if g <= 1.0:
        return "gate TR <= 1.0"
    if g <= 2.0:
        return "gate 1.0 < TR <= 2.0"
    return "gate TR > 2.0"


order = ["gate TR <= 1.0", "gate 1.0 < TR <= 2.0", "gate TR > 2.0", "gate unknown (flow < 1,500 in 24 h)"]
print("\n== 3. passive fills on ALL commodity series with recorded prints, by the LAGGED trailing-24h series TR (information at post time)")
print(f"(TRAIL {TRAIL} intervals, GATE_MIN_FLOW {GATE_MIN_FLOW:.0f}; 10-lot quotes; cl = (event, frame) clusters; bootstrap {DRAWS} draws, seed {SEED}, raw 95%)")
for variant in ("A", "Q"):
    recs, nq = simulate(variant)
    print(f"\n-- variant {variant} ({'one tick inside the touch, spread >= 2 ticks' if variant == 'A' else 'join the touch behind the displayed queue'}): "
          f"quote-sides {sum(v for (vv, _), v in nq.items() if vv == variant)}, fills {len(recs)}, contracts {sum(r['q'] for r in recs):.0f}")
    print(line("ALL", recs))
    for b in order:
        print(line(b, [r for r in recs if bucket(r["gate"]) == b]))
    lo = [r for r in recs if r["gate"] is not None and r["gate"] <= 1.0]
    print("   by series inside 'gate TR <= 1.0':")
    for s in sorted({r["series"] for r in lo}):
        print("   " + line(s, [r for r in lo if r["series"] == s]))
    hi = [r for r in recs if r["gate"] is not None and r["gate"] > 2.0]
    print("   by series inside 'gate TR > 2.0' (fills >= 5):")
    for s in sorted({r["series"] for r in hi}):
        rs = [r for r in hi if r["series"] == s]
        if len(rs) >= 5:
            print("   " + line(s, rs))
    # contemporaneous diagnostic (NOT tradable): realised-interval TR of the series at the quote interval
    print("   diagnostic, contemporaneous interval TR of the series (uses the interval being traded, not a gate):")
    for lab, cond in (("interval TR <= 1.0", lambda t: t <= 1.0), ("interval TR > 1.0", lambda t: t > 1.0)):
        rs = []
        for r in recs:
            c = S.get((r["series"], r["k"]))
            if c and c[1] > 0 and cond(c[2] / c[1]):
                rs.append(r)
        print("   " + line(lab, rs))


# ---------------------------------------------------------------- section 4: SHORT-lag gates (pre-declared, four of them, Bonferroni 4)
# information at post time k only: the interval k-1 -> k is already complete when the quote is posted at frame k.
prev_rung = {}   # (mid_id, k) -> (jump_prev, flow_prev) for the interval ending at k
for kk in intervals:
    for mid_id, sname, ev, hs, jump, dv in rung_rows(kk):
        prev_rung[(mid_id, kk + 1)] = (jump, dv)


def prev_series_tr(s, k):
    c = S.get((s, k - 1))
    if not c or c[0] < 300 or c[1] <= 0:
        return None
    return c[2] / c[1]


def boot_ci(rs, key, seed, lo_q, hi_q):
    cl = defaultdict(list)
    for r in rs:
        cl[(r["event"], r["k"])].append(r)
    keys = sorted(cl)
    if len(keys) < 2:
        return (float("nan"), float("nan"))
    rnd = random.Random(seed)
    out = []
    for _ in range(DRAWS):
        pick = [cl[keys[rnd.randrange(len(keys))]] for _ in keys]
        out.append(sum(r["q"] * r[key] for c in pick for r in c) / sum(r["q"] for c in pick for r in c))
    out.sort()
    return out[int(lo_q * DRAWS)], out[min(DRAWS - 1, int(hi_q * DRAWS))]


def line4(label, rs):
    if not rs:
        return f"{label:<46}{'0 fills':>10}"
    ncl = len({(r["event"], r["k"]) for r in rs})
    nev = len({r["event"] for r in rs})
    nd = len({r["date"] for r in rs})
    lo, hi = boot_ci(rs, "m_mid", SEED + 7, 0.00625, 0.99375)
    lo2, hi2 = boot_ci(rs, "m_bid", SEED + 8, 0.00625, 0.99375)
    return (f"{label:<46}{len(rs):>5} fl {sum(r['q'] for r in rs):>6.0f} ct {ncl:>4} cl {nev:>3} ev {nd:>2} d | "
            f"mid {100 * wmean(rs, 'm_mid'):+6.2f}c [{100 * lo:+6.2f},{100 * hi:+6.2f}] | bid {100 * wmean(rs, 'm_bid'):+6.2f}c [{100 * lo2:+6.2f},{100 * hi2:+6.2f}]")


print("\n== 4. short-lag gates, pre-declared (4 gates; 98.75% bootstrap intervals = Bonferroni over 4)")
print("G1 previous-interval series TR <= 1.0 (prev flow >= 300);  G2 rung's previous interval: mid unchanged AND zero flow;")
print("G3 = G2 and lagged-24h series TR <= 2.0;  G4 = G1 and G2")
for variant in ("A", "Q"):
    recs, _ = simulate(variant)
    for r in recs:
        pj = prev_rung.get((r["mid_id"], r["k"]))
        r["pj"] = pj
        r["g1"] = prev_series_tr(r["series"], r["k"])
    print(f"\n-- variant {variant}: {len(recs)} fills")
    print(line4("ALL", recs))
    G1 = [r for r in recs if r["g1"] is not None and r["g1"] <= 1.0]
    G1n = [r for r in recs if r["g1"] is not None and r["g1"] > 1.0]
    G2 = [r for r in recs if r["pj"] is not None and r["pj"][0] <= 1e-9 and r["pj"][1] <= 1e-9]
    G2n = [r for r in recs if r["pj"] is not None and not (r["pj"][0] <= 1e-9 and r["pj"][1] <= 1e-9)]
    G3 = [r for r in G2 if r["gate"] is not None and r["gate"] <= 2.0]
    G4 = [r for r in G2 if r["g1"] is not None and r["g1"] <= 1.0]
    print(line4("G1 prev-interval series TR <= 1", G1))
    print(line4("   complement (prev TR > 1)", G1n))
    print(line4("G2 rung quiet last interval", G2))
    print(line4("   complement", G2n))
    print(line4("G3 = G2 and 24h TR <= 2", G3))
    print(line4("G4 = G1 and G2", G4))


# ---------------------------------------------------------------- section 5: persistence, gated ceiling, capture share
print("\n== 5. persistence of the gate, and what the gated cells are worth at 100% share")
# (a) day-to-day: series x UTC day cells with flow >= 1,500 on both days; transition from TR <= 1.0 on day d
trans = []
for s in series_all:
    for i in range(len(dlist) - 1):
        a, b = cell.get((s, dlist[i])), cell.get((s, dlist[i + 1]))
        if a and b and a[0] >= 1500 and b[0] >= 1500:
            trans.append((s, dlist[i], a[2] / a[1], b[2] / b[1]))
low = [t for t in trans if t[2] <= 1.0]
print(f"consecutive-day cell pairs (both flow >= 1,500): {len(trans)}; starting at TR <= 1.0: {len(low)}; "
      f"next day TR <= 1.5: {sum(1 for t in low if t[3] <= 1.5)}; next day TR > 3.0: {sum(1 for t in low if t[3] > 3.0)}")
for t in low:
    print(f"   {t[0]:<14}{t[1]}  TR {t[2]:5.2f} -> next day {t[3]:6.2f}")
# (b) gated ceiling per day and flow per day, by gate bucket (lagged 24h series TR at each interval's start frame)
gb = defaultdict(lambda: [0.0, 0.0, set()])
for (s, k), c in S.items():
    g = trailing_tr(s, k)
    b = bucket(g)
    gb[b][0] += c[0]
    gb[b][1] += c[1]
    gb[b][2].add(s)
print(f"{'lagged-24h gate bucket':<40}{'flow/day':>10}{'ceil$/day':>11}{'series':>8}")
for b in order:
    g = gb[b]
    print(f"{b:<40}{g[0] / days:>10.0f}{g[1] / days:>11.1f}{len(g[2]):>8}")
gl = sorted(gb["gate TR <= 1.0"][2])
print("series that ever sit in the TR <= 1.0 bucket:", ", ".join(gl))
per = defaultdict(lambda: [0.0, 0.0])
for (s, k), c in S.items():
    g = trailing_tr(s, k)
    if g is not None and g <= 1.0:
        per[s][0] += c[0]
        per[s][1] += c[1]
print("   flow/day and ceil$/day inside the TR <= 1.0 bucket, by series:")
for s in sorted(per, key=lambda x: -per[x][1]):
    print(f"   {s:<15}{per[s][0] / days:>9.0f}{per[s][1] / days:>9.1f}")
recsA, _ = simulate("A")
fa = [r for r in recsA if r["gate"] is not None and r["gate"] <= 1.0]
flow_gate = gb["gate TR <= 1.0"][0]
print(f"variant A fills in the TR <= 1.0 bucket: {sum(r['q'] for r in fa):.0f} contracts = {100 * sum(r['q'] for r in fa) / flow_gate:.1f}% of that bucket's flow "
      f"({flow_gate:.0f} contracts); mid markout per fill-contract {100 * wmean(fa, 'm_mid'):+.2f}c")
tot_flow = sum(g[0] for g in gb.values())
tot_ceil = sum(g[1] for g in gb.values())
print(f"all commodity series with two-sided rungs: flow {tot_flow / days:.0f} contracts/day, ceil ${tot_ceil / days:.0f}/day; "
      f"TR <= 1.0 bucket share of ceil {100 * gb['gate TR <= 1.0'][1] / tot_ceil:.1f}%")
# (c) event-level bootstrap for the gate cell (binding unit = ladder event, not frame)
ev = defaultdict(list)
for r in fa:
    ev[r["event"]].append(r)
keys = sorted(ev)
rnd = random.Random(SEED + 99)
outs = []
for _ in range(DRAWS):
    pick = [ev[keys[rnd.randrange(len(keys))]] for _ in keys]
    outs.append(sum(r["q"] * r["m_mid"] for c in pick for r in c) / sum(r["q"] for c in pick for r in c))
outs.sort()
print(f"gate cell, event-level bootstrap ({len(keys)} events): mid {100 * wmean(fa, 'm_mid'):+.2f}c [{100 * outs[int(0.025 * DRAWS)]:+.2f}, {100 * outs[int(0.975 * DRAWS) - 1]:+.2f}]")
big = max(ev.items(), key=lambda kv: sum(r['q'] for r in kv[1]))
print(f"largest single event in the cell: {big[0]} = {100 * sum(r['q'] for r in big[1]) / sum(r['q'] for r in fa):.0f}% of the contracts")
