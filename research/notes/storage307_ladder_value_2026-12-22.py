"""STORAGE-307 part 2 (read-only; python3 -I <this> <repo>): (a) the KXEIACRUDEW-26DEC23 ladder as read from the connector 2026-12-22T07:17:39Z, normal fit;
(b) an UPPER-BOUND replay of what API information is worth against a ladder that ignores the API: hypothetical ladder = normal(centre = last level, sd 3.40),
rungs every 1.0 within +-5.5 of the centre, quoted mid +-0.5c half spread; model = centre lam*API with lam from a LEAVE-ONE-OUT slope through the origin, sd = LOO residual sd.
Outcome = realised EIA weekly change. 23 weeks Jun-Dec 2026 (pairs from storage307_api_eia_2026-12-22.py). This is NOT a test of Kalshi pricing (no historical ladder exists); it is the
ceiling if the Kalshi ladder never reacted to the API and its centre sat at the last level."""
import sys, math, statistics as st, importlib.util, itertools
root = sys.argv[1]
spec = importlib.util.spec_from_file_location('fees', root + '/engine/fees.py'); fees = importlib.util.module_from_spec(spec); spec.loader.exec_module(fees)
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
FEE = {'fee': ['k', 1.0, 0]}
# (a) connector get_event_odds KXEIACRUDEW-26DEC23, fetched 2026-12-22T07:17:39Z: K -> (yes bid, yes ask, bid size, ask size)
lad = {417: (.92, .93, 1593, 13634), 418: (.88, .89, 890, 16489), 419: (.81, .82, 931, 9208), 420: (.71, .73, 1276, 8597), 421: (.59, .63, 15, 7235),
       422: (.46, .51, 5, 6189), 423: (.38, .40, 1231, 5263), 424: (.28, .29, 1161, 5000), 425: (.19, .21, 9523, 4794), 426: (.12, .13, 15162, 1413),
       427: (.07, .08, 11159, 860), 428: (.03, .04, 16328, 1369)}
oi = {428: 22, 427: 2, 426: 0, 425: 0, 424: .91, 423: 0, 422: 0, 421: 38.68, 420: 15, 419: 12, 418: 9, 417: 10}
mid = {k: (b + a) / 2 for k, (b, a, _, _) in lad.items()}
best = None
for c in [x / 100 for x in range(41800, 42600, 2)]:
    for s in [x / 100 for x in range(200, 600, 2)]:
        e = sum((mid[k] - (1 - Phi((k - c) / s))) ** 2 for k in mid)
        if best is None or e < best[0]: best = (e, c, s)
print('(a) normal fit to rung mids: centre %.2f sd %.2f rms err %.2fc ; last level 422.5 (Dec 11) -> implied change %+.2f' % (best[1], best[2], 100 * math.sqrt(best[0] / 12), best[1] - 422.5))
print('    total open interest on all 12 rungs: %.2f contracts; touch ask sizes %d-%d, bid sizes %d-%d' % (sum(oi.values()), min(v[3] for v in lad.values()), max(v[3] for v in lad.values()), min(v[2] for v in lad.values()), max(v[2] for v in lad.values())))
print('    spreads (c):', {k: round(100 * (a - b)) for k, (b, a, _, _) in lad.items()})
# (b)
pairs = [(-6.07, -3.775), (-0.4, 2.998), (2.6, 2.01), (3.3, -7.167), (2.69, 2.479), (9.07, 17.423), (4.2, 0.095), (-2.6, -4.45), (-0.3, -0.391), (7.14, -0.64),
         (1.79, 2.969), (1.02, 0.922), (-2.09, -3.186), (-11.1, -8.557), (-4.93, -3.06), (-2.031, -1.892), (-5.267, -0.865), (9.0, 4.657), (5.3, 3.38),
         (0.126, 1.109), (-1.191, 3.288), (2.231, 2.362), (-1.432, -2.074)]
n = len(pairs)
print('\n(b) replay: n=%d weeks; |API| >= 3 in %d weeks' % (n, sum(abs(a) >= 3 for a, _ in pairs)))
def run(thr, lam_fixed=None, sd0=3.40, verbose=False, qty=100, calib=False):
    tot = 0; trades = 0; per = []
    for i, (a, y) in enumerate(pairs):
        tr = [p for j, p in enumerate(pairs) if j != i]
        lam = lam_fixed if lam_fixed is not None else sum(p[0] * p[1] for p in tr) / sum(p[0] ** 2 for p in tr)
        sd = math.sqrt(sum((p[1] - lam * p[0]) ** 2 for p in tr) / (len(tr) - 1))
        c_model = lam * a
        if calib: sd0 = math.sqrt(sum(p[1] ** 2 for p in tr) / (len(tr) - 1))  # stale ladder calibrated to the unconditional sd of the other weeks
        wk = []
        for k in range(-5, 6):  # rung strike k relative to last level (>k)
            p0 = 1 - Phi((k - 0.0) / sd0)                       # hypothetical stale ladder mid
            yes_ask, yes_bid = min(.99, p0 + .005), max(.01, p0 - .005)
            pm = 1 - Phi((k - c_model) / sd)
            win = 1.0 if y > k else 0.0
            # buy YES at ask
            fy = fees.fee({}, FEE, yes_ask, qty) / qty
            ey = pm - yes_ask - fy
            no_ask = 1 - yes_bid
            fn = fees.fee({}, FEE, no_ask, qty) / qty
            en = (1 - pm) - no_ask - fn
            if max(ey, en) >= thr:
                if ey >= en: wk.append(win - yes_ask - fy)
                else: wk.append((1 - win) - no_ask - fn)
        if wk:
            trades += len(wk); tot += sum(wk); per.append((i, a, y, len(wk), sum(wk) / len(wk)))
    return trades, tot, per
