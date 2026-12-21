# P4: passive two-sided quoting on AAA gas/diesel D/W ladders, economics (2026-12-21)

**Verdict: NO EDGE that can be defended. No MAKER-4xx idea and no strategy file were written.**
Maker orders are fee-free on these series, but the measured spread is thin and mostly one-sided, the quote queue is far larger than typical prints, the one live rung re-prices by more than half the spread in most frames, and the ledger holds too little data to show a positive edge. The numbers are below.

Read-only analysis of `data/` (53 snap frames 2026-12-19 23:36Z to 2026-12-21 02:20Z, 30-min spacing, one weekend). Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/` or `tests/` was touched. The Kalshi connector was used once (`get_event_odds` on the settled KXAAAGASD-26DEC20); it returned no markets, so there is no public outcome history.

## Scripts run (all in the session scratchpad, not in the repo)
- `a1.py`, `a2.py`: spreads, two-sided share, share of frames with an in-band rung at 2c or wider. Both read `data/snaps/*/*.json.gz`, filtered to the four series.
- `a3.py`, `a4.py`, `a7.py`: print sizes. These read the recorder tape in `data/episodes/*/steps.jsonl.gz` (the only place prints are stored). They also compare the tape with the change in `vol` between frames, and look at touch sizes.
- `a5.py`, `a6.py`: rung-level change in mid between frames, and the movement of the 0.5 crossing.
- `a8.py`, `a9.py`: print markouts, plus a replay of a post-only maker under the broker's fill rules on the recorded prints.

## 1. Fee flag (verified)
- All 1,558 recorded rung-frames of KXAAAGASD, KXAAAGASW, KXDIESELD and KXDIESELW carry `fee = ['k', 1.0, 0]`.
- `config/fund.json` fees.maker_series lists only KXAAAGASM among the gas and diesel series. `engine/adapters/kalshi.py` sets the flag from the series `fee_type` containing "maker".
- `engine/fees.py` returns 0 for a maker order when the flag is 0. I ran it: 100 contracts at 0.50 cost $0.00 maker against $1.75 taker. A taker at 0.02 pays $0.14 per 100.
- The maker fee-free claim holds for D/W in the paper broker. The fee flag is a paper assumption read from the ledger. It is not checked against the live schedule.

## 2. Spreads and two-sided share
Spread is `ya − yb` in cents, on rung-frames where both sides are quoted.

| series | rung-frames | both sides quoted | spread mean / median / p90 (c) |
|---|---|---|---|
| KXAAAGASD | 419 | 12.6% | 1.40 / 1 / 3 |
| KXAAAGASW | 559 | 15.4% | 1.78 / 1 / 3 |
| KXDIESELD | 279 | 30.5% | 2.92 / 1 / 7 |
| KXDIESELW | 301 | 27.6% | 2.70 / 2 / 5 |
| all | 1,558 | 19.7% | 2.28 / 1 / 4 |

- 80% of rung-frames are one-sided. These are the decided tails (YES bid 0.98-0.99 with no ask, or ask 0.01-0.02 with no bid). A bid at 1c against a 1c ask would cross, so a post-only quote there is rejected.
- Both-sided and in band: only 81 rung-frames across 53 frames and four series. That is 0.24 to 0.68 live rungs per frame per series. Each ladder is effectively one live rung, because AAA moves only a few tenths of a cent per day.
- Spreads on those 81 in-band rung-frames, in cents: 1c: 15, 2c: 20, 3c: 26, 4c: 8, 5c or more: 12.

## 3. Share of frames with an in-band rung (mid in [0.15, 0.85]) at 2c or wider
Denominator is the frames in which the series was listed.

| series | frames | frames with a both-sided in-band rung | frames with one at 2c or wider | at 3c or wider |
|---|---|---|---|---|
| KXAAAGASD | 37 | 10 | 7 | 6 |
| KXAAAGASW | 53 | 36 | 27 | 15 |
| KXDIESELD | 37 | 9 | 9 | 9 |
| KXDIESELW | 53 | 24 | 21 | 16 |

- Across all four series, 36 of 53 frames have one at 2c or wider (68%) and 32 of 53 at 3c or wider (60%).
- The DIESELD 9 of 9 comes from 9 rung-frames with spreads of 3-20c (mean 13.9c). Those are the one live rung on a near-empty book (touch sizes of 25 or fewer contracts), not a regular liquid quote.
- A 2c spread leaves nothing to improve: joining at mid gives zero edge against mid. An improving post-only quote at b+1 and a−1 needs spread >= 3c. That gives 0.5c per side against mid at 3c and 1c at 4c.

## 4. Queue and size on the touch against trade size
- In-band touch sizes (81 rung-frames): `ybs` median 92, mean 480, p10 2, p90 1,100. `yas` median 1,000, mean 715, p10 2, p90 2,000. By series (median bid / ask): gas D 1,019 / 568, gas W 701 / 1,008, diesel D 25 / 25, diesel W 2 / 1,001.
- Change in `vol` per in-band rung per 30-min frame: median 242 contracts, p25 61, p75 1,089, p90 3,093. In 7 of 81 windows nothing traded.
- **The recorded prints are incomplete.** On the in-band windows the tape holds 6,935 contracts against 80,051 in `vol` (9% coverage). Across all windows it is 83.7k against 561k. Print sizes are therefore a lower-bound sample. Print counts and the fills computed from them are lower bounds.
- Print sizes recorded in band (76 prints, 2,778 contracts): p10 1, median 9.5, p75 40, p90 100, mean 36.5. Taker side was YES in 46 prints and NO in 30. By series the in-band means are 26.8 (gas D), 25.5 (gas W), 132 (diesel D) and 19 (diesel W).
- Outside the band, 249 of 325 matched prints (51k of 54k contracts) sit at 0.15 or below, or at 0.85 or above.
- Queue against prints: the broker fills a resting bid only on prints, with 50% of each print counted and `q_ahead` taken from the displayed size at your price. Joining a 700-1,000 deep touch therefore needs about 1,400-2,000 contracts of prints at your price, against a typical in-band print of about 10 and a median of 242 contracts of volume per 30 minutes. Joining the touch will rarely fill, and when it does it fills after a sweep.
- Joining one tick inside the bid (spread >= 3c) makes `q_ahead` zero, so a 10-contract print fills 5.

## 5. Adverse selection
Rung level: the change in mid for the same in-band both-sided rung between consecutive frames (81 transitions, none went one-sided).

| series | n | mean abs change (c) | median abs change (c) | share with abs change over half the spread | share unchanged | down / up |
|---|---|---|---|---|---|---|
| all | 81 | 3.91 | 2.0 | 64% | 19% | 34 / 32 |
| KXAAAGASD | 12 | 2.00 | 1.0 | 42% | 25% | 5 / 4 |
| KXAAAGASW | 36 | 4.08 | 2.75 | 78% | 11% | 17 / 15 |
| KXDIESELD | 9 | 6.89 | 6.5 | 67% | 22% | 7 / 0 |
| KXDIESELW | 24 | 3.48 | 1.25 | 54% | 25% | 5 / 13 |

- The mean move is larger than the typical quoted spread, and it has no stable direction in the pooled sample (34 down, 32 up).

Ladder-implied median (0.5 crossing, linear interpolation between adjacent rungs, one-sided rungs entered at their bid or ask), 170 consecutive-frame pairs on six events:
- The crossing moves a median of 0.008c per gallon and a mean of 0.029c. In 71 pairs it did not move; it moved down in 55 and up in 44.
- The ladder is steep, so a move of 0.03c per gallon in the median shifts the live rung by several cents of probability. Converted at the local slope (162 pairs with a both-sided bracket rung), the median shift is 0.78c and **46% of pairs exceed the smaller half-spread of the bracketing rungs**.
- Direction against a resting quote: the median fell in 55 pairs and rose in 44. A resting bid is hit when the median falls and a resting ask when it rises. Both sides are exposed about equally.
- Looking only at the 75 pairs where both bracketing rungs are quoted, moves are mostly under 0.1c per gallon with a few jumps of 0.5-0.7c (DIESELW at 02:39-03:09Z, a 0.555c fall then a 0.658c rise). Each of those jumps is 5c or more of probability on the live rung.

The ledger holds frames only every 30 minutes, so I cannot see adverse selection at the bot's 2-minute fast cadence. I only measured the 30-minute horizon.

### Markouts
Print markout, from the maker's side of each recorded print (a taker YES print means the maker sold YES at the print price), against the mid of the first both-sided frame after the print. This is the average result of whoever was on the passive side, not of a new entrant.

| subset | n prints | mean (c per contract) | size-weighted (c) | median (c) | share negative |
|---|---|---|---|---|---|
| in-band, all | 76 | +0.13 | +0.29 | +0.50 | 33% |
| gas D | 21 | +0.05 | -0.80 | +0.50 | 43% |
| gas W | 41 | -0.32 | -0.56 | 0.00 | 39% |
| diesel D | 8 | +1.75 | +1.56 | +1.50 | 0% |
| diesel W | 6 | +1.33 | +1.74 | +1.50 | 0% |
| tails (below 0.15 or above 0.85) | 249 | +0.43 | +0.28 | +0.50 | 12% |

- In band the bootstrap 95% interval for the per-print mean is [-0.45, +0.62]c (n = 76, sd 2.42). It includes zero.
- Against the mid of the frame just before the print, in-band prints averaged +2.71c, so the incumbents' spread capture is eaten almost entirely by the next-frame mid drift (the 0.13c difference).
- Tail markouts use the mid of a 1c-2c quote, which is not a value. The tail longshot's real value needs settlement outcomes.

### Replay of a post-only maker on the recorded prints
- Rule: on each in-band both-sided rung-frame with spread >= S, rest a bid and a YES-ask (as a NO bid) for one 30-min window. Fills follow the broker rules (`_hits`, `q_ahead`, 50% of the print, fill at the limit). Marked against the next frame's mid.

| rule | rung-windows | fills | contracts | edge vs mid at post | markout vs next-frame mid, mean (se) |
|---|---|---|---|---|---|
| improve by 1c, spread >= 3 | 46 | 11 | 554 | +1.59c | **-3.82c** (1.60) |
| join the touch, spread >= 3 | 46 | 8 | 470 | +3.00c | **-4.63c** (1.83) |
| improve by 1c, spread >= 4 | 20 | 4 | 364 | +3.50c | **-9.75c** (1.92) |
| join the touch, spread >= 4 | 20 | 4 | 347 | +4.50c | **-8.75c** (1.92) |

- Improving by 1c at spread >= 2 gives the same 11 fills as at >= 3, because the code skips quotes where the bid would meet the ask.
- Fills come on the frames where the rung moved through the quote, and the quote earns less than the move costs it. The ledger-wide print coverage is about 9%, so true fill counts are larger. The per-fill markout is not scaled by coverage, but with 4-11 fills it is not precise.
- A quote refreshed every 2 minutes would face a much shorter horizon than this 30-minute test. I could not measure that.

## 6. How the paper broker scores a maker (`engine/broker.py`, read-only)
- Post-only: a buy at or above the current ask is rejected. The limit is rounded to the tick.
- Queue: `q_ahead` is the size displayed at your price. A bid above the best bid has `q_ahead` = 0. A price deeper than the depth we can see assumes a full level ahead.
- A resting order fills only on prints. A resting bid is hit by a taker YES-sell print at or below its limit, and a YES-ask by a taker YES-buy print at or above it. A print at your price first consumes the queue ahead of you (50% of the print), the rest fills you (50% of the print). A print through your price fills you directly at 50%.
- You always fill at your limit, never at the better print price.
- Each print goes first to the oldest resting order fund-wide (`print_left`).
- Resting orders fill before the strategy can cancel them (`process_resting` runs first). Fills are stamped at the tick start.
- A taker fill is limited to 50% of a displayed level.
- Inventory is marked at the best bid, never the mid, so a maker holding YES shows the spread as a loss until the position settles. Exit by taker costs the fee at p(1-p).
- `ctx.trades` covers only held, resting or watched markets. A maker bot must `ctx.watch` its rungs (max 20) or it never sees a print.
- **Fills only happen when prints are fetched.** `scripts/backtest.py` sets `trades = {}` for every ledger snapshot (`s.setdefault("trades", {})`), so snaps mode has no prints. A passive strategy would show 0 fills there, and the backtester cannot judge a maker. I did not write a strategy, so I did not run the gate or the backtest.

## 7. What I could not verify
- AAA outcomes. `data/meta/settled.json` is empty and the connector returns no settled markets, so I cannot measure the settled value of tail quotes (a 1c YES bid on a rung asked at 2c) or of an inventory held to settlement. This is also where a maker with fee-free fills would have to make its money: buying the longshot at 1c on rungs where fair is below 1c, or selling the favourite at 99c, and it needs a pass-through fair this note does not have.
- Fast-cadence adverse selection (2 minutes) and the live fill rate. The ledger has 30-minute frames and a recorder tape that covers about 9% of volume.
- The sample is one weekend, 53 frames, a falling-AAA regime (-1.15c per day per CROSSTENOR-403) and only three decided-ladder days. Frames are autocorrelated. Only 81 in-band rung-frames exist.
- No weekday behaviour: no W-28 or D-22 was listed in the window.

## Conclusion
- No quoting rule has a measured positive edge per fill after adverse selection. On the recorded data the rule I could actually replay (improve by 1c, spread >= 3c, one 30-min window) loses 3.8c per fill, standard error 1.6c, on 11 fills.
- The only positive number is the passive side's markout on recorded prints, +0.13c per print on 76 in-band prints, 95% interval [-0.45, +0.62]c.
- Fees are not the problem (maker fee 0). The problem is that the one live rung moves by more than half the spread in 64% of frames, joining the touch is queue-dominated, and an improving quote fills mostly after a move.
- **Re-open if:** a pass-through or ladder-implied fair, independent of the rung being quoted, shows a quote at a stated price has expected value over 1c after at least 200 fills measured on live `ctx.trades`; or settled AAA outcomes show that rungs quoted at 2c ask settle YES clearly below 1% of the time, which would make a fee-free 1c YES bid there a different, tail-pricing idea.
