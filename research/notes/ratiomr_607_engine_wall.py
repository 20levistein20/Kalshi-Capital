"""RATIOMR-607 step 1: what the paper broker really charges a perp round trip (read-only; imports engine code, edits nothing).
Drives engine.broker.Broker.execute with synthetic quotes shaped like the live Pt book and prints: taker fee per fill, whether a
post_only order is accepted, whether a limit inside the spread rests, what a flip costs, and the config / engine fee constants.
Run from repo root:  python3 -I research/notes/ratiomr_607_engine_wall.py"""
import json, os, sys, copy
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
from engine import perps as P
from engine.broker import Broker
from engine.model import new_account

cfg = json.load(open(os.path.join(ROOT, "config/fund.json")))
NOW = 1798000000.0
print("config perps.fees:", cfg["perps"]["fees"], "| execution.fill_fraction", cfg["execution"]["fill_fraction"])
print("engine.perps.fee(taker) on $10,000 notional = $%.4f ; fee(maker=True) = $%.4f" % (P.fee(cfg, 10000), P.fee(cfg, 10000, maker=True)))

def quote(t, mid, spr_bps, size=1e6):
    h = mid * spr_bps / 1e4 / 2
    return {"id": "P:" + t, "ticker": t, "bid": round(mid - h, 6), "ask": round(mid + h, 6), "bs": size, "as": size, "last": mid,
            "ref": mid, "mark": mid, "cs": 1.0, "minq": 0.01, "open": 1, "grp": "PRECIOUS", "title": t}
def br(q):
    return Broker(cfg, NOW, 1, {}, {}, None, perps={x["id"]: x for x in q})

# 1. taker round trip at a flat mid, spread 3 bps (platinum's median open-book spread)
for spr in (3.0, 0.8, 7.5):
    q = quote("KXPLATINUMPERP", 1.40, spr)
    a = new_account("B1", "P6", 100000.0, NOW)
    qty = 5000.0
    f1 = br([q]).execute(a, {"inst": q["id"], "side": "buy", "qty": qty, "fair": 1.40})
    f2 = br([q]).execute(a, {"inst": q["id"], "side": "sell", "qty": qty, "fair": 1.40})
    n1 = f1[0]["qty"] * f1[0]["px"]
    loss = 100000.0 - a["cash"]
    print("taker round trip, spread %.1f bps: fills %d+%d, fee/fill $%.4f = %.2f bps of notional ($%.2f), cash lost $%.4f = %.2f bps (fees %.2f + spread %.2f)" % (
        spr, len(f1), len(f2), f1[0]["fee"], f1[0]["fee"] / n1 * 1e4, n1, loss, loss / n1 * 1e4, 2 * 12.0, loss / n1 * 1e4 - 24.0))
    print("   fill flags maker=%s,%s ; buy at ask %.6f sell at bid %.6f" % (f1[0]["maker"], f2[0]["maker"], f1[0]["px"], f2[0]["px"]))

# 2. post-only on a perp
q = quote("KXPLATINUMPERP", 1.40, 3.0)
a = new_account("B1", "P6", 100000.0, NOW)
b = br([q])
r = b.execute(a, {"inst": q["id"], "side": "buy", "qty": 100, "limit": q["bid"], "post_only": True, "fair": 1.40})
print("post_only buy at the bid ->", r, "| last_reject:", a.get("last_reject"), "| perp book:", a.get("perp"))

# 3. a limit INSIDE the spread (between bid and ask): does it rest or fill?
mid = (q["bid"] + q["ask"]) / 2
a = new_account("B1", "P6", 100000.0, NOW)
r = br([q]).execute(a, {"inst": q["id"], "side": "buy", "qty": 100, "limit": mid, "fair": 1.40})
print("non-post-only buy with limit at the mid (inside spread) -> fills:", r, "| last_reject:", a.get("last_reject"), "| resting:", a.get("orders"))
a = new_account("B1", "P6", 100000.0, NOW)
r = br([q]).execute(a, {"inst": q["id"], "side": "buy", "qty": 100, "limit": q["ask"], "fair": 1.40})
print("buy with limit AT the ask -> fills", len(r), "at", r[0]["px"] if r else None, "maker", r[0]["maker"] if r else None)

# 4. a flip (short 100 -> long 100 in one order) vs close + open: fee
a1 = new_account("B1", "P6", 100000.0, NOW); a2 = copy.deepcopy(a1)
bb = br([q])
bb.execute(a1, {"inst": q["id"], "side": "sell", "qty": 100, "fair": 1.4})
c0 = a1["cash"]
f = bb.execute(a1, {"inst": q["id"], "side": "buy", "qty": 200, "fair": 1.4})
print("flip order buy 200 against short 100: fills %d, total fee $%.4f on notional $%.2f = %.2f bps (same as close+open: fee is on the whole filled notional)" % (
    len(f), sum(x["fee"] for x in f), sum(x["qty"] * x["px"] for x in f), sum(x["fee"] for x in f) / sum(x["qty"] * x["px"] for x in f) * 1e4))

# 5. fill_fraction: a big order against a thin level
qt = quote("KXALUMINUMPERP", 2.62, 7.5, size=1.9)
a = new_account("B1", "P7", 100000.0, NOW)
r = br([qt]).execute(a, {"inst": qt["id"], "side": "buy", "qty": 1000, "fair": 2.62})
print("Al-like book bid/ask size 1.9: asked 1000 contracts, filled", sum(x["qty"] for x in r), "(fill_fraction 0.5 of displayed)")
