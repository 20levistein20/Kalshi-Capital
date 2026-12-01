#!/usr/bin/env python3
"""Simulate the whole fund (every seated bot, all 8 pods) in the synthetic world: a fund week by
default, through the real runner, gate, ladders, referee, weekly close and tracker. Zero errors is
the bar. Sim P&L means nothing.

  python3 scripts/simulate.py [--days 7] [--step 1800] [--seed 5] [--keep DIR]
"""
import argparse
import collections
import json
import pathlib
import shutil
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.runner import run_tick  # noqa: E402
from engine.sim import SimWorld  # noqa: E402


def sandbox(dst, roster=None):
    root = pathlib.Path(dst) / "root"
    for d in ("config", "fund", "pods", "forecasts", "ops", "site"):
        src = ROOT / d
        if src.exists():
            shutil.copytree(src, root / d, dirs_exist_ok=True)
    (root / "ops" / "HALT").unlink(missing_ok=True)
    for p in (root / "ops" / "retire").glob("*.json") if (root / "ops" / "retire").exists() else []:
        p.unlink()
    if roster is not None:
        json.dump(roster, open(root / "fund" / "roster.json", "w"))
    return root


def run(days=7, step=1800, seed=5, keep=None, roster=None, start=None, verbose=True):
    tmp = pathlib.Path(keep or tempfile.mkdtemp(prefix="fundweek_"))
    if keep and tmp.exists():
        shutil.rmtree(tmp)
    root = sandbox(tmp, roster)
    w = SimWorld(seed=seed, start_ts=start, step_s=step)
    n = int(days * 86400 / step)
    errs, kinds, t0 = [], collections.Counter(), time.time()
    s = None
    for i in range(n):
        s = run_tick(root, tmp / "data", now=w.now, snapshot=w.step(), build_site=(i == n - 1 or i % 48 == 0))
        errs += s["errors"]
        for e in s["events"]:
            kinds[e["kind"]] += 1
        if s.get("site_error"):
            errs.append({"bot": "site", "err": s["site_error"]})
    out = {"ticks": n, "seconds": round(time.time() - t0, 1), "errors": len(errs), "first_errors": errs[:5],
           "aum": s["aum"] if s else None, "bots": s["bots"] if s else 0, "pods": s["pods"] if s else 0,
           "events": dict(kinds), "dir": str(tmp)}
    if verbose:
        print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=float, default=7)
    ap.add_argument("--step", type=int, default=1800)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--keep", default=None)
    a = ap.parse_args()
    r = run(a.days, a.step, a.seed, a.keep)
    sys.exit(1 if r["errors"] else 0)
