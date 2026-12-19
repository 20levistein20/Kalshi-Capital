"""P6 ledger screen (2026-12-11 13Z): cross-event subset identities in NFL futures, keyed by team.
A subset event S (division winner, conference champion) implies the superset P (makes playoffs):
buy YES P + NO S locks >= 1 whenever yb(S) > ya(P) (payoff 1, or 2 if P without S).
Counts gross and taker-fee-net slack at displayed top-of-book over every ledger snapshot. Read-only."""
import gzip, json, glob, re, math
from collections import defaultdict
def fee(p): return math.ceil(0.07 * p * (1 - p) * 100) / 100   # per-contract taker fee at q=1 (upper bound)
SUB = re.compile(r"^KXNFL(AFC|NFC)(NORTH|SOUTH|EAST|WEST|CHAMP)$")
files = sorted(glob.glob("data/snaps/2026-*/*.json.gz"))
pairs = gross = net = 0; best = None; teams = defaultdict(set)
for f in files:
    d = json.load(gzip.open(f)); by = defaultdict(dict)
    for m in d["markets"]:
        s = m.get("series") or ""
        if (s == "KXNFLPLAYOFF" or SUB.match(s)) and m.get("yb") is not None and m.get("ya") is not None:
            by[m["id"].split("-")[-1]][s] = m
    for t, ms in by.items():
        P = ms.get("KXNFLPLAYOFF")
        for s, S in ms.items():
            if s == "KXNFLPLAYOFF" or P is None:
                continue
            pairs += 1; teams[s].add(t)
            g = S["yb"] - P["ya"]                          # YES P @ya + NO S @(1-yb) costs 1 - g, pays >= 1
            n = g - fee(P["ya"]) - fee(1 - S["yb"])
            gross += g > 0; net += n > 0
            if best is None or n > best[0]:
                best = (round(n, 4), round(g, 4), t, s, S["yb"], P["ya"], f[-20:])
print(f"snaps {len(files)}; team pairs (subset event, playoffs) evaluated {pairs}; gross>0 {gross}; net>0 {net}")
print("best net/gross:", best)
print("teams seen per subset series:", {k: sorted(v) for k, v in teams.items()})
