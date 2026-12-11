#!/usr/bin/env python3
"""P2 gate-count audit (LESSONS 12-11 P4-04 rule): is each live P2 maker PATIENT, BLIND or BROKEN?

Every live P2 bot ctx.log()s only when it emits orders (p2_mention_noskew.py:160, p2_tsa_ladder.py:214,
p2_wx_ladder.py:248, p2_wx_shoulder_no.py:179), and the engine keeps only the last tick's logs
(engine/runner.py:397 a["notes"] = ctx._logs). So a zero-quote tick leaves no trace. This script replays every
recorded ok snapshot under data/snaps/ through each bot's OWN on_tick (roster params applied), read-only:
orders are captured by engine.sdk.Context, never executed. Harness pattern from
pods/P6/research/p6_gate_count_audit.py (build_view, nbs/nas restore, stub account, mem carried).

Counted per snap: universe = markets of the bot's series present (ctx.series), events, and the bot's
quotes (orders emitted). Not modelled: snaps carry no `ext` (NWS forecasts) and no `trades` (tape), so the
two weather bots' forecast gates see None here (they cannot quote in replay; universe counts are still
real) and P2-03's flow guard never pulls; 2-min fast ticks between 30-min snaps; positions/resting orders.

    python3 pods/P2/research/p2_gate_count_audit.py
"""
from __future__ import annotations

import datetime as dt
import glob
import gzip
import importlib
import json
import os
import statistics as st
import sys
from collections import Counter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)

from engine.model import new_account  # noqa: E402
from engine.runner import build_view  # noqa: E402
from engine.sdk import Context, History  # noqa: E402

LIMITS = {"market_loss": 500.0, "subject_loss": 750.0, "blocked": None}
BOTS = ["P2-03", "P2-04", "P2-05", "P2-06"]


def hm(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


def load_snaps():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        with gzip.open(f, "rt") as fh:
            d = json.load(fh)
        if d.get("ok", True):
            out.append(d)
    return sorted(out, key=lambda d: d["ts"])


def restore_sizes(snap):
    ms = []
    for d in snap.get("markets") or []:
        d = dict(d)
        d.setdefault("nbs", d.get("yas", 0.0) if d.get("nb") is not None else 0.0)
        d.setdefault("nas", d.get("ybs", 0.0) if d.get("na") is not None else 0.0)
        ms.append(d)
    return {"ts": snap["ts"], "ok": True, "markets": ms}


def main():
    cfg = json.load(open(os.path.join(ROOT, "config", "fund.json")))
    roster = json.load(open(os.path.join(ROOT, "fund", "roster.json")))
    roster = roster if isinstance(roster, list) else roster.get("bots", list(roster.values()))
    rb = {b["id"]: b for b in roster}
    snaps = load_snaps()
    print(f"snaps: {len(snaps)} ({hm(snaps[0]['ts'])} .. {hm(snaps[-1]['ts'])})\n")
    views = [(float(s["ts"]), build_view(restore_sizes(s), {})) for s in snaps]
    print("| bot | universe mkts med/min/max | events med | snaps with 0 universe | snaps quoting | quotes | "
          "distinct mkts quoted | errors |")
    print("|---|---|---|---|---|---|---|---|")
    detail = {}
    for bid in BOTS:
        b = rb[bid]
        mod = importlib.import_module(b["module"])
        cls = [v for v in vars(mod).values() if isinstance(v, type) and v.__module__ == mod.__name__
               and hasattr(v, "on_tick")][0]
        bot = cls(b.get("params"))
        cash = float(b["alloc"]) / 2  # rookie half
        acct = new_account(bid, "P2", cash, views[0][0])
        rows, errs, quoted, logs = [], [], Counter(), []
        for now, view in views:
            ctx = Context(now=now, tick=0, bot=bid, pod="P2", cfg=cfg, acct=acct, equity=cash, view=view,
                          history=History([]), limits=dict(LIMITS))
            uni = ctx.series(*bot.p.series) if hasattr(bot, "p") else []
            try:
                bot.on_tick(ctx)
            except Exception as e:
                errs.append((hm(now), repr(e)[:120]))
            for o in ctx.orders:
                quoted[o["inst"][2:].rsplit(":", 1)[0] if ":" in o["inst"][2:] else o["inst"][2:]] += 1
            logs += [(hm(now), s) for s in ctx._logs]
            acct["watch"] = ctx._watch
            rows.append((now, len(uni), len({m.event for m in uni}), len(ctx.orders)))
        u = [r[1] for r in rows]
        e = [r[2] for r in rows]
        print(f"| {bid} | {st.median(u):.0f}/{min(u)}/{max(u)} | {st.median(e):.0f} | {sum(x == 0 for x in u)} | "
              f"{sum(r[3] > 0 for r in rows)}/{len(rows)} | {sum(r[3] for r in rows)} | {len(quoted)} | {len(errs)} |")
        detail[bid] = (rows, errs, quoted, logs)
    for bid, (rows, errs, quoted, logs) in detail.items():
        print(f"\n{bid}:")
        zero = [hm(r[0]) for r in rows if r[1] == 0]
        print(f"  zero-universe snaps ({len(zero)}): {zero[:12]}{' ...' if len(zero) > 12 else ''}")
        q = [r for r in rows if r[3] > 0]
        if q:
            print(f"  first/last quoting snap: {hm(q[0][0])} / {hm(q[-1][0])}")
        # longest run of non-quoting snaps while universe > 0
        best, cur, start = (0, None, None), 0, None
        for r in rows:
            if r[3] == 0 and r[1] > 0:
                cur += 1
                start = start or r[0]
                if cur > best[0]:
                    best = (cur, start, r[0])
            else:
                cur, start = 0, None
        if best[0]:
            print(f"  longest silent run with universe>0: {best[0]} snaps, {hm(best[1])} .. {hm(best[2])}")
        print(f"  top quoted: {quoted.most_common(6)}")
        if errs:
            print(f"  ERRORS ({len(errs)}): {errs[:4]}")
        print(f"  last logs: {logs[-3:]}")


if __name__ == "__main__":
    main()
