#!/usr/bin/env python3
"""P8 research (2027-01-01): forward score of the rule 'basis = last fresh print minus ref' against 'ref alone'.
Run from the repo root, after:  python3 -I research/notes/p8-print-vs-ref-2026-12-25-A.py > research/notes/p8-print-vs-ref-2027-01-01.out.txt
Then:  python3 -I research/notes/p8-print-basis-rule-2027-01-01.py
Reads only that .out.txt (section 4). Read-only, deterministic. Pairs are consecutive closes whose perp quote was frozen < 600 s."""
import re
L = open("research/notes/p8-print-vs-ref-2027-01-01.out.txt").read().split("\n")
i0 = next(i for i, l in enumerate(L) if l.startswith("4. PER-OBSERVATION"))
i1 = next(i for i, l in enumerate(L) if l.startswith("5. STATISTICS"))
obs, cur = [], None
for l in L[i0:i1]:
    m = re.match(r"^(\w+)\s+K:(\S+) .*close=(\S+ \S+) print=([\d.]+)", l)
    if m:
        cur = dict(und=m.group(1), close=m.group(3), pr=float(m.group(4))); obs.append(cur); continue
    if cur is None: continue
    m = re.search(r"quote unchanged for (\d+)s", l)
    if m: cur["frozen"] = int(m.group(1))
    m = re.search(r"ref=([\d.]+) mid=([\d.]+) last=([\d.]+)", l)
    if m: cur["ref"] = float(m.group(1))
by = {}
for o in obs:
    if "ref" in o: by.setdefault(o["und"], []).append(o)
for u, v in by.items():
    v.sort(key=lambda o: o["close"]); prev = None; e0 = []; e1 = []
    print(u)
    for o in v:
        d = o["pr"] - o["ref"]; fz = o.get("frozen", 0); s = f"  {o['close'][:16]} print {o['pr']:.4f} ref {o['ref']:.4f} d={d:+.4f} frozen={fz}s"
        if prev and fz < 600 and prev[1] < 600:
            e0.append(d); e1.append(d - prev[0]); s += f" rule-err={d-prev[0]:+.4f}"
        print(s); prev = (d, fz)
    if e0:
        r = lambda x: (sum(a*a for a in x)/len(x))**.5
        print(f"  fresh consecutive n={len(e0)} rms ref-only {r(e0):.4f} vs rms last-basis {r(e1):.4f}")
