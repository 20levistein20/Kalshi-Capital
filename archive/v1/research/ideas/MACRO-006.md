---
id: MACRO-006
title: Fed path consistency across meetings - chain the liquid KXFEDDECISION buckets to price thin far-meeting KXFED ladders (monitor + small maker sleeve)
family: macro
mandate: P5
author: P5 researcher (Opus)
status: open
claimed_by: null
created: 2026-12-09
---

## Hypothesis
Kalshi lists a KXFED "upper bound above X%" ladder and a KXFEDDECISION bucket set (C26, C25, H0, H25, H26)
for each future FOMC meeting. Let U_k be the upper bound after meeting k and d_k the move at meeting k, so
U_k = U_{k-1} + d_k. The ladders for different meetings and the decision buckets in between must then agree.
MACRO-001 covers this identity for one meeting against a known current range. This idea covers it across
meetings, where U_{k-1} is still uncertain.

The finding, from a live sweep at 08:14-08:18 UTC on 2026-12-09 (FOMC day), is negative for arbitrage. Every
hard cross-meeting bound holds after spread. The closest basket is still 2c short before fees. What is out of
line is the far-meeting ladders. They are thin, with 9-50c spreads and 1-200 lots at the touch, and their
mid prices are more hawkish than the chain of tight decision books (1-2c spreads, 10^5-10^7 OI). The
first-moment chain (below) is hard apart from >50bp moves. It puts KXFED-27MAR-T4.50 at about 0.29 (book
17/56) and KXFED-27APR-T4.50 at about 0.37 (book 51/63). The only realistic way to use this is a small,
reveal-aware maker sleeve on the far-ladder strikes, anchored to that chain, with a taker monitor for stale
far-ladder quotes after news. It is a low-capacity idea, and holding past the 21-day window does not fit it.

## Mechanism (why the edge exists and who is on the other side)
- **Segmentation.** Retail and hedger flow goes to the meeting-decision buckets and the next-meeting ladder.
  Open interest at 08:15Z: KXFEDDECISION-27JAN H25 260,724; KXFEDDECISION-27MAR H25 48,972;
  KXFEDDECISION-27APR H25 120,809. The far ladders are a different scale: KXFED-27MAR-T4.50 OI 321, 24h
  volume 6.95; KXFED-27APR-T4.50 OI 2,192, 24h volume 2. A few resting makers quote the far ladders at
  roughly the no-arbitrage bounds rather than at a fair value. Example: MAR-T4.50 bid 0.17 sits on the
  Frechet lower bound of 0.17 at mids (see the table below).
- **Who is on the other side.** For a maker inside those spreads, it is the occasional taker who wants a
  far-meeting path view ("two hikes by spring") and pays the wide spread. For the taker monitor, it is a
  far-ladder resting quote left stale when the chain reprices on news, the same latency mechanism as
  MACRO-001.
- **Why it is not a model-beats-market claim.** The anchor is Kalshi's own liquid decision books, linked by
  arithmetic (linearity of expectation). It needs no forecast of the Fed.

## The relations (read from the rules via get_event_odds, 08:14-08:18Z)
Rules, as quoted by the API:
- KXFED-<mtg>-T<x>: "upper bound of the target federal funds rate published on the Federal Reserve's official
  website is greater than x% following the Federal Reserve's <date> meeting". Expires at the first 2:05 PM
  ET after the statement, or one week after the meeting. DIRECNET, mutually_exclusive=false.
- KXFEDDECISION-<mtg>-X: "does a Hike/Cut of ... on <date>". Mutually exclusive. A 50bp hike resolves H26.
  "If the scheduled FOMC meeting is canceled and does not occur on its scheduled date, 'Fed maintains rate'
  resolves to Yes."
- KXRATEHIKE-2026 counts hikes in calendar 2026 (26-50bp counts as two). KXFEDHIKE-2-26DEC31 is "announces
  an increase ... after market Issuance and on or before Dec 31, 2026". KXRATECUT-26DEC31 is "cuts ... at
  least once between February 26, 2026 and December 31, 2026". KXFEDCHGCOUNT-27JAN01 counts decisions that
  change the range (a 50bp move counts as one).

