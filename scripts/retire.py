#!/usr/bin/env python3
"""A PM's voluntary retirement of one of its own bots (applied by the engine on its next tick).

  python3 scripts/retire.py P3-04 --reason "edge at fill negative after 40 fills"
"""
import argparse
import json
import sys
import time

from _common import ROOT, roster

ap = argparse.ArgumentParser()
ap.add_argument("bot")
ap.add_argument("--reason", required=True)
a = ap.parse_args()
if a.bot not in {b["id"] for b in roster()["bots"]}:
    sys.exit(f"unknown bot {a.bot}")
p = ROOT / "ops" / "retire" / f"{a.bot}.json"
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps({"bot": a.bot, "reason": a.reason[:200], "ts": int(time.time())}) + "\n")
print(f"retire request written: {p.relative_to(ROOT)} (commit and push; applied next tick)")
