# P5 stale-episode list for BARRIER-511, and the bot's model() against the driftless fair (quant P5, 2026-12-30)

Answers the desk trader's 12-30 09:50Z requests (1) and (2). **This section was written before either new script was run.**
What I had already seen before writing it (so the choices below are not blind): the 12-29/12-30 convergence note and its out file
(the silver hourly path 12-29 15:00Z to 12-30 07:29Z, the three |R| >= 0.10 episodes), the fills file (silver fair 0.6328 at the
15:37Z fill), the list of HIT/WHEN rungs and their frame counts, and that the frames end 12-30 18:46Z. I had NOT seen any stale
count, stale length, or any `model()` output.

## PRE-REGISTERED (part 1: stale episodes)
Scripts: `research/notes/code/p5_stale_episodes_2026_12_30.py` (listing), `research/notes/code/p5_model_vs_driftless_2026_12_30.py` (part 2).
Data: `panel.frames(Path('data'))`, the 30-minute full frames, cut at ts <= 1798656400 (the last frame at write time, 12-30 18:46Z), so a later sync cannot change the output.

* **Rungs.** Every `K:KX{GOLD,SILVER,WTI}HIT-...-AvB-YES` market that appears in the frames (YES = the lower barrier first; `D` in a ticker is a decimal point, 39D5 = 39.5).
  A rung is *listed* if it has at least one frame with a two-sided YES book. KXWHEN* (single-barrier "when") rungs are listed in a coverage table and NOT scored:
  their driftless fair needs a vol and a deadline, which is a new definition, not the existing script's F.
* **F and R (unchanged from `p5_race_convergence_2026_12_29.py`).** F = ln(U/S)/ln(U/L), S = the PREVIOUS frame's perp ref / cs (the perp-clock rule: a quote is paired with
  the previous frame's index, never the same frame's). M = (yb+ya)/2 of the YES book, R = M - F. A frame is *kept* under the old script's exact conditions (previous perp has a ref;
  its `ref_ts`, when present, is not older than 3 h; L < S < U; two-sided quote; spread <= 0.15). My row builder must reproduce the old script's `rows` for gold 3500V3850 and
  silver 40V45 field by field (checked by running the old script with `runpy`; the listing aborts if it does not).
* **Stale clock, primary definition D1.** A *run* is a maximal sequence of frames (every frame that lists the rung, kept or not) with the same (yb, ya) pair, `None` included.
  Stale age at a frame = its ts minus the ts of the first frame of its run (a lower bound by up to one frame spacing, about 31 min; the first run of a rung is left-censored at its first frame).
  **Episode (D1) = the first KEPT frame of a run with stale age >= 3.0 h and |R| >= 0.08.** One episode per run at most. Start = that frame.
* **Length.** `len_end` = (ts of the first frame of the NEXT run) - start, `len_last` = (ts of the last frame of this run) - start; the true length lies between. An episode still running at the cut is censored (`OPEN`) and is excluded from the length distribution but counted.
  `run_h` = the whole run, first frame to end.
* **What ended it (book end).** Compare the first frame of the next run with the last frame of this run: volume (`vol`) up -> `TRADE` (a trade/volume step in the same interval as the requote);
  volume unchanged -> `REQUOTE` (a requote with no trade in the volume steps); no next run -> `OPEN`. Flags: `reopen` = the perp's `open` flag is 0 on either frame of that interval (a session boundary);
  `end_min` = UTC minute of the ending frame (the frames are 30 minutes apart, so I report where requotes fall in the hour, not a separate "hour boundary" cause).
  **Gap end (perp).** `gap_end` = the first frame of the run, after the start, that is kept and has |R| < 0.08 (the gap closed with the book unmoved, i.e. the perp moved to or through the fair): `PERP` with hours from start, else `BOOK`. `crossed` = R changed sign vs R0 on a kept stale frame.
* **R at +2, +6, +24 h** (the old script's `at()` rule): the last kept row at or before start+h, only if the data extend that far and that row is within 90 min of start+h, else `None`. `close6` = 1 - R6/R0 (the kill rule's "closed by half").
  The kill rule's second clause (mean net of fee positive) needs a fill rule and is NOT evaluated here.
