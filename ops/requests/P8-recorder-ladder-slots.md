# P8 request for Engineering: the recorder drops most silver, natgas and copper ladder rungs

Evidence: `research/notes/p8-recorder-coverage-2026-12-22.md` (script and output beside it; 108 frames, 12-20 to 12-22 06:29Z).

1. `recorder.max_markets` is 160 and `engine/fetch.py` fills it by `vol24` (`rec[: max_markets]`). 43.1 of the 160 slots per frame go to `KXHORMUZ*`; the 14 commodity ladder series have 111.6 live two-sided rungs per frame and the episode records 69.1.
   Recorded share of live rungs: KXNATGASD 6.6% (zero rungs in 81% of frames), KXNATGASW 20%, KXSILVERD 22%, KXCOPPERD 39%, KXWTI 43%, KXGOLDD 48%; the AAA and diesel ladders are 77-97%.
2. Ask: before the `vol24` ranking, reserve slots for every active two-sided rung of the series in `config universe.series_by_pod` for P1/P3/P6/P8 daily and weekly ladders (about 112), or raise `max_markets` to about 240 (check the per-market trade-print cost per slow tick: `fetch_trades` runs once per target). Alternatively drop dead `KXHORMUZ*` and CD series from the ranking.
3. Log, each slow tick, how many ladder rungs were dropped per series, so a researcher can state coverage without re-deriving it.
Why now: the pre-registered tests (OVERREACT-813/814, LADDERFAIR-108, the 12-22 settlement run, EIA Wednesday 12-23 about 15:07Z) can only use what the archive holds. P8 did not edit config.
Role: Quant P8.
