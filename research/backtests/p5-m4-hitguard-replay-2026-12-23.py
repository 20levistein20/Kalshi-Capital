#!/usr/bin/env python3
"""[2026-12-23 copy for M4 hit-guard; docstring below is the 12-22 original]
P5 mutant M3 (running-extreme window) vs M1: replay of the real on_tick over every recorded frame in data/snaps
through the REAL engine (engine.runner.run_tick: build_view, Context, broker, fees). Read-only on data/ (copies into a
throwaway sandbox, writes only --out).

  PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-evolve-m3-replay-2026-12-22.py [--out DIR]

Adapted from research/backtests/p5-evolve-2026-W52-m1-replay.py. No look-ahead, enforced per frame (frame time = the snapshot's `ts`):
  * perp 30-min bars  : rows of data/meta/perp_bars.json with slot < the frame's slot (the engine rebuilds the frame's own slot).
  * hourly candles    : rows of data/cache/perp_candles.json kept only if ts + 3600 <= frame ts (a closed candle), asserted.
  * event results     : snap["resolved"] only for settlements with settle time <= frame ts (scripts/backtest.py).
  * rules text        : data/meta/rules.json is copied into the sandbox (static text of a listed market).
  * each tick asserts every bar ts <= frame ts and every hourly point ts <= frame ts.
Two replay modes per variant:
  seq : one sandbox over all frames in order, positions and strategy memory carry like the live account (a $10,000 request
        seated at the Rookie half = $5,000).
  iso : a FRESH sandbox for every frame (no position, empty strategy memory), history cut to that frame. This is the
        acceptance mode ("no position held"): the frame's decision depends only on what the ctx shows at that tick.
Per frame the harness classifies every monthly rung (the series of MAP ending in M) with the strategy's own model():
  hit (touched beyond the buffer, mode 'hit'), ambiguous (model() None because the window extreme is within hit_buf),
  clear (priced by the reflection model), unparseable (rules text empty/unparseable: stands aside), not_evaluated (its perp
  is closed or has no vol, so on_tick prices nothing), other_none (barrier/strike/close missing, T <= 0).
"""
import argparse
import gzip
import importlib
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as BT                                   # noqa: E402
from engine import broker as BR, runner                 # noqa: E402
from engine.sdk import realized_vol                     # noqa: E402

DATA = ROOT / "data"
BAR_S = 1800.0
# label -> (module, params)
VARIANTS = {"m4": ("strategies.p5_path.p5_reflect_extremum_m4", None),
            "m4_live": ("strategies.p5_path.p5_reflect_extremum_m4", {"min_edge": 0.08, "size_usd": 20.0}),
            "m4_guard0": ("strategies.p5_path.p5_reflect_extremum_m4", {"hit_guard": 0.0}),
            "m3": ("strategies.p5_path.p5_reflect_extremum_m3", None),
            "m3_live": ("strategies.p5_path.p5_reflect_extremum_m3", {"min_edge": 0.08, "size_usd": 20.0}),
            "m3_buf3": ("strategies.p5_path.p5_reflect_extremum_m3", {"hit_buf": 0.03}),
            "m1": ("strategies.p5_path.p5_reflect_extremum_m1", None)}
# the three rungs of the acceptance test: (label, series, strike key, strike)
ACCEPT = [("Brent HIGHM T90", "KXBRENTHIGHM", "floor", 90.0), ("gold HIGHM T3850", "KXGOLDHIGHM", "floor", 3850.0),
          ("gold LOWM T3600", "KXGOLDLOWM", "cap", 3600.0)]


def jload(p):
    with open(p) as f:
        return json.load(f)


def classify(strat, ctx, m, days, px, vol):
    """(class, result) for one MAP market using the strategy's own model(); 'ambiguous' is told from other None by the same test."""
    r = strat.model(ctx, m, days, px, vol)
    if r is not None:
        return ("hit" if r[2] == "hit" else "clear"), r
    if m.series.endswith("M") and hasattr(strat, "window_start_day") and strat.window_start_day(ctx.rules(m.id)) is None:
        return "unparseable", None
    pk, kind, dt_s = strat.MAP[m.series]
    st = m.get("strike") or {}
    B = st.get("floor") if kind == "hi" else st.get("cap")
    if B is None or B <= 0 or not m.close or px <= 0 or (m.close - ctx.now) <= 0:
        return "other_none", None
    return "ambiguous", None


