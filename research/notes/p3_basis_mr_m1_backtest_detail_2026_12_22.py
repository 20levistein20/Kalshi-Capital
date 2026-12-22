"""Backtest detail for P3 basis bots: the same engine run as scripts/backtest.py (it imports its helpers, repeats its
_run loop unchanged) plus what the summary does not print: funding charged, round trips and in/out-of-sample splits of
both. Read-only on the repo; sandbox accounts are deleted after each run.

  python3 research/notes/p3_basis_mr_m1_backtest_detail_2026_12_22.py <strategy file> [--params '{...}'] [--mode snaps|candles|both]
"""
import argparse
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import backtest as B                                   # noqa: E402


def run(modname, pod, snaps, params, split=0.5):
    from engine.runner import run_tick
    from engine.store import read_lines
    tmp = B._sandbox(modname, pod, params)
    try:
        curve, fund_curve, errors = [], [], []
        for snap in snaps:
            s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
            errors.extend(e["err"] for e in s["errors"] if e.get("bot") == "BT-1")
            p = tmp / "data" / "accounts" / "BT-1.json"
            a = json.load(open(p)) if p.exists() else None
            if a is not None:
                eq = a["cash"] + sum(q["q"] * q.get("mk", q["avg"]) for q in a.get("pos", {}).values())
                eq += sum(q["q"] * ((q.get("mk") or q["avg"]) - q["avg"]) for q in (a.get("perp") or {}).values())
                curve.append((snap["ts"], 10000.0 + eq - a.get("flows", a.get("start", 0.0))))
                fund_curve.append((snap["ts"], a.get("funding", 0.0)))
        t_split = snaps[0]["ts"] + split * (snaps[-1]["ts"] - snaps[0]["ts"]) if snaps else None
        out = B._summary(tmp, curve, t_split)
        fills = [f for q in sorted((tmp / "data" / "fills").glob("*.jsonl")) for f in read_lines(q)] if (tmp / "data" / "fills").exists() else []
        fills = sorted((f for f in fills if f.get("bot") == "BT-1" and f.get("perp")), key=lambda f: f["ts"])
        trips = []                                   # (open ts, close ts, side) when the signed position returns to 0
        pos, t0, side0 = 0.0, None, None
        for f in fills:
            d = f["qty"] if f["side"] == "buy" else -f["qty"]
            if abs(pos) < 1e-9:
                t0, side0 = f["ts"], ("long" if d > 0 else "short")
            pos += d
            if abs(pos) < 1e-6:
                trips.append((t0, f["ts"], side0))
                pos = 0.0

        def fund_between(lo, hi):
            vals = [v for t, v in fund_curve if lo <= t <= hi]
            return round(vals[-1] - ([v for t, v in fund_curve if t < lo] or [0.0])[-1], 2) if vals else 0.0
        t_lo, t_hi = (snaps[0]["ts"], snaps[-1]["ts"]) if snaps else (0, 0)
        out["funding"] = {"all": fund_between(t_lo, t_hi), "in": fund_between(t_lo, t_split - 1), "out": fund_between(t_split, t_hi)}
        out["round_trips"] = {"all": len(trips), "in": sum(1 for t in trips if t[1] < t_split), "out": sum(1 for t in trips if t[1] >= t_split)}
        out["open_at_end"] = round(pos, 2)
        out["pnl_pct_dd_note"] = "max_dd is a fraction of the high-water equity on a $10,000 base"
        out["errors"] = errors[:5]
        out["steps"] = len(snaps)
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--params", default=None)
    ap.add_argument("--mode", default="both")
    ap.add_argument("--data", default=str(ROOT / "data"))
    a = ap.parse_args()
    cfg = json.load(open(ROOT / "config" / "fund.json"))
    modname, cls = B._load(a.path)
    params = json.loads(a.params) if a.params else None
    res = {"file": a.path, "params": params or {}}
    if a.mode in ("both", "snaps"):
        res["snaps"] = run(modname, cls.POD, B.ledger_snaps(a.data, 14), params)
    if a.mode in ("both", "candles"):
        res["candles"] = run(modname, cls.POD, B.candle_snaps(a.data, 30, cfg), params)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
