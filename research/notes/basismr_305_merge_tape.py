"""BASISMR-305 step 1: rebuild a perp tape longer than data/meta/perp_tape.json (24 h) by merging
(a) research/notes/basismr304_tape_merged.json.gz (12-19 23:36Z .. 12-22 10:14Z, built the same way) and
(b) meta/perp_tape.json as committed at every 12th commit of the `data` branch (read-only bare clone made OUTSIDE the repo).
Usage: python3 -I research/notes/basismr_305_merge_tape.py <bare clone of data branch> <old merged tape .json.gz> <out .json.gz>
Rows [ts,bid,ask,last,ref] per perp (engine/perptape.py), de-duplicated by ts."""
import json, gzip, subprocess, sys
clone, old, out = sys.argv[1:4]
shas = subprocess.run(["git", "-C", clone, "rev-list", "data"], capture_output=True, text=True, check=True).stdout.split()
pick = list(dict.fromkeys(shas[::12] + [shas[0], shas[-1]]))
merged = {}
for k, rows in json.load(gzip.open(old, "rt")).items():
    merged[k] = {r[0]: r for r in rows}
ok = 0
for sha in pick:
    r = subprocess.run(["git", "-C", clone, "show", f"{sha}:meta/perp_tape.json"], capture_output=True, text=True)
    if r.returncode:
        continue
    ok += 1
    for k, rows in json.loads(r.stdout).items():
        if k.startswith("_"):
            continue
        m = merged.setdefault(k, {})
        for row in rows:
            m[row[0]] = row
res = {k: [m[t] for t in sorted(m)] for k, m in merged.items()}
json.dump(res, gzip.open(out, "wt"))
print("commits sampled", len(pick), "read ok", ok)
for k, v in sorted(res.items()):
    print(k, len(v), v[0][0], v[-1][0])
