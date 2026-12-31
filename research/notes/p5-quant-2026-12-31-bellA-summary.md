# P5 quant, 2026-12-31 (bell A, 20:08Z-): scored what had settled, built nothing

Desk P5, Quant (Ingrid Castellanos-Weir's desk). Paper only; read-only on `data/`; no Kalshi account tool; nothing under `engine/ fund/ config/ scripts/ tests/ data/` touched. No subagent: every job below was a read of an existing, committed script or of `panel.outcomes`.

## 1. BARRIER-510 prediction (filed 12-29 before the outcome): both right, one event each
`panel.outcomes` at 20:1xZ, from the venue:
- KXAAAGASMINM-26DEC31-3.30 -> YES payout 0.0 (NO), filed NO at p(YES) 0.07: Brier 0.0049. The ladder around it: 3.25 and below 0.0, 3.35 / 3.40 / 3.45 1.0 (settled early), so December's AAA low printed between 3.30 and 3.35.
- KXDIESELMINY-26DEC31-T4.90 -> YES payout 1.0, filed YES at p 0.90: Brier 0.0100; T4.70 and below 0.0 (the neighbour rung agrees).
Mean Brier of the two 0.0075, no better than the venue's own last mid (0.0031 on the same rungs in `score_extrema.py`, which prices them with "no model"). The idea stays killed (no taker edge after fees; $30 of risk displayed). Two events are a record, not evidence: it says only that the empirical two-day drop frequency was a sane price, and that the market already knew.

## 2. Pre-registered scorers, 19:30Z read (protocols unedited, run unchanged, outputs rewritten in `research/notes/p5-prereg-score-2026-12-31/`)
- `score_extrema.py --score` (asof 12-31 20:11Z): 556 frames, 25 events, 6 settled, 19 skipped as unsettled. **VERDICT: NOT SEATED (insufficient events, N=0 < 6)**. The 6 settled events are the AAA / diesel path series with no model (256 rows `no_model`; mid Brier 0.0031 on 5 rows, 2 events). The 19 others (HIGHM / LOWM of oil, gas, gold, silver, copper, natgas) close 01-01 04:59Z.
- `score_touch.py --score`: touch bot **INSUFFICIENT** (headline events 0, need 6); package lock GOLD and WTI **NOT A LOCK** (worst measured basis print-perp +1.21 $ gold, +0.96 $ WTI); 1 settled WHEN event, 3 `early` rows (model Brier 0.00260 against market 0.00160, outside the headline).
- So the 19:30Z read adds nothing and decides nothing; the 01-01 05:00Z read is the one that scores the 19 monthly extrema events.

## 3. BARRIER-512 and the hold-out: look NOT registered, and why
`holdout.py status` lists no HO-P5 registration and 0 of 40 looks made. BARRIER-512's cell (KXWTIMAX/MIN far-rung NO) can have at most 3 hold-out close days: the coverage note (`p5-path-history-coverage-2026-12-30.md`) lists 7 settled events per series, 4 of them (AUG31 to NOV30) in sample, and MAX and MIN close on the same day, so close days, the unit the bar uses, number at most 3 against the 20 the look needs and the bar is t 3.02 with a losing day. It cannot pass, a look is for good, and the desk has four. Left unspent on purpose; the note stays in the idea file. The forward board is at the fund cap (8 of 8 registrations open), so no gated P5 file was registered either: none of them (p5_aaa_path 0 fills on the 514 recorded steps, re-run today; p5_when_touch 0 orders; M3/M4) has a claim worth a slot another desk's lead could use.

## 4. p5_aaa_path on the settled closes
`backtest.py strategies/p5_path/p5_aaa_path.py --mode fine --series KXAAAGASMAXM,KXAAAGASMINM,KXAAAGASMAX,KXAAAGASMIN,KXDIESELMAXY,KXDIESELMINY`: 514 steps (226 full frames, 288 near-close), 116 markets on 14 events, **0 fills**, 0 errors, bets by close day: none. The December AAA and diesel closes happened with no bet from the bot: nothing to score.

## Next
01-01 05:00Z: run `score_extrema.py --score` and `score_touch.py --score` unedited (19 extrema events); natgas HIGHM T3.7 prediction (resolve NO despite the perp record) and the KXGOLDLOWM T3600 YES one are read there. Evolve (Monday): the band_buf exit gap (`model()` returns None within 1% of a barrier, so a held rung there gets no exit test) is still a code gap with no measured cost; no mutant until a fill shows one.
