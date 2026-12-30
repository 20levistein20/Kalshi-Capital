#!/usr/bin/env python3
"""INVENTORY-719: release-ladder markouts around publication, and the frozen API-gap scorer for KXEIACRUDEW-26DEC30.
READ-ONLY (engine.panel + data/meta/*.json + inventory719_api_log.json). No network, no randomness, no wall clock:
the output depends only on the ledger. Run from the repo root:  python3 -I research/notes/code/inventory719_markout.py
Sections: A close vs publication; B API-event repricing (12-22 and 12-29, two-minute step rows included);
C rigs ladder around the 12-23 print; D the frozen scorer written 2026-12-30 00:3x UTC, before the 12-30 15:30Z print.
"""
import datetime, json, math, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
DATA = ROOT / "data"
UTC = datetime.timezone.utc
def T(y, mo, d, h=0, mi=0, s=0): return datetime.datetime(y, mo, d, h, mi, s, tzinfo=UTC).timestamp()
def U(t): return "n/a" if t is None else datetime.datetime.fromtimestamp(t, UTC).strftime("%m-%d %H:%M:%S")
def ncdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def p_above(k, mu, sd): return 1 - ncdf((k - mu) / sd)
def fee_pc(p, c=100):  # taker fee per contract in dollars, C lots, rounded up to the cent on the whole order
    return math.ceil(round(0.07 * c * p * (1 - p) * 100, 9)) / 100 / c
def fitmu(rows, sd):   # grid least squares of mids on P(L>K); deterministic
    best = None
    for i in range(40000, 45000):
        mu = i / 100
        s = sum((m - p_above(k, mu, sd)) ** 2 for k, m in rows)
        if best is None or s < best[0]: best = (s, mu)
    return best[1]
SD = 3.9             # frozen model sd (P7 freeze note, 42-week OLS resid sd 3.86 in p7_api_eia_pairs.out.txt)
API_LOG = json.load(open(ROOT / "research/notes/code/inventory719_api_log.json"))["events"]
EV22, EV29 = "K:KXEIACRUDEW-26DEC23", "K:KXEIACRUDEW-26DEC30"

print("== frames: one pass over panel.frames(fine=True, steps=True) ==")
FR = list(panel.frames(DATA, fine=True, steps=True))
print(f"frames {len(FR)}  first {U(FR[0]['ts'])}Z  last {U(FR[-1]['ts'])}Z  (ledger starts 12-19 23:36Z: the 12-17 EIA print and the 12-18/12-19 rig prints are NOT in it)")

def ladder(fr, ev):
    """non-step rows of an event with both sides quoted: [(strike, bid, ask, bidsz, asksz)]"""
    out = []
    for m in fr["markets"]:
        if m.get("event") != ev or m.get("pv"): continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb and ya and ya > yb:
            out.append((m["strike"]["floor"], yb, ya, m.get("ybs") or 0, m.get("yas") or 0))
    return sorted(out)
