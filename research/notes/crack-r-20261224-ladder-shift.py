"""CRACK-210: what a known national step of s cents is worth on a weekly AAA ladder, using the REAL recorded W-28 ladder
(KXAAAGASW-26DEC28, first recorded 2026-12-21 15:37Z = 6.5 days before its close) as the stand-in for the W-04JAN ladder
that will be listed about 2026-12-28 at the same lead.  Normal fit to the rung mids per frame; edge = P(true) - ask - taker fee.
Run: python3 -I research/notes/crack-r-20261224-ladder-shift.py  (repo root)"""
import gzip, json, glob, os, sys, math, csv, statistics as st
root = os.getcwd(); sys.path.insert(0, root)
from engine.fees import kalshi_fee
Phi = lambda x: 0.5 * (1 + math.erf(x / math.sqrt(2)))
frames = []
for f in sorted(glob.glob(os.path.join(root, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(f))
    rungs = []
    close = None
    for m in d["markets"]:
        if m["event"] != "K:KXAAAGASW-26DEC28": continue
        close = m["close"]
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None: continue
        K = float(m["id"].rsplit("-", 1)[1])
        rungs.append((K, yb, ya))
    if rungs and close: frames.append((d["ts"], close, rungs, f))
def fit(rungs):
    pts = [(K, (b + a) / 2) for K, b, a in rungs if 0.04 < (b + a) / 2 < 0.96]
    if len(pts) < 3: return None
    best = None
    for mu in [3.20 + i * 0.0005 for i in range(0, 500)]:
        for sg in [0.004 + j * 0.0005 for j in range(0, 80)]:
            e = sum((1 - Phi((K - mu) / sg) - p) ** 2 for K, p in pts)
            if best is None or e < best[0]: best = (e, mu, sg, len(pts))
    return best
rows = []
for ts, close, rungs, f in frames:
    lead = (close - ts) / 86400
    b = fit(rungs)
    if b: rows.append((lead, b[1], b[2], b[3], f))
print("W-28 ladder: frames with >=3 interior two-sided rungs:", len(rows), "of", len(frames))
print("lead(d)  centre   sd(c)  n_rungs   (every 12th frame)")
for r in rows[::12]: print(f"{r[0]:6.2f}  {r[1]:.4f}  {100*r[2]:5.2f}   {r[3]}")
early = [r for r in rows if 5.5 <= r[0] <= 6.6]
mu0 = st.median(r[1] for r in early); sg0 = st.median(r[2] for r in early)
print(f"\nframes at lead 5.5-6.6 d: n={len(early)}  median centre {mu0:.4f}  median sd {100*sg0:.2f}c")
# half-spread of interior rungs in those frames
hs = []
for ts, close, rungs, f in frames:
    lead = (close - ts) / 86400
    if 5.5 <= lead <= 6.6:
        for K, b, a in rungs:
            if 0.1 < (a + b) / 2 < 0.9: hs.append((a - b) / 2)
half = st.median(hs) if hs else 0.015
print(f"median interior half-spread at those leads: {100*half:.2f}c  (n={len(hs)})")
ch = []
g = {x["date"]: float(x["mid"]) for x in csv.DictReader(open(os.path.join(root, "research/notes/p4-aaa-history-2026-12-24/gas_prints.csv")))}
ks = sorted(g)
for i in range(1, len(ks)): ch.append((g[ks[i]] - g[ks[i - 1]]) * 100)
print(f"AAA gas 1-day change over {len(ch)} days: mean {st.mean(ch):.2f}c  sd {st.pstdev(ch):.2f}c")
print("\nEDGE IF THE LADDER ENTIRELY IGNORES A STEP s (cents) THAT THE PRINT WILL CONTAIN (taker at ask = model mid + half-spread, 100 lots):")
print(" s(c)  best rung K   P_mkt  P_true   ask    fee/ct   edge/ct   | edge if ladder already embeds 50% of s")
def best_edge(s):
    out = None
    for i in range(-40, 41):
        K = round(mu0 + i * 0.01, 2)
        pm = 1 - Phi((K - mu0) / sg0); pt = 1 - Phi((K - mu0 - s / 100) / sg0)
        if not (0.10 < pm < 0.90): continue   # interior rungs only: no deep-ITM 'certainty carry' in this table
        ask = min(0.99, pm + half)
        fee = kalshi_fee(ask, 100) / 100
        e = pt - ask - fee
        if out is None or e > out[0]: out = (e, K, pm, pt, ask, fee)
    return out
for s in (0.25, 0.5, 0.8, 1.0, 1.33):
    e, K, pm, pt, ask, fee = best_edge(s); e2 = best_edge(s * 0.5)[0]
    print(f"{s:5.2f}  {K:.2f}      {pm:.3f}  {pt:.3f}  {ask:.3f}  {fee:.4f}  {e:+.4f}   | {e2:+.4f}")
print("\nbreak-even: smallest s with a positive best-rung edge:", end=" ")
for s in [x / 100 for x in range(5, 300, 5)]:
    if best_edge(s)[0] > 0: print(f"{s:.2f}c"); break
else: print("none below 3c")
print("NOTE: P_mkt is the fitted normal, i.e. a ladder with no knowledge of the step; whether W-04JAN embeds Ohio is UNMEASURED until it lists.")

print("\nSCENARIOS for the Ohio step actually sitting in the print (EIA weight 3.45% x 38.5c = 1.33c at f=1):")
oh_full = 0.0345 * 38.5
for label, fs in (("Mon 2027-01-04 print (day +1)", (0.04, 0.10, 0.25)), ("Mon 2027-01-11 print (day +8)", (0.5, 0.75, 1.0))):
    for f in fs:
        s = oh_full * f
        e = best_edge(s)[0]
        print(f"  {label:32s} f={f:4.2f}  s={s:5.2f}c  best-rung edge/ct {e:+.4f}")
print("\nPOWER: events needed to see a mean surprise of s with the ladder's own sd (one-sided 5%, 80% power): n = ((1.645+0.842)*sd/s)^2")
for s in (0.5, 1.0, 1.33):
    print(f"  s={s:4.2f}c  sd={100*sg0:.2f}c  n = {((1.645+0.842)*100*sg0/s)**2:6.0f} events")
print("  -> one Ohio event can neither prove nor refute the edge; it can only test the premise (the step lands) and record the ladder's centre.")

print("\nEV per contract of ONE taker YES on the best interior rung of the W-11JAN-like ladder, 100 lots:")
print("  EV = q*edge(s_eff) + (1-q)*edge(0),  s_eff = 1.33c * f * (1-e);  q = P(Ohio holiday NOT extended) [UNMEASURED], e = share of the step the ladder already embeds [UNMEASURED]")
e0 = best_edge(0.0)[0]
print(f"  edge(0) (step absent, i.e. extended) = {e0:+.4f} per contract (half-spread + fee)")
print("   q     e     f=0.50   f=0.75   f=1.00")
for q in (0.5, 0.8, 0.95):
    for e in (0.0, 0.5, 1.0):
        vals = [q * best_edge(oh_full * f * (1 - e))[0] + (1 - q) * e0 for f in (0.5, 0.75, 1.0)]
        print(f"  {q:4.2f}  {e:4.2f}   " + "   ".join(f"{v:+.4f}" for v in vals))
