"""Provisional Dec 9 P&L for every P4 bot: holdings in KXHIGH*-26DEC09 valued at the market-decided outcome
(each event's lead bucket traded at 0.99 with no ask at 06:49Z Dec 10; Kalshi's `result` lands ~13Z).
Reads data/ (read-only). Fees: what the ledger booked on the position."""
import json, glob, sys
WIN = {  # event -> winning bucket ticker suffix (YES bid 0.99, no YES ask, 06:49Z Dec 10)
    "KXHIGHAUS-26DEC09": "B65.5", "KXHIGHCHI-26DEC09": "B47.5", "KXHIGHDEN-26DEC09": "B47.5",
    "KXHIGHLAX-26DEC09": "B76.5", "KXHIGHMIA-26DEC09": "B85.5", "KXHIGHNY-26DEC09": "B50.5",
    "KXHIGHPHIL-26DEC09": "B52.5"}
tot = {}
for f in sorted(glob.glob("data/accounts/P4-*.json")):
    a = json.load(open(f)); bot = a["bot"]; rows = []
    for k, p in a["pos"].items():
        _, tk, side = k.split(":")
        ev = tk.rsplit("-", 1)[0]
        if ev not in WIN: continue
        yes_wins = tk.endswith("-" + WIN[ev])
        payoff = 1.0 if (yes_wins == (side == "Y")) else 0.0
        pnl = p["q"] * (payoff - p["avg"]) - p.get("fee", 0.0)
        mark = p["q"] * (p.get("mk", p["avg"]) - p["avg"]) if "mk" in p else None
        rows.append((tk, side, p["q"], round(p["avg"], 4), payoff, round(pnl, 2)))
    if rows:
        s = sum(r[-1] for r in rows); n = sum(r[2] for r in rows)
        tot[bot] = (s, n)
        print(f"== {bot}: {len(rows)} positions, {n:.0f} ct, provisional Dec 9 P&L ${s:+.2f} ({100*s/n:+.2f}c/ct)")
        for r in sorted(rows): print("   ", *r)
print("TOTAL", {b: (round(s, 2), n) for b, (s, n) in tot.items()})
