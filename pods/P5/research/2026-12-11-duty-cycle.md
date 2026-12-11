# P5 duty cycle, 2026-12-11 (P5 researcher, shift:P5:2026121101)

This applies the LESSONS.md rule (lesson P2-01: "After 24 h live, print the duty cycle. If it is 0, the bot is not running its
test, and that is a finding, not a quiet day"). It uses the same method as P4 (`pods/P4/research/duty.py`,
`2026-12-10-duty-cycle.md`).

**Method.** The input is the full `data` branch history in a scratch bare clone: 607 ledger commits, 2026-12-01T23:14Z to
2026-12-11T01:34Z, about 6 min apart. P5 accounts first appear at 12-09T02:01Z. For each commit and each active P5 bot I read
`accounts/P5-*.json` and record resting `orders`, open `pos`, `n_fills` and the order-id counter `oid`. `oid` counts orders
ever sent, so it also catches orders that were placed and gone between two commits. The tool is
`pods/P5/research/duty.py`, a copy of P4's with three changes: an explicit bot list, the event label read from `inst`, and the
pos/oid columns. P5-01 is retired and excluded.

For the bots that never sent an order, `pods/P5/research/duty_gates.py` runs each bot's **own** gate functions over all 95
recorded `snaps/` frames (12-09T01:36Z to 12-11T01:28Z, about 30 min apart). It also checks P5-08's resting quotes against
the touch in the nearest earlier snap. Both scripts only read: they run `git show` on the bare clone and never touch `./data`.

## Duty table (539 commits per bot; P5-07 and P5-08 have 513, seated 04:17Z)

| Bot | Duty (≥1 resting) | Max resting | Ticks with pos | Fills | oid (orders ever sent) | Reading |
|---|---|---|---|---|---|---|
| P5-02 Fed identity (taker) | 0.0% (0) | 0 | 0.0% | 0 | 0 | **Hold by design + filter that cannot open.** Taker only. Its one in-window meeting (Dec FOMC) closed 12-09 18:55Z priced 98-99c / 1-2c, so no basket existed. |
| P5-03 AAA gas weekly final (taker) | 0.0% (0) | 0 | 0.0% | 0 | 0 | **Hold by design.** Its 18 h window has not opened once: the nearest KXAAAGASW close was 75.5-123.4 h away in every frame. |
| P5-04 Infl upper-tail premium (14 d) | 0.0% (0) | 0 | 0.0% | 0 | 0 | **Filter that never opens.** The Nov ladders were in its window for 47 frames, but no strike was both at 3-15c and past the gate. The Dec ladders are outside 14 d. |
| P5-05 Jobs & GDP lower-tail seller | 59.7% (322) | 3 | 13.2% (71) | 1 | 2 → 58 | **Working.** It quoted KXJOBLESSCLAIMS-26DEC10 and 26DEC17 and filled once (28 YES @0.87, 12-10 19:21Z). It has been frozen since 21:09Z by its `adverse` rule: a held YES bid at or below cost − 4c. The current mark is 0.77 against cost 0.87. Hold to 12-17 13:29Z. |
| P5-06 Macro ladder band maker | 0.0% (0) | 0 | 0.0% | 0 | 0 | **Filter that never opens.** Across 82 in-window ladder-frames there was not one thin rung (≥3c wide) with two tight (≤2c) neighbours and a fair of 10-90c. |
| P5-07 Infl tail premium m1 (36 d) | 41.5% (213) | 3 | 68.0% (349) | 2 | 0 → 23 | **Working, now a frozen hold.** It was ON 12-09 04:46-23:31Z on KXCPI-26DEC / KXCPICOREYOY-26DEC and filled 2 × 26 NO @0.95. It froze R:CPI-26DEC until 2027-01-13 13:29Z (KA-014 guard). |
| P5-08 CPI combo Frechet maker m1 | 71.0% (364) | 3 | 0.0% | 0 | 3 → 137 | **Quote nobody hits.** It quoted KXCPICOMBO-26NOV continuously from 12-09 04:19Z to 12-10 12:25Z. 750 of 773 order-ticks improved the real best bid, and no print traded through. Off since the Nov combo stop (1 h before its 13:25Z close). |

Run segments (from `duty.py`):
- P5-05: ON 12-09 02:01-13:04, ON 13:49-12-10 01:30 (26DEC10), ON 12-10 15:39-21:03 (26DEC17), off since.
- P5-07: ON 12-09 04:46-23:31, off since, holding positions.
- P5-08: ON 12-09 04:19-12-10 12:25, off since.

## The 0-fill bots: why, and what would have to change for each to quote

**P5-02 (0 orders).** The bot only takes; it never rests. So duty 0 is expected, and the useful count is baskets.
- The Dec 2026 meeting was in its 14-day window in 34 frames. U = 4.00 was inferred in 33; 86 strike-frames mapped cleanly.
- Every candidate basket had a leg priced below 2c or above 98c (KXFED-26DEC-T4.00 98/99, H25 98/99, other buckets 1-2c).
  The `min_px`/`max_px` bounds therefore rejected all of them.
