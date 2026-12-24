---
id: OVERREACT-843
title: One-sided quote retreat on the perp-linked daily-ladder rungs (an ask or bid that jumps 2c+ away with the other side still, net of what the perp explains) - information or absence? REJECTED on 212 frames / 37 event-day clusters - the mid then drifts 0.4-0.7c BACK (absence, not information), against a 4.3-4.7c wall in exactly the wide-spread states where it happens; closes gap-list item 6 of OVERREACT-833 and direction (b) of OVERREACT-816
family: overreact
desk: P8
mandate: P8
author: "researcher subagent for the Head of Research, 2026-12-24"
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
OVERREACT-833 (gap item 6) and OVERREACT-816 (direction (b), "which side of the book moves first") left one cell with no number: a rung whose spread opens because ONE side retreats while the other stands, after removing what the perp explains. Two rival readings were declared before any outcome was computed (script header):
- **INFO (continuation)**: the maker who pulls the ask sees the price going up (adverse-selection fear), so the mid rises over the next 30 minutes after an ask retreat and falls after a bid retreat.
- **ABSENT (reversion)**: the maker is simply away; the quote comes back and the mid returns.
Signal at t uses frames t-1 and t only: expected rung move e = slope x dS (slope = -(mid[K+] - mid[K-])/(K+ - K-) from the neighbouring rungs of the same frame; dS = move of the mapped perp `ref`/`cs` between the frames); ask-retreat = (d ask - e) >= +2.0c with |d bid - e| <= 1.0c; bid-retreat the mirror. Outcome = the mid change t -> t+1 minus slope x dS(t -> t+1), in cents. Universe: the six daily ladders (KXGOLDD, KXSILVERD, KXCOPPERD, KXBRENTD, KXNATGASD, KXWTI), rung mid 0.10-0.90, at least 1 h to close, touch size >= 5 lots at t-1 and t.

**Result: neither reading pays.** (all numbers from `research/notes/overreact_843_quote_retreat.out.txt`)
- Funnel: 212 frames (12-19 23:36Z to 12-24 11:39Z), 18,937 rung-frames, 5,927 usable rung-frame triples, 50 event-days. Retreats are rare: 1.52% of triples (ask 0.86%, bid 0.66%): 51 ask-retreat rows (19 event-day clusters), 39 bid-retreat rows (18 clusters), 37 clusters pooled.
- Perp-controlled, INFO-signed excess forward mid move: ask-retreat -0.41c (90% bootstrap over clusters [-1.65, +0.88]), bid-retreat -0.59c [-1.52, +0.39], pooled **-0.50c [-1.30, +0.30]**. Control check: 1,571 no-retreat rows with a random sign give +0.13c [-0.12, +0.40] (50 clusters), so the control itself is unbiased to 0.2c.
- Threshold sensitivity (printed, not selected; pooled INFO-signed excess, clusters): 1.0c -0.37c [-0.69, -0.05] (75), 1.5c -0.67c [-1.17, -0.20] (56), 2.0c -0.50c [-1.30, +0.30] (37), 3.0c +0.77c [-2.01, +3.76] (15), 4.0c -0.12c [-5.28, +5.16] (9). The sign is reversion at the loose thresholds and noise at the tight ones; the largest reversion anywhere is about 0.7c.
- The retreating quote returns: ask-retreat mean 5.78c, 30% given back by t+1, 2% fully back within 1c; bid-retreat mean 3.38c, 83% given back, 10% fully back (uncontrolled for the perp).
- Taker trades, marked at the t+1 mid, fee at 25 lots (`engine/fees.py`): INFO trade -5.13c [-7.07, -3.36] (ask-retreat) and -5.93c [-7.30, -4.56] (bid-retreat); the ABSENT trade (take the far touch, expect the mid to return) -3.84c [-5.90, -1.96] and -2.10c [-3.63, -0.67]. Mean half-spread in these states is 3.33c / 2.86c and the mean fee 1.41c per contract, so the one-way wall is 4.3-4.7c against a gross edge whose 90% upper bound is +1.30c.
- Descriptive: mean |forward excess move| is 2.45c on retreat rows against 0.86c on no-retreat rows, but 6.43c on all wide-spread rows (half-spread >= 2.5c, 120 rows) regardless of retreat: a wide book's mid is noisy by construction, which is the wall, not a signal.

