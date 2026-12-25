"""P4 tax-step calendar 2026-12-25: which ladders in the LEDGER (data/snaps, synced 12-25) already span a Georgia/Ohio step?
Same normal-ladder fit as research/notes/crack-r-20261224-ladder-shift.py (rung mids in (0.04,0.96), grid mu x sd, least squares).
Prints: newest-frame listing census for every AAA ladder event; normal fit of M-26DEC31, D-26DEC25, W-26DEC28 at the newest frame;
the M-26DEC31 centre path over frames; what a 0-0.06c (Georgia day 0) or 1.19c shift does to each rung's P(YES); projected listing times
from the observed open times (listing rule measured on D, W, state books).
Run: python3 -I research/notes/p4-tax-steps-2026-12-25-ladder.py  (repo root)"""
import gzip, json, glob, os, sys, math, datetime as dt
root = os.getcwd()
Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
utc = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%MZ")
files = sorted(glob.glob(os.path.join(root, "data/snaps/*/*.json.gz")))
def load(f): return json.load(gzip.open(f))
last = load(files[-1])
print(f"ledger frames: {len(files)}; newest {utc(last['ts'])} ({files[-1][-20:]})\n")
# ---- census at newest frame + all-frame first sighting of the target events
targets = ("KXAAAGASW-27JAN04", "KXAAAGASW-27JAN11", "KXAAAGASM-27JAN31", "KXAAAGASD-26DEC26", "KXAAAGASD-26DEC28", "KXAAAGASD-26DEC31", "KXAAAGASD-27JAN01", "KXAAAGASD-27JAN04")
seen = set(); ev_open = {}
for f in files:
    d = load(f)
    for m in d["markets"]:
        e = m["event"][2:]
        seen.add(e)
        if m["event"] in ("K:KXAAAGASW-26DEC28", "K:KXAAAGASD-26DEC25", "K:KXAAAGASM-26DEC31", "K:KXAAAGASCDGA-26DEC25", "K:KXAAAGASCDOH-26DEC25"):
            ev_open[m["event"]] = min(ev_open.get(m["event"], 1e18), m.get("open") or 1e18)
print("target events present in ANY ledger frame:", {t: (t in seen) for t in targets})
nm = {}
for m in last["markets"]:
    if m["event"].startswith("K:KXAAAGAS") and not m["event"].startswith("K:KXAAAGASCD"):
        nm[m["event"][2:]] = nm.get(m["event"][2:], 0) + 1
print("AAA ladder events at newest frame (n markets):", nm, "\n")
def rungs(frame, event):
    out = []; close = None
    for m in frame["markets"]:
        if m["event"] != "K:" + event: continue
        close = m["close"]
        try: K = float(m["id"].rsplit("-", 1)[1])
        except ValueError: continue
        out.append((K, m.get("yb"), m.get("ya")))
    return out, close
def fit(rs):
    pts = [(K, (b + a) / 2) for K, b, a in rs if b is not None and a is not None and 0.04 < (b + a) / 2 < 0.96]
    if len(pts) < 3: return None
    best = None
    for i in range(0, 600):
        mu = 3.15 + i * 0.0005
        for j in range(0, 90):
            sg = 0.004 + j * 0.0005
            e = sum((1 - Phi((K - mu) / sg) - p) ** 2 for K, p in pts)
            if best is None or e < best[0]: best = (e, mu, sg, len(pts))
    return best
fits = {}
for ev, label in (("KXAAAGASD-26DEC25", "settles 12-25 print"), ("KXAAAGASW-26DEC28", "settles 12-28 print"), ("KXAAAGASM-26DEC31", "settles 12-31 print = Georgia day 0")):
    rs, close = rungs(last, ev); b = fit(rs); lead = (close - last["ts"]) / 86400
    print(f"{ev} ({label}); close {utc(close)}; lead {lead:.2f} d; rungs {len(rs)}")
    print("   K      bid   ask   mid")
    for K, yb, ya in sorted(rs):
        print(f"   {K:.3f} {str(yb):>5} {str(ya):>5}  " + (f"{(yb+ya)/2:.3f}" if yb is not None and ya is not None else "one-sided"))
    if b:
        fits[ev] = b; print(f"   normal fit: centre {b[1]:.4f}  sd {100*b[2]:.2f}c  ({b[3]} interior two-sided rungs, sse {b[0]:.5f})")
    else: print("   fit: < 3 interior two-sided rungs")
    print()
