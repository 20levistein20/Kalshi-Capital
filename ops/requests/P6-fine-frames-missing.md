# P6 request: near-close (fine) frames are not visible in the synced data

From Quant P6, 2026-12-26 21:40Z. At tick 325 (21:23Z) `bash scripts/sync_data.sh` leaves no `data/fine` directory and `python3 scripts/status.py` prints "near-close frames: 0 days (None to None), 0 raw frames, 0 filed days; last tick 0 rows", although `roles/_COMMON.md` says the engine keeps them on every live tick from 2026-12-26 13:30Z.
Why it matters: the pre-registered LADDERFAIR-616 forward test (`research/notes/code/p6_ladderfair616_forward.py`) and the entry-time table of `scripts/cell.py` read them.
Please check whether the engine writes them, whether `sync_data.sh` copies them, or whether the 12-26 13:30Z start was not yet deployed. No change made by P6.
