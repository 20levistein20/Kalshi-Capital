"""P3-06 W51 mutant m1 (fail-closed model veto): planted equivalence check. PM Ilse Varga, 2026-12-13.

Runs parent and m1 candidates() (seated PARAMS) on every recorded snapshot in the window, three ways:
  A  models = proxy (as in failopen_p3.py T1): m1 must return EXACTLY the parent's candidates (no change when the feed is up);
  B  models = {} (feed missing): m1 must return ZERO BTC/ETH candidates; the parent's count is what the hole admits;
  C  index series (KXINX/KXNASDAQ100, no feed): m1 must equal the parent with and without models.
Exit code 1 on any violation. Usage: python3 pods/P3/research/m1_planted_p306.py [hours back, default 48]
"""
import glob, gzip, json, sys, time

sys.path.insert(0, ".")
sys.path.insert(0, "pods/P3/research")
from types import SimpleNamespace as NS
from engine.model import Market
from failopen_p3 import Ctx, proxy_spot, DVOL  # noqa: E402  (re-uses the audited harness; prints its own T1/T2 first)
from strategies.p3_ranges.p3_tail_maker import BracketTailMaker
from strategies.p3_ranges.p3_tail_maker_m1 import BracketTailMaker as M1

P, Q = BracketTailMaker.__new__(BracketTailMaker), M1.__new__(M1)
P.p = NS(**BracketTailMaker.PARAMS)
Q.p = NS(**M1.PARAMS)
assert vars(P.p) == vars(Q.p), "PARAMS differ: m1 must change one thing only"
logs = []
hours = float(sys.argv[1]) if len(sys.argv) > 1 else 48.0
print("\n== m1 planted check ==")
bad = snaps = a_n = b_par = b_m1 = c_n = 0
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    s = json.load(gzip.open(f))
    if not s.get("ok") or s["ts"] < time.time() - 3600 * hours:
        continue
    ms = [Market(d) for d in s["markets"] if (d.get("series") or "") in P.p.series and d.get("status", "active") == "active"]
    ctx = Ctx(s["ts"], ms)
    ctx.log = logs.append
    models = {}
    for und in ("BTC", "ETH"):
        sp = proxy_spot([Market(d) for d in s["markets"] if (d.get("series") or "").startswith(("KXBTC", "KXETH"))], und, s["ts"] + 86400)
        if sp:
            models[und] = (sp, max(P.p.vol_floor, DVOL[und]))
    ids = lambda rows: sorted(r[1] for r in rows)                                   # noqa: E731
    crypto = lambda rows: [r for r in rows if r[2].get("und") in ("BTC", "ETH")]   # noqa: E731
    idx = lambda rows: [r for r in rows if r[2].get("und") not in ("BTC", "ETH")]  # noqa: E731
    pa, qa = P.candidates(ctx, models, {}, set()), Q.candidates(ctx, models, {}, set())
    pb, qb = P.candidates(ctx, {}, {}, set()), Q.candidates(ctx, {}, {}, set())
    snaps += 1
    if ids(pa) != ids(qa) and set(models) == {"BTC", "ETH"}:
        bad += 1; print("A violated", s["ts"])
    if crypto(qb):
        bad += 1; print("B violated", s["ts"], ids(crypto(qb))[:3])
    if ids(idx(pb)) != ids(idx(qb)) or ids(idx(pa)) != ids(idx(qa)):
        bad += 1; print("C violated", s["ts"])
    a_n += len(qa); b_par += len(crypto(pb)); b_m1 += len(crypto(qb)); c_n += len(idx(qb))
print(f"snapshots {snaps}: A same-as-parent candidate-snaps {a_n}; B feed missing: parent admits {b_par} BTC/ETH, m1 {b_m1}; "
      f"C index candidate-snaps unchanged {c_n}; skip logs written {sum(1 for x in logs if 'skipped' in x)}")
print("VIOLATIONS", bad)
sys.exit(1 if bad else 0)
