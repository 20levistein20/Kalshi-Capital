"""Every number in the P1 W50 King letter, recomputed from the synced ledger (read-only).

Usage:  bash scripts/sync_data.sh && python3 pods/P1/audits/king_letter_numbers.py [--week-end 2026-12-14T00:00:00Z]

Reads data/equity/*.csv, data/fills/*.jsonl, data/accounts/*.json and pods/P1/audits/booked_games.csv.
Writes nothing. Run it after the 23:59Z close, paste the numbers into the [refresh] slots of
pods/P1/committee/2026-W50-king-letter-DRAFT.md, then publish research/letters/2026-W50.md.

Definitions (the ones the draft uses):
- pod week P&L / score: fund.perf.period_stats + score on POD:<id> equity rows over the ISO week, capital =
  equity at the week's first row (the allocator uses week_capital; all pods were $100k this week).
- P1-07 settled games: one game = one :N instrument with a settlement row. p_g = qty-weighted mean NO fill price
  (the market's P(dog loses) at our fills). Expected NO wins = sum p_g; z = (W - sum p) / sqrt(sum p(1-p)).
- edge booked at fill = sum(edge x qty) over the buys of settled games; realised = sum(settle pnl) - fees.
- book gap = dog_px_fill - novig_dog over booked_games.csv rows with both numbers (negative = we sold under the book).
"""
import csv
import glob
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from fund.perf import period_stats, score  # noqa: E402  (read-only use of the scoring code)

D = ROOT / "data"
POD = "P1"


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def main():
    t1 = ts(sys.argv[sys.argv.index("--week-end") + 1]) if "--week-end" in sys.argv else ts("2026-12-14T00:00:00Z")
    t0 = ts("2026-12-07T00:00:00Z")
    born = ts("2026-12-06T00:00:00Z")
    rows = defaultdict(list)
    for f in sorted(glob.glob(str(D / "equity" / "*.csv"))):
        for r in csv.reader(open(f)):
            if len(r) >= 4:
                rows[r[1]].append((float(r[0]), float(r[2]), float(r[3])))
    for k in rows:
        rows[k].sort()
    last_ts = max(r[-1][0] for r in rows.values())
    print(f"ledger: last equity row {datetime.fromtimestamp(last_ts, timezone.utc):%Y-%m-%d %H:%M}Z; week [{datetime.fromtimestamp(t0, timezone.utc):%m-%d %H:%M}, {datetime.fromtimestamp(t1, timezone.utc):%m-%d %H:%M})Z")
    if last_ts < t1 - 600:
        print("  ** WEEK NOT CLOSED in the synced ledger: numbers below are provisional **")

    print("\n== pods, ISO week (projected ranking; age factor taken from the pod's first row) ==")
    pods = sorted(k for k in rows if k.startswith("POD:"))
    out = []
    for k in pods:
        rr = rows[k]
        w = [r for r in rr if r[0] < t0] or rr[:1]
        cap = w[-1][1] if w else 100000.0
        ps = period_stats(rr, t0, t1, cap)
        age = (min(t1, last_ts) - rr[0][0]) / 86400.0
        out.append((score(ps["ret"], ps["dd"], age), k, ps, age))
    for s, k, ps, age in sorted(out, key=lambda x: (-x[0], -x[2]["pnl"])):
        print(f"  {k:7s} pnl {ps['pnl']:+9.2f}  dd {ps['dd']:.5f}  score {s:+.4f}  age {age:.1f}d")

    fills = []
    for f in sorted(glob.glob(str(D / "fills" / "*.jsonl"))):
        for line in open(f):
            d = json.loads(line)
            if d.get("pod") == POD:
                fills.append(d)

    print("\n== P1 bots ==")
    for f in sorted(glob.glob(str(D / "accounts" / f"{POD}-*.json"))):
        a = json.load(open(f))
        bid = a["bot"]
        rr = rows.get(bid, [])
        life = (rr[-1][1] - rr[-1][2]) if rr else float("nan")
        wk = period_stats(rr, t0, t1, max(1.0, a.get("alloc") or a.get("start") or 1.0))["pnl"] if rr else float("nan")
        st = a.get("notes") or ""
        print(f"  {bid}  fills {a.get('n_fills', 0):3d}  life {life:+8.2f}  week {wk:+8.2f}  {'pos' if a.get('pos') else 'flat'}  {str(st)[:60]}")

    grave = json.load(open(D / "fund" / "graveyard.json"))
    gb = [b for b in grave.get("bots") or [] if str(b.get("id", "")).startswith(POD + "-")]
    if gb:
        print("  graveyard (code's numbers, used in the letter): " + ", ".join(
            f"{b['id']} {b.get('pnl', 0):+.2f} ({b.get('cause')}, {(b['died'] - b['born']) / 3600:.0f} h)" for b in gb)
            + f"; total {sum(b.get('pnl', 0) for b in gb):+.2f}")

    bot = "P1-07"
    bys = defaultdict(list)
    settle = {}
    fees = 0.0
    nfill = qty = 0
    for d in fills:
        if d["bot"] != bot:
            continue
        if d["side"] == "settle":
            settle[d["inst"]] = d
        else:
            bys[d["inst"]].append(d)
            fees += d.get("fee") or 0.0
            nfill += 1
            qty += d["qty"]
    sp = sv = W = 0.0
    edge_b = real = fee_s = 0.0
    n = 0
    for inst, s in settle.items():
        b = [x for x in bys.get(inst, []) if x["side"] == "buy"]
        q = sum(x["qty"] for x in b)
        if not q:
            continue
        p = sum(x["qty"] * x["px"] for x in b) / q
        n += 1
        sp += p
        sv += p * (1 - p)
        W += 1 if s["px"] >= 0.5 else 0
        edge_b += sum((x.get("edge") or 0.0) * x["qty"] for x in b)
        fee_s += sum(x.get("fee") or 0.0 for x in b)
        real += s.get("pnl") or 0.0
    z = (W - sp) / math.sqrt(sv) if sv else float("nan")
    print(f"\n== {bot} (champion candidate) ==")
    print(f"  fills {nfill}  contracts {qty:.0f}  fees ${fees:.2f}")
    print(f"  settled games {n}: NO wins {W:.0f} vs expected {sp:.2f} at fill  z {z:+.2f}")
    print(f"  edge booked at fill ${edge_b:.2f}  realised ${real - fee_s:.2f} (settle pnl ${real:.2f} - fees ${fee_s:.2f})")
    open_g = [i for i in bys if i not in settle]
    print(f"  open games {len(open_g)}")

    gaps = []
    for r in csv.DictReader(open(ROOT / "pods" / POD / "audits" / "booked_games.csv")):
        try:
            gaps.append(float(r["dog_px_fill"]) - float(r["novig_dog"]))
        except (TypeError, ValueError):
            pass
    if gaps:
        print(f"\n== book gap: {len(gaps)} booked fills, mean {100 * sum(gaps) / len(gaps):+.2f}c, range {100 * min(gaps):+.2f}..{100 * max(gaps):+.2f}c, above book {sum(g > 0 for g in gaps)}")


if __name__ == "__main__":
    main()