**Hard relations (pure arithmetic, no view on the Fed; rates on the 25bp grid assumed):**
1. Monotonicity in each ladder: P(U>x) is non-increasing in x.
2. Frechet bounds for adjacent meetings A to B, with move d at B, for each strike x:
   - U1: P(U_B>x) <= P(U_A>x) + P(d>0).
   - U2: P(U_B>x) <= P(U_A>x-0.25) + P(d>=50bp) = P(U_A>x-.25) + H26.
   - L1: P(U_B>x) >= P(U_A>x) - (C25 + C26).
   - L2: P(U_B>x) >= P(U_A>x-.25) - (C26 + C25 + H0).
   - L0: P(U_B>x) >= P(U_A>x+.25) - C26.

   Each bound is a basket that pays at least $1 in every state. Example for U2: NO B>x, YES A>x-.25 and
   YES H26 together pay at least $1.
3. First-moment (linear) identity. Let S_k = sum over strikes x in a band of 1[U_k > x]. Then
   S_B - S_A = H25 + 2*H26 - C25 - 2*C26 exactly, provided |d| <= 50bp and both U's stay inside the band.
   The basket is all B-YES, all A-NO, NO H25, 2x NO H26, YES C25 and 2x YES C26. It pays n+3. Chaining it
   from the Dec ladder through each decision set pins the strike-sum of any later ladder using only the tight
   books. This is the cross-meeting analogue of MACRO-001. Its only gaps are a >50bp move, an intermeeting
   move, and a cancelled or moved meeting, which resolves the decision series as "maintains" but leaves the
   ladder on the published rate.
4. Year counts against the last 2026 meeting. 2026 has no meeting after Dec 9. KXRATEHIKE-2026 shows
   exactly-2 at 97/99, so one hike already happened this year. Therefore:
   - Exactly-2 = H25(Dec)
   - Exactly-3 = H26(Dec)
   - Exactly-1 = H0 + C25 + C26 (Dec)
   - KXFEDHIKE-2-26DEC31 = H25 + H26 (Dec)
   - KXRATECUT-26DEC31 >= C25 + C26 (Dec)

   Each also has an intermeeting term.

**Soft relations (need a joint distribution of decisions):** any single far-ladder strike, for example
P(U_Mar > 4.50) = P(hike in Jan AND hike in Mar) + tails. Kalshi lists no conditional or path markets.
KXFEDCOMBO is rate x dissent for one meeting. So only bounds 2-3 constrain individual strikes, and the
correlation between the Jan and Mar hikes is the market's call.

## Markets and data
Meeting dates come from the federalreserve.gov FOMC calendar (copy opened; see Sources). The 2026 meeting is
Dec 8-9. The 2027 meetings are Jan 26-27, Mar 16-17, Apr 27-28, Jun 8-9, Jul 27-28 and Sep 14-15. Oct 26-27
is a "Monetary Policy Strategy Meeting", and the old Dec 7-8 meeting moved to Nov 16-17. Kalshi's KXFED
closes are 18:55Z and decisions 18:59Z on the statement day; for Mar and Apr 2027 they are 17:55/17:59Z (DST).

Live quotes, YES bid/ask in cents, fetched 2026-12-09 08:14:59-08:16:54 UTC with get_event_odds:

| Strike | KXFED-26DEC | KXFED-27JAN | KXFED-27MAR | KXFED-27APR |
|---|---|---|---|---|
| T3.75 | 99/- | 96/- | 94/99 | 95/98 |
| T4.00 | 98/99 | 95/- | 96/99 | 97/98 |
| T4.25 | 1/2 | 56/60 | 78/87 | 74/80 |
| T4.50 | -/1 | 3/8 | 17/56 | 51/63 |
| T4.75 | -/1 | 1/3 | 2/6 | 6/56 |
| T5.00 | -/1 | 1/3 | 1/3 | 4/10 |

| Bucket | DEC 26 | JAN 27 | MAR 27 | APR 27 |
|---|---|---|---|---|
| C26 | -/1 | -/1 | 1/2 | 3/5 |
| C25 | -/1 | 1/2 | 4/6 | 10/12 |
| H0 | 1/2 | 42/43 | 35/36 | 62/63 |
| H25 | 98/99 | 55/57 | 56/58 | 19/20 |
| H26 | -/1 | 2/3 | 1/3 | 2/4 |

Depth from get_market_orderbook, about 08:17Z (best levels; a YES ask is 1 minus the NO bid):
- KXFED-27MAR-T4.50: YES bids 17 (200), 16 (499), 15 (1000). Asks 56 (200), 57 (385), 62 (600).
- KXFED-27MAR-T4.25: YES bids 80 (1.7), 79 (6), 76 (204). Asks 87 (36), 88 (50).
- KXFED-27JAN-T4.25: YES bids 56 (258), 55 (177), 50 (918). Asks 60 (784), 65 (44).
- KXFED-27APR-T4.50: YES bids 51 (3), 44 (18), 43 (1.7), 22 (241). Asks 63 (17), 64 (2), 66 (215).

