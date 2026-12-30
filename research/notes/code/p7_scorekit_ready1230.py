#!/usr/bin/env python3
"""P7 SCORING KIT: data-readiness table for the three 12-30 events.  READ-ONLY (reads engine.panel frames; no network, no write).

  python3 -I research/notes/code/p7_scorekit_ready1230.py

Per event: how many frames carry a two-sided quote (>=1, >=3, >=5 rungs), the latest frame, near-close (fine) rows, and for every recorded rung the
yes bid / ask / displayed size of the LAST frame holding it, the spread, the `last` trade field, and two flags that decide which market benchmark can be
trusted: WIDE (spread > 0.10: a mid of that book is not a price) and STALE? (|last trade - mid| > 0.25: the trade field predates the quotes).
The scorers print all three benchmarks (last two-sided mid, mid restricted to spread <= 0.10, last-trade field); this table is what to read before
choosing which to quote.  Sizes are contracts as the venue prints them (0.01 = dust).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_scorekit_common as C  # noqa: E402

EVENTS = ["KXEIACRUDEW-26DEC30", "KXSPRLVL-26DEC30", "KXOILRIGS-26"]


def main():
    L = C.Ledger(EVENTS)
    try:
        rules = json.load(open(C.DATA / "meta" / "rules.json"))
    except (OSError, ValueError):
        rules = {}
    print(f"READINESS 12-30   ledger last frame {C.utc(L.last_ts)}  ({len(L.frame_ts)} frames in all)")
    for e in EVENTS:
        rungs = L.rungs(e)
        close = L.close_ts(e)
        listed = [k for k in rules if k.startswith("K:" + e + "-")]
        if not rungs:
            print(f"\n== {e}: no recorded rung")
            continue
        by = defaultdict(int)
        held = set()
        for i in rungs:
            for r in L.rows[i]:
                held.add(r[0])
            for r in L.two_sided(i):
                by[r[0]] += 1
        last_any = max(held)
        nfine = sum(1 for i in rungs for r in L.rows[i] if r[6] == "fine")
        print(f"\n== {e}   close {C.utc(close)}   rungs listed {len(listed)}, recorded {len(rungs)}")
        print(f"   frames holding the event {len(held)}; with >=1 two-sided rung {len(by)}; >=3: {sum(1 for v in by.values() if v >= 3)}; >=5: {sum(1 for v in by.values() if v >= 5)}; "
              f"latest two-sided frame {C.utc(max(by) if by else None)}; latest frame holding a rung {C.utc(last_any)}; near-close (fine) rows {nfine}")
        print("   rung   yes bid  size       yes ask  size       spread  last   flags                 last frame of the rung      (last two-sided frame if older)")
        n2 = 0
        for i in rungs:
            r = L.rows[i][-1]
            two = r[1] is not None and r[2] is not None
            n2 += int(two and r[0] == last_any)
            fl = []
            if two and r[2] - r[1] > 0.10 + 1e-9:
                fl.append("WIDE")
            if two and r[5] is not None and abs(r[5] - (r[1] + r[2]) / 2.0) > 0.25:
                fl.append("STALE?")
            if not two:
                fl.append("ONE-SIDED")
            ts2 = L.two_sided(i)
            older = f"   [{C.utc(ts2[-1][0])}: {ts2[-1][1]} x{ts2[-1][3]} / {ts2[-1][2]} x{ts2[-1][4]}]" if ts2 and ts2[-1][0] != r[0] else ("   [never two-sided]" if not ts2 else "")
            f = lambda x: "-" if x is None else x
            print(f"   {i.rsplit('-', 1)[1]:<6} {f(r[1])!s:<8} {f(r[3])!s:<10} {f(r[2])!s:<8} {f(r[4])!s:<10} {('%.2f' % (r[2] - r[1])) if two else '-':<7} {f(r[5])!s:<6} {','.join(fl):<21} {C.utc(r[0])}{older}")
        print(f"   rungs with a two-sided quote at the latest frame ({C.utc(last_any)}): {n2} of {len(rungs)} recorded ({len(listed)} listed)")


if __name__ == "__main__":
    main()
