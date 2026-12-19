"""Where in a market's life does P3-06 actually fill? (read-only) P3, 2026-12-13, PM Ilse Varga.

Question. P3-06 rests NO bids on bracket tails from 4 h to 7 days before close (max_resting 16). On Sunday 12-13
the only listed crypto closes are 12-13 22:00Z and the Friday 12-18 22:00Z ladder, and 9 of its 11 resting orders
sit on 12-18 at tau ~129 h, 5 of them behind 6,000-8,300 contracts at 97c. If fills come almost only in the last
day, those orders are dead capital that occupy resting slots and subject budget.

Method. Every P3-06 buy fill in data/fills: tau = close (from the ticker, EST -> UTC, +5 h in December) - fill ts.
Every resting order in data/accounts/P3-06.json: tau, q_ahead, age. No outcomes used; no future data.
Inputs never written. Usage (from the repo root): python3 pods/P3/research/fill_tau_p306.py
"""
import calendar, glob, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def close_of(inst):
    ev = inst.split("-")[1]                                   # 26DEC0917 or 26DEC11H1600
    m = re.match(r"(\d\d)([A-Z]{3})(\d\d)(?:H(\d\d)(\d\d)|(\d\d))", ev)
    hh, mi = int(m.group(4) or m.group(6)), int(m.group(5) or 0)
    return calendar.timegm((2000 + int(m.group(1)), MON.index(m.group(2)) + 1, int(m.group(3)), hh + 5, mi, 0))


def main():
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "fills", "*.jsonl"))):
        for line in open(f):
            r = json.loads(line)
            if r.get("bot") == "P3-06" and r.get("side") == "buy":
                rows.append(((close_of(r["inst"]) - r["ts"]) / 3600.0, r["qty"], r["inst"]))
    rows.sort()
    print(f"P3-06 buy fills: {len(rows)} events, {sum(q for _, q, _ in rows)} contracts")
    for lo, hi in ((0, 12), (12, 24), (24, 48), (48, 96), (96, 9999)):
        sel = [q for t, q, _ in rows if lo < t <= hi]
        print(f"  tau {lo:>3}-{hi:<4} h: events {len(sel):2d}  qty {sum(sel):4d}")
    print("  max tau at any fill: %.1f h" % max(t for t, _, _ in rows))
    a = json.load(open(os.path.join(ROOT, "data", "accounts", "P3-06.json")))
    now = max(r["ts"] for f in glob.glob(os.path.join(ROOT, "data", "fills", "*.jsonl")) for r in map(json.loads, open(f)))
    ticks = [json.loads(l) for l in open(os.path.join(ROOT, "data", "ticks.jsonl"))]
    now = max(now, float(ticks[-1].get("ts", now)))
    print(f"\nresting orders now ({len(a['orders'])}; max_resting 16):")
    far = 0
    for o in sorted(a["orders"], key=lambda o: o["mm"]["close"]):
        tau = (o["mm"]["close"] - now) / 3600.0
        far += tau > 61
        print(f"  {o['inst']:40s} tau {tau:6.1f} h  q_ahead {o['q_ahead']:7.0f}  limit {o['limit']:.2f}  age {(now - o['ts']) / 3600:4.1f} h")
    print(f"  resting beyond the longest tau ever filled (61 h): {far}")


if __name__ == "__main__":
    main()
