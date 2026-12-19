# FOMC-eve maker replay: Dec 9 2026 meeting (shortlist idea 2, fill feasibility)

*2026-12-10, P5 researcher (Opus), for PM Celeste Navarro. Read-only on `data/`. Script: `pods/P5/research/fomc_eve_replay.py`
(run from the repo root; `--books` prints the per-snapshot table below, `--fair sister` and `--q N` the sensitivities).
Every number here is printed by that script or comes from a public `get_market` call made 2026-12-10 19:51Z.*

## 1. The meeting and its markets
- Statement 2026-12-09 19:00Z. **Outcome: +25bp hike, 0 dissents.** Every result below is `get_market` `result`, status `finalized`.
- **Every Fed-meeting market seen in the snaps never traded after 19:00Z.** Combos, KXFED-26DEC and the named-dissent markets
  closed at 18:55Z. KXFEDDECISION and KXFOMCDISSENTCOUNT closed at 18:59Z. None of them appears in a snapshot from 19:27Z on.
  The replay window is therefore 01:36Z to the close (the first snapshot is 01:36Z; no Dec 8 snaps exist). "After the decision"
  can mean only settlement.
- Snapshot coverage: the combo, dissent and decision books are in every 30-min snapshot 01:36–18:26Z. The last snapshot
  holding a combo is 18:26Z; for the decision and dissent-count books it is 18:56Z. KXFOMCDISSENTCOUNT-26DEC-0 appears only from
  03:08Z, KXFEDDISSENT-CHRI from 04:39Z, -LORI from 15:23Z, and KXFEDCOMBO-25C-0 only 17:25–18:26Z. They enter by vol24
  discovery: of these series only KXFEDCOMBO is in P5's `series_by_pod`.
- The window from the last snapshot to the close is closed with the final `get_market` record: `volume_fp` and
  `last_price_dollars`. It is marked `(final)` in the output.

| market | result | final volume | final last | note |
|---|---|---|---|---|
| KXFEDDECISION-26DEC-H25 | yes | 17,864,077 | 0.98 | 98/99 all day, 1c spread |
| KXFEDDECISION-26DEC-H0 / H26 | no / no | 34,035,235 / 19,187,751 | 0.01 / 0.01 | C25/C26: NO by mutual exclusivity (not fetched one by one) |
| KXFED-26DEC-T4.00 / T4.25 | yes / no | 913,382 / 1,365,639 | 0.99 / 0.02 | T2.75–T3.75 at 99c with no ask; T4.50 1c ask only |
| KXFEDHIKE-2-26DEC31 | yes | 939,911 | 0.99 | 97/98–98/99 |
| **KXFEDCOMBO-26DEC-25H-0** | **yes** | 129,105 | **0.37** | 63/65 at 01:36Z → 47/52 at 18:26Z |
| **KXFEDCOMBO-26DEC-25H-T0** | **no** | 38,221 | **0.65** | 35/39 → 46/47 |
| KXFEDCOMBO-26DEC-0-0 / 0-T0 / 25C-0 / 25C-T0 | all no | 15,447 / 29,251 / 27,652 / 8,508 | 0.03/0.03/0.01/0.01 | no YES bid all day (1–2c ask) |
| **KXFOMCDISSENTCOUNT-26DEC-0** | **yes** | 68,273 | **0.58** | 61/64 → 50/59; last 0.38 at 18:56Z |
| KXFEDDISSENT-26DEC-CHRI / LORI | no / no | 10,539 / 5,022 | 0.29 / 0.15 | Waller 21/28 → 20/28; Logan 5/7 → 2/7 |
| KXFEDMENTION-26DEC-* (9) | — | — | — | press-conference words; not a meeting-outcome market, excluded |

Flow per market from the script (dv = Δ lifetime vol to the next observation; "last 3h" = windows starting ≤3h before close):

