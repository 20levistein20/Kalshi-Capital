#!/usr/bin/env python3
"""P8 quant, 2026-12-24 (bell C): SCORER for the registered early-close Brent and natgas width points (LADDERFAIR-108 K3 series).

Registered in research/notes/p8-earlyclose-247-2026-12-24.md ("Registered before the 22:00Z settle"): the c and s below
are the 20:19:59Z frame fits, copied from that note and frozen BEFORE either 22:00Z settle existed. They must not be
edited after the settle lands. READ-ONLY: no network, no Kalshi tool, no clock, writes nothing.

Rule (as registered): z = (S* - c) / s with S* the midpoint of the settled bracket (adjacent rungs; Brent $0.50 grid,
natgas $0.005). |z| <= 1.5 consistent; |z| > 2 too narrow; 1.5 < |z| <= 2 grey (neither). One point per series,
decides nothing alone, not a closure test (the control showed no closure-specific width). Brent also prints the
registered cross-check on the 19:49Z 3-rung fit (c 87.9153, s 0.3131), informational only.

Settle bracket (rung T = "price above T"; result 1.0 = YES): lo = highest strike that settled YES, hi = lowest strike
that settled NO. Source, in order: --bracket brent=LO,HI natgas=LO,HI (from connector get_market results), else
data/meta/settled.json. A bracket from settled.json is flagged WIDE when wider than 2.5 strike steps (settled.json
holds only part of a ladder); then use the connector's boundary rungs.

Run (after 22:15Z on 12-24 and `bash scripts/sync_data.sh`):
    python3 -I research/notes/p8-k3-score-2026-12-24.py [--bracket brent=87.5,88.0 natgas=3.110,3.115]
Proof-of-code (synthetic bracket at c, expects z ~ 0):  ... --self-test
"""
import argparse, json, os, re, sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Registered 20:19:59Z fits: c, s, event, strike step. cross = (c, s) of the 19:49Z 3-rung Brent fit (informational).
REG = {
    "brent": dict(c=87.8673, s=0.2166, ev="KXBRENTD-26DEC2417",  step=0.5,   cross=(87.9153, 0.3131)),
    "natgas": dict(c=3.1116, s=0.0206, ev="KXNATGASD-26DEC2417", step=0.005, cross=None),
}

ap = argparse.ArgumentParser()
ap.add_argument("--bracket", nargs="*", default=[], help="series=LO,HI (LO = highest YES strike, HI = lowest NO strike)")
ap.add_argument("--self-test", action="store_true")
a = ap.parse_args()

given = {}
for tok in a.bracket:
    k, v = tok.split("=")
    if k not in REG:
        sys.exit(f"unknown series {k!r}; use brent or natgas")
    lo, hi = (float(x) for x in v.split(","))
    if not lo < hi:
        sys.exit(f"{k}: need LO < HI, got {lo},{hi}")
    given[k] = (lo, hi, "connector/--bracket")


def from_settled(ev):
    try:
        d = json.load(open(os.path.join(ROOT, "data", "meta", "settled.json")))
    except Exception as e:
        return None, f"settled.json unreadable ({e})"
    yes, no = [], []
    for k, v in d.items():
        m = re.fullmatch(r"K:" + re.escape(ev) + r"-T([0-9.]+)", k)
        if not m:
            continue
        res = v[0] if isinstance(v, (list, tuple)) else v
        (yes if float(res) >= 0.5 else no).append(float(m.group(1)))
    if not yes or not no:
        return None, f"settled.json has {len(yes)} YES and {len(no)} NO rungs of {ev} (need both)"
    lo, hi = max(yes), min(no)
    if lo >= hi:
        return None, f"non-monotone settle in settled.json: highest YES {lo} >= lowest NO {hi}"
    return (lo, hi, "settled.json"), None


def verdict(z):
    az = abs(z)
    return "CONSISTENT (|z|<=1.5)" if az <= 1.5 else ("TOO NARROW (|z|>2)" if az > 2 else "GREY (1.5<|z|<=2)")


n = 0
for name, r in REG.items():
    if a.self_test:
        br, why = (r["c"] - r["step"] / 2, r["c"] + r["step"] / 2, "SELF-TEST synthetic"), None
    elif name in given:
        br, why = given[name], None
    else:
        br, why = from_settled(r["ev"])
    if br is None:
        print(f"{name:6s} NOT SCORED: {why}")
        continue
    lo, hi, src = br
    mid = (lo + hi) / 2
    flag = "WIDE" if (hi - lo) > 2.5 * r["step"] else "ok"
    z = (mid - r["c"]) / r["s"]
    n += 1
    line = (f"{name:6s} bracket ({lo:g}, {hi:g}] width {hi-lo:g} [{flag}] via {src}; S* {mid:.4f} c {r['c']:g} s {r['s']:g}; "
            f"z {z:+.3f} -> {verdict(z)}")
    if r["cross"]:
        zc = (mid - r["cross"][0]) / r["cross"][1]
        line += f"; cross-check (3-rung fit) z {zc:+.3f}"
    print(line)
    if flag == "WIDE":
        print(f"       NOTE: bracket is wider than 2.5 steps; z is not scoreable until the boundary rungs are read from get_market.")

if n == 0:
    print("\nVERDICT: nothing scored (no settle on disk yet and no --bracket given).")
    sys.exit(2)
print("\nOne day, one observation per series: decides nothing alone. Add to LADDERFAIR-108 K3 width series; no trade, not a closure test.")
