#!/usr/bin/env python3
"""P5 W52 evolve: replay P5-01 (parent) and M1 over every recorded frame in data/snaps through the REAL engine
(engine.runner.run_tick: build_view, Context, broker, fees), read-only on data/ (copies nothing back).

  PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-evolve-2026-W52-m1-replay.py [--out DIR]

No look-ahead, enforced per frame (frame time = the snapshot's own `ts`):
  * perp 30-min bars  : rows of data/meta/perp_bars.json with slot < the frame's slot are kept (those were final
    when the frame was taken); the frame's own slot is NOT copied, the engine rebuilds it from the frame's quote
    (engine.perptape.update inside run_tick), exactly as the live engine does before a strategy runs.
  * hourly candles    : rows of data/cache/perp_candles.json kept only if ts + 3600 <= frame ts (a closed candle);
    the file's last candle (00:00 on 12-21, partial at its 00:01 fetch) and everything after a frame are dropped.
  * event results    : snap["resolved"] only for settlements whose settle time <= frame ts (scripts/backtest.py).
  * strategy memory (days_*) persists across frames like the live account's.
  * each frame asserts: every bar ts <= frame ts, every candle ts+3600 <= frame ts, every hourly point ts <= frame ts.
Two sandboxes (parent, M1), each a $10,000 request seated at the Rookie half = $5,000, as live.
Caveats are listed in the note, not hidden here.
"""
import argparse
import collections
import gzip
import json
import math
import os
import pathlib
import shutil
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as BT                                   # noqa: E402  (scripts/backtest.py: _sandbox, ledger_snaps)
from engine import broker as BR, runner                 # noqa: E402
from engine.sdk import realized_vol, YEAR_S             # noqa: E402

DATA = ROOT / "data"
# (module, params). parent_unc = the parent with max_open raised to 99 (diagnostic only: lists every entry the parent's rule
# fires on once its 4 slots are full; the real parent = "parent").
VARIANTS = {"parent": ("strategies.p5_path.p5_reflect_extremum", None),
            "m1": ("strategies.p5_path.p5_reflect_extremum_m1", None),
            "parent_unc": ("strategies.p5_path.p5_reflect_extremum", {"max_open": 99})}
BAR_S = 1800.0


def jload(p):
    with open(p) as f:
        return json.load(f)


def implied_vol(strat, px, B, T, kind, dt_s, mid):
    """Vol at which the bot's own reflection formula (with its discretisation shift) returns the quote mid."""
    def f(v):
        sh = 0.5826 * v * math.sqrt(dt_s / YEAR_S)
        return strat.reflect(px, B, T, v, kind, sh)
    lo, hi = 0.03, 2.5
    flo, fhi = f(lo), f(hi)
    if flo is None or fhi is None or not (flo < mid < fhi):
        return None
    for _ in range(50):
        m = 0.5 * (lo + hi)
        if f(m) < mid:
            lo = m
        else:
            hi = m
    return 0.5 * (lo + hi)


def instrument(cls, log):
    orig_model, orig_tick = cls.model, cls.on_tick

    def model(self, ctx, m, days, px, bars_vol):
        r = orig_model(self, ctx, m, days, px, bars_vol)
        p = self.p
        pk, kind, dt_s = self.MAP[m.series]
        st = m.get("strike") or {}
        B = st.get("floor") if kind == "hi" else st.get("cap")
        held = ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0
        rec = {"ts": ctx.now, "id": m["id"], "series": m.series, "pk": pk, "kind": kind, "B": B, "px": px,
               "T_days": (m.close - ctx.now) / 86400.0, "bars_vol": bars_vol,
               "vol_used": max(bars_vol * p.vol_mult, p.vol_floor), "held": held,
               "yb": m.yb, "ya": m.ya, "nb": m.nb, "na": m.na, "res": None}
        if r is not None:
            lo, hi, mode = r
            rec["res"] = [lo, hi, mode]
            quote_ok = not (m.ya is None or m.yb is None or m.na is None or m.ya - m.yb > p.max_spread)
            rec["quote_ok"] = quote_ok
            if quote_ok:
                cy, cn = ctx.cost_per(m.id, m.ya), ctx.cost_per(m.id, m.na)
                rec.update(cy=cy, cn=cn, ey_raw=lo - cy, en_raw=(1.0 - hi) - cn,
                           ey_ok=0.03 <= m.ya <= 0.97, en_ok=(0.03 <= m.na <= 0.97 and m.yb <= p.yes_cap and mode == "model"))
                rec["ey"] = rec["ey_raw"] if rec["ey_ok"] else -1.0
                rec["en"] = rec["en_raw"] if rec["en_ok"] else -1.0
                if mode == "model" and m.ya is not None and m.yb is not None:
                    rec["impl_vol"] = implied_vol(self, px, B, (m.close - ctx.now) / YEAR_S, kind, dt_s, 0.5 * (m.ya + m.yb))
        log["model"].append(rec)
        return r

    def on_tick(self, ctx):
        p = self.p
        row = {"ts": ctx.now, "perps": {}, "n_mine": sum(1 for m in ctx.markets if m.series in self.MAP)}
        for pk in sorted({v[0] for v in self.MAP.values()}):
            q = ctx.perp(pk)
            if not q:
                continue
            bars = ctx.perp_hist(pk, "ref", "bars", n=p.n_bars, und=True) or ctx.perp_hist(pk, "mid", "bars", n=p.n_bars, und=True)
            hourly = ctx.perp_hist(pk, "mid", "hourly", n=336, und=True)
            assert all(t <= ctx.now for t, _ in bars), "look-ahead: bar after frame"
            assert all(t <= ctx.now for t, _ in hourly), "look-ahead: hourly point after frame"
            row["perps"][pk] = {"open": int(bool(q.get("open"))), "n_bars": len(bars), "vol_bars": realized_vol(bars),
                                "n_hourly": len(hourly), "vol_hourly": realized_vol(hourly) if len(hourly) >= 4 else None,
                                "last_hourly_ts": hourly[-1][0] if hourly else None,
                                "first_hourly_ts": hourly[0][0] if hourly else None}
        log["ticks"].append(row)
        return orig_tick(self, ctx)

    cls.model, cls.on_tick = model, on_tick
    return lambda: (setattr(cls, 'model', orig_model), setattr(cls, 'on_tick', orig_tick))


