#!/usr/bin/env python3
"""P5-02 stop_gap question (2026-12-31): runs scripts/backtest.py ITSELF (backtest.main(), one run, same output, same
research/backtests/<stem>.json side effect) with two read-only hooks and prints, after the backtest's own report:

  1. every SELL the bot's on_tick decided, with the clause that caused it. The strategy's exit rule is
         fair < bid - take_gap          (clause TAKE)
      or fair < avg - stop_gap          (clause STOP)
     and the fill row only says "exit edge gone/stop", so the hook reads the on_tick locals (fair, bid, pos, p) at the
     moment of ctx.sell(). It changes nothing: the order is appended exactly as before. A sell is marked FILLED when the
     replay has a sell fill of that token at that tick. Both clauses can be true at once (BOTH).
  2. for each such sell: what the position was worth if held: the held side's bid at the exit tick, the last bid on
     any recorded frame, the lowest and highest bid after the exit, and the market's result if it has settled
     (panel.outcomes at its default, which leaves the locked months out).
  3. the replay's fills against the live ledger's P5-02 fills (data/fills/*.jsonl) where the windows overlap.

Usage (from the repo root):  python3 research/notes/code/p5_stopgap_blind_2026_12_31.py <backtest.py arguments>
e.g.  python3 research/notes/code/p5_stopgap_blind_2026_12_31.py strategies/p5_path/p5_touch_race.py --mode fine \
          --series KXWTIHIT,KXGOLDHIT,KXSILVERHIT --params '{"stop_gap": 0.25}'
Reads data/ only. Never opens data/meta/panel/history, never passes a hold-out flag.
"""
import glob
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
BOT = "P5-02"

import backtest as bt                      # noqa: E402
from engine import sdk, panel              # noqa: E402

SELLS, FILLS = [], []
_orig_sell, _orig_run = sdk.Context.sell, bt._run


def _hook_sell(self, tok, qty, limit=None, post_only=False, ttl=None, tag="", fair=None):
    fr = sys._getframe(1).f_locals
    if "p" in fr and "bid" in fr and "pos" in fr and fr.get("fair") is not None and tag.startswith("exit edge"):
        p, bid, avg, f = fr["p"], fr["bid"], (fr["pos"].avg or 0.0), fr["fair"]
        a = f < bid - p.take_gap
        b = f < avg - p.stop_gap
        SELLS.append({"ts": self.now, "tok": tok, "qty": qty, "fair": f, "bid": bid, "avg": avg,
                      "take_gap": p.take_gap, "stop_gap": p.stop_gap, "take": a, "stop": b,
                      "clause": "BOTH" if a and b else "TAKE" if a else "STOP" if b else "?"})
    return _orig_sell(self, tok, qty, limit=limit, post_only=post_only, ttl=ttl, tag=tag, fair=fair)


def _wrap_run(*a, **k):
    asked = k.get("keep_fills")
    k["keep_fills"] = True
    out = _orig_run(*a, **k)
    FILLS.extend(out.get("_fills") or [])
    if not asked:
        out.pop("_fills", None)
        out.pop("_open", None)
    return out


def ts(x):
    return time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime(x))


