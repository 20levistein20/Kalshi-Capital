"""Trader request 4: idle-retire rule, docs vs code. Prints the exact lines (file:line) plus a ledger check that a
settlement restarts the idle clock (broker.settle sets acct['last_fill']).
Run: python3 07_idle_rule.py > 07_idle_rule.txt
"""
import json
from mark_lib import *
R = ROOT
def show(path, a, b=None):
    lines = open(f"{R}/{path}").read().split("\n")
    for i in range(a, (b or a) + 1):
        print(f"{path}:{i}: {lines[i-1].strip()}")
show("fund/referee.py", 7)
show("fund/referee.py", 33, 36)
show("fund/referee.py", 46, 48)
show("engine/sitegen.py", 54)
show("RISK.md", 23); show("RISK.md", 66)
show("fund/risk.py", 29)
show("engine/broker.py", 497)
print()
print("Ledger check, settlement restarts last_fill (P7-01 settled 4 copper legs at 12-24 19:12Z):")
fl = [f for f in load_fills() if f["bot"] == "P7-01" and f["side"] == "settle"]
a = json.load(open(f"{D}/accounts/P7-01.json"))
print(f"  last settle fill ts {fl[-1]['ts']:.1f} ({utc(fl[-1]['ts'])}); account last_fill {a['last_fill']:.1f} ({utc(a['last_fill'])}); equal: {abs(a['last_fill']-fl[-1]['ts'])<1e-6}")
for b in ("P4-05", "P4-06"):
    a = json.load(open(f"{D}/accounts/{b}.json"))
    print(f"  {b}: last_fill {utc(a['last_fill'])}, open positions {len(a['pos'])}, resting orders {len(a['orders'])}, born {utc(a['born'])}")
print("  => with positions held neither bot can match fund/referee.py:47; once flat, the 5-day clock runs from the LAST fill or SETTLEMENT (12-28 print), not from the 12-24 13:11Z fill.")
