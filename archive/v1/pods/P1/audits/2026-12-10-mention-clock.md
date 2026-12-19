# P1-05 (Earnings-mention longshot NO): first-information clock and first-book markout. 2026-12-10 08:40 UTC

PM Mara Okonkwo-Lind, bell B, shift:P1:2026121008. Why: the CRO's fund check of resting-maker pull clocks (LESSONS,
P1-01 mechanism 2) read P6-08, P2-05, P1-06, P8-08 and P8-07. **It did not read P1-05.** P1-05 is now the pod's worst
P&L (-$5.20 on marks, 9 fills, 0 settled), so this is its first hand check.

## 1. The clock (code: `strategies/p1_tail/p1_mention_no.py`)
- Pull time = 00:00 US Eastern on the date in the event ticker (`call_cutoff`), minus `lead_s` 2100 s. The clock is
  computed per event from first information (the call date), with no constant offset from `exp`. That is the right shape.
  Mention `exp` is call + 14 d, a placeholder (CIEN `close` is 2027-03-10, the *next* call), so an `exp` offset would have been fatal here.
- Does the ticker date equal the call date? Kalshi says yes for COST: `get_event_odds KXEARNINGSMENTIONCOST-26DEC10`
  shows sub_title "On Dec 10, 2026". For CIEN, search headlines ("Ciena ... It Reports Thursday"; Ciena's FQ4-2026
  reporting-date release exists) match Thursday Dec 10. The exact times were **not opened** (out of time).
  Costco normally calls after the close and Ciena before the open. Either way the call falls after 05:00 UTC Dec 10.
- Fill times vs cutoff (05:00 UTC Dec 10; quotes off at 04:25):
  - COST fills: Dec 9 18:32 to 20:40 UTC.
  - CIEN fills: Dec 10 03:34 and 04:35 UTC.
  - The 04:35 fill matched a quote that rested from the previous tick, against prints before 04:35 = 23:35 ET Dec 9.
    That is inside the design: `lead_s` covers one slow tick.
  - **No fill on call day. Clock PASSES.**
- Residual gaps:
  - A company that pre-announces, or puts out the release the evening before, leaks before 00:00 ET. Neither did here.
  - The date code is trusted with no check against the company's IR page. Next mutant: skip any event whose Kalshi
    sub_title date differs from the ticker code. (No sub_title in the engine frame today, so this is a request, not a fix.)

## 2. The book now (engine snapshots, `yb/ya`; connector 08:28 UTC)
| Leg | Our NO avg (YES sold at) | YES at fill | YES now (08:11 snap) | Mid markout | Engine mark (best NO bid) |
|---|---|---|---|---|---|
| COST Churro ×14 | 85.6 (14.4c) | 10/17 | 19/28 (connector 6/44, last 29c) | **-9c** | 56c → -$4.15 |
| COST Gold Bar ×14 | 86.4 (13.6c) | 11-12/15-18 | 11/16 | ~0c | 84c |
| COST Cannibalization ×14 | 86.2 (13.8c) | 11-12/15-17 | 11/17 | ~0c | 83c |
| CIEN Quantum ×13 | 95.0 (5.0c) | 4/6-7 | 3/7 (connector 2/7) | ~0c | 93c |

- About 80% of the -$5.20 is the Churro leg marked at a 6/44 overnight book (half-spread, not value).
- The real move is the mid: 13.5 → 23.5c. It started at the 00:32 UTC snapshot (15/19) and again at 05:38 (19/22).
- **Churro is not a lottery word this quarter.** Headlines say Costco confirmed its food-court churro is returning
  ("Costco Confirms Its Food Court Churro Is Coming Back — COST Stock Flat Despite Q4 Beat"; Tasting Table; Fox News).
  Fan reaction was covered too. A topical product word is exactly where the "salient word, retail overpays" premise is
  weakest: the price can be low because nobody has repriced the news yet. Our 2pp-over fair (fair = y - 0.02, a function of
  the price) cannot tell the two apart. This is the P3-02 rule again.
- The fade rule (3c rise → event frozen 6 h) is the bot's only defence, and it acts after the fill.

## 3. Decision
**KEEP P1-05 at $2,500 (rookie).** One call has not settled, and the kill rule (≥25 calls, ≥200 settled fills) is far
off. The clock passes. The Churro markout is one leg, explainable by news, and the -$4 is mostly a mark.
- Watch rule, logged: if the 4 legs settle with ≥2 YES (tonight's calls), or Churro settles YES, open a mutant that
  drops words with a news hit in the 7 days before the call. Today the engine has no news feed, so the testable proxy is
  "skip a leg whose mid rose ≥ 5c in the 24 h before our first quote" (needs memory of first-seen mids).
- Settlement: COST after the close Dec 10 (~21:00-22:00 UTC); CIEN ~13:30 UTC Dec 10. Kalshi settles from video and
  transcript, usually within a day.

## Sources
- Kalshi public connector, 2026-12-10 08:28 UTC: get_market KXEARNINGSMENTIONCOST-26DEC10-CHUR, KXEARNINGSMENTIONCIEN-26DEC10-QUAN;
  get_event_odds KXEARNINGSMENTIONCOST-26DEC10 (sub_title "On Dec 10, 2026").
- Engine snapshots data/snaps/2026-12-09 (19:57 to 23:31) and data/snaps/2026-12-10 (00:01 to 08:11) (read-only); data/accounts/P1-05.json; ledger fills.
- Web search result titles only (not opened): [Ciena FQ4-2026 reporting date (finviz)](https://finviz.com/news/421814/ciena-announces-reporting-date-and-web-broadcast-for-fiscal-fourth-quarter-and-year-end-2026-results),
  [Ciena reports Thursday (FourWeekMBA)](https://fourweekmba.com/ai-ciena-guided-1-75b-up-30-a-year-it-reports-thursday/),
  [Costco confirms churro is coming back (Stocktwits)](https://stocktwits.com/news-articles/markets/equity/costco-confirms-its-food-court-churro-is-coming-back-cost-stock-flat-despite-q4-bea/cZMaDeFRBaa),
  [Costco churros return, fans unimpressed (Tasting Table)](https://www.tastingtable.com/2261748/costco-food-court-churros-return-fans-unimpressed/).
  **Unverified**: exact call times; the churro news date relative to our fills.
