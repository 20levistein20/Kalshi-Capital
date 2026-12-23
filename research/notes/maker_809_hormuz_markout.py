"""MAKER-809: passive-quote markout on the Hormuz PortWatch ladders (KXHORMUZWEEKLY / PEAK / MAX / NORM / ZERO).
Read-only; prints to stdout only.  Run from the repo root:  python3 -I research/notes/maker_809_hormuz_markout.py

PRE-REGISTRATION (written before the first number was printed; the census in the prior shell call computed no markout):
  Fork of research/notes/p8-nondaily-markout-2026-12-22.py (declared fork: same fill rule, same bootstrap idea).
  Universe: all KXHORMUZ* series in data/snaps. Not previously measured: p8-nondaily-markout covers 14 other series.
  Variant A: post one tick inside the touch on both sides of every two-sided rung with spread >= 2 ticks and mid in
    [0.05, 0.95], 10 lots, rests one frame; filled when a print on the right side is at or through the limit
    (queue ahead 0 because we improve), each print counted at 50% (config execution.maker_print_fraction).
  Variant Q: post AT the best bid / best ask (spread >= 1 tick), queue ahead = displayed size at the touch
    (ybs / yas), prints at the level consume the queue first (engine/broker.py rule), prints through fill directly.
  Metrics (cents per contract, contract-weighted, maker fee from engine/fees.py = 0 on these series):
    M_mid = next-frame mid minus fill price (sign-flipped for the ask side); M_bid = next-frame best bid of the token held
    minus fill price (how the ledger marks longs); M_settle where the rung's outcome is in the fixture.
  Primary cells (4): {KXHORMUZWEEKLY, KXHORMUZPEAK} x {spread 2 ticks, spread >= 3 ticks}, variant A.
    Cluster = (event, frame). Cluster bootstrap 20000 draws, seed 809, adjusted CI at alpha 0.05/4.
  Bar for 'worth a forward test': adjusted lower bound of M_bid > 0 AND >= 10 clusters AND >= 2 events AND >= 3 UTC dates in the cell.
  Everything else is descriptive. No threshold was changed after seeing output.
"""
import glob, gzip, importlib.util, json, math, os, sys
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime, timezone
import numpy as np

sys.dont_write_bytecode = True
ROOT = os.getcwd()
HZ = ["KXHORMUZWEEKLY", "KXHORMUZPEAK", "KXHORMUZMAX", "KXHORMUZNORM", "KXHORMUZZERO"]
MAX_GAP = 2700.0
QTY = 10
PF = 0.5
EPS = 1e-9
DRAWS = 20000
NCELL = 4
rng = np.random.default_rng(809)

spec = importlib.util.spec_from_file_location("kfees", os.path.join(ROOT, "engine", "fees.py"))
kfees = importlib.util.module_from_spec(spec); spec.loader.exec_module(kfees)
cfg = json.load(open("config/fund.json"))

def iso(ts): return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%MZ")

frames = []
for p in sorted(glob.glob("data/snaps/*/*.json.gz")):
    with gzip.open(p, "rt") as f: frames.append(json.load(f))
frames.sort(key=lambda d: d["ts"])
ts_list = [d["ts"] for d in frames]; NF = len(frames)
fmk = [{m["id"]: m for m in d["markets"] if m.get("series") in HZ} for d in frames]

prints_all = {}
for p in sorted(glob.glob("data/episodes/*/steps.jsonl.gz")):
    with gzip.open(p, "rt") as f:
        for line in f:
            s = json.loads(line)
            for t in s.get("trades") or []:
                if t["t"].split("-")[0] in HZ:
                    prints_all[(t["t"], t["ts"], t["yp"], t["n"], t["side"])] = 1
prints = defaultdict(list)
for (t, ts, yp, n, side) in prints_all: prints["K:" + t].append((ts, yp, n, side))
for v in prints.values(): v.sort()
prints_ts = {t: [x[0] for x in v] for t, v in prints.items()}

fix = "research/notes/maker_809_hormuz_settled.json"
settled = json.load(open(fix)) if os.path.exists(fix) else {}
intervals = [k for k in range(NF - 1) if ts_list[k + 1] - ts_list[k] <= MAX_GAP]

