"""Did the terminal ladder move while the path market moved? Per frame (12-24 03:30-13:30Z by default): number of terminal rungs
(KXDIESELMON / KXDIESELYE, Dec-31 close) whose two-sided quote changed since the previous frame, vs the path market's own quote.
python3 ladder_motion.py [HH:MM_from HH:MM_to] [day]"""
import sys, datetime
sys.path.insert(0, "/home/claude/kalshi-capital"); sys.path.insert(0, "/home/claude/kalshi-capital/scripts")
import backtest as bt
UT = lambda t: datetime.datetime.fromtimestamp(t, datetime.UTC)
lo, hi, day = (sys.argv[1], sys.argv[2], sys.argv[3]) if len(sys.argv) > 3 else ("03:30", "13:30", "12-24")
prev = None; prevp = None
for s in bt.ledger_snaps("/home/claude/kalshi-capital/data", 30):
    u = UT(s["ts"]); lab = u.strftime("%m-%d %H:%M")
    ms = s["markets"]
    term = {m["id"]: (m.get("yb"), m.get("ya")) for m in ms if m.get("series") in ("KXDIESELMON", "KXDIESELYE") and "26DEC31" in m["id"]}
    path = [(m.get("yb"), m.get("ya")) for m in ms if m["id"].endswith("KXDIESELMINY-26DEC31-T4.90")]
    lvl = {m["id"]: (m.get("yb"), m.get("ya")) for m in ms if m.get("series") == "KXDIESELD"}
    if prev is not None and day + " " + lo <= lab <= day + " " + hi:
        ch = sum(1 for k, v in term.items() if prev.get(k) != v) + sum(1 for k in prev if k not in term)
        print(lab, "terminal rungs", len(term), "changed vs prev frame:", ch, "| path T4.90 quote", path[0] if path else None, "(prev %s)" % str(prevp[0] if prevp else None), "| next-day ladder rungs listed:", len(lvl))
    prev, prevp = term, path
