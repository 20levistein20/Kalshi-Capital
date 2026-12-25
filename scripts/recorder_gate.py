#!/usr/bin/env python3
"""The recorder-slot raise gate (config recorder._raise_doc, ops/requests/P8-recorder-ladder-slots.md), as code.

Reads data/ticks.jsonl: each slow tick since 2026-12-25 carries "rs": [targets, fetched, deadline_skipped, errors,
fetch_ms]. The gate is PASS when the last N consecutive slow ticks that carry "rs" all have deadline_skipped == 0,
errors <= max_err and fetch_ms < max_ms. Only then may recorder.reserve_max (150) and recorder.max_markets (180) be
raised together (about 175 / 200). Prints a verdict; exit code 0 = PASS, 1 = not yet. Read-only.

    python3 scripts/recorder_gate.py [--n 8] [--max-ms 100000] [--max-err 1] [--ticks data/ticks.jsonl]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def load(path):
    rows = []
    for ln in Path(path).read_text().splitlines():
        try:
            rows.append(json.loads(ln))
        except ValueError:
            continue
    return rows


def verdict(rows, n=8, max_ms=100000, max_err=1):
    """(passed, text) over the last n slow ticks that carry the recorder-slot row."""
    slow = [r for r in rows if r.get("slow") and r.get("rs")]
    if len(slow) < n:
        return False, f"NOT YET: {len(slow)} slow tick(s) carry recorder-slot stats, need {n}"
    last = slow[-n:]
    bad = []
    for r in last:
        targets, fetched, skipped, errors, ms = (list(r["rs"]) + [None] * 5)[:5]
        why = []
        if skipped:
            why.append(f"deadline_skipped={skipped}")
        if (errors or 0) > max_err:
            why.append(f"errors={errors}")
        if ms is None or ms >= max_ms:
            why.append(f"fetch_ms={ms}")
        if why:
            bad.append((r["ts"], ", ".join(why)))
    worst = max((r["rs"][4] or 0) for r in last)
    if bad:
        return False, f"NOT YET: {len(bad)}/{n} slow ticks fail ({bad[-1][1]} at ts {bad[-1][0]}); worst fetch_ms {worst}"
    return True, f"PASS: last {n} slow ticks have deadline_skipped 0, errors <= {max_err}, worst fetch_ms {worst} < {max_ms}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ticks", default="data/ticks.jsonl")
    ap.add_argument("--n", type=int, default=8)
    ap.add_argument("--max-ms", type=int, default=100000)
    ap.add_argument("--max-err", type=int, default=1)
    a = ap.parse_args(argv)
    ok, text = verdict(load(a.ticks), a.n, a.max_ms, a.max_err)
    print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
