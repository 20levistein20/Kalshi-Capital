#!/usr/bin/env python3
"""spreadmr-r-20261227: is the "last hourly quote shoulder" a width error of the whole ladder (shared by the
six daily ladders), a centre error, or natgas only?  Read-only; data/ through engine.panel.

Run from the repo root:   python3 -I research/notes/spreadmr-r-20261227-width.py > research/notes/spreadmr-r-20261227-width.out.txt

Data: Kalshi's hourly candle history (one CLOSING quote an hour, sizes unknown, only hours with a trade) scored
against panel.outcomes / panel.prints; recorded frames (real depth) apart. Deterministic (seed 7).
Sections:  1 PIT / width by series and horizon   2 matched events 2h vs 1h   3 grid check   4 both-wings cell vs the
calibrated null   5 ladder centre vs perp centre   6 weekly coverage   7 recorded books
"""
import importlib, math, random, statistics, collections, sys, pathlib, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
L = importlib.import_module("spreadmr-r-20261227-lib")
import numpy as np

rng = random.Random(7)
res = L.binary(L.panel.outcomes(L.DATA))
pr = L.panel.prints(L.DATA)
pc = L.panel.perp_candles(L.DATA)
pcd = {t: {int(r[0]): r[4] for r in rows} for t, rows in pc.items()}
W = {"h1": (0.5, 1.5), "h2": (1.5, 2.5), "h3": (2.5, 3.5), "h6": (5.5, 6.5)}
ALL = L.DAILY + L.WEEKLY
HF = list(L.panel.history_frames(L.DATA))
got = L.capture(HF, ALL, W, res)
print(f"history frames {len(HF)}; events captured {len(got)} (series x event x window)")

# ---------------------------------------------------------------- per-event PIT
ev_rec = {}
for (s, ev, w), rec in got.items():
    f = L.fit(rec["rows"])
    p = pr.get(ev)
    if not f or not p:
        continue
    P = p["v"]
    c, q25, q75 = L.quantile(f, .5), L.quantile(f, .25), L.quantile(f, .75)
    if None in (c, q25, q75) or q75 <= q25:
        continue
    sig = (q75 - q25) / 1.349
    S, outside = L.surv(f, P)
    gaps = [b - a for a, b in zip(f["ks"], f["ks"][1:])]
    ev_rec[(s, ev, w)] = dict(series=s, event=ev, w=w, close=rec["close"], ts=rec["ts"], day=L.day_of(rec["close"]),
                              P=P, c=c, sig=sig, z=(P - c) / sig, u=1.0 - S, outside=outside,
                              grid=statistics.median(gaps), nr=len(f["ks"]), rows=rec["rows"])


def mc_p_low(n, obs, draws=20000):
    """P(mean((u-.5)^2) <= obs) for n iid uniforms (exact null, seed 7)."""
    g = np.random.default_rng(7)
    v = ((g.random((draws, n)) - 0.5) ** 2).mean(axis=1)
    return float((v <= obs).mean())


def block_boot(events, fn, B=4000):
    days = collections.defaultdict(list)
    for e in events:
        days[e["day"]].append(e)
    keys = sorted(days)
    g = np.random.default_rng(7)
    out = []
    for _ in range(B):
        pick = g.integers(0, len(keys), len(keys))
        out.append(fn([e for i in pick for e in days[keys[i]]]))
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def v_of(es):
    return statistics.fmean([(e["u"] - 0.5) ** 2 for e in es])


