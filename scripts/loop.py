#!/usr/bin/env python3
"""The fast loop (GitHub Actions, public repo): tick every tick.fast_seconds for loop.run_minutes,
push the ledger to the `data` branch every loop.push_every_s, ask for a Pages deploy every
loop.pages_every_s (< 10 deploys an hour), then hand over to the next run.

  python3 scripts/loop.py --data data [--minutes 27]

Between ticks it pulls `main`, so a forecast, a seated bot or a HALT lands within one fast tick.
"""
import argparse
import json
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from engine.runner import run_tick  # noqa: E402
from engine.store import read_json  # noqa: E402

GIT_ID = ["-c", "user.name=kalshi-capital-engine", "-c", "user.email=kalshi-capital-engine@users.noreply.github.com"]


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


def push_data(data, squash=False):
    git(data, "add", "-A")
    git(data, *GIT_ID, "commit", "--quiet", "-m", time.strftime("ledger %Y-%m-%dT%H:%MZ", time.gmtime()))
    if squash:
        git(data, "checkout", "--quiet", "--orphan", "squashed")
        git(data, "add", "-A")
        git(data, *GIT_ID, "commit", "--quiet", "-m", time.strftime("ledger, squashed %Y-%m-%d", time.gmtime()))
        p = git(data, "push", "--quiet", "--force", "origin", "squashed:data")
        git(data, "branch", "-M", "data")
    else:
        p = git(data, "push", "--quiet", "origin", "HEAD:data")
    if p.returncode != 0:
        print("push failed:", (p.stderr or p.stdout).strip()[:300], flush=True)
    return p.returncode == 0


def request_pages():
    r = subprocess.run(["gh", "workflow", "run", "pages.yml", "--ref", "main"], capture_output=True, text=True)
    if r.returncode != 0:
        print("pages request failed:", (r.stderr or "").strip()[:200], flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--minutes", type=float, default=None)
    ap.add_argument("--no-push", action="store_true")
    a = ap.parse_args()
    cfg = read_json(ROOT / "config" / "fund.json")
    lp = cfg["loop"]
    minutes = a.minutes if a.minutes is not None else lp.get("run_minutes", 27)
    step = cfg["tick"]["fast_seconds"]
    end = time.time() + minutes * 60
    carry, last_push, last_pages, n, ok_any, squashed = {}, time.time(), 0.0, 0, False, False
    while True:
        t0 = time.time()
        pull = git(ROOT, "pull", "--quiet", "--ff-only", "origin", "main")
        if pull.returncode != 0 and n == 0:
            print("pull main:", (pull.stderr or "").strip()[:200], flush=True)
        try:
            s = run_tick(ROOT, a.data, fast="auto", carry=carry)
            n += 1
            ok_any = ok_any or s["ok"]
            print(json.dumps({"tick": s["tick"], "slow": s["slow"], "ok": s["ok"], "fills": s["fills"], "aum": s["aum"],
                              "ms": s["elapsed_ms"], "errors": len(s["errors"]), "events": [e["kind"] for e in s["events"]][:8]}), flush=True)
        except Exception as e:      # one bad tick must not end the loop
            print("tick failed:", type(e).__name__, str(e)[:300], flush=True)
        now = time.time()
        if not a.no_push and now - last_push >= lp.get("push_every_s", 300):
            g = time.gmtime(now)
            do_squash = (not squashed) and g.tm_wday == 6 and g.tm_hour == 0 and g.tm_min < 30
            push_data(a.data, squash=do_squash)
            squashed = squashed or do_squash
            last_push = now
            if now - last_pages >= lp.get("pages_every_s", 600):
                request_pages()
                last_pages = now
        if now + step > end:
            break
        time.sleep(max(1.0, step - (time.time() - t0)))
    try:        # engine/fine.py: the book of the last tick, so the next process's first tick still has a "tick before"
        from engine import fine as _fine
        _fine.save_memory(cfg, a.data, carry)
    except Exception as e:      # never the reason a loop ends badly
        print("fine memory not saved:", type(e).__name__, str(e)[:200], flush=True)
    if not a.no_push:
        push_data(a.data)
    print(f"loop done: {n} ticks in {minutes} min", flush=True)
    sys.exit(0 if ok_any or n == 0 else 2)
