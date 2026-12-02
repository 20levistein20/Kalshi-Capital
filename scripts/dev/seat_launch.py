#!/usr/bin/env python3
"""Seat the launch book from a plan (build-time only): one new_bot.py call per bot, so every seat is
atomic and validated. Plan: JSON list of {"path"|"forecaster", "pod", "name", "idea", "alloc", "decision", "beat", "method"}.
Stops at the first failure."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
plan = json.load(open(sys.argv[1]))
for p in plan:
    args = [sys.executable, str(ROOT / "scripts" / "new_bot.py")]
    if p.get("forecaster"):
        args += ["--forecaster", "--beat", p["beat"], "--method", p.get("method", "")]
    else:
        args += [p["path"]]
    args += ["--pod", p["pod"], "--name", p["name"], "--alloc", str(p.get("alloc", 10000)), "--decision", p["decision"]]
    if p.get("params"):
        args += ["--params", json.dumps(p["params"])]
    if p.get("idea"):
        args += ["--idea", p["idea"]]
    r = subprocess.run(args, capture_output=True, text=True, cwd=ROOT)
    print((r.stdout + r.stderr).strip())
    if r.returncode != 0:
        sys.exit(f"stopped at {p.get('path') or p.get('name')}")
