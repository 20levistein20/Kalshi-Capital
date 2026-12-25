#!/usr/bin/env python3
"""SPREADMR-250 follow-up: (1) cluster the net>0 locks of the constraint audit by (pair, UTC day) and list persistence,
(2) split frames before / after the 12-24 12:40Z cut-off of the earlier notes, (3) the AAA path-vs-terminal slack
(the only exact-tier pair that crossed): how close the touch book stays to its hard floor, by strike, and the
touch premium (touch mid - terminal-implied floor mid). Read-only. Run: python3 -I -W ignore <this file>
Pre-declared pass bar (copied from CROSSTENOR-612, so the verdict is comparable): >= 3 distinct (pair, UTC-day) clusters
with net > 0 at C >= 10, each persisting >= 2 consecutive frames, on >= 2 UTC days including a weekday; >= 8 to call proven."""
import datetime as dt, importlib.util, os, sys, glob, gzip, json
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("audit", os.path.join(HERE, "spreadmr-20261225-e-constraint-audit.py"))
A = importlib.util.module_from_spec(spec); sys.modules["audit"] = A; spec.loader.exec_module(A)

# re-run the audit but capture rows: monkeypatch main's printing by copying its row builder through a thin wrapper
import io, contextlib
rows = None
src = open(os.path.join(HERE, "spreadmr-20261225-e-constraint-audit.py")).read()
src = src.replace("    print(\"\\nparsed market-frames by series:\"", "    global ROWS\n    ROWS = rows\n    print(\"\\nparsed market-frames by series:\"")
ns = {"__name__": "audit2", "__file__": os.path.join(HERE, "spreadmr-20261225-e-constraint-audit.py")}
exec(compile(src, "audit2", "exec"), ns)
with contextlib.redirect_stdout(io.StringIO()):
    ns["main"]()
ROWS = ns["ROWS"]
frames = ns["load"]()
ts = [f[0] for f in frames]
cut = dt.datetime(2026, 12, 24, 12, 40, 0).replace(tzinfo=dt.timezone.utc).timestamp()
n_after = sum(1 for t in ts if t > cut)
print(f"frames {len(frames)}; after the 12-24 12:40Z cut-off of CROSSTENOR-610/RATIOMR-610: {n_after}")
print("\n== (1) net>0 clusters by (family, tier, pair, UTC day); executable C>=10 and net>0")
cl = defaultdict(list)
for fam in ("F1", "F2", "F3", "F4"):
    for (fi, key, g, C, net, n1, tier, desc) in ROWS[fam]:
        if g > 1e-12 and C >= 10 and net is not None and net > 0:
            day = dt.datetime.utcfromtimestamp(ts[fi]).strftime("%m-%d")
            cl[(fam, tier, key, day)].append((fi, g, C, net))
by_tier = defaultdict(lambda: [0, 0])
for (fam, tier, key, day), v in sorted(cl.items()):
    fis = sorted(x[0] for x in v)
    run = 1; mx = 1
    for i in range(1, len(fis)):
        run = run + 1 if fis[i] == fis[i-1] + 1 else 1
        mx = max(mx, run)
    wk = dt.datetime.strptime("2026-" + day, "%Y-%m-%d").weekday()
    tot = sum(x[3] for x in v)
    by_tier[(fam, tier)][0] += 1
    by_tier[(fam, tier)][1] += (1 if mx >= 2 else 0)
    if tier == "exact" or tot > 1.0:
        print(f" {fam} {tier:7s} {day} wd{wk} frames {len(v):2d} maxrun {mx} sum_net ${tot:6.2f} best C {max(x[2] for x in v):4d} max g {100*max(x[1] for x in v):.1f}c  {key[0][2:]} | {key[1][2:]}")
print("\nclusters (net>0, C>=10) and those persisting >=2 consecutive frames, by family/tier:", {k: tuple(v) for k, v in sorted(by_tier.items())})
print("\n== (2) net>0 (C>=10) pair-frames in frames after the cut-off, by tier")
late = defaultdict(int)
for fam in ("F1", "F2", "F3", "F4"):
    for (fi, key, g, C, net, n1, tier, desc) in ROWS[fam]:
        if ts[fi] > cut and g > 1e-12 and C >= 10 and net is not None and net > 0:
            late[(fam, tier)] += 1
print(dict(late) or "none")
print("\n== (3) AAA path-min vs terminal (same strike, Dec-31): cost of the YES+YES package minus $1, per frame (negative = slack)")
by_k = defaultdict(list)
for (fi, key, g, C, net, n1, tier, desc) in ROWS["F2"]:
    if "KXAAAGASMINM" in key[0] and "KXAAAGASM-" in key[1] and key[0].split("-")[-1] == key[1].split("-")[-1]:
        by_k[key[0].split("-")[-1]].append((fi, g))
for k, v in sorted(by_k.items()):
    gs = sorted(x[1] for x in v)
    print(f" K={k}: pair-frames {len(v)}  gross g (c) min {100*gs[0]:.1f} p50 {100*gs[len(gs)//2]:.1f} max {100*gs[-1]:.1f}  frames with g>=-2c: {sum(1 for x in gs if x >= -0.02)}")
print("\n== (3b) same for AAA path-max vs terminal (MAXM vs M)")
by_k = defaultdict(list)
for (fi, key, g, C, net, n1, tier, desc) in ROWS["F2"]:
    if "KXAAAGASMAXM" in key[0] and "KXAAAGASM-" in key[1] and key[0].split("-")[-1] == key[1].split("-")[-1]:
        by_k[key[0].split("-")[-1]].append((fi, g))
for k, v in sorted(by_k.items()):
    gs = sorted(x[1] for x in v)
    print(f" K={k}: pair-frames {len(v)}  gross g (c) min {100*gs[0]:.1f} p50 {100*gs[len(gs)//2]:.1f} max {100*gs[-1]:.1f}  frames with g>=-2c: {sum(1 for x in gs if x >= -0.02)}")
print("\n== (3c) the gold touch book vs the gold terminal, same lock, exact tier: nearest approach")
near = []
for (fi, key, g, C, net, n1, tier, desc) in ROWS["F2"]:
    if tier == "exact" and "GOLD" in key[0]:
        near.append((g, fi, desc))
near.sort(reverse=True)
for g, fi, d in near[:4]:
    print(f"  g={100*g:.1f}c frame {fi}  {d}")
print("  Pyth path-vs-terminal exact pairs by underlying, best g (c):")
best = defaultdict(lambda: -9)
for (fi, key, g, C, net, n1, tier, desc) in ROWS["F2"]:
    if tier == "exact":
        u = key[0].split("-")[0][2:]
        best[u] = max(best[u], g)
for u, g in sorted(best.items()):
    print(f"   {u:16s} best g {100*g:.1f}c")
print("\n== (4) exact-tier F2 net>0 (C>=10) pair-frames EXCLUDING same-strike PMIN pairs (tie state: MINM 'lower than K' + terminal 'strictly greater than K' both NO at S_T == K)")
n_all = n_ex = 0
for (fi, key, g, C, net, n1, tier, desc) in ROWS["F2"]:
    if tier == "exact" and g > 1e-12 and C >= 10 and net is not None and net > 0:
        n_all += 1
        same = key[0].split("-")[-1] == key[1].split("-")[-1]
        pmin = ("LOWM" in key[0]) or ("MINM" in key[0]) or ("MINY" in key[0]) or key[0].startswith("K:KXAAAGASMIN-")
        if not (same and pmin):
            n_ex += 1
print(f" exact F2 net>0 C>=10 pair-frames: {n_all}; after excluding same-strike PMIN ties: {n_ex}")
