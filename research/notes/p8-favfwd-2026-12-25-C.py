#!/usr/bin/env python3
"""Blind second implementation (C) of the frozen favourite-forward rule. Run: python3 -I <this file>.
Reads only data/snaps, data/meta/settled.json, data/meta/settle_values.json. Paper only; writes nothing."""
import glob, gzip, json, math, os, random, datetime as dt
from fractions import Fraction
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SERIES = ("KXWTI", "KXBRENTD", "KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXNATGASD")
HORIZONS = (8, 4, 2, 1)
LO, HI, MAXSPR, TARGET = 0.85, 0.97, 0.05, 0.90
SEED, NBOOT = 20261225, 10000
EPS = 1e-9
UTC = dt.timezone.utc
def iso(t): return dt.datetime.fromtimestamp(t, UTC).strftime("%m-%d %H:%M:%SZ")
def r6(x): return round(x, 6)

def fee_per_contract(ask, mode="cent"):
    """taker fee per contract in dollars. cent: ceil(0.07*100*P*(1-P)) rounded UP to the cent on the 100-lot,
    /100.  dollar: LITERAL reading, ceil to a whole dollar on the 100-lot, /100 (sensitivity only)."""
    raw = 0.07 * 100 * ask * (1 - ask)
    if raw <= 0: return 0.0
    if mode == "cent": return math.ceil(raw * 100 - EPS) / 100.0 / 100.0
    return math.ceil(raw - EPS) / 100.0

flags = []
settled = json.load(open(f"{ROOT}/data/meta/settled.json"))
sv = json.load(open(f"{ROOT}/data/meta/settle_values.json"))

# ---- load frames
frames = []
for f in sorted(glob.glob(f"{ROOT}/data/snaps/*/*.json.gz")):
    try: d = json.load(gzip.open(f))
    except Exception as e:
        flags.append(f"UNREADABLE FRAME {f}: {e}"); continue
    if not d.get("ok", False):
        flags.append(f"frame not ok, skipped: {f}"); continue
    frames.append((d["ts"], f, d))
frames.sort(key=lambda x: x[0])
print(f"frames loaded: {len(frames)}  first {iso(frames[0][0])}  last {iso(frames[-1][0])}")

# ---- events: markets per frame, real close time
ev_close = defaultdict(set)
for ts, f, d in frames:
    for m in d["markets"]:
        if m["series"] in SERIES: ev_close[m["event"]].add(m["close"])
events = {}
for e, cs in sorted(ev_close.items()):
    close = None
    if len(cs) == 1: close = next(iter(cs))
    else: flags.append(f"EVENT {e}: several close times in frames {sorted(cs)} - excluded")
    s = sv.get(e)
    if close is not None and s is not None and abs(s["close"] - close) > 1:
        flags.append(f"EVENT {e}: frame close {iso(close)} != settle_values close {iso(s['close'])} - excluded"); close = None
    if close is not None and s is None:
        flags.append(f"EVENT {e}: close {iso(close)} known but NO settle_values print (unresolved) - excluded")
        close = None
    if close is None and len(cs) == 1 and e not in sv: pass
    events[e] = close
for e in sorted(events):
    if events[e] is None and not any(e in x for x in flags):
        flags.append(f"EVENT {e}: close time could not be determined")

# ---- build clusters
def favourite_sides(mk):
    out = []
    yb, ya = mk.get("yb"), mk.get("ya")
    st = mk["strike"]["floor"]
    if mk["strike"].get("type") != "greater": return out
    if ya is not None and yb is not None:       # YES side
        ask, bid, sz = r6(ya), r6(yb), mk.get("yas")
        if LO - EPS <= ask <= HI + EPS and ask - bid <= MAXSPR + EPS: out.append(("YES", ask, bid, sz, st))
    if yb is not None and ya is not None:       # NO side: ask = 1-yb, bid = 1-ya
        ask, bid, sz = r6(1 - yb), r6(1 - ya), mk.get("ybs")
        if LO - EPS <= ask <= HI + EPS and ask - bid <= MAXSPR + EPS: out.append(("NO", ask, bid, sz, st))
    return out

clusters = []   # dicts
nocl = []       # (event,h,reason)
for e, close in sorted(events.items()):
    if close is None: continue
    for h in HORIZONS:
        hi_t, lo_t = close - h * 3600, close - h * 3600 - 3600
        cand = [x for x in frames if lo_t - EPS <= x[0] <= hi_t + EPS and any(m["event"] == e for m in x[2]["markets"])]
        if not cand: nocl.append((e, h, "no frame in window")); continue
        ts, f, d = cand[-1]
        mk = [m for m in d["markets"] if m["event"] == e]
        best = None
        for m in mk:
            for side, ask, bid, sz, st in favourite_sides(m):
                key = (round(abs(ask - TARGET), 9), st)
                if best is None or key < best[0]: best = (key, m, side, ask, bid, sz, st)
        if best is None: nocl.append((e, h, "no favourite side in frame")); continue
        _, m, side, ask, bid, sz, st = best
        res = settled.get(m["id"])
        if res is None:
            flags.append(f"OUTCOME NOT FOUND: rung {m['id']} (event {e}, h={h}) - cluster excluded"); continue
        yes_pay = res[0]
        pay = yes_pay if side == "YES" else 1 - yes_pay
        # cross-check against settlement print
        chk = (sv[e]["v"] > st) == (yes_pay == 1.0)
        if not chk: flags.append(f"OUTCOME/PRINT MISMATCH: rung {m['id']} payout {yes_pay} print {sv[e]['v']} strike {st}")
        fee = fee_per_contract(ask); feeD = fee_per_contract(ask, "dollar")
        clusters.append(dict(event=e, day=iso(close)[:5], h=h, ts=ts, rung=m["id"], side=side, ask=ask, bid=bid, size=sz,
                             strike=st, pay=pay, net=(pay - ask - fee) * 100, netD=(pay - ask - feeD) * 100, fee=fee * 100, chk=chk))