The MAR-T4.25 bid moved from 78 to 80 between 08:15:40 and about 08:17. The quotes are live but thin.

The year-count series were consistent with the Dec buckets within one tick: KXRATEHIKE-2026 exactly-1 1/2,
exactly-2 97/99, exactly-3 1/2, 4+ -/1; KXFEDHIKE-2-26DEC31 97/99; KXRATECUT-26DEC31 0.5/1.8 (08:16-08:18Z).

**Data a bot needs:** all of this is in the engine already. It uses ctx.markets for the KXFED and
KXFEDDECISION top of book for the next four meetings and ctx.book/ctx.trades on at most 20 watched far-ladder
strikes. It needs no external feed. It also needs a hard-coded table of scheduled reveal times (FOMC statement
18:00/19:00Z, CPI and NFP 13:30Z, FOMC minutes 19:00Z), because the engine has no macro calendar feed and
LESSONS P1-01 requires the reveal time per series. Clock: **fast (2 min)**. Between reveals the far ladders
barely move, but the stale-quote window after news is minutes long.

## Live measurement (the core result)
The sweep of every bound in relations 1-3 is in the author's scratch script. It uses the asks/bids above,
counts a missing ask as 100 and a missing bid as 0, and charges a taker fee on every leg at C=100.
- **Monotonicity:** no executable violation. The Mar mids are non-monotone (T3.75 96.5 vs T4.00 97.5), but
  T4.00 bid 96 is below T3.75 ask 99.
- **Frechet bounds (60 baskets):** none is positive. The best is DEC to JAN, x=4.50, U2: NO JAN-T4.50 at 97,
  YES DEC-T4.25 at 2 and YES JAN-H26 at 3 cost 102c, so gross -2c and net -2.6c. Next: DEC to JAN x=4.75 U2
  at -3c gross; then L0 at x=4.75 and L1 at x=4.00 at -4c and -5c. Every JAN to MAR and MAR to APR basket
  is -6c or worse.
- **First-moment chain (strikes 4.00-4.75, so valid while all U's stay in [4.00, 5.00]):**

  | Ladder | Chain bid / mid / ask (Dec ladder + decision sums) | Ladder strike-sum bid / mid / ask | Mid gap |
  |---|---|---|---|
  | JAN 27 | 1.54 / 1.595 / 1.65 | 1.55 / 1.63 / 1.71 (T4.00 has no ask) | +3.5c |
  | MAR 27 | 2.02 / 2.125 / 2.23 | 1.93 / 2.205 / 2.48 | +8c |
  | APR 27 | 2.03 / 2.19 / 2.35 | 2.28 / 2.625 / 2.97 | +43.5c |

  The decision sums are D = H25 + 2*H26 - C25 - 2*C26. On bid/ask: Jan 0.55/0.62 (mid 0.585), Mar 0.48/0.58
  (mid 0.53), Apr 0.01/0.12 (mid 0.065). The Dec ladder (4.00-4.75) is 0.99/1.03.

  Executable check for Apr: sell the Apr ladder at its bids (2.28) and buy the chain at its asks (2.35).
  The chain is the Dec ladder plus the Jan, Mar and Apr bucket sums, about 20 markets. That is gross -7c
  before about 8-10c of taker fees, so **no arbitrage**. The mid gap is real but lives inside the far
  ladders' spreads. Measured as expected 25bp steps above 4.25 by April, the Apr ladder says 1.40 (T4.25 77
  + T4.50 57 + T4.75 6, using its bid; 1.65 with its meaningless 31c mid). The chain says about 1.18
  (0.585 + 0.53 + 0.065).
- **Implied fair for the single thin strike.** In each far ladder only one strike is really uncertain, so
  the chain pins it given the neighbours:
  - MAR-T4.50: chain mid 2.125 - 0.975 - 0.825 - 0.04 = **0.285**. If every other input is taken at its
    worst side (chain bid/ask, neighbours ask/bid), the range is [0.10, 0.47]. The book is 17/56, so its
    ask is above even the worst-case top.
  - APR-T4.50: 2.19 - 0.975 - 0.77 - T4.75. From 4.25, T4.75 needs hikes at all three of Jan, Mar and
    Apr, and Apr H25 is only 19/20, so I take T4.75 at about 0.06-0.10 (its bid is 6). That gives **about
    0.35-0.39**. The worst-side range is up to 0.58. The book is 51/63, so the bid of 51 (3 lots) is about
    12-16c rich against the chain mid, but not beyond the hard band.
  - Frechet, for comparison: MAR-T4.50 >= JAN-T4.25 + P(d_Mar >= 25) - 1 = 0.58 + 0.59 - 1 = 0.17 at mids,
    which is exactly the resting bid. The upper bound is about 0.655.