print("\n== 1. PIT of the print in the ladder's own fitted distribution (PAVA on rung mids; >=5 two-sided rungs, spread <=10c)")
print("   u = F(print); calibrated -> u iid U(0,1): mean(u)=0.5, v = mean((u-.5)^2) = 1/12 = 0.0833; z = (print - median)/(IQR/1.349)")
print("   v < 0.0833 = the ladder is too WIDE (print lands nearer the middle); mean(u) < 0.5 = centre too high")
print("series      h   events days  mean z  sd z  mean u   v      p(v<=obs)  v 95% day-block CI    outside-range")
tab1 = {}
for s in ALL:
    for w in W:
        es = [e for k, e in ev_rec.items() if k[0] == s and k[2] == w]
        if len(es) < 4:
            print(f"{s:10s} {w:3s} {len(es):5d}   (too few to read)")
            continue
        v = v_of(es)
        lo, hi = block_boot(es, v_of, 2000) if len(es) >= 8 else (float('nan'), float('nan'))
        p = mc_p_low(len(es), v)
        tab1[(s, w)] = (len(es), v, p)
        print(f"{s:10s} {w:3s} {len(es):5d} {len({e['day'] for e in es}):4d} {statistics.fmean([e['z'] for e in es]):+7.2f} "
              f"{statistics.pstdev([e['z'] for e in es]):5.2f} {statistics.fmean([e['u'] for e in es]):6.3f} {v:6.4f}  {p:8.4f}   "
              f"[{lo:.4f}, {hi:.4f}]   {sum(e['outside'] for e in es)}")
print("\n   six DAILY series pooled by close day (events of one close day share a bootstrap block):")
for w in W:
    es = [e for k, e in ev_rec.items() if k[0] in L.DAILY and k[2] == w]
    ex = [e for e in es if e["series"] != "KXNATGASD"]
    for lab, set_ in (("all six", es), ("without natgas", ex)):
        v = v_of(set_)
        lo, hi = block_boot(set_, v_of, 4000)
        print(f"   {w} {lab:15s} events {len(set_):3d} days {len({e['day'] for e in set_}):3d}  sd z {statistics.pstdev([e['z'] for e in set_]):.2f}  "
              f"mean u {statistics.fmean([e['u'] for e in set_]):.3f}  v {v:.4f} [{lo:.4f}, {hi:.4f}]  p(v<=obs, iid null) {mc_p_low(len(set_), v):.4f}")

print("\n== 2. the SAME events at 2h and at 1h (events with a usable fit at both): does the print land nearer the middle as the close nears?")
for lab, ser in (("six daily", L.DAILY), ("without natgas", [x for x in L.DAILY if x != "KXNATGASD"]), ("KXNATGASD", ["KXNATGASD"]), ("KXWTI placebo", ["KXWTI"])):
    both = [(ev_rec[(s, e, "h2")], ev_rec[(s, e, "h1")]) for (s, e, w) in ev_rec if w == "h1" and s in ser and (s, e, "h2") in ev_rec]
    if not both:
        continue
    a = [x for x, _ in both]; b = [y for _, y in both]
    print(f"   {lab:16s} matched events {len(both):3d}  sd z at 2h {statistics.pstdev([e['z'] for e in a]):.2f} -> at 1h {statistics.pstdev([e['z'] for e in b]):.2f}   "
          f"v 2h {v_of(a):.4f} -> 1h {v_of(b):.4f}   implied sigma 1h/2h {statistics.fmean([y['sig']/x['sig'] for x, y in both]):.2f} (sqrt(1/2) = 0.71 on a trading clock)")

print("\n== 3. grid check: is the compression an interpolation artefact when sigma is below the strike spacing?  (h1, six daily)")
es = [e for k, e in ev_rec.items() if k[2] == "h1" and k[0] in L.DAILY]
for lab, sub in (("sigma_IQR >= 1.0 strike gap", [e for e in es if e["sig"] >= e["grid"]]), ("sigma_IQR < 1.0 strike gap", [e for e in es if e["sig"] < e["grid"]])):
    if len(sub) >= 4:
        print(f"   {lab:30s} events {len(sub):3d}  sd z {statistics.pstdev([e['z'] for e in sub]):.2f}  v {v_of(sub):.4f}  p {mc_p_low(len(sub), v_of(sub)):.4f}")
print("   median sigma / strike gap by series (h1): " + ", ".join(f"{s} {statistics.median([e['sig']/e['grid'] for e in es if e['series']==s]):.2f}" for s in L.DAILY if any(e['series']==s for e in es)))

