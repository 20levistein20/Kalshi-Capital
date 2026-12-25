"""Replay every recorded frame through the REAL run_tick (backtest sandbox) with the mutant, and log parent vs mutant
model() on identical inputs for every priced GOLDHIT / SILVERHIT row. Writes rows to a JSON file in the scratchpad."""
import sys, json, pathlib, importlib, math
ROOT = pathlib.Path('/home/claude/kalshi-capital')
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/'scripts'))
import backtest as B
P = importlib.import_module('strategies.p5_path.p5_touch_race')
M = importlib.import_module('strategies.p5_path.p5_touch_race_m1')
params = json.loads(sys.argv[2]) if len(sys.argv) > 2 else None
rows = {}
orig = M.TouchRaceM1.model
def logged(self, ctx, m, S, vol0):
    r = orig(self, ctx, m, S, vol0)
    if m.series in ("KXGOLDHIT", "KXSILVERHIT", "KXWTIHIT"):
        par = P.TouchRace.__new__(P.TouchRace); par.p = self.p
        rp = P.TouchRace.model(par, ctx, m, S, vol0)
        key = "%s|%s" % (ctx.now, m.id)
        if key not in rows and r is not None and rp is not None:
            p = self.p
            pk, shape, prior = self.MAP[m.series]
            T = (m.close - ctx.now) / P.YEAR_S
            w = p.vol_w if T > 0.25 else 0.5 * p.vol_w
            vol = max(((1 - w) * vol0 + w * prior) * p.vol_mult, p.vol_floor)
            ok = not (m.ya is None or m.yb is None or m.na is None or m.ya - m.yb > p.max_spread)
            cy = ctx.cost_per(m.id, m.ya) if m.ya else None
            cn = ctx.cost_per(m.id, m.na) if m.na else None
            rows[key] = dict(ts=ctx.now, id=m.id, series=m.series, S=S, vol0=vol0, vol=vol, T=T, close=m.close,
                             par=rp, mut=r, yb=m.yb, ya=m.ya, nb=m.nb, na=m.na, cy=cy, cn=cn, quoted_ok=ok)
    return r
M.TouchRaceM1.model = logged
sn = B.ledger_snaps(str(ROOT/'data'), 14)
out = B._run('strategies.p5_path.p5_touch_race_m1', 'P5', sn, params, 0.5)
json.dump({"rows": list(rows.values()), "frames": [s["ts"] for s in sn], "summary": out}, open(sys.argv[1], 'w'))
print("frames", len(sn), "rows", len(rows), "summary", json.dumps(out)[:600])
