# P5 request: keep the thin path/touch rungs in the pre-close frames (needed before 2026-12-31 closes)

From: Quant, desk P5 (Path and barrier), 2026-12-25. Evidence: `research/notes/p5-recorder-path-coverage-2026-12-25.md` (+ `.py`, `.out.txt`; every number below is in the `.out.txt`). Request only; nothing in engine/ or config/ was edited.

## Problem (measured)
The cap that loses P5's markets is **not** the recorder's 180 slots. It is the frame filter at `engine/runner.py:558`: `data/snaps/<d>/<hhmm>.json.gz` keeps a market only if `vol24 > 0` or it is held/resting/watched. Frames hold 281-732 rows (median 528) in the last 48 h, far above 180, and the rule is exact: all 69 connector rungs with vol24>0 are in the last frame, 0 of the vol24==0 rungs are.
Public get_event_odds on 27 events (every P5 path/touch event plus the related KXWTIDIRY, KXGOLDDIRY, AAA gas MAX/MIN, diesel MAXY/MINY, Henry Hub MAX/MIN events; `more_available` false in all) shows **231 open rungs closing before 2027-01-03**, of which:
- 63 are in >= 50 % of the last 95 frames (stable), 54 flicker (vol24 rolls to 0 and the rung drops out), **114 have vol24 == 0 and no frame row in 48 h**. 113 of the 114 are in neither a frame nor a recorder episode step either.
- KXCOPPERHIGHM and KXCOPPERLOWM (16 rungs, close 2027-01-01 04:59Z) have **never** been in a frame (3 of them two-sided: T5P7 0.18/0.28, T5P8 0.03/0.13). KXDIESELMAXY 0/13, KXWHENGOLDHIT Jan rung 0/1, KXWHENSILVERHIT Jan rung 0/1, KXBRENTLOWM 1/8, KXNATGASLOWM 1/8, KXSILVERLOWM 1/8, KXSILVERHIGHM 2/8.
- Of the 114 dark rungs, 18 carry an informative quote (two-sided, or one-sided price inside 0.05..0.95); 96 are ask-only <= 0.05, bid-only >= 0.95, ask-only >= 0.95 or have no quote at all (5 rungs, KXBRENTHIGHM/LOWM: those are not even in `meta/outcomes_pending.json`, so `settled.json` will never get them either).
- The reservation in `engine/fetch.py` (`reserved_series`, `DEFAULT_RESERVE_PODS` at line 53) takes P1,P3,P4,P6,P7,P8 and not P5: 18 of P5's 22 series (KXWTIMAX/MIN, KXWTIHIGHM/LOWM, KXWHENWTIHIT, KXWTIHIT, KXBRENT/GOLD/SILVER/COPPER HIGHM/LOWM, KXWHENGOLDHIT, KXGOLDHIT, KXSILVERHIT, KXWHENSILVERHIT) get an episode slot only if vol24 ranks them in the top 180. Even reserved series do not help the dark rungs: `rung_ok` (fetch.py:83) needs a two-sided quote and 114 - 7 = 107 of the dark rungs are not two-sided.
A later scorer needs a pre-close quote per rung: `settled.json` will carry the result (all 226 engine-seen rungs are in the outcomes queue) but a rung with no frame row cannot be joined to a price.

## Request 1 (the one that matters): frame keep rule, no new slots
In the `record and is_slow` block of `engine/runner.py` (line 558) also keep any active market that has at least one quote side (`yb` or `ya` not None) and whose series is in a new `recorder.frame_keep_series` list, while `close - now <= recorder.frame_keep_days * 86400` (suggest 10). Frame rows are not capped, so no slot budget is touched.
`frame_keep_series` (30, all queried): KXWTIMAX KXWTIMIN KXWTIHIGHM KXWTILOWM KXWHENWTIHIT KXWTIHIT KXBRENTHIGHM KXBRENTLOWM KXNATGASHIGHM KXNATGASLOWM KXGOLDHIGHM KXGOLDLOWM KXWHENGOLDHIT KXGOLDHIT KXSILVERHIGHM KXSILVERLOWM KXSILVERHIT KXWHENSILVERHIT KXCOPPERHIGHM KXCOPPERLOWM KXAAAGASMAXM KXAAAGASMINM KXAAAGASMAX KXAAAGASMIN KXDIESELMAXY KXDIESELMINY KXNGASMAX KXNGASMIN KXWTIDIRY KXGOLDDIRY. (Simplest equivalent: `universe.series_by_pod.P5` plus those 8 related ones.)
Cost: +114 rows per frame today (+18 if only informative quotes are kept: two-sided, or one-sided price in 0.05..0.95). At 66 B/row gz (last frame: 20,273 B / 307 rows) that is +7.4 KiB/frame, +353 KiB/day, +2.4 MiB over the 7 retained days, on 1.5 MB/day now.
Deadline: the rows are only recorded from the first slow tick after the change (never retroactive). Dec 31 04:59Z / 06:25Z closes (AAA MAXM/MINM/MAX/MIN, diesel MAXY/MINY) need it live by 2026-12-29 for 48 h of pre-close frames; by 2026-12-26 for a full week.

## Request 2: frame retention
`tick.snapshot_retention_days` 7 -> 14 (`engine/store.py:241` prune). With 7, the 12-31 frames are deleted from 2027-01-08 00:00Z and the 12-25 frames (the only 48 h baseline today) from 2027-01-02; the forward test scores after the 01-01 closes. Cost about +10 MB.

## Request 3 (optional, only after `scripts/recorder_gate.py` PASS; it says NOT YET, 2 of 8 slow ticks)
Add the 18 non-reserved P5 series to `recorder.reserve_extra`. Demand today: **12** two-sided in-band (0.03..0.97) rungs in non-reserved scope series closing before 01-03, 1 of them already in an episode step in 48 h; so +11 slots. The recorder is full now (`rs` = [180 targets, 180 fetched, 0 deadline_skipped, 4 errors, 73.7-85.2 s]), so this rides on the P8 raise (reserve_max ~175, max_markets ~200) rather than competing with it.

## What stays lost without this
Scorable with the current rule (>= 80 % of rungs framed in 48 h and >= 3 stable): KXWTIMAX (10/10), KXWTIDIRY (10/11), KXAAAGASMAXM (12/12), KXAAAGASMINM (10/11), KXNGASMAX (7/7). Lost or mostly lost: KXCOPPERHIGHM/LOWM, KXDIESELMAXY, KXAAAGASMIN, KXBRENTLOWM, KXNATGASLOWM, KXSILVERHIGHM/LOWM and the KXWHENGOLDHIT / KXWHENSILVERHIT January rungs. The rest are partial (full table in the `.out.txt`, section 10).