# ---------------------------------------------------------------- both wings
print("\n== 4. the shoulder on BOTH wings at the last hourly quote, against the calibrated null 'the quote is right'")
print("   cell A: buy NO on rungs with YES mid 10-25c (upper wing); cell B: buy YES on rungs with YES mid 75-90c (lower wing); spread <=5c; window 0.5-1.5h;")
print("   taker fee ceil(0.07*C*P*(1-P)) on 100 lots; rungs of one event = one bet; events of one close day = one day.")
print("   null: ONE uniform draw per event decides every rung of that event (YES iff u < mid), 20,000 draws, seed 7.")


def rung_net(r, side):
    k, yb, ya, pay, mult = r[:5]
    if side == "no":
        px = 1 - yb; win = 1 - pay
    else:
        px = ya; win = pay
    return (win - px - L.fee_c(px, mult)) * 100.0


def wing_events(series_set, bands=(("no", 10, 25), ("yes", 75, 90)), maxsp=5.0, w="h1", sub=None):
    out = []
    for (s, ev, ww), rec in got.items():
        if ww != w or s not in series_set:
            continue
        sel = []
        for r in rec["rows"]:
            if (r[2] - r[1]) * 100 > maxsp + 1e-9:
                continue
            mid = (r[1] + r[2]) * 50
            for side, lo, hi in bands:
                if lo - 1e-9 <= mid < hi - 1e-9 and (sub is None or sub == side):
                    sel.append((side, r, mid))
        if sel:
            out.append(dict(series=s, event=ev, day=L.day_of(rec["close"]), nets=[rung_net(r, sd) for sd, r, _ in sel],
                            mids=[m / 100 for _, _, m in sel], pays=[(r[3]) for _, r, _ in sel], side=[sd for sd, _, _ in sel],
                            sides=[(sd, r, m) for sd, r, m in sel], net=statistics.fmean([rung_net(r, sd) for sd, r, _ in sel])))
    return out


def day_pool(es):
    d = collections.defaultdict(list)
    for e in es:
        d[e["day"]].append(e["net"])
    days = [(k, statistics.fmean(v)) for k, v in sorted(d.items())]
    vals = [v for _, v in days]
    n = len(vals)
    mean = statistics.fmean(vals) if n else float("nan")
    t = mean / (statistics.stdev(vals) / math.sqrt(n)) if n >= 3 and statistics.stdev(vals) > 0 else None
    h = n // 2
    return dict(n=n, mean=mean, t=t, lost=sum(v < 0 for v in vals), worst=min(vals) if vals else None,
                h1=statistics.fmean(vals[:h]) if h else None, h2=statistics.fmean(vals[h:]) if h else None, events=len(es))


def null_p(es, draws=20000):
    """p(mean >= obs) and p(losing days <= obs) under the calibrated comonotone null."""
    g = np.random.default_rng(7)
    days = sorted({e["day"] for e in es})
    di = {d: i for i, d in enumerate(days)}
    obs = day_pool(es)
    sums = np.zeros((draws, len(days))); cnt = np.zeros(len(days))
    per_day_events = collections.defaultdict(list)
    for e in es:
        per_day_events[e["day"]].append(e)
    daymeans = np.zeros((draws, len(days)))
    for d, lst in per_day_events.items():
        acc = np.zeros(draws)
        for e in lst:
            u = g.random(draws)
            net = np.zeros(draws)
            for (side, r, mid) in e["sides"]:
                m = mid / 100.0
                yes = (u < m).astype(float)
                k, yb, ya, _, mult = r[:5]
                if side == "no":
                    px = 1 - yb; v = (1 - yes) - px - L.fee_c(px, mult)
                else:
                    px = ya; v = yes - px - L.fee_c(px, mult)
                net += v * 100.0
            acc += net / len(e["sides"])
        daymeans[:, di[d]] = acc / len(lst)
    m = daymeans.mean(axis=1)
    lost = (daymeans < 0).sum(axis=1)
    return float((m >= obs["mean"] - 1e-12).mean()), float((lost <= obs["lost"]).mean()), float(m.mean())


