# P7: do the daily ladders lag a perp jump? 102 independent 1.5%+ jumps on six commodities, 2026-09-10 .. 2026-12-30 (2026-12-31)

Desk P7 quant (subagent). Paper money, default readers only (markets closing on or after 2026-08-22; no hold-out argument anywhere, `data/meta/panel/history/` never opened, no account tool). The copper jump of 2026-12-31 02:27-03:29Z is NOT in the sample (the last perp candle held ends 2026-12-31 01:00Z): this note is the other jumps.

## Answer in 5 lines
1. **VERDICT: NULL. The daily ladder does not lag a perp jump at hourly resolution, and a taker who buys what a lognormal around the perp's new level prices 3c+ better than the ask LOSES or earns nothing: 0 of 20 pre-registered cells holds (best t +1.17, none near the 3.02 bar), primary cell J 1.5%, 1 h after: -0.73c (variant A, t -0.20) / -4.39c (variant B, t -1.32) on 45 close days, 95-96 bets, ~1,040 rungs, 25-29 losing days.**
2. **Jumps:** 234 independent jumps of >= 1.5% across nine perps (454 qualifying hours); 146 are on the six with a daily ladder; 118 have a next daily ladder settling within 24 h; **102 have a ladder centre fitted one hour after, 100 also a basis before the move.** Copper: 19 qualifying hours, 15 independent, 10 with a ladder (the only copper sample: 10, not 20+).
3. **The ladder is already there in the jump hour:** the closing quote of the hour in which the move ends has moved 0.94 of the perp's move (sum of centre moves / sum of perp moves, 100 jumps; median per jump 0.96; at least half the move in 99 of 100). Paired with the previous hour's perp, the basis-adjusted lag is +10 bp one hour after (s.e. 9, median +11) against a median jump of 177 bp; 53 of 102 are within 0.5% of the perp one frame after, 89 of 102 within 6 h, but the no-jump rate for the same test is only 0.83 copper / 0.95 gold / 0.91 silver / 0.63 WTI / 0.38 Brent / 0.07 natgas, so it is the basis noise, not a lag, that keeps the rest outside.
4. **The model is wrong on the rungs it picks:** in the primary cell it claims +13.9c a rung (before the fee) and realises -6.4c a rung (rung-weighted); the same rule on 3,969 no-jump entries 24 h before settle loses -1.45c / -1.62c over 74 close days (t -1.15 / -1.92). Jumps add nothing to it.
5. **Power:** the daily sd is about 22-25c, so 45 close days detect an edge only above about +11c a contract (t 3.02). A true edge of 2-5c is not excluded by this sample; one of 10c or more is.

## 1. Census (part 1; `research/notes/p7-perp-jump-census.out.txt`)
Move = close-to-close log return over 1 h or 2 h from CONSECUTIVE hourly candles (`panel.perp_candles`, ts = candle end). **How closures and reopens were separated:** a venue closure (weekend, the Thursday break, a holiday, a daily pause) is a hole in the ts sequence, and a move is defined only when every hourly candle in its window exists, so no move crosses a closure; flat candles (o = h = l = c, no trade) are dropped before that (copper 0, aluminium 20, gold 7, silver 4, WTI 1, Brent 3, HHGAS 2, platinum 1, palladium 3), so they are holes too. The reopen move itself (last close before a hole to first close after) is counted apart and EXCLUDED: >= 1.5%: copper 1, gold 1, silver 1, Brent 1, HHGAS 6, platinum 1, palladium 3, aluminium 0, WTI 0. Independent = single linkage: qualifying candle ends within 6 h of the previous one are one jump; the event is its first member (the earliest hour at which the move was >= J), which needs only the past.

