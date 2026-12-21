#!/usr/bin/env python3
"""backtest.py's snaps mode, except the sandbox also gets the 30-day candle cache (backtest.py's sandbox has none,
so any bot reading ctx.perp_hist(res='hourly') sees ~24 h and stands aside). The candles end before the first
snapshot, so there is no look-ahead.  python3 research/notes/code/silver_replay_with_candles.py <strategy.py> ['{"param": v}']"""
import json, pathlib, shutil, sys
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import backtest as B
from engine.runner import run_tick

params = json.loads(sys.argv[2]) if len(sys.argv) > 2 else None
modname, cls = B._load(sys.argv[1])
snaps = B.ledger_snaps(ROOT / "data", 30)
tmp = B._sandbox(modname, cls.POD, params)
try:
    (tmp / "data" / "cache").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "data/cache/perp_candles.json", tmp / "data" / "cache" / "perp_candles.json")
    last_note = None
    for snap in snaps:
        s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
        for e in s["errors"]:
            if e.get("bot") == "BT-1":
                print("ERROR", e)
        a = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
        last_note = a.get("notes")
    fills = [json.loads(l) for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for l in open(p)] if (tmp / "data" / "fills").exists() else []
    print("snaps", len(snaps), "| fills", len([f for f in fills if f.get("bot") == "BT-1"]), "| resting orders at end", len(a["orders"]),
          "| positions", len(a["pos"]), "| rej", a.get("rej"), "| last_error", a.get("last_error"))
    print("last tick notes:", last_note)
    for o in a["orders"]:
        print("  resting: %s %s qty %s @ %s fair(YES) %.3f q_ahead %s" % (o["inst"], o["side"], o["qty"], o["limit"], o["fair"], o.get("q_ahead")))
finally:
    shutil.rmtree(tmp, ignore_errors=True)