| market | windows | with dv>0 | dv total | dv last 3h | median spread |
|---|---|---|---|---|---|
| KXFEDCOMBO-25H-0 | 34 | 25 | 16,635 | 4,850 | 2c |
| KXFEDCOMBO-25H-T0 | 34 | 20 | 12,332 | 6,612 | 4c |
| KXFOMCDISSENTCOUNT-0 | 32 | 22 | 29,104 | 19,823 | 1c |
| KXFEDDISSENT-CHRI / LORI | 28 / 7 | 14 / 4 | 3,827 / 1,394 | 1,621 / 144 | 5c / 2c |
| KXFEDCOMBO 0-0 / 0-T0 / 25C-T0 | 29 / 34 / 34 | 8 / 8 / 2 | 11,606 / 11,232 / 1,419 | 9,455 / 3,416 / 0 | no bid |
| KXFEDDECISION H0 / H25 / H26 / C25 / C26 | 35 / 35 / 35 / 34 / 34 | 35 / 35 / 33 / 33 / 30 | 8.77M / 3.93M / 1.34M / 1.40M / 0.20M | 3.44M / 0.94M / 0.75M / 0.49M / 0.09M | 1c or one-sided |
| KXFED T4.00 / T4.25 | 34 / 34 | 19 / 27 | 65,933 / 73,226 | 11,718 / 43,378 | 1c |
| KXFEDHIKE-2-26DEC31 | 35 | 25 | 69,054 | 0 | 1c |

All mid-price flow is in three books: 25H-0, 25H-T0 and DC0 (plus CHRI). Everything else trades at 1–3c or 97–99c on 1c
spreads with queues in the thousands to millions. The decision buckets, the ladder and KXFEDHIKE leave no room for a quote with
≥2c edge at or inside the touch (§3).

## 2. Per-snapshot books (the three mid-price books + CHRI)
Cell = `bid x size / ask x size`, `dv` = contracts to the next observation (to the final record for the last one),
`TT-`/`TT+` = the next observation's last trade is below this bid / above this ask (trade-through at the touch), `f` = declared
fair in cents (§3). The last two columns check the identities: 25H-0 + 25H-T0 should equal H25 (98.5), and h·d0 − mid(25H-0) is
the combo's gap to the dissent book.