def run_variant(label, modname, params, frames, bars_all, candles_all):
    import importlib
    mod = importlib.import_module(modname)
    cls = [v for v in vars(mod).values() if isinstance(v, type) and v.__module__ == mod.__name__ and hasattr(v, "on_tick") and v.__name__ != "Strategy"][0]
    log = {"model": [], "ticks": [], "orders": []}
    restore = instrument(cls, log)
    orig_exec = BR.Broker.execute

    def execute(self, acct, order):
        log["orders"].append({"ts": self.now, "bot": acct["bot"], **{k: order.get(k) for k in ("inst", "side", "qty", "limit", "fair", "tag")}})
        return orig_exec(self, acct, order)
    BR.Broker.execute = execute
    tmp = BT._sandbox(modname, "P5", params, 10000.0)
    d = tmp / "data"
    (d / "meta").mkdir(parents=True, exist_ok=True)
    (d / "cache").mkdir(parents=True, exist_ok=True)
    errors = []
    try:
        for snap in frames:
            now = snap["ts"]
            slot = int(now // BAR_S) * BAR_S
            bars = {t: [r for r in rows if r[0] < slot] for t, rows in bars_all.items()}
            cand = {t: [r for r in rows if r[0] + 3600 <= now] for t, rows in candles_all["candles"].items()}
            assert all(r[0] + 3600 <= now for rows in cand.values() for r in rows)
            json.dump(bars, open(d / "meta" / "perp_bars.json", "w"))
            json.dump({"ts": now, "candles": cand, "err": {}}, open(d / "cache" / "perp_candles.json", "w"))
            s = runner.run_tick(tmp / "root", d, now=now, snapshot=snap, build_site=False, record=False)
            errors.extend(e["err"] for e in s["errors"] if e.get("bot") == "BT-1")
            ac = jload(d / "accounts" / "BT-1.json")
            log.setdefault("rej_trace", []).append([now, ac.get("rej", 0), ac.get("last_reject"), len(ac.get("pos") or {}), ac.get("cash")])
        fills = [json.loads(l) for p in sorted((d / "fills").glob("*.jsonl")) for l in open(p) if l.strip()] if (d / "fills").exists() else []
        acct = jload(d / "accounts" / "BT-1.json")
        log["fills"] = [f for f in fills if f.get("bot") == "BT-1"]
        log["final_pos"] = acct.get("pos")
        log["cash"], log["real"], log["fees"], log["errors"] = acct.get("cash"), acct.get("real"), acct.get("fees"), errors[:5]
    finally:
        BR.Broker.execute = orig_exec
        restore()
        shutil.rmtree(tmp, ignore_errors=True)
    return log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "research" / "backtests"))
    a = ap.parse_args()
    frames = BT.ledger_snaps(DATA, 365)
    for fr in frames:                 # recorded frames keep no NO-side sizes; a NO ask is the YES bid, so size = ybs (and nbs = yas)
        for m in fr["markets"]:
            if m.get("nas") is None and m.get("ybs") is not None:
                m["nas"] = m["ybs"]
            if m.get("nbs") is None and m.get("yas") is not None:
                m["nbs"] = m["yas"]
    bars_all = {k: v for k, v in jload(DATA / "meta" / "perp_bars.json").items() if not k.startswith("_")}
    candles_all = jload(DATA / "cache" / "perp_candles.json")
    out = {"frames": [f["ts"] for f in frames]}
    for label, (mod, params) in VARIANTS.items():
        out[label] = run_variant(label, mod, params, frames, bars_all, candles_all)
        print(label, "frames", len(frames), "model calls", len(out[label]["model"]), "orders", len(out[label]["orders"]),
              "fills", len(out[label]["fills"]), "errors", out[label]["errors"])
    json.dump(out, open(pathlib.Path(a.out) / "p5-evolve-2026-W52-m1-replay.out.json", "w"))


if __name__ == "__main__":
    main()
