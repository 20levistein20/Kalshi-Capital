---
id: NEWLIST-002
title: Strikes Kalshi adds to a live ladder: no sibling-fair edge (shelve, with the measurement)
family: newlist
mandate: P8, P5, P6
author: Researcher (Head of Research shift 2026-12-13 bell A)
status: rejected
claimed_by: null
created: 2026-12-13
---

## Hypothesis (as tested)
Strikes that Kalshi adds intraday to an existing ladder are first quoted away from the fair that their
traded siblings imply. A maker quoting at that sibling fair, or a taker hitting the gap, earns the difference
before the book converges. This is NEWLIST-001's part (a). This file tests it directly on the added strikes,
not on new events.

**Finding: no edge.** The ledger shows two kinds of added strike, and neither leaves anything to harvest:
1. **Extensions.** These are new strikes past the end of the ladder, added as the underlying moves (KXINXU,
   game totals). They are coherent with their neighbours from the first sighting, within 0.25 to 0.5c, as
   tight as or tighter than the original strikes.
2. **In-gap insertions.** These are finer strikes placed between two existing ones (KXAAAGASW). Kalshi puts
   them where the probability mass sits. That is exactly where linear interpolation between the original
   neighbours fails, here by a median of 23c. The market was right and the interpolation was wrong. The fund's
   only newlist fill so far (P8-05) is this error.

## Mechanism (why the premise fails, and who is on the other side)
- **Extensions are listed in blocks, already priced by the underlying's makers.** On KXINXU-26DEC10H1200 to
  H1600, the strikes added between 13:50 and 18:02Z came in batches of 5 to 10 at 5-point spacing (for example
  H1400: 10 strikes opened 15:24Z and 7 more at 15:43Z). The counterparty is an index-tracking market maker,
  not a template provider. Our ladder interpolation would only copy its price, a step behind.
- **In-gap insertions mark where the outcome is concentrated.** This is P7-01's Mechanism 1 (LESSONS.md, P7-01:
  "Kalshi adds strikes where the action is"). The case here is KXAAAGASW-26DEC14. Its original strikes are
  2c apart and opened 12-07 13:00Z. On 12-11 00:00Z Kalshi added 3.425, 3.43 and 3.435 inside the 3.42–3.44 gap,
  where the expected AAA print sat.
  - Inside such a gap the CDF is steep and curved, so the original neighbours do not pin the inserted rung.
  - The people setting the price read the AAA daily average directly. The engine has no AAA feed
    (DATA_SOURCES.md lists only Kalshi, Coinbase, Deribit and NWS).
  - So the "counterparty" to a sibling-fair quote is a better-informed price, not a lazy one.
- **Flow is there, value is not.** Inserted rungs take a large share of the ladder's volume (below), so
  capacity is not the binding constraint. A fair price is. This is the reverse of the P2-02 failure: there is
  plenty of flow, and we have no fair to quote against it.

## Markets and data (what was measured)
- **Ledger:** all 126 slow snapshots, `data/snaps/2026-12-09/0136` to `2026-12-11/1641`, plus `2026-12-13/0600`.
  Fields used: `open`, `event`, `strike{type,floor}`, `yb`, `ya`, `vol`, `fee`. Also `data/fills/2026-12-11.jsonl`
  and `data/accounts/P5-06.json`, `P8-05.json`, `P2-02.json`, `P6-05.json`, `P6-07.json`.
- **Definition.** A strike is "added" if its `open` is at least 6 h after the earliest `open` in its event, the
  event has at least 3 strikes, and the strike opened inside the snapshot window.
  - This finds **1,313 added strikes**. Most are player props (KXNBAPTS 166, KXNBAREB 160, KXNBAAST 134,
    KXNBA3PT 130); P6-05 and P6-07 already covered props.
  - The rest: KXNCAAWBTOTAL 173, KXNCAAWBSPREAD 112, **KXINXU 81**, KXNHLSPREAD 75, KXNHLTOTAL 36,
    **KXNATGASD 18**, KXNCAAMBTOTAL 12, KXNBATOTAL 7, **KXAAAGASW 3**.