# ---- is the step inside? shift of the centre vs the ladder
if "KXAAAGASM-26DEC31" in fits:
    _, mu, sg, n = fits["KXAAAGASM-26DEC31"]
    print("M-26DEC31: change in fitted P(YES) at each interior rung if the print is shifted UP by s cents relative to the ladder (tick of rungs is 1c):")
    print("   K      P(now)   s=0.03c   s=0.06c   s=0.59c   s=1.19c")
    for K in (3.28, 3.30, 3.32, 3.34, 3.36, 3.38):
        p0 = 1 - Phi((K - mu) / sg)
        print(f"   {K:.2f}  {p0:6.3f}  " + "  ".join(f"{(1-Phi((K-mu-s/100)/sg))-p0:+8.4f}" for s in (0.03, 0.06, 0.59, 1.19)))
    print("   Max move at s=0.06c (Georgia day-0 ceiling) vs the half-spread of 1-2c on the same rungs: sub-tick, not resolvable by any rung.")
    rsd, _ = rungs(last, "KXAAAGASD-26DEC25")
    two = sorted((K, (bb + aa) / 2) for K, bb, aa in rsd if bb is not None and aa is not None and 0.04 < (bb + aa) / 2 < 0.99)
    if len(two) >= 2:
        (k1, p1), (k2, p2) = two[0], two[1]   # D-25 settles in <1 day: centre = linear interpolation to P(YES)=0.5 between its two interior rungs
        dc = k1 + (k2 - k1) * (p1 - 0.5) / (p1 - p2) if p1 > 0.5 > p2 else float("nan")
        print(f"   D-25 centre (P=0.5 interpolated between {k1} and {k2}): {dc:.4f};  M centre {mu:.4f}: expected drift 12-25 -> 12-31 = {100*(mu-dc):+.2f}c; Georgia day-0 ceiling 0.06c = {0.06/abs(100*(mu-dc)):.1%} of that drift and {0.06/(100*sg):.1%} of the M ladder sd ({100*sg:.2f}c)")
    print()
# ---- M centre path over frames
print("M-26DEC31 fitted centre / sd by frame (every 24th frame, >=3 interior two-sided rungs):")
k = 0
for f in files:
    d = load(f); rs, close = rungs(d, "KXAAAGASM-26DEC31"); b = fit(rs) if rs else None
    if b:
        k += 1
        if k % 24 == 1 or f == files[-1]: print(f"   {utc(d['ts'])}  lead {(close-d['ts'])/86400:5.2f}d  centre {b[1]:.4f}  sd {100*b[2]:.2f}c  rungs {b[3]}")
print()
# ---- listing schedule (measured open times)
print("MEASURED listing rule (earliest 'open' among each event's markets in the ledger):")
for e, o in sorted(ev_open.items()):
    print(f"   {e[2:]:24s} first open {utc(o)}")
print("   -> D ladder and state daily books open ~13:00Z on the day BEFORE the print date; W ladder opened Mon 12-21 15:15Z for the 12-28 print (the previous print's expiry is 15:00Z).")
print("PROJECTED (rule applied, not yet observed): D-26DEC26 12-25 ~13:00Z; W-27JAN04 Mon 12-28 ~15:15Z; D-26DEC31 12-30 ~13:00Z; D-27JAN01 12-31 ~13:00Z;")
print("   KXAAAGASCDGA-26DEC31 12-30 ~13:00Z; KXAAAGASCDOH-27JAN03 01-02 ~13:00Z; W-27JAN11 Mon 01-04 ~15:15Z; M-27JAN31 date not observed.")
