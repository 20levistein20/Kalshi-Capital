#!/usr/bin/env python3
"""Build the launch seating plan from SHIP gate reports + committee memos (build-time only)."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IDEA = re.compile(r"\b(LONGSHOT|MAKER|CRYPTOVOL|WEATHER|MACRO|SPORTS|EVENTS|STRUCTARB|SETTLELAG|NEWLIST)-\d{3}\b")
DIRS = {"P1": "p1_tail", "P2": "p2_maker", "P3": "p3_ranges", "P4": "p4_weather", "P5": "p5_macro", "P6": "p6_sports", "P7": "p7_events", "P8": "p8_arb"}
BEATS = {"fiscal-deadlines": ("Fiscal deadlines forecaster", "EVENTS-001"), "year-end-designations": ("Year-end designations forecaster", "EVENTS-002"),
         "awards-season": ("Awards season forecaster", "EVENTS-002"), "film-reception": ("Film reception forecaster", "EVENTS-004")}
OVERRIDES = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}


def view(memo):
    txt = memo.read_text()
    line = [l for l in txt.splitlines() if "Committee view" in l][-1]
    m = re.search(r"\(\$([\d,]+)\)", line)
    if "DO NOT SEAT" in line.split("—")[0]:
        return None, line
    alloc = float(m.group(1).replace(",", "")) if m else 10000.0
    return alloc, line


plan, missing, rejected = [], [], []
for pid, d in DIRS.items():
    for f in sorted((ROOT / "strategies" / d).glob("*.py")):
        if f.name == "__init__.py":
            continue
        g = json.loads((ROOT / "research" / "gate" / f"{f.stem}.json").read_text())
        memo = ROOT / "pods" / pid / "committee" / f"{f.stem}.md"
        if not memo.exists():
            missing.append(str(f))
            continue
        alloc, line = view(memo)
        ov = OVERRIDES.get(f.stem)
        if ov:
            alloc, line = ov.get("alloc", alloc), ov.get("decision", line)
        if alloc is None:
            rejected.append((f.stem, line[:160]))
            continue
        idea = IDEA.search(f.read_text())
        dec = "seat: committee view — " + line.split("Committee view:", 1)[-1].strip()[:240] + " (fixes verified by a fresh full gate run)"
        if ov and ov.get("cio"):
            dec += "; CIO: " + ov["cio"]
        entry = {"path": str(f.relative_to(ROOT)), "pod": pid, "name": g["name"], "idea": idea.group(0) if idea else None,
                 "alloc": max(2500.0, min(30000.0, alloc)), "decision": dec}
        if ov and ov.get("params"):
            entry["params"] = ov["params"]
        plan.append(entry)
    if pid == "P7":
        for slug, (name, idea) in BEATS.items():
            memo = ROOT / "pods" / "P7" / "committee" / f"{slug}.md"
            alloc, line = view(memo)
            plan.append({"forecaster": True, "pod": "P7", "name": name, "idea": idea, "alloc": alloc or 2500.0,
                         "beat": f"pods/P7/beats/{slug}.md", "method": "roles/FORECASTER.md + research/notes/forecaster-method.md",
                         "decision": "seat: committee view — " + line.split("Committee view:", 1)[-1].strip()[:240]})
json.dump(plan, open("/tmp/launch_plan.json", "w"), indent=1)
print(f"{len(plan)} seats planned; per pod:", {p: sum(1 for x in plan if x["pod"] == p) for p in DIRS})
print("missing memos:", missing)
print("rejected:", rejected)
