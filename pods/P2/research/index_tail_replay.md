# p2_index_tail_no — snapshot replay before a seating decision (2026-12-09 ~16:25Z)

Script: `pods/P2/research/replay_p2_index_tail.py` (read-only; runs in ~2 s; `--quiet` hides off-hours rows).
Results file: `pods/P2/research/index_tail_results.json` (Kalshi public `get_market` results, fetched 16:14Z).
The bot's own class runs on engine `Market` objects from every snapshot (39: 12-02 00:09–04:45Z, 12-09 01:36–15:53Z),
equity $5,000 (rookie half of $10k), no positions, empty limits. A classifier of `tail()`'s tests, in code order, is
asserted equal to the bot's own `tail()` result on every rung, so the binding-filter counts are the bot's.

**Data limit (measured):** only **3 snapshots fall in cash hours**, all on 12-09: 14:52Z (09:52 ET), 15:23Z, 15:53Z.
The 12-02 snaps are all 19:09–23:45 ET the previous evening. Every number below rests on those 3 reads and one morning.

## A. Pre-registered rule (≥ 2 anchor rungs ≤ 4c AND ≥ 3 traded tail rungs ≤ 2c)
Anchors = the bot's `ladder_level` points (two-sided, spread ≤ 4c). Tails = the bot's: cheap side 3–12c, ≥ 3 spacings
beyond the ladder level on the cheap side, vol > 0.

| read | S&P 500 (best close) | Nasdaq-100 (best close) |
|---|---|---|
| 14:52Z | fail (H1600: 27 anchors, 1 tail ≤ 2c; H1100/H1200: 0 anchors, no level) | **PASS** (H1100: 60 / 19; H1600: 63 / 7) |
| 15:23Z | **PASS** (H1600: 41 / 7) | fail (H1100: 45 / 0) |
| 15:53Z | **PASS** (H1600: 47 / 4) | **PASS** (H1600: 45 / 4; H1100: 14 / 3) |