- With all price, size and net bounds relaxed, the best basket per frame was **net -2.3c** (median -3.4c). The ladder and the
  buckets were consistent; there was nothing to arbitrage.
- **To quote:** a meeting inside 14 days whose outcome is genuinely uncertain (legs at 2-98c), with one book lagging the other
  by more than about 1c plus two taker fees.
- The next meeting, KXFED-27JAN, closes 2027-01-27 18:55Z, so it enters the window on **2027-01-13 18:55Z**. Until then the
  bot cannot act.

**P5-03 (0 orders).** Taker in the final 18 h before KXAAAGASW closes.
- Since seating (12-09 01:56Z), no KXAAAGASW close has been within 18 h of any frame. KXAAAGASW-26DEC14 closes 2026-12-14
  04:59Z, so the first window opens **2026-12-13 10:59Z**.
- **To quote:** in that window, a strike outside the level ± band (band ≥ 3c; 6c until 3 days of level history exist) has an
  ask in 3-97c, and fair (1c from certain) beats that ask plus the taker fee by ≥ 2c. The first real test is Sunday.

**P5-04 (0 orders).** Its window is 0.5-14 days, so it could only use the Nov CPI ladders, from seating until 12-10 01:29Z
(47 frames).
- Strikes with a YES mid in 3-15c: core MoM 47 strike-frames, headline YoY 16, core YoY 4, headline MoM 0.
- None passed the distance-from-centre gate. The best threshold-minus-centre seen was:
  - core MoM 0.117 pp (gate 0.15);
  - headline YoY 0.163 pp (gate 0.20);
  - core YoY 0.072 pp (gate 0.20).
- The ladders were too tight for the tail band to sit far enough above the centre.
- **To quote:** a CPI ladder inside 14 days with a 3-15c strike whose threshold sits ≥ 0.15 pp (MoM) / 0.20 pp (YoY) above
  the implied median, i.e. a wider distribution than November's.
- The Dec CPI ladders (close 2027-01-13 13:29Z / 13:25Z) enter its window on **2026-12-30 13:25-13:29Z**. Its m1, P5-07
  (36 d), already traded them.
- If the Dec ladders are as tight as Nov's, the gate will again be the binding filter. That is a parameter question for the PM,
  not a fault.

**P5-06 (0 orders).** In-window ladders:
- KXCPI-26NOV, 59 frames until close minus 6 h: 399 rung-frames, 265 tight (≤2c), only 2 thin (≥3c), 0 planned.
- KXFED-26DEC, 23 frames: 105 rung-frames, 46 tight, 0 thin, 0 planned.
- The thesis needs "rungs quoted 3-10c wide by fixed-width LPs while siblings trade at 1-2c". On these ladders that rung did
  not exist: 2 thin rung-frames out of 504, and neither one planned.
- **To quote:** a listed ladder inside 14 days with a ≥3c-wide rung, between two ≤2c rungs, whose probit-interpolated fair is
  10-90c and inside the rung's own quotes.
- Next in-window ladders:
  - KXAAAGASM-26DEC31 (closes 12-31 04:59Z): window from **2026-12-17 04:59Z**;
  - KXCPI-26DEC: from 12-30;
  - KXFED-27JAN: from 2027-01-13.
- The AAA monthly gas ladder is the first real test of the thin-rung premise.

**P5-08 (137 orders, 0 fills).** It is quoting. Nobody trades with it.
- 773 order-ticks were matched against the nearest earlier snap:
  - 750 were above the real best bid on their side, so the bot's quote was the best bid in the book;
  - 15 were at the bid;
  - 8 were 3c behind.
- The paper broker fills a maker quote only on a print through its level, and none came in 364 ticks.
- P5-01 had the same strategy before the m1 change. It filled once, 1 contract on a combo ask (0102E NO @0.61, settled -$0.61).
- **To fill:** combo takers must trade through quotes that sit `edge` = 3c outside the Frechet band. Possible levers are a
  narrower `edge`, or more taker flow on the cells. Either is a mutation question for the PM.
- Next listing: no KXCPICOMBO-26DEC was in the 12-11T01:28Z snap. With `max_days` 14 it cannot quote before
  **2026-12-30** in any case.

## Notes and limits
- A ledger commit is the account state about every 6 min, not every fast tick. Orders placed and gone between commits are
  invisible to "duty", so `oid` is shown as well. For P5-02/03/04/06, oid 0 means they never sent a single order.
- Snaps hold the markets the engine fetched at that time. KXFED-26DEC is absent from some frames, so the P5-02 and P5-06
  counts cover only the frames where the markets were present.
- P5-07's freeze trigger is not in the account `notes` (empty). Its marks (0.97 / 0.96) are above cost (0.95). The trigger was
  therefore either a transient NO-bid drop of 3c or a gate fail after a centre shift; I cannot tell which from the ledger.
- Reproduce, from a scratch dir:
  - `git init --bare dh`
  - `git -C dh remote add origin <repo>`
  - `git -C dh fetch origin data:data`
  - `git -C dh log --format="%H %s" data > commits.txt`
  - `python3 <repo>/pods/P5/research/duty.py`
  - `python3 <repo>/pods/P5/research/duty_gates.py <repo>`
