#!/usr/bin/env python3
"""The live ledger's taker fills, one tick later (read-only; paper).

A paper taker fill takes a quote that was 10 to 100 s old when the bot decided. For each event-contract taker fill in
data/fills this prints what the same order would have cost as a market order at the market's next recorded row (about
120 s later; scripts/backtest.py late_fills): a bot whose booked edge at the fill is gone a tick later was paid by
quotes that did not last. Rows exist from 2026-12-27 (near-close frames) and, far from a close, only when the market
traded again within 200 s.

  python3 scripts/late.py [--bot P3-04] [--days 7] [--data data]
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import backtest as BT  # noqa: E402


def ledger_fills(data, days=None, bot=None, now=None):
    cut = (now or time.time()) - float(days) * 86400.0 if days else None
    out = []
    for p in sorted((pathlib.Path(data) / "fills").glob("*.jsonl")):
        for line in p.read_text().splitlines():
            try:
                f = json.loads(line)
            except ValueError:
                continue
            if isinstance(f, dict) and f.get("ts") is not None and (cut is None or f["ts"] >= cut) and (not bot or f.get("bot") == bot):
                out.append(f)
    return out


def lines(data, days=None, bot=None, now=None):
    by_bot = {}
    for f in ledger_fills(data, days, bot, now):
        by_bot.setdefault(f.get("bot") or "?", []).append(f)
    out = []
    for b in sorted(by_bot):
        la = BT.late_fills(data, by_bot[b])
        if not la["fills"]:
            continue
        edge = sum((f.get("edge") or 0.0) * f["qty"] for f in by_bot[b]
                   if not f.get("maker") and f.get("side") in ("buy", "sell") and str(f.get("inst", "")).count(":") >= 2)
        head = f"{b}: {la['fills']} taker fills, {la['seen']} with a row of the market within {BT.LATE_MAX_S:.0f} s after"
        if not la["seen"]:
            out.append(head + " (nothing to say)")
            continue
        out.append(head + f" (median {la['wait_med']} s): {la['same']} at the same price, {la['better']} cheaper, {la['worse']} dearer, "
                   f"{la['gone'] + la['gone_kept']} with no quote left"
                   + (f"; {la['slip_c']:+.2f}c a contract over {la['contracts']:g} contracts = {la['slip_usd']:+.2f} dollars dearer"
                      if la.get("slip_c") is not None else "")
                   + f"; booked edge at the fill of all its taker fills {edge:+.2f} dollars")
        for ts, inst, side, qty, px, px2, wait in la["rows"]:
            out.append(f"    {time.strftime('%m-%d %H:%M:%S', time.gmtime(ts))}Z {side} {qty:g} {inst} at {px:g} -> "
                       + (f"{px2:g}" if px2 is not None else "no quote") + f" {wait} s later")
    return out or ["no event-contract taker fill in the window"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bot")
    ap.add_argument("--days", type=float)
    ap.add_argument("--data", default=str(pathlib.Path(__file__).resolve().parents[1] / "data"))
    a = ap.parse_args()
    print("\n".join(lines(a.data, a.days, a.bot)))


if __name__ == "__main__":
    main()