- **Bottom line:** no hard violation larger than spread + fees right now. The cheapest hard basket misses by
  2c gross. What remains is a soft, wide, thin mispricing of far-ladder strikes relative to the liquid
  chain, worth 8-13c per contract at the chain mid, on books that trade single-digit lots a day.

## Trading rule (what a bot could do)
**Sleeve A, taker monitor (hard only).** Every fast tick, evaluate the Frechet baskets (2) and the chained
first-moment basket (3) for the next four meetings at displayed asks. Trade only if the basket's payout minus
cost minus all taker fees is at least 1c per unit, every leg shows at least 10 lots, and no leg is in the
last 15 minutes before its close. Buy all legs in one tick at half displayed size and hold to settlement.
Today this is a pure monitor: nothing qualified at 08:15Z. It can only fire after news, when the tight chain
reprices within seconds and a far-ladder resting quote does not. That is MACRO-001's mechanism, so it
belongs inside the seated p5_fed_identity bot as an extension, not in a new bot.

**Sleeve B, maker (soft, the only place with visible edge).**
- Fair: for each watched far-ladder strike, fair = chain strike-sum mid - the mids of the other in-band
  strikes. Clip it to the hard band and to monotonicity against its neighbours.
- Post-only YES bid at min(fair - 6c, best bid + 1c) and YES ask at max(fair + 6c, best ask - 1c), only
  where that leaves at least 6c edge after the maker fee, 10 lots each. At 08:15Z that means MAR-T4.50 bid
  21-22 and ask 35, and APR-T4.50 ask 45 (resting a NO bid at 55).
- Pull and freeze, from LESSONS P1-01 and P3-01: cancel everything when any chain mid (Dec ladder or any
  decision bucket) moved 3c or more since the last tick. Also cancel from 15 minutes before any scheduled
  reveal (FOMC statement, SEP/dot plot, CPI, NFP, minutes) until 30 minutes after it. Re-quote only from a
  fresh chain.
- Sizing: at most 10 lots per strike. Subject keys are per meeting (fund/subjects.py RELEASES gives
  R:FOMC-27MAR and so on), so stay well inside the $50 market cap and the $150 subject cap. The risk gate
  cannot net a Jan leg against a Mar leg, because they are different subjects. Any cross-meeting basket is
  therefore charged its full gross worst case.

**Fees** (formula as in the brief; I could not open the fee PDF this session, so the bot must use
`ctx.fee`/`m.fee`):
- Maker on a 10-lot at P=0.30: ceil(0.0175 x 10 x 0.21) = ceil(0.0368) = $0.04, or 0.4c per contract.
- Taker on 100 lots at P=0.30: ceil(0.07 x 100 x 0.21) = $1.47, or 1.47c per contract.
- A 20-market chain basket costs about 8-10c in taker fees. That alone rules out a taker chain arbitrage below a
  10c gap.

**Expected edge and capacity.** A maker fill at 6-13c from the chain mid, less 0.4c fee, is +5.5 to
+12.5c gross at fill. Realised edge will be lower because of adverse selection: the takers of a far-ladder
quote are often reacting to news we have not yet seen. Capacity is the real limit:
- MAR-T4.50 traded 6.95 lots in 24h and APR-T4.50 2 lots.
- Under the engine's maker fill model (prints at our price, counted at 50%), expect perhaps 5-30 lots a week
  across 4-6 strikes.
- That is $0.50-$3 of expected edge a week. It covers itself only as a probe, and it is far too small to
  matter at fund level.

**Hold horizon conflict.** The Jan-Apr 2027 legs settle 49-140 days out. STRATEGY_GUIDE says hold-to-
settlement books must settle inside the 21-day window, and marks are at the bid: a 0.22 YES fill on
MAR-T4.50 marks at 0.17 straight away. Sleeve B is therefore a spread-capture book that must exit by
crossing back or by a resting exit at the chain fair. Only the leg next to a meeting (inside 21 days) can be
held to settlement. That cuts the realisable edge roughly in half.

