#!/usr/bin/env python3
"""Read the perp tape past 24 h (engine/perptape.py archive + the stretch recovered before it existed).

  python3 scripts/perp_tape.py coverage [--gap 600]        per perp: first, last, rows, gaps over --gap seconds
  python3 scripts/perp_tape.py export TICKER [--from 2026-12-21] [--to 2026-12-24T12:00] [--out f.csv]
                                                           ts,iso,bid,ask,last,ref (stdout if no --out)

Reads data/ (sync it first: bash scripts/sync_data.sh) and research/perp_tape/. Read-only; never edits data/.
In code:  from engine.perptape import stitch; stitch(data, extra=["research/perp_tape"], tickers={"KXWTIFUTURE"})
"""
import argparse
import calendar
import csv
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.perptape import coverage, stitch  # noqa: E402


def _ts(s):
    for fmt in ("%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%MZ", "%Y-%m-%d"):
        try:
            return float(calendar.timegm(time.strptime(s, fmt)))
        except ValueError:
            pass
    raise SystemExit(f"bad time {s!r}: use YYYY-MM-DD or YYYY-MM-DDTHH:MM (UTC)")


def _iso(ts):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["coverage", "export"])
    ap.add_argument("ticker", nargs="?")
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--extra", default=str(ROOT / "research" / "perp_tape"))
    ap.add_argument("--from", dest="start")
    ap.add_argument("--to", dest="end")
    ap.add_argument("--gap", type=float, default=600.0)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    kw = {"start": _ts(a.start) if a.start else None, "end": _ts(a.end) if a.end else None, "extra": [a.extra]}
    if a.cmd == "export":
        if not a.ticker:
            raise SystemExit("export needs a TICKER")
        kw["tickers"] = {a.ticker}
    tape = stitch(pathlib.Path(a.data), **kw)
    if a.cmd == "coverage":
        print(f"{'ticker':18}{'first':22}{'last':22}{'rows':>7}  gaps>{a.gap:.0f}s")
        for t in sorted(tape):
            f, l, n, gaps = coverage(tape[t], a.gap)
            print(f"{t:18}{_iso(f):22}{_iso(l):22}{n:7d}  " +
                  (", ".join(f"{_iso(x)[5:16]}..{_iso(y)[5:16]} ({(y - x) / 3600:.1f}h)" for x, y in gaps[:6]) or "none") +
                  (f" (+{len(gaps) - 6} more)" if len(gaps) > 6 else ""))
        return 0
    rows = tape.get(a.ticker, [])
    out = open(a.out, "w", newline="") if a.out else sys.stdout
    w = csv.writer(out)
    w.writerow(["ts", "iso", "bid", "ask", "last", "ref"])
    for r in rows:
        w.writerow([int(r[0]), _iso(r[0])] + list(r[1:5]))
    if a.out:
        out.close()
        print(f"{len(rows)} rows -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
