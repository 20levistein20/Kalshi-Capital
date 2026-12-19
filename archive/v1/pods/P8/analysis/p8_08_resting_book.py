#!/usr/bin/env python3
"""P8-08 resting book vs the newest summary snap: price, touch on that side, ticks below touch, mid.
Read-only (data/ via sync_data.sh). Usage: python3 pods/P8/analysis/p8_08_resting_book.py"""
import glob, gzip, json, os
acct = json.load(open("data/accounts/P8-08.json"))
day = sorted(glob.glob("data/snaps/*/"))[-1]
f = sorted(glob.glob(day + "*.json.gz"))[-1]
snap = json.load(gzip.open(f))
mk = {m["id"]: m for m in snap["markets"]}
print(f"snap {f}  orders {len(acct['orders'])}")
print(f"{'order':44} {'px':>5} {'qty':>4} {'touch':>6} {'ticks<':>6} {'mid':>6}  close")
risk = 0.0
for o in acct["orders"]:
    mid_id, side = o["inst"].rsplit(":", 1)
    m = mk.get(mid_id)
    touch = mid = None
    if m:
        touch = m.get("yb") if side == "Y" else m.get("nb")
        if m.get("yb") is not None and m.get("ya") is not None:
            ym = (m["yb"] + m["ya"]) / 2
            mid = ym if side == "Y" else 1 - ym
    ticks = round((touch - o["limit"]) / 0.01) if touch is not None else None
    risk += o["qty"] * o["limit"]
    print(f"{o['inst'][2:46]:44} {o['limit']:5.2f} {o['qty']:4} {touch if touch is not None else '-':>6} "
          f"{ticks if ticks is not None else '-':>6} {round(mid,3) if mid is not None else '-':>6}  "
          f"{os.popen('date -u -d @%d +%%m-%%dT%%H:%%MZ' % o['mm']['close']).read().strip()}")
hi = [o for o in acct["orders"] if o["limit"] >= 0.85]
print(f"bids >= 0.85: {len(hi)}/{len(acct['orders'])}; naked worst case if all fill unhedged: ${risk:.2f}; "
      f"max locked gain per contract ~ 1 - px - hedge - fees (min_net 0.01)")