* **Frozen ref flag.** `frozen` = every perp ref seen in the 3 h up to the start frame is identical (the index did not move: the known silver/gold freezes). Episodes are counted both with and without those.
* **Independence.** One metals factor: factor(gold, silver) = metals, factor(WTI) = crude. Interval of an episode = [start, book end] (a censored one ends at the cut). Episodes of one factor whose intervals overlap (transitively) are one group; G0 = that count.
  Secondary count G24: also merge when the next start is less than 24 h after the previous start of the group (the +24 h windows overlap). n_eff is reported as G0 and G24, never as the number of episodes.
* **Configurations tried (6 in all; headline = the first, the others are sensitivity and are labelled so):**
  (a) D1, 3 h, 0.08 (the BARRIER-511 definition) = headline; (b) D1, 2 h, 0.08; (c) D1, 4 h, 0.08; (d) D1, 3 h, 0.05; (e) D1, 3 h, 0.10;
  (f) D2, 3 h, 0.08, where a new run starts only when the mid moves >= 0.02 from the run's FIRST mid (or a side appears/disappears), so a one-cent bid wiggle does not reset the clock. Nothing else was tried.

## PRE-REGISTERED (part 2: model() against the driftless fair)
* The bot's own module `strategies.p5_path.p5_touch_race.TouchRace` (file hash 6ce0174edc26fd95, equal to the roster hash), params = defaults + roster params (none for P5-02) +
  `pods/P5/overrides.json` through `engine.runner.apply_overrides` (what `backtest.py seated_params` does) = defaults with `min_edge` 0.075.
* Inputs reconstructed as the live tick built them: `now` = the frame ts (equal to the fill ts, checked), S = that frame's own perp `ref`/cs (what `on_tick` reads),
  vol0 = `realized_vol` of `perp_hist(pk, "ref", "bars", n=336, und=True)` from `data/meta/perp_bars.json` cut at `now` (`perptape.PerpHistory`), and `model()` unchanged.
  Check: the reproduced mid (lo+hi)/2 must equal the fill's recorded `fair` to 1e-4 or I say so.
* Driftless fair: F(S) = ln(U/S)/ln(U/L), evaluated (i) at the bot's S (same index: isolates the model's structure, vol band and deadline term) and (ii) at the PREVIOUS frame's ref
  (the perp-clock pairing for a quote). Report lo, mid, hi, F, mid - F, lo - F per fill and at the latest frame, plus the deadline term (the probability the walk leaves the band before the close) and the vol band.
* Edges per contract: booked = the fill's `edge`; driftless = F - px (YES) or (1-F) - px (NO), gross and net of the fill's fee per contract. "Understates by 2 to 3c" is read as mid - F <= -0.02 (or lo - F for a YES entry).
* Latest frame: every race rung the bot can parse and quote, plus the bot's exit test (`fair < bid - 0.01 or fair < avg - 0.15`) on the held positions with the model fair and with F.

## What would falsify the lead (written before results)
BARRIER-511's kill rule over 10 independent episodes: median 6 h residual change below half the start residual, or the mean net of fee not positive. For this note: if the episodes are mostly
(i) gaps that the PERP closes while the book stays unmoved, (ii) frozen-ref artefacts, or (iii) one metals factor, they do not count toward the 10. Nothing settles before 2027: no edge is claimed.

*(Pre-registration block above: sha256 of this file when it was written, before any script ran: `afa8faba3e0be5142c51b0fddbafe732078205e066102ad9bddaedeacda4513b`, 2026-12-30 18:55Z. Everything below was written after the runs.)*

**Disclosure about D2.** I added configuration (f) because I already knew from the 12-30 out file that the silver book went 0.52/0.53 to 0.51/0.53 at 19:13Z on 12-29 with unchanged volume,
which a strict "(yb, ya) unchanged" clock would count as the end of the stale run. So (f) is tuned toward the silver case I was asked about; do not read its episode count as a blind measurement.
Tried in all: 6 stale configurations (a to f), 2 groupings (G0, G24), 1 frozen-ref flag; part 2 has one definition and no sweep.

