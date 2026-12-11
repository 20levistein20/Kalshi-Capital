# P6 prop-lag screen: do pre-game prop ladders lag game-line jumps? (2026-12-11)

**Question.** When a game's main lines move pre-game, do that game's player-prop rungs keep stale prices for one or
more 30-min snapshots? This is a cheap ledger screen to decide whether a live timing study is worth running. It is
not a strategy, and no bot code was written.

**Rerun.** `python3 -W ignore pods/P6/research/p6_prop_lag_screen.py --verbose` (about 5 s, read-only). Add
`--league NBA --ml-jump 0.03 --line-jump 0.75` for the sensitivity run. The script docstring has every definition.

## Data and method
- 110 snapshots, Dec 9 01:36Z to Dec 11 09:04Z, gaps of 30-32 min. The ledger has no Dec 1-2 snaps.
- A game is keyed by its event code. Start = `close - 48 h` of the GAME market. A window is two consecutive snaps
  ≤ 45 min apart that end ≥ 60 min before start.
- **Usable book:** both sides present and spread ≤ 10c. Lines are computed only from rungs usable at both ends.
  - ML = P(home), the mean of home mid and 1 − away mid.
  - Total = median total: the strike where the TOTAL ladder crosses 0.5, linearly interpolated.
  - Spread = median home margin: home rungs (s, p) and away rungs (−s, 1−p), same crossing.
- **Jump:** |ΔML| ≥ 4c, or |Δtotal| or |Δmargin| ≥ 1 pt.
- **Baseline:** windows with a measured ML and no jump in k−2..k+1.
- **Prop rungs:** any `<L>*` market with suffix `<TEAM><PLAYER><n>-<rung>`. The team is the ticker prefix.
  - NBA series: PTS, REB, AST, 3PT, PRA, BLK, STL, STOCK and their PROT twins.
  - NFL series: TD, 1HTD, RECYDS, RSHYDS, REC, PASSYDS/ATT/COMP/TDS/INT, RSHATT, RRYDS, FFPTS, LONGREC/RSH and PROT twins.

## Counts
| | NBA | NFL |
|---|---|---|
| games with a valid pre-game window | 40 | 31 |
| games with usable props | 13 (the Dec 10 slate only) | 15 (MINNE, Dec 13/14) |
| valid windows (with props measured) | 4,135 (609) | 3,361 (900) |
| jump windows (with props measured) | 36 (**11**) | 3 (**0**) |

**NFL is insufficient data.** Its 3 jumps fell 98-250 h out, with no props measured.

**Timing problem (NBA).** Props on the Dec 10 slate first became usable 20.9-27.0 h before start. Every news-sized
ML jump on that slate came about 26 h out, before its props were listed:
- UTALAL 0.765→0.657 at 12-10 01:02Z
- CLEMIA 0.542→0.460 at 12-09 21:59Z
- PORDAL 0.465→0.520 at 12-09 23:00Z
- HOULAC jumped at 45-49 h

The 11 prop-bearing jumps are all total/spread moves of 1-2 pts, plus one combined move:

| game | t1 (UTC) | h to start | move | props usable / moved ≥2c: k, k+1 |
|---|---|---|---|---|
| PORDAL | 12-10 01:32 | 23.5 | spread 1.6→0.6 | 5/1, 32/4 |
| PORDAL | 12-10 03:04 | 21.9 | total 224.9→226.5 | 44/1, 50/0 |
| CHIORL | 12-10 03:36 | 20.4 | total 221.5→220.5 | 46/0, 47/0 |
| MINSAC | 12-10 14:48 | 12.2 | total 217.1→215.3 | 36/0, 37/0 |
| CLEMIA | 12-10 15:19 | 9.2 | total 235.7→234.6 | 95/0, 97/0 |
| OKCPHX | 12-10 17:51 | 8.1 | total 220.7→222.3 | 94/2, 95/3 |
| MINSAC | 12-10 20:24 | 6.6 | total 215.7→216.8 | 64/4, 68/3 |
| NOPBKN | 12-10 22:55 | 1.6 | spread −0.6→−1.6 | 163/2, 165/0 |
| CLEMIA | 12-10 23:26 | 1.1 | ML .505→.560, total 232.7→234.7, spread 1.2→2.4 | 148/17, n/a (in the last hour) |
| PORDAL | 12-10 23:56 | 1.1 | total 226.3→227.5 | 149/4, n/a |
| UTALAL | 12-11 00:26 | 2.6 | total 222.5→223.5 | 148/3, 151/1 |

