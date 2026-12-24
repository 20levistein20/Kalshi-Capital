"""Lineage constraint probe (read-only; writes only to the session scratchpad).  admit.py's duplicate rule (fund/compliance.duplicates, threshold
config admission.similarity_reject) compares a candidate with EVERY file under strategies/ and exempts only the single file given by --parent.
Probe: copies of the seated P4-05 file (m2) with ONE change, outside strategies/, similarity to each P4 file with the exemptions the gate would allow."""
import json, pathlib, sys, re
ROOT = pathlib.Path("/home/claude/kalshi-capital"); sys.path.insert(0, str(ROOT))
from fund import compliance as C
SCR = pathlib.Path("/tmp/claude-0/-home-claude-kalshi-capital/9f3cef89-0e0e-5abf-8931-c751a55c33a2/scratchpad"); (SCR / "p4_fuel").mkdir(parents=True, exist_ok=True)
thr = json.load(open(ROOT / "config/fund.json"))["admission"]["similarity_reject"]
m2 = (ROOT / "strategies/p4_fuel/p4_diesel_passthrough_m2.py").read_text()
probeA = m2.replace('"margin_prior": 1.70', '"margin_prior": 1.656')                       # PARAMS-only re-fit (outside the EVOLVE-BLOCK)
probeB = m2.replace("min(0.12, max(0.02, stdev(obs))) if n >= 4 else 0.06", "min(0.12, max(0.02, stdev(obs))) if n >= 5 else 0.06")   # one token inside the block
assert probeA != m2 and probeB != m2
print("similarity_reject threshold:", thr)
for name, src in (("A margin_prior 1.70->1.656 (PARAMS)", probeA), ("B one-token change in EVOLVE-BLOCK", probeB)):
    p = SCR / "p4_fuel" / "p4_diesel_passthrough_m2_m1.py"; p.write_text(src)
    print("\nprobe", name)
    allfiles = sorted((ROOT / "strategies").rglob("*.py"))
    import itertools
    sims = []
    for f in allfiles:
        if f.name == "__init__.py": continue
        sims.append((round(C.similarity(src, f.read_text()), 3), str(f.relative_to(ROOT))))
    sims.sort(reverse=True)
    for s, f in sims[:7]: print(f"   {s:.3f}  {f}")
    for lab, allow in (("no --parent", set()), ("--parent m2 (P4-05, the only exemption admit.py allows)", {"strategies/p4_fuel/p4_diesel_passthrough_m2.py"})):
        d = C.duplicates(p, ROOT, thr, allow)
        print(f"   gate duplicates with {lab}: {d if d else 'none -> passes the duplicate check'}")
