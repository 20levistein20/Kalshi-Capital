"""OVERREACT-817 step 1: rebuild the longest available 2-minute perp tape by merging meta/perp_tape.json (a rolling
24 h window, rows [ts, bid, ask, last, ref]) from EVERY commit of the `data` branch (read-only; the branch is cloned
OUTSIDE the repo; nothing under data/ is touched).  Also merges meta/perp_bars.json (30-min bars [slot, mid, ref,
spread, open]) the same way.  Output is the frozen input of overreact-817-perp-overshoot-2026-12-22.py.
Usage: python3 -I research/notes/overreact-817-build-tape-2026-12-22.py <bare-clone-of-data-branch> <out.json.gz> [ASOF_TS]
Rows with ts > ASOF_TS are dropped so the analysis is frozen at a declared instant (default 1797920400 = 2026-12-22 06:20:00Z)."""
import json, gzip, subprocess, sys
clone, out = sys.argv[1], sys.argv[2]
ASOF = float(sys.argv[3]) if len(sys.argv) > 3 else 1797920400.0
shas = subprocess.run(["git", "-C", clone, "log", "--format=%H", "data"], capture_output=True, text=True, check=True).stdout.split()
tape, bars, n_ok = {}, {}, 0
for sha in shas:
    r = subprocess.run(["git", "-C", clone, "show", f"{sha}:meta/perp_tape.json"], capture_output=True, text=True)
    if r.returncode:
        continue
    n_ok += 1
    d = json.loads(r.stdout)
    for k, rows in d.items():
        if k.startswith("_"):
            continue
        m = tape.setdefault(k, {})
        for row in rows:
            if row[0] <= ASOF:
                m.setdefault(row[0], row)      # rows are immutable once written; first seen wins
    rb = subprocess.run(["git", "-C", clone, "show", f"{sha}:meta/perp_bars.json"], capture_output=True, text=True)
    if rb.returncode == 0:
        for k, rows in json.loads(rb.stdout).items():
            m = bars.setdefault(k, {})
            for row in rows:
                if row[0] <= ASOF:
                    m.setdefault(row[0], row)
# hourly candles (cache/perp_candles.json): the newest commit whose committer time is <= ASOF
candles = None
for sha in shas:
    ct = float(subprocess.run(["git", "-C", clone, "show", "-s", "--format=%ct", sha], capture_output=True, text=True, check=True).stdout)
    if ct > ASOF:
        continue
    rc = subprocess.run(["git", "-C", clone, "show", f"{sha}:cache/perp_candles.json"], capture_output=True, text=True)
    if rc.returncode == 0:
        candles = json.loads(rc.stdout)
        break
res = {"asof": ASOF, "commits_read": n_ok, "candles": candles,
       "tape": {k: [m[t] for t in sorted(m)] for k, m in sorted(tape.items())},
       "bars": {k: [m[t] for t in sorted(m)] for k, m in sorted(bars.items())}}
with open(out, "wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as fh:
    fh.write(json.dumps(res, separators=(",", ":")).encode())
print("commits read", n_ok, "asof", ASOF)
print("candles ts", candles and candles.get("ts"), "perps", candles and len(candles["candles"]))
for k, v in res["tape"].items():
    print(k, "tape", len(v), v[0][0], v[-1][0], "bars", len(res["bars"].get(k, [])))
