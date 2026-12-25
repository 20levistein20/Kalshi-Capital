"""LADDERFAIR-110 build: synthetic-ladder self-check of the pure fit in p1_ladder_loo_rv.py (research only).
Run: python3 -I research/notes/ladderfair-110-build-selfcheck.py"""
import random
import pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'scripts'))
from strategies.p1_crude.p1_ladder_loo_rv import LadderLooRv as L
from engine.sdk import norm_cdf
P = L.PARAMS
def ladder(c, w, ks, noise=0.0, rng=None):
    out = []
    for k in ks:
        p = 1 - norm_cdf((k - c) / w)
        if noise: p += rng.uniform(-noise, noise)
        out.append(round(min(0.99, max(0.01, p)), 3))
    return out
def flags(ks, ps, thr=0.05):
    rs = L.loo(ks, ps, P["robust"], P["w_min_spacings"], P["min_rungs"])
    fl = []
    for i, (fair, c, w, rms, why) in enumerate(rs):
        if fair is None or rms > P["rms_max"] or not (P["fair_lo"] <= fair <= P["fair_hi"]): continue
        if abs(fair - ps[i]) >= thr: fl.append((i, round(fair, 3), ps[i]))
    return fl, rs
ks = [86 + 0.5 * i for i in range(13)]
c, w = 88.4, 0.9
clean = ladder(c, w, ks)
print("clean flags:", flags(ks, clean)[0])
fails = 0
for j in range(len(ks)):
    for sgn in (+1, -1):
        ps = list(clean); ps[j] = round(ps[j] + sgn * 0.08, 3)
        if not (0.01 < ps[j] < 0.99): continue
        fl, rs = flags(ks, ps)
        # a displaced rung is only testable if it is a candidate (fair in band); report
        cand = P["fair_lo"] <= clean[j] <= P["fair_hi"]
        got = [x[0] for x in fl]
        ok = (got == [j]) if cand else (got == [])
        if not ok: fails += 1
        print(j, "%+d" % sgn, "cand" if cand else "wing", "flagged", got, "OK" if ok else "FAIL")
print("fails", fails)
# the fit recovers c, w
f = L.fit(ks, clean); print("fit", f)
# noisy ladder: displaced rung, noise +-1c
rng = random.Random(3); nf = 0; tot = 0
for t in range(200):
    ps = ladder(c, w, ks, 0.01, rng); j = rng.choice([i for i in range(len(ks)) if 0.15 < clean[i] < 0.85]); ps[j] = round(ps[j] + 0.08, 3)
    fl, _ = flags(ks, ps, 0.05); got = [x[0] for x in fl]
    tot += 1; nf += (j in got); fp = [g for g in got if g != j]
    if fp: print("false pos", t, j, got)
print("noisy: found %d/%d" % (nf, tot))
