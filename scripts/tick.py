#!/usr/bin/env python3
"""One slow tick against live Kalshi (used by the watchdog and for manual runs on Actions).
  python3 scripts/tick.py --data data"""
import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.runner import run_tick  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--data", default=str(ROOT / "data"))
a = ap.parse_args()
run_tick(ROOT, a.data, verbose=True)