# ---- statistics
def pb_tail(asks, k):
    ps = [Fraction(str(a)) for a in asks]
    dist = [Fraction(1)]
    for p in ps:
        new = [Fraction(0)] * (len(dist) + 1)
        for i, q in enumerate(dist): new[i] += q * (1 - p); new[i + 1] += q * p
        dist = new
    return float(sum(dist[k:]))

def boot(cl, key="net"):
    if not cl: return None
    byev = defaultdict(list)
    for c in cl: byev[c["event"]].append(c[key])
    evs = list(byev); rng = random.Random(SEED); ms = []
    for _ in range(NBOOT):
        v = []
        for _ in evs: v += byev[rng.choice(evs)]
        ms.append(sum(v) / len(v))
    ms.sort(); return ms[int(0.05 * NBOOT)], ms[int(0.95 * NBOOT) - 1]

def row(label, cl):
    n = len(cl)
    if n == 0: return f"{label:<26}{0:>4}   -"
    w = sum(c["pay"] for c in cl); ma = sum(c["ask"] for c in cl) / n; mn = sum(c["net"] for c in cl) / n
    lo, hi = boot(cl); p = pb_tail([c["ask"] for c in cl], int(round(w)))
    return f"{label:<26}{n:>4}{int(w):>6}{ma:>9.4f}{mn:>+11.3f}   [{lo:+8.3f},{hi:+8.3f}]{p:>10.4f}"

hdr = f"{'':<26}{'clus':>4}{'wins':>6}{'meanAsk':>9}{'net c/ct':>11}   {'90% boot interval':<19}{'p(W>=obs)':>10}"
dates = sorted(set(iso(c)[:5] for c in [e for e in [ev for ev in events.values() if ev]] ) | {"12-20", "12-21", "12-22", "12-23", "12-24", "12-25"}) if False else None
alld = sorted({iso(c)[:5] for c in events.values() if c} | {"12-20", "12-21", "12-22", "12-23", "12-24", "12-25"})
print(f"\nrule: ask in [{LO},{HI}], spread<={MAXSPR}, closest to {TARGET}; fee cent-ceil on 100-lot; bootstrap over ladder-days seed {SEED} n={NBOOT}")
print("net = payout - ask - fee, cents per contract; p = exact Poisson-binomial P(wins >= observed), win prob = own ask")
for d in alld:
    nev = sum(1 for e, c in events.items() if c and iso(c)[:5] == d)
    print(f"\n=== settle date {d}  (universe events with a real close that day: {nev}) ===")
    if nev == 0: print("  no universe events close this date (none in recorded frames)"); continue
    print(hdr)
    for h in HORIZONS: print(row(f"h={h}", [c for c in clusters if c["day"] == d and c["h"] == h]))
    print(row("all h (not independent)", [c for c in clusters if c["day"] == d]))
print("\n=== TOTAL, all settle dates ===")
print(hdr)
for h in HORIZONS: print(row(f"h={h}", [c for c in clusters if c["h"] == h]))
print(row("all h pooled (not indep.)", clusters))
print("\nSensitivity: LITERAL whole-dollar fee ceil on the 100-lot (mean net c/ct, same clusters):")
for h in HORIZONS:
    cl = [c for c in clusters if c["h"] == h]
    if cl:
        lo, hi = boot(cl, "netD"); print(f"  h={h}: n={len(cl)} meanNet={sum(c['netD'] for c in cl)/len(cl):+.3f} [{lo:+.3f},{hi:+.3f}]  (cent-fee mean {sum(c['net'] for c in cl)/len(cl):+.3f}, mean fee {sum(c['fee'] for c in cl)/len(cl):.3f}c)")
print("\nclusters not formed:")
for e, h, why in nocl: print(f"  {e} h={h}: {why}")
print(f"  total not formed: {len(nocl)}; formed: {len(clusters)}; universe events with close: {sum(1 for c in events.values() if c)}")
small = [c for c in clusters if c["size"] is None or c["size"] < 1]
print(f"  selected clusters with taker size < 1 contract or missing: {len(small)}")
print("\n=== EVERY SELECTED CLUSTER ===")
print(f"{'event':<24}{'h':>2} {'frame ts (UTC)':<16}{'unix ts':>15} {'rung id':<34}{'side':<4}{'strike':>9}{'ask':>6}{'bid':>6}{'size':>10}{'payout':>7}{'net c':>8}{'chk':>4}")
for c in sorted(clusters, key=lambda c: (c["day"], c["event"], -c["h"])):
    print(f"{c['event']:<24}{c['h']:>2} {iso(c['ts']):<16}{c['ts']:>15.1f} {c['rung']:<34}{c['side']:<4}{c['strike']:>9}{c['ask']:>6.2f}{c['bid']:>6.2f}{(c['size'] if c['size'] is not None else -1):>10.2f}{c['pay']:>7.0f}{c['net']:>+8.2f}{'ok' if c['chk'] else 'BAD':>4}")
print("\n=== FLAGS ===")
for fl in flags: print(" -", fl)
if not flags: print(" (none)")
