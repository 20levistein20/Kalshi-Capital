"""Replay harness for the carried-level test (adapted from p5-aaa-path-snaps-rerun-2026-12-25-scripts/harness.py).
Same loop as scripts/backtest.py _run (real engine, real broker, ledger snaps), plus per-frame row capture and, for
every tradeable row-frame, a leave-one-out (LOO) re-pricing with the terminal rung nearest to the strike removed.
No look-ahead: every capture uses only the frame's own ctx. Usage:
  python3 harness.py <strategy.py> <out.pkl> [max_frames] [params-json]
"""
import sys, json, pathlib, shutil, copy, pickle
ROOT = pathlib.Path("/home/claude/kalshi-capital")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import backtest as bt
from engine.model import Obj
from engine.sdk import norm_cdf

KEEP = ("id", "series", "und", "kind", "K", "yb", "ya", "nb", "na", "yas", "ybs", "why", "p_lo", "p_hi",
        "edge_y", "edge_n", "bound_y", "t_lo", "t_hi")


class _Proxy:
    """The part of ctx that scan()/build() read, over a filtered market list and a COPY of the memory."""
    def __init__(self, ctx, markets):
        self.markets, self.memory, self.now = markets, copy.deepcopy(dict(ctx.memory)), ctx.now
        self.cost_per, self.get = ctx.cost_per, ctx.get


def loo_row(strat, ctx, r):
    """Re-price one tradeable row with its nearest terminal anchor removed. Returns dict or None."""
    A = type(strat)
    und, kind = A.MAP[r["series"]] if False else strat.MAP[r["series"]]
    end = A.tday(r["id"])
    tser, _ = strat.UND[und]
    rungs, _ = strat.terminal(ctx, tser, end)
    if not rungs:
        return None
    K = r["K"]
    kstar = min((abs(k - K), k) for k, _, _ in rungs)[1]
    keep = []
    for m in ctx.markets:
        if m.series in strat.MAP:
            if m.id == r["id"]:
                keep.append(m)
            continue
        if m.series in tser and A.tday(m.id) == end and strat.rung(m) == kstar:
            continue
        keep.append(m)
    px = _Proxy(ctx, keep)
    rows = strat.scan(px)
    q = ([q for q in rows if q["id"] == r["id"]] or [None])[0]
    out = {k: (q.get(k) if q else None) for k in KEEP}
    out["kstar"], out["dK"] = kstar, abs(kstar - K)
    # held-out CDF error of the removed anchor itself (interior anchors only; bid and ask curves averaged)
    errs = []
    for side in ("a", "b"):
        pts = strat.curve(rungs, side)
        for i in range(1, len(pts) - 1):
            if pts[i][0] == kstar:
                (k0, z0), (k1, z1), (k, z) = pts[i - 1], pts[i + 1], pts[i]
                zh = z0 + (z1 - z0) * (k - k0) / (k1 - k0)
                errs.append(abs(norm_cdf(zh) - norm_cdf(z)))
    out["anchor_err"] = sum(errs) / len(errs) if errs else None
    # relaxed: the same pricing with the anchor-gap guard off (the guard would otherwise refuse to price the very
    # interpolation we want to score); all other logic, memory and quotes identical
    p0 = strat.p
    try:
        strat.p = Obj({**dict(p0), "seg_frac": 9.0})
        rows2 = strat.scan(_Proxy(ctx, keep))
    finally:
        strat.p = p0
    q2 = ([q for q in rows2 if q["id"] == r["id"]] or [None])[0]
    out["relaxed"] = {k: (q2.get(k) if q2 else None) for k in KEEP}
    return out


def refreshed_row(strat, ctx, r, S, N):
    """EVALUATION ONLY (uses a later fresh level): re-price a carried row with the next fresh frame's (S, N) in place of the
    carried memory. Same ladder, same everything else."""
    und, _ = strat.MAP[r["series"]]
    end = type(strat).tday(r["id"])
    px = _Proxy(ctx, [m for m in ctx.markets if m.series not in strat.MAP or m.id == r["id"]])
    px.memory["last_" + und] = [end - N, S, ctx.now]
    q = ([q for q in strat.scan(px) if q["id"] == r["id"]] or [None])[0]
    return {k: (q.get(k) if q else None) for k in KEEP} | {"B": (q or {}).get("B")}


def replay(path, params=None, max_frames=None, loo=True, override=None):
    modname, cls = bt._load(path)
    funnel = []
    orig = cls.on_tick

    def wrapped(self, ctx):
        rows = self.scan(ctx)
        rec = {"ts": ctx.now, "rows": [], "orders": []}
        for r in rows:
            d = {k: r.get(k) for k in KEEP}
            d["B"] = r.get("B")
            if loo and r.get("why") is None:
                d["loo"] = loo_row(self, ctx, r)
            if override and r.get("why") is None and r.get("B") and not r["B"]["fresh"]:
                ov = override.get((len(funnel), r["und"]))
                if ov:
                    d["refreshed"] = refreshed_row(self, ctx, r, ov[0], ov[1])
            rec["rows"].append(d)
        ob, os_ = ctx.buy, ctx.sell

        def b(tok, qty, fair, limit=None, **kw):
            rec["orders"].append({"op": "buy", "tok": tok, "qty": qty, "fair": fair, "limit": limit,
                                  "post_only": bool(kw.get("post_only")), "tag": kw.get("tag")})
            return ob(tok, qty, fair, limit=limit, **kw)

        def sl(tok, qty, limit=None, **kw):
            rec["orders"].append({"op": "sell", "tok": tok, "qty": qty, "limit": limit, "tag": kw.get("tag")})
            return os_(tok, qty, limit=limit, **kw)
        ctx.buy, ctx.sell = b, sl
        funnel.append(rec)
        return orig(self, ctx)
    cls.on_tick = wrapped
    sn = bt.ledger_snaps(str(ROOT / "data"), 30.0)
    if max_frames:
        sn = sn[:max_frames]
    from engine.runner import run_tick
    tmp = bt._sandbox(modname, cls.POD, params)
    try:
        for snap in sn:
            s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
            errs = [e for e in s["errors"] if e.get("bot") == "BT-1"]
            if errs:
                print("ERR", errs[:1])
        from engine.store import read_lines
        fills = [f for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(p)]
        fills = [f for f in fills if f.get("bot") == "BT-1"]
        acct = json.load(open(tmp / "data" / "accounts" / "BT-1.json"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    t0, t1 = sn[0]["ts"], sn[-1]["ts"]
    return {"fills": fills, "funnel": funnel, "acct": acct, "t0": t0, "t1": t1, "frames": [s["ts"] for s in sn],
            "path": str(path), "params": params}


if __name__ == "__main__":
    path, out = sys.argv[1], sys.argv[2]
    mf = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3] not in ("-", "0") else None
    params = json.loads(sys.argv[4]) if len(sys.argv) > 4 else None
    r = replay(path, params, mf)
    pickle.dump(r, open(out, "wb"))
    print(path, len(r["fills"]), "fills,", len(r["funnel"]), "frames", r["t0"], r["t1"])
