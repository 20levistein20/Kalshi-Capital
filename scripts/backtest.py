#!/usr/bin/env python3
"""Backtester for quant researchers: run one strategy through the REAL engine (runner, broker, maker queue,
perps desk, stress gate, fees) over history, and report what it would have made.

  python3 scripts/backtest.py strategies/p2_spreads/p2_x.py                 # all modes that have data
  python3 scripts/backtest.py <file> --mode sim --days 14 --seeds 3         # synthetic world (plumbing only)
  python3 scripts/backtest.py <file> --mode snaps --days 7                  # the ledger's own 30-min snapshots
  python3 scripts/backtest.py <file> --mode candles --days 30               # perps only: Kalshi hourly candles
  python3 scripts/backtest.py <file> --params '{"z_in": 2.0}' --json        # a parameter variant

Modes
  sim      engine/sim.py: planted mean reversion; proves the code trades and survives. Its P&L means NOTHING.
  snaps    data/snaps/<day>/<HHMM>.json.gz (event ladders and, since the relaunch, perps) with results from
           data/meta/settled.json revealed only after their settlement time. Real quotes, real fees.
  candles  data/cache/perp_candles.json hourly closes for every perp (30 days), quoted at close +- half the
           median live spread from data/meta/perp_bars.json (or 5 bps). Perps strategies only.
Out-of-sample discipline: pass --split 0.5 to fit on the first half and report the second half separately;
a model that only works in-sample is not a model. Report: P&L, return on allocation, fills, fees, max
drawdown, hourly-return Sharpe (annualised), edge at fill, and per-mode verdicts. Sim P&L is never evidence.
"""
import argparse
import gzip
import json
import math
import pathlib
import shutil
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


def _sandbox(modname, pod, params=None, alloc=10000.0):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bt_"))
    (tmp / "root" / "config").mkdir(parents=True)
    (tmp / "root" / "fund").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "fund.json", tmp / "root" / "config" / "fund.json")
    shutil.copy(ROOT / "fund" / "pods.json", tmp / "root" / "fund" / "pods.json")
    bot = {"id": "BT-1", "pod": pod, "name": "backtest", "module": modname, "alloc": alloc, "cadence": "slow"}
    if params:
        bot["params"] = params
    json.dump({"bots": [bot]}, open(tmp / "root" / "fund" / "roster.json", "w"))
    return tmp


def _load(path):
    from admit import load
    modname, found = load(pathlib.Path(path))
    if len(found) != 1:
        raise SystemExit(f"{path}: must define exactly one Strategy subclass")
    return modname, found[0]


def _summary(tmp, curve, t_split=None):
    from engine.store import read_json, read_lines
    acct = read_json(tmp / "data" / "accounts" / "BT-1.json", {}) or {}
    fills = [f for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(p)] if (tmp / "data" / "fills").exists() else []
    fills = [f for f in fills if f.get("bot") == "BT-1"]
    trades = [f for f in fills if f["side"] in ("buy", "sell")]
    start = 10000.0                                  # the curve is P&L net of flows on a $10,000 base
    out = {}
    for name, rows in (("all", curve), ("in", [r for r in curve if t_split and r[0] < t_split]),
                       ("out", [r for r in curve if t_split and r[0] >= t_split])):
        if len(rows) < 2:
            continue
        eq = [r[1] for r in rows]
        pnl = eq[-1] - eq[0]
        hwm, mdd = eq[0], 0.0
        for e in eq:
            hwm = max(hwm, e)
            mdd = max(mdd, (hwm - e) / max(hwm, 1.0))
        rets = [(b - a) / max(a, 1.0) for a, b in zip(eq, eq[1:])]
        dt = (rows[-1][0] - rows[0][0]) / max(1, len(rows) - 1)
        sharpe = None
        if len(rets) > 5:
            m = sum(rets) / len(rets)
            sd = math.sqrt(sum((x - m) ** 2 for x in rets) / (len(rets) - 1))
            if sd > 0:
                sharpe = round(m / sd * math.sqrt(365 * 86400 / max(dt, 1.0)), 2)
        tr = [f for f in trades if rows[0][0] <= f["ts"] <= rows[-1][0]]
        out[name] = {"pnl": round(pnl, 2), "ret": round(pnl / start, 5), "max_dd": round(mdd, 5), "sharpe": sharpe,
                     "fills": len(tr), "perp_fills": sum(1 for f in tr if f.get("perp")),
                     "fees": round(sum(f.get("fee", 0.0) for f in tr), 2),
                     "edge_at_fill": round(sum(f.get("edge", 0.0) * f["qty"] for f in tr if f.get("fair") is not None) /
                                           max(1.0, sum(f["qty"] for f in tr if f.get("fair") is not None)), 5),
                     "days": round((rows[-1][0] - rows[0][0]) / 86400.0, 1)}
    out["rejects"] = acct.get("rej", 0)
    out["last_reject"] = acct.get("last_reject")
    out["last_error"] = acct.get("last_error")
    out["status"] = acct.get("status")
    return out