for thr in (0.03, 0.05, 0.08):
    t, tot, per = run(thr)
    print('   model-edge threshold %.0fc: rung-trades %3d in %2d weeks, realised net %+.1fc/contract avg (sum %+.2f per 1 contract each)' % (100 * thr, t, len(per), 100 * tot / t if t else float('nan'), tot))
t, tot, per = run(0.05)
print('   weekly detail at 5c (week idx, API, EIA, rungs, avg net):'); [print('     ', p[0], p[1], round(p[2], 2), p[3], '%+.3f' % p[4]) for p in per]
w = [p[4] for p in per]
print('   week-level mean %+.3f sd %.3f n=%d -> se %.3f (the unit of inference is the week, not the rung)' % (st.mean(w), st.stdev(w), len(w), st.stdev(w) / math.sqrt(len(w))))
# CALIBRATED-STALE counterfactual: the ladder ignores the API but its sd equals the LOO unconditional sd of EIA changes (so width mispricing is removed)
print('\n(b2) calibrated-stale counterfactual (ladder = N(0, LOO unconditional sd), ignores API): isolates the API information')
for thr in (0.03, 0.05, 0.08):
    t, tot, per = run(thr, calib=True)
    w = [q[4] for q in per]
    print('   threshold %.0fc: rung-trades %3d in %2d weeks, net %+.1fc/ct ; week-level mean %+.3f se %.3f' % (100 * thr, t, len(per), 100 * tot / t if t else float('nan'), st.mean(w), st.stdev(w) / math.sqrt(len(w))))
t, tot, per = run(0.05, calib=True)
print('   weekly detail (idx, API, EIA, rungs, avg net):'); [print('     ', q[0], q[1], round(q[2], 2), q[3], '%+.3f' % q[4]) for q in per]
tc, totc, perc = run(0.05, lam_fixed=0.0, calib=True)
print('   control lam=0 under calibrated-stale: rung-trades %d (model == ladder, so trades only where LOO sd differs)' % tc)
# width-only control (the uncalibrated one): what the narrow-ladder confound alone pays
t1, tot1, per1 = run(0.05, lam_fixed=0.0)
print('   width-only control (lam=0, ladder sd 3.40): rung-trades %d net %+.1fc/ct' % (t1, 100 * tot1 / t1 if t1 else float('nan')))
# baseline: same rule with lam = 0 (no API): trades should be ~0 and mean ~ -fees
t0, tot0, per0 = run(0.05, lam_fixed=0.0)
print('   control lam=0 (model = stale ladder itself, sd 3.83->LOO): rung-trades %d' % t0)
# ladder that is stale at a centre off by consensus error: sd0 wider 4.0 (a ladder that is already wider)
for sd0 in (3.0, 4.0, 4.5):
    t, tot, per = run(0.05, sd0=sd0)
    print('   stale-ladder sd %.1f: trades %d weeks %d net %+.1fc/ct' % (sd0, t, len(per), 100 * tot / t if t else float('nan')))
print('\n(c) fee arithmetic (engine/fees.fee, taker, 100 lots): ', {p: round(fees.fee({}, FEE, p, 100), 2) for p in (.10, .30, .50, .70, .90)}, '$ per 100 contracts')

# (d) worked example against the 07:17Z ladder if it did NOT move after an API print A (fair centre = 422.5 + lam*A, lam 0.5, sd 3.83 = LOO residual sd of the 23-week fit)
print('\n(d) worked example vs the 07:17Z ladder, stale case; fair centre 422.5 + 0.5*A, sd 3.83; best rung by (fair - ask - fee) at 100 lots')
for A in (-8.0, -6.0, -4.0, 4.0, 6.0, 8.0):
    cf = 422.5 + 0.5 * A; best = None
    for k, (b, a, bs, as_) in lad.items():
        pm = 1 - Phi((k - cf) / 3.83)
        ey = pm - a - fees.fee({}, FEE, a, 100) / 100
        en = (1 - pm) - (1 - b) - fees.fee({}, FEE, 1 - b, 100) / 100
        for side, e, px, sz in (('YES', ey, a, as_), ('NO', en, 1 - b, bs)):
            if best is None or e > best[0]: best = (e, k, side, px, sz, pm)
    e, k, side, px, sz, pm = best
    print('   API %+5.1f: fair centre %.2f vs ladder 422.00 -> best %s on >%d at %.2f (displayed size %d), model P(>K)=%.3f, net edge %+.1fc/ct after fee' % (A, cf, side, k, px, sz, pm, 100 * e))