def instrument(cls, log):
    orig_tick = cls.on_tick

    def on_tick(self, ctx):
        p = self.p
        row = {"ts": ctx.now, "perps": {}, "rungs": []}
        for pk in sorted({v[0] for v in self.MAP.values()}):
            q = ctx.perp(pk)
            if not q:
                continue
            bars = ctx.perp_hist(pk, "ref", "bars", n=p.n_bars, und=True) or ctx.perp_hist(pk, "mid", "bars", n=p.n_bars, und=True)
            hourly = ctx.perp_hist(pk, "mid", "hourly", n=p.n_hourly, und=True)
            seed = ctx.perp_hist(pk, "mid", "hourly", n=720, und=True)
            assert all(t <= ctx.now for t, _ in bars), "look-ahead: bar after frame"
            assert all(t <= ctx.now for t, _ in seed), "look-ahead: hourly point after frame"
            row["perps"][pk] = {"open": int(bool(q.get("open"))), "n_bars": len(bars), "n_hourly": len(hourly), "n_seed": len(seed),
                                "first_seed_ts": seed[0][0] if seed else None, "last_seed_ts": seed[-1][0] if seed else None}
        res = orig_tick(self, ctx)             # strategy memory (days_*) is updated here exactly as live
        for m in ctx.markets:
            if m.series not in self.MAP:
                continue
            pk, kind, dt_s = self.MAP[m.series]
            q = ctx.perp(pk)
            hourly = ctx.perp_hist(pk, "mid", "hourly", n=p.n_hourly, und=True)
            vol = realized_vol(hourly) if len(hourly) >= p.min_bars else None
            st = m.get("strike") or {}
            B = st.get("floor") if kind == "hi" else st.get("cap")
            rec = {"id": m["id"], "series": m.series, "monthly": m.series.endswith("M"), "kind": kind, "B": B, "close": m.close,
                   "yb": m.yb, "ya": m.ya, "nb": m.nb, "na": m.na, "yv": m.get("vol24"),
                   "held": bool(ctx.pos(m.token("Y")) > 0 or ctx.pos(m.token("N")) > 0)}
            if not q or not q.get("open") or vol is None or "days_" + pk not in ctx.memory:
                rec["cls"] = "not_evaluated"
                row["rungs"].append(rec)
                continue
            cs = q.get("cs") or 1.0
            px = (q.get("ref") or ctx.perp_mid(pk) or 0.0) / cs
            days = ctx.memory["days_" + pk]
            cls_, r = classify(self, ctx, m, days, px, vol)
            rec.update(cls=cls_, px=px, vol_raw=vol, vol_used=max(vol * p.vol_mult, p.vol_floor), T_days=(m.close - ctx.now) / 86400.0)
            if rec["monthly"] and hasattr(self, "window_start_day"):      # what the model saw: window start day, extremes (hourly closes + bars + ticks)
                ws = self.window_start_day(ctx.rules(m.id))
                rec["ws"] = ws
                if ws is not None:
                    rec["wide"], rec["strict"] = self.extreme(days, ws, kind), self.extreme(days, ws + 1, kind)
            rec["days_in_memory"] = len(days)
            rec["first_day"] = min(int(k) for k in days) if days else None
            if r is not None:
                lo, hi, mode = r
                rec.update(lo=lo, hi=hi, mode=mode)
                quote_ok = not (m.ya is None or m.yb is None or m.na is None or m.ya - m.yb > p.max_spread)
                rec["quote_ok"] = quote_ok
                if quote_ok:
                    cy, cn = ctx.cost_per(m.id, m.ya), ctx.cost_per(m.id, m.na)
                    ey = lo - cy if 0.03 <= m.ya <= 0.97 else -1.0
                    en = (1.0 - hi) - cn if (0.03 <= m.na <= 0.97 and m.yb <= p.yes_cap and mode == "model") else -1.0
                    rec.update(cy=cy, cn=cn, ey=ey, en=en, ey_raw=lo - cy, en_raw=(1.0 - hi) - cn)
            row["rungs"].append(rec)
        log["ticks"].append(row)
        return res

    cls.on_tick = on_tick
    return lambda: setattr(cls, "on_tick", orig_tick)


def load_cls(modname):
    mod = importlib.import_module(modname)
    return [v for v in vars(mod).values() if isinstance(v, type) and v.__module__ == mod.__name__ and hasattr(v, "on_tick") and v.__name__ != "Strategy"][0]


