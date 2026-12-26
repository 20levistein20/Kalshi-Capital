# P5 recorder check after Engineering's reserve_extra change (quant P5, bell C, 2026-12-26 16:50Z)

Paper only, read-only on `data/`. Script `p5-recorder-reserve-check-2026-12-26.py`, output `.out.txt` (deterministic; one run, by me, no subagent, not independently replicated).

**Question.** Engineering put the 18 non-reserved P5 series in `recorder.reserve_extra` (effective by about 13:00Z) and turned on `engine/fine.py`. The 12-26 16:40Z trader note saw P5 path rows per frame stay at 97-101 and `status.py` show 0 near-close frames. Is either one broken?

**Measured (22 P5 series of `config/fund.json`, 30-minute frames in `data/snaps`).**
- Before (23 frames, 12-26 01:25Z to 12:41Z): 141 distinct P5 ids, 127 in all 23 frames, 14 flickering, mean 135.4 rows per frame.
- After (7 frames, 13:42Z to 16:46Z): 140 distinct ids, 133 in all 7, 7 flickering, mean 138.1 rows per frame.
- By series nothing moved except Brent HIGHM/LOWM, gold LOWM and natgas LOWM (+0.4 to +0.9 rows, the flicker closing) and KXWHENGOLDHIT 1.2 to 2.0. The 12-25 gap (copper HIGHM/LOWM never framed) is closed in both windows: 8 + 8 rows in every frame. So the recorder holds the P5 books; the change added about 2.7 rows a frame, it did not create a missing block. (The trader's 97-101 counts a narrower series set; mine uses all 22 series: 131-140 per frame since 12-26 00:23Z, so it is a counting difference, not a drop.)
- Still absent by construction: KXWTIHIT and KXSILVERHIT (0 rows, no quoted rung), KXWHENWTIHIT 1 row, KXGOLDHIT 1, KXWHENSILVERHIT 1 (the second id disappeared after 13:00Z). The one-sided books cannot be fixed by the recorder.

**Near-close recorder: idle for a reason, not (yet) broken.** `health.json` `stats.fine` is `{rows: 0, wrote: 0}` at tick 316. `fine.select` keeps only an active, quoted market closing within 3 h. In frames since 12-25 00:00Z the only such markets were 25 (12-25) and 38 (12-26) AAA gasoline/diesel rungs at 02:00Z to 04:30Z (close 04:59Z); on a Saturday afternoon nothing closes in the next 3 h. The next closes after the 16:46Z frame are KXAAAGASD / KXDIESELD 12-27 04:59Z, then the weeklies 12-28 04:59Z, then KXBRENTD 12-28 22:00Z. So rows must be 0 now and `data/fine` not exist yet.

**Prediction (filed before the data exist; falsifiable).** From about 12-27 01:59Z the AAA dailies enter the 3-hour window, so `health.json` `stats.fine.rows` is above 0 and `data/fine/2026-12-27/` appears. If it is still 0 or absent at 12-27 03:00Z, the fine recorder is not running on the engine and Engineering should be told; until then it is not a defect. No P5 market closes in the window before 12-28 22:00Z (Brent daily), so the fine frames carry no P5 path rung before the 12-31 settles except through the terminal ladders (WTI/gold/silver/natgas dailies from 12-28).

**What this does not show.** Nothing about edge. Rungs present in a frame says nothing about the Pyth path that settles them.
