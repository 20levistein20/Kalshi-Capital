# P8 last-hour shoulder maker: would it have been filled? (fill simulation on recorded books and prints, 2026-12-26)

Quant P8. Read-only on `data/` (panel frames, outcomes, perps, `data/episodes` prints). No Kalshi account tool, no order, no
engine/fund/config/strategy edit. Script `p8-lasthour-maker-fillsim-2026-12-26.py`, output `p8-lasthour-maker-fillsim-2026-12-26.out.txt`
(two runs compared byte for byte: identical). Run: `python3 -I research/notes/p8-lasthour-maker-fillsim-2026-12-26.py`.

## Sample, stated plainly
The fund recorded from 2026-12-19. The only close days with a settled KXBRENTD and KXNATGASD event are 12-21, 12-22, 12-23, 12-24
(12-25 has no event, 12-28 has not closed). **n = 4 events per series, 8 events, 4 close days.** The rungs of one event are nested (one
bet). Everything below is "n = 4, no read" in the statistical sense; the counts are what they are.

## What this adds to the two earlier notes
`p8-maker-mechanics` gave the engine rules; `p8-lasthour-recorded-books` looked at five fixed horizons (one frame each) and asked
whether any print crossed an improved level. This note:
1. replays the bot's own `eligible()`, `quote()` and `on_tick()` (band, spread, window, 0.5 x mid fair, ceiling `1 - fair - 0.04`,
   improve only if the NO spread is >= 3 ticks, top-2 rungs by mid, 10 lots, event cap $20, held-position room, ttl 2, keep / replace /
   cancel) on EVERY recorded frame in the 0.5-1.6 h window, with no data later than the frame it decides on;
2. fills the orders with the engine's maker rule (`broker._hits` / `process_resting`: taker must buy YES, print price in the NO token
   <= limit, 0.5 x print, queue ahead eaten by prints at the level, whole lots per 120 s fast tick, fill at the limit);
3. settles each fill from `panel.outcomes` net of the fee from `engine.fees` with the market's own fee tuple;
4. measures how much of the traded volume the tape holds, and adds a tape-free check from the frames' `vol` and `last`;
5. reads the YES mid and the perp (KXBRENTFUTURE / KXHHGASFUTURE) in the frames after the fill.

## Results

**(a) Rungs in the window.** Window = 0.5 <= h <= 1.6 to the 5 PM ET (22:00 UTC) close; each event has **2 recorded frames** in it (the
recorder keeps the slow ticks, 30.6 min apart), so 8 frames per series.

| series | events | events with >= 1 eligible rung | eligible frames / frames in window | events quoted | orders (lots) |
|---|---|---|---|---|---|
| KXBRENTD | 4 | **0** | 0 / 8 | 0 | 0 |
| KXNATGASD | 4 | 4 | 6 / 8 | 4 | 11 (110) |

Brent: in the four windows the only rungs with any quote between 0.05 and 0.40 were T89 (0.03-0.08, below the band), T91.50 (0.30-0.36),
T88.50 (0.26-0.27) and T88 (0.25-0.29): all just above or below the band, none inside it (table in the output). The bot
named for Brent has nothing to quote in the recorded last-hour frames. (The books note found 2 Brent in-band rung-frames, both at 3 h.)
Gas: the upper shoulder is in band at 1-2 frames per event; `quote()` returned a price for every eligible top-2 rung (noq = 0).

**(b) The orders** (all in the output, with YES bid/ask, NO bid/ask, queue ahead): 11 distinct NO bids, 10 lots each, all
KXNATGASD, limits 0.75-0.88. Three were improvements (queue 0), eight were joins behind a displayed queue of 0.05 to 6 contracts (displayed
size at the best NO bid is mostly 6 or 0.05, because the quote at the shoulder is thin). The ceiling never bound. Ten of the 11 ended cancelled at
the next recorded frame because the rung left the band or the window (the YES mid fell 5-19c in a frame in 7 of the 8 rungs with a next frame: mean -9.4c, 7 down, 1 up).

**(c) Did a print trade through or at the limit?** Of 11 orders, **1** had a yes-side print at or through its limit during its life: gas
T3.195 on 12-23, NO bid 0.75 (YES offer 0.25, book 0.23/0.26, posted 20:50 UTC, h 1.15): six yes-side prints at **21:17:46 UTC** at YES
0.34-0.36 (27.1 contracts) and two more at 21:21:35 (8.2 contracts) at 0.33-0.35, all through the offer, none at it. That is a one-instant
sweep of the book nine cents above our offer. Engine rule: 0.5 x 27.1 = 13.6 >= 10 lots, filled 10 at 0.75. The other 10 orders saw zero yes-side
prints at or through their limit in the recorded tape; the frames' `last` check agrees (no frame with rising volume and `last` >= our offer
except that one). Two orders saw many prints that were all on the other side (T3.200 on 12-23: 73 contracts; T3.120 on 12-24: 456
contracts, taker sells hitting the bid).