def show(lab, es, null=True):
    st = day_pool(es)
    if not st["n"]:
        print(f"   {lab:36s} no events"); return None
    tt = "n/a" if st["t"] is None else f"{st['t']:.2f}"
    line = (f"   {lab:36s} days {st['n']:3d} events {st['events']:3d} net/day {st['mean']:+7.2f}c t {tt:>5s} losing days {st['lost']:2d} "
            f"worst {st['worst']:+7.1f}c halves {('%+.2f' % st['h1']) if st['h1'] is not None else 'n/a'}/{('%+.2f' % st['h2']) if st['h2'] is not None else 'n/a'}")
    if null and st["n"] >= 5:
        p1, p2, nm = null_p(es)
        line += f"  | null mean {nm:+.2f}c p(mean>=obs) {p1:.4f} p(losing days<=obs) {p2:.4f}"
    print(line)
    return st


print("\n   -- by series (own events, h1) --")
for s in L.DAILY:
    print(f" {s}")
    show("A upper wing, buy NO 10-25c", wing_events({s}, sub="no"))
    show("B lower wing, buy YES 75-90c", wing_events({s}, sub="yes"))
    show("A+B both wings", wing_events({s}))
print("\n   -- pools by close day --")
six = set(L.DAILY) - {"KXWTI"}
print("  (pool = natgas, Brent, gold, silver, copper; KXWTI is the placebo with a different settlement clock, never pooled)")
show("pool A upper wing", wing_events(six, sub="no"))
show("pool B lower wing", wing_events(six, sub="yes"))
show("pool A+B both wings", wing_events(six))
show("pool WITHOUT natgas, A+B", wing_events(six - {"KXNATGASD"}))
show("pool WITHOUT natgas, A", wing_events(six - {"KXNATGASD"}, sub="no"))
show("pool WITHOUT natgas, B", wing_events(six - {"KXNATGASD"}, sub="yes"))
show("placebo KXWTI A+B", wing_events({"KXWTI"}))
print("\n   -- same pool one, two, three, six hours out (A+B both wings, five series) --")
for w in ("h1", "h2", "h3", "h6"):
    show(f"{w}", wing_events(six, w=w), null=True)

# ---------------------------------------------------------------- perp centre
print("\n== 5. ladder centre vs perp-implied centre at the last quote (h1), no price view")
print("   c_P = k * perp close of the SAME hour, k = median of print/perp over the previous 3-5 events of that series (causal);")
print("   g = (c_L - c_P)/sigma_L, z = (print - c_L)/sigma_L.  If the perp saw the print better than the ladder, z = -g (slope -1);")
print("   if the ladder is already ahead of the perp, slope 0 or positive.  Also RMSE of each centre against the print in sigma units.")
print("series   events with perp candle at the frame ts  usable   sd g   corr(z,g)  slope(z on g)   rmse ladder  rmse perp-centre")
for s in L.DAILY:
    u = L.und(s)
    es = sorted([e for k, e in ev_rec.items() if k[0] == s and k[2] == "h1"], key=lambda e: e["close"])
    have = [(e, pcd.get(L.PERP[u], {}).get(int(e["ts"]))) for e in es]
    have = [(e, p) for e, p in have if p]
    pts = []
    for i, (e, p) in enumerate(have):
        prev = [x["P"] / q for x, q in have[max(0, i - 5):i]]
        if len(prev) < 3:
            continue
        cP = statistics.median(prev) * p
        pts.append(((e["c"] - cP) / e["sig"], e["z"], (e["P"] - cP) / e["sig"]))
    if len(pts) >= 6:
        g = [a[0] for a in pts]; z = [a[1] for a in pts]
        mg, mz = statistics.fmean(g), statistics.fmean(z)
        den = sum((a - mg) ** 2 for a in g)
        slope = sum((a - mg) * (c - mz) for a, c in zip(g, z)) / den if den > 0 else float("nan")
        print(f"{s:10s} {len(have):4d} of {len(es):3d}                 {len(pts):5d}   {statistics.pstdev(g):5.2f}   {statistics.correlation(g, z):+6.2f}   {slope:+8.2f}   "
              f"{math.sqrt(statistics.fmean([a * a for a in z])):10.2f}   {math.sqrt(statistics.fmean([a[2] ** 2 for a in pts])):10.2f}")
    else:
        print(f"{s:10s} {len(have):4d} of {len(es):3d}                 {len(pts):5d}   (under 6 usable)")

