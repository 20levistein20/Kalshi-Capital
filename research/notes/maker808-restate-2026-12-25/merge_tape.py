"""Extend research/notes/basismr_305_tape_merged.json.gz (12-19 23:36Z..12-23 14:46Z) with the live data/meta/perp_tape.json
(12-24 09:26Z..12-25 09:25Z). Read-only on data/. Output: research/notes/maker808-restate-2026-12-25/tape_merged_2026-12-25.json.gz
Run from repo root: python3 -I research/notes/maker808-restate-2026-12-25/merge_tape.py"""
import json, gzip, os
os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/../../..")
old = json.load(gzip.open("research/notes/basismr_305_tape_merged.json.gz", "rt"))
live = {k: v for k, v in json.load(open("data/meta/perp_tape.json")).items() if not k.startswith("_")}
out = {}
for k in sorted(live):
    m = {r[0]: r for r in old[k]}
    assert all(m[r[0]] == r for r in live[k] if r[0] in m)
    for r in live[k]: m[r[0]] = r
    out[k] = [m[t] for t in sorted(m)]
json.dump(out, gzip.open("research/notes/maker808-restate-2026-12-25/tape_merged_2026-12-25.json.gz", "wt"))
for k, v in out.items(): print(k, len(v), v[0][0], v[-1][0])
