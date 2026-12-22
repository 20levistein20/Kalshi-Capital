#!/usr/bin/env python3
"""scripts/backtest.py's snaps mode for the P7 copper ladder bots, with the one thing its sandbox lacks: the hourly candle cache
that the live engine holds, truncated at every tick to what the live engine would have had then (daily 00:21Z refresh, candle ts is
the END of its hour, nothing newer). Without it a bot that reads ctx.perp_hist(res='hourly') sees only the sandbox's own bars (none
at the start) and stands aside, which is what the stock snaps mode shows for m2 (0 fills).

Same engine path as the stock harness (engine.runner.run_tick on each recorded snapshot, results revealed only after settlement,
broker and risk gate included). Read-only on data/. Prints the stock harness's numbers (P&L, fills, fees, edge at fill, OOS half).

  python3 research/notes/code/p7_ladder_m2_backtest.py <strategy.py> ['{"param": v}'] [--split 0.5]
"""
import json, pathlib, shutil, sys, math
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import backtest as B                                          # noqa: E402
from engine.runner import run_tick                            # noqa: E402

CAND = json.load(open(ROOT / "data/cache/perp_candles.json"))
OFF = CAND["ts"] % 86400


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    split = 0.5
    if "--split" in sys.argv:
        split = float(sys.argv[sys.argv.index("--split") + 1])
        args = [a for a in args if a != str(split)]
    path = args[0]
    params = json.loads(args[1]) if len(args) > 1 else None
    modname, cls = B._load(path)
    snaps = B.ledger_snaps(ROOT / "data", 30)
    tmp = B._sandbox(modname, cls.POD, params)
    curve, errors, notes = [], [], []
    try:
        (tmp / "data" / "cache").mkdir(parents=True, exist_ok=True)
        for snap in snaps:
            t = snap["ts"]
            ref_t = math.floor(t / 86400.0) * 86400.0 + OFF
            if ref_t > t:
                ref_t -= 86400.0
            cd = {"ts": ref_t, "candles": {k: [r for r in v if r[0] <= ref_t] for k, v in CAND["candles"].items()}, "err": {}}
            json.dump(cd, open(tmp / "data" / "cache" / "perp_candles.json", "w"))
            s = run_tick(tmp / "root", tmp / "data", now=t, snapshot=snap, build_site=False, record=False)
            errors.extend(e["err"] for e in s["errors"] if e.get("bot") == "BT-1")
            ap = tmp / "data" / "accounts" / "BT-1.json"
            if ap.exists():
                a = json.load(open(ap))
                eq = a["cash"] + sum(p["q"] * p.get("mk", p["avg"]) for p in a.get("pos", {}).values())
                curve.append((t, 10000.0 + eq - a.get("flows", a.get("start", 0.0))))
                notes.append((t, a.get("notes")))
        t_split = snaps[0]["ts"] + split * (snaps[-1]["ts"] - snaps[0]["ts"])
        out = B._summary(tmp, curve, t_split)
        out["errors"] = errors[:5]
        out["steps"] = len(snaps)
        out["params"] = params or {}
        fills = [json.loads(l) for p in sorted((tmp / "data" / "fills").glob("*.jsonl")) for l in open(p)] if (tmp / "data" / "fills").exists() else []
        fills = [f for f in fills if f.get("bot") == "BT-1"]
        out["fills_detail"] = [(round(f["ts"]), f["inst"].split(":", 1)[1], f["side"], f["qty"], f["px"], f.get("fair"), "M" if f.get("maker") else "T") for f in fills]
        out["last_notes"] = notes[-1][1] if notes else None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({k: v for k, v in out.items() if k != "fills_detail"}, default=str))
    for f in out["fills_detail"]:
        print("   fill", f)


if __name__ == "__main__":
    main()
