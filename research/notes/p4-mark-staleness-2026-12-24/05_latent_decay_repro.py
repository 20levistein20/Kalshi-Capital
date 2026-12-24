"""Latent path in engine/broker.py:75 -- `return p.get("mk", p["avg"]) * 0.9` -- when a leg has NO bid AND NO last.
p["mk"] is overwritten with the result by equity() (broker.py:80), and the runner calls equity() >= 4 times per tick
(runner.py:274, 415, 465, 472), so the "-10%" compounds instead of being a one-off haircut.
SYNTHETIC repro on an in-memory copy of P4-06's real 17:47Z >3.36 market with `last` removed. NOT observed in the ledger
(03_fund_scan.txt: 0 positions on this branch). Nothing is written; bytecode writing is disabled.
Run: python3 05_latent_decay_repro.py > 05_latent_decay_repro.txt
"""
import sys, gzip, json, copy
sys.dont_write_bytecode = True
sys.path.insert(0, "/home/claude/kalshi-capital")
from engine.broker import Broker
from engine.model import Market

s = json.load(gzip.open("/home/claude/kalshi-capital/data/snaps/2026-12-24/1747.json.gz", "rt"))
m = copy.deepcopy(next(x for x in s["markets"] if x["id"] == "K:KXAAAGASW-26DEC28-3.3600"))
print("real 17:47Z snapshot row:", {k: m.get(k) for k in ("yb", "ya", "last", "tick")})
tok = m["id"] + ":Y"
def run(label, mk):
    b = Broker({"execution": {}}, 0, 0, {m["id"]: Market(mk)})
    acct = {"cash": 1295.32, "pos": {tok: {"q": 14.0, "avg": 0.19, "mk": 0.018}}, "orders": []}
    print(label)
    for tick in range(1, 7):
        for _ in range(4):                       # >= 4 equity() calls per runner tick
            eq = b.equity(acct)
        print(f"  tick {tick}: mark {acct['pos'][tok]['mk']:.6f}  position value ${14*acct['pos'][tok]['mk']:.4f}")
run("A) as in the ledger (no bid, last=0.02 -> last*0.9 every call, no drift):", m)
m2 = dict(m); m2.pop("last")
run("B) SYNTHETIC: same market with `last` missing (no bid, no last):", m2)
