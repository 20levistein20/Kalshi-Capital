#!/usr/bin/env python3
"""SETTLELAG-006 measurement helper (P8, read-only; no orders, no data/ access).

Two modes:

  plan      python3 evaluate.py plan pregame_2026-12-13_A.json pregame_2026-12-13_B.json
            For every game in the pre-game baseline, prints the decided strike for each outcome
            (win -> k_lo locks YES; loss or tie -> k_hi dies) and the pre-game depth that clears the
            idea's gate, so a post-game reader knows exactly which tickers to read.

  score     python3 evaluate.py score post_*.json
            Applies the idea's pre-declared observation rule (research/ideas/SETTLELAG-006.md,
            "Kill condition") to post-game reads and prints the running tally against the kill rule.

Post-game file schema (one file per reading session, written by whoever takes the reads):
{"reader": "...", "observations": [
  {"team": "SF", "game": "KXNFLGAME-26DEC13LARSF",
   "game_result": "yes|no|tie",            # Kalshi's own result on the team's KXNFLGAME market
   "t_close": "2026-12-14T00:31:10Z",       # that market's close_time
   "strike": "KXNFLWINS-27SF-16", "side": "kill|lock",
   "guards_ok": true,                         # k_lo-1 result yes AND k_hi+1 result no (read, not assumed)
   "strike_close_time": "...|null",           # filled in later, once the batch closes it
   "strike_result": "yes|no|null",            # filled in later (hard-stop check)
   "read1": {"fetched_at": "...", "status": "active", "levels": [[price_paid, size], ...]},
   "read2": {"fetched_at": "...", "status": "active", "levels": [[price_paid, size], ...]}}]}
`levels` are the prices WE would pay: kill side = 1 - YES bid (buy NO), from the YES-bid ladder;
lock side = 1 - NO bid (buy YES), from the NO-bid ladder. Only levels with price_paid <= 0.98 count.
An observation without a read2 (strike already closed, or read missed) is still an observed event
but cannot qualify.
"""
import json
import math
import sys
from datetime import datetime

GATE_PX = 0.98          # pay at most 0.98 (kill: YES bid >= 0.02; lock: YES ask <= 0.98)
GATE_SIZE = 20          # >= 20 contracts at or better than the gate on BOTH reads
MIN_NET = 2.0           # simulated taker net >= $2
FILL_FRAC = 0.5         # paper broker fills 50% of displayed size
CAP = 500.0             # 0.5% per-market worst case on a $100k pod
MIN_GAP_S = 600         # read 1 at T_close + 10 min or later
MIN_READ_SPACING_S = 120


def parse(s):
    if not s:
        return None
    s = s.rstrip("Z")
    if "." in s:
        head, frac = s.split(".", 1)
        s = head + "." + frac[:6]
    return datetime.fromisoformat(s)


def fee(contracts, price):
    """Kalshi taker fee, ceil to the cent, per order (one order per level here: conservative)."""
    return math.ceil(round(0.07 * contracts * price * (1 - price) * 100, 6)) / 100.0


def simulate(levels):
    """Walk levels cheapest first at FILL_FRAC of displayed size, capped at CAP of cost."""
    cost = net = qty = 0.0
    for px, size in sorted((float(p), float(s)) for p, s in levels if float(p) <= GATE_PX):
        take = math.floor(size * FILL_FRAC)
        if take <= 0:
            continue                      # sub-2-lot level: nothing fills, keep walking
        if cost + take * px > CAP:
            take = math.floor((CAP - cost) / px)
            if take <= 0:
                break                     # per-market cap reached
        f = fee(take, px)
        cost += take * px
        qty += take
        net += take * (1 - px) - f
    return qty, cost, net


def depth_ok(read):
    if not read or read.get("status") != "active":
        return False
    return sum(float(s) for p, s in read.get("levels", []) if float(p) <= GATE_PX) >= GATE_SIZE


def plan(paths):
    for path in paths:
        d = json.load(open(path))
        for t in d["teams"]:
            if t.get("k_lo") is None:
                print(f"{t['team']:4} {t['game']}: NO BASELINE")
                continue
            def gate(book, kind):
                if not book:
                    return "book not read"
                lv = book.get("no_bids" if kind == "lock" else "yes_bids") or []
                lv = [(round(1 - float(p), 2), float(s)) for p, s in lv if 1 - float(p) <= GATE_PX + 1e-9]
                q, c, n = simulate(lv)
                return f"{sum(s for _, s in lv):>9.0f} lots <=0.98, sim net ${n:7.2f} on {q:.0f}" if lv else "none"
            print(f"{t['team']:4} {t['W']}-{t['L']:<2} {t['game']}  WIN -> KXNFLWINS-27{t['team']}-{t['k_lo']} lock: "
                  f"{gate(t.get('book_lo'), 'lock')}  |  LOSS/TIE -> -{t['k_hi']} kill: {gate(t.get('book_hi'), 'kill')}")


def score(paths):
    obs = []
    for path in paths:
        obs += json.load(open(path))["observations"]
    n = q = 0
    total = 0.0
    gaps = []
    for o in obs:
        n += 1
        r1, r2 = o.get("read1"), o.get("read2")
        tc = parse(o.get("t_close"))
        why = []
        if not o.get("guards_ok"):
            why.append("guards not proven")
        if r1 and tc and (parse(r1["fetched_at"]) - tc).total_seconds() < MIN_GAP_S:
            why.append("read1 < T_close+10m")
        if r1 and r2 and (parse(r2["fetched_at"]) - parse(r1["fetched_at"])).total_seconds() < MIN_READ_SPACING_S:
            why.append("reads < 2 min apart")
        if not (depth_ok(r1) and depth_ok(r2)):
            why.append("depth gate")
        qty, cost, net = simulate(r2["levels"]) if r2 and r2.get("status") == "active" else (0, 0.0, 0.0)
        total += net
        if net < MIN_NET:
            why.append(f"net ${net:.2f} < $2")
        ok = not why
        q += ok
        if o.get("strike_close_time") and tc:
            gaps.append((parse(o["strike_close_time"]) - tc).total_seconds() / 60)
        if o.get("strike_result") and o["strike_result"] != ("yes" if o["side"] == "lock" else "no"):
            print(f"HARD STOP: {o['strike']} resolved {o['strike_result']} against the {o['side']} inference")
        print(f"{o['strike']:24} {o['side']:4} {'QUALIFIES' if ok else 'no'}  sim net ${net:7.2f}  {'; '.join(why)}")
    print(f"\nevents observed {n} | qualifying windows {q} | summed simulated net ${total:.2f}")
    if gaps:
        gaps.sort()
        print(f"strike close - game close (min): median {gaps[len(gaps)//2]:.0f}, range {gaps[0]:.0f}-{gaps[-1]:.0f}")
    print("kill rule: <20 events by 2027-01-18, or <5 qualifying in first 40, or summed net < $150")


if __name__ == "__main__":
    mode, files = sys.argv[1], sys.argv[2:]
    {"plan": plan, "score": score}[mode](files)