| perp | qualifying hours 1.5% | independent 1.5% (up/down) | independent 2.0% | independent 3.0% | daily ladder on file |
|---|---|---|---|---|---|
| copper | 19 | 15 (5/10) | 4 | 2 | KXCOPPERD |
| aluminium | 11 | 8 (2/6) | 0 | 0 | none |
| gold | 16 | 11 (8/3) | 3 | 0 | KXGOLDD |
| silver | 114 | 50 (26/24) | 32 | 11 | KXSILVERD |
| WTI | 55 | 27 (13/14) | 17 | 3 | KXWTI |
| Brent | 16 | 12 (6/6) | 4 | 1 | KXBRENTD |
| natgas HHGAS | 88 | 31 (14/17) | 22 | 8 | KXNATGASD |
| platinum | 55 | 36 (17/19) | 13 | 1 | none (15-minute markets only) |
| palladium | 80 | 44 (20/24) | 19 | 5 | none |

Which of them "fall in a period for which the readers hold ladder quotes" (J = 1.5%, independent): all 234 fall inside 2026-09-10 .. 12-30, a span the readers cover with hourly candle quotes (history frames until 12-19 15Z, recorded frames after); the funnel is by what a daily ladder does on that day:

| perp | independent | next daily ladder on file settling within 24 h | two-sided quote at event+1 h | >= 4 usable rungs (centre fit) | and a centre at the move's start |
|---|---|---|---|---|---|
| copper | 15 | 10 | 10 | 10 | 9 |
| gold | 11 | 8 | 7 | 7 | 7 |
| silver | 50 | 40 | 39 | 38 | 38 |
| WTI | 27 | 26 | 26 | 26 | 26 |
| Brent | 12 | 10 | 10 | 10 | 10 |
| natgas HHGAS | 31 | 24 | 19 | 11 | 10 |
| **six with a ladder** | 146 | 118 | 111 | **102** | **100** |

Why 146 falls to 118: the daily ladders have **no Friday event** (Fridays settle on the weekly), none on holidays, and none on days the readers hold no candles; the next daily on file is then 25 h to 3 days away and is not "the ladder that settles next", so the 24 h cap drops those jumps (the weekly ladders were not tested). 12 of the 102 are in the recorded-frame period (>= 12-19), 90 are on candle closing quotes.

## 2. How fast does the ladder centre follow? (part 2; `p7-perp-jump-lag.out.txt`)
Centre = the driftless-lognormal fit of `p7_coppermon_ladder_study.py` (probit start + Nelder-Mead on rung mids; centre S* = exp(u); rungs two-sided, spread <= 0.10, mid 0.03-0.97, >= 4 of them, mids straddling 0.5, centre inside the strikes, rmse <= 0.10; K + 0.005 for copper). off = 1e4 ln(centre / perp), perp = the candle that ended one hour BEFORE the quote, divided by the contract size. adj_k = sign of the jump x (off at T + k h minus off at the hour the move started): negative = the ladder has not moved with the perp.

| k (h after the event hour T) | n | median adj_k (bp) | mean (s.e.) | t |
|---|---|---|---|---|
| 0 (quote at T, perp at T-1 h) | 99 | +143 | +149 (8) | +17.9 |
| 1 | 99 | +11 | +10 (9) | +1.12 |
| 2 | 93 | +9 | +17 (9) | +2.00 |
| 3 | 87 | +28 | +30 (8) | +3.62 |
| 6 | 48 | +19 | +28 (12) | +2.27 |

