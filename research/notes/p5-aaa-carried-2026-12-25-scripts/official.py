"""Official snaps-mode numbers through scripts/backtest.py's own loop (_run + snaps_seed), without writing research/backtests/*.json.
python3 official.py <strategy.py> [max_frames] [--params JSON]"""
import sys, json, pathlib
ROOT = pathlib.Path("/home/claude/kalshi-capital"); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import backtest as bt
path = sys.argv[1]; mf = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != "0" else None
params = json.loads(sys.argv[3]) if len(sys.argv) > 3 else None
cfg = json.load(open(ROOT / "config" / "fund.json")); modname, cls = bt._load(path)
sn = bt.ledger_snaps(str(ROOT / "data"), 14)
if mf: sn = sn[:mf]
seed, info = bt.snaps_seed(str(ROOT / "data"), sn, cfg)
o = bt._run(modname, cls.POD, sn, params, 0.5, seed=seed, idle_rule_off=True)
for k in ("all", "in", "out"):
    if k in o: print(k, {x: o[k].get(x) for x in ("pnl", "fills", "fees", "edge_at_fill", "max_dd", "sharpe") if x in o[k]})
print("steps", o["steps"], "errors", o["errors"], "idle", o.get("idle_rule"))