**Tape coverage.** Prints read for the 8 events: 1,782 rows, 26 exact duplicates across steps removed. The tape holds **32% of KXBRENTD volume
and 17% of KXNATGASD volume** in the window (summed change of the recorded lifetime `vol` between consecutive frames), and **23% of the volume
of natgas rungs whose YES mid was in [0.10, 0.25)** (4,912 of 21,331 contracts). 98 of 175 gas rung-intervals with volume have no print at
all. So "no print at our level" is weak evidence of "no fill": the recorded count is a **lower bound**. The V2 upper bound counts every recorded yes-side
print at or through the limit in full with no queue, no 0.5, no floor: same single fill, because the recorded tape has no other such print. Volume
the tape does not hold cannot be sized or priced, so no upper bound on fills can be computed from the ledger.

**(d) Settlement and P&L.** Maker fee: every rung's fee tuple is `['k', 1.0, 0]` (maker flag 0), fee $0.00. The one fill: 10 lots NO at 0.75, T3.195
settled YES payout 0, **+$2.50**. **Fills 1 (10 lots), winners 1, losers 0, net +$2.50.** Descriptively, all 11 posted (rung, price) pairs
finished NO: had every one filled the gross would have been +18.7c per contract on average (range +12c to +25c), about $20 on 110 lots,
no loser. That is the longshot premium again (same sign as the books note section 7: +17-19c), not a fill result; the four events are four
bets and all four went the maker's way.

**(e) Adverse selection.** n = 1 fill: no read. For the record: YES mid of T3.195 0.245 before (frame 20:50), +7.5c at the next frame (21:21,
mid 0.32, out of the band), -21.0c at the second (mid 0.035, settled NO); the gas perp (KXHHGASFUTURE mid 0.3241) -0.08%, then -0.56%. The fill itself
came on the YES side repricing upward by nine cents inside a minute, which is what a maker selling YES is exposed to: it was filled only when somebody
paid up through its level. It was not a spread capture. The first-frame drift of the 8 posted rungs that have a next frame (not conditional on a
fill) is -9.4c on average, i.e. the shoulder decays into the close, which is the premium being sold.

## Sensitivity looks
V1 improve_ticks 2 (the books note's convention): identical to V0 (no gas quote had a NO spread of exactly 2 ticks). V2 tape upper bound: identical. No
variant changes the count.

## Every look I took
1. Read FUND.md section 1, roles/_COMMON.md, the bot, broker.py 380-520, `p8-maker-mechanics`, `p8-lasthour-recorded-books` (note, script, output).
2. Schema probes: frame keys, perp keys and fields, episode step format, panel.frames signature (an arg-type error), event list and outcome coverage.
3. Script run 1 (all of the above); then, after seeing run 1, I added (post hoc, to explain a zero and to test the tape) the Brent quote listing, the
   tape-free `last` check, the list of the prints behind the fill, and the series prefix in the "not analysed" line. Numbers did not change.
4. Variants V0, V1, V2, all reported. No band, horizon or threshold was searched. Did not run `sync_data.sh`: the ledger was 4 minutes old; the
   output uses frames up to 12-27 00:00 UTC only (so the 12-28 events cannot move it).

## Limits (what this does not show)
- **Two frames per window.** The bot is fast (every 120 s) and would see about 33 states of the book; only the 30-minute frames are recorded. A rung that
  was in band between frames and not at them is invisible (this could hide Brent opportunities). Orders are held at the posted price until the next
  frame, so a fast bot that would have re-quoted or cancelled as the book moved is not modelled: the 12-23 fill happened 27 minutes after the
  post and the sweep may have been preceded by quote moves a 2-minute bot would have reacted to. The fill could be overstated; between-frame
  opportunities are missed. Both effects are unmeasured.
- Tape coverage as above (17-32%). Fills are a lower bound; the depth is unknown. Queue ahead is the displayed `yas` at the best NO bid at the post and is
  never shortened by cancels (engine rule).
- Print sharing with the fund's other bots, the market/subject loss limits and the Rookie bot ladder are not modelled.
- Gas uses the Brent bot's logic with `series` switched; the seated bot trades only KXBRENTD.
- 4 events per series. Nothing here is an edge estimate.

## Read
The Brent last-hour maker did not have a quote in any recorded frame (0 of 4 events), so as seated it would have posted nothing and filled nothing.
On gas the same logic quotes in all 4 events and rests 11 orders of 10 lots, and the engine's maker rule fills 1 of them (9% of orders, 9% of lots),
10 lots for +$2.50 and no loss, on a sweep that moved the rung against the maker. Even a full fill of everything posted would have grossed about $20 over the
four days: at 10 lots a rung and 2 rungs an event the size cannot matter to a $100k desk. The measured fill rate is a floor, because the tape misses 68-83%
of volume, but nothing in the ledger lets me raise it. The better use of the next days is more closes (n is 4) and keeping a depth recorder on the
in-band shoulder rungs from 1.6 h out so prints at our level are seen.
