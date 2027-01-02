# The size card: what a confirmed cell is worth in dollars, and which limit binds

Written 2027-01-02 00:50Z by the Fable improvement run (Head of Engineering). Kind: sizing (the first of this loop).

## Goal and why (audit evidence)

The fund has two results that held on data nobody had read (HO-FUND-005: NO on 10-25c rungs in the last hour of
the daily ladders, +8.25c a close day, t 5.61 on 124 hold-out close days; HO-FUND-003: NO on rungs under 10c, +2.03c,
t 7.72 on 146). In the six hours after the verdict jobs went out every PM decided, and four seats were made. Their
sizes, from `fund/roster.json` and the files:

| seat | cell | series | cap an event | allocation (a Rookie holds half) |
|---|---|---|---|---|
| P6-06 | 005 | gold, silver | $10 ($6 a market; BANDS stop at $12) | $2,500 |
| P1-04 | 003 | Brent | $20 | $10,000 |
| P3-05 | 003 | natgas | $20 | $2,500 |
| P4-08 | 003 | AAA | $75 | $2,500 |
| P4-07 (since 12-28) | 005 | AAA, diesel | about $100 | $2,500 |

So the best evidence the fund has ever had is at work at $10 to $100 an event: at +8c a contract on a 85c stake,
a $10 event earns about $1. AUM at work is still under 0.1%, 14 days in. Nobody chose these numbers from a rule,
because there is none: the CIO's verdict note says "size on the pool's line and the weaker of the two samples for
the series, on the displayed size of recorded books, never on a row that has not lost" and gives no number;
`roles/PM.md` says "raise the seated bot to what the displayed size on recorded books supports". Each PM then
picked a figure by feel, and the figures differ tenfold for the same cell.

