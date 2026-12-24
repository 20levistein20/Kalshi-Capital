"""Fund-wide size of the no-bid fallback: replay every bot's event-contract positions from data/fills at every persisted
snapshot tick (position x [engine mark - strict best-bid mark with no bid = 0]); also validate the replay against the
ledger equity for bots without perps. Positions are rebuilt from fills only; nothing under data/ is modified.
Run: python3 03_fund_scan.py > 03_fund_scan.txt
"""
import json, statistics
from collections import defaultdict
from mark_lib import *

snaps = load_snaps(); fills = load_fills(); eq = load_equity()
snap_by_int = {int(ts): i for i, (ts, _) in enumerate(snaps)}
state = json.load(open(D + "/fund/state.json"))
perp_bots = {f["bot"] for f in fills if f.get("perp")}
cap = {pid: p["flows"] for pid, p in state["pods"].items()}

rows_out = []     # (bot, T, tok, q, avg, mk, src, bid, last, strict, premium$)
val = {}          # bot -> [n, n_match]
for bot, rows in sorted(eq.items()):
    if bot.startswith("POD:") or bot == "FUND":
        continue
    bf = [f for f in fills if f["bot"] == bot]
    if not bf:
        continue
    rp = Replay(bot, fills, rows[0][1]); flow0 = rows[0][2]
    for (T, e, flows, npos) in rows:
        rp.advance(T)
        idx = snap_by_int.get(int(T))
        if idx is None or not rp.pos:
            continue
        mk_by = snaps[idx][1]
        tot = rp.cash + (flows - flow0)
        for t, p in rp.pos.items():
            m = mk_by.get(t[:-2]); sd = t[-1]
            mk, src = engine_mark(m, sd, p["mk"], p["avg"]); p["mk"] = mk
            tot += p["q"] * mk
            sm = strict_mark(m, sd)
            # market absent from the snapshot = closed/unresolved (runner._compact drops stale markets): the engine's true mark is
            # not observable here (see 04_closed_gap.py), so it contributes 0 to the premium instead of a made-up carry value
            prem = 0.0 if src.startswith("carry") else p["q"] * (mk - sm)
            rows_out.append((bot, T, t, p["q"], p["avg"], mk, src, side_bid(m, sd) if m else None, (m or {}).get("last"), sm, prem))
        if bot not in perp_bots:
            v = val.setdefault(bot, [0, 0]); v[0] += 1; v[1] += abs(round(tot, 2) - e) <= 0.011

print("Replay validation (bots with no perp fills): ticks where rebuilt equity == ledger equity +-0.011")
for b, (n, k) in val.items():
    print(f"  {b}: {k}/{n}")
print(f"bots with perp fills (event-contract leg only used for the premium): {sorted(perp_bots)}")
print(f"\nposition-tick observations: {len(rows_out)}; with no bid (mark = last*0.9 or carried): {sum(1 for r in rows_out if r[6] != 'bid')}; "
      f"source counts: { {s: sum(1 for r in rows_out if r[6]==s) for s in set(r[6] for r in rows_out)} }")

# per bot-tick premium
agg = defaultdict(float)
for r in rows_out:
    agg[(r[0], r[1])] += r[10]
by_bot = defaultdict(list)
for (b, T), v in agg.items():
    by_bot[b].append((v, T))
print("\nPer bot: engine equity minus strict-bid(no bid=0) equity, over all persisted snapshot ticks with a position")
print(f"{'bot':7}{'ticks':>6}{'ticks>0':>8}{'max $':>10}{'at':>14}{'mean $':>9}{'pod cap $':>11}{'max/pod cap':>13}")
for b, xs in sorted(by_bot.items(), key=lambda kv: -max(x[0] for x in kv[1])):
    mx = max(xs)
    print(f"{b:7}{len(xs):6}{sum(1 for x in xs if x[0]>1e-9):8}{mx[0]:10.4f}{utc(mx[1]):>14}{statistics.mean(x[0] for x in xs):9.4f}{cap[b[:2]]:11,.0f}{mx[0]/cap[b[:2]]:13.2e}")

print("\nLargest single-position differences (engine mark - strict, $ = qty x diff):")
top = sorted([r for r in rows_out if r[10] > 1e-9], key=lambda r: -r[10])[:10]
for r in top:
    print(f"  {r[0]} {utc(r[1])} {r[2][:48]:48} q={r[3]:g} avg={r[4]:.3f} mark={r[5]:.4f} ({r[6]}) bid={r[7]} last={r[8]} -> +${r[10]:.4f}")
print("\nPositions absent from the snapshot (closed, unresolved; mark not observable here, excluded above):",
      sum(1 for r in rows_out if r[6].startswith("carry")), "-> only P7-01 12-24 18:48Z (4 copper legs); see 04_closed_gap.txt")
print("Positions whose mark came from the 'prevmk*0.9' branch (no bid AND no last: compounding decay):",
      sum(1 for r in rows_out if r[6] == "prevmk*0.9"))
# bid exists but is far below last (a 'bid' mark can already be well under last): not a bias source, shown for scale
gap = [(r[8] - r[5], r) for r in rows_out if r[6] == "bid" and r[8] is not None and r[2].endswith(":Y")]
print("largest (last - bid) on held YES legs with a bid (mark is conservative vs last, not an inflation):",
      max(((g, r[0], r[2][:40], utc(r[1])) for g, r in gap), default=None))

# ---- scale: the weekly ranking is decided by dollar gaps of this size
W = json.load(open(D + "/fund/weekly/2026-W51.json"))
print("\nW51 ranking as closed (pnl $ per desk, capital ~$100k):", [(p, round(v["pnl"], 2)) for p, v in W["ranking"]])
pnls = [v["pnl"] for _, v in W["ranking"]]
print(f"  1st-2nd gap ${pnls[0]-pnls[1]:.2f}; 2nd-3rd ${pnls[1]-pnls[2]:.2f}; 3rd-4th ${pnls[2]-pnls[3]:.2f}; sorted pnl range ${max(pnls)-min(pnls):.2f}")
wk_start = W["closed"]
pod_rows = {p: [r for r in eq["POD:" + p] if r[0] >= wk_start] for p in state["pods"]}
print("W52-to-date pod P&L so far ($ = change in (equity - flows) since the first row after the W51 close; includes mark noise):",
      sorted(((p, round((r[-1][1] - r[-1][2]) - (r[0][1] - r[0][2]), 2)) for p, r in pod_rows.items() if r), key=lambda x: -x[1]))
