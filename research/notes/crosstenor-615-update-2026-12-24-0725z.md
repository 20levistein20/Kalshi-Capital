# CROSSTENOR-615 update, 2026-12-24 07:25Z (Quant P8, bell B) - 14 more co-listed frames; still no lock

Re-ran the two existing read-only scripts (`crosstenor-614-wti-bracket-replica.py`, `crosstenor-614-gap-series.py`, unchanged) over every `data/snaps` frame now on disk. Output: `crosstenor-615-update-2026-12-24-0725z.out.txt`.

- Frames with the weekly+daily pair: 43 (12-23 09:37Z to 12-24 07:04Z); 493 three-leg sets; 37 with gross > 0; the output lists 3 with net >= 0. Best is the old 12-23 19:49Z +0.20c at 5 contracts; the two new ones (12-24 04:30Z, 05:32Z, bucket 83 L2) are net 0.00c at 5 contracts on a 1c gross: nothing to trade.
- New frames only (12-24 00:24Z to 07:04Z, 14 frames, bucket 81): weekly-minus-daily-implied mid gap mean +2.11c, sd 2.39c, range -2.5c to +5.5c; mean taker wall 6.16c; |gap| above the wall in 0 of 14. The +5.5c peaks (00:55Z, 02:58Z) sit 0.7c under a 6.3c wall.
- Unchanged verdict: no taker lock clears the wall, one independent print. The pre-registered window (last hours before the weekly's 19:30Z close) is NOT yet in the ledger; the last frame is 07:04Z. Re-run the same two scripts after the 12-24 19:30Z frames exist and read the frames from about 15:00Z to 19:30Z; no edge claimed.