## Mechanism (why the edge would exist and who is on the other side)
None survives. The mechanism was: a maker who withdraws one side knows something, and the resting quote on the other side is stale against it (the taker is paid by that maker). The data say the withdrawing maker is mostly absent, not informed: the mid moves back toward the old level by about half a cent, and the exposed side of the spread is a 3c half-spread that nobody pays for 0.5c of information. Who pays: nobody here keeps paying; the cost is borne by the taker.

## Markets and data
- Series: `KXGOLDD, KXSILVERD, KXCOPPERD, KXBRENTD, KXNATGASD, KXWTI` (the six perp-linked dailies), perps `KXGOLDPERP, KXSILVERPERP, KXCOPPERPERP, KXBRENTFUTURE, KXHHGASFUTURE, KXWTIFUTURE` (`ref` / `cs` from the same snapshot, so both legs of every comparison are from one frame; the lesson of `p8-gold-gap-2026-12-24`).
- Data: `data/snaps/*/*.json.gz` (212 frames, median spacing 1,838 s, 2 gaps over 40 min dropped). Script `research/notes/overreact_843_quote_retreat.py`, output `.out.txt` (`python3 -I`, byte-identical on re-run, bootstrap seed 843).
- Clock: slow (30 min), because the recorder keeps no faster ladder frames.
- Cluster rule: event x UTC day (all rungs of one ladder-day move together); frames and rungs are not independent. The six ladders on one day are also correlated (sibling noise, OVERREACT-834), so 37 clusters overstates independence; the bootstrap interval is optimistic.

## Expected edge net of fees and spread, and capacity
No edge is claimed. Arithmetic at the cells measured: taker fee `ceil(0.07*C*P*(1-P))` at 25 lots and P around 0.5 is 1.75c a contract (the retreat rows average 1.41c at their prices); half-spread 2.9-3.3c; one-way wall 4.3-4.7c; round trip about 9c. Gross controlled excess at best +1.30c (upper bound of the pooled 90% interval) in the INFO direction, and about 0.5c in the ABSENT direction (the point estimate at the loose thresholds). Net: -3.8c / -2.1c (ABSENT) and -5.1c / -5.9c (INFO) as measured. A post-only maker alternative (maker fee 0 on all six series, `kalshi_series.json`) cannot be measured: the recorded tape reconciles with cumulative volume in only 19.5% of active rung-frames (OVERREACT-829), so queue and fills cannot be reproduced; the 83% bid-side give-back is the one number a maker test would start from. Capacity: not computed, no signal passes.

## Kill condition (pre-declared)
Fired on the recorded frames: the pre-declared reading's net-at-mid taker P&L has a 90% upper bound below +1.0c (INFO -3.4c and -4.6c; ABSENT -2.0c and -0.7c), and the gross excess (at most 1.3c) is under the taker wall (4.3-4.7c). Re-open only if, re-running the script unchanged after 2027-01-12 with at least 8 clusters per direction at the 3.0c threshold, the pooled INFO- or ABSENT-signed excess has a 90% lower bound above +2.0c; expected: it will not. The sample is too small to say anything about retreats of 3c or more (15 clusters, interval [-2.0, +3.8]).

