---
id: LADDERFAIR-105
title: Brent ladders - fair on a basis-calibrated level (perp ref minus the trailing ladder offset), plus trading-time vol
family: ladderfair
desk: P1
mandate: P1
author: "quant P1 subagent, 2026-12-22"
status: gated
claimed_by: null
created: 2026-12-22
---

## Hypothesis
P1-02 (`p1_brent_tenor_arb`) centres every KXBRENTD/KXBRENTW rung on the Brent perp's `ref / cs`. The ladders settle on the Pyth Brent 1-minute candle close at 5:00 PM ET, and the perp's reference index is not that series (probably a different contract month: unverified). In the ledger the ladder's implied centre sat below the perp ref on every one of the open-perp snapshots, so the bot's logged edge (+0.13 per contract at fill, realised about -0.23 on the one settled daily) was a basis, not a mispricing. The mutants subtract a trailing, ladder-derived basis from the level, so any edge that remains has to come from the perp having moved since the ladder last repriced, or from vol and term structure.

- `p1_brent_tenor_arb_m1.py`: ONE change inside the EVOLVE-BLOCK: `spot = ref/cs - median(last N basis observations)`, where an observation is (perp ref - ladder-implied centre) read from the Brent ladders the bot saw on a tick when the perp was open. The current tick is excluded from the median (stored after use). No history, no trade (no fallback to the raw ref). Funnel counters in `ctx.memory`.
- `p1_brent_tenor_arb_m2.py`: m1 plus a second, independent change, the EWMA vol on trading-time bars only (flat bars and the step after a flat run are dropped, as in P1-03's m1). Built separately because the vol input and the level input are separate defects: the desk's own re-pricing at independent vols left the parent's logged edge intact (note 2026-12-21), so vol is not what drove it.

Verdict in one line: **no edge is demonstrated after removing the basis.** The mutants run, pass the gate and lose their stated edge (stated about +5c per contract, realised mid-markout about 0 to -2c); read the numbers below before seating anything.

## Mechanism (why the edge exists and who is on the other side)
The part that is measured: the offset. Open-perp snapshots only, ref/cs minus the interpolated strike where the YES mid crosses 0.5 (`research/notes/brent_basis_leadlag_2026_12_22.py`, `data/snaps`):

| event | open-perp snapshots | mean | median | min | max | sd |
|---|---|---|---|---|---|---|
| KXBRENTD, 12-21 close (settled) | 45 | 0.688 | 0.697 | 0.474 | 1.010 | 0.116 |
| KXBRENTD, 12-22 close | 27 | 0.631 | 0.635 | 0.500 | 0.886 | 0.073 |
| KXBRENTW, 12-24 close | 49 | 0.741 | 0.714 | 0.528 | 1.157 | 0.131 |
| KXWTI daily 12-21 / 12-22 (control) | 44 / 49 | -0.004 / +0.015 | 0.023 / 0.020 | -0.261 / -0.314 | 0.129 / 0.353 | 0.094 (pair sample, pooled) |

The offset is not constant: on the settled daily the mean of the first 10 open snapshots is 0.820 and of the last 10 is 0.575. The 45 closed-perp snapshots in which the same daily has a centre (weekend and the daily break, ref frozen or stale) show a gap of 1.09-1.39: that is a stale ref, and the mutants never learn from a closed perp.
The settled daily: rungs 88 YES, 89 / 89.5 / 90 NO (settled.json) while the ref read 89.40 on the last open snapshot (21:47Z) and the ladder centre was 88.75: the ladder was right.

The part that is a hypothesis: who pays. The only counterparty story left once the basis is gone is a ladder that has not repriced after a perp move (slow quotes, anchored retail). Measured, not assumed, in section "Lead-lag" below: for Brent it is weak.

## Markets and data
- KXBRENTD, KXBRENTW (settle: Pyth Brent 1-minute close, 5:00 PM ET), perp KXBRENTFUTURE (`ref`, `cs`, `open`), `ctx.perp_hist` 30-min `ref` bars for vol.
- Clock: slow (30 min), as the parent. The bot's memory carries the basis history; ladder frames from `ctx.hist` are not used.
- Basis rules in code: learn only when `q.open`, bid/ask valid, spread and mid-ref guards pass and the 2-min tape ref is not frozen (frozen = at least 6 tape rows in the last 25 min all identical; not exercised by the replay, whose tape has one row per 30 min, unit-checked with a stub); window N=12 observations (BAND 6-48), at least 6 needed (BAND 4-24), observations older than 36 h dropped (so a weekend closure clears it and the bot re-learns after the reopen), an event is used only with at least 0.5 h to close and a bracket of at most 2.0 USD between two rungs quoted within 0.08; the observation is the median over the events that have a centre; a tick whose reading differs from the trailing median by more than 1.0 USD (BAND 0.3-1.5) is a `basis_jump`: the reading is learned (so a regime change heals) but nothing trades.
- `ctx.memory` (about 600 bytes): `f` cumulative funnel (`ticks`, `open`, `learned`, `cand`, `orders` = orders SENT, `skip{perp_closed, perp_noref, perp_nobook, perp_spread, perp_ref_gap, perp_stale, warmup, no_centre, basis_jump}`, `rx{time_quote, gap, no_edge, capped, size0}` rung-level reasons), `last` (ref, obs, trail, n, why, cand, orders), `b` the basis window. The log line each tick is `basis <obs> trail <trail> cand <n> orders <n>`.

## Model
level = ref/cs - trail; fair = parent's `prob` (driftless lognormal at vol x (1 +- 0.15) averaged); everything else (ranking, Kelly sizing, exits at bid >= fair - 1.2c, arb scan, 40% delta hedge capped at `hedge_max_usd`) is the parent's. The hedge was left alone as instructed: the perp hedge is capped at a fixed dollar amount ($800 x size multiplier) and, per the desk book of 2026-12-21 (not recomputed here), covers only 8-10% of the ladder's delta, so the book is a net long-delta ladder position with a token hedge.
Cost of the choice: the centre is the median (0.5 crossing) and `prob_above` is a median-corrected lognormal, so the level is understated by 0.5 x level x sd^2 (about 0.01 USD at one day, 0.03 at three days): below 0.3c of probability, left uncorrected.

## Lead-lag: does the ladder centre trail the perp? (`research/notes/brent_basis_leadlag_2026_12_22.py` and `.out.txt`)
y = next-snapshot change in the ladder centre; x = ref - centre - trailing median basis (N=12 previous same-event open-perp observations, at least 6). Pairs: perp open at both snapshots, at most 45 min apart, later one at least 90 min before the event's close. 97 snapshots (about 49 hours, 49 of them with the perp open). **Pairs overlap**: consecutive 30-min pairs share a snapshot, x has lag-1 autocorrelation 0.18-0.41 and the two daily events and the weekly overlap in time, so n is the number of pairs, not independent observations, and the OLS t-stats are too large. Newey-West (4 lags, within event) t is shown beside them; none of it is a p-value.

| ladder | n | slope b | t OLS | t NW(4) | R^2 | B: slope with the perp's own move controlled (t NW) | C: slope on the PREVIOUS x (n, b, t NW, R^2) |
|---|---|---|---|---|---|---|---|
| Brent daily KXBRENTD | 52 | 0.914 | 2.67 | 2.12 | 0.125 | 0.672 (7.94) | 49, 0.301, 1.13, 0.014 |
| Brent weekly KXBRENTW | 38 | 0.568 | 1.66 | 1.56 | 0.071 | 0.552 (5.30) | 36, 0.303, 1.58, 0.021 |
| Brent D+W pooled | 90 | 0.733 | 3.07 | 2.49 | 0.096 | 0.609 (8.44) | 85, 0.303, 1.87, 0.017 |
| WTI daily KXWTI (2 events) | 75 | 0.868 | 4.96 | 4.45 | 0.252 | 0.668 (7.48) | 71, 0.544, 3.87, 0.100 |
| WTI weekly KXWTIW | 0 | | | | | | no centre: only 3-4 `between` buckets, about 0.3 of probability mass |

- A (the question as asked): positive slopes, the centre moves toward the perp by about 0.6-0.9 of the gap per half hour; Brent pooled t(NW) 2.5, daily 2.1, weekly 1.6.
- A is partly mechanical. The centre is read from noisy quotes; noise in centre_t sits in x_t with a minus sign and in y_t with a plus sign, so A is positive even for a ladder that never lags (errors-in-variables). C uses the previous snapshot's x, which shares no snapshot with y: the Brent slope falls to 0.30 with t(NW) 1.1-1.9 and R^2 0.02. The Brent lag is therefore **not established**; WTI daily survives C (b 0.54, t(NW) 3.9, R^2 0.10, two events). The WTI sensitivity that drops pairs from 17:30Z on the settle date (the rules text is an exchange settlement, desk notes infer 19:30Z; unverified) gives n=67, b 0.898, t(NW) 3.92, C 0.620 (t(NW) 4.50).
- B: c (coefficient on the perp's own same-half-hour move) is 0.96 Brent, 0.84 WTI: the ladder follows the perp's move within the half hour almost one for one, which is why a perp-anchored fair has so little to harvest.
- Scale: sd(x) is 0.068 (daily), 0.084 (weekly), 0.098 (WTI) USD. A digital at the centre moves 0.399/sigma_T per USD: 2.8c per 0.1 USD with a day to go (sigma_T about 1.4), 8c per 0.1 USD with 3 h to go. After the 1.75c fee, 1-2c of half-spread and the 3.5c margin a centre-rung entry needs |x| of about 0.2 USD, 2-3 sd of a series that is mostly noise.

## Expected edge net of fees and spread, and capacity
Taker fee 0.07 x p x (1-p) per contract (1.75c at p = 0.5, 0.33c at p = 0.95), spread 1-2c, margin 3.5c. Ladder books hold about 1k contracts of 24 h volume (CROSSTENOR-102), the bot sizes $80 per rung ($600 book): capacity is not the constraint, a verified edge is. On the evidence below the expected edge after removing the basis is 0 within noise (mid-markout +0.4c to -1.9c per contract on 7-12 fills, 2 subjects).

## Backtest numbers (all of them; every run is in `research/notes/brent_basis_backtests_2026_12_22.out.txt` and `brent_basis_replay_2026_12_22.out.txt`)
Gate: full `scripts/admit.py` SHIP for both files on the first full run (m1 `--parent` m2's path, m2 `--parent` m1's path: m1 and m2 are 0.996 similar, each is 0.76 similar to the parent). Smoke (m1) fills 58 / 101 / 99, pnl +41 / +93 / -49; (m2) 47 / 101 / 94, +83 / +144 / -42: the sim is plumbing only.

**Caveat that changes the reading.** The ledger snapshots store the YES book sizes (`ybs`, `yas`) but not `nbs`/`nas`. A NO ask is the resting YES bid, so size = `ybs`, but the paper broker sees zero displayed size and never fills a NO buy in `scripts/backtest.py` snaps mode. The mutants send mostly NO orders (m1: 18 YES and 155 NO buy orders over the replay; m2: 9 YES, 99 NO), so the official snaps numbers below count only the YES entries. The replay script runs both versions; "NO sizes rebuilt" is what the bot would see live if the live book carries both sides (live P1-02 has 28 YES and 2 NO buys in `data/fills`; whether live shows NO sizes is unverified).

`scripts/backtest.py`, snaps (97 steps, 12-19 23:36Z to 12-22 00:52Z; candles mode has no ladder markets and shows 0 fills for the parent and both mutants; sim is plumbing). The split is at the midpoint, 12-21 00:14Z: the perp reopened at 22:59Z, so the in-sample half holds the weekend and warm-up and the whole result is the out-of-sample half. P&L includes unsettled marks at the bid (the weekly and the 12-22 daily are open).

| run | snaps P&L | fills (perp) | fees | out-of-sample half | edge@fill (engine) |
|---|---|---|---|---|---|
| parent P1-02 | -64.36 | 45 (2) | 20.04 | -38.00, 34 fills | 0.0796 |
| m1 default | -3.28 | 23 (2) | 4.94 | -3.28, 23 fills | 0.0131 |
| m1 variant 1: basis_n 24 | -4.09 | 21 (2) | 4.55 | -4.09, 21 | 0.0123 |
| m1 variant 2: margin 0.06 | +4.88 | 10 (0) | 0.83 | +4.88, 10 | 0.0755 |
| m1 variant 3: min_hours 2.0 | -3.28 | 23 (2) | 4.94 | identical to default | 0.0131 |
| m2 default | +10.50 | 11 (1) | 2.49 | +10.50, 11 | 0.0224 |
| m2 variant 1: basis_n 24 | +9.70 | 8 (1) | 2.35 | +9.70, 8 | 0.0219 |
| m2 variant 2: margin 0.06 | 0.00 | 0 | 0 | 0 fills | - |
| m2 variant 3: min_hours 2.0 | +10.50 | 11 (1) | 2.49 | identical to default | 0.0224 |

Three variant definitions (basis_n 24, margin 0.06, min_hours 2.0), each run on both files: six runs, all listed. None was chosen after the fact; no other variant was run.

Replay with independent scoring (`brent_basis_replay_2026_12_22.py`; per contract, lot-weighted; ladder buys only; markouts are the held token's mid at the first snapshot at least 30 min later, before fee; `real` = settled payoff minus price and fee on rungs whose result is known, where rungs of the settled daily not in settled.json are inferred by monotonicity from the 88 YES / 89 NO pair):

| run (snapshots as recorded) | ladder buys / lots | stated | mid +30 min | bid +30 min after fee | real (fills / lots) |
|---|---|---|---|---|---|
| parent | 26 / 1469 | +0.1285 | -0.0307 | -0.0533 | -0.2317 (9 / 782) |
| m1 | 12 / 364 | +0.0519 | -0.0188 | -0.0415 | +0.1008 (6 / 25) |
| m2 | 7 / 286 | +0.0500 | +0.0040 | -0.0227 | +0.1427 (3 / 11) |

| run (NO sizes rebuilt) | ladder buys / lots | stated | mid +30 min | bid +30 min after fee | real (fills / lots) |
|---|---|---|---|---|---|
| parent | 29 / 1677 | +0.1120 | -0.0221 | -0.0435 | -0.2317 (9 / 782) |
| m1 default | 30 / 891 | +0.0567 | -0.0143 | -0.0364 | +0.0630 (15 / 181) |
| m1 basis_n 24 | 31 / 784 | +0.0582 | -0.0115 | -0.0338 | -0.0440 (15 / 91) |
| m1 margin 0.06 | 14 / 253 | +0.0782 | +0.0057 | -0.0185 | -0.1131 (9 / 49) |
| m1 min_hours 2.0 | 29 / 889 | +0.0565 | -0.0137 | -0.0358 | +0.0630 (15 / 181) |
| m2 default | 22 / 525 | +0.0536 | +0.0024 | -0.0221 | -0.2549 (11 / 67) |
| m2 basis_n 24 | 19 / 513 | +0.0541 | +0.0019 | -0.0228 | -0.2837 (10 / 63) |
| m2 margin 0.06 | 9 / 62 | +0.0930 | -0.0179 | -0.0426 | -0.3590 (6 / 52) |
| m2 min_hours 2.0 | 22 / 525 | +0.0536 | +0.0024 | -0.0221 | -0.2549 (11 / 67) |

What the replay shows:
- The parent's stated edge reproduces (+0.1285 against the engine's +0.133 and a realised -0.2317 against -0.238): the replay is faithful to the live failure. Re-pricing its fills with the level moved to the same tick's ladder centre (trading-time vol 0.2815) gives -0.047 per contract: the basis is the whole edge. 83-84% of its lots are within one sd of the level (the 89 / 89.5 / 90 rungs bought YES).
- Removing the basis removes those trades. m1's recorded-snaps buys are deep in the money (33% of lots within 1 sd rebuilt, 23% recorded; m2 2% to 12%): YES at 0.75-0.95 on rungs 1.2-2.7 sd below the level, priced by a flat-vol lognormal at 0.25-0.30 against a ladder that charges a wing premium. Re-priced at the ladder's own at-the-money implied vol m1's edge is -0.3c (recorded) / -0.8c (rebuilt); m2's stays +4.6c / +4.2c, which is the wing-versus-flat-vol gap, not the perp moving. Mid-markouts do not pay it: m1 -1.9c / -1.4c, m2 +0.4c / +0.2c against a stated +5c.
- With NO sizes rebuilt, m2 buys NO on the daily at 87-88 strikes on a level that sat 0.2 USD under the ladder because the basis was falling (the trailing median of 0.79-0.82 lagged an observed 0.57-0.61 that morning) and the daily settled in [88, 89): `real` -0.25 per contract over 11 settled-known fills (67 lots). That is the failure mode of a trailing offset that drifts, in the data, not in theory. m1 happens to be +0.06 (15 fills, 181 lots) on the same ticks; these are single-day outcomes of one settled subject and prove nothing in either direction.
- Whatever the vol, the weekly and the 12-22 daily are open. Two subjects (the settled daily and the weekly) carry most of the lots.

## The CRO replay (LESSONS.md Batch 1, rule 2): entries, gates, earliest fill
Replayed through the real runner on the 97 recorded frames, empty memory at the first frame, perp bars as the live engine holds them (30-min bars from 12-19 23:30Z; the sandbox rebuilds them from the same frames), `ctx.hist` not used by the mutants.
- Gate counts, m1 as recorded: 97 ticks = 48 perp closed (weekend, break) + 7 warm-up + 41 trade + 1 no-edge. Rung-sides seen over the run: 1,515 below margin, 533 inside `min_hours` or unquoted, 62 over the per-event cap, 18 sized to zero; 253 candidates, 173 orders sent (18 YES, 155 NO), 12 ladder buys filled (364 lots, $313.69), 9 exits, 2 perp hedge fills, fees $4.94. m2: 48 closed + 7 warm-up + 34 trade + 8 no-edge; 131 candidates, 108 orders (9 YES, 99 NO), 7 buys filled (286 lots, $251.45), 3 exits, 1 hedge fill, fees $2.49. NO sizes rebuilt: m1 30 buys / 891 lots / $723.98 / 22 exits / 9 perp fills; m2 22 buys / 525 lots / $447.59 / 17 exits / 5 perp fills.
- Earliest tick it can fill: warm-up needs 6 stored observations, the first observation exists on the second open tick (the first open snapshot, 12-20 22:59Z, had no bracketed centre), so the first tick that can trade is the 8th open tick, 12-21 02:51Z, 3 h 52 min after the first open snapshot: m1's first fill. m2's first fill is 12-21 05:55Z recorded (14th open tick; its trading-time vol needs 5 active bars before it leaves the 0.30 fallback) and 03:22Z rebuilt (9th). A weekend clears the memory (36 h age cut), so every Monday-Sunday reopen costs about 4 h of idle, and a restart after any pause costs the same.
- The parent, same frames: first buy 12-20 22:59Z (the first open snapshot), 26 buys / 1,469 lots recorded.

## Kill condition (pre-declared)
Bot (whichever of m1 / m2 is ever seated): after 30 fills or 14 days, realised edge at settlement below +1c per contract; or fewer than 10 fills in 14 days (then it is only a filter); or two consecutive settled dailies whose ladder-vs-ref offset on the last open snapshot differs from the trailing median by more than 0.3 USD. Idea: dead if the next three settled Brent dailies show an offset under 0.15 USD (the basis was transient), or one that changes sign, or a day-to-day sd above 0.3 USD (a trailing median cannot track it).

## Risks and failure modes
- The basis rests on one settled Brent daily (88 YES / 89 NO) and about 49 open hours. The offset has been 0.47-1.16 (daily sd 0.07-0.13) and fell by about 0.25 inside the settled day (first ten open snapshots 0.820, last ten 0.575): a trailing median lags a drifting offset, and a bot that trades the deviation trades its own lag. The cause (a different contract month, a different feed, a Pyth-versus-ICE gap) is unverified; if it is the contract month the offset will change at the Brent expiry and roll, which a 36 h window will take hours to relearn (`basis_jump` blocks trades above a 1.0 USD move).
- "Ladder restated": the level is `ref - trail`, the ladder's own centre history, so the fair is partly the ladder's past; the edge can only be the deviation of the current basis from its trailing median (sd(x) 0.07-0.10 USD), which is mostly measurement noise (section Lead-lag, A versus C).
- The entries that remain are deep-in-the-money favourites priced from a flat-vol lognormal (wing versus smile), the "sold tail" pattern of LESSONS P1-01 and P6-01 in reverse: a quiet day pays and validates nothing. The vol floor (0.25) and the 0.30 fallback still bind in m1.
- Replay gap: NO buys do not fill in the recorded-snapshot backtest; live NO sizes unverified. Orders sent are not fills (the funnel counts orders sent).
- Hedge: unchanged. Fixed-dollar cap, 8-10% of delta per the desk note (not recomputed); the mutants hold YES favourites on the weekly through a settle with a token hedge.
- Entry near the reopen (the ladder may be stale after the break) is allowed once warm; not tested live.
- Tiny sample: 7-30 fills, 2 subjects, one day of open-perp data; the split puts nothing in-sample.
- Snapshots drop markets with zero 24 h volume, so the rung set varies by tick and brackets sometimes vanish (`no_centre`).

## Sources (each opened by the author; the reviewer opens them again)
- [P1 desk book 2026-12-21](../../pods/P1/desk/2026-12-21.md) - the trader's finding: perp ref about 0.67 USD above the ladder centre, 68% of lots on the 0.25 vol floor, hedge capped at $800 and covering 8-10% of delta.
- [LESSONS.md Batch 1](../../LESSONS.md) - rules 1-3 (independent vol re-price, replay on recorded frames with funnel counts, funnel counters every tick) and the P3-01 basis lesson.
- [STRATEGY_GUIDE.md](../../STRATEGY_GUIDE.md) - SDK, perps, the ladderfair cookbook entry ("basis between them is a risk, not an edge").
- [CROSSTENOR-102](CROSSTENOR-102.md) - the parent idea (arb scan, hedge, guards).
- [crude-vol-term-structure-2026-12-20.md](../notes/crude-vol-term-structure-2026-12-20.md) - the earlier (closed-perp) measurement of the Brent centre below the ref; Brent 14d / 7d realised 31.1% / 25.2%.
- `data/meta/settled.json`, `data/meta/rules.json` (KXBRENTD: "close price of the 1-minute candlestick ... 5:00 PM EST"; KXWTI: "daily settlement price for WTI crude oil (February 2027 contract)"), `data/meta/perp_bars.json`, `data/snaps/*/*.json.gz` - read in this session by `research/notes/brent_basis_leadlag_2026_12_22.py` and `brent_basis_replay_2026_12_22.py`.
