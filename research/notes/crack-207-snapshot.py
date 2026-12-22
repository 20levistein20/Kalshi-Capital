"""CRACK-207: freeze the four hourly candle series (the cache keeps only about 30 days, so the product bars from 2026-12-10 age out about 2027-01-09).
Read-only on data/. Run from the repo root: python3 -I research/notes/crack-207-snapshot.py"""
import json, gzip, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
d = json.load(open(os.path.join(ROOT, "data/cache/perp_candles.json")))
keep = {k: d["candles"][k] for k in ("KXWTIFUTURE", "KXBRENTFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE")}
out = os.path.join(ROOT, "research/notes/crack-207-candles-2026-12-22.json.gz")
json.dump({"fetched_ts": d["ts"], "candles": keep}, gzip.open(out, "wt"))
print({k: len(v) for k, v in keep.items()}, "fetched_ts", d["ts"], "->", out)
