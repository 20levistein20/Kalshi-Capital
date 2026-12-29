# read-only probe: same call chain as `backtest.py --mode fine`, but captures the sandbox fill rows
import sys, json, time, pathlib
sys.path.insert(0, "/home/claude/kalshi-capital/scripts"); sys.path.insert(0, "/home/claude/kalshi-capital")
import backtest as B
cap = {}
orig = B.fine_events
def spy(fills, open_pos, meta):
    cap["fills"] = fills; cap["open"] = open_pos; cap["meta"] = meta
    return orig(fills, open_pos, meta)
B.fine_events = spy
cfg = json.load(open("/home/claude/kalshi-capital/config/fund.json"))
modname, cls = B._load("strategies/p5_path/p5_touch_race.py")
lag = int(sys.argv[1]); clock = sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != "-" else None
params = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {"min_edge": 0.075}
data = sys.argv[4] if len(sys.argv) > 4 else "data"
r = B.run_fine(modname, cls.POD, cls.CADENCE, data, cfg, params=params, clock=clock, perp_lag=lag, idle_rule_off=True, cull_off=True)
print("pnl", r["all"], "sizes", r["sizes"])
for f in cap["fills"]:
    g = dict(f); g["utc"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(f["ts"])) if f.get("ts") else None
    print(json.dumps(g))
print("OPEN", json.dumps(cap["open"], default=str)[:1500])
for k, v in cap["meta"].items():
    if any((f.get("inst") or "").startswith(k + ":") for f in cap["fills"]):
        print("META", k, v)
