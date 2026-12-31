#!/usr/bin/env python3
"""P8 holiday question: m4 on the recorded books over a WINDOW (holiday vs normal days), read-only on data/.

scripts/backtest.py takes `--days N` (the LAST N days) only, and it always writes research/backtests/<stem>.json, which this
task may not touch. This wrapper therefore imports backtest.py (not edited), clamps the frames it reads to [--from, --to)
by wrapping engine.panel.frames, and runs exactly what `backtest.py <file> --mode fine --series S --prints P` runs
(`run_fine` with the seated bot's live params, `fine_lines` for the report), WITHOUT saving a result file.

    python3 -I research/notes/p8-holiday-wti-2026-12-31-replay.py --series KXWTI --prints volume \
        --from 2026-12-27T00:00 --to 2026-12-28T00:00

Windows are pinned (the ledger keeps growing; the last frame when this was written is 2026-12-31 04:46:33Z).
"""
import argparse, calendar, json, pathlib, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import backtest as bt  # noqa: E402
from engine import panel  # noqa: E402

BOT = ROOT / "strategies/p8_flow/p8_fastclock_flat_maker_m4.py"


def ts(s):
    t = time.strptime(s, "%Y-%m-%dT%H:%M")
    return float(calendar.timegm(t))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", required=True)
    ap.add_argument("--prints", choices=["volume", "strict", "off"], required=True)
    ap.add_argument("--from", dest="a", required=True)
    ap.add_argument("--to", dest="b", required=True)
    ap.add_argument("--perp-lag", type=int, default=0)
    a = ap.parse_args()
    lo, hi = ts(a.a), ts(a.b)
    real = panel.frames

    def clamped(data, start=None, end=None, **kw):
        s = lo if start is None else max(lo, start)
        e = hi if end is None else min(hi, end)
        return real(data, start=s, end=e, **kw)
    panel.frames = clamped
    cfg = json.load(open(ROOT / "config/fund.json"))
    modname, cls = bt._load(str(BOT))
    params, note = bt.seated_params(modname, cls)
    series = [x for x in a.series.split(",") if x]
    rr = bt.run_fine(modname, cls.POD, cls.CADENCE, str(ROOT / "data"), cfg, days=None, series=series, clock=None,
                     params=params, split=0.5, idle_rule_off=True, cull_off=True, perp_lag=a.perp_lag, prints=a.prints)
    print(f"WINDOW {a.a}Z to {a.b}Z  series {a.series}  --prints {a.prints}  (seat note: {note})")
    print(f"params={params}")
    if "skipped" in rr:
        print("skipped:", rr["skipped"]); return
    al = rr.get("all") or {}
    print(f"  fine: {rr['steps']} steps, pnl {al.get('pnl')} ({al.get('ret')}), fills {al.get('fills')}, fees {al.get('fees')}, errors {len(rr['errors'])}")
    for ln in bt.report_lines("fine", rr):
        print("      " + ln)
    pr = (rr.get("fine") or {}).get("prints") or {}
    for r in pr.get("rows") or []:
        print("      maker fill: %s %s %s %s @ %s" % (time.strftime("%m-%d %H:%M:%SZ", time.gmtime(r[0])), r[1], r[2], r[3], r[4]))
    if rr["errors"]:
        print("      errors:", " | ".join(rr["errors"][:2]))


if __name__ == "__main__":
    main()