Three things decide what a short-tail seller can carry, and none of them is printed anywhere:
1. **The bot ladder.** `fund/risk.py` halves a bot at -10% of its own high-water mark and retires it at -15%. A bot
   that loses its whole stake about one event in ten is halved by ordinary luck unless one event is a small share
   of its allocation. P4-07 stakes about $100 on $1,250: two losses inside a winning streak of six end it. The
   allocation, not the cap, is the lever ($2,500 to $30,000 a bot, the PM's to set), and no PM has used it.
2. **The book.** The 005 cell on gold and silver showed a median of 42 contracts at the quote on recorded books
   (CIO note); AAA and diesel show thousands. A cap above what is displayed buys nothing.
3. **The edge that is safe to plan on.** Gold and silver: 0 YES in 79 hold-out events, 5 in 57 in sample. At the
   in-sample rate's upper bound the cell is break-even for those two series; at the pooled rate it pays 10c.

A size that ignores 1 gets the bot halved by noise (LESSONS has four of those); a size that ignores 2 is a
number on paper; a size from the better sample is the mistake the CIO warned about. A PM cannot weigh the three
in a 25-minute shift, so he writes $10.

**The improvement: `scripts/size.py`, one command that turns a look into dollars** for a desk's own series: the
stake per event each limit allows, which one binds, the allocation that would lift it, and what the seat is
then expected to make a week at the planning rate and at the pooled rate. Read-only, in sample plus the
published result of a look already made: it opens no hold-out market.

## Exact behaviour

`python3 scripts/size.py --look HO-FUND-005 --series KXGOLDD,KXSILVERD --pod P6 [--bot P6-06] [--alloc 10000]
[--out research/size/<name>.md] [--no-write]`

1. **Spec**: `research/holdout/prereg/<ID>.json` (tool `cell`: series, band, side, h, max_spread). `--series` must
   be a subset of the registration's series; default all.
2. **Evidence, per event** (nested rungs one bet):
   - in sample: `cell.collect` + `cell.score` on `panel.history_frames` (default readers: the hold-out is not read):
     events N, lost L (net < 0), mean stake (price + taker fee) and the bet days a week.
   - out of sample: the look's published per-series table (`research/holdout/results/<ID>.md`): events, losing
     events, net an event; the verdict class from its `**Hold-out verdict:` line.
   - recorded books: `panel.frames` (the engine's own frames), each event with the size displayed at the quote.
3. **The bet**: two-point per event. Stake c (cents a contract, the in-sample mean of price plus fee); a won event
   makes W (the mean in-sample win of the asked series); a lost event costs the WHOLE stake. (First draft: the
   mean loss of the pool's lost events. Dropped as the default when the HO-FUND-003 card came out at $499 an
   event: the look spreads one contract over the 1.8 rungs an event has in that band, so a lost event "cost" 63c,
   while a file holds the rung nearest the money and loses all of it. `--even-spread` keeps the measured loss for
   a file that really buys every rung equally.)
   - pooled rate = the asked series' losses over events, both samples: the optimistic line.
   - **plan rate = the larger of (a) the look's whole pool at the one-sided 90% Wilson upper bound (z 1.2816) of
     its weaker sample and (b) the asked series' own rate in their weaker sample.** (First draft: each series'
     own 90% bound. Dropped: every slice of 50 to 100 events is then at break-even and the card can only say
     PROBE; the pool is what was registered and what held. The slice's own bound is still printed, as `alone`.)
   - edge at each rate; Kelly share p / a - q / b with a, b the loss and the win per dollar staked, at the plan rate.
4. **Three stakes per event; the book is not one of them**:
   - Kelly: KELLY_FRACTION (0.25) x Kelly x the bot's capital / the mean number of events on a bet day.
   - bot ladder: the largest stake at which LADDER_DAYS (20) bet days at the plan rate halve the bot in at most
     LADDER_RISK (10%) of 4,000 seeded paths; all events of one day win or lose together. The answer depends only
     on stake / capital, so each path's threshold is computed in closed form and the stake is a quantile: exact,
     monotone, no grid. `fund.risk.BOT_HALVE` is read, never changed.
   - locked limits: `MAX_MARKET_LOSS_FRAC` x pod capital, and the subject limit min(1.5% x capital, 0.30 x room)
     from `data/site/data.json` over the most events one day has held (a day is one subject).
   - the book: what `execution.fill_fraction` of the displayed size buys on each recorded event. It does not cap
     the stake (a taker is cut to the book anyway); it sets the contracts the money lines count.
5. **The card**: the stake = the smallest of Kelly, ladder and locked; the binding one named. PROBE ($20) when the
   look is not CONFIRMED, the plan edge is not positive, there are under 20 in-sample events, or the three limits
   carry less than the probe. Expected contracts an event (recorded books; said plainly when fewer than 10
   events), dollars a week at both rates, the worst day and its share of the desk, the share of paths halved.
6. **What an allocation buys**: the same line for requested allocations $2,500, $5,000, $10,000, $20,000, $30,000
   (a Rookie holds half for 7 days), so the PM sees that the allocation is the lever.
7. **With `--bot`**: the seat's capital from `data/accounts/<BOT>.json`, its caps from the roster params over the
   file's PARAMS, the top of its BANDS: "seated at $X an event, N% of the card; the trader can go to $B inside
   BANDS; beyond that a mutant with wider caps, gated, and seated with --parent".
8. **The recorded events table** (backlog 2, in part): each recorded event of the cell with its net, the displayed
   size, the contracts the card's stake would have got and the dollars; the equal-weight mean beside the
   size-weighted one. A loss on a book that was not there shows as a row with 0 contracts.

## Files

- new `scripts/size.py` (read-only; imports `cell`, `engine.panel`, `fund.risk` constants).
- new `tests/test_size.py`.
- `roles/PM.md` (the verdict paragraph: run the card before you write a cap), `roles/CIO.md` (one line),
  `roles/_COMMON.md` (one short paragraph).
- `research/size/` first cards for the five seats, and a note with what they say.
- No engine, fund, strategy, data, roster, dispatcher or locked value. Nothing seated, no allocation written:
  the number is the PM's to use.

## Contracts to respect

- The hold-out is never opened: default `engine.panel` readers only; out of sample comes from the look's result file.
- `fund/risk.py` values are read, not changed. The Kelly fraction, the ladder risk and the probe size are the
  tool's own constants, stated in its docstring and printed on the card.
- Deterministic: the Monte Carlo uses `random.Random(SEED)`.
- `validate.py --strict`, the whole test suite and `drill.py` stay green.

## Plan

1. Pure functions first: `wilson_upper`, `kelly`, `halve_prob`, `ladder_stake`, `parse_look`, `card`.
2. Evidence readers on top of `cell.collect`.
3. Markdown, CLI.
4. Tests: the arithmetic by hand, monotonicity and determinism of the ladder, the parser on the real result file's
   shape, each PROBE branch, the binding limit, the book cut, the `--bot` comparison.
5. Run it for P6-06, P4-07, P4-08, P1-04, P3-05; read the cards critically; file them.
6. Role lines, log, commit.

## Edge cases

- A series with no hold-out events (KXTTFD) or none in sample: counted as 0 events, not an error.
- A look whose tool is not `cell` (HO-FUND-004 is a strategy file): refuse with a clear message.
- No recorded event: the money lines say "no recorded book: contracts unknown" and count the stake itself.
- 0 losses in both samples: q_plan is still positive (Wilson), and the card says "has not lost: unproven".
- Stake under one contract: PROBE.
- The desk's room near a line shrinks the locked stake; an Amber desk trades half size (printed).

## Acceptance checks

- `python3 -m pytest -q tests` passes with the new tests; `validate.py --strict` valid; `drill.py` passed.
- The card for HO-FUND-005 / gold+silver / P6 reproduces the in-sample event count of `cell.py` for those series
  and the hold-out rows 36 + 43 events, 0 lost.
- Running the same command twice gives the same card byte for byte.
- A card is printed for each of the five seats and the binding limit is named on each.