## RESULTS, part 1: stale episodes (`research/notes/p5-stale-episodes-2026-12-30.out.txt`)
Data: 507 frames, 12-19 23:36Z to 12-30 18:46Z, 12 race rungs (4 gold, 4 silver, 4 WTI; list and per-rung frame counts in the out file's COVERAGE block). The row builder reproduces the existing convergence script for both original rungs
(`gold kept rows 501 (old script 501) -> IDENTICAL`, `silver kept rows 269 (old script 269) -> IDENTICAL`). The 10 KXWHEN* rungs are listed and not scored (no vol-free F).

**Headline (a): D1, stale >= 3 h, |R| >= 0.08: ONE episode.**

| # | rung | start | stale age | R0 | F0 | length to next book (to last same book) | ended by | R at +2h / +6h / +24h | 1 - R6/R0 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | KXSILVERHIT 40V45 | 12-29 18:42Z | 3.1 h | -0.213 | 0.738 | 0.5 h (0.0 h) | requote, no trade (volume unchanged; bid 0.52 to 0.51) | -0.031 / -0.018 / -0.010 | +0.92 |

Of 719 D1 runs on the 12 rungs, 11 got to 3 h of stale age on a kept frame and one of those had |R| >= 0.08. D1 is fragile: the 19:13Z one-cent bid change reset the clock and ended the episode at 0.5 h, although no trade had happened and the ask,
the volume (279.66) and the mid (0.525 to 0.52) were the same; the book really moved at **12-29 19:21Z** (the two-minute step row: tick 19:19Z, book 0.51/0.53, last 0.53, then 0.72/0.78, 80 contracts), 3.7 h after P5-02's 15:37Z fill.

**Sensitivity (all six printed in the out file; episodes / independent groups G0 / G24; length = start to the first frame of the next book, closed episodes):**

| cfg | definition | n | G0 | G24 | length hours (min, median, max) |
|---|---|---|---|---|---|
| a (headline) | D1, 3 h, 0.08 | 1 | 1 | 1 | 0.5 |
| b | D1, 2 h, 0.08 | 3 | 3 | 2 | 0.5, 1.0, 1.5 |
| c | D1, 4 h, 0.08 | 0 | 0 | 0 | none |
| d | D1, 3 h, 0.05 | 5 | 5 | 3 | 0.5, 7.2, 14.4 (four are gold 12-24 to 12-27 at R +0.05 to +0.06: the four-day gold residual) |
| e | D1, 3 h, 0.10 | 1 | 1 | 1 | 0.5 |
| f | D2 (one-cent flicker allowed), 3 h, 0.08 | 5 | 4 | 3 | 0.5, 2.0, 4.1 |

**Config (f), the episodes (all five listed; none has a frozen perp ref, none has the perp closed at the end):**

| # | rung | start | age | R0 | F0 | len to next book (to last same book) | whole run | ended by | R at end frame | R +2h / +6h / +24h | 1 - R6/R0 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | gold 3500V3850 | 12-24 07:04Z | 4.1 h | +0.084 | 0.541 | 1.0 h (0.5) | 5.1 h | requote, no trade, 08:05Z | +0.130 | +0.136 / +0.037 / +0.034 | +0.56 |
| 2 | silver 40V45 | 12-29 17:10Z | 3.1 h | -0.175 | 0.700 | 2.6 h (2.1) | 5.6 h | TRADE, 80 contracts at 19:21Z (book then 0.72/0.78) | -0.004 | -0.213 / +0.011 / +0.007 | +1.06 |
| 3 | gold 3500V3850 | 12-29 18:12Z | 3.1 h | -0.096 | 0.841 | 4.1 h (3.6) | 7.2 h | requote, no trade, 22:18Z frame | None (frame not kept) | -0.128 / -0.130 / -0.013 | -0.34 |
| 4 | gold 3500V3850 | 12-30 02:23Z | 3.1 h | -0.102 | 0.842 | 2.0 h (1.5) | 5.1 h | TRADE, 12 contracts at 04:06Z (book 0.73/0.75 to 0.79/0.80) | -0.055 | -0.097 / -0.012 / None | +0.88 |
| 5 | WTI 76V83 | 12-30 17:44Z | 3.1 h | -0.082 | 0.902 | 0.5 h (0.0) | 3.6 h | requote, no trade, 18:15Z | -0.094 | None / None / None | None |

Lengths are on a 30-minute frame grid: the true length lies between the two figures; the first frame of a run is the first time I saw the book, so ages are lower bounds.

**Distribution (config f, n = 5 closed):** length to next book min 0.5, p25 1.0, median 2.0, p75 2.6, max 4.1, mean 2.1 h; to the last frame with the same book median 1.5 h; whole stale run 3.6 to 7.2 h, median 5.1 h; start residual |R0| median 0.096, max 0.175.
How they ended: 2 trades (80 and 12 contracts; each moved the book 5 to 20c in one step, up toward F), 3 requotes with no trade in the volume steps (so a "maker that re-quotes only after a trade" fits 2 of 5, not the other 3), 0 by the perp moving through the fair with the book unmoved
(one episode, #1, had |R| < 0.08 for one frame on the unmoved book, then the book requoted AWAY from F: R +0.084 to +0.130). End frames fall at minute :00 to :29 in 4 of 5; with 30-minute frames and n = 5 I report that as a count, not as an "hour boundary" effect. Perp closed on any ending interval: 0.
**Independence.** Metals episodes #2 (silver 17:10Z to 19:21Z) and #3 (gold 18:12Z to 22:18Z) overlap in time: one group. G0 = 4 groups (gold 12-24; silver+gold 12-29; gold 12-30; WTI 12-30), G24 = 3 (the 12-29 and 12-30 gold ones are 8 h apart, so their 24 h windows overlap; the WTI one is a separate factor and is the only crude episode).
Under the headline definition n_eff = 1. Under D2, n_eff = 3 to 4. **BARRIER-511 needs 10.**
**Kill-rule clause 1** as the script prints it (configuration a): `kill-rule clause 1 (median close6 < 0.5 => wrong): median 0.92 -> does not fire` (n = 1); configuration f: `kill-rule clause 1 (median close6 < 0.5 => wrong): median 0.72 -> does not fire` on the 4 episodes with R+6h known
(values -0.34, +0.56, +0.88, +1.06; one of the four, the 12-29 gold, widened to -0.130 at +6 h before closing by +24 h). Clause 2 (mean net of fee positive) is NOT evaluated: it needs a fill rule and this note has none.
Rough pace, not a forecast: D2 found 4 independent groups in 10.8 recorded days, so 10 would need about 16 more days if the rate held; D1 found 1.

**Reading of the earlier count.** BARRIER-511 and the 12-29 convergence note counted "episodes" by |R| >= 0.10 alone (gold 12-24, gold 12-29 18:42Z, silver 12-29): that is a different, easier rule than "stale >= 3 h and |R| >= 0.08". Under the stale rule as written
only the silver case counts (D1), or four groups with the flicker allowed (D2). The 12-24 gold and 12-29 gold residuals are not stale under D1: their books requoted within the 3 h.

## RESULTS, part 2: model() against the driftless fair (`research/notes/p5-model-vs-driftless-2026-12-30.out.txt`)
Bot file hash 6ce0174edc26fd95 = the roster hash; params: no roster params, overrides.json `min_edge 0.075`, everything else the file's defaults (vol_mult 1.1, vol_w 0.3, vol_unc 0.25, vol_floor 0.12, band_buf 0.01, take_gap 0.01, stop_gap 0.15).
`model()` reproduced the recorded `fair` of all four buys to 4 decimals (`REPRODUCED` x4), so the reconstruction of its inputs is faithful.

| fill | model lo / mid / hi | driftless F, same ref | mid - F | lo - F | edge booked (gross) | tag edge (net of fee) | driftless at same ref, gross / net of fee | driftless at previous frame's ref, gross / net |
|---|---|---|---|---|---|---|---|---|
| 12-24 06:33Z gold 3500V3850, 10 NO at 0.38 | 0.5410 (a point) | 0.5410 | 0.0000 | 0.0000 | +7.9c | 6.2c | +7.9c / +6.2c | +6.1c / +4.4c |
| 12-29 15:37Z silver 40V45, 20 YES at 0.53 | 0.6328 | 0.6328 | 0.0000 | 0.0000 | +10.3c | 8.5c | +10.3c / +8.5c | +4.7c / +2.9c |
| 12-29 17:41Z gold 3500V3850, 5 YES at 0.75 | 0.8414 | 0.8414 | 0.0000 | 0.0000 | +9.1c | 7.8c | +9.1c / +7.7c | +8.2c / +6.8c |
| 12-30 10:03Z WTI 76V83, 41 YES at 0.71 | 0.8457 | 0.8457 | 0.0000 | 0.0000 | +13.6c | 12.1c | +13.6c / +12.1c | +6.2c / +4.8c |

(The fifth fill is the 12-28 sell of the gold NO.)

1. **The vol band does not understate the fair by 2 to 3c now: it understates it by 0.0000.** Every race rung listed (gold, silver, WTI) closes in 2027 (T = 365 to 367 days; the tickers say DEC27). Volatility enters `model()` only through the deadline term (the chance the walk leaves the band before the close);
   with vol_eff 0.18 to 0.34 that chance is 1.000000 (printed as `P(leave the band before the close)`), the band 0.75 vol to 1.25 vol collapses to one number, and that number is F = ln(U/S)/ln(U/L) to 4 decimals at every fill, at the 09:32Z and 10:03Z frames around the trader's 09:50Z (silver 0.7629 and 0.7734, gold 0.8485 and 0.8559: the trader's 0.779 and 0.857 at the connector's ref are the same formula at a slightly different S), and at the latest frame (silver 0.8914, gold 3490V3700 0.8195).
   The exit test therefore gives the same answer on either fair.
2. **When it would matter** (the formula, not data; the ILLUSTRATION block): at the fills' S and vol, gold mid - F is -0.03c at 240 days to the close, -0.14c at 180, -0.67c at 120, -1.5c at 90 (lo - F -2.9c) and -3.4c at 60 days (lo -6.4c); silver -0.01c at 120 days, -0.08c at 90, -0.6c at 60 and -4.3c at 30 days (lo -8.3c). So a 2 to 3c understatement is a feature of the last two or three months before a close, and its sign is a lower model fair (no exit by the close pays NO, per the rule "hits $3,500 before $3,850 in the period from listing until Dec 30, 2027"), not a bias in the vol input.
3. **The booked edge equals the driftless edge when both use the bot's own ref; the difference to a quote-paired edge is the perp's move in the half hour before the fill, not the model.** With the previous frame's ref (the study protocol) the edges are 1 to 7c smaller: silver 10.3c to 4.7c (the ref went 42.044 to 41.768 over that half hour while the book sat at 0.52/0.53), WTI 13.6c to 6.2c (77.54 to 77.04), gold 9.1c to 8.2c, the 12-24 gold NO 7.9c to 6.1c.
   The post-fix frames carry a ref 1 to 112 s OLDER than the frame (`age vs frame ts` in the out file), so the same-frame pairing is what the live bot really saw; the 12-24 frame predates `ref_ts` (and the perp-clock fix), so its same-frame ref may be newer than its quote. Both columns are printed; the half-hour-earlier ref is the conservative one.
   Net of the fee (about 1.4 to 1.8c a contract) the fills' decision edges (tags) were 6.2c, 8.5c, 7.8c and 12.1c against `min_edge` 0.06 (12-24) and 0.075 (later).
4. **Found on the way (not asked, same file):** (i) at the latest frame `model()` returns None for gold 3500V3850 (S 3527.00 against L x 1.01 = 3535.00) and WTI 76V83 (S 76.65 against 76.76): inside `band_buf` 1% of a barrier. `on_tick` then `continue`s for a held position, so the exit rule is not evaluated for 2 of the 3 positions (5 gold YES at 0.75 with bid 0.86, 41 WTI YES at 0.71 with bid 0.79); on the driftless F (0.9194, 0.9033) the rule would not fire either. Silver 40V45 is evaluated (S 40.51 against 40.40; F = model = 0.8914, bid 0.84, does not fire).
   (ii) `parse_race` returns None for any rung whose barrier is written with a `D` (39D5V44D25, 40D25V43D5, 41V42D75 silver; 78D5V80D5 WTI): the bot cannot price or trade those four rungs. Both are in the out file; neither changes the answer to the trader's question.

## Caveats
- **n_eff.** Nothing here settles before 2027, so no edge is claimed. The count toward BARRIER-511's 10 independent episodes is 1 under the pre-registered headline and 3 to 4 under the tolerant D2 (which I defined knowing the silver case); the fills' mark-to-bid gains are quote catch-up, not outcomes.
- **One metals factor, one 11-day window, one WTI episode.** of the 5 D2 episodes, 3 are metals starting within 9.2 h of each other (12-29 17:10Z to 12-30 02:23Z), 1 is gold on 12-24 and 1 is WTI, a frame old (R+2h unknown). Gold and silver books look like one maker's, so this is one factor, not four.
- **30-minute frames.** Lengths carry a 0 to 31 min uncertainty and the cause of an end (TRADE against REQUOTE) is read from cumulative volume between two frames: a trade and an unrelated requote in the same interval are both labelled TRADE. The two-minute step rows (12-29 19Z on) confirm the two TRADE ends and show nothing for the three REQUOTE ones.
- **F is the driftless martingale on the perp ref, not the settlement feed** (Pyth one-minute candle closes). The 12-25 M1 note put the basis at about 1.2c on NO edges; not re-measured here. `R` is a gap to a model, not a mispricing.
- **Frames:** the existing script's kept-frame rules (previous perp ref present and under 3 h old when `ref_ts` exists, S inside the band, two-sided, spread <= 0.15); spread-wide rungs (e.g. gold 3525V3675 0.15/0.97) are never kept. No episode has a frozen ref.
- `perp_bars.json` is read as of today, cut at the fill's ts; the last (current-slot) bar may have been finalised after the fill, which cannot move a 2027-close fair and moves vol0 by well under 0.001.
- Not done: KXWHEN* rungs; the kill rule's net-of-fee clause; a fill rule for a stale-book taker; the +24 h value of the 12-30 episodes (data end 12-30 18:46Z).

## What would falsify the lead
BARRIER-511's kill rule on 10 independent episodes (median 6 h residual change below half the start residual, or a non-positive mean net of fee). Earlier warnings, from this list: (i) if most of the next episodes end by a requote with no trade that does not move toward F (3 of 5 here, one moving away),
the "maker re-prices only after a trade" mechanism is wrong and a stale book is not a signal; (ii) if the residual closes by the perp coming back to the book instead of the book going to F, buying toward F is chasing a number that reverts (1 of 5 here, for one frame); (iii) if the episodes keep arriving only on gold and silver within one day of each other, n_eff stays near 1 per week; (iv) a 6 h closure above one half on D1 alone is n = 1.

## Reproduce
```
cd /home/claude/kalshi-capital
python3 -I research/notes/code/p5_stale_episodes_2026_12_30.py > research/notes/p5-stale-episodes-2026-12-30.out.txt
python3 -I research/notes/code/p5_model_vs_driftless_2026_12_30.py > research/notes/p5-model-vs-driftless-2026-12-30.out.txt
```
Each takes about 12 s and ran byte-identically twice (sha256 `781aae555bdd6fcbc4688b71223a3a736dfba9049ac702e6500a21e95e8c1ea8` for the episode out file, `900c66747cb44b77c6ae06ee20fac20d15187bb6bcf3fe1d414e37b7158c1f04` for the model one). Both read frames only up to ts 1798656400 (12-30 18:46Z), so a later `sync_data.sh` does not change them; the first script runs the existing convergence script with `runpy` and stops if its rows are not reproduced.