| snap | H25 mid | 25H-0 | 25H-T0 | DC0 | CHRI | 25H-0+25H-T0 mids | h*d0 - mid(25H-0) |
|---|---|---|---|---|---|---|---|
| 12-09 01:36Z | 98.5 | 0.63x1475/0.65x1300 dv8 | 0.35x7/0.39x252 dv0 | - | - | 101.0 | - |
| 12-09 02:07Z | 98.5 | 0.63x1475/0.65x1292 dv0 | 0.34x113/0.38x100 dv0 | - | - | 100.0 | - |
| 12-09 02:37Z | 98.5 | 0.63x1475/0.65x1292 dv57 | 0.35x7/0.39x252 dv49 | - | - | 101.0 | - |
| 12-09 03:08Z | 98.5 | 0.63x1426/0.64x800 dv61 f61.6 | 0.35x200/0.38x30 dv61 TT+ f36.9 | 0.61x2009/0.64x537 dv200 f64.5 | - | 100.0 | -1.9c |
| 12-09 03:38Z | 98.5 | 0.63x1365/0.64x800 dv13 f62.1 | 0.35x200/0.39x180 dv13 f36.4 | 0.61x2009/0.65x3321 dv2035 TT- f64.5 | - | 100.5 | -1.4c |
| 12-09 04:09Z | 98.5 | 0.63x1359/0.64x950 dv25 f60.6 | 0.34x313/0.38x247 dv25 TT+ f37.9 | 0.6x1333/0.63x500 dv43 f64.5 | - | 99.5 | -2.9c |
| 12-09 04:39Z | 98.5 | 0.63x1334/0.64x950 dv26 f61.1 | 0.35x200/0.38x250 dv26 TT+ f37.4 | 0.61x50/0.63x568 dv26 f64.5 | 0.21x1/0.28x34 dv10 | 100.0 | -2.4c |
| 12-09 05:10Z | 98.5 | 0.63x1307/0.64x350 dv15 f60.6 | 0.35x200/0.38x250 dv0 f37.9 | 0.61x25/0.62x69 dv0 f64.5 | 0.21x1/0.27x10 dv0 | 100.0 | -2.9c |
| 12-09 05:40Z | 98.5 | 0.63x1307/0.64x335 dv488 TT+ f60.6 | 0.35x7/0.39x1723 dv25 f37.9 | 0.61x25/0.62x2069 dv0 f64.5 | 0.24x1/0.27x1 dv0 | 100.5 | -2.9c |
| 12-09 06:11Z | 98.5 | 0.63x1325/0.65x10 dv0 f60.6 | 0.36x1/0.39x2123 dv0 f37.9 | 0.61x25/0.62x2069 dv2 f65.0 | 0.22x1/0.27x10 dv0 | 101.5 | -3.4c |
| 12-09 06:42Z | 98.5 | 0.63x1283/0.65x11 dv0 f60.6 | 0.35x7/0.39x2001 dv0 f37.9 | 0.61x23/0.62x2069 dv13 f65.0 | 0.23x1/0.28x10 dv0 | 101.0 | -3.4c |
| 12-09 07:13Z | 98.5 | 0.63x1325/0.65x10 dv756 f60.6 | 0.35x7/0.39x749 dv1260 f37.9 | 0.61x10/0.62x2069 dv0 f65.0 | 0.23x1/0.28x10 dv0 | 101.0 | -3.4c |
| 12-09 07:43Z | 98.5 | 0.63x665/0.65x200 dv49 f60.6 | 0.34x763/0.38x10 dv49 TT+ f37.9 | 0.61x15/0.62x2069 dv31 f65.0 | 0.24x1/0.27x1 dv0 | 100.0 | -3.4c |
| 12-09 08:14Z | 98.5 | 0.63x574/0.65x200 dv14 f60.6 | 0.34x763/0.38x100 dv0 f37.9 | 0.61x15/0.62x2038 dv0 f65.0 | 0.23x201/0.29x19 dv0 | 100.0 | -3.4c |
| 12-09 08:45Z | 98.5 | 0.63x616/0.65x210 dv0 f60.6 | 0.35x7/0.39x98 dv0 f37.9 | 0.61x15/0.62x2038 dv7 f65.0 | 0.24x1/0.29x19 dv0 | 101.0 | -3.4c |
| 12-09 09:16Z | 98.5 | 0.63x616/0.65x200 dv0 f60.6 | 0.35x7/0.39x98 dv0 f37.9 | 0.61x8/0.62x2038 dv0 f65.0 | 0.24x1/0.28x1 dv0 | 101.0 | -3.4c |
| 12-09 09:46Z | 98.5 | 0.63x616/0.66x450 dv987 TT- f60.6 | 0.36x1/0.39x98 dv2270 TT+ f37.9 | 0.61x8/0.62x2038 dv0 f65.5 | 0.23x201/0.28x19 dv0 | 102.0 | -3.9c |
| 12-09 10:17Z | 98.5 | 0.59x419/0.63x650 dv0 f60.6 | 0.38x7/0.42x200 dv0 f37.9 | 0.61x8/0.62x2038 dv0 f61.9 | 0.23x201/0.3x150 dv0 | 101.0 | -0.4c |
| 12-09 10:48Z | 98.5 | 0.59x419/0.63x510 dv0 f60.6 | 0.39x1/0.43x149 dv0 f37.9 | 0.61x8/0.62x2038 dv5 f61.9 | 0.25x1/0.3x150 dv32 | 102.0 | -0.4c |
| 12-09 11:18Z | 98.5 | 0.59x419/0.63x450 dv8 f60.6 | 0.39x1/0.42x300 dv0 f37.9 | 0.61x3/0.62x2049 dv0 f61.9 | 0.24x1/0.31x7 dv3 | 101.5 | -0.4c |
| 12-09 11:48Z | 98.5 | 0.59x412/0.63x450 dv159 TT+ f60.6 | 0.38x7/0.42x200 dv0 f37.9 | 0.61x3/0.62x2049 dv667 f61.9 | 0.25x4/0.31x18 dv3 TT+ | 101.0 | -0.4c |
| 12-09 12:19Z | 98.5 | 0.59x316/0.64x650 dv0 f60.6 | 0.37x7/0.42x200 dv0 f37.9 | 0.61x3/0.62x1425 dv0 f62.4 | 0.25x4/0.31x7 dv60 TT+ | 101.0 | -0.9c |
| 12-09 12:50Z | 98.5 | 0.59x316/0.63x500 dv270 f60.6 | 0.37x7/0.41x500 dv497 TT+ f37.9 | 0.61x3/0.62x1425 dv300 f61.9 | 0.27x100/0.31x1 dv0 | 100.0 | -0.4c |
| 12-09 13:21Z | 98.5 | 0.59x46/0.63x500 dv0 f60.6 | 0.37x7/0.42x40 dv0 f37.9 | 0.61x57/0.62x1114 dv447 TT- f61.9 | 0.27x100/0.33x5 dv0 | 100.5 | -0.4c |
| 12-09 13:51Z | 98.5 | 0.59x46/0.6x500 dv998 TT+ f57.1 | 0.37x207/0.43x40 dv222 f41.4 | 0.57x425/0.59x65 dv1276 TT+ f60.4 | 0.27x100/0.32x5 dv29 TT+ | 99.5 | -2.4c |
| 12-09 14:22Z | 98.5 | 0.59x450/0.66x10 dv16 f57.1 | 0.36x7/0.41x450 dv26 f41.4 | 0.56x447/0.6x607 dv0 f63.5 | 0.31x1500/0.35x250 dv18 | 101.0 | -5.4c |
| 12-09 14:52Z | 98.5 | 0.58x450/0.6x200 dv1606 TT- f56.1 | 0.37x7/0.41x424 dv128 TT+ f42.4 | 0.55x360/0.59x21 dv2277 f59.9 | 0.32x5/0.35x249 dv1491 | 98.0 | -2.9c |
| 12-09 15:23Z | 98.5 | 0.56x56/0.57x2 dv6082 TT+ f58.6 | 0.37x9/0.42x71 dv1006 f39.9 | 0.59x300/0.6x837 dv116 f57.4 | 0.28x2/0.34x3 dv14 | 96.0 | +2.1c |
| 12-09 15:53Z | 98.5 | 0.59x454/0.65x58 dv148 TT- f58.6 | 0.36x14/0.4x462 dv63 TT+ f39.9 | 0.59x289/0.6x484 dv1835 TT- f62.9 | 0.28x20/0.34x4 dv547 TT+ | 100.0 | -3.4c |
| 12-09 16:24Z | 98.5 | 0.57x450/0.62x18 dv2077 f52.7 | 0.36x4/0.41x440 dv1915 TT+ f45.8 | 0.51x52/0.56x6 dv447 TT+ f60.4 | 0.28x20/0.32x23 dv0 | 98.0 | -6.8c |
| 12-09 16:55Z | 98.5 | 0.56x7/0.57x289 dv70 f57.1 | 0.42x1/0.46x217 dv126 TT+ f41.4 | 0.56x2/0.6x19 dv31 f57.4 | 0.28x20/0.32x23 dv78 TT+ | 100.5 | +0.6c |
| 12-09 17:25Z | 98.5 | 0.51x12/0.56x21 dv579 TT- f53.2 | 0.42x407/0.47x404 dv1023 TT+ f45.3 | 0.53x200/0.55x200 dv1816 f54.3 | 0.29x15/0.33x92 dv25 | 98.0 | -0.3c |
| 12-09 17:55Z | 98.5 | 0.42x450/0.49x443 dv2084 TT+ f55.2 | 0.48x105/0.59x11 dv2346 TT- f43.3 | 0.53x924/0.59x203 dv7980 f46.2 | 0.29x15/0.32x2 dv995 TT- | 99.0 | +9.7c |
| 12-09 18:26Z | 98.5 | 0.47x40/0.52x87 dv39 TT- f51.2 | 0.46x53/0.47x40 dv1202 TT+ f47.3 | 0.49x41/0.55x2302 dv9417 TT- f50.3 | 0.2x4/0.28x180 dv522 TT+ | 96.0 | +1.7c |
| 12-09 18:56Z | 98.5 | - | - | 0.5x44/0.59x44 dv131 | - | - | - |