(median |move| 177 bp.) The ladder does not trail: it is ahead of the previous hour's perp by the whole move at k = 0 and level with it, or slightly beyond it in the direction of the jump, afterwards (the +30 bp at k = 3 is the ladder staying put while the perp gives a little back; not tested as a trade, post hoc). Medians by underlying are in the output; with 7-38 jumps each none shows a lag: raw median at k = 1 is -11 (copper, n 10), -4 (gold, 7), +3 (silver, 38), -19 (WTI, 26), -25 (Brent, 10), +199 (natgas, 11, basis-contaminated). **Frames to within 0.5% of the perp** (raw |off| <= 50 bp, first k >= 1): median 1; within 1 / 2 / 3 / 6 frames in 53 / 76 / 84 / 89 of 102 (basis-adjusted 44 / 71 / 84 / 90). The share of NON-jump hours that pass the same 50 bp test is copper 0.83, gold 0.95, silver 0.91, WTI 0.63, Brent 0.38, natgas 0.07; the sd of off with no move is 24-68 bp (natgas 429), so the 0.5% test measures the basis noise as much as any lag. Copper alone (10 jumps): median raw off -11 bp at k = 1, converged within 1 / 2 / 3 / 6 frames in 6 / 10 / 10 / 10.

## 3. The test that matters (part 3; `p7-perp-jump-taker.out.txt`; pre-registration sha256 `80c8c33baa5443c4b6040544d4f4afe969c8c32f8f0ba572f488ae2934371638`, written before any outcome was read)
Rule: independent jump >= J; entry at T + k h (k = 1, 2, 3; k = 1 is the first frame whose previous-frame perp is the candle that closed the jump); p = lognormal around the perp level (variant A: price / cs; variant B: A's level x the ladder's basis at the hour the move started), vol = sqrt(mean r^2) of the prior 24 hourly candle returns (jump hour included) x sqrt(trading hours to the settle); buy the side whose ask is more than 3c under p (ask 0.03-0.97, spread <= 0.10), net of the taker fee (`engine.fees.kalshi_fee`, 100 lots) and of the result. One ladder event = one bet (mean of its rungs), events settling on one UTC day = one close day. **20 cells tried** (3 J x 3 k x 2 variants + 2 controls); the primary cell was named before the run (J 1.5%, k = 1).

| cell | entries | bets | rungs | ladder events | close days | net c/contract | t | losing days | worst day | halves |
|---|---|---|---|---|---|---|---|---|---|---|
| **J 1.5% k=1 A** | 99 | 95 | 1045 | 86 | 45 | **-0.73** | -0.20 | 25 | -48.5 | -0.78 / -0.69 |
| **J 1.5% k=1 B** | 99 | 96 | 1029 | 88 | 45 | **-4.39** | -1.32 | 29 | -49.0 | -6.07 / -2.78 |
| J 1.5% k=2 A | 94 | 90 | 952 | 83 | 43 | +3.74 | +0.95 | 20 | -33.0 | -0.30 / +7.60 |
| J 1.5% k=2 B | 94 | 92 | 911 | 84 | 43 | +4.66 | +1.17 | 20 | -34.9 | +6.15 / +3.23 |
| J 1.5% k=3 A | 89 | 86 | 897 | 78 | 40 | -3.67 | -1.37 | 26 | -46.6 | -2.01 / -5.33 |
| J 1.5% k=3 B | 89 | 89 | 894 | 81 | 43 | -0.82 | -0.27 | 23 | -46.6 | +3.13 / -4.59 |
| J 2.0% k=1 A | 53 | 51 | 667 | 49 | 29 | +0.54 | +0.14 | 16 | -30.5 | +7.41 / -5.87 |
| J 2.0% k=1 B | 53 | 53 | 558 | 51 | 29 | -1.47 | -0.41 | 17 | -39.1 | -5.22 / +2.02 |
| J 2.0% k=2 A | 48 | 48 | 559 | 46 | 27 | -1.68 | -0.47 | 14 | -32.0 | -6.72 / +3.00 |
| J 2.0% k=2 B | 48 | 48 | 516 | 46 | 27 | -0.64 | -0.19 | 13 | -30.2 | -4.42 / +2.88 |
| J 2.0% k=3 A | 48 | 48 | 512 | 46 | 27 | +3.30 | +0.99 | 12 | -19.6 | +0.69 / +5.73 |
| J 2.0% k=3 B | 48 | 47 | 479 | 45 | 27 | +0.57 | +0.19 | 11 | -30.1 | -1.73 / +2.71 |
| J 3.0% k=1 A | 16 | 16 | 184 | 16 | 13 | -4.83 | -0.68 | 9 | -38.1 | -7.21 / -2.80 |
| J 3.0% k=1 B | 16 | 16 | 170 | 16 | 13 | -11.26 | -1.86 | 11 | -40.7 | -7.97 / -14.08 |
| J 3.0% k=2 A | 15 | 15 | 139 | 15 | 13 | +1.66 | +0.35 | 7 | -24.9 | -4.43 / +6.88 |
| J 3.0% k=2 B | 15 | 15 | 154 | 15 | 13 | +6.00 | +0.78 | 6 | -38.6 | -4.64 / +15.12 |
| J 3.0% k=3 A | 15 | 15 | 163 | 15 | 13 | -1.08 | -0.15 | 9 | -21.8 | -16.00 / +11.70 |
| J 3.0% k=3 B | 15 | 15 | 164 | 15 | 13 | -4.82 | -0.82 | 9 | -21.7 | -10.22 / -0.20 |
| CONTROL A (no jump, 24 h before settle) | 3969 | 3755 | 31508 | 264 | 74 | -1.45 | -1.15 | 39 | -30.3 | -0.81 / -2.09 |
| CONTROL B | 3969 | 3773 | 31719 | 264 | 74 | -1.62 | -1.92 | 44 | -24.7 | -1.44 / -1.80 |

