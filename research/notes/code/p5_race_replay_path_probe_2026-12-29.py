# read-only probe: log the bot's own model fair and the book for the two filled markets on every tick it calls model()
import sys, json, time, importlib
sys.path.insert(0, "/home/claude/kalshi-capital/scripts"); sys.path.insert(0, "/home/claude/kalshi-capital")
import backtest as B
cfg = json.load(open("/home/claude/kalshi-capital/config/fund.json"))
modname, cls = B._load("strategies/p5_path/p5_touch_race.py")
log = []
def patch(c):
    o = c.model
    def model(self, ctx, m, S, vol0):
        r = o(self, ctx, m, S, vol0)
        log.append((ctx.now, m.id, m.series, S, vol0, r, m.yb, m.ya, m.nb, m.na))
        return r
    c.model = model
patch(cls)
mod = importlib.import_module(modname)
for n, v in vars(mod).items():
    if isinstance(v, type) and v is not cls and hasattr(v, "model") and v.__name__ == cls.__name__:
        patch(v)
lag = int(sys.argv[1]); clock = sys.argv[2] if sys.argv[2] != "-" else None
r = B.run_fine(modname, cls.POD, cls.CADENCE, "/home/claude/kalshi-capital/data", cfg, params={"min_edge": 0.075}, clock=clock, perp_lag=lag)
print("pnl", r["all"]["pnl"], "fills", r["all"]["fills"], "log rows", len(log))
want = {"K:KXSILVERHIT-30DEC272359-40V45-YES", "K:KXGOLDHIT-30DEC272359-3500V3850-YES"}
json.dump([[t, i, s, S, v, r_, yb, ya, nb, na] for (t, i, s, S, v, r_, yb, ya, nb, na) in log], open(sys.argv[3], "w"))