## Lag table (NBA, 11 prop-bearing jumps)
| window | windows | rung-obs | moved ≥2c | mean abs Δ | lost/widened |
|---|---|---|---|---|---|
| k−1 | 10 | 952 | 2.9% | 0.32c | 0.0% |
| **k (jump)** | 11 | 992 | **3.4%** | 0.37c | 0.4% |
| **k+1** | 9 | 742 | **1.5%** | 0.27c | 0.0% |
| k+2 | 8 | 601 | 0.5% | 0.23c | 0.3% |
| baseline | 571 | 42,028 | 1.8% | 0.27c | 0.9% |

Median abs Δ is 0.00c in every row. Restricting the baseline to 1.1-23.5 h before start changes it to 1.7%.

- **Excess moved rungs over baseline:** 20.3 in the same window and 6.5 in the next, so **24% arrives one window
  later**. In aggregate the k+1 rate (1.5%) is below baseline.
  - The next-window excess comes almost entirely from PORDAL 01:32Z (+11pp on 32 rungs). That game's props had been
    listed for less than an hour, so this is listing-time price discovery, not lag.
  - Sensitivity run (ML 3c, lines 0.75 pt; 17 jumps): k 2.6%, k+1 1.6%, baseline 1.8%. Next-window fraction 37%,
    again driven by three small just-listed ladders (22-32 rungs).
- **Direction:** prop moves ≥ 2c agree with the sign of the jump's Δ(team points) in 12/34 in window k, 7/11 in k+1
  and 0/3 in k+2.
  - Most of window k is CLEMIA 23:26Z. There, props on both teams fell 2-6c while implied team points rose, and
    several moves reverted the next window.
  - Prop moves do not track the game line's sign. ML-only jumps have no defensible prop sign, so they are excluded.
- **Stale-rung candidates (hindsight):** a rung that did not move in the jump window, whose t1 ask or bid is ≥ 3c net
  of the taker fee through the mid one or two windows later.
  - **0 of 826 unmoved rungs after a jump.** The baseline rate is 21/37,422 (0.06%), and it is listing noise.
  - **No ex-ante fair is defined.** Mapping a total or spread move to a player rung needs a player-share model this
    screen does not have, so I did not invent one.

## Verdict
**No lag at 30-min resolution on this sample, but the test is weak.** Prop repricing that coincides with a game-line
jump shows up in the same window or not at all, and it leaves no stale rung through a later mid. Two caveats:
- The real news-sized moves (5-11c ML, about 26 h out) came before props were listed, so this sample does not test the
  injury-news mechanism itself.
- The only game-day news-like move (CLEMIA, 1.1 h out) repriced props in-window, and its next window falls inside the
  last hour.

**Recommendation:** not worth a dedicated live timing study on current evidence. If one is run anyway, the only
window this screen cannot see is the 0-90 min before tip, after the official game-day injury report, at ≤ 5-min
cadence. Earlier P6 work found that maker fills in that same last hour marked out at about −15c, the adverse-selection trap.

## Limitations
- 30-min snapshots cannot see lags shorter than 30 min, and the bot's ~6-min fast tick lives below that.
- Snapshots drop zero-volume rungs, and fresh template rungs are invisible.
- A jump is a line move, not verified news.
- One NBA slate (13 games, 11 jumps) and zero NFL prop-bearing jumps.
- The ≥ 60-min pre-start cut hides the game-day window.
- Team attribution comes from the ticker prefix. Combined-player props without a team prefix are excluded.
