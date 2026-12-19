# KXNCAAWBGAME: does a pre-tip post-only maker earn the spread? (P2 research, 2026-12-09)

Script: `python3 pods/P2/research/wcbb_book.py`. It reads only `data/snaps`. The sample is 35 snaps: 10 on 12-02 (00:09–04:45) and 25 on 12-09 (01:36–13:51). Every market has fee `['k', 1.0, 0]` (maker-free) and close − exp = 45 h. Tip is taken as close − 48 h. **No market in the snaps carries a `result`, so the settlement section (§6) has n = 0.**

## Coverage
- 12-02: the first 9 snaps hold 8–12 markets each. The 04:45 snap holds 168 markets in 114 events.
- 12-09: each snap holds 117–145 markets in 81–92 events. Both legs are present in 35–53 events per snap.
- Two-sided observations by hours to tip:

| post-tip | <1h | 1–6h | 6–24h | 24–48h | 48–96h |
|---|---|---|---|---|---|
| 20 | 6 | 46 | 1,438 | 551 | 938 |

## Book quality before tip (n = 2,979)
- **Spread:** p10/p50/p90 is 1/3/6c. 71.0% of books are ≥ 2c wide, 29.0% are 1c and 17.7% are ≥ 5c.
- **Touch size:** median 19 on the bid and 100 on the ask.
- **Trading:** median vol24 is 39.5, and only 4.0% of books have vol24 < 1.
- **Not template books:**
  - No single (bid size, ask size) pair appears in more than 10 events in any snap.
  - 0–3% of touch sizes are multiples of 100.
  - Spreads are mixed between 1c and 4c.
  - A 2-lot size sits at 26–43 touches per snap, and a 250-lot size at 7–17.

## Flow (change in volume between consecutive snaps less than 45 minutes apart)

| hours to tip | windows | share with a print | contracts | median print |
|---|---|---|---|---|
| >48h | 1,108 | 2% | 1,404 | 12 |
| 24–48h | 552 | 4% | 659 | 16 |
| 6–24h | 1,539 | 35% | 175,032 | 28 |
| 1–6h | 51 | 76% | 16,010 | 185 |
| <1h | 10 | 80% | 35,424 | 2,845 |
| post-tip | 25 | 88% | 241,384 | 7,620 |

51% of all volume traded after tip.

## Two-leg check (1,038 event-observations)
- **Sum of the two mids:** p10/p50/p90 = 98.5/100/101c.
- **Mirrored legs:** the two legs mirror each other in only 250 of 1,038 observations.
- **Quoting 1c inside:** this was tested on 1,379 leg-observations with room (spread ≥ 2c). A bid would have crossed the other leg's value 239 times and an ask 304 times, so 39% overall.
- **Crossed books:** 70 crosses in 10 events, almost all 1c and 1–250 lots, lasting up to 21 snaps. Takers left them alone.

## Markouts of a quote joining the touch
Values are in cents per contract and use the no-vig value or the market's own mid.

| case | n | edge at t | next snap | last snap before tip |
|---|---|---|---|---|
| nv bid, all | 1,876 | +1.43 | +1.43 | +1.42 |
| nv ask, all | 1,876 | +1.32 | +1.32 | +1.32 |
| ask, filled (lifted) | 399 | +0.84 | +0.65 | +0.79 |
| bid, filled (hit) | 71 | +0.58 | **−0.06** | **−0.21** |
| no print | 2,187 | +1.6–1.7 | +1.6–1.7 | +1.7 |

- When a print happened the value moved more: mean |move| 0.41c with a print vs 0.33c without.
- **Caveat: these markouts are almost circular.** The "last snap before tip" was a median 26.1 h before tip, and only 0.1% of them were within 2 h of tip. The snaps miss the hours when the line moves, and they have no settlement data.

## Live books (connector, 12-09)
| market | touch (price × size) | spread | depth within 4c (YES bids / NO bids) |
|---|---|---|---|
| CLMB | 0.58×80 / 0.59×643 | 1c | 552 / 1,938 |
| ND | 0.36×45 / 0.38×1,114 | 2c | 1,800 / 3,058 |
| UNH | 0.40×187 / 0.43×46 | 3c | 288 / 978 |
| ULL | 0.47×210 / 0.49×246 | 2c | 415 / 1,065 |

No maker shows round sizes at both touches. The round blocks sit deeper in the book (4,000, 3,262, 2,017).

## Verdict: marginal
The flow is real, there is room in the spread, and takers mostly lift asks. But the edge a fill actually earns is about 0.5–0.8c, bid fills are already adverse, and the data cannot test the closing line.

## Risks
1. **The closing-line move is untested.** It falls in the last 6 h, where the sample has 61 windows and no results.
2. **Fills come when the book is 1c wide, behind a queue of 20–100 lots.** The edge left is about half a tick.
3. **The legs disagree 39% of the time, and there is no external fair.** A 1c-inside quote often goes through the other leg's value.