Read-offs: in 29 of the 67 market-windows with volume on 25H-0, 25H-T0 and DC0, the next last trade was outside the touch. The combo pair's sum ranged
from 96.0 to 102.0 against H25 at 98.5. The combo-vs-dissent gap h·d0 − mid(25H-0) ranged from −6.8c (16:24Z) to +9.7c
(17:55Z). Between 17:25Z and 18:56Z the three books swung toward "a dissent", then part of the way back:
- 25H-0 mid went 53.5 → 45.5 → 49.5.
- DC0 last went 0.53 → 0.54 → 0.38 (18:56Z) → 0.58 (final).
- Waller (CHRI) went 31 → 30.5 → 24.

## 3. Pre-declared fair and maker rule (fixed before any fill was looked at)
- **Fair.** h = mid(H25), d0 = mid(DC0).
  - fair(25H-0) = h·d0 and fair(25H-T0) = h·(1−d0): the combo is the decision times the dissent structure. Independence is
    assumed, and because 1 − h ≈ 1.5c the hard Fréchet band is only 1.5c wide.
  - fair(DC0) = mid(25H-0)/h, from the complementary book.
  - Decision buckets: 1 − Σ other bucket mids. KXFED T4.00 = H25 + H26, T4.25 = H26, KXFEDHIKE-2 = H25 + H26. A one-sided 1c
    book uses its ask/2 (or (1+bid)/2), which is generous to quoting.
  - Named dissenters have no identity, only P(name) ≤ 1 − d0, and that bound never bound. They are not quoted.
  - If a needed mid is missing (a one-sided book, or DC0 before 03:08Z), the dependent market is not quoted.