## Kill condition (pre-declared)
- Sleeve A: if it records fewer than 5 qualifying hard violations (net >= 1c after fees, >= 10 lots per
  leg) across the Dec 9 statement, Dec 10 CPI, Jan 9 NFP and Jan 27 FOMC windows, close it as "no
  capacity" and keep only MACRO-001's same-meeting check. Kill immediately if any hard basket settles below
  its stated payout. That would mean an identity is wrong (for example a 75bp move, an intermeeting move or
  a moved meeting).
- Sleeve B: kill if after 30 maker fills the mean edge at fill against the chain fair 30 minutes later is
  below +2c. Kill if fewer than 30 fills in 21 days (no capacity). Kill if net P&L at the bid is below 0
  after 21 days. Kill at once if any fill happened within 15 minutes before a scheduled reveal, which would
  mean the reveal table or the pull logic is broken.

## Risks and failure modes
- **Reveal risk is the dominant one.** Today is FOMC day. The statement and SEP/dot plot are at 19:00Z on
  Dec 9, the press conference at about 19:30Z, and CPI on Dec 10 at 13:30Z (per the repo's P5/P6 data note).
  At those times the Jan, Mar and Apr hike odds can move 10-30c in minutes. A far-ladder quote that is
  still up when the chain moves is a free option, as in LESSONS P1-01 (pull is set by the reveal, not by
  close).
- **Exposure window (LESSONS P3-01).** A quote is exposed from its tick's start to the next tape fetch,
  about 210 s on the fast clock. Between scheduled releases the chain's fair moves well under 1c in 210 s.
  The 3c freeze trigger and a 6c edge cover that, so the lesson binds only around reveals and unscheduled
  Fed-speak. Fed-speak is the residual risk: a headline can move the Mar H25 by 5-10c faster than our
  2-min tick. Expect it to show up as adverse fills. The 30-fill kill catches it.
- **The fair is soft per strike.** The chain pins only the strike-sum. Splitting it between T4.25 and T4.50
  uses the neighbour's mid, and MAR-T4.25 itself is 78-80/87 wide. The fair is about +/-5c even before
  correlation risk.
- **Calendar and rules risk in the far series.** The Fed calendar copy shows no policy decision on Oct 27,
  2027 (strategy meeting) and moves Dec 7-8, 2027 to Nov 16-17. Kalshi still lists KXFEDDECISION-27OCT
  (H0 93/95) and KXFEDDECISION-27DEC "On Dec 8, 2027" (H0 90/91) and KXFED-27DEC. KXFEDDECISION-27NOV
  returned 404 at 08:17Z. Any 2027 year-end path relation (KXFEDFUNDSYEAR-28JAN01 against KXFED-27DEC) is
  therefore not clean until Kalshi clarifies. Keep the bot to meetings that are on both calendars.
  KXFEDFUNDSYEAR-27JAN01 (2026 year-end) returned 404, so the Dec-ladder-vs-year-end identity cannot be
  traded.
- **Tail breaks of the identities:** a move of more than 50bp (H26/C26 are open-ended), an intermeeting move
  (counts for KXFED, not for KXFEDDECISION), or a cancelled meeting ("maintains" resolves Yes while the
  ladder follows the published rate).
- **Overlap and subjects.** Sleeve A duplicates MACRO-001 logic and should extend p5_fed_identity rather
  than seat a twin; the gate rejects >0.9 similarity. The year-count series (relation 4) become settle-lag
  plays after 19:00Z today. That is SETTLELAG's mandate, not this idea's.
- **Idle rule:** Sleeve B keeps resting quotes, so it satisfies the 5-day rule. Sleeve A alone would not.

## Sources (each opened by the author; the reviewer opens them again)
- [Federal Reserve, Meeting calendars, statements, and minutes (2021-2027)](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm?os=io) - 2026 meetings end Dec 8-9 (SEP). 2027: Jan 26-27, Mar 16-17, Apr 27-28, Jun 8-9, Jul 27-28, Sep 14-15, Oct 26-27 labelled "Monetary Policy Strategy Meeting", Nov 16-17; Jan 25-26, 2028 next. Dates are tentative until confirmed. The fetch tool served a stored copy retrieved 2026-12-08 12:41 UTC. The plain URL without `?os=io` was blocked (permission timeout).
- [Bloomberg Government, "Fed Updates 2027 FOMC Calendar, Drops October Policy Meeting"](https://news.bgov.com/daily-tax-report-state/fed-updates-2027-fomc-calendar-drops-october-policy-meeting-2) - dated Nov 12, 2026. The October 2027 rate-setting meeting was dropped (Oct 26-27 is held without a policy decision), and the Dec 7-8 meeting moved to Nov 16-17. Stored copy retrieved 2026-12-09 02:27 UTC.
- Kalshi public API (MCP get_event_odds), 2026-12-09 08:14:59-08:18:28 UTC: KXFED-26DEC, KXFED-27JAN (page 1), KXFED-27MAR (page 1), KXFED-27APR (page 1), KXFEDDECISION-26DEC/27JAN/27MAR/27APR/27OCT/27DEC, KXRATEHIKE-2026, KXFEDHIKE-2, KXFEDCHGCOUNT-27JAN01 (page 1: E4-E9 at 0.3-0.6c asks), KXRATECUT-26DEC31. All quotes, OI, closes and rules text above come from these calls. KXFEDFUNDSYEAR-27JAN01 and KXFEDDECISION-27NOV returned HTTP 404.
- Kalshi public API (MCP get_market_orderbook), about 08:17 UTC: KXFED-27MAR-T4.50, KXFED-27MAR-T4.25, KXFED-27JAN-T4.25, KXFED-27APR-T4.50. The depth figures above come from these calls.
- Kalshi public API (MCP search_markets), 08:09:56 UTC and 08:16:31 UTC - series that exist now: KXFED, KXFEDDECISION, KXFEDFUNDSYEAR (2027 year-end only), KXFEDCHGCOUNT, KXRATECUTCOUNT, KXRATECUT, KXRATEHIKE, KXFEDHIKE, KXEMERCUTS, KXFEDDISSENTYEAR.
- **Could not verify this session:** the Kalshi fee schedule PDF (kalshi.com/docs/kalshi-fee-schedule.pdf) and the FOMC press releases of Oct 28 and Sep 16, 2026 were all blocked (permission not granted in time). The maker-fee status of KXFED/KXFEDDECISION is taken from MACRO-001's reviewed source check and research/notes/data-sources-P5-P6.md, not re-opened. The bot must read `m.fee` at runtime. The current range (3.75-4.00% before today) is inferred from the KXFED-26DEC ladder and MACRO-001's review, not from a statement I opened.

## Replay 2026-12-11
P5 researcher (Opus). Write-up: `pods/P5/research/2026-12-11-fed-chain-replay.md`. Reproduce from the repo root with
`python3 pods/P5/research/fed_chain_replay.py`. The data are 102 snapshots, 12-09 01:36Z to 12-11 05:00Z. The engine
universe filter (vol24 >= 25, spread <= 25c) hides most far strikes (MAR-T4.00 and MAR-T4.75 are never listed).
- **Sleeve A: 0 qualifying hard violations in 877 fully displayed baskets.** Both windows were empty (statement
  12-09 18:30-22:00Z, CPI 12-10 13:00-16:30Z). Best net inside the windows: -15.9c. Best net anywhere: -2.5c (DEC to
  JAN U2 x=4.50, 05:10Z). The first-moment basket could never be priced. The 30-min snapshots cannot see a stale
  quote that lasts minutes.
- **Sleeve B, rule as written: 5 fills, 22 lots, mean edge at fill +13.6c, mean 30-min markout +10.4c, P&L at the bid
  +$1.58, 0 fills within 15 min before a reveal.** Fills use lifetime-volume deltas at 50% (engine/broker.py).
  - 4 of the 5 fills rest on a proxied central neighbour. Without them: 1 fill, 10 lots, +10.2c, +7.1c.
  - With the ~5x tape haircut: 2 fills, 3 lots, about 10 lots/week (within the 5-30 premise).
  - Projected over 21 days: about 49 fills (optimistic), 20 (central) or 10 (clean fair).
- After 19:00Z the MAR-T4.50 mid minus chain fair averaged +3.1c (range -11.7c to +10.2c). The far ladders are no
  longer rich against the chain, so any edge is spread capture.
- The rule as written (min(fair-6c, yb+1c) / max(fair+6c, ya-1c)) is not the 08:15Z worked example. The example
  variant made +7.0c edge, +3.9c markout and +$0.13.
- **Verdict:**
  - Sleeve A: on course for its "no capacity" kill.
  - Sleeve B: no kill triggered on this sample, but the central estimate falls short of the 30-fill bar.
  - Status unchanged pending the Jan 9 and Jan 27 windows.
