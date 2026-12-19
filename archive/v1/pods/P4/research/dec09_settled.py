"""Dec 9 settled scorecard for every P4 bot (reads data/ read-only; run after bash scripts/sync_data.sh).
Per fill on a KXHIGH*-26DEC09 market: expected edge = fair_side - px (what the bot believed), realised = payoff - px.
Also Brier of the bot's YES fair vs Brier of the YES price it traded at (px, or 1-px for a NO buy), on the outcome.
Outcome = Kalshi `result` (finalized 13:07-14:07Z Dec 10, checked with get_market) except LAX, which is still
`closed` with an empty result at 14:28Z: LAX uses the market-decided bucket (B76.5, YES 0.99/no ask) and is flagged."""
import json, glob, collections
WIN = {"KXHIGHAUS-26DEC09": "B65.5", "KXHIGHCHI-26DEC09": "B47.5", "KXHIGHDEN-26DEC09": "B47.5",
       "KXHIGHLAX-26DEC09": "B76.5", "KXHIGHMIA-26DEC09": "B85.5", "KXHIGHNY-26DEC09": "B50.5",
       "KXHIGHPHIL-26DEC09": "B52.5"}
PROVISIONAL = {"KXHIGHLAX-26DEC09"}
agg = collections.defaultdict(lambda: collections.defaultdict(float))
for f in sorted(glob.glob("data/fills/*.jsonl")):
    for line in open(f):
        r = json.loads(line)
        if r["pod"] != "P4" or r["side"] != "buy" or "26DEC09" not in r["inst"]:
            continue
        _, tk, side = r["inst"].split(":")
        ev = tk.rsplit("-", 1)[0]
        yes = 1.0 if tk.endswith("-" + WIN[ev]) else 0.0
        q, px, fy = r["qty"], r["px"], r["fair"]
        fair_side = fy if side == "Y" else 1 - fy
        pay = yes if side == "Y" else 1 - yes
        py = px if side == "Y" else 1 - px          # YES price implied by the trade
        city = ev[6:-8]
        for key in (r["bot"], (r["bot"], city + ("*" if ev in PROVISIONAL else ""))):
            a = agg[key]
            a["ct"] += q; a["exp"] += q * (fair_side - px); a["real"] += q * (pay - px) - r.get("fee", 0)
            a["bf"] += q * (fy - yes) ** 2; a["bp"] += q * (py - yes) ** 2; a["n"] += 1
for key in sorted(agg, key=str):
    a = agg[key]
    print(f"{str(key):28s} fills {a['n']:3.0f} ct {a['ct']:5.0f}  exp ${a['exp']:+6.2f} ({100*a['exp']/a['ct']:+5.2f}c/ct)"
          f"  real ${a['real']:+7.2f} ({100*a['real']/a['ct']:+6.2f}c/ct)  Brier fair {a['bf']/a['ct']:.3f} vs px {a['bp']/a['ct']:.3f}")
print("* = LAX, Kalshi result not posted at 14:28Z; scored at the market-decided bucket")
