#!/usr/bin/env python3
"""Code-path self-test of score_touch.py on SYNTHETIC outcomes. NOT a result and not evidence about any market.

Nothing has settled yet except the early-stratum race, so the headline / clearing / package / lock paths cannot run on real
outcomes today. This test (1) moves every anchor to last-frame + 1 h through score_touch.ANCHOR_HOOK so that the four horizons
fall on frames that exist, (2) draws SYNTHETIC outcomes (seeded Bernoulli 0.25) for every touch and terminal rung, (3) runs
score() and checks invariants against independent recomputations. It writes to a scratch directory, never results_touch.*.
Usage: python3 selftest_touch.py [outdir]"""
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_touch as st  # noqa: E402

w = st.World()
anchor = w.last_ts + 3600.0
st.ANCHOR_HOOK = lambda mid: (anchor, "close")
rng = np.random.default_rng(424242)
oc = {}
for mid in sorted(w.info):
    if w.info[mid]["kind"] in ("when", "race", "term"):
        oc[mid] = [float(rng.random() < 0.25), w.last_ts + 7200.0]
res = st.score(w, oc)
out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="touch_selftest_"))
(out / "selftest_results.md").write_text("# SYNTHETIC outcomes: code-path test only, not a result\n\n" + st.md_score(res))
rows = res["rows"]
head = [r for r in rows if r.get("stratum") == "headline"]
chk = []
chk.append(("headline rows exist", len(head) > 0))
chk.append(("no flagged row in headline", all(not r["seen"] and not r["stale_ref"] and r["anchor_class"] == "close" and r["P_c"] is not None for r in head)))
# independent Brier for the first headline cluster
s = res["headline"]["all"]
ok = True
for c, v in s["clusters"].items():
    rr = [r for r in head if r["event"] == c and "skip" not in r and r["price"] is not None]
    byh = {}
    for r in rr:
        byh.setdefault(r["h"], []).append(r)
    bm = np.mean([np.mean([(x["P_c"] - x["y"]) ** 2 for x in v_]) for v_ in byh.values()])
    bk = np.mean([np.mean([(x["price"] - x["y"]) ** 2 for x in v_]) for v_ in byh.values()])
    ok &= abs(bm - v["brier_model"]) < 1e-12 and abs(bk - v["brier_market"]) < 1e-12 and abs(v["d"] - (bm - bk)) < 1e-12
chk.append(("cluster Brier recomputed independently", ok))
cl = res["headline"]["clearing"]["rows"]
chk.append(("every clearing row: edge >= 0.06 and net = payout - ask - fee", all(c["edge"] >= 0.06 - 1e-9 and abs(c["net"] - ((c["y"] if c["side"] == "Y" else 1 - c["y"]) - c["ask"] - c["fee"])) < 1e-12 for c in cl)))
chk.append(("fee100 matches engine rule at 0.5 (0.0175)", abs(st.fee100(0.5) - 0.0175) < 1e-12))
pk = [r for r in res["package"]["rows"] if "net" in r]
chk.append(("package payout = y_w + 1 - y_t, net = payout - cost", all(abs(r["payout"] - (r["y_w"] + 1 - r["y_t"])) < 1e-12 and abs(r["net"] - (r["payout"] - r["cost"])) < 1e-12 for r in pk)))
chk.append(("already-seen race (73V81) is not in the headline", all(r["id"] != "K:KXWTIHIT-30DEC272359-73V81-YES" for r in head)))
chk.append(("decision verdict is INSUFFICIENT with < 6 clusters", res["decision_touch"]["independent_events"] >= 6 or res["decision_touch"]["verdict"] == "INSUFFICIENT"))
chk.append(("results serialise to json", bool(json.dumps(st.jsonable(res)))))
# clearing arithmetic on a hand-built row (vacuous above when no row clears)
row = {"id": "x", "event": "e", "h": 6, "y": 0.0, "P_lo": 0.30, "P_c": 0.35, "P_hi": 0.40, "ya": 0.20, "yb": 0.15, "fee_y": st.fee100(0.20),
       "fee_n": st.fee100(0.85), "edge_y": 0.30 - (0.20 + st.fee100(0.20)), "edge_n": 0.60 - (0.85 + st.fee100(0.85)), "edge_yc": 0.35 - (0.20 + st.fee100(0.20)),
       "edge_nc": 0.65 - (0.85 + st.fee100(0.85)), "frame_ts": 0.0}
c1 = st.clearing([row])
chk.append(("clearing: YES at ask 0.20 vs P_lo 0.30 clears, net = -(0.20+fee)", len(c1) == 1 and c1[0]["side"] == "Y" and abs(c1[0]["net"] + 0.20 + st.fee100(0.20)) < 1e-12))
row2 = dict(row, ya=0.40, edge_y=0.30 - 0.40 - st.fee100(0.40))
chk.append(("clearing: no row when the edge is negative", st.clearing([row2]) == []))
# staleness rule: 73V81's last frame is 12-21 15:07Z
last73 = w.frames[w.index["K:KXWTIHIT-30DEC272359-73V81-YES"][-1]]["ts"]
ra = st.make_row(w, "K:KXWTIHIT-30DEC272359-73V81-YES", 1, last73 + 3600 + 100 * 60, "early")
rb = st.make_row(w, "K:KXWTIHIT-30DEC272359-73V81-YES", 1, last73 + 3600 + 80 * 60, "early")
chk.append(("frame 100 min older than the target is skipped, 80 min is kept", ra.get("skip") == "stale_frame" and "skip" not in rb))
# no look-ahead: vol at t does not change when later candles are removed
p = w.perps["WTI"]
t0 = last73
v_full = p.vol(t0)[0]
import copy
q = copy.copy(p)
q._cache = {}
k = int(np.searchsorted(q.t, t0, side="right"))
q.t, q.px = q.t[:k], q.px[:k]
chk.append(("vol(t) identical with every later point removed (no look-ahead)", abs(q.vol(t0)[0] - v_full) < 1e-15))
print("SYNTHETIC outcomes (seed 424242, p=0.25), anchors moved to last frame + 1h. Code-path test only.")
print("headline rows %d, clusters %d, package rows with payout %d, clearing rows %d" % (len(head), s.get("n_clusters", 0), len(pk), len(cl)))
for name, ok in chk:
    print("%-70s %s" % (name, "PASS" if ok else "FAIL"))
print("scratch output:", out)
sys.exit(0 if all(ok for _, ok in chk) else 1)
