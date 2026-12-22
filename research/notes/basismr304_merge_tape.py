"""BASISMR-304 step 1 (same method as basismr303_merge_tape.py, re-run for the longer history): rebuild a longer perp tape than data/meta/perp_tape.json (24 h) by merging the tape file as
committed at many points of the `data` branch history (read-only; clone made OUTSIDE the repo).
Usage: python3 -I research/notes/basismr303_merge_tape.py <path-to-clone-of-data-branch> <out.json.gz>
Rows are [ts,bid,ask,last,ref] per perp (engine/perptape.py), de-duplicated by ts; also copies the live 24 h file."""
import json, gzip, subprocess, sys
clone, out = sys.argv[1], sys.argv[2]
shas = subprocess.run(["git", "-C", clone, "log", "--format=%H"], capture_output=True, text=True, check=True).stdout.split()
pick = shas[::15] + [shas[-1], shas[0]]
merged, n_ok = {}, 0
for sha in dict.fromkeys(pick):
    r = subprocess.run(["git", "-C", clone, "show", f"{sha}:meta/perp_tape.json"], capture_output=True, text=True)
    if r.returncode:
        continue
    d = json.loads(r.stdout); n_ok += 1
    for k, rows in d.items():
        if k.startswith("_"):
            continue
        m = merged.setdefault(k, {})
        for row in rows:
            m[row[0]] = row
res = {k: [m[t] for t in sorted(m)] for k, m in merged.items()}
json.dump(res, gzip.open(out, "wt"))
print("commits sampled", len(pick), "read ok", n_ok)
for k, v in res.items():
    print(k, len(v), v[0][0], v[-1][0])