Readings by the registered rule: J 1.5% k=1: A and B LOSE; J 1.5% k=2: positive, not told apart from luck (t +0.95 / +1.17); J 1.5% k=3: LOSE; J 2.0%: k=1 A +0.54c (t +0.14), B loses; k=2 both lose; k=3 positive, not told apart from luck (t +0.99 / +0.19); **all nine J 3.0% cells have 13 close days: too few, a lead at best** (the best of them, k=2 B, is +6.00c, t +0.78, 6 losing of 13). No cell reaches 20 days with t >= 3.02. The only family of cells with a positive sign in both variants is k = 2 at 1.5% and 3.0%, flanked by negative k = 1 and k = 3 cells in the same sample: that pattern is what 20 draws of noise look like, and I do not claim it.
Descriptive rows of the primary cell (not cells, no verdict taken; 20 rows shown): variant A by underlying: copper +6.23c (7 days), gold -14.75c (7), silver -8.40c (31), WTI +0.14c (23), Brent +16.92c (9), natgas -14.21c (9); variant B: Brent +18.81c, t +2.28 on 9 days, gold -20.05c, t -3.28 on 7 days; by direction (A): up -5.23c, down +0.76c; settle < 6 h +4.32c (27 days), >= 6 h -6.53c (36 days). With six underlyings x two variants shown, a t of 2.3 on 9 days is what to expect by chance.