# ---------------------------------------------------------------- weekly coverage
print("\n== 6. weekly ladders at the last hours: how many of the 17 Friday events have a usable ladder (>=5 two-sided rungs, spread <=10c) per window")
print("   (a daily ladder is NOT listed on a Friday: the weekly IS the Friday close, so there is no same-print twin to compare on Fridays)")
_hm = L.panel.history_markets(L.DATA)
_cl = collections.defaultdict(set)
for _v in _hm.values():
    _cl[_v["m"]["series"]].add(_v["m"]["close"])
for _d, _w in zip(L.DAILY[:1] + L.DAILY[1:2] + L.DAILY[3:], L.WEEKLY[:2] + L.WEEKLY[2:]):
    print(f"   history check {_d}: {len(_cl[_d])} daily closes, {sum(time.gmtime(t).tm_wday == 4 for t in _cl[_d])} on a Friday, "
          f"{len(_cl[_d] & _cl[_w])} close times shared with {_w}")
for s in L.WEEKLY:
    cnt = {w: len([1 for k in ev_rec if k[0] == s and k[2] == w]) for w in W}
    allev = {e for (ss, e, ww) in got if ss == s}
    print(f"   {s:10s} events seen {len(allev):3d}   usable h1 {cnt['h1']:2d}  h2 {cnt['h2']:2d}  h3 {cnt['h3']:2d}  h6 {cnt['h6']:2d}")
for s in L.WEEKLY:
    show(f"{s} A+B both wings h1", wing_events({s}), null=False)
show("five weeklies A+B both wings h1", wing_events(set(L.WEEKLY)), null=False)
show("five weeklies A+B both wings h3", wing_events(set(L.WEEKLY), w="h3"), null=False)
show("five weeklies A+B both wings h6", wing_events(set(L.WEEKLY), w="h6"), null=False)

# ---------------------------------------------------------------- recorded books
print("\n== 7. recorded books (engine frames from 2026-12-19; real displayed size), the same both-wings cell at 0.5-1.5h")
RF = L.panel.frames(L.DATA)
rec_got = L.capture(RF, L.DAILY, {"h1": (0.5, 1.5)}, res)
rows_ = []
for (s, ev, w), rec in sorted(rec_got.items(), key=lambda kv: kv[1]["close"]):
    for wing, lo, hi, sd in (("A upper NO 10-25c", 10, 25, "no"), ("B lower YES 75-90c", 75, 90, "yes")):
        sel = [r for r in rec["rows"] if (r[2] - r[1]) * 100 <= 5 + 1e-9 and lo <= (r[1] + r[2]) * 50 < hi]
        if sel:
            rows_.append((wing, s, L.day_of(rec["close"]), statistics.fmean([rung_net(r, sd) for r in sel]), len(sel),
                          statistics.median([r[5] for r in sel]) if sd == "no" else float("nan")))
for wing in ("A upper NO 10-25c", "B lower YES 75-90c"):
    sub = [x for x in rows_ if x[0] == wing]
    for _, s, d, n, k, sz in sub:
        print(f"   {wing:20s} {s:10s} {d}  net {n:+7.2f}c over {k} rungs" + (f", NO-bid size shown {sz:.0f}" if sz == sz else ""))
    if sub:
        print(f"   {wing:20s} recorded events {len(sub)} on {len({x[2] for x in sub})} close days, mean {statistics.fmean([x[3] for x in sub]):+.2f}c, losing events {sum(x[3] < 0 for x in sub)}")
print("   (four close days, 12-21..12-24; the sample says whether the quote exists, never whether the cell pays)")