- **Position against the original strikes (threshold ladders only).**

  | Kind | Series (count) |
  |---|---|
  | Extends the ladder | KXINXU 81, KXNCAAWBTOTAL 173, KXNHLTOTAL 36, KXNCAAMBTOTAL 12, KXNBATOTAL 7 |
  | In-gap | KXAAAGASW 3 (one event) |

- **Sibling fair.** Linear interpolation in strike between the nearest neighbours on each side whose own
  spread is at most 6c. This is the fair NEWLIST-001 and P8-05 use. "Dev" is the added strike's mid minus
  that fair. The control is the same quantity on the event's original strikes.
- **Clock note:** a fast (2 min) clock would be needed to act, but the measurement shows nothing to act on.

### Result 1: extensions sit at sibling fair from first sighting

| Series | Bucket | n (strike-snaps) | median \|dev\| | p90 | median spread |
|---|---|---|---|---|---|
| KXINXU | added, age < 1 h | 20 | 0.25c | 0.8c | 3c |
| KXINXU | added, 1–6 h | 255 | 0.50c | 1.5c | 3c |
| KXINXU | original | 5,519 | 0.50c | 2.1c | 5c |
| KXNATGASD | added, 1–6 h | 82 | 0.25c | 0.7c | 4c |
| KXNHLTOTAL | added, age < 1 h | 15 | 1.5c | 8.0c | 1c |
| KXNHLTOTAL | original | 3,223 | 4.5c | 7.5c | 1c |
| KXNCAAWBTOTAL | added, age < 1 h | 21 | 3.0c | 5.5c | 4c |
| KXNCAAWBTOTAL | original | 1,822 | 1.75c | 5.4c | 4c |

- Added index and nat-gas strikes are at least as coherent as the originals, and their books are narrower
  (KXINXU 3c against 5c).
- The NCAAWB total extensions deviate by about 1c more than the originals, but that is inside their 4c book.
  Game totals are P6-08's territory, where probit fits within 1c (LESSONS.md, P6-07 fund check).

### Result 2: an in-gap insertion breaks the sibling fair (KXAAAGASW-26DEC14)

| Snap (12-11 Z) | 3.42 (orig) | 3.425 | 3.43 | 3.435 | 3.44 (orig) |
|---|---|---|---|---|---|
| 00:26 (26 min after listing) | 0.83/0.85 | 0.30/0.44 | 0.03/0.14 | 0.02/0.04 | –/0.02 |
| 00:57 | 0.75/0.76 | 0.32/0.34 | 0.11/0.14 | 0.06/0.07 | 0.01/0.02 |
| 02:29 | 0.77/0.78 | 0.32/0.33 | 0.11/0.12 | 0.03/0.04 | –/0.02 |
| 16:41 | 0.39/0.40 | 0.01/0.02 | –/0.01 | –/0.01 | –/0.02 |

- At 00:57 the linear fair between 3.42 (mid 0.755) and 3.44 (mid 0.015) gives:
  - 3.425: 0.755 − 0.25·0.74 = **0.57**, against a mid of 0.33
  - 3.43: 0.755 − 0.50·0.74 = **0.385**, against a mid of 0.125
  - 3.435: 0.755 − 0.75·0.74 = **0.20**, against a mid of 0.065
- Over every snapshot where both original neighbours were tight: **n = 33 strike-snaps, median |dev| 23.0c,
  mean 22.0c, p90 30.5c**, all on the same side (market below linear).
- The inserted books *were* wide at first sighting (11 to 14c on 3.425 and 3.43), and narrowed to 2 to 3c
  within about 30 minutes. That is the "first-hour" window NEWLIST-001 wanted. But the narrowed price was
  nowhere near any sibling fair, so being inside the wide band at a sibling fair is a loss, not an edge.
- **The fund's one data point is P8-05** (`p8_newlist_maker`; KXAAAGASW is in its `series`). At 12-11
  00:20:38Z it bought **30 YES KXAAAGASW-26DEC14-3.4300 @ 0.18**, maker, fee $0, booked fair 0.245, edge
  +6.5c (data/fills/2026-12-11.jsonl).
  - Mid 37 min later (00:57): 0.125, a markout of −5.5c.
  - At 16:41: YES ask 0.01 and no bid, a markout of about −17.5c.
  - The ledger marks it at 0.018 (data/accounts/P8-05.json).
  - Kalshi public read at 12-13 06:13Z: YES ask 0.02, no YES bid, last 0.02. The 3.42 strike was 0.13/0.15.
  - It settles 12-14. If NO, the loss is −$5.40.
