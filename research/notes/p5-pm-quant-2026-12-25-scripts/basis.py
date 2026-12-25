"""Settlement-source basis evidence: KXWTI/KXWTIW (ICE Feb-27 settle) settle prints vs the WTI perp ref at the close minute."""
import json, sys
sys.path.insert(0, __file__.rsplit("/",1)[0])
import common as c
sv = json.load(open(c.ROOT + "/data/meta/settle_values.json"))
fr = c.frames()
for ev, v in sorted(sv.items(), key=lambda kv: kv[1]["close"]):
    if v["series"] not in ("KXWTI", "KXWTIW"): continue
    close = v["close"]
    best = None
    for d in fr:
        if d["ts"] <= close + 120:
            best = d
    # frames within 20 min before close
    pr = None
    for d in fr:
        if close - 1500 <= d["ts"] <= close + 300:
            p = d["perps"]["P:KXWTIFUTURE"]
            cs = p["cs"]
            pr = (c.iso(d["ts"]), p.get("ref"), p.get("mark"), p.get("open"), p.get("ref_ts"))
            print(ev, "settle", v["v"], "close", c.iso(close), "frame", pr[0], "ref", round(pr[1]/cs,2), "mark", round(pr[2]/cs,2), "open", pr[3], "diff(settle-ref)", round(v["v"] - pr[1]/cs, 3))