def held_value(data):
    """For each hooked sell: the held side's bids on every recorded frame (full + two-minute) after the exit."""
    want = {s["tok"].rsplit(":", 1)[0]: s for s in SELLS}
    if not want:
        return
    t0 = min(s["ts"] for s in SELLS)
    seen = {m: [] for m in want}
    for fr in panel.frames(ROOT / "data", start=t0 - 1, fine=True):
        for m in fr.get("markets") or []:
            if m.get("id") in want and m.get("yb") is not None:
                seen[m["id"]].append((fr["ts"], m.get("yb"), m.get("nb"), m.get("close")))
    res = panel.outcomes(ROOT / "data")
    print("\nIF HELD (recorded frames to the last one in data/; hold-out excluded):")
    for s in SELLS:
        mid, side = s["tok"].rsplit(":", 1)
        rows = seen.get(mid) or []
        k = 1 if side == "Y" else 2
        bids = [(r[0], r[k]) for r in rows if r[k] is not None]
        after = [b for b in bids if b[0] > s["ts"]]
        print(f"  {ts(s['ts'])} {s['tok']} qty {s['qty']} clause {s['clause']}: fair {s['fair']:.4f} bid {s['bid']} "
              f"avg {s['avg']:.4f} (take_gap {s['take_gap']}, stop_gap {s['stop_gap']})")
        if after:
            lo = min(after, key=lambda x: x[1]); hi = max(after, key=lambda x: x[1])
            print(f"      held-side bid after the exit: first {after[0][1]} ({ts(after[0][0])}), last {after[-1][1]} "
                  f"({ts(after[-1][0])}), low {lo[1]} ({ts(lo[0])}), high {hi[1]} ({ts(hi[0])}); {len(after)} frames")
            print(f"      value of {s['qty']} held at the last bid {round(s['qty'] * after[-1][1], 2)} against "
                  f"{round(s['qty'] * s['bid'], 2)} at the exit bid and cost basis {round(s['qty'] * s['avg'], 2)} (before fees)")
        else:
            print("      no recorded frame of this market after the exit")
        close = rows[-1][3] if rows else None
        r = res.get(mid)
        print(f"      market close {ts(close) if close else '?'}; result: " +
              (f"settled YES payout {r[0]} at {ts(r[1])}" if r else "NOT SETTLED (no result in the ledger yet)"))


def ledger_compare(data):
    led = []
    for p in sorted(glob.glob(str(data / "fills" / "*.jsonl"))):
        for ln in open(p):
            try:
                f = json.loads(ln)
            except ValueError:
                continue
            if f.get("bot") == BOT and f.get("side") in ("buy", "sell"):
                led.append(f)
    rep = [f for f in FILLS if f.get("side") in ("buy", "sell")]
    print("\nREPLAY FILLS vs LIVE LEDGER (%s), this run:" % BOT)
    for f in rep:
        print(f"  replay {ts(f['ts'])} {f['side']:4s} {f['qty']:g} {f['inst']} @ {f['px']} fee {f.get('fee')} tag {f.get('tag')!r}")
    r0 = min((f["ts"] for f in rep), default=None)
    print("  live ledger (all bot P5-02 buys/sells):")
    for f in led:
        print(f"  live   {ts(f['ts'])} {f['side']:4s} {f['qty']:g} {f['inst']} @ {f['px']} fee {f.get('fee')} tag {f.get('tag')!r}"
              + ("" if r0 is None or f["ts"] >= r0 - 1 else "   (before the replay's first fill)"))


def main():
    argv = sys.argv[1:]
    sdk.Context.sell = _hook_sell
    bt._run = _wrap_run
    sys.argv = ["backtest.py"] + argv
    print("$ python3 scripts/backtest.py " + " ".join(argv))
    bt.main()
    if "--json" in argv:
        return
    print("\nEXITS BY CLAUSE (hook on Context.sell; this run):")
    filled = {(f["inst"], round(f["ts"], 3)) for f in FILLS if f.get("side") == "sell"}
    n = {"TAKE": 0, "STOP": 0, "BOTH": 0}
    for s in SELLS:
        ok = (s["tok"], round(s["ts"], 3)) in filled
        s["filled"] = ok
        if ok:
            n[s["clause"]] += 1
        print(f"  {ts(s['ts'])} sell {s['qty']} {s['tok']}: clause {s['clause']}, fair {s['fair']:.4f}, bid {s['bid']}, "
              f"avg {s['avg']:.4f}; fair < bid - {s['take_gap']} is {s['take']}, fair < avg - {s['stop_gap']} is {s['stop']}; "
              f"{'FILLED' if ok else 'not filled in the replay'}")
    print(f"  filled exits: take_gap clause only {n['TAKE']}, stop_gap clause only {n['STOP']}, both true {n['BOTH']}; "
          f"sell orders raised {len(SELLS)}, replay sell fills {len(filled)}")
    held_value(ROOT / "data")
    ledger_compare(ROOT / "data")


if __name__ == "__main__":
    main()