def _run(modname, pod, snaps, params, split):
    from engine.runner import run_tick
    tmp = _sandbox(modname, pod, params)
    try:
        curve, errors = [], []
        for snap in snaps:
            s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
            errors.extend(e["err"] for e in s["errors"] if e.get("bot") == "BT-1")
            a = json.load(open(tmp / "data" / "accounts" / "BT-1.json")) if (tmp / "data" / "accounts" / "BT-1.json").exists() else None
            if a is not None:
                eq = a["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in a.get("pos", {}).values())
                eq += sum(p["q"] * ((p.get("mk") or p["avg"]) - p["avg"]) for p in (a.get("perp") or {}).values())
                # net of capital flows (rookie top-up, capital pulled back, retirement): a constant $10,000 base
                curve.append((snap["ts"], 10000.0 + eq - a.get("flows", a.get("start", 0.0))))
        t_split = None
        if split and snaps:
            t_split = snaps[0]["ts"] + split * (snaps[-1]["ts"] - snaps[0]["ts"])
        out = _summary(tmp, curve, t_split)
        out["errors"] = errors[:5]
        out["steps"] = len(snaps)
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def sim_snaps(days, seed, step_s=1800):
    from engine.sim import SimWorld
    w = SimWorld(seed=seed, step_s=step_s)
    return [w.step() for _ in range(int(days * 86400 / step_s))]


def derive_no_sizes(markets):
    """Recorded snapshot rows (engine/runner._compact) keep ybs/yas but drop nbs/nas, which the live adapter sets
    (engine/adapters/kalshi.py: nbs = yas, nas = ybs). Without them a NO taker buy sees a zero-size ask and never
    fills in snaps mode. A NO ask is the YES bid and a NO bid is the YES ask, so when missing: nas = ybs where na
    is quoted, nbs = yas where nb is quoted. Rows that already carry a size are left alone. Replay-side only: the
    live fill logic is unchanged."""
    for m in markets or []:
        if m.get("nas") is None and m.get("na") is not None and m.get("ybs") is not None:
            m["nas"] = m["ybs"]
        if m.get("nbs") is None and m.get("nb") is not None and m.get("yas") is not None:
            m["nbs"] = m["yas"]
    return markets


def ledger_snaps(data, days):
    data = pathlib.Path(data)
    paths = sorted((data / "snaps").glob("*/*.json.gz"))
    out = []
    settled = json.load(open(data / "meta" / "settled.json")) if (data / "meta" / "settled.json").exists() else {}
    for p in paths:
        try:
            s = json.load(gzip.open(p, "rt"))
        except (OSError, json.JSONDecodeError):
            continue
        derive_no_sizes(s.get("markets"))
        out.append(s)
    if out:
        t_end = out[-1]["ts"]
        out = [s for s in out if s["ts"] >= t_end - days * 86400]
    for s in out:                                         # results only once they are public
        s["resolved"] = {mid: v[0] for mid, v in settled.items() if v[1] <= s["ts"]}
        s.setdefault("trades", {})
        s.setdefault("ext", {})
        s["ok"] = True
    return out


def candle_snaps(data, days, cfg):
    data = pathlib.Path(data)
    c = json.load(open(data / "cache" / "perp_candles.json")).get("candles", {}) if (data / "cache" / "perp_candles.json").exists() else {}
    bars = json.load(open(data / "meta" / "perp_bars.json")) if (data / "meta" / "perp_bars.json").exists() else {}
    specs = (cfg.get("perps") or {}).get("tickers") or {}
    by_ts = {}
    for t, rows in c.items():
        sps = sorted(r[3] for r in bars.get(t, []) if len(r) > 3 and r[3] and r[4])
        half_frac = None
        for ts, o, h, l, cl, v in rows:
            if cl is None:
                continue
            if half_frac is None:
                half_frac = (sps[len(sps) // 2] / cl / 2.0) if sps else 0.00025
            half = cl * half_frac
            by_ts.setdefault(ts, {})["P:" + t] = {
                "id": "P:" + t, "ticker": t, "kind": "perp", "title": t, "bid": round(cl - half, 6), "ask": round(cl + half, 6),
                "bs": 500.0, "as": 500.0, "last": cl, "ref": cl, "mark": cl, "cs": _cs(t), "minq": 0.01, "open": 1,
                "grp": (specs.get(t) or {}).get("grp", "OTHER"), "und": (specs.get(t) or {}).get("und")}
    stamps = sorted(by_ts)
    if stamps:
        stamps = [s for s in stamps if s >= stamps[-1] - days * 86400]
    return [{"ts": ts, "ok": True, "markets": [], "trades": {}, "ext": {}, "resolved": {}, "perps": by_ts[ts]} for ts in stamps]


_CS = {}


def _cs(t):
    """Contract size as the live engine last saw it (newest ledger snapshot), else the 2026-12 values."""
    if not _CS:
        try:
            p = sorted((ROOT / "data" / "snaps").glob("*/*.json.gz"))[-1]
            for pid, q in (json.load(gzip.open(p, "rt")).get("perps") or {}).items():
                if q.get("cs"):
                    _CS[pid[2:]] = float(q["cs"])
        except (IndexError, OSError, ValueError):
            pass
        for k, v in {"KXWTIFUTURE": 0.01, "KXBRENTFUTURE": 0.01, "KXHHGASFUTURE": 0.1, "KXGOLDPERP": 0.001,
                     "KXSILVERPERP": 0.1, "KXPLATINUMPERP": 0.001, "KXPALLADIUMPERP": 0.001, "KXALUMINUMPERP": 0.001,
                     "KXCOPPERPERP": 1.0, "KXRBOBFUTURE": 1.0, "KXDIESELFUTURE": 1.0}.items():
            _CS.setdefault(k, v)
    return _CS.get(t, 1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--mode", choices=["all", "sim", "snaps", "candles"], default="all")
    ap.add_argument("--days", type=float, default=None)
    ap.add_argument("--seeds", type=int, default=2)
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--params", default=None)
    ap.add_argument("--split", type=float, default=0.5)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    cfg = json.load(open(ROOT / "config" / "fund.json"))
    modname, cls = _load(a.path)
    params = json.loads(a.params) if a.params else None
    res = {"file": a.path, "name": cls.NAME, "pod": cls.POD, "params": params or {}, "ran": time.time(), "modes": {}}
    if a.mode in ("all", "sim"):
        res["modes"]["sim"] = [_run(modname, cls.POD, sim_snaps(a.days or 10, 31 + i), params, a.split) for i in range(a.seeds)]
    if a.mode in ("all", "snaps"):
        sn = ledger_snaps(a.data, a.days or 14) if pathlib.Path(a.data, "snaps").exists() else []
        res["modes"]["snaps"] = _run(modname, cls.POD, sn, params, a.split) if sn else {"skipped": "no ledger snapshots (bash scripts/sync_data.sh)"}
    if a.mode in ("all", "candles"):
        cn = candle_snaps(a.data, a.days or 30, cfg)
        res["modes"]["candles"] = _run(modname, cls.POD, cn, params, a.split) if cn else {"skipped": "no perp candles cached yet"}
    out_dir = ROOT / "research" / "backtests"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{pathlib.Path(a.path).stem}.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    if a.json:
        print(json.dumps(res, indent=1, default=str))
        return
    print(f"{cls.NAME} ({cls.POD})  params={params or {}}")
    for mode, r in res["modes"].items():
        for i, rr in enumerate(r if isinstance(r, list) else [r]):
            if "skipped" in rr:
                print(f"  {mode}: skipped ({rr['skipped']})")
                continue
            label = f"{mode}{'#' + str(i) if isinstance(r, list) else ''}"
            al = rr.get("all") or {}
            print(f"  {label}: {rr['steps']} steps, pnl {al.get('pnl')} ({al.get('ret')}), dd {al.get('max_dd')}, sharpe "
                  f"{al.get('sharpe')}, fills {al.get('fills')} (perp {al.get('perp_fills')}), fees {al.get('fees')}, "
                  f"edge@fill {al.get('edge_at_fill')}, errors {len(rr['errors'])}")
            if rr.get("out"):
                o = rr["out"]
                print(f"      out-of-sample half: pnl {o['pnl']}, sharpe {o['sharpe']}, fills {o['fills']}")
            if rr["errors"]:
                print("      errors:", " | ".join(rr["errors"][:2]))
    print("  (sim P&L is plumbing only; judge on snaps/candles out-of-sample)")


if __name__ == "__main__":
    main()