## Caveats
- **Quotes are hourly CLOSING quotes of Kalshi's candles with sizes 0** (90 of the 102 jumps); nothing says one lot was fillable at yb/ya, and a stale or one-sided close is taken at face value (spread <= 0.10 required). 12 of the 102 jumps are on recorded 30-minute frames, still taken at the hour grid.
- **Pairing:** a quote at hour H uses the candle that ENDED at H-1 h. That is the previous-frame rule, so the test is blind to anything that happens inside the hour; the ladder's k = 0 co-movement (0.94 of the move) says the whole reaction is inside the jump hour, which hourly frames cannot split.
- **Vol includes the jump hour** (as specified), which widens s, hence fewer and milder edges; variant A uses the perp's raw level, so any perp-vs-ladder basis (WTI median +37 bp, Brent -13 bp, copper -22 bp; HHGAS -285 bp with sd of off 429 bp) is read as edge; variant B removes the basis measured at the start of the move, with its own noise (24-68 bp).
- **Sample:** 100 jumps are 45 close days (independent jumps on several underlyings share a day); a day's sd is 22-25c. J 3.0% has 13 days. Aluminium, platinum and palladium have no daily ladder (88 of the 234 jumps are on them and test nothing), Fridays have none (weekly ladders untested), and 12-31's copper jump is not in the data.
- **Closures:** whether a hole in the candles is a venue closure or a recorder outage cannot be told from candles; every hole is treated as a closure (conservative: it removes moves).
- **Two bugs were fixed after the first run, both disclosed:** (a) the copied `fit2` clamps the start s to >= 0.01 before computing u0, which moves the start by ~1.0 in ln units when a daily ladder's total sd is under 1% (gold, silver, Brent in their last hours), so the fits blew up (offsets of 1e4-1e5 bp in the first part-2 run); fixed (u0 from the unclamped s0, floor 0.002) and the centre must lie inside the usable strikes with rmse <= 0.10. This was found before any outcome was read. (b) `open_hours` read every hour-of-week slot not yet seen as closed (h_open = 0 for the September entries, hand-check on silver 09-16 caught it); fixed (unseen slot = open). The first taker output, with bug (b) and after the P&L was visible, is kept as `p7-perp-jump-taker.out.BEFORE-open_hours-fix.txt` (md5 `4fa17b9445a0b8ae76827dfe16344e3a`); its primary cell was A -0.29c (t -0.08) / B -4.86c (t -1.46); no cell changed reading. Not tuned on P&L; the registered cell list was not touched.
- **Hand-check:** `p7_pjump_handcheck.py` recomputes two variant-A entries (Brent 12-28 on recorded frames: 1 rung, +76.79c; silver 09-16 on history frames: 9 rungs, -35.43c) from the raw readers with its own cdf, vol, fee and result code; the library gives the same numbers to the cent.
- Not read: the hold-out, any account tool; no order, no credential; nothing under data/, engine/, fund/, config/, scripts/, tests/ was edited.

## What I could not check
Sub-hour lag (the two-minute fine frames only cover the last 3 h of each ladder and have no matched perp candle here, so a reaction slower than seconds-to-minutes but faster than an hour is invisible); real size and fills at the closing quotes; Fridays (weekly ladders), aluminium, platinum, palladium; whether the copper daily's "rounded to 2 dp" rule (K + 0.005, taken from the copper bot's constant) holds for KXCOPPERD (the connector was not called); that the WTI and Brent perps track the same contract month as their dailies (their medians say ~40 bp and ~-13 bp apart, no more); funding or perp-side trading (this is a ladder test only).

## Verdict line
**NULL: no lag at hourly resolution (the ladder centre has moved 0.94 of a perp jump by the jump hour's closing quote); the 3c-edge taker after a 1.5%+ jump LOSES or breaks even (primary cell -0.73c / -4.39c, 45 close days, 0 of 20 cells reach t 1.2 on 20+ days, J 3.0% has 13 days); too small a sample to exclude a 2-5c edge, large enough to exclude 10c.**

## Files and md5 (each script run twice, identical output)
| file | md5 |
|---|---|
| `research/notes/code/p7_pjump_lib.py` (shared), `p7_pjump_census.py`, `p7_pjump_lag.py`, `p7_pjump_taker.py`, `p7_pjump_handcheck.py` | scripts |
| `research/notes/p7-perp-jump-census.out.txt` | `9a3104982876ef25dfa814f95160d47e` |
| `research/notes/p7-perp-jump-lag.out.txt` | `fe1ecf114f62df693937fad2349a6ff0` |
| `research/notes/p7-perp-jump-taker.out.txt` | `6e7064d8094b6d271255c471ced54120` |
| `research/notes/p7-perp-jump-handcheck.out.txt` | `884ac8f3e3d90d2b4b26d03c11a5094a` |
| `research/notes/p7-perp-jump-ladder-lag-2026-12-31.prereg.txt` | sha256 `80c8c33b...4371638` |
