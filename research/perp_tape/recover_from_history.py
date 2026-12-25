"""Recover perp tape rows from the `data` branch's per-tick commits (one-off, read-only).

perp_tape.json is a rolling 24 h window, so each ledger commit holds the last day of rows; the union of the windows
of commits spaced a few hours apart is the whole tape since the last weekly squash. Rows are copied VERBATIM
(nothing is interpolated or re-derived); a different row for the same (ticker, ts) in two commits is reported and the
first is kept.

    git init --bare /path/to/scratch && git -C /path/to/scratch fetch <origin url> data:refs/heads/data
    python3 -I research/perp_tape/recover_from_history.py /path/to/scratch OUT.json.gz [step]

It never touches data/ (a separate bare repository is read). Run it before the Sunday 00:00 UTC squash, which discards
the commits it reads. Output format = perp_tape.json's: {ticker: [[ts, bid, ask, last, ref], ...]}.
"""
import gzip
import json
import subprocess
import sys


def main(repo, out, step=8):
    revs = subprocess.run(["git", "-C", repo, "rev-list", "--reverse", "data"], capture_output=True, text=True,
                          check=True).stdout.split()
    sel = revs[::step] + [revs[-1]]
    merged, conflicts = {}, 0
    for r in sel:
        p = subprocess.run(["git", "-C", repo, "show", f"{r}:meta/perp_tape.json"], capture_output=True, text=True)
        if p.returncode:
            continue
        for k, rows in json.loads(p.stdout).items():
            if k.startswith("_"):
                continue
            d = merged.setdefault(k, {})
            for row in rows:
                if row[0] in d and d[row[0]] != row:
                    conflicts += 1
                d.setdefault(row[0], row)
    res = {k: [d[t] for t in sorted(d)] for k, d in sorted(merged.items())}
    with gzip.open(out, "wt", compresslevel=9) as f:
        json.dump(res, f, separators=(",", ":"))
    print(f"commits read {len(sel)} of {len(revs)}; conflicting duplicate rows {conflicts}")
    for k, rows in res.items():
        ts = [r[0] for r in rows]
        gaps = [(a, b) for a, b in zip(ts, ts[1:]) if b - a > 600]
        print(k, len(rows), ts[0], ts[-1], "gaps>10min:", len(gaps), "max gap s:", max([b - a for a, b in gaps] or [0]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 8)
