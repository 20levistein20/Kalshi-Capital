#!/usr/bin/env python3
"""P4 research: is there a tradable edge in the KXAAAGASCD<ST> state "change in the daily average" books?

Read-only on data/ (snaps, meta/settled.json, meta/settle_values.json, cache/kalshi_series.json). Stdlib only.
Run from anywhere:  python3 research/notes/code/p4_state_cd_2026-12-25.py > research/notes/p4-state-cd-2026-12-25.out.txt

DESIGN (fixed before looking at any P&L; every choice is printed)
  * Unit of inference = the DATE (settle date D of the market, 'DECnn'). 45 states on one date share a national
    gasoline move, so state-days are not independent. All tests below cluster by date.
  * Clock. T = hours after D 00:00Z. Each CD rung opens D-1 13:00Z (T=-11); bids vanish on ~40% of rungs from T=+2h and the
    books break down at T=+8h (D 08:00Z), when the settlement prints land (section 1e). The calibration table's '72h+' cell uses the placeholder 'close' (D+7
    days 15:00Z), so it is NOT 72h before anything: section 0 shows it is the last two-sided frame before
    settle_ts, mostly at T=+8h or later, the moment the answer is being posted, and for the rest a frame chosen because the rung's quote later vanished. This script instead enters on three fixed
    clocks, one frame per date and clock (the last frame at or before the clock, at most 45 min old):
        A = T-6h (D-1 18:00Z)   B = T0 (D 00:00Z)  [PRIMARY, declared in advance]   C = T+6h (D 06:00Z)
    A has no frame for D=12-20 (the recorder started 12-19 23:36Z) so it has 5 dates.
  * No look-ahead: quotes come only from the clock frame, outcomes only from settled.json / settle_values.json
    and are never used to choose rungs, prices or clocks.
  * Price conventions: YES bid yb, YES ask ya, NO ask = 1-yb (depth ybs), NO bid = 1-ya (depth yas).
    Taker fee = ceil_to_cent(0.07*C*P*(1-P)) (engine.fees.kalshi_fee); maker fee-free for this series.
    Money in cents per contract unless stated.
  * Rules: R1 = two-sided and YES mid <= 10c, buy NO at the NO ask, fee at the 100-lot convention (matches the
    calibration's convention). R2 = any rung with a YES bid <= 10c (bid-only rungs included). R3 = R1 with
    displayed bid depth >= 10 contracts, fee at the real 10-lot size.
"""
import collections
import datetime
import glob
import gzip
import itertools
import json
import math
import pathlib
import re
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from engine.fees import kalshi_fee  # noqa: E402

DATA = ROOT / "data"
BUCKETS = ("LD", "SD", "MC", "SI", "LI")
CLOCKS = (("A", -6.0), ("B", 0.0), ("C", 6.0))
PRIMARY = "B"
TOL_H = 0.75
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365}
ID_RE = re.compile(r"^K:KXAAAGASCD([A-Z]{2})-(\d{2}[A-Z]{3}\d{2})-(LD|SD|MC|SI|LI)$")
EV_RE = re.compile(r"^K:KXAAAGASCD([A-Z]{2})-(\d{2}[A-Z]{3}\d{2})$")
N_CELLS = collections.Counter()      # honest count of every cell this script tests, by family


def d00(tag):
    return datetime.datetime.strptime(tag, "%y%b%d").replace(tzinfo=datetime.timezone.utc).timestamp()


def dstr(tag):
    return datetime.datetime.fromtimestamp(d00(tag), datetime.timezone.utc).strftime("%m-%d")