print("MAKER-809 HORMUZ PASSIVE-QUOTE MARKOUT")
print(f"numpy {np.__version__}, python {sys.version.split()[0]}; frames {NF}; first {iso(ts_list[0])}, last {iso(ts_list[-1])}; intervals {len(intervals)}")
print(f"unique prints {len(prints_all)}; by series " + str({s: sum(1 for t in prints_all if t[0].split('-')[0] == s) for s in HZ}))
print(f"settled fixture rungs {len(settled)}")
fees_seen = {s: sorted({tuple(m.get('fee') or []) for fm in fmk for m in fm.values() if m['series'] == s}) for s in HZ}
print("fee fields", fees_seen)

def elig(mid_id, t0, t1, side_q, L, strict, qahead):
    pl = prints.get(mid_id, [])
    if not pl: return 0.0
    tl = prints_ts[mid_id]
    q = qahead; tot = 0.0
    for ts, yp, n, side in pl[bisect_right(tl, t0):bisect_right(tl, t1)]:
        if side_q == "bid":
            thru = side == "no" and yp < L - EPS; at = side == "no" and abs(yp - L) <= EPS
        else:
            thru = side == "yes" and yp > L + EPS; at = side == "yes" and abs(yp - L) <= EPS
        av = PF * n
        if thru:
            tot += av
        elif at and not strict:
            if q >= av: q -= av
            else: tot += av - q; q = 0.0
    return tot

def marks(nm, mid_id, side_q, L):
    pay = settled.get(mid_id)
    m_set = None if pay is None else ((pay - L) if side_q == "bid" else (L - pay))
    if nm is None:
        return (m_set, m_set, m_set) if pay is not None else (None, None, None)
    yb, ya, nb = nm.get("yb"), nm.get("ya"), nm.get("nb")
    m_mid = m_bid = None
    if yb is not None and ya is not None:
        mid1 = 0.5 * (yb + ya)
        m_mid = (mid1 - L) if side_q == "bid" else (L - mid1)
    if side_q == "bid":
        b = yb if (yb is not None and yb > 0) else None
        m_bid = None if b is None else b - L
    else:
        b = nb if (nb is not None and nb > 0) else (1 - ya if (ya is not None and ya < 1) else None)
        m_bid = None if b is None else b - (1 - L)
    return m_mid, m_bid, m_set

def sim(variant):
    recs = []; nq = 0
    for k in intervals:
        t0, t1 = ts_list[k], ts_list[k + 1]
        for mid_id, m in sorted(fmk[k].items()):
            if m.get("status") not in (None, "active") or m.get("stale"): continue
            if not m.get("close") or m["close"] <= t0: continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or yb <= 0 or ya >= 1: continue
            tick = m.get("tick") or 0.01
            sp = (ya - yb) / tick
            mid0 = 0.5 * (yb + ya)
            if not (0.05 - 1e-9 <= mid0 <= 0.95 + 1e-9): continue
            if variant == "A" and sp < 2 - 1e-6: continue
            nm1 = fmk[k + 1].get(mid_id)
            pq = sum(x[2] for x in prints.get(mid_id, [])[bisect_right(prints_ts.get(mid_id, []), t0):bisect_right(prints_ts.get(mid_id, []), t1)])
            for side_q in ("bid", "ask"):
                if variant == "A":
                    L = round(yb + tick, 6) if side_q == "bid" else round(ya - tick, 6); qa = 0.0
                else:
                    L = yb if side_q == "bid" else ya
                    qa = float(m.get("ybs") or 0.0) if side_q == "bid" else float(m.get("yas") or 0.0)
                nq += 1
                tot = elig(mid_id, t0, t1, side_q, L, False, qa)
                q = math.floor(min(QTY, tot) + 1e-9)
                if q < 1: continue
                m_mid, m_bid, m_set = marks(nm1, mid_id, side_q, L)
                static = (mid0 - L) if side_q == "bid" else (L - mid0)
                fee = kfees.fee(cfg, m, L, q, maker=True) / q
                dmid = None if (nm1 is None or nm1.get("yb") is None or nm1.get("ya") is None) else abs(0.5 * (nm1["yb"] + nm1["ya"]) - mid0)
                recs.append(dict(series=m["series"], event=m["event"], mid=mid_id, k=k, side=side_q, L=L, q=q,
                                 m_mid=m_mid, m_bid=m_bid, m_set=m_set, static=static, fee=fee, sp=sp, dmid=dmid,
                                 date=datetime.fromtimestamp(t0, timezone.utc).date().isoformat(),
                                 h=(m["close"] - t0) / 3600.0, hour=datetime.fromtimestamp(t0, timezone.utc).hour))
    return recs, nq