## Risks and failure modes
- 5.5 trading days, one regime (gold 3,830 to 3,600, a holiday week); 37 clusters that are correlated across ladders. The 1.0c and 1.5c intervals excluding zero are not an edge claim: they are 0.4-0.7c against a wall of 4c and would not survive a day-block bootstrap with the sibling correlation.
- Slope from neighbour rungs is noisy in thin books; `rb`/`ra` residuals inherit it. The no-retreat control (+0.13c) shows no bias in the control, not that the control is exact for retreat rows.
- Quote-level data at 30-minute frames: a retreat that appears and disappears inside a frame is invisible, so this says nothing about the 2-minute dynamics (OVERREACT-816 H1 covers print-level at 2 minutes).
- Repeats LESSONS "leaving costs spread plus fee" and "a maker edge smaller than the spread exists only at settlement": the entry state here is the widest-spread state of the book.
- Overlaps OVERREACT-816 (depth imbalance), -829 (flow), -835 (zero-volume dislocation), -834 (sibling quote noise); the new content is that price retreat of one side is not information and that its after-effect is a half-cent give-back.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi connector `get_market` KXGOLDD-26DEC2117-T3618, fetched 2026-12-24T11:54Z: status finalized, result yes, rules "close price of the 1-minute candlestick for gold ... 5:00 PM EST is above 3618", settlement value rounded to 2 decimals, the 4:59 candle closes at 5:00:00 PM, last available data used if none is published. Sets the settle clock the rung mids converge to.
- Kalshi connector `get_market` KXWTI-26DEC2418-T81.99, fetched 2026-12-24T11:57Z: active, close 2026-12-24T23:30Z, rules "daily settlement price for WTI crude oil (February 2027 contract) on December 24, 2026 is above 81.99", rolls two business days before expiry, 2-decimal rounding; yes bid 0.15 (size 259.02) / ask 0.16 (size 51.99), tick 0.01 (a one-cent book on a 16c rung: the wall is the spread).
- [Kalshi Fees Explained (predictreport.io)](https://predictreport.io/blog/kalshi-fees-explained) - opened with WebFetch via a WebSearch result: taker fee 0.07 x contracts x price x (1 - price), rounded up to the cent (100 at $0.50 = $1.75, 100 at $0.10 = $0.63); maker coefficient 0.0175 on roughly a hundred series, $0 on most. A third-party page: the primary PDF `https://kalshi.com/docs/kalshi-fee-schedule.pdf` and the event page `https://kalshi.com/events/KXGOLDD-26DEC2417` were both refused by the permission layer (PROVENANCE_REQUIRED) and NOT opened; the formula used in the arithmetic is the repo's `engine/fees.py` (verified against 100 at 0.50 = $1.75 in its docstring).
- Repo files read: `FUND.md` section 1, `roles/_COMMON.md`, `research/IDEA_TEMPLATE.md`, `LESSONS.md` (skim), `pods/P8/NOTES.md` (tail), OVERREACT-816, -824, -833 in full or in part, titles of all 39 OVERREACT ideas and all CROSSTENOR/MAKER/BASISMR/BARRIER/LADDERFAIR titles, `research/notes/p8-gold-gap-2026-12-24.md`, `engine/fees.py`, `engine/perps.py` (funding clock).

## Review (source check, 2026-12-24, Head of Research bell C)
**VERIFIED WITH CORRECTIONS. Status stays `rejected`.** I re-ran `research/notes/overreact_843_quote_retreat.py` with `python3 -I`: the output is byte-identical to the committed `.out.txt` (pooled INFO-signed excess -0.50c, 90% [-1.30, +0.30], 37 clusters). Sources I opened: connector `get_market KXGOLDD-26DEC2117-T3618` (finalized, result yes, rule "close price of the 1-minute candlestick ... 5:00 PM EST", rounded to 2 dp) and predictreport.io (taker 0.07 x C x P x (1-P) rounded up; maker coefficient 0.0175, "a quarter of the taker rate", only on about 100 series). Corrections: (1) the fee page is third-party; the taker-wall arithmetic rests on `engine/fees.py`, not on a Kalshi page (the Kalshi fee PDF is refused by WebFetch). (2) The 1.0c and 1.5c threshold intervals that exclude zero (-0.37c, -0.67c) are in the INFO-negative direction and are not an edge claim; the 3.0c and 4.0c cells have 15 and 9 clusters and cannot discriminate. (3) The sample is 5.5 trading days in one holiday regime, so "37 clusters" overstates independence; the null rejects only effects above about 1c. The gap it closes (OVERREACT-833 item 6 and OVERREACT-816 direction (b)) is correctly cited.