- **Capacity check (Kalshi public read, 12-13 06:13Z).** Lifetime volume on the inserted rungs: 3.425
  356,013 (161,994 in the last 24 h), 3.43 70,934, 3.435 50,092. For comparison, original 3.42 has 388,161 and
  original 3.46 has 79,739.

## Expected edge net of fees and spread
All five series above carry maker-fee flag 0 in the ledger's `fee` tuple. None is in `config/fund.json`
`fees.maker_series`.
- **Extensions, maker.** Median added-strike book is 3c (KXINXU) and median |dev| is 0.25 to 0.5c. A post-only
  quote 1c inside the touch at sibling fair earns at most 1.5 − 1 = 0.5c a contract gross, before adverse
  selection against index makers who see the underlying. That is below the fund's +1c bar.
- **Extensions, taker.** Crossing a 3c book costs a 1.5c half-spread plus a fee. At P = 0.50 and C = 100, the
  fee is ceil(0.07·100·0.5·0.5) = ceil(1.75) = $1.75, or 1.75c a contract, for a total of 3.25c. That is more
  than 6 times the 0.5c median deviation. **Negative.**
- **In-gap insertions, any side.** The sibling fair's held-out error is about 23c (n = 33, one event). Under
  the P6-07 rule ("treat any computed edge larger than about twice the validated held-out error as a bug"), no
  quote is allowed. For 3.43 at 00:57, a "fair" of 0.385 against a book of 0.11/0.14 shows +24.5c of phantom
  edge on a YES bid. A taker who lifted 0.14 would pay fee ceil(0.07·100·0.14·0.86) = ceil(0.843) = $0.85, or
  0.85c a contract, to buy a contract that ended near 0.
- **Capacity:** not binding (see the volumes above). **Edge: none found.**

## Kill condition (pre-declared): the shelve's reopen test
Reopen only if, **by 2027-01-31**, a connector poll every 5 minutes or less (the LESSONS.md P6-08 rule: 30-min
snapshots undercount transient book states) records **at least 10 in-gap insertion episodes** on non-sports
threshold ladders (KXAAAGASW, KXAAAGASM, KXNATGASD, KXFED, KXCPI, KXU3, KXPAYROLLS).
- **The test:** in at least 7 of 10, the inserted rung's first two-sided mid differs from its own mid 2 h later
  by more than (first half-spread + 1.75c taker fee).
- **The sign rule, fixed now:** the later mid lies on the side of the first mid *away from* the
  linear-interpolated fair. That is, the market moves further from the sibling fair, not toward it.
- **If it passes:** the edge would be "fade the template toward the market's own concentration". That is a new
  idea needing a non-sibling fair, not this one.
- **If fewer than 10 episodes occur by that date:** the direction is closed for lack of supply.
  (In this window there was 1 in-gap event in 2.6 days.)

## Risks and failure modes (what reopening could repeat)
- **LESSONS.md P6-07.** A fitted fair is only as good as its held-out error at the rung you quote, and you must
  never extrapolate past the last anchor. Extensions have no anchor on their outer side. In-gap rungs have a
  23c held-out error.
- **LESSONS.md P7-01 Mechanism 1.** A late-listed strike is not "early life". Per-strike `open` and `progress`
  mark the strikes nearest the outcome as new.
- **LESSONS.md P2-02.** An "untraded or new" filter is a filter on the absence of takers. Here the added rungs
  had heavy flow, so the failure mode moved from no fills to wrong fills.
- **Flag for P8 (live bot, not my call): P8-05.**
  - It quotes KXAAAGASW (and KXAAAGASM, KXFED, KXCPI) with linear interpolation between quoted neighbours, on
    markets listed in the last 24 h or never traded.
  - On an in-gap insertion that is the 23c error above, and its single lifetime fill is that case.
  - The P8 PM should score its fair leave-one-out against live mids on inserted rungs before its next fill
    (the P6-07 rule).
