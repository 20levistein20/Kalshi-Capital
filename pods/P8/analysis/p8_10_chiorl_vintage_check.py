"""P8-10 fill 2026-12-11 02:23:14Z (KXNBAGAME-26DEC10CHIORL, 150x CHI:N @0.13 + 150x ORL:N @0.83).

Reads the recorder's trade prints (data/episodes/2026-12-11/steps.jsonl.gz, read-only) around the fill and prints,
per 10 s bucket, the CHI win probability each ticker's prints imply (CHI print yp, or 1 - ORL print yp).
Result (run 12-11 ~02:55Z): every bucket from -70 s to +30 s shows CHI 0.86-0.87 on BOTH tickers, so the
real ORL:N ask was ~0.87 and the basket summed ~1.00-1.01. ORL:N @0.83 matches prints at -80 s (range
0.74-0.88) while CHI was rising: the two legs were filled from books ~80 s apart. Usage: python3 <this file>
"""
import collections
import gzip
import json
import sys

F = 1796955794.27
PATH = sys.argv[1] if len(sys.argv) > 1 else "data/episodes/2026-12-11/steps.jsonl.gz"
b = collections.defaultdict(lambda: collections.defaultdict(list))
with gzip.open(PATH, "rt") as fh:
    for line in fh:
        for t in json.loads(line).get("trades") or []:
            tk = t.get("t", "")
            if tk.startswith("KXNBAGAME-26DEC10CHIORL") and F - 120 <= t["ts"] <= F + 120:
                chi = t["yp"] if tk.endswith("CHI") else 1 - t["yp"]
                b[int((t["ts"] - F) // 10) * 10][tk[-3:]].append(chi)
for k in sorted(b):
    print(f"{k:+5d}s", {s: (round(min(v), 2), round(max(v), 2), len(v)) for s, v in b[k].items()})