def hm(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%m-%d %H:%MZ")


def bucket_of(v):
    """Rule text: LD <= -1.5 ; SD (-1.5,-0.5] ; MC (-0.5,0.5) ; SI [0.5,1.5) ; LI >= 1.5 (cents)."""
    v = round(v, 6)
    if v <= -1.5:
        return "LD"
    if v <= -0.5:
        return "SD"
    if v < 0.5:
        return "MC"
    if v < 1.5:
        return "SI"
    return "LI"


def fee_c(px, lot):
    """taker fee in cents per contract for a fill of `lot` contracts at price px (fraction)."""
    return kalshi_fee(px, lot) / lot * 100.0


# ------------------------------------------------------------------------------------------ statistics
def tq(n_dates):
    return T975.get(n_dates - 1, 1.96)


def sign_flip(xs):
    """Exact sign-flip permutation test on date means. Returns (p_two, p_one_greater, min_attainable_two)."""
    n = len(xs)
    obs = sum(xs) / n
    ge2 = ge1 = 0
    for signs in itertools.product((1, -1), repeat=n):
        m = sum(s * x for s, x in zip(signs, xs)) / n
        if abs(m) >= abs(obs) - 1e-12:
            ge2 += 1
        if m >= obs - 1e-12:
            ge1 += 1
    tot = 2 ** n
    return ge2 / tot, ge1 / tot, 2.0 / tot


def sign_test(xs):
    """Exact binomial sign test: (k_pos, k_neg, p_two_sided)."""
    pos = sum(1 for x in xs if x > 1e-12)
    neg = sum(1 for x in xs if x < -1e-12)
    n = pos + neg
    if n == 0:
        return pos, neg, 1.0
    k = max(pos, neg)
    tail = sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
    return pos, neg, min(1.0, 2 * tail)


def summarize(rows, key="v"):
    """rows: dicts with 'date' (cluster), 'ev' (state-date event) and numeric key. Date-clustered summary."""
    by = collections.defaultdict(list)
    for r in rows:
        by[r["date"]].append(r[key])
    dates = sorted(by)
    dm = [sum(by[d]) / len(by[d]) for d in dates]
    n = len(dm)
    out = {"n_obs": len(rows), "n_dates": n, "dates": dates, "date_means": dm,
           "pooled": sum(r[key] for r in rows) / len(rows) if rows else float("nan")}
    out["mean"] = sum(dm) / n if n else float("nan")
    if n >= 2:
        sd = statistics.stdev(dm)
        se = sd / math.sqrt(n)
        out["se"] = se
        out["lo"], out["hi"] = out["mean"] - tq(n) * se, out["mean"] + tq(n) * se
        out["p2"], out["p1"], out["pmin2"] = sign_flip(dm)
        out["kpos"], out["kneg"], out["psign"] = sign_test(dm)
    else:
        out.update(se=float("nan"), lo=float("nan"), hi=float("nan"), p2=float("nan"), p1=float("nan"),
                   pmin2=float("nan"), kpos=0, kneg=0, psign=float("nan"))
    # naive: cluster by state-date event, what the calibration table does
    ev = collections.defaultdict(list)
    for r in rows:
        ev[r["ev"]].append(r[key])
    em = [sum(v) / len(v) for v in ev.values()]
    if len(em) >= 2:
        mu = sum(em) / len(em)
        se_e = math.sqrt(sum((x - mu) ** 2 for x in em) / (len(em) - 1) / len(em))
        out["naive_t"] = mu / se_e if se_e > 1e-12 else float("nan")
        out["n_events"] = len(em)
    else:
        out["naive_t"], out["n_events"] = float("nan"), len(em)
    return out


def f(x, nd=2, plus=True):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "-"
    return ("{:+." + str(nd) + "f}").format(x) if plus else ("{:." + str(nd) + "f}").format(x)


def fmt_sum(s):
    return (f"mean {f(s['mean'])} se {f(s['se'], 2, False)} CI95[{f(s['lo'])},{f(s['hi'])}] "
            f"pos/neg dates {s['kpos']}/{s['kneg']} signflip p2 {f(s['p2'], 3, False)} p1 {f(s['p1'], 3, False)} "
            f"(min attainable p2 {f(s['pmin2'], 3, False)}) | naive state-day t {f(s['naive_t'], 1)} "
            f"over {s['n_events']} events")


def icc_oneway(groups):
    """ICC(1) and design effect for unbalanced one-way groups: list of lists."""
    k = len(groups)
    N = sum(len(g) for g in groups)
    allv = [x for g in groups for x in g]
    gm = sum(allv) / N
    ssb = sum(len(g) * (sum(g) / len(g) - gm) ** 2 for g in groups)
    ssw = sum((x - sum(g) / len(g)) ** 2 for g in groups for x in g)
    msb, msw = ssb / (k - 1), ssw / (N - k)
    n0 = (N - sum(len(g) ** 2 for g in groups) / N) / (k - 1)
    icc = (msb - msw) / (msb + (n0 - 1) * msw)
    return icc, n0, N


def pb_cdf(ps, k):
    """Exact P(hits <= k) for independent Bernoulli(p_i) (Poisson-binomial by dynamic programming)."""
    dist = [1.0]
    for p in ps:
        nd = [0.0] * (len(dist) + 1)
        for i, q in enumerate(dist):
            nd[i] += q * (1 - p)
            nd[i + 1] += q * p
        dist = nd
    return sum(dist[: k + 1])


# ------------------------------------------------------------------------------------------ load
def load():
    settled = json.load(open(DATA / "meta" / "settled.json"))
    sv = json.load(open(DATA / "meta" / "settle_values.json"))
    series_meta = json.load(open(DATA / "cache" / "kalshi_series.json"))["v"]
    frames = []
    for p in sorted(glob.glob(str(DATA / "snaps" / "*" / "*.json.gz"))):
        fr = json.load(gzip.open(p, "rt"))
        if not fr.get("ok"):
            continue
        cd = {}
        for m in fr["markets"]:
            if m["id"].startswith("K:KXAAAGASCD") and ID_RE.match(m["id"]):
                cd[m["id"]] = m
        frames.append((float(fr["ts"]), cd))
    frames.sort(key=lambda x: x[0])
    return settled, sv, series_meta, frames


def universe(settled, sv):
    """Every (state, date, bucket) rung of every settled event, with its outcome. Outcome from settled.json when
    the rung was seen, else derived from the settlement print (settle_values.json 'v')."""
    rungs, ev, mismatch, derived = {}, {}, [], 0
    for eid, x in sorted(sv.items()):
        m = EV_RE.match(eid)
        if not m:
            continue
        st, tag = m.group(1), m.group(2)
        ev[(st, tag)] = x["v"]
        truth = bucket_of(x["v"])
        for b in BUCKETS:
            rid = f"K:KXAAAGASCD{st}-{tag}-{b}"
            if rid in settled:
                pay = settled[rid][0]
                if pay != (1.0 if b == truth else 0.0):
                    mismatch.append((rid, pay, x["v"]))
            else:
                pay = 1.0 if b == truth else 0.0
                derived += 1
            rungs[rid] = {"id": rid, "st": st, "date": tag, "b": b, "hit": pay, "v": x["v"]}
    return rungs, ev, mismatch, derived


def clock_frames(frames, dates):
    """{(date, clock): (ts, cd dict)} - last frame at or before the clock, at most TOL_H old."""
    out = {}
    for tag in dates:
        for name, T in CLOCKS:
            tc = d00(tag) + T * 3600.0
            best = None
            for ts, cd in frames:
                if ts <= tc + 1e-6 and tc - ts <= TOL_H * 3600.0:
                    best = (ts, cd)
            if best:
                out[(tag, name)] = best
    return out


def observe(rungs, cf, name):
    """One record per rung of every date that has a frame at this clock."""
    obs = []
    for rid, r in sorted(rungs.items()):
        key = (r["date"], name)
        if key not in cf:
            continue
        ts, cd = cf[key]
        m = cd.get(rid)
        o = dict(r, ts=ts, ev=f"{r['st']}-{r['date']}", cls="unrecorded", yb=None, ya=None, ybs=0.0, yas=0.0,
                 vol24=0.0, oi=0.0)
        if m is not None:
            yb, ya = m.get("yb"), m.get("ya")
            o.update(yb=yb, ya=ya, ybs=float(m.get("ybs") or 0.0), yas=float(m.get("yas") or 0.0),
                     vol24=float(m.get("vol24") or 0.0), oi=float(m.get("oi") or 0.0))
            if yb is not None and ya is not None:
                o["cls"] = "two_sided" if 0.0 < yb < ya < 1.0 else "crossed_or_zero"
            elif yb is not None:
                o["cls"] = "bid_only"
            elif ya is not None:
                o["cls"] = "ask_only"
            else:
                o["cls"] = "no_quote"
        obs.append(o)
    return obs


def two_sided(o):
    return o["cls"] == "two_sided"


def mid_c(o):
    return round((o["yb"] + o["ya"]) / 2.0 * 100.0, 6)


# ------------------------------------------------------------------------------------------ sections
def sec0_reproduce(rungs):
    print("=" * 100)
    print("0. WHAT THE CALIBRATION TABLE'S '72h+' CD CELL ACTUALLY MEASURES (scripts/calibration.py, imported read-only)")
    import calibration as cal
    obs, info = cal.build_observations(DATA, "KXAAAGASCD")
    print(f"calibration.build_observations: observations {len(obs)} events {len({o['event'] for o in obs})} "
          f"dropped {info['dropped']}")
    horiz = collections.Counter(o["horizon"] for o in obs)
    print("horizon labels of all CD observations:", dict(sorted(horiz.items())))
    Th = collections.Counter()
    for o in obs:
        tag = o["id"].split("-")[1]
        Th[math.floor((o["ts"] - d00(tag)) / 3600.0)] += 1
    print("hours after D 00:00Z of the frame chosen for the '72h+' observation (hour bin: n obs):")
    print("  " + ", ".join(f"{k:+d}h:{v}" for k, v in sorted(Th.items())))
    late = sum(v for k, v in Th.items() if k >= 8)
    print(f"  share chosen at or after T=+8h (when AAA's number is being posted and books empty): "
          f"{late}/{len(obs)} = {late / len(obs):.1%}")
    cell = [o for o in obs if o["horizon"] == "72h+" and o["price"] == "0-10"]
    ev = {o["event"] for o in cell}
    hit = sum(o["hit"] for o in cell) / len(cell)
    yes = sum(o["yes_net"] for o in cell) / len(cell)
    no = sum(o["no_net"] for o in cell) / len(cell)
    mid = sum(o["mid"] for o in cell) / len(cell)
    print(f"pooled CD '72h+' 0-10c cell: obs {len(cell)} state-day events {len(ev)} mid {mid:.2f} hit {hit:.3f} "
          f"YES net {yes:+.2f} NO net {no:+.2f} (cents/contract, fee at 100 lots)")
    cd_dates = collections.Counter(o["id"].split("-")[1] for o in cell)
    print("  by date, n obs:", dict(sorted(cd_dates.items())))
    early = [o for o in cell if o["ts"] <= d00(o["id"].split("-")[1]) + 6 * 3600.0]
    print(f"  of which chosen frame at or before T=+6h: {len(early)} obs; hit "
          f"{(sum(o['hit'] for o in early) / len(early)) if early else float('nan'):.3f}")
    Tcell = sorted((o["ts"] - d00(o["id"].split("-")[1])) / 3600.0 for o in cell)
    print(f"  chosen-frame T (hours after D 00:00Z) in this cell: min {Tcell[0]:+.1f} p25 {Tcell[len(Tcell) // 4]:+.1f} "
          f"median {Tcell[len(Tcell) // 2]:+.1f} p75 {Tcell[3 * len(Tcell) // 4]:+.1f} max {Tcell[-1]:+.1f}")
    for hv in (0.0, 1.0):
        sub = [o for o in obs if o["hit"] == hv]
        Ts = sorted((o["ts"] - d00(o["id"].split("-")[1])) / 3600.0 for o in sub)
        print(f"  all CD observations with hit={hv:.0f}: n {len(sub)} median chosen-frame T {Ts[len(Ts) // 2]:+.2f}h, share at T>=+8h "
              f"{sum(1 for t in Ts if t >= 8) / len(Ts):.1%}")
    print("  (the chosen frame is the rung's LAST two-sided frame before settle_ts: a rung whose bid or ask disappears "
          "early gets an early frame, and quotes disappear as the answer becomes known, so the frame choice itself "
          "depends on the future path of the book)")
    rows = [{"date": o["id"].split("-")[1], "ev": o["event"], "v": o["no_net"]} for o in cell]
    s = summarize(rows, "v")
    print(f"  the same 0-10c cell clustered by DATE (NO net, cents): {fmt_sum(s)}")
    print("  date means: " + " ".join(f"{dstr(d)}:{x:+.2f}" for d, x in zip(s["dates"], s["date_means"])))
    N_CELLS["reproduction"] += 1


def sec1_structure(rungs, evs, mismatch, derived, settled, sv, series_meta, frames):
    print("=" * 100)
    print("1. STRUCTURE")
    dates = sorted({r["date"] for r in rungs.values()}, key=d00)
    print(f"1a. Settled events (state-day) by date, and universe of rungs (5 buckets per event).")
    print(f"settled.json rungs for CD: {sum(1 for k in settled if ID_RE.match(k))}; settle_values CD events: {len(evs)}; "
          f"universe rungs {len(rungs)}; rungs whose result had to be derived from the print (never seen by the "
          f"engine): {derived}; settled.json vs print bucket mismatches: {len(mismatch)} {mismatch[:3]}")
    print("date   events states rungs  frames_with_CD  first CD frame        settle_ts range (UTC)        "
          "mean v  sd v   min v   max v")
    per_date_v = {}
    for tag in dates:
        es = [(st, v) for (st, t), v in sorted(evs.items()) if t == tag]
        vs = [v for _, v in es]
        per_date_v[tag] = vs
        sts = [settled[f"K:KXAAAGASCD{st}-{tag}-{b}"][1] for st, _ in es for b in BUCKETS
               if f"K:KXAAAGASCD{st}-{tag}-{b}" in settled]
        nfr = sum(1 for ts, cd in frames if any(k.endswith("-" + tag + "-" + b) or ("-" + tag + "-") in k for k in cd)
                  ) if False else None
        fr_t = [ts for ts, cd in frames if any(("-" + tag + "-") in k for k in cd)]
        print(f"{dstr(tag)}  {len(es):5d} {len(es):6d} {len(es) * 5:5d}  {len(fr_t):13d}  {hm(min(fr_t)):18s}  "
              f"{hm(min(sts))}..{hm(max(sts))}  {statistics.mean(vs):+6.2f} {statistics.pstdev(vs):5.2f} "
              f"{min(vs):+6.2f} {max(vs):+6.2f}")
    print("largest |print| per date (state, cents): " + "; ".join(
        f"{dstr(tag)} " + ", ".join(f"{st} {v:+.2f}" for st, v in sorted(((st, v) for (st, t), v in evs.items() if t == tag), key=lambda x: -abs(x[1]))[:3])
        for tag in dates))
    print(f"total events {len(evs)} on {len(dates)} dates (unit of inference: {len(dates)} dates)")
    icc, n0, N = icc_oneway([per_date_v[d] for d in dates])
    print(f"ICC of the print v by date (one-way, unbalanced) {icc:.3f}; mean cluster size {n0:.1f}; design effect "
          f"{1 + (n0 - 1) * max(icc, 0):.1f}; effective independent state-days of {N}: "
          f"{N / (1 + (n0 - 1) * max(icc, 0)):.1f}")
    allv = [v for d in dates for v in per_date_v[d]]
    gm = statistics.mean(allv)
    ssb = sum(len(per_date_v[d]) * (statistics.mean(per_date_v[d]) - gm) ** 2 for d in dates)
    sst = sum((v - gm) ** 2 for v in allv)
    print(f"share of total variance of v that is between-date means: {ssb / sst:.1%}")
    print("\n1b. Truth: YES hit rate of each bucket, pooled across states, by date (all settled events, no quote "
          "needed). Count of states in bucket / states:")
    print("date   " + "  ".join(f"{b:>9s}" for b in BUCKETS) + "   national-ish mean v")
    tot = collections.Counter()
    for tag in dates:
        c = collections.Counter(bucket_of(v) for v in per_date_v[tag])
        tot.update(c)
        n = len(per_date_v[tag])
        print(f"{dstr(tag)}  " + "  ".join(f"{c[b]:3d} {c[b] / n:5.1%}" for b in BUCKETS) + f"   {statistics.mean(per_date_v[tag]):+.2f}")
    n = sum(tot.values())
    print("pooled " + "  ".join(f"{tot[b]:3d} {tot[b] / n:5.1%}" for b in BUCKETS))
    dm = {b: [collections.Counter(bucket_of(v) for v in per_date_v[d])[b] / len(per_date_v[d]) for d in dates] for b in BUCKETS}
    print("date-mean hit rate " + "  ".join(f"{b} {statistics.mean(dm[b]):.3f} (min {min(dm[b]):.2f} max {max(dm[b]):.2f})" for b in BUCKETS))
    print("\n1c. Fee: quoted lines and verification.")
    for rel, pats in (("engine/fees.py", (r"TAKER =", r"MAKER =", r"def kalshi_fee", r"maker_applies", r"raw =", r"def fee\(", r"has_maker")),
                      ("engine/fetch.py", (r"maker = set\(", r"m\[\"fee\"\] = \[m\[\"fee\"\]\[0\]")),
                      ("config/fund.json", (r'"taker": 0.07', r'"maker": 0.0175', r'"maker_series"', r'"KXAAAGASM"'))):
        for i, line in enumerate(open(ROOT / rel).read().splitlines(), 1):
            if any(re.search(p, line) for p in pats) and not (rel.startswith("config") and i > 45):
                print(f"  {rel}:{i}: {line.strip()[:150]}")
    fee_arrays = collections.Counter()
    for ts, cd in frames:
        for m in cd.values():
            fee_arrays[tuple(m.get("fee") or [])] += 1
    print("  fee arrays on every CD market record in every frame:", dict(fee_arrays))
    print("  data/cache/kalshi_series.json (GET /series): KXAAAGASCDTX =", series_meta.get("KXAAAGASCDTX"),
          "; KXAAAGASM =", series_meta.get("KXAAAGASM"), "; all 45 CD series share:",
          dict(collections.Counter((v.get("f"), v.get("m")) for k, v in series_meta.items() if re.match(r"^KXAAAGASCD[A-Z]{2}$", k))))
    ms = json.load(open(ROOT / "config" / "fund.json"))["fees"]["maker_series"]
    print("  config fees.maker_series entries starting KXAAAGAS:", [x for x in ms if x.startswith("KXAAAGAS")],
          "; any KXAAAGASCD*:", any(x.startswith("KXAAAGASCD") for x in ms), "-> CD markets keep fee[2]=0: maker fee 0")
    chk = [(p, kalshi_fee(p, 100)) for p in (0.5, 0.97)]
    print(f"  engine check: taker fee for 100 lots at 0.50 = ${chk[0][1]:.2f}, at 0.97 = ${chk[1][1]:.2f}; maker "
          f"(maker_applies False) = ${kalshi_fee(0.5, 100, maker=True, maker_applies=False):.2f}")
    print("  taker fee, cents per contract, by NO-ask price and fill size (rounding up to the cent per fill):")
    print("  NO price   1 lot   5 lots  10 lots  25 lots  100 lots    (YES bid = 1 - NO price)")
    for pn in (0.99, 0.98, 0.97, 0.95, 0.93, 0.90, 0.80, 0.50):
        print(f"  {pn:7.2f}  " + "  ".join(f"{fee_c(pn, q):7.2f}" for q in (1, 5, 10, 25, 100)))


def sec1_clock(frames, rungs):
    print("\n1e. Why the clocks are where they are: book state and information by hour T (hours after D 00:00Z), all frames, all dates, "
          "recorded CD rungs of settled events.")
    print("T-bin   rung-frames  two-sided share  mean spread(c)  Brier of mid vs outcome (two-sided)   share of rung-frames with no bid")
    bins = collections.defaultdict(lambda: [0, 0, 0.0, 0.0, 0])
    for ts, cd in frames:
        for k, m in cd.items():
            r = rungs.get(k)
            if not r:
                continue
            T = math.floor((ts - d00(r["date"])) / 3600.0)
            if T < -11 or T > 10:
                continue
            b = bins[T]
            b[0] += 1
            if m.get("yb") is None:
                b[4] += 1
            if m.get("yb") is not None and m.get("ya") is not None and 0 < m["yb"] < m["ya"] < 1:
                b[1] += 1
                b[2] += ((m["yb"] + m["ya"]) / 2 - r["hit"]) ** 2
                b[3] += (m["ya"] - m["yb"]) * 100
    for T in sorted(bins):
        n, n2, br, sp, nb = bins[T]
        print(f"{T:+4d}h {n:11d} {n2 / n:16.1%} {sp / n2 if n2 else float('nan'):15.1f} {br / n2 if n2 else float('nan'):28.4f} {nb / n:36.1%}")
    print("(a constant 0.2 forecast has Brier 0.16. Bids vanish for ~40% of rungs from T=+2h (02:00Z, 9pm ET) and spreads/Brier blow up at "
          "T=+8h (08:00Z), when settlement prints begin to land. The last healthy two-sided books are around T=-1h..+1h.)")


def sec1_quotes(obs_by_clock):
    print("\n1d. Quotes by bucket at the primary clock B (T0, D 00:00Z), pooled over states and dates. "
          "cents; two-sided rungs only for ask/mid/spread.")
    obs = obs_by_clock[PRIMARY]
    print(f"frames used (date: clock frame): " + "; ".join(
        f"{dstr(t)}: {hm(max(o['ts'] for o in obs if o['date'] == t))}" for t in sorted({o['date'] for o in obs}, key=d00)))
    print("bucket n_rungs  two_sided  bid_only  ask_only  unrecorded |  mean_bid  mean_ask  mean_mid  mean_spread  med_spread | "
          "mean NO-ask  hit(all rungs)  hit(two-sided)")
    for b in BUCKETS:
        rs = [o for o in obs if o["b"] == b]
        ts_ = [o for o in rs if two_sided(o)]
        c = collections.Counter(o["cls"] for o in rs)
        mb = statistics.mean(o["yb"] * 100 for o in ts_)
        ma = statistics.mean(o["ya"] * 100 for o in ts_)
        sp = [(o["ya"] - o["yb"]) * 100 for o in ts_]
        print(f"{b:6s} {len(rs):7d} {c['two_sided']:10d} {c['bid_only']:9d} {c['ask_only']:9d} {c['unrecorded'] + c['no_quote'] + c['crossed_or_zero']:11d} |"
              f" {mb:9.2f} {ma:9.2f} {(mb + ma) / 2:9.2f} {statistics.mean(sp):12.2f} {statistics.median(sp):11.2f} |"
              f" {100 - mb:11.2f} {statistics.mean(o['hit'] for o in rs):15.3f} {statistics.mean(o['hit'] for o in ts_):15.3f}")
    print("\nper date, two-sided rungs: mean mid (cents) vs hit rate of the bucket among those rungs")
    dates = sorted({o["date"] for o in obs}, key=d00)
    print("date   " + "  ".join(f"{b}: mid/hit/n".rjust(18) for b in BUCKETS))
    for t in dates:
        cells = []
        for b in BUCKETS:
            rs = [o for o in obs if o["date"] == t and o["b"] == b and two_sided(o)]
            cells.append((f"{statistics.mean(mid_c(o) for o in rs):5.1f}/{statistics.mean(o['hit'] for o in rs):.2f}/{len(rs):2d}" if rs else "-").rjust(18))
        print(f"{dstr(t)}  " + "  ".join(cells))


def cal_rows(obs, b):
    rows = []
    for o in obs:
        if o["b"] != b or not two_sided(o):
            continue
        mid = mid_c(o)
        half = (o["ya"] - o["yb"]) * 100 / 2
        ya, pn = o["ya"], round(1 - o["yb"], 6)
        yes_net = (o["hit"] - ya) * 100 - fee_c(ya, 100)
        no_net = ((1 - o["hit"]) - pn) * 100 - fee_c(pn, 100)
        rows.append({"date": o["date"], "ev": o["ev"], "cal": (o["hit"] - o["yb"] / 2 - o["ya"] / 2) * 100, "mid": mid,
                     "half": half, "hit": o["hit"], "yes_net": yes_net, "no_net": no_net,
                     "fee_yes": fee_c(ya, 100), "fee_no": fee_c(pn, 100)})
    return rows


def sec2_calibration(obs_by_clock):
    print("=" * 100)
    print("2. POOLED PRICE-VS-FREQUENCY CALIBRATION PER BUCKET, DATE-CLUSTERED (two-sided rungs; touch fill + taker "
          "fee at 100 lots; touch fill = mid +/- half spread)")
    print("cal = hit - mid (cents; + means the bucket happens more than its price: favours buying YES).")
    print("net YES = hit - YES ask - fee ; net NO = (1-hit) - NO ask - fee. Date-mean = equal weight per date.")
    for name, _ in CLOCKS:
        obs = obs_by_clock[name]
        dates = sorted({o["date"] for o in obs}, key=d00)
        tag = "PRIMARY" if name == PRIMARY else "sensitivity"
        print(f"\n-- clock {name} ({tag}); dates {[dstr(d) for d in dates]}")
        for b in BUCKETS:
            rows = cal_rows(obs_by_clock[name], b)
            if not rows:
                continue
            N_CELLS["calibration bucket x clock"] += 1
            sc = summarize(rows, "cal")
            print(f"{b}: n {len(rows)} mid {statistics.mean(r['mid'] for r in rows):.2f} hit {statistics.mean(r['hit'] for r in rows):.3f}"
                  f" half-spread {statistics.mean(r['half'] for r in rows):.2f} fee(YES@ask) {statistics.mean(r['fee_yes'] for r in rows):.2f}"
                  f" fee(NO@ask) {statistics.mean(r['fee_no'] for r in rows):.2f}")
            print(f"   cal            : {fmt_sum(sc)}")
            print(f"   date means cal : " + " ".join(f"{dstr(d)}:{x:+.2f}" for d, x in zip(sc["dates"], sc["date_means"])))
            for side in ("yes_net", "no_net"):
                N_CELLS["calibration net side x clock"] += 1
                s = summarize(rows, side)
                print(f"   {side:8s}      : {fmt_sum(s)}")
                print(f"   date means {side:7s}: " + " ".join(f"{dstr(d)}:{x:+.2f}" for d, x in zip(s["dates"], s["date_means"])))
    # price-band view at the primary clock
    print("\n-- price bands (pooled over buckets), primary clock B: NO-buy net vs YES-buy net, date-clustered")
    obs = obs_by_clock[PRIMARY]
    bands = (("0-10", 0, 10), ("10-25", 10, 25), ("25-50", 25, 50), ("50-75", 50, 75), ("75-100", 75, 100.01))
    for lab, lo, hi in bands:
        rows = []
        for o in obs:
            if not two_sided(o):
                continue
            mid = round(mid_c(o), 6)
            if not (lo <= mid < hi):
                continue
            rr = dict(cal_rows([o], o["b"])[0])
            rows.append(rr)
        if len(rows) < 5:
            continue
        N_CELLS["calibration price band"] += 2
        sc = summarize(rows, "cal")
        sn, sy = summarize(rows, "no_net"), summarize(rows, "yes_net")
        print(f"band {lab:6s} n {len(rows):4d} mid {statistics.mean(r['mid'] for r in rows):5.1f} hit {statistics.mean(r['hit'] for r in rows):.3f} dates {sc['n_dates']}")
        print(f"   cal    : {fmt_sum(sc)}")
        print(f"   NO net : {fmt_sum(sn)}")
        print(f"   YES net: {fmt_sum(sy)}")


def trades_for(obs, rule):
    """Selected trades (buy NO at the NO ask) for a rule from the clock observations."""
    out = []
    for o in obs:
        if o["yb"] is None or o["yb"] <= 0:
            continue
        pn = round(1 - o["yb"], 6)
        if rule == "R1":
            if not (two_sided(o) and mid_c(o) <= 10.0):
                continue
            lot = 100
        elif rule == "R2":
            if o["yb"] > 0.10 + 1e-9:
                continue
            lot = 100
        elif rule == "R3":
            if not (two_sided(o) and mid_c(o) <= 10.0 and o["ybs"] >= 10):
                continue
            lot = 10
        else:
            raise ValueError(rule)
        fee = fee_c(pn, lot)
        gross = (o["yb"] - o["hit"]) * 100.0                  # sell YES at yb: premium minus payout
        out.append(dict(o, rule=rule, pn=pn, fee=fee, gross=gross, v=gross - fee, lot=lot, v_print=o["v"]))
    return out


def sec3_decomposition(obs_by_clock, rungs_global):
    print("=" * 100)
    print("3. 'SELL EVERY RUNG PRICED <= 10c YES (buy NO at the NO ask)': DECOMPOSITION")
    N_RULES = 0
    for name, _ in CLOCKS:
        for rule in ("R1", "R2", "R3"):
            tr = trades_for(obs_by_clock[name], rule)
            if not tr:
                continue
            N_RULES += 1
            N_CELLS["sell-rule x clock"] += 1
            s = summarize(tr, "v")
            sg = summarize(tr, "gross")
            tag = "PRIMARY" if (name == PRIMARY and rule == "R1") else ""
            print(f"\nclock {name} rule {rule} {tag}: trades {len(tr)} on {s['n_dates']} dates, "
                  f"losses (YES hit) {sum(1 for t in tr if t['hit'] == 1)}, avg bid {statistics.mean(t['yb'] * 100 for t in tr):.2f}c, "
                  f"avg fee {statistics.mean(t['fee'] for t in tr):.2f}c")
            print(f"   net/contract: pooled {f(s['pooled'])} | date-clustered {fmt_sum(s)}")
            print(f"   gross/contract (pre-fee): pooled {f(sg['pooled'])} date-mean {f(sg['mean'])} CI95[{f(sg['lo'])},{f(sg['hi'])}] "
                  f"signflip p1 {f(sg['p1'], 3, False)}")
            h = int(sum(t["hit"] for t in tr))
            eb, em = sum(t["yb"] for t in tr), sum((t["yb"] + t["ya"]) / 2 if t["ya"] else t["yb"] for t in tr)
            print(f"   hits observed {h}; expected if each rung is fair at its BID {eb:.1f} (P(hits<={h}) {pb_cdf([t['yb'] for t in tr], h):.3f}), "
                  f"fair at its MID {em:.1f} (P {pb_cdf([(t['yb'] + t['ya']) / 2 if t['ya'] else t['yb'] for t in tr], h):.3f}), "
                  f"fair at its ASK {sum(t['ya'] if t['ya'] else t['yb'] for t in tr):.1f}; "
                  f"independence assumed, which flatters the evidence (states share the day)")
    # detailed primary
    print("\n--- detail: PRIMARY clock B, rule R1 (two-sided, mid <= 10c, fee at 100-lot convention)")
    for rule in ("R1", "R2", "R3"):
        tr = trades_for(obs_by_clock[PRIMARY], rule)
        dates = sorted({t["date"] for t in tr}, key=d00)
        print(f"\nrule {rule}: per date")
        print("date   trades  states  wins  losses  premium_sum  loss_sum  gross_sum  fee_sum  net_sum  net/contract  share_of_total_net  net_if_date_removed(mean/contract)")
        tot_net = sum(t["v"] for t in tr)
        for d in dates:
            ts_ = [t for t in tr if t["date"] == d]
            wins = [t for t in ts_ if t["hit"] == 0]
            loss = [t for t in ts_ if t["hit"] == 1]
            prem = sum(t["yb"] * 100 for t in wins)
            lsum = sum((1 - t["yb"]) * 100 for t in loss)
            gross = sum(t["gross"] for t in ts_)
            fee = sum(t["fee"] for t in ts_)
            net = sum(t["v"] for t in ts_)
            rest = [t for t in tr if t["date"] != d]
            srest = summarize(rest, "v")["mean"] if len({t['date'] for t in rest}) >= 1 else float("nan")
            print(f"{dstr(d)}  {len(ts_):6d} {len({t['st'] for t in ts_}):6d} {len(wins):5d} {len(loss):7d} {prem:12.1f} {lsum:9.1f} {gross:10.1f} {fee:8.1f} {net:8.1f} "
                  f"{net / len(ts_):12.2f} {net / tot_net if tot_net else float('nan'):19.1%} {srest:+.2f}")
        wins = [t for t in tr if t["hit"] == 0]
        loss = [t for t in tr if t["hit"] == 1]
        print(f"TOTAL  {len(tr):6d} {len({t['st'] for t in tr}):6d} {len(wins):5d} {len(loss):7d} {sum(t['yb'] * 100 for t in wins):12.1f} "
              f"{sum((1 - t['yb']) * 100 for t in loss):9.1f} {sum(t['gross'] for t in tr):10.1f} {sum(t['fee'] for t in tr):8.1f} {tot_net:8.1f} "
              f"{tot_net / len(tr):12.2f}   (cents; /100 = $ per 1 lot per rung; x10 for 10 lots)")
        by_b = collections.defaultdict(list)
        for t in tr:
            by_b[t["b"]].append(t)
        print("by bucket sold: " + "; ".join(f"{b}: n {len(by_b[b])} hits {sum(t['hit'] for t in by_b[b]):.0f} net/contract {statistics.mean(t['v'] for t in by_b[b]):+.2f}"
                                              for b in BUCKETS if by_b[b]))
        if rule == "R1":
            print("the losing trades (YES hit on a rung we sold):")
            for t in sorted(loss, key=lambda t: (d00(t["date"]), t["st"], t["b"])):
                print(f"   {dstr(t['date'])} {t['st']} {t['b']} sold at bid {t['yb'] * 100:.0f}c (ask {t['ya'] * 100 if t['ya'] else float('nan'):.0f}c), print v {t['v_print']:+.2f}c, net {t['v']:+.1f}c incl. fee")
    # stress scenarios on primary R1 and R3
    print("\n--- stress: the SAME positions (clock B) if one date's national move had been large. Every state resolves "
          "into one bucket b; trades in bucket b lose (1 - bid) and pay the fee, all other trades win their bid.")
    print("(counterfactual, not an observation; sizes in $ at 10 lots per rung, no depth limit for R1; R3 uses only rungs "
          "with >=10 displayed)")
    for rule in ("R1", "R3"):
        tr = trades_for(obs_by_clock[PRIMARY], rule)
        dates = sorted({t["date"] for t in tr}, key=d00)
        real_total = sum(t["v"] for t in tr) * 10 / 100.0
        print(f"\nrule {rule}: realised total net at 10 lots/rung = ${real_total:+.2f} over {len(dates)} dates "
              f"(mean ${real_total / len(dates):+.2f} per date)")
        print("date   realised$ |  all-LD$   all-SD$   all-MC$   all-SI$   all-LI$ | worst scenario  worst/realised-total | exposure$ (every rung hits)")
        worst_all = 0.0
        for d in dates:
            ts_ = [t for t in tr if t["date"] == d]
            real = sum(t["v"] for t in ts_) * 10 / 100.0
            sc = {}
            for b in BUCKETS:
                sc[b] = sum((-(t["pn"]) * 100 - t["fee"]) if t["b"] == b else (t["yb"] * 100 - t["fee"]) for t in ts_) * 10 / 100.0
            wb = min(sc, key=lambda k: sc[k])
            worst_all = min(worst_all, sc[wb])
            expo = sum(t["pn"] * 10 for t in ts_)
            print(f"{dstr(d)}  {real:+9.2f} | " + " ".join(f"{sc[b]:+9.2f}" for b in BUCKETS) + f" | {wb} {sc[wb]:+9.2f}   {sc[wb] / real_total:+.1f}x | {expo:9.2f}")
        print(f"worst single-date scenario loss ${worst_all:+.2f} vs realised total ${real_total:+.2f}: "
              f"{abs(worst_all) / real_total:.1f} dates' worth of the whole sample's profit" if real_total > 0 else
              f"worst single-date scenario loss ${worst_all:+.2f}; realised total not positive")
        # replay: the REALISED state outcomes of date X applied to the clock-B positions of date Y (same states)
        print(f"replay of realised outcomes (net $ at 10 lots/rung, rule {rule}): rows = whose POSITIONS, columns = whose OUTCOMES"
              f" (diagonal = realised; states missing on the outcome date are skipped)")
        print("positions\\outcomes " + " ".join(f"{dstr(x):>9s}" for x in dates))
        outcome = {(r["st"], r["date"]): r["v"] for r in rungs_global.values()}
        for y in dates:
            line = []
            for x in dates:
                tot = 0.0
                for t in tr:
                    if t["date"] != y:
                        continue
                    if (t["st"], x) not in outcome:
                        continue
                    hitb = bucket_of(outcome[(t["st"], x)]) == t["b"]
                    tot += ((-t["pn"] * 100 - t["fee"]) if hitb else (t["yb"] * 100 - t["fee"])) * 10 / 100.0
                line.append(f"{tot:+9.2f}")
            print(f"{dstr(y):>19s} " + " ".join(line))
    # ICC of the trade P&L by date
    tr = trades_for(obs_by_clock[PRIMARY], "R1")
    groups = [[t["v"] for t in tr if t["date"] == d] for d in sorted({t["date"] for t in tr}, key=d00)]
    icc, n0, N = icc_oneway(groups)
    print(f"\nICC of trade P&L by date (R1, clock B) {icc:.3f}, mean cluster {n0:.1f}: design effect {1 + (n0 - 1) * max(icc, 0):.1f}; "
          f"effective independent trades {N / (1 + (n0 - 1) * max(icc, 0)):.1f} of {N}. CAVEAT: with only 5 losses in 456 trades this ICC "
          f"cannot see tail co-movement; the scenario table above is the relevant measure of date risk.")


def sec4_liquidity(obs_by_clock, frames, rungs, cf):
    print("=" * 100)
    print("4. LIQUIDITY AND SELECTION")
    for name, _ in CLOCKS:
        obs = obs_by_clock[name]
        n = len(obs)
        c = collections.Counter(o["cls"] for o in obs)
        print(f"\nclock {name}: rungs in dates with a frame {n}; " + ", ".join(f"{k} {v} ({v / n:.1%})" for k, v in sorted(c.items())))
    obs = obs_by_clock[PRIMARY]
    n = len(obs)
    print("\nHit rate of rungs by quote class at clock B (the calibration keeps only two_sided):")
    print("class         n    share   hit rate by bucket (n)  LD / SD / MC / SI / LI    overall hit")
    for cls in ("two_sided", "bid_only", "ask_only", "no_quote", "unrecorded", "crossed_or_zero"):
        rs = [o for o in obs if o["cls"] == cls]
        if not rs:
            continue
        parts = []
        for b in BUCKETS:
            bb = [o for o in rs if o["b"] == b]
            parts.append(f"{statistics.mean(o['hit'] for o in bb):.2f}({len(bb)})" if bb else "-")
        print(f"{cls:14s}{len(rs):4d} {len(rs) / n:7.1%}   " + " / ".join(parts) + f"    {statistics.mean(o['hit'] for o in rs):.3f}")
    allh = collections.defaultdict(list)
    for o in obs:
        allh[o["b"]].append(o["hit"])
    ts_h = collections.defaultdict(list)
    for o in obs:
        if two_sided(o):
            ts_h[o["b"]].append(o["hit"])
    print("bucket hit rate: all rungs vs two-sided only (selection effect of dropping one-sided/unrecorded): " +
          "; ".join(f"{b} {statistics.mean(allh[b]):.3f} vs {statistics.mean(ts_h[b]):.3f}" for b in BUCKETS))
    # how much the answer could move
    print("\nBounds on the calibration if the recorded one-sided rungs were included (their missing side is unknown: "
          "ask-only rung -> bid anywhere in [0, ask), mid in [ask/2, ask); bid-only -> ask in (bid, 1], mid in (bid, (bid+1)/2]).")
    print("Unrecorded rungs (no vol24) have no price at all, so they are reported only by hit rate above.")
    print("bucket  recorded(two-sided/ask-only/bid-only)  hit(recorded)  cal two-sided only | cal over all recorded: if prices at the high end .. at the low end")
    for b in BUCKETS:
        rec = [o for o in obs if o["b"] == b and o["cls"] in ("two_sided", "ask_only", "bid_only")]
        ts_ = [o for o in rec if two_sided(o)]
        lo, hi = [], []
        for o in rec:
            if o["cls"] == "two_sided":
                lo.append(mid_c(o))
                hi.append(mid_c(o))
            elif o["cls"] == "ask_only":
                lo.append(o["ya"] * 50.0)
                hi.append(o["ya"] * 100.0)
            else:
                lo.append(o["yb"] * 100.0)
                hi.append((o["yb"] + 1.0) * 50.0)
        hit = statistics.mean(o["hit"] for o in rec) * 100
        c = collections.Counter(o["cls"] for o in rec)
        print(f"{b}: {len(rec)} ({c['two_sided']}/{c['ask_only']}/{c['bid_only']})  hit {hit:.1f}c  cal two-sided {statistics.mean(o['hit'] * 100 - mid_c(o) for o in ts_):+.1f}c | "
              f"{hit - statistics.mean(hi):+.1f}c .. {hit - statistics.mean(lo):+.1f}c")
    # rungs that ever had a two-sided quote
    ever = collections.defaultdict(lambda: [0, 0])
    two_ids = set()
    for ts, cd in frames:
        for k, m in cd.items():
            r = rungs.get(k)
            if r and d00(r["date"]) - 11 * 3600 <= ts <= d00(r["date"]) + 6 * 3600 and m.get("yb") is not None and m.get("ya") is not None:
                two_ids.add(k)
    n_all = len(rungs)
    print(f"\nrungs of the 1325 that EVER showed a two-sided quote between D-1 13:00Z and D 06:00Z: {len(two_ids)} ({len(two_ids) / n_all:.1%}); "
          f"never two-sided: {n_all - len(two_ids)}, of which hit: {sum(rungs[k]['hit'] for k in rungs if k not in two_ids):.0f} "
          f"(hit rate {sum(rungs[k]['hit'] for k in rungs if k not in two_ids) / (n_all - len(two_ids)):.3f} vs {sum(rungs[k]['hit'] for k in two_ids) / len(two_ids):.3f} for the ever-two-sided)")
    # favourite
    print("\nFavourite of each state-day (highest mid among its two-sided rungs at clock B): is the favourite under- or over-priced?")
    byev = collections.defaultdict(list)
    for o in obs:
        if two_sided(o):
            byev[o["ev"]].append(o)
    fav = []
    for ev_, l in sorted(byev.items()):
        o = max(l, key=lambda x: (mid_c(x), x["b"]))
        fav.append(dict(o, n_two=len(l)))
    for lab, sub in (("all favourites", fav), ("favourites from events with all 5 rungs two-sided", [o for o in fav if o["n_two"] == 5])):
        if len(sub) < 5:
            print(f"  {lab}: n {len(sub)} (too few)")
            continue
        rows = []
        for o in sub:
            ya = o["ya"]
            rows.append({"date": o["date"], "ev": o["ev"], "cal": (o["hit"] - (o["yb"] + o["ya"]) / 2) * 100,
                         "yes_net": (o["hit"] - ya) * 100 - fee_c(ya, 100)})
        N_CELLS["favourite"] += 2
        sc, sy = summarize(rows, "cal"), summarize(rows, "yes_net")
        print(f"  {lab}: n {len(sub)} mean mid {statistics.mean(mid_c(o) for o in sub):.1f} hit {statistics.mean(o['hit'] for o in sub):.3f} "
              f"mean spread {statistics.mean((o['ya'] - o['yb']) * 100 for o in sub):.1f}; bucket mix " +
              ", ".join(f"{b} {sum(1 for o in sub if o['b'] == b)}" for b in BUCKETS))
        print(f"    cal    : {fmt_sum(sc)}")
        print(f"    YES net: {fmt_sum(sy)}")
    # depth on the sold side
    print("\nDisplayed depth on the sold side = YES bid size at the best bid (ybs), contracts, for trades each rule would do at clock B:")
    for name, _ in CLOCKS:
        for rule in ("R1", "R2"):
            tr = trades_for(obs_by_clock[name], rule)
            if not tr:
                continue
            dep = sorted(t["ybs"] for t in tr)
            q = lambda p: dep[min(len(dep) - 1, int(p * len(dep)))]
            print(f"clock {name} {rule}: rungs {len(tr)}  depth min {dep[0]:.0f} p25 {q(.25):.0f} median {q(.5):.0f} p75 {q(.75):.0f} max {dep[-1]:.0f}; "
                  f">=10: {sum(1 for d in dep if d >= 10)} ({sum(1 for d in dep if d >= 10) / len(dep):.0%}); >=25: {sum(1 for d in dep if d >= 25)}; "
                  f">=100: {sum(1 for d in dep if d >= 100)}; total contracts displayed {sum(dep):.0f}; "
                  f"contracts if capped at 10 per rung {sum(min(d, 10) for d in dep):.0f}")
    print("\nCapacity at clock B, dollars over all 6 dates (displayed best-bid depth only, no deeper levels are recorded):")
    for rule in ("R1", "R3"):
        tr = trades_for(obs_by_clock[PRIMARY], rule)
        full = sum(t["ybs"] * t["v"] for t in tr) / 100.0
        cap10 = sum(min(t["ybs"], 10) * t["v"] for t in tr) / 100.0
        prem = sum(t["ybs"] * t["yb"] for t in tr)
        risk = sum(t["ybs"] * t["pn"] for t in tr)
        print(f"  {rule}: net at full displayed depth ${full:+.2f}, net at min(depth,10) ${cap10:+.2f} (fees at the stated lot convention), "
              f"premium collected at full depth ${prem:.2f}, capital posted (NO price x depth) ${risk:.0f}, "
              f"per date ${full / 6:+.2f} net on ${risk / 6:.0f} posted")
    print("\nMaker-side diagnostic (NOT a fill model): R1 rungs at clock B, did the rung's cumulative `vol` rise between the clock-B "
          "frame and the clock-C frame (D 06:00Z)? Conditions on the future, so it only shows whether any flow existed.")
    tr = trades_for(obs_by_clock[PRIMARY], "R1")
    flow, noflow = [], []
    for t in tr:
        mC = cf[(t["date"], "C")][1].get(t["id"]) if (t["date"], "C") in cf else None
        mB = cf[(t["date"], PRIMARY)][1].get(t["id"])
        dv = max(0.0, float(mC.get("vol") or 0.0) - float(mB.get("vol") or 0.0)) if mC is not None else 0.0
        (flow if dv > 0 else noflow).append((t, dv))
    print(f"  rungs with volume after the clock: {len(flow)}; contracts traded in them {sum(d for _, d in flow):.0f}; hits {sum(t['hit'] for t, _ in flow):.0f}; "
          f"mean ask of those rungs {statistics.mean(t['ya'] * 100 for t, _ in flow) if flow else float('nan'):.1f}c")
    print(f"  rungs without volume after the clock (or dropped from the C frame): {len(noflow)}; hits {sum(t['hit'] for t, _ in noflow):.0f}; "
          f"mean ask {statistics.mean(t['ya'] * 100 for t, _ in noflow) if noflow else float('nan'):.1f}c")
    print("  by date: " + "; ".join(f"{dstr(d)}: flow {sum(1 for t, _ in flow if t['date'] == d)}/{sum(1 for t, _ in flow + noflow if t['date'] == d)} rungs, "
                                   f"{sum(dv for t, dv in flow if t['date'] == d):.0f} contracts" for d in sorted({t['date'] for t in tr}, key=d00)))
    print("  a fee-free maker selling YES at the ask would earn (ask - hit) on whatever fills; the realised hit rate of the R1 rungs is "
          f"{statistics.mean(t['hit'] for t in tr):.3f} against a mean ask of {statistics.mean(t['ya'] for t in tr):.3f} and mean bid {statistics.mean(t['yb'] for t in tr):.3f}; "
          "who would hit that ask, and with what information, is exactly what the snaps cannot show")
    print("\nDepth by state-date for R1 at clock B (how many states per date have >=10 displayed): ")
    tr = trades_for(obs_by_clock[PRIMARY], "R1")
    for d in sorted({t['date'] for t in tr}, key=d00):
        ts_ = [t for t in tr if t["date"] == d]
        print(f"  {dstr(d)}: {len(ts_)} rungs, {sum(1 for t in ts_ if t['ybs'] >= 10)} with >=10, sum displayed {sum(t['ybs'] for t in ts_):.0f}, "
              f"median vol24 {statistics.median(t['vol24'] for t in ts_):.0f}, median OI {statistics.median(t['oi'] for t in ts_):.0f}")
    # coverage over all frames: share of all rung-frames two-sided between open and T+6h
    print("\nAll frames from D-1 13:00Z to D 06:00Z (rung-frame level), CD rungs recorded (vol24>0 only) vs possible:")
    tot_possible = tot_rec = tot_two = 0
    dates = sorted({r["date"] for r in rungs.values()}, key=d00)
    by_date_rungs = collections.Counter(r["date"] for r in rungs.values())
    for tag in dates:
        fr = [(ts, cd) for ts, cd in frames if d00(tag) - 11 * 3600 <= ts <= d00(tag) + 6 * 3600]
        rec = two = 0
        for ts, cd in fr:
            for k, m in cd.items():
                if ("-" + tag + "-") in k:
                    rec += 1
                    if m.get("yb") is not None and m.get("ya") is not None:
                        two += 1
        poss = len(fr) * by_date_rungs[tag]
        tot_possible += poss
        tot_rec += rec
        tot_two += two
        print(f"  {dstr(tag)}: frames {len(fr)}, rung-frames possible {poss}, recorded {rec} ({rec / poss if poss else 0:.1%}), two-sided {two} ({two / poss if poss else 0:.1%})")
    print(f"  all: possible {tot_possible}, recorded {tot_rec} ({tot_rec / tot_possible:.1%}), two-sided {tot_two} ({tot_two / tot_possible:.1%})")
    N_CELLS["liquidity tables"] += 1


def sec5_summary(obs_by_clock):
    print("=" * 100)
    print("5. CELL COUNT AND THE LIMIT OF THE EVIDENCE")
    n_dates = len({o["date"] for o in obs_by_clock[PRIMARY]})
    print("cells tested by this script, by family:", dict(N_CELLS))
    total = sum(v for k, v in N_CELLS.items() if k not in ("liquidity tables", "reproduction"))
    print(f"total statistical cells: {total}; dates at primary clock: {n_dates}")
    print(f"smallest attainable two-sided exact sign-flip p with {n_dates} dates = {2 / 2 ** n_dates:.4f}; "
          f"Bonferroni threshold for the 10 primary calibration cells = {0.05 / 10:.4f}; "
          f"for all {total} cells = {0.05 / total:.5f}")
    for n in (5, 6):
        print(f"with {n} dates all positive: one-sided exact p under a coin-flip date = {0.5 ** n:.4f}; "
              f"95% one-sided lower confidence bound on P(date profitable) = {0.05 ** (1 / n):.3f}")
    print("dates needed so that an all-positive record gives one-sided p < 0.05/10 (10 cells): "
          f"{math.ceil(math.log(0.005) / math.log(0.5))}; for p < 0.05: {math.ceil(math.log(0.05) / math.log(0.5))}")
    print("a date with no losing trade is the expected outcome of selling longshots whatever the edge: "
          "P(no hit among k independent sold rungs at 3c each) = " +
          ", ".join(f"k={k}: {(0.97 ** k):.2f}" for k in (10, 30, 60, 100)) + " (independence is generous: states are correlated)")


def main():
    settled, sv, series_meta, frames = load()
    rungs, evs, mismatch, derived = universe(settled, sv)
    dates = sorted({r["date"] for r in rungs.values()}, key=d00)
    print(f"P4 KXAAAGASCD research. repo data: frames {len(frames)} ({hm(frames[0][0])} .. {hm(frames[-1][0])}), "
          f"settled markets {len(settled)}, settle_values events {len(sv)}")
    print(f"dates settled: {[dstr(d) for d in dates]}")
    sec0_reproduce(rungs)
    sec1_structure(rungs, evs, mismatch, derived, settled, sv, series_meta, frames)
    cf = clock_frames(frames, dates)
    print("\nclock frames used (one per date and clock):")
    for name, T in CLOCKS:
        print(f"  clock {name} (T{T:+.0f}h): " + "; ".join(f"{dstr(d)}: {hm(cf[(d, name)][0])}" if (d, name) in cf else f"{dstr(d)}: none" for d in dates))
    obs_by_clock = {name: observe(rungs, cf, name) for name, _ in CLOCKS}
    sec1_clock(frames, rungs)
    sec1_quotes(obs_by_clock)
    sec2_calibration(obs_by_clock)
    sec3_decomposition(obs_by_clock, rungs)
    sec4_liquidity(obs_by_clock, frames, rungs, cf)
    sec5_summary(obs_by_clock)


if __name__ == "__main__":
    main()