def cut(frame_ts, bars_all, candles_all):
    slot = int(frame_ts // BAR_S) * BAR_S
    bars = {t: [r for r in rows if r[0] < slot] for t, rows in bars_all.items()}
    cand = {t: [r for r in rows if r[0] + 3600 <= frame_ts] for t, rows in candles_all["candles"].items()}
    assert all(r[0] + 3600 <= frame_ts for rows in cand.values() for r in rows)
    return bars, cand


def run(modname, params, frames, bars_all, candles_all, rules, isolated):
    cls = load_cls(modname)
    log = {"ticks": [], "orders": [], "errors": []}
    restore = instrument(cls, log)
    orig_exec = BR.Broker.execute
    cur = {"i": None}

    def execute(self, acct, order):
        log["orders"].append({"frame": cur["i"], "ts": self.now, **{k: order.get(k) for k in ("inst", "side", "qty", "limit", "fair", "tag")}})
        return orig_exec(self, acct, order)
    BR.Broker.execute = execute
    tmp = None
    try:
        for i, snap in enumerate(frames):
            if tmp is None or isolated:
                if tmp is not None:
                    shutil.rmtree(tmp, ignore_errors=True)
                tmp = BT._sandbox(modname, "P5", params, 10000.0)
                (tmp / "data" / "meta").mkdir(parents=True, exist_ok=True)
                (tmp / "data" / "cache").mkdir(parents=True, exist_ok=True)
                json.dump(rules, open(tmp / "data" / "meta" / "rules.json", "w"))
            d = tmp / "data"
            now = snap["ts"]
            bars, cand = cut(now, bars_all, candles_all)
            json.dump(bars, open(d / "meta" / "perp_bars.json", "w"))
            json.dump({"ts": now, "candles": cand, "err": {}}, open(d / "cache" / "perp_candles.json", "w"))
            cur["i"] = i
            n0 = len(log["ticks"])
            s = runner.run_tick(tmp / "root", d, now=now, snapshot=snap, build_site=False, record=False)
            log["errors"].extend(e["err"] for e in s["errors"] if e.get("bot") == "BT-1")
            if len(log["ticks"]) == n0:                       # the bot did not run (e.g. skipped tick)
                log["ticks"].append({"ts": now, "perps": {}, "rungs": [], "skipped": True})
            log["ticks"][-1]["frame"] = i
        acct = jload(tmp / "data" / "accounts" / "BT-1.json")
        fills = [json.loads(l) for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for l in open(p) if l.strip()] if (tmp / "data" / "fills").exists() else []
        log["fills_last_sandbox"] = [f for f in fills if f.get("bot") == "BT-1"]
        log["final_acct"] = {k: acct.get(k) for k in ("cash", "real", "fees", "pos")}
    finally:
        BR.Broker.execute = orig_exec
        restore()
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)
    return log


def rnd(x):
    """Round floats to 6 digits and drop None entries from dicts (keeps the log file small)."""
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: rnd(v) for k, v in x.items() if v is not None}
    if isinstance(x, (list, tuple)):
        return [rnd(v) for v in x]
    return x


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "research" / "backtests"))
    ap.add_argument("--variants", default=",".join(VARIANTS))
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
    rules = {k: v for k, v in jload(DATA / "meta" / "rules.json").items() if isinstance(v, str)}
    out = {"frames": [f["ts"] for f in frames], "accept": ACCEPT}
    for label in a.variants.split(","):
        mod, params = VARIANTS[label]
        for mode in ("seq", "iso"):
            lg = run(mod, params, frames, bars_all, candles_all, rules, mode == "iso")
            if label.endswith("_live"):                  # same decisions as m3 (size only): keep the orders, drop the per-rung log
                lg["ticks"] = [{"ts": t["ts"], "frame": t.get("frame")} for t in lg["ticks"]]
            out[f"{label}_{mode}"] = lg
            print(label, mode, "frames", len(frames), "orders", len(lg["orders"]), "errors", lg["errors"][:3], flush=True)
    with gzip.open(pathlib.Path(a.out) / "p5-m4-hitguard-replay-2026-12-23.out.json.gz", "wt") as fh:
        json.dump(rnd(out), fh, separators=(",", ":"))


if __name__ == "__main__":
    main()
