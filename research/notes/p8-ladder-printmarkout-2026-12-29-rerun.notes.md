# P8 print-markout re-run on all two-minute near-close data (2026-12-29)

Paper only; read-only on data/; the original script is unchanged and was run as is.

Command (after `bash scripts/sync_data.sh`, tick 454, 2026-12-29T15:47Z):
`python3 research/notes/p8-ladder-printmarkout-2026-12-29.py --start 1798329600 --md research/notes/p8-ladder-printmarkout-2026-12-29-rerun.md > research/notes/p8-ladder-printmarkout-2026-12-29-rerun.out.txt`
(1798329600 = 2026-12-27 00:00Z; no --end.) Run twice: stdout byte-identical (sha256 6ef81df5...de37), markdown byte-identical (sha256 0ee2fd5d...c8000). The markdown's "Reproduce" line is the script's hard-coded one and omits `--start`.

Frames 1465, 2026-12-27 00:29Z .. 2026-12-29 15:37Z, 653 markets. Looks: 135 (108 markout cells, 93 non-empty; 27 hold cells).
Independent close days with a usable step: 3 (12-27, 12-28, 12-29), 12 events. Cells with |t_day|>=3 on >=10 close days: 0 of 108.

Near-close rows by series (from panel.frames(fine=True)): KXBRENTD, KXGOLDD, KXNATGASD, KXSILVERD only 12-28 19:01Z..21:58Z (close 22:00Z); KXWTI 12-28 20:30Z..23:28Z; KXAAAGASD and KXDIESELD closes 12-27, 12-28, 12-29 04:59Z; KXAAAGASW and KXDIESELW close 12-28 04:59Z. So Brent, WTI, gold, natgas, silver gained no data since the earlier run (12-29 22:00Z closes are not recorded yet) and their verdict lines are unchanged.

Stale text in the script's hard-coded CAVEATS (not edited): "Every series has n_evt = 1 and n_day = 1" is false for KXAAAGASD and KXDIESELD (3 and 3); "Coverage is 2-3 days ... from 2026-12-28 19:00Z" is out of date.
