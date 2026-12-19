"""Score P3-04 per hourly close for the pre-registered macro-release test (decisions.jsonl, 2026-12-10 13:50Z).

Read-only. Realised P&L per close straight from the ledger's own cash flows in data/fills: every P3-04 buy
(quote and lock), offer sell and engine settlement row on that close's markets, net of fees:
    cash = sum(sell qty*px) + sum(settle qty*px) - sum(buy qty*px) - sum(fee)
A close counts as FINAL only when every instrument's contracts are fully closed (bought = sold + settled);
otherwise it is listed as open and left out of the tally. This replaces macro_hour_width.py's
"buys held to settlement x settled.json" view, which dropped any market sold out before settlement and any
market missing from settled.json (27 P3-04 markets at 16:00Z on 12-10), and mis-scored the round trips.

Macro closes (pre-registered): a close containing a scheduled 08:30 ET US release or the 14:00 ET FOMC
statement, plus the next close. The 12-09 FOMC block (26DEC0913-0915) generated the hypothesis and is excluded.
Welch test only once >= 4 releases have P3-04 fills; until then this prints the running tally.

Usage: python3 pods/P3/research/macro_release_score.py
"""
import collections, glob, json, math, os, statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
BOT = "P3-04"
# release -> close keys in its macro window (release close + next close)
RELEASES = {
    "CPI 2026-12-10 08:30 ET": ("26DEC1009", "26DEC1010"),
}
EXCLUDED = ("26DEC0913", "26DEC0914", "26DEC0915")  # hypothesis-generating FOMC block


def main():
    cash = collections.defaultdict(float)
    pos = collections.defaultdict(float)  # inst -> open contracts
    nfill = collections.Counter()
    for fn in sorted(glob.glob(os.path.join(ROOT, "data", "fills", "*.jsonl"))):
        for line in open(fn):
            d = json.loads(line)
            if d.get("bot") != BOT:
                continue
            hk = d["inst"].split("-")[1]
            q, px, fee = float(d["qty"]), float(d["px"]), float(d.get("fee") or 0)
            if d["side"] == "buy":
                cash[hk] -= q * px + fee; pos[d["inst"]] += q; nfill[hk] += 1
            elif d["side"] in ("sell", "settle"):
                cash[hk] += q * px - fee; pos[d["inst"]] -= q
    openk = collections.defaultdict(list)
    for inst, q in pos.items():
        if abs(q) > 1e-9:
            openk[inst.split("-")[1]].append(f"{inst[2:]} {q:+g}")
    final = {h: v for h, v in cash.items() if h not in openk}
    print(f"== {BOT} realised P&L per close (ledger cash flows; FINAL = all contracts closed)")
    macro = {c: r for r, v in RELEASES.items() for c in v}
    for h in sorted(cash):
        tag = "OPEN " + "; ".join(openk[h]) if h in openk else "final"
        lab = (" <- " + macro[h]) if h in macro else (" <- excluded (FOMC 12-09)" if h in EXCLUDED else "")
        print(f"  {h} fills {nfill[h]:3d} cash {cash[h]:+8.2f} {tag}{lab}")
    m = [final[h] for h in final if h in macro]
    o = [final[h] for h in final if h not in macro and h not in EXCLUDED]
    nrel = sum(any(nfill[c] for c in v) for v in RELEASES.values())
    print(f"\n== running tally: releases with {BOT} fills {nrel} (Welch test needs >= 4)")
    print(f"  FOMC block 0913-0915 (excluded): {sum(final.get(h, 0) for h in EXCLUDED):+.2f}")
    if m and len(o) > 1:
        vm = statistics.variance(m) / len(m) if len(m) > 1 else float("nan")
        se = math.sqrt(vm + statistics.variance(o) / len(o))
        print(f"  macro closes n {len(m)} sum {sum(m):+.2f} mean {statistics.fmean(m):+.2f} | other final closes "
              f"n {len(o)} sum {sum(o):+.2f} mean {statistics.fmean(o):+.2f} sd {statistics.stdev(o):.2f} | "
              f"diff {statistics.fmean(m) - statistics.fmean(o):+.2f} (Welch SE {se:.2f}; descriptive until 4 releases)")


if __name__ == "__main__":
    main()