- **Quote.** Post-only, Q = 25 lots, re-posted from scratch every snapshot. The queue resets each time, which is conservative.
  - Bid: the highest p in {yb + 1c, yb} with p < ya and p ≤ fair − 2c − maker fee per contract. q_ahead = ybs if the bid joins
    at yb, else 0. With no YES bid there is no touch, so no quote.
  - Ask: the mirror (NO bid at 1 − p), with q_ahead = yas if the ask joins at ya.
  - Maker fees come from `engine/fees.py`. All fills landed on maker-fee-free series (KXFEDCOMBO, KXFOMCDISSENTCOUNT).
- **Fill (as conservative as 30-min snapshots allow).** Over window t → t+1, dv = vol(t+1) − vol(t).
  - The quote is reached only if last(t+1) is at or through it: ≤ p for a bid, ≥ p for an ask.
  - Lots = min(Q, ⌊0.5·dv − q_ahead⌋). The 0.5 is `maker_print_fraction`, and the queue is consumed first even for prints
    through the price.
  - It differs from `engine/broker.py process_resting` in one way: the broker uses real taker-side prints. No episode tape
    covers these markets (`data/episodes` has only the KXFEDDECISION buckets), so all of a window's volume is credited to the
    side of its last print.
- **Scoring.**
  - Settlement P&L uses the `get_market` result, net of fees.
  - The 60-min markout is the mid in the snapshot nearest window end + 60 min. It is n/a once the market has closed.
  - "If dissents > 0" re-scores the same fills with 25H-0, DC0 = NO and 25H-T0 = YES.
  - Early vs late is by window start: the "3h before 19:00Z" bucket holds windows starting at 16:00Z or later.

