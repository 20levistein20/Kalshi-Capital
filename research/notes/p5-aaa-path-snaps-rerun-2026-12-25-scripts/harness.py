"""Scratch replay harness (not committed): same loop as scripts/backtest.py _run, but keeps fills and logs per-frame funnel rows."""
import sys, json, pathlib, shutil, importlib
ROOT = pathlib.Path("/home/claude/kalshi-capital")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT/"scripts"))
import backtest as bt

def replay(path, params=None, days=30.0, tag="run", outdir=None):
    modname, cls = bt._load(path)
    funnel = []     # per frame: list of row dicts (compact)
    orig_on_tick = cls.on_tick
    def wrapped(self, ctx):
        rows = self.scan(ctx)
        funnel.append({"ts": ctx.now, "rows": [{k: r.get(k) for k in ("id","series","und","kind","K","yb","ya","nb","na","yas","ybs","why","p_lo","p_hi","edge_y","edge_n","bound_y","t_lo","t_hi")} | {"B": r.get("B")} for r in rows]})
        orders = []
        ob, os_ = ctx.buy, ctx.sell
        def b(tok, qty, fair, limit=None, **kw):
            orders.append({"op": "buy", "tok": tok, "qty": qty, "fair": fair, "limit": limit, "post_only": bool(kw.get("post_only")), "tag": kw.get("tag")})
            return ob(tok, qty, fair, limit=limit, **kw)
        def sl(tok, qty, limit=None, **kw):
            orders.append({"op": "sell", "tok": tok, "qty": qty, "limit": limit, "tag": kw.get("tag")})
            return os_(tok, qty, limit=limit, **kw)
        ctx.buy, ctx.sell = b, sl
        funnel[-1]["orders"] = orders
        funnel[-1]["cash"] = ctx.cash
        return orig_on_tick(self, ctx)
    cls.on_tick = wrapped
    sn = bt.ledger_snaps(str(ROOT/"data"), days)
    from engine.runner import run_tick
    tmp = bt._sandbox(modname, cls.POD, params)
    curve = []
    try:
        for snap in sn:
            s = run_tick(tmp/"root", tmp/"data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
            errs = [e for e in s["errors"] if e.get("bot")=="BT-1"]
            if errs: print("ERR", errs[:1])
        from engine.store import read_lines
        fills = [f for p in sorted((tmp/"data"/"fills").glob("*.jsonl")) for f in read_lines(p)]
        fills = [f for f in fills if f.get("bot")=="BT-1"]
        acct = json.load(open(tmp/"data"/"accounts"/"BT-1.json"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    t0, t1 = sn[0]["ts"], sn[-1]["ts"]
    return {"fills": fills, "funnel": funnel, "acct": acct, "t0": t0, "t1": t1, "tsplit": t0+0.5*(t1-t0),
            "frames": [s["ts"] for s in sn], "settled": {m: v for m, v in json.load(open(ROOT/"data/meta/settled.json")).items()}}

if __name__ == "__main__":
    import pickle
    path = sys.argv[1]; params = json.loads(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != "-" else None
    out = sys.argv[3]
    r = replay(path, params)
    pickle.dump(r, open(out, "wb"))
    print(len(r["fills"]), "fills,", len(r["funnel"]), "frames", r["t0"], r["t1"])
