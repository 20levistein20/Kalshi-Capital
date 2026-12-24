#!/usr/bin/env python3
"""P8 quant, 2026-12-24: SCORER for the registered Christmas Eve half-session metals width test.

Registered in research/notes/p8-xmas-halfday-width-2026-12-24.md (fits from the 10:07Z frame, written BEFORE the
18:45Z settle existed). The mu and s below are COPIED from that note's .out.txt (daily events, `...-26DEC2413`) and
must not be edited after the settle lands. READ-ONLY: no network, no Kalshi tool, no clock, writes nothing.

Rule (as registered): for each metal z = (settle bracket midpoint - mu) / s, for the full-fit s and the core-fit s.
Pooled z^2 over the three metals: above 1.5 = the half-day ladder was too narrow, below 0.67 = too wide, in
between = consistent. One observation per series: it decides nothing alone; feed it to LADDERFAIR-108's K2
series, do not trade on it.

Settle bracket (rung t = "price above t"; result 1.0 = YES): lo = the highest strike that settled YES, hi = the
lowest strike that settled NO. Source, in order: --bracket gold=LO,HI (from connector get_market results), else
data/meta/settled.json. settled.json holds only part of a ladder, so a bracket built from it is flagged WIDE when
its width exceeds the ladder's strike step; use the connector's boundary rungs when that happens.

Run (after 18:45Z on 12-24 and `bash scripts/sync_data.sh`):
    python3 -I research/notes/p8-xmas-halfday-score-2026-12-24.py [--bracket gold=3640,3645 silver=42.0,42.25 ...]
Proof-of-code (synthetic bracket at mu, expects z = 0):  ... --self-test
"""
import argparse, json, os, re, sys

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Registered fits (10:07Z frame, KXxxxD-26DEC2413): mu, s_full, s_core, event prefix, strike step hint
REG = {
    "gold":   dict(mu=3653.0708, s_full=32.6636, s_core=25.3290, ev="KXGOLDD-26DEC2413",   step=1.0),
    "silver": dict(mu=42.5590,   s_full=0.5462,  s_core=0.4805,  ev="KXSILVERD-26DEC2413", step=0.25),
    "copper": dict(mu=5.5061,    s_full=0.0518,  s_core=0.0464,  ev="KXCOPPERD-26DEC2413", step=0.005),
}

ap = argparse.ArgumentParser()
ap.add_argument("--bracket", nargs="*", default=[], help="metal=LO,HI  (LO = highest YES strike, HI = lowest NO strike)")
ap.add_argument("--self-test", action="store_true")
a = ap.parse_args()

given = {}
for tok in a.bracket:
    k, v = tok.split("=")
    lo, hi = (float(x) for x in v.split(","))
    given[k] = (lo, hi, "connector/--bracket")

def from_settled(ev):
    p = os.path.join(ROOT, "data", "meta", "settled.json")
    try:
        d = json.load(open(p))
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

rows = []
for name, r in REG.items():
    if a.self_test:
        # synthetic bracket one strike step wide centred on mu: z must be 0 to within half a step
        br = (r["mu"] - r["step"] / 2, r["mu"] + r["step"] / 2, "SELF-TEST synthetic")
        why = None
    elif name in given:
        br, why = given[name], None
    else:
        br, why = from_settled(r["ev"])
    if br is None:
        print(f"{name:7s} NOT SCORED: {why}")
        continue
    lo, hi, src = br
    mid = (lo + hi) / 2
    flag = "WIDE" if (hi - lo) > 2.5 * r["step"] else "ok"
    zf, zc = (mid - r["mu"]) / r["s_full"], (mid - r["mu"]) / r["s_core"]
    rows.append((name, zf, zc))
    print(f"{name:7s} bracket ({lo}, {hi}] width {hi-lo:g} [{flag}] via {src}; mid {mid:g} mu {r['mu']:g}; "
          f"z_full {zf:+.3f} z_core {zc:+.3f}")

if not rows:
    print("\nVERDICT: nothing scored (no settle on disk yet and no --bracket given).")
    sys.exit(2)
n = len(rows)
pf = sum(z * z for _, z, _ in rows) / n
pc = sum(z * z for _, _, z in rows) / n
lab = lambda x: "TOO NARROW (>1.5)" if x > 1.5 else ("TOO WIDE (<0.67)" if x < 0.67 else "CONSISTENT (0.67-1.5)")
print(f"\npooled over {n} of 3 metals: z^2 full {pf:.3f} -> {lab(pf)};  z^2 core {pc:.3f} -> {lab(pc)}")
print("One day, one observation per series: decides nothing alone. Add to LADDERFAIR-108 K2; no trade.")
if n < 3:
    print(f"NOTE: only {n} of 3 metals scored; the registered pooled rule needs all three.")