## 4. Simulated fills (declared fair, Q = 25)
Quoting summary:
- Combos and DC0: 81 market-side-windows quoted. In 17 the last print reached the quote, and 8 cleared the queue.
  - 25H-0: ask 26 quoted / 5 reached, bid 4 / 2.
  - 25H-T0: ask 11 / 3, bid 17 / 0.
  - DC0: ask 4 / 2, bid 19 / 5.
- KXFEDHIKE bid @0.97: 29 quoted / 10 reached / **0 filled**. The queue ahead was 930–32,809 lots against 0.5·dv ≤ 8,975.
- Decision buckets and the KXFED ladder: 0 quotes. Every book sat at 98/99 or 1/2 against a fair inside its own touch.

| # | window (Z) | bucket | market | side | lots | px | fair | edge | q_ahead | dv | next last | settle P&L | if dissents>0 | markout 60m | vs last pre-close mid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 03:38→04:09 | early | DC0 | bid | 25 | 0.62 | 64.5 | +2.5c | 0 | 2,035 | 0.60 | +$9.50 | −$15.50 | −0.5c | −7.5c (18:56) |
| 2 | 08:14→08:45 | early | 25H-0 | ask | 6 | 0.64 | 60.6 | +3.4c | 0 | 13.5 | 0.65 | −$2.16 | +$3.84 | −0.5c | +14.5c (18:26) |
| 3 | 12:50→13:21 | early | 25H-T0 | ask | 25 | 0.40 | 37.9 | +2.1c | 0 | 497 | 0.43 | +$10.00 | −$15.00 | +1.5c | −6.5c |
| 4 | 15:23→15:53 | early | 25H-T0 | ask | 25 | 0.42 | 39.9 | +2.1c | 71 | 1,006 | 0.42 | +$10.50 | −$14.50 | −2.0c | −4.5c |
| 5 | 15:53→16:24 | early | DC0 | bid | 25 | 0.59 | 62.9 | +3.9c | 289 | 1,835 | 0.55 | +$10.25 | −$14.75 | −5.0c | −4.5c (18:56) |
| 6 | 16:55→17:25 | late | 25H-T0 | ask | 25 | 0.45 | 41.4 | +3.6c | 0 | 126 | 0.47 | +$11.25 | −$13.75 | −1.5c | −1.5c |
| 7 | 17:25→17:55 | late | 25H-0 | bid | 25 | 0.51 | 53.2 | +2.2c | 12 | 579 | 0.50 | +$12.25 | −$12.75 | n/a (closed) | −1.5c |
| 8 | 18:26→18:55 | late | 25H-0 | bid | 19 | 0.48 | 51.2 | +3.2c | 0 | 38.9 (final) | 0.37 (final) | +$9.88 | −$9.12 | n/a | n/a |

| bucket | fills / lots | settle P&L (fees $0) | P&L if dissents > 0 | Σ edge-at-fill × lots | 60-min markout |
|---|---|---|---|---|---|
| early (window start < 16:00Z) | 5 / 106 | +$38.09 | −$55.91 | +$2.85 | −153 c·lots on 106 lots (−1.4c/lot) |
| late (16:00–19:00Z) | 3 / 69 | +$33.38 | −$35.62 | +$2.07 | −37.5 c·lots on the 25 lots with a mark |
| **total** | **8 / 175** | **+$71.47** | **−$91.53** | **+$4.92** | **−1.45c/lot on 131 lots** |

**169 of the 175 lots pay only if there were 0 dissents.** Of the eight fills, only #2 (6 lots, selling 25H-0) is on the other side.

Sensitivities (same script):