def wmean(rs, key):
    v = [(r[key], r["q"]) for r in rs if r[key] is not None]
    w = sum(q for _, q in v)
    return (100 * sum(x * q for x, q in v) / w) if w else float("nan"), w

def boot(rs, key, alpha):
    cl = defaultdict(list)
    for r in rs:
        if r[key] is not None: cl[(r["event"], r["k"])].append(r)
    keys = sorted(cl)
    if not keys: return float("nan"), float("nan"), 0
    num = np.array([sum(r[key] * r["q"] for r in cl[c]) for c in keys]); den = np.array([sum(r["q"] for r in cl[c]) for c in keys])
    idx = rng.integers(0, len(keys), size=(DRAWS, len(keys)))
    mm = 100 * num[idx].sum(1) / den[idx].sum(1)
    return float(np.quantile(mm, alpha / 2)), float(np.quantile(mm, 1 - alpha / 2)), len(keys)

def row(label, rs, adj=None):
    if not rs:
        print(f"  {label:<44} no fills"); return None
    a, ca = wmean(rs, "m_mid"); b, cb = wmean(rs, "m_bid"); st, _ = wmean(rs, "static")
    fe, _ = wmean(rs, "fee")
    lo, hi, nc = boot(rs, "m_mid", 0.05); blo, bhi, _ = boot(rs, "m_bid", 0.05)
    s = f"  {label:<44} fills {len(rs):>4} ctr {sum(r['q'] for r in rs):>5} clust {nc:>3} ev {len({r['event'] for r in rs}):>2} dts {len({r['date'] for r in rs}):>2} | static {st:+6.2f} fee {fe:4.2f} | M_mid {a:+7.2f} [{lo:+6.2f},{hi:+6.2f}] | M_bid {b:+7.2f} [{blo:+6.2f},{bhi:+6.2f}]"
    out = None
    if adj:
        alo, ahi, _ = boot(rs, "m_mid", adj); blo2, bhi2, _ = boot(rs, "m_bid", adj)
        s += f" | adj M_bid [{blo2:+6.2f},{bhi2:+6.2f}]"
        out = (blo2, nc, len({r['event'] for r in rs}), len({r['date'] for r in rs}))
    print(s)
    return out

for var in ("A", "Q"):
    recs, nq = sim(var)
    print("\n" + "=" * 150)
    print(f"VARIANT {var}: quote-sides {nq}, fills {len(recs)}, contracts {sum(r['q'] for r in recs)}")
    print("by series:")
    for s in HZ:
        row(s, [r for r in recs if r["series"] == s])
    row("all Hormuz", recs)
    print("by spread class:")
    for lab, f in (("1 tick", lambda r: r["sp"] < 1.5), ("2 ticks", lambda r: 1.5 <= r["sp"] < 2.5), (">=3 ticks", lambda r: r["sp"] >= 2.5)):
        row(lab, [r for r in recs if f(r)])
    if var == "A":
        print("PRIMARY CELLS (adjusted alpha 0.05/4):")
        passed = []
        for s in ("KXHORMUZWEEKLY", "KXHORMUZPEAK"):
            for lab, f in (("2 ticks", lambda r: 1.5 <= r["sp"] < 2.5), (">=3 ticks", lambda r: r["sp"] >= 2.5)):
                o = row(f"{s} {lab}", [r for r in recs if r["series"] == s and f(r)], adj=0.05 / NCELL)
                if o and o[0] > 0 and o[1] >= 10 and o[2] >= 2 and o[3] >= 3: passed.append((s, lab))
        print(f"  cells passing the pre-registered bar: {passed or 'NONE'}")
    print("by UTC date:")
    for d in sorted({r["date"] for r in recs}):
        row(d, [r for r in recs if r["date"] == d])
    print("by hours to close:")
    for lab, f in (("<24h", lambda r: r["h"] < 24), ("24-72h", lambda r: 24 <= r["h"] < 72), (">72h", lambda r: r["h"] >= 72)):
        row(lab, [r for r in recs if f(r)])
    print("jump decomposition (|next-frame mid - mid at posting| >= 5c):")
    row("jump frames", [r for r in recs if r["dmid"] is not None and r["dmid"] >= 0.05 - 1e-9])
    row("calm frames", [r for r in recs if r["dmid"] is not None and r["dmid"] < 0.05 - 1e-9])
    if settled:
        ss = [r for r in recs if r["m_set"] is not None]
        if ss:
            v = sum(r["m_set"] * r["q"] for r in ss) / sum(r["q"] for r in ss) * 100
            print(f"settlement markout (fixture rungs): fills {len(ss)}, ctr {sum(r['q'] for r in ss)}, {v:+.2f}c/contract (fee 0)")

