"""BASISMR-304 step 2: does a re-implementation of the engine's funding on the recorded tape reproduce what the ledger actually charged?
Read-only (python3 -I from anywhere). Imports engine/perps.py's OWN funding_instants / funding_rate (reads code, writes nothing).
Inputs: research/notes/basismr304_tape_merged.json.gz (tick-spaced rows [ts,bid,ask,last,ref], built by basismr304_merge_tape.py),
        data/fills/*.jsonl (perp fills), data/accounts/<bot>.json ('funding' = dollars charged, positive = the bot paid).
Method: position q(t) from the bot's perp fills (fills stamped at tick start, funding applied earlier in the same tick: use fills with ts < tick ts);
 for each engine instant I (05:00, 13:00, 21:00Z in EST) the charge is q * px * rate at the first tick with ts >= I (apply_funding(prev_ts, now) uses the
 quote of the tick `now` that closes the interval); px = ref here (the engine uses the settlement mark when present; mark-ref is a few bps so the dollar effect is <0.1%)."""
import sys, os, json, gzip, glob, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
import engine.perps as P
T = json.load(gzip.open(os.path.join(ROOT, "research/notes/basismr304_tape_merged.json.gz")))
PC = json.load(open(os.path.join(ROOT, "config/fund.json")))["perps"]
iso = lambda t: dt.datetime.fromtimestamp(t, dt.UTC).strftime("%m-%d %H:%M:%S")
fills = {}
for f in sorted(glob.glob(os.path.join(ROOT, "data/fills/*.jsonl"))):
    for l in open(f):
        r = json.loads(l)
        if r.get("perp"):
            fills.setdefault((r["bot"], r["inst"][2:]), []).append(r)
t0 = min(T[k][0][0] for k in T); t1 = max(T[k][-1][0] for k in T)
inst = P.funding_instants(t0 - 1, t1, PC)
print("tape", iso(t0), "->", iso(t1), "engine instants inside:", [iso(i)[:11] for i in inst])
print("engine rule params (config): deadband", PC["funding_deadband"], "cap_frac", PC["funding_cap_frac"], "hours_et", PC["funding_hours_et"])
tot_sim = tot_led = 0.0
for (bot, tk), fl in sorted(fills.items()):
    acct = json.load(open(os.path.join(ROOT, f"data/accounts/{bot}.json")))
    led = float(acct.get("funding") or 0.0)
    rows = T[tk]
    paid = 0.0; lines = []
    for I in inst:
        j = next((i for i, r in enumerate(rows) if r[0] >= I), None)
        if j is None or rows[j][0] - I > 600:
            continue
        ts, bid, ask, last, ref = rows[j]
        q = sum((1 if r["side"] == "buy" else -1) * r["qty"] for r in fl if r["ts"] < ts)
        if abs(q) < 1e-9:
            continue
        rate = P.funding_rate({"bid": bid, "ask": ask, "ref": ref}, PC)
        amt = q * ref * rate
        paid += amt; lines.append((iso(I)[:11], round(q, 2), round(rate * 1e4, 2), round(amt, 4)))
    print(f"\n{bot} {tk}: ledger funding charged ${led:.4f} | re-simulated ${paid:.4f} | diff ${paid-led:+.4f}")
    for l in lines:
        print("   instant", l[0], "q", l[1], "rate bps", l[2], "-> $", l[3])
    tot_sim += paid; tot_led += led
print(f"\nTOTAL perp-position funding in the three bots with fills: ledger ${tot_led:.4f}  re-simulated ${tot_sim:.4f}")
allacc = sum(float(json.load(open(a)).get("funding") or 0.0) for a in glob.glob(os.path.join(ROOT, "data/accounts/*.json")))
print(f"fund-wide funding charged on every account file: ${allacc:.4f} (positive = paid by the bots)")