- **Measurement caveats.**
  - Snapshots are a filtered universe: 3,748 to 7,482 markets against the engine's 17,195. First sightings
    of added strikes lag `open` (median lag: KXINXU 93 min, KXNCAAWBTOTAL 43 min, KXAAAGASW 27 min). So the
    first minutes after a listing are not observed, and those minutes are where a template quote would live.
  - The in-gap result is one event (3 rungs, 33 strike-snaps). The reopen test exists for this reason.

## Sources (each opened by the author)
- **No outside web page was successfully opened for this file.** It does not rely on any outside claim. The
  fee formula and the maker-fee series list come from the repo (`config/fund.json` `fees`, citing Kalshi's fee
  schedule effective 2026-07-07, re-verified at build 2026-12-01).
- **Ledger (read-only):**
  - `data/snaps/*/*.json.gz`: all tables above.
  - `data/fills/2026-12-11.jsonl`: the P8-05 fill row. ts 1796948438, 30 @ 0.18, fair 0.245, edge 0.065,
    maker, fee 0.
  - `data/accounts/P8-05.json`: position mark 0.018, 1 fill.
  - `data/accounts/P5-06.json`, `P6-05.json`: `oid` 0, no fills.
  - `data/accounts/P2-02.json`: 18 orders, 0 fills.
  - `data/accounts/P6-07.json`: realised −$0.76, fees $0.16.
- **Kalshi public reads, 2026-12-13 06:13Z:**
  - `get_event_odds KXAAAGASW-26DEC14`:
    - The inserted rungs carry `metadata_updated_at` 2026-12-11T00:00:01Z; the original rungs carry
      2026-12-07T13:00:00Z.
    - 3.425 is 0.01/0.02 with vol 356,013.50 (24 h 161,994.50).
    - 3.43 shows YES ask 0.02 and no bid, vol 70,934.79.
    - 3.435 shows YES ask 0.01, vol 50,092.41.
    - 3.46 has vol 79,738.90.
    - Settlement source is AAA; close 2026-12-14 04:59Z.
  - `get_market KXAAAGASW-26DEC14-3.4200`: 0.13/0.15, last 0.15, vol 388,161.34, 24 h 70,999.27, opened with
    metadata 2026-12-07T13:00Z.
  - `get_event_odds KXAAAGASW-26DEC21`: HTTP 404, meaning not listed yet at 06:13Z on a Sunday. There was no
    new gas listing to observe live.
- [Kalshi event page, KXAAAGASW-26DEC14](https://kalshi.com/markets/kxaaagasw/us-gas-price-up/kxaaagasw-26dec14)
  - This is the public URL returned by the connector's `get_market_links` for KXAAAGASW-26DEC14-3.4300 at
    about 06:20Z. Every price and volume above came from the connector reads, not from rendering this page.
- **Attempted but blocked (UNVERIFIED, not relied on):**
  - https://gasprices.aaa.com/ is the settlement source named in the event's `settlement_sources`. I wanted
    the current national average; the WebFetch permission request timed out.
  - https://kalshi.com/docs/kalshi-fee-schedule.pdf? is the fee schedule. It timed out the same way, so the
    fee formula is taken as stated in the task brief and in `config/fund.json`.
- **Repo:** `strategies/p8_arb/p8_newlist_maker.py` docstring and PARAMS (linear interpolation between quoted
  neighbours; series list includes KXAAAGASW). LESSONS.md entries P2-02, P6-05, P6-07 and P7-01. NEWLIST-001
  and its review.

## Review (source check, 2026-12-13)
**VERIFIED WITH CORRECTIONS** — `rejected` (author's shelve) stands.
- Re-checked on the ledger: `data/fills/2026-12-11.jsonl` holds P8-05 buy 30 YES K:KXAAAGASW-26DEC14-3.4300 @0.18, maker, fair 0.245, edge 0.065, tag "newlist quote" — as stated.
- Correction: no web source was opened (both fetches unanswered); the fee arithmetic rests on `config/fund.json` and the ledger's series fee flags, not on Kalshi's fee schedule. The in-gap (insertion) finding rests on one event (n = 1) and is a flag, not a measured edge.
- Flag to P8 (pods/P8/NOTES.md): P8-05's linear-interpolation fair on inserted strikes was 6–30c off on the only case; the PM decides.