# frame-level census of jumps: how often does a quoted Hormuz rung move >= 5c in 30 minutes
print("\nJUMP CENSUS (two-sided rung-frames mid 0.05-0.95, spread>=1 tick, consecutive frames <= 45 min apart)")
for s in HZ:
    tot = jmp = 0; big = []
    for k in intervals:
        for mid_id, m in fmk[k].items():
            if m["series"] != s or m.get("yb") is None or m.get("ya") is None or m["yb"] <= 0 or m["ya"] >= 1: continue
            mid0 = 0.5 * (m["yb"] + m["ya"])
            if not (0.05 <= mid0 <= 0.95): continue
            n1 = fmk[k + 1].get(mid_id)
            if not n1 or n1.get("yb") is None or n1.get("ya") is None: continue
            d = abs(0.5 * (n1["yb"] + n1["ya"]) - mid0); tot += 1; jmp += d >= 0.05 - 1e-9; big.append(d)
    if tot: print(f"  {s:<16} rung-frames {tot:>5} | >=5c moves {jmp:>4} ({100*jmp/tot:4.1f}%) | median |move| {100*np.median(big):.2f}c p90 {100*np.quantile(big,.9):.2f}c")

# ---- added after the first run (descriptive only; no pre-registered cell, bar or number above was changed) ----
print("\nJUMP TIMING, KXHORMUZWEEKLY + PEAK + MAX (>=5c next-frame move on a two-sided rung, mid 0.05-0.95): are jumps predictable from the clock?")
byhour = defaultdict(lambda: [0, 0]); byh = defaultdict(lambda: [0, 0]); events = defaultdict(lambda: [0, 0])
for k in intervals:
    for mid_id, m in fmk[k].items():
        if m["series"] not in HZ[:3] or m.get("yb") is None or m.get("ya") is None or m["yb"] <= 0 or m["ya"] >= 1: continue
        mid0 = 0.5 * (m["yb"] + m["ya"])
        if not (0.05 <= mid0 <= 0.95): continue
        n1 = fmk[k + 1].get(mid_id)
        if not n1 or n1.get("yb") is None or n1.get("ya") is None: continue
        j = abs(0.5 * (n1["yb"] + n1["ya"]) - mid0) >= 0.05 - 1e-9
        hr = datetime.fromtimestamp(ts_list[k], timezone.utc).hour
        hh = (m["close"] - ts_list[k]) / 3600.0
        hb = "<3h" if hh < 3 else "3-12h" if hh < 12 else "12-24h" if hh < 24 else "24-48h" if hh < 48 else ">48h"
        byhour[hr][0] += 1; byhour[hr][1] += j; byh[hb][0] += 1; byh[hb][1] += j; events[m["event"]][0] += 1; events[m["event"]][1] += j
print("  by UTC hour of the posting frame: " + " ".join(f"{h:02d}h:{v[1]}/{v[0]}" for h, v in sorted(byhour.items())))
print("  by hours to close: " + " ".join(f"{h}:{v[1]}/{v[0]}" for h, v in sorted(byh.items())))
print("  by event: " + " ".join(f"{e[2:]}:{v[1]}/{v[0]}" for e, v in sorted(events.items())))
print("\nFIRST 6 VARIANT-A FILLS (for hand verification against engine/broker.py rules)")
recs, _ = sim("A")
for r in recs[:6]:
    print(f"  {iso(ts_list[r['k']])} {r['mid']} {r['side']} L={r['L']} q={r['q']} spread_ticks={r['sp']:.0f} M_mid={r['m_mid']} M_bid={r['m_bid']}")