def med(x): x = sorted(x); return x[len(x) // 2] if x else float("nan")

# ---------------------------------------------------------------- A
print("\n== A. CLOSE vs PUBLICATION (the stale-quote-after-print mechanism needs a market still open after the number is public) ==")
closes = defaultdict(set)
for fr in FR:
    for m in fr["markets"]:
        if m.get("series") in ("KXEIACRUDEW", "KXSPRLVL", "KXOILRIGS") and m.get("close"):
            closes[(m["series"], m["close"])].add(m["id"])
PRINT = {"KXEIACRUDEW": ("EIA WPSR Wed 10:30 ET = 15:30Z", (15, 30)), "KXSPRLVL": ("EIA WPSR Wed 10:30 ET = 15:30Z", (15, 30)),
         "KXOILRIGS": ("Baker Hughes 1:00 PM EST = 18:00Z (dateline of the 2025-12-30 holiday-week release; 2026-12-23 release 'two days early')", (18, 0))}
for (s, c), ids in sorted(closes.items()):
    d = datetime.datetime.fromtimestamp(c, UTC)
    pr = d.replace(hour=PRINT[s][1][0], minute=PRINT[s][1][1], second=0)
    if s == "KXOILRIGS" and c > T(2026,12,30,18,0): pr = pr.replace(year=2026, month=12, day=30)   # the 01-01 close was the early listing; the last 2026 print is 12-30
    gap = (pr.timestamp() - c) / 60
    kind = "close is BEFORE the print" if gap > 0 else ("close is AFTER the print" if gap < 0 else "same minute")
    print(f"{s:12s} close {U(c)}Z  rungs {len(ids):2d}  print {PRINT[s][0]}  print - close = {gap:+.0f} min  -> {kind}")
for ev, name in ((EV22, "12-23"), (EV29, "12-30")):
    last = None; after = 0
    for fr in FR:
        for m in fr["markets"]:
            if m.get("event") == ev:
                last = (fr["ts"], m["close"]); 
                if fr["ts"] > m["close"] and (m.get("yb") or m.get("ya")): after += 1
    print(f"event {ev}: last recorded row {U(last[0])}Z, close {U(last[1])}Z, quoted rows recorded AFTER the close: {after}")

# ---------------------------------------------------------------- B
print("\n== B. REPRICING AFTER THE API NUMBER (the number is public at T; EIA's own print is 15:30Z the next day) ==")
def api_block(ev, label, t_from, t_to, step_from, step_to):
    cfg = API_LOG[ev]; api = cfg["api_change_mbbl"]
    t_api = datetime.datetime.fromisoformat(cfg["api_public_utc"].replace("Z", "+00:00")).timestamp()
    print(f"\n-- {label}: API {api:+.3f} M bbl, public at ~{U(t_api)}Z by convention ({cfg['api_time_basis']}); model sd {SD}")
    pre = None; rows_out = []
    for fr in FR:
        if fr["ts"] > t_to: break
        L = ladder(fr, ev)
        if len(L) < 3: continue
        mu = fitmu([(k, (b + a) / 2) for k, b, a, _, _ in L], SD)
        spr = med([a - b for _, b, a, _, _ in L]); sz = med([min(bs, az) for _, _, _, bs, az in L])
        if fr["ts"] <= t_api: pre = (fr["ts"], mu)
        if fr["ts"] >= t_from: rows_out.append((fr["ts"], len(L), mu, spr, sz, bool(fr.get("fine"))))
    print(f"pre-API centre (last frame at or before T): {U(pre[0])}Z mu {pre[1]:.2f}")
    print("frame (UTC)    min after T  n  mu     mu-pre  share of API  med spread  med touch size  near-close")
    for ts, n, mu, spr, sz, fine in rows_out:
        print(f"{U(ts)}  {(ts - t_api) / 60:8.0f}  {n:2d}  {mu:6.2f} {mu - pre[1]:+6.2f}  {(mu - pre[1]) / api:+8.2f}     {spr:6.2f}      {sz:9.0f}       {int(fine)}")
    # volume steps (rows with pv): contracts traded outside the 3 h window, book before and after
    tot = 0.0; lines = []
    for fr in FR:
        if not (step_from <= fr["ts"] <= step_to): continue
        for m in fr["markets"]:
            if m.get("event") == ev and m.get("pv"):
                pv = m["pv"]; n = (m.get("vol") or 0) - pv[1]; tot += n
                side = "buy" if m.get("last") is not None and pv[3] is not None and m["last"] >= pv[3] - 1e-9 else ("sell" if pv[2] is not None and m.get("last") is not None and m["last"] <= pv[2] + 1e-9 else "mid")
                lines.append((fr["ts"], m["strike"]["floor"], n, m.get("last"), pv[2], pv[3], m.get("yb"), m.get("ya"), side))
    print(f"volume-step rows {U(step_from)}..{U(step_to)}: {len(lines)} rows, {tot:.0f} contracts (a floor: several trades in one 2-minute step are one row)")
    for r in lines[:60]:
        print(f"  {U(r[0])} T{r[1]:.0f} step {r[2]:8.1f} last {r[3]} book before {r[4]}/{r[5]} after {r[6]}/{r[7]} aggressor~{r[8]}")
    if lines:
        last_full = None
        for fr in FR:
            if fr["ts"] <= step_to and not fr.get("fine") and len(ladder(fr, ev)) >= 5: last_full = fr
        mids = {k: (b + a) / 2 for k, b, a, _, _ in ladder(last_full, ev)}
        w = pnl = 0.0
        for ts_, k, n, last, b0, a0, b1, a1, side in lines:
            if side == "buy" and n >= 1 and k in mids and last is not None:
                w += n; pnl += n * (mids[k] - last)
        print(f"markout of the buy-side steps (n >= 1 contract) to the mid of the last full frame {U(last_full['ts'])}Z: {w:.0f} contracts, contract-weighted {pnl / w * 100:+.1f}c a contract (gross of fee; the step's own last price is the entry; steps are floors on flow)")
    return pre, rows_out
pre22, r22 = api_block(EV22, "12-22 API / event 26DEC23 (30-minute frames only; no near-close frames exist before 12-27)", T(2026,12,22,20,0), T(2026,12,23,15,29), T(2026,12,22,21,30), T(2026,12,23,15,29))
pre29, r29 = api_block(EV29, "12-29 API / event 26DEC30", T(2026,12,29,20,0), T(2026,12,30,0,0), T(2026,12,29,21,30), T(2026,12,30,0,0))
for lab, rows, pre, api in (("12-22", r22, pre22, 2.484), ("12-29", r29, pre29, 8.508)):
    t_api = T(2026,12,22,21,30) if lab == "12-22" else T(2026,12,29,21,30)
    hits = {}
    for h in (30, 60, 120, 240):
        c = [r for r in rows if r[0] >= t_api and (r[0] - t_api) / 60 >= h]
        hits[h] = (c[0][2] - pre[1]) / api if c else None
    print(f"pass-through of the API number into the ladder centre, {lab}, at the first frame >= N min after T: " + ", ".join(f"{h} min {v:+.2f}" if v is not None else f"{h} min n/a" for h, v in hits.items()))

# ---------------------------------------------------------------- C
print("\n== C. RIGS LADDER (KXOILRIGS-26, closes 17:59Z) AROUND THE 2026-12-23 BAKER HUGHES PRINT (oil rigs 477, +1; time by convention 18:00Z) ==")
t_p = T(2026,12,23,18,0)
for fr in FR:
    if T(2026,12,23,15,0) <= fr["ts"] <= T(2026,12,24,4,0):
        rows = [m for m in fr["markets"] if m.get("series") == "KXOILRIGS" and m.get("yb") is not None and m.get("ya") is not None and not m.get("pv")]
        if rows:
            print(f"{U(fr['ts'])} ({(fr['ts']-t_p)/60:+5.0f} min) " + " | ".join(f"{m['strike']['floor']:.0f}: {m['yb']:.2f}/{m['ya']:.2f} sz {(m.get('ybs') or 0):.0f}/{(m.get('yas') or 0):.0f}" for m in sorted(rows, key=lambda m: m['strike']['floor'])))
n_rig_frames = sum(1 for fr in FR if T(2026,12,23,15,0) <= fr["ts"] <= T(2026,12,24,4,0) and any(m.get("series") == "KXOILRIGS" for m in fr["markets"]))
print(f"frames in the window that hold any KXOILRIGS row: {n_rig_frames}")
w = [(fr["ts"], m) for fr in FR if T(2026,12,23,12,0) <= fr["ts"] <= T(2026,12,24,12,0) for m in fr["markets"] if m.get("series") == "KXOILRIGS"]
print(f"rows of KXOILRIGS between 12-23 12:00Z and 12-24 12:00Z: {len(w)}; rungs present: {sorted({m['strike']['floor'] for _, m in w})}; two-sided rows: {sum(1 for _, m in w if m.get('yb') and m.get('ya'))}")
print("=> the recorder holds NO two-sided rig quote across the 12-23 print: the rigs ladder's repricing at the print cannot be measured; n = 0 rig releases")

# ---------------------------------------------------------------- E
print("\n== E. CROSS-RUNG NO-ARBITRAGE (stale-rung test, model-free): P(>K1) >= P(>K2) for K1<K2, so a bid on K2 above the ask on K1 is a free lock ==")
nfr = 0; nviol = 0; worst = 0.0
for fr in FR:
    by = defaultdict(list)
    for m in fr["markets"]:
        if m.get("series") in ("KXEIACRUDEW", "KXSPRLVL", "KXOILRIGS", "KXBARRELS", "KXERCOTHOUM", "KXERCOTNORTHM", "KXERCOTWESTM") and not m.get("pv") and m.get("yb") and m.get("ya"):
            by[m["event"]].append(m)
    for ev, ms in by.items():
        ms.sort(key=lambda m: m["strike"]["floor"]); nfr += 1
        for i in range(len(ms)):
            for j in range(i + 1, len(ms)):
                if ms[j]["yb"] > ms[i]["ya"]:
                    nviol += 1; worst = max(worst, ms[j]["yb"] - ms[i]["ya"])
print(f"event-frames with >=2 two-sided rungs scanned: {nfr}; crossed pairs found: {nviol}; largest cross {worst*100:.0f}c (series: EIA crude weekly, SPR, rigs, KXBARRELS, ERCOT monthly; includes the 12-29 post-API frames)")

# ---------------------------------------------------------------- D
print("\n== D. FROZEN SCORER, KXEIACRUDEW-26DEC30 (written 2026-12-30 ~00:40Z; the print is 15:30Z, the market closes 15:29Z) ==")
FREEZE = T(2026,12,30,0,0,0)   # F* = last non-step frame at or before this instant
fstar = None
for fr in FR:
    if fr["ts"] <= FREEZE and len(ladder(fr, EV29)) >= 5 and not fr.get("fine"): fstar = fr
L = ladder(fstar, EV29)
cfg = API_LOG[EV29]; api = cfg["api_change_mbbl"]; base = cfg["prev_level_mbbl"]
mu_lad = fitmu([(k, (b + a) / 2) for k, b, a, _, _ in L], SD)
print(f"F* = frame {U(fstar['ts'])}Z, {len(L)} two-sided rungs, ladder centre (sd {SD} fixed) {mu_lad:.2f}; API {api:+.3f}; base {base} -> ladder-implied change {mu_lad - base:+.2f} = {(mu_lad - base)/api:+.2f} of API")
MODELS = [("b=0.400", 0.400), ("b=0.486", 0.486), ("b=0.760", 0.760), ("b=0.787 (42-wk OLS)", 0.787)]
print("M0(b) mean = base + b*API, sd 3.9 (b 0.4/0.486/0.76: p7-eia1230-freeze note; 0.787: p7_api_eia_pairs.out.txt ALL 42, se 0.101)")
for nm, b in MODELS: print(f"  {nm:22s} mean {base + b * api:7.2f}")
THR = 0.05
print(f"RULE R (frozen): 1 lot per rung at F*, taker. Buy YES at ask if fair - ask - fee >= {THR:.2f}; buy NO at 1-bid if bid - fair - fee >= {THR:.2f}; fee = ceil(0.07*C*P*(1-P)) at C=100. One event = ONE bet; rungs are nested.")
print("rung  bid/ask  size b/a   ladder-fit P   " + "   ".join(f"fair {nm.split()[0]}" for nm, _ in MODELS))
for k, b, a, bs, az in L:
    print(f"T{k:.0f}  {b:.2f}/{a:.2f}  {bs:7.0f}/{az:<7.0f} {p_above(k, mu_lad, SD):.3f}        " + "   ".join(f"{p_above(k, base + bb * api, SD):.3f}" for _, bb in MODELS))
plan = {}
for nm, bb in MODELS:
    mu = base + bb * api; legs = []
    for k, b, a, bs, az in L:
        f = p_above(k, mu, SD)
        ey = f - a - fee_pc(a); en = b - f - fee_pc(1 - b)
        if ey >= THR: legs.append((k, "YES", a, ey, az))
        elif en >= THR: legs.append((k, "NO", 1 - b, en, bs))
    plan[nm] = legs
    print(f"{nm:22s} legs: " + (", ".join(f"T{k:.0f} {s}@{p:.2f} edge {e*100:+.1f}c size {sz:.0f}" for k, s, p, e, sz in legs) if legs else "none (no rung clears fee + 5c)"))
print(f"hurdle on the ladder at F*: median half-spread {med([(a-b)/2 for _, b, a, _, _ in L])*100:.1f}c, median taker fee {med([fee_pc(a) for _, _, a, _, _ in L])*100:.1f}c a contract")

out = panel.outcomes(DATA)
res = {k: v[0] for k, v in out.items() if k.startswith(EV29 + "-")}
print("\n-- settlement status --")
if not res:
    print("NOT YET SETTLED: no rung of KXEIACRUDEW-26DEC30 has a result in the ledger (expected ~16:20Z 12-30; rerun then and after). Nothing below this line is scored.")
else:
    sv = json.load(open(DATA / "meta/settle_values.json")).get(EV29, {}).get("v")
    print(f"settled rungs {len(res)}; EIA print (settle_values) {sv}")
    # last frame before close with >= 4 two-sided rungs, for the market benchmark
    close = next(m["close"] for m in fstar["markets"] if m.get("event") == EV29)
    flast = None
    for fr in FR:
        if fr["ts"] <= close and len(ladder(fr, EV29)) >= 4: flast = fr
    Ll = ladder(flast, EV29); mu_last = fitmu([(k, (b + a) / 2) for k, b, a, _, _ in Ll], SD)
    print(f"last frame before close with >=4 two-sided rungs: {U(flast['ts'])}Z ({(close - flast['ts'])/60:.0f} min before close), centre {mu_last:.2f}")
    def brier(fn):
        ks = [(int(i.rsplit('-T', 1)[1]), y) for i, y in res.items()]
        return sum((fn(k) - y) ** 2 for k, y in ks) / len(ks)
    print("Brier over all settled rungs (event n_eff = 1):")
    print(f"  ladder at F*            {brier(lambda k: p_above(k, mu_lad, SD)):.4f}")
    print(f"  ladder at last frame    {brier(lambda k: p_above(k, mu_last, SD)):.4f}")
    for nm, bb in MODELS: print(f"  M0 {nm:20s} {brier(lambda k, bb=bb: p_above(k, base + bb * api, SD)):.4f}")
    if sv is not None:
        mid = (mu_lad + base + 0.787 * api) / 2
        print(f"L = {sv}: error vs ladder@F* {sv - mu_lad:+.2f}, vs M0(0.787) {sv - (base + 0.787 * api):+.2f}; closer to {'M0(0.787)' if sv > mid else 'the ladder'} (midpoint {mid:.2f}); z vs ladder {(sv - mu_lad)/SD:+.2f}")
    print("Rule R P&L per lot, net of taker fee, per model (ONE event = one bet):")
    for nm, legs in plan.items():
        pnl = 0.0
        for k, s, p, e, sz in legs:
            y = res.get(f"{EV29}-T{k:.0f}")
            if y is None: continue
            pnl += ((y if s == "YES" else 1 - y) - p) - fee_pc(p)
        print(f"  {nm:22s} legs {len(legs)}  P&L {pnl*100:+.1f}c per lot-set  (displayed size at the legs: {', '.join(str(int(l[4])) for l in legs) or '-'})")
print("""
-- pre-declared reading (fixed 2026-12-30 00:40Z, before the print) --
 K1  this event is ONE bet: no verdict on b from it. It is logged as d = (L - ladder centre at F*) * sign(API) = (L - %.2f) * +1.
 K2  the forward scorer (continuous, not binary): d_t = (L_t - c_t) * sign(API_t) for each weekly event with |API| >= 3 and >= 4 two-sided rungs at
     F*_t (the last frame >= 1 h after API and <= 3 h before close). H0: mean d <= 0 (ladder pass-through is right or too high). The idea is KILLED
     if after 12 usable events mean d < +0.5 M bbl; it is CONFIRMED only if after 20 usable events mean d >= +1.0 and the one-sided t >= 1.65.
     Events with |API| >= 3 arrive at about 55%% of weeks: 12 events about 2027-06-02, 20 about 2027-09-22; a cell with 0 losers is unproven.
""" % mu_lad)
