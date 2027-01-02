# The first size cards: what the two confirmed looks carry in dollars, and how the seats compare

Fable improvement run, 2027-01-02 01:00Z (Head of Engineering). Tool: `scripts/size.py` (new this run; rules in its
docstring). Cards: `research/size/`. Nothing here opens a hold-out market: out of sample is the published table of
each look, in sample the default `engine.panel` readers, the books the engine's own frames. No seat, cap or
allocation was changed by this run.

## The rules, in one paragraph

A lost event costs the whole stake, a won one the mean in-sample win. The plan loss rate is the larger of the look's
whole pool at its one-sided 90% Wilson bound (the weaker sample) and the asked series' own rate in their weaker
sample. The stake per event is the smallest of: a quarter of Kelly at the plan rate on the bot's capital; the stake
at which 20 bet days at the plan rate halve the bot (-10% of its high-water mark, `fund/risk.py`) in at most 10% of
4,000 seeded paths; and the locked desk limits, a day's events counted as one subject. PROBE ($20) when the look is
not CONFIRMED or the plan edge is not positive.

## HO-FUND-005 (NO on 10-25c rungs, the last hour, daily ladders without natgas)

| | events lost / events | rate | 90% bound |
|---|---|---|---|
| pool, in sample | 16 / 212 | 7.5% | 10.2% |
| pool, out of sample | 18 / 267 | 6.7% | 9.0% |

Stake 86.0c, a win makes 13.8c, break-even 13.8% lost. **Plan rate 10.2%: +3.62c a contract (pooled rate: +6.72c).**
Kelly at the plan rate is 26% of capital; a quarter of it is never the limit. The bot ladder is.

| card | bot holds | stake an event | binds | $ a week, plan / pooled | the seat |
|---|---|---|---|---|---|
| gold, silver (P6) | $1,250 | $33 | bot ladder | $2.77 / $7.14 | P6-06: $10 (30% of the card); BANDS stop at $12 |
| AAA, diesel (P4) | $1,250 | $37 | bot ladder | $5.39 / $11.32 | P4-07: $100 (270%); 54% of paths halved in 20 bet days |
| Brent, WTI (P1) | $5,000 | $140 | bot ladder | $20.81 / $25.06 | no seat (the PM declined on the per-series rows) |
| the whole pool | $30,000 | $326 | locked (6 events on the fullest day) | $91 / $169 | FW-FUND-001 is on the board, unseated |

What an allocation buys, AAA and diesel: $2,500 asked (a Rookie holds $1,250) carries $37; $10,000 carries $150 as a
Rookie and $301 after the first week ($35 to $74 a week); from $20,000 the locked market limit ($500) binds. Gold
and silver stop at about 90 contracts an event whatever the stake: the book, not the capital (3 recorded events).

Three readings:
1. **P4-07 is the fund's best-evidenced seat and the most likely to be halved by luck.** $100 an event on $1,250 is 8%
   of the bot a loss; at the plan rate more than half of the paths reach -10% inside 20 bet days, though the cell
   pays in every one of them on average. The remedy is one line in `pods/P4/allocations.json`, not a smaller cap.
2. **P6-06 can triple inside the same risk, and cannot: its BANDS stop at $12.** A mutant with wider caps is a
   quant job; the book then limits it to about 90 contracts an event.
3. **The whole cell, at the locked limits, is worth about $90 to $170 a week to the fund**: 0.5% to 0.9% a year on
   $1,000,000. That is what the fund's one confirmed edge can earn as a taker. It is worth seating properly, and
   it is not enough: the desks still need a second edge, or a way to take this one as a maker.

## HO-FUND-003 (NO on rungs under 10c, the last two hours, nine daily ladders)

| | events lost / events | rate | 90% bound |
|---|---|---|---|
| pool, in sample | 6 / 542 | 1.1% | 1.8% |
| pool, out of sample | 10 / 532 | 1.9% | 2.8% |

Stake 97.5c, a win makes 2.5c: the bet breaks even at 2.5% lost when a lost event costs the stake. **Plan rate 2.8%:
-0.30c a contract: PROBE ONLY**, for the pool and for every desk's slice (P1-04 Brent, P3-05 natgas, P4-08 AAA).
The look's t of 7.72 by close day is real and is a statement about something else: the look scores one contract
spread evenly over the event's rungs in the band (1.8 an event), so a lost event cost 63c on average, and a day
holds 4.5 events. On that scoring the plan edge is +0.66c (`--even-spread`: $217 an event at a $30,000 bot, $41 to
$95 a week). A file that takes one or two rungs nearest the money is not that bet: it holds the rung that pays
YES. Out of sample 10 events lost of 532 against the 13.3 a break-even bet would lose: not a result on its own.
So: the three 003 seats are probes and should stay at $20 (P4-08 is at $75, 375% of its card), and a file meant
to carry size on this cell has to buy every rung of the band in equal size, and be shown to on recorded books.
This is backlog 4 of the loop (a t on a short-tail payoff) in numbers; the vault's rule is the owner's.

## The recorded books (backlog 2, in part)

Each card lists the recorded events of its cell with the contracts its stake would have got. HO-FUND-005's pool: 16
events, +6.46c an event at equal weight, **+12.47c a contract weighted by the contracts got** (+$396 on 3,175
contracts at the $326 stake), because the one losing event (gold 12-30) showed 0.26 contracts. That is the same
fact as the pooled file's 9-of-9 replay: a taker cannot lose where nothing is offered, and 16 events cannot say
whether thin books lose more often. HO-FUND-003's pool: 55 events, -1.25c at equal weight, +0.29c weighted.

## Not checked

The plan rate is a rule, not an estimate: a stricter bound (each series alone) makes every slice a probe, a looser
one (the pooled point) doubles every stake. The ladder run treats all events of a day as one outcome and ignores
the mark on the bid at entry. The contracts are a mean over 3 to 16 recorded events. No file was run through the
engine at the card's stake: whether a $300 taker moves the quote is a live question.