6 of 38 cash-hours event-reads pass (5 of 34 inside the bot's 15 min–7 h window). **The literal rule is met**: at the
~15:00Z read by the Nasdaq-100 only, and by both indices at 15:53Z. Off-hours: 9 of 400 event-reads pass.
The S&P ladders closing within 2 h had **no anchors at all** at 09:52 ET (15–20c spreads).

## B. Which guard binds
**Per snapshot (fresh memory), first failing test per rung** (full table in the script output, B1):
- 14:52Z: SPX H1100/H1200 have no level (0 anchors). SPX gets no quotes, because H1600 rungs fail spread > 2c (21) and cheap > 12c (18), and its one 3c rung fails the edge test.
  NDX H1100: 18 pass, 1 neighbour veto. NDX H1600: 6 pass, 1 veto. Result: 8 orders.
- 15:23Z: **0 orders.** SPX/NDX H1100+H1200 have levels but every rung is one-sided or > 2c. Then **max_closes (2) skips
  both H1600 ladders**, including the SPX H1600 that passed the rule (41 / 7). With max_closes counting only closes
  that yield a quote, the same read gives 4 SPX orders (B4 counterfactual).
- 15:53Z: H1100 events are inside stop_min (6 min to close). 9 orders: 4 SPX H1600, 2 NDX H1200, 3 NDX H1600.
- The fee check never binds: fee[2] = 0 on every rung. The neighbour veto bound twice. The inventory cap binds inside a close: subj_frac × $5k = $75
  per subject, so the 4th NDX H1100 quote is cut to 1 lot.

**Level-jump guard (lines 167–170): measured and inferred.** `ctx.tick` advances only on slow ticks. In data/ticks.jsonl
the median slow tick is 1,835 s and there are 15 fast ticks per slow tick. So in wall-clock time:
pull_ticks 10 = **4.6–5.1 h**; fade_ticks 5 = 2.0–2.5 h; fill_window 15 = 7.6 h. The cash session is 6.1 h.
The check runs every fast tick (dt ≈ 120 s), so its threshold is 3 spacings: **15 pts on SPX, 30 pts on NDX per 2 min**.
- Measured: the 30-min snapshot replay never fires it, because the threshold scales to 11.7 spacings at dt = 30 min. Chained run = fresh run, 17 orders, 0 holds.
  The 30-min level moves were NDX +74, +23, +31, +95, +0 pts and SPX −9, +3, +6, +1 pts.
- Inferred (Brownian scaling, Monte Carlo of one session): from the observed NDX moves the 2-min sd is 14.5 pts (n = 5), so
  p = 0.038 per fast tick and 44% per slow tick. NDX is on the book **14% of the session (53 of 365 min)**, and the first pull comes a median 36 min after the open.
  From the ladder's own implied sigma the 2-min sd is 27 pts, so p = 0.27 per fast tick and 99% per slow tick: on the book **2% (7 min)**, first pull at 6 min.
  For SPX the 2-min sd is 1.4–4.9 pts and p ≤ 0.002 per fast tick: on the book 84–100%. **The guard fires on ordinary Nasdaq noise, as P2-01's does,
  and it almost never fires on the S&P.** A 10-pt NDX spacing is 0.04% of the index. A 5-pt SPX spacing is 0.07%.
- Two things make the NDX case worse than the simulation, which checks one ladder per tick. First, every close with a level is checked before the max_closes cut. That is up to 7 ladders
  per index, and their level estimates are noisy: dropping one anchor moves the NDX H1200 level by up to 1.58 spacings.
  Second, line 169 re-arms the hold on every trigger, even while the index is already held.
- move_frac and fade holds did not fire at 30-min granularity. They only step a strike back one tick; they do not pull it.

## C. Every quote (17 orders, 17 markets; fresh run)
NDX (13): YES bids at 0.88–0.91 on strikes 18–53 spacings below the level (cheap side NO at 9–12c), plus one YES bid at
0.96 (H1200 T26580). SPX at 15:53Z: one YES bid at 0.94 (T7145, 25.8 spacings below) and NO bids at 0.94/0.95/0.96 (T7365/7370/7380, 18–21 spacings above).
Hours to close: 1.1–6.1. The bot's fair is exactly 0.8 × y (circular). Edge = 0.2y − 0.5c, so it is positive for every y ≥ 4c,
and y_lo 3c can never quote.

| independent value of the cheap side | y − value, p10/p50/p90 | quotes ≥ 10c from value |
|---|---|---|
| Gaussian on the ladder's anchors (own implied sigma, strike left out) | −1.1 / +1.6 / +3.1c | 0/17 |
| neighbours' log-linear interpolation | +0.5 / +1.0 / +1.9c | 0/17 |
| normal with the observed 2-min sd (n ≤ 5, weak) | +4.0 / +10.6 / +11.6c | 10/17, all in our favour |

By the ladder's own pricing, the quotes sit at value, 1–3c rich for us. By realised moves, the NDX tails are worth
under 1.5c, against the 9–12c we would collect. The whole NDX ladder is priced at about twice the vol that the index realised that morning.

## D. Fills, markouts, settlement
- **Queue ahead at our price: median 40,000 contracts, and 100,000 on NDX H1600.** These are the liquidity provider's walls on every
  NDX rung. Under the broker's 50% rule a fill needs 80k–200k contracts printed at our price. Volume added by the next
  snapshot on the quoted rungs was 10–233 contracts. **No NDX quote can fill.** The SPX upside quotes have only 11–21 lots ahead, but
  those strikes have lifetime volume of 2–3 contracts.
- Of 8 quotes with a next snapshot, volume rose on all 8. The last print was at or through our price on **0**. None of the 17 markets is on the
  episode tape (the recorder keeps the top 150 by vol24), so prints between snapshots are unseen.
- Next-snap markout (y − cheap mid): +4.5 / +5.0 / +5.5c (n = 4, NDX H1600, after the index rallied 95 pts).
- Settled: the 4 NDX H1100 strikes (26500–26540) all finished YES, so **no quoted tail finished in the money**. That would have been
  +9 to +12c per contract had any filled; none could. The other 13 markets settle 17:00Z / 21:00Z: rerun with results added.

## Gate
`python3 scripts/admit.py strategies/p2_maker/p2_index_tail_no.py` gives **SHIP** (clock: fast), hash df7979f627a031b0 (unchanged).
There is one warning: "never traded in three synthetic worlds; confirm the entry conditions occur live". It got 0 fills in all 3 smoke worlds, all 4
PMB episodes and all 3 live episodes (live-2026-12-09 has 4 steps). The gate rewrote `research/gate/p2_index_tail_no.json` (only the `checked` time and timings changed).
`scripts/risk_check.py` ran without a seat: 144 ticks, worst market and subject loss 0, 0 rejects, all correlations null. It never traded.

## Defects (no code changed)
1. **Jump threshold in spacings, not volatility.** `p2_index_tail_no.py:168` uses `jump_spacings * gap`. For NDX, 30 pts is 1.1–2.1 times the 2-min sd.
   Fix: scale the threshold to the ladder's own sigma, e.g. `k * sigma_tau * sqrt(dt / tau)` with k ≈ 4, or else per index.
2. **Holds in slow ticks.** Lines 132, 140, 169, 196 and 202 (and the window at 120) count `ctx.tick`. The docstring (lines 20–24) reads as 2-min ticks.
   Fix: store `ctx.now + seconds` and compare with `ctx.now`. The same unit trap as P2-01 (NOTES 03:30).
3. **The hold re-arms while held** (169) and is checked on every close before the max_closes cut (171). Fix: check jumps only on the ≤ max_closes
   closes that are quoted, and do not extend an existing hold.
4. **max_closes counts closes with a level, not closes with quotes** (171–173). At 15:23Z this skipped the only SPX ladder that passed the rule.
5. **No queue/size awareness.** `tail()` (181–215) joins 40k–100k-lot LP walls. The thesis's fill floor (1,500 contracts) is unreachable on NDX.
6. Fair = 0.8y (211) is circular. y_lo 0.03 (103) is dead, because the edge test at 213 needs y ≥ 4c.

## Assessment
- **Measured:** the rule passes on paper. The bot posts 8–9 quotes on 2 of 3 cash-hours reads, at the ladder's own value. 0 prints reached any of them.
  The NDX quotes sit behind 40k–100k lots. The settled tails all finished out of the money.
- **Inferred:** on NDX, live, the bot would be pulled within the first ~6–36 min of most sessions, and it could not fill even when quoting. Its
  NDX half is dead. The SPX half would quote for most of the session, but only on the 16:00 ladder and only when max_closes lets it through. It sits on strikes
  with 2–100 lifetime contracts, so its fill rate is unknown and plausibly near zero.
- I would not seat it as written. If it is kept, fix 1–4 and measure SPX-only prints at our price on ≥ 5 cash-hours days of snapshots.
  The engine cannot do that until snapshots cover cash hours (3 reads so far). The real signal here is that the NDX ladder is priced at about 2× realised vol, but our
  maker sits behind the liquidity provider, so the bot cannot collect it.

## 2026-12-10 01:55Z — Dec 9 fully settled (PM, bell C)
All 56 quoted markets now have a result in `index_tail_results.json` (27 added this shift via public `get_market`, status finalized,
fetched 01:49–01:50Z; 9 S&P 4pm strikes inside a fetched yes/no bracket are recorded by monotonicity, said so in `_note`).
S&P 4pm close: between 7230 and 7260 (T7229 yes, T7259 no). Rerun: `python3 pods/P2/research/replay_p2_index_tail.py`.

| quotes (fresh run, settled) | n | events | cheap side won | settle markout if filled, mean c/contract | mean booked edge y − fair, c |
|---|---|---|---|---|---|
| all | 66 | 10 | 4 | +1.58 | +1.53 |
| close − 1 h or later (tau < 1 h) | 24 | 9 | 4 | −10.25 | +1.28 |
| tau ≥ 1 h | 42 | 5 | 0 | +8.33 | +1.67 |
| all except S&P 4pm with tau < 1 h | 61 | 10 | 0 | +7.75 | +1.55 |

**The first losers are the ones flagged at 23:10Z.** All 4 come from one snapshot (15:28 ET, 32 min to the bell) on one event
(KXINXU-26DEC09H1600), NO-side bids on the YES tails T7209/T7214/T7224/T7229 at y = 0.10/0.08/0.05/0.04. The cash close rallied through
all four. Each would have lost 90–96c a contract. They are one outcome, not four: per-quote counts overstate the evidence.

**What this says about the rework I sketched on Dec 9** (S&P-led, jump guard in realised sigma):
- The realised-sigma value was the *least* conservative estimate on exactly these losers: v_realised 0.6–4.8% vs gauss 2.4–9.4%, nbr 2.8–9.4%,
  market y 4–10%. A guard or fair built on intraday realised vol would have quoted these tails *more* aggressively. The 4pm contract settles
  on the cash close, so its last 30 min carries the closing imbalance and auction, and intraday realised vol does not see that.
- The 4pm (end-of-day) ladder is a different contract from the hourlies: it gets the most quotes (32 of 66) because it is the only S&P ladder with depth late in the day,
  and it produced every loss.
- Fill risk is adverse: 3 of the 4 losers sat behind 100k lots, but a losing tail is exactly the one the wall gets lifted on. Queue
  size is not protection.

**Decision: stays BENCHED** (decisions.jsonl). Pre-registered for any rework (MAKER rework idea, or a mutant of this file):
1. no quote on the end-of-day (H1600) contract after 15:00 ET, and none on any contract within 60 min of its close;
2. fair = max(market y, gauss, nbr) from the ladder — never a realised-vol value alone;
3. seat test on ≥ 5 cash-hours days of snapshots (one day = 10 correlated events): settlement markout > +2c/contract **per event**
   (event-clustered), with ≥ 1 print at or through our price per day on the quoted strikes. Dec 9 counts as day 1: it would pass rule 1–2
   (+7.75c, 0 losers), but its fill evidence is 0 prints on the tape at our price.

## 2026-12-10 21:30Z — day 2 (Dec 10) settled: the pre-registered seat test FAILS on day 2 (PM, bell B)
Results: 52 Dec 10 hourly/NDX-4pm markets added to `index_tail_results.json` (status finalized; 13 bracket strikes fetched by public
`get_market` 21:28–21:29Z, the rest by monotonicity inside each fetched yes/no bracket). The S&P 4pm (H1600) event was *closed, not
finalized* (exp 00:00Z), so its 27 quoted strikes sit in **`index_tail_results_provisional.json`**: last trades T7029.9999 0.98,
T7084.9999 0.01, T7104.9999 0.01 put the close in [7030, 7085); no quoted strike lies inside that gap, so the assignment is exact if
the close stands. Replace with finalized results next shift. Coverage improved: **12 cash-hours snapshots on Dec 10** (3 on Dec 9).
Rerun: `replay_p2_index_tail.py --quiet --results <main + provisional merged> > out.txt; python3 pods/P2/research/index_tail_day2.py out.txt`.

| filter (fresh run, settled) | day | quotes | events | losers | mean c/ct | event-mean c (min..max) | events > 0 |
|---|---|---|---|---|---|---|---|
| all | 12-09 | 66 | 10 | 4 | +1.58 | +6.59 (−5.5..+10.5) | 9/10 |
| all | 12-10 | 88 | 11 | 5 | +1.16 | +4.39 (−6.7..+10.0) | 9/11 |
| **R1** (no H1600 after 15:00 ET, no τ < 1 h) | 12-09 | 42 | 5 | 0 | +8.33 | +9.72 | 5/5 |
| **R1** | **12-10** | 55 | 8 | **5** | **−2.27** | **−7.65 (−96..+10)** | 6/8 |
| R1 + R2 (max(gauss, nbr) ≤ y) | 12-10 | 51 | 8 | 5 | −3.22 | −8.01 | 6/8 |

**Day 2 fails rule 3** (event-clustered settlement markout > +2c). Every loser is from ONE snapshot, 09:48 ET, 18 min after the open:
S&P 4pm YES bids at 0.91–0.93 on T7129–T7144 (τ 6.2 h, 20–23 spacings below a 7244 level) and an S&P 11am YES bid at 0.96 on T7149 (τ 1.2 h).
The index then fell ~1% in the next 31 min (level 7244 → 7173 at 10:19 ET; NDX 26940 → 26570) and closed in [7030, 7085), ~2.3% off the
09:48 level. R1 does not touch these: they are early, not late. The market's 7–9c on those tails was about right (gauss 5–8%, nbr 6–8%);
R2 does not remove them either — **the tails were not mispriced, the day was a tail day**. One event cluster (the selloff), five quotes.

**Adverse selection is the mechanism, and it is the maker's problem, not the fair's.** Split by whether the next snapshot's last print
was at/through our price (the only fill proxy we have; 0 of these markets are on the episode tape):

| R1 quotes | printed at/through | n | losers | mean settle markout |
|---|---|---|---|---|
| 12-09 | yes | 16 | 0 | +7.31c |
| 12-09 | no | 26 | 0 | +8.96c |
| 12-10 | **yes** | 16 | **5** | **−23.44c** |
| 12-10 | no | 39 | 0 | +6.41c |

On day 2, all five losers are among the 16 quotes that traded through; the 39 that did not print were all winners. On day 1, printed
quotes earned *less* than unprinted ones. A tail seller gets filled on exactly the days the tail is moving, so the unconditional
"+7–9c if filled" overstates what we would bank. That is the same fact as the 12-09 4pm losers (3 of 4 sat behind 100k lots and got lifted).

**Post hoc, not a test:** R1 + "no quote before 10:30 ET" gives 0 losers on both days (+7.68c, +6.80c). It is fitted to these two
days' losers, so it can count only from day 3 onward (pre-registered in decisions.jsonl as R3, with the printed-only markout as the score).

**Decision: stays BENCHED; the clock restarts.** Days 1–2 give 1 pass, 1 fail under the pre-registered rules. A seat now needs ≥ 5
*further* cash-hours days under R1+R3 with event-clustered markout > +2c **on printed quotes only** (≥ 1 print at our price per day).

**2026-12-11 00:52Z: S&P H1600 Dec 10 finalized.** `get_market` T7029.9999 result yes and T7084.9999 result no, both
status finalized. The other 25 strikes follow by monotonicity and match the provisional assignment, so the provisional
file is folded into `index_tail_results.json` and deleted. A fresh rerun of `replay_p2_index_tail.py` plus
`index_tail_day2.py` reproduces the day-2 numbers exactly: R1 event-mean -7.65c with 5 losers, all from the 09:48 ET
snap; printed quotes -23.44c vs unprinted +6.41c. The verdict stands: BENCHED, R3 in force, and Dec 11 is the first
counted day.
