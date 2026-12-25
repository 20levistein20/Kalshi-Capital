# Perp tape history

`recovered-20261219-20261225.json.gz` — every perp tape row the ledger recorded from 2026-12-19T23:36Z to 2026-12-25T09:43Z
(11 perps, 4,031 rows each, one row every 2 min, `[ts, bid, ask, last, ref]`, the format of `data/meta/perp_tape.json`).
Rows were copied **verbatim** from the `data` branch's per-tick commits (each holds a 24 h window) by
`recover_from_history.py`: 0 conflicting duplicate rows across 271 commits, and 0 mismatches against the live tape over
8,250 overlapping rows. Nothing was interpolated. The longest hole in the whole stretch is 2,156 s (12-21 01:14Z-01:50Z); the
18.7 h gap reported in ops/requests/P8-perp-tape-archive.md is not in the ledger, it came from stitching 24 h snapshots.

From the engine's next deploy the tape is kept going forward in `data/meta/perp_tape_archive/<UTC day>.jsonl[.gz]`
(`perps.tape_archive_days`, 120). Read both as one series:

    python3 scripts/perp_tape.py coverage
    python3 scripts/perp_tape.py export KXWTIFUTURE --from 2026-12-21 --to 2026-12-24T12:00 --out wti.csv   # --to DATE = 00:00Z of that date
    from engine.perptape import stitch; stitch(pathlib.Path("data"), extra=["research/perp_tape"], tickers={"KXWTIFUTURE"}, start=..., end=...)

The weekly squash (Sunday 00:00 UTC) drops the ledger's per-tick commits; the archive files themselves survive it.
Engineering re-runs `recover_from_history.py` before a squash if the archive has not covered the stretch yet.
