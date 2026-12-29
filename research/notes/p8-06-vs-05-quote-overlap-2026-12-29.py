#!/usr/bin/env python3
"""P8-06 vs P8-05 quote overlap since P8-06's seat (2026-12-29 01:18Z). Read-only.
Usage: python3 research/notes/p8-06-vs-05-quote-overlap-2026-12-29.py <bare-clone-of-data-branch>
  git clone --bare --depth 60 --single-branch --branch data <origin> ledger.git   (a scratch copy; data/ is not touched)
The data branch has one commit about every 6 minutes (every ~3rd 2-minute tick), each holding data/accounts/*.json as of that tick.
Frames/fills are read from ./data (the synced ledger) through engine.panel."""
import calendar, json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import panel

G = sys.argv[1]
T_SEAT = 1798507101.4576185            # P8-06 'born'
hm = lambda t: time.strftime("%H:%M:%S", time.gmtime(t))
sh = lambda *a: subprocess.run(["git", "--git-dir", G, *a], capture_output=True, text=True).stdout
revs = [l.split() for l in sh("log", "--format=%h %cI").splitlines()][::-1]
snaps = []
for h, _ in revs:
    try:
        hh = json.loads(sh("show", f"{h}:health.json"))
        r = {"rev": h, "ts": hh["ts"], "tick": hh["tick"], "slow": bool(hh.get("slow"))}
        for b in ("P8-05", "P8-06"):
            try: r[b] = json.loads(sh("show", f"{h}:accounts/{b}.json"))
            except Exception: r[b] = None
        snaps.append(r)
    except Exception:
        pass
S = [r for r in snaps if r["ts"] >= T_SEAT and r["P8-06"]]
print(f"commits read {len(snaps)}; commits at/after P8-06 seat {len(S)}  ({hm(S[0]['ts'])}..{hm(S[-1]['ts'])}Z)")

key = lambda o: (o["inst"], o["limit"], o["qty"])
def net_event(pos):
    n = {}
    for tok, p in pos.items():
        parts = tok.split(":")
        if len(parts) >= 3:
            ev = "-".join(parts[1].split("-")[:2]); n[ev] = n.get(ev, 0) + p["q"] * (1 if parts[2] == "Y" else -1)
    return n
oid0 = S[0]["P8-05"]["oid"]
base05 = None
print("\nper commit: n_orders 05/06, identical sets?, oid deltas since 01:18 (05 baseline = oid at first commit), q_ahead, who processes first")
ident = diff = both_orders = only05 = only06 = neither = 0
first = {"P8-05": 0, "P8-06": 0, "tie": 0}
qa = {"P8-05": [], "P8-06": []}
net_max = {"P8-05": 0.0, "P8-06": 0.0}
pos06 = 0
dif_rows = []
for i, r in enumerate(S):
    a, b = r["P8-05"], r["P8-06"]
    k5, k6 = sorted(map(key, a["orders"])), sorted(map(key, b["orders"]))
    if base05 is None: base05 = a["oid"]
    for nm, x in (("P8-05", a), ("P8-06", b)):
        qa[nm] += [o.get("q_ahead", 0.0) for o in x["orders"]]
        for v in net_event(x["pos"]).values(): net_max[nm] = max(net_max[nm], abs(v))
    pos06 += len(b["pos"])
    if k5 or k6:
        if k5 == k6: ident += 1; both_orders += 1
        else:
            diff += 1; dif_rows.append((hm(r["ts"]), len(k5), len(k6), sorted(set(k5) ^ set(k6))))
            if k5 and k6: both_orders += 1
            elif k5: only05 += 1
            else: only06 += 1
    else: neither += 1
    m5 = min([o["ts"] for o in a["orders"]] or [1e18]); m6 = min([o["ts"] for o in b["orders"]] or [1e18])
    if k5 and k6: first["tie" if m5 == m6 else ("P8-05" if m5 < m6 else "P8-06")] += 1
    print(f"{hm(r['ts'])} {'slow' if r['slow'] else 'fast'} n05={len(k5):2d} n06={len(k6):2d} {'SAME' if k5==k6 else 'DIFF'} d_oid05={a['oid']-base05:4d} oid06={b['oid']:4d} minTs05-minTs06={'' if not(k5 and k6) else round(m5-m6,2)}")