| variant | fills / lots | settle P&L | if dissents > 0 | Σ edge × lots | note |
|---|---|---|---|---|---|
| Q = 10 | 8 / 76 | +$28.54 | −$35.46 | +$2.16 | |
| Q = 100 | 8 / 587 | +$245.62 | −$329.38 | +$15.85 | |
| Q = 1000 (capacity ceiling) | 8 / 2,671 | +$1,089.05 | −$1,569.95 | +$72.81 | 2,059 of them come from 3 windows (#1, #4, #5) |
| fair = sister identity (25H-0 = h − mid 25H-T0), Q = 25 | 25 / 525 | +$127.44 | −$191.56 | +$15.02 | 60-min markout −662.5 c·lots late; the two 17:55Z fills lost $25.25 at settlement |

## 5. Answers
- **Capacity.** About 175 lots per meeting at 25-lot quotes. The hard ceiling is about 2,700 lots per meeting, under the
  optimistic rule that credits a window's whole volume to our side. The expected value at the declared fair is +$4.92 per meeting
  at Q = 25 (2.8c/lot) and about +$73 at the ceiling.
- **Meetings per year.** 8 scheduled FOMC meetings, the next on Jan 27 2027. KXFEDCOMBO-27JAN is already listed: 4 cells in the
  12-10 19:23Z snapshot, with 5–20 lots of lifetime volume. A meeting-eve maker is idle about 355 days a year.
- **Fill-feasibility rule (LESSONS, P2-02): PASSES.** Prints happened while the market was in the universe (25H-0 had volume in
  25 of 34 windows) and reached a fair-anchored quote (17 of 81 quoted windows). 8 of those cleared the queue:
  - Combo/DC0 queues are small (0–450 lots), and the 2–5c combo spreads let a quote improve to q_ahead 0.
  - No absence-of-flow filter is involved.
  - The census's "≈10 join-touch / 34 1c-inside fill windows a day" overstates what a fair-anchored quote gets: 8 fills in
    17.4 h of eve.
- **Edge: NO EVIDENCE, and the meeting cannot produce any.**
  1. The +$71.47 is one draw of one correlated bet. The same fills lose $91.53 if one governor dissents, against an expected
     +$4.92.
  2. The 60-min markout is −1.45c/lot. It has the opposite sign to the census's touch markouts (+1.1c combos, +0.6c count): a
     fair-anchored quote fills when the market moves through it.
  3. The fair's own noise is larger than the 2c edge. The two identity versions disagree by up to about 10c intraday, and the
     sister version doubles the fills while worsening the late markout.
  4. The unit of evidence is the meeting (8 a year), not the fill. Telling a 3c/lot edge from about ±$80 of outcome swing per
     meeting at Q = 25 would take years.
- **Build gates, if the PM still wants it.**
  1. KXFOMCDISSENTCOUNT (and KXFEDDISSENT) are not in P5's `series_by_pod`. DC0 appeared only through discovery, from 03:08Z.
     Two of the 8 fills and the fair itself depend on it, so this needs an Engineering config change.
  2. The bot must not hold one-way dissent exposure. Quote the combo and DC0 against each other, so that inventory is the spread
     between the two books and not the dissent outcome.

## 6. Limits
- **One meeting**, with a decision priced at 98.5%. All edge-relevant flow sat on the dissent dimension, which is one binary
  outcome.
- **Coverage.** 30-minute snapshots from 01:36Z only (no Dec 8 evening). The pre-close window uses the final `get_market` record,
  not a snapshot. Fill time is taken as window end.
- **Last-print attribution.** It credits all window volume to one side, which is optimistic. It ignores intra-window prints that
  were not last, which is pessimistic. There is no taker-side tape for combos or dissent markets.
- **Fund microstructure ignored.** Fund-wide `print_left` and per-account priority (LESSONS P5-01) are not modelled, and cancels
  ahead never shorten the queue.
- **Snapshot filter.** The snapshot universe is filtered (min_vol24 25, max_spread 0.25), so a book can be missing from some
  windows (25C-0 before 17:25Z, for example).