print(f"\ncommits with any order resting: {len(S)-neither}/{len(S)}; identical order sets (instrument, limit, qty) in {ident}; differing {diff} "
      f"(only 05 resting {only05}, only 06 resting {only06}); both resting {both_orders}")
print("differences:"); [print("  ", d) for d in dif_rows]
print(f"commits where both rest: oldest-order ts 05<06 {first['P8-05']}, 06<05 {first['P8-06']}, equal (tie, roster order decides: 05 first) {first['tie']}")
print(f"q_ahead>0 orders: 05 {sum(1 for x in qa['P8-05'] if x>0)}/{len(qa['P8-05'])}, 06 {sum(1 for x in qa['P8-06'] if x>0)}/{len(qa['P8-06'])}")
print(f"max |net directional lots in one event| seen in a commit: 05 {net_max['P8-05']}, 06 {net_max['P8-06']}; P8-06 open positions summed over commits {pos06}")
print(f"final oid: 05 {S[-1]['P8-05']['oid']} (delta since first commit {S[-1]['P8-05']['oid']-oid0}), 06 {S[-1]['P8-06']['oid']}; n_fills 05 {S[0]['P8-05']['n_fills']}->{S[-1]['P8-05']['n_fills']}, 06 {S[-1]['P8-06']['n_fills']}")
print("qty values seen:", sorted({o["qty"] for r in S for nm in ("P8-05","P8-06") for o in r[nm]["orders"]}))
# the Brent fill
print("\nBRENT T89 N order at the commit before the fill:")
for r in S:
    if hm(r["ts"]) == "03:09:52":
        for nm in ("P8-05", "P8-06"):
            for o in r[nm]["orders"]:
                if o["inst"].endswith("T89:N"): print(" ", nm, {k: (hm(v) if k in ("ts", "posted_ts") else v) for k, v in o.items() if k in ("id","limit","qty","ts","posted_ts","q_ahead","exp")})
# slow-frame check: do the posted limits equal best bid + 1 tick on the recorded book?
t0 = calendar.timegm((2026, 12, 29, 1, 0, 0))
full = {round(fr["ts"], 1): fr for fr in panel.frames(Path("data"), start=t0, fine=True) if not fr.get("fine")}
print("\nslow-tick check against the recorded full frame of the same tick (limit vs book bid + tick):")
n = ok = 0
for r in S:
    fr = full.get(round(r["ts"], 1))
    if not fr or not r["slow"]: continue
    bk = {m["id"]: m for m in fr["markets"]}
    for nm in ("P8-05", "P8-06"):
        for o in r[nm]["orders"]:
            m = bk.get(o["inst"].rsplit(":", 1)[0]); side = o["inst"][-1]
            if not m: continue
            bid = m["yb"] if side == "Y" else m["nb"]; n += 1
            hit = abs(o["limit"] - (bid + m["tick"])) < 1e-9; ok += hit
    print(" ", hm(r["ts"]), "checked so far", n, "limit == bid+tick", ok)
# fills by anyone on P8-05/06 rung instruments since the seat
insts = {o["inst"] for r in S for nm in ("P8-05", "P8-06") for o in r[nm]["orders"]}
print("\nledger fills since 01:18Z on any instrument either bot rested on, any bot:")
for l in open("data/fills/2026-12-29.jsonl"):
    f = json.loads(l)
    if f["ts"] >= T_SEAT and f["inst"] in insts: print(" ", hm(f["ts"]), f["bot"], f["inst"], f["side"], f["qty"], f["px"], "maker" if f["maker"] else "taker", "oid", f.get("oid"), "posted", hm(f["posted_ts"]) if f.get("posted_ts") else None)
print("fills by P8-05/P8-06 since seat:", sum(1 for l in open('data/fills/2026-12-29.jsonl') if json.loads(l)["bot"] in ("P8-05","P8-06") and json.loads(l)["ts"]>=T_SEAT))
