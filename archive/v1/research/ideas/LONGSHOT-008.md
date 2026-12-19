---
id: LONGSHOT-008
title: "SHELVE: non-earnings mention markets have no tradeable supply in the next 21 days (Trump mentions halted by a CFTC order in Nov 2026, sports-announcer mentions pulled in Aug 2026, next FOMC press conference Jan 27, press-secretary event unscheduled)"
family: longshot
mandate: P1
author: "P1 researcher (non-earnings mention markets)"
status: open
claimed_by: null
created: 2026-12-10
---

## Hypothesis
The beat was cheap YES "word" legs in mention markets whose event is not an earnings call: presidential speeches,
Fed chair press conferences, White House briefings, sports broadcasts, TV and podcasts. The assumption is that they
are overpriced the way LONGSHOT-002 assumes for earnings calls, so a maker NO bot could rest bids before the event
and pull them before it starts. **Finding: this beat has no supply in the next 21 days, and none of its families
can keep a bot busy.**
- Kalshi stopped the two families that used to list often. Sports-announcer mentions were pulled "until further
  notice" in August 2026. Trump-speech mentions were halted after a CFTC order in November 2026.
- The only scheduled family left is the Fed chair's press conference (KXFEDMENTION), with 8 events a year. The next
  one is **Jan 27, 2027, 48 days away**.
- The only other open non-earnings mention event, KXSECPRESSMENTION-27FEB01, has no scheduled time. Kalshi's own
  market prices about a 5-9% chance that a briefing happens before Jan 1.
- Evidence of overpricing in this beat amounts to **one pre-event in-band leg (n = 1)**.

**Recommendation: shelve. Do not build a bot, and do not widen P1-05 to these series.**

## Mechanism (why the edge exists and who is on the other side)
- **Claimed counterparty.** Retail takers who buy a salient word's YES ("will he say Trump"). The same salience story
  as LONGSHOT-002. No Kalshi study I could open measures it for the Mentions category:
  - Le (arXiv 2602.19520) splits Kalshi into Sports, Politics, Crypto, Finance, Weather and Entertainment, with no
    Mentions domain.
  - The DeFi Rate pages give volumes and Yes counts, but no prices next to outcomes.
- **Who actually trades the cheap YES late: informed flow. This beat has the worst adverse selection P1 has
  looked at.**
  1. *Trump speeches.* Kalshi's surveillance flagged insider trading. A White House teleprompter operator traded on
     the president's mention markets: three-year ban, $65,000 penalty, $107,000 of winnings disgorged (Al Jazeera,
     2026-11-17). The person lifting a 5c YES before a speech can hold the text. That is the P3-01 "informed late
     taker" case in its purest form.
  2. *Fed press conference, Dec 9 (engine frames).*
     - TRUM rose from 0.06/0.07 (17:55Z) to 0.09/0.11 (19:27Z) as 24 h volume went 3.3k → 7.4k, so about 4k contracts
       of YES buying in the 90 minutes before the start. It settled NO.
     - Then, between the 19:27 and 19:57 snaps (the presser), AI went from 0.73/0.76 to 0.08/0.11, and VOLA from 0.36/0.41
       to 0.99. AI's 24 h volume went 4.1k → 20.8k by 20:28. About 16.7k of its 26.4k lifetime contracts traded in that
       hour, with the live video as the informed side.
     - A resting NO bid left up into the presser is the P1-01 reveal option.
  3. *Sports broadcasts.* The CFTC review cited manipulation risk: "They are potentially very easy to manipulate"
     (a person familiar, quoted in DeFi Rate's August 14 article).
- **Topical-word hooks (the "Churro" failure from the P1-05 audit).** Kalshi writes word lists from the news. On
  Dec 9, "Family Fight / Family Feud" (a news-hook phrase) settled **YES**. It traded at 0.08/0.16 during the
  presser, and there is no pre-event quote in the frames. AI, the most popular word at 70-76c, settled **NO**. Cheap ≠
  unlikely when the word is a news hook. A price-derived fair (y − 2pp) cannot tell the two apart (P3-02 rule).

## Markets and data
How the list was built:
- Kalshi public connector, 2026-12-10 16:51-16:57Z: `search_markets` with 14 queries, `get_event_odds` on 6 events,
  `get_market` on 16 tickers, `get_market_orderbook` on 1.
- Every synced engine frame (77 frames, data/snaps/2026-12-09 01:36Z → 2026-12-10 16:20Z), using
  `pods/P1/audits/LONGSHOT-008_mention_frames.py` (output saved next to it).
- Web sources below, each opened.

| Series (Kalshi category "Mentions") | Status on 2026-12-10 | Events in next 21 days | In-band (3-25c) legs, books | Event time knowable in code? | Leak / hook |
|---|---|---|---|---|---|
| **Trump speech mentions** (what will Trump say) | **Halted**. Kalshi "ended wagers" after a CFTC order the week before 2026-11-17 (Al Jazeera). DeFi Rate says Kalshi's written answer to the CFTC is due Dec 11. | 0 | n/a | Was per-speech, often short notice | Insider (teleprompter) case; prepared texts and excerpts |
| **KXNFLMENTION, KXNCAAMENTION** (sports-announcer mentions) | **Pulled** "until further notice" in Aug 2026 (DeFi Rate 08-14). `get_event_odds` KXNFLMENTION-26DEC10MINNE and -26DEC13BUFGB return 404. KXNFLMENTION-25DEC14BUFNE exists, closed. | 0 | n/a | Was the kickoff time (= `close − 48 h` style, unverified for mentions) | Injury and storyline hooks; manipulation concern |
| **KXFEDMENTION** (Fed chair press conference) | Dec 9 event finalized. KXFEDMENTION-27JAN returns 404 (not listed yet). | **0**. FOMC 2027: Jan 26-27, Mar 16-17, Apr 27-28, Jun 8-9, … (federalreserve.gov) | Dec 9, in the frame before the start: **1 in-band leg (TRUM 6-11c), 4 leg-frames**. In the frame at all: AI from 16:55Z, TRUM from 17:55Z, VOLA from 19:27Z. Six more legs entered only during the presser (19:57Z), on in-event volume | **Partly.** The ticker carries the month only (`-26DEC`). The day appears only in sub_title ("On Dec 9, 2026"), which the engine frame lacks. A fixed FOMC calendar table plus the rules text ("Dec 2026 post-FOMC meeting", in `ctx.rules`) would work | FOMC statement released before the presser (14:00 ET by convention, **unverified** this shift); words read in the opening remarks |
| **KXSECPRESSMENTION** (press secretary, "next briefing") | Open, one event (27FEB01), 26 legs | Briefing date unknown. KXPRESSSECNEXTBRIEF-27 prices "before Jan 1" at 5/9c, "before Jan 15" at 66/73c, "before Feb 1" at 75/83c | 4 legs: CRYP 4/8 (v24 308), FAKE 14/19 (0), CALI 13/19 (0), FENT 13/21 (1). NQE 2/3. **Not in any engine frame (0/77)** | **No.** No scheduled start; `exp` 2027-02-01 is a placeholder | Topical words by construction (Venezuela, Fentanyl, Fake News) |
| KXWARSHMENTION and other one-off speeches (IMF fireside chat, DealBook, NASA) | None open in 14 searches. Ad hoc; KXWARSHMENTION-26OCT15 shows the date sits in the ticker | 0 seen | n/a | Day in the ticker; start time not in the fields | Per event |
| TV shows, award hosts, podcasts | None found (the "SNL podcast interview say word" search returned host and guest lists, not word markets) | 0 seen | n/a | n/a | n/a |

- **Fees.** KXFEDMENTION legs carry `fee ['k', 1.0, 0]` in the frame (no maker fee). KXSECPRESSMENTION never entered
  a frame, so its fee flag is **unverified**.
- **The engine cannot see this beat ahead of time.**
  - No non-earnings mention series is in `config/fund.json` `series_by_pod` or `series_prefixes_by_pod`. P1/P2 list
    only `KXEARNINGSMENTION`.
  - These legs enter the frame only through the close-time windows, and only once a leg passes vol24 ≥ 25, spread
    ≤ 0.25 and the top-900 rank.
  - The Dec 9 legs entered between 2.6 h and 3 min before the presser, which is exactly when the flow is most informed.
  - A bot would need an engine request first, and even then would see 8 events a year.
- **Market-wide volume collapse** (context, secondary sources):
  - Kalshi mention volume was $977M from January to July 2026, peaking at $182.9M in February. It was "down nearly 90%
    from its February peak" by 2026-11-22 (CDC Gaming).
  - DeFi Rate showed **$20K** of Kalshi mention volume over 24 h on Dec 9-10.
- Clock: there is nothing to clock. If the FOMC series were ever traded, slow ticks would do for entries, with a
  hard pull at a calendar time (below).

## Evidence on overpricing (what exists, with n)
- **Settled legs of KXFEDMENTION-26DEC** (connector `get_market`, `result`). I found 10 of the event's legs; the full
  list is unknown, and closed events return no outcome list. **4 YES / 6 NO**:
  - AI (no)
  - TRUM (no)
  - Inflation Expectation (no)
  - JAPA (no)
  - CONS (no)
  - DISS (no)
  - VOLA (yes)
  - UNCE (yes)
  - CRED (yes)
  - FAMI (yes)
- **Pre-event quotes exist for 3 of them:**
  - AI 0.73/0.76 → no
  - VOLA 0.36/0.41 → yes
  - TRUM 0.09/0.11 → no
- **In the 3-25c band before the event: n = 1 (TRUM, settled NO).** No inference is possible. At y = 10c the
  per-contract SD is 30c. Even a true 2c edge would need about (2·30/2)² ≈ 900 independent fills to show at 2 SE.
  The legs of one presser are one subject (call length, topic), so the effective n is the number of events: about
  300 pressers, or 37 years at 8 a year.
- **No ledger evidence.** data/meta/settled.json and data/episodes hold no non-earnings mention ticker. taker_flb.py's
  "mentions" group is earnings only.
- **Outside evidence:**
  - Super Bowl LX: "Kalshi settled 16 of its 37 outcomes Yes" (DeFi Rate), a 43% Yes rate with no prices, so it cannot
    be banded.
  - LONGSHOT-002's single-name evidence (Bartlett & O'Hara) is about single-name markets generally. I did not
    re-open it, and I do not lean on it here.

## Expected edge net of fees and spread, and capacity
- **Next 21 days: zero scheduled events in the beat**, so capacity is 0 contracts.
- **Best case if KXFEDMENTION were ever seated** (8 pressers a year, no maker fee):
  - Assume 1-3 in-band legs in the frame before the start (Dec 9 had 1).
  - Fills of 50-150 contracts per leg.
  - The LONGSHOT-002 planning edge of 2c minus a 0.5c haircut gives 1.5c.
  - That is about $1-7 per presser, or **≤ $55 a year**, before adverse selection from pre-start informed buying
    (TRUM rose 4c on 4k lots in the last 90 minutes).
- **KXSECPRESSMENTION:**
  - The CRYP NO-bid queue is 200 @ 0.89, 172 @ 0.90, 179 @ 0.91 and 29 @ 0.92, so ~580 lots sit within 3c. YES bids are
    701 @ 2c, 150 @ 3c and 22 @ 4c.
  - A post-only NO at 0.93 would be the best bid (YES offered at 7c), but CRYP is the only in-band leg that traded
    (308 lots in 24 h).
  - The event most likely settles after the 21-day window (expected expiration Feb 1, briefing before Jan 1 priced at
    5-9%). A book that holds to settlement must settle inside its window.

## Kill condition (pre-declared)
Filed as **shelved**. It may be reopened only if ALL of the following hold on or before **2027-01-31**, each checked
with the public connector:
1. Kalshi relists Trump-speech or sports-announcer mention series, and **≥ 10 events** with a published start time
   list inside one 21-day window.
2. Over 7 consecutive days, **≥ 20 two-sided legs a day** sit at a 3-25c mid at least 6 h before their event start.
3. A written per-series reveal time (kickoff, scheduled speech start, FOMC statement time) exists for every series,
   and the gate run asserts pull ≤ reveal − 35 min (the LESSONS P1-01 rule).
4. The engine carries the series ahead of the event (an ops/request adding the prefixes).

If it is ever seated anyway:
- Kill after ≥ 25 events and ≥ 200 settled fills if z = (Σ y_i − Σ YES_i)/√(Σ y_i(1−y_i)) < 0.
- Kill at any time if cumulative net P&L < −3% of bot capital.

## Risks and failure modes
- **P1-01 (the pull clock reads the wrong date).**
  - KXFEDMENTION `exp` is presser day + 1 at 15:00Z, and its `close` started as the same placeholder. Kalshi closed
    the legs at the presser's end (20:24-20:38Z).
  - An `exp`- or `close`-based pull would rest through the whole presser.
  - The ticker has no day, so P1-05's `call_cutoff` regex (which needs `-YYMONDD`) returns None and skips it. That is
    safe, but only by accident.
- **P3-01 (informed late takers).** The insider case for Trump speeches, and the in-presser repricing for the Fed (AI
  73c → 10c within one 30-minute snap).
- **"Topical word" (P1-05 Churro audit).** Family Feud/Fight YES on Dec 9. Kalshi selects words from current news.
- **Regulatory risk.** Whole families were removed twice in four months, and the halted Trump series' open
  positions were handled in a way I could not verify. A seat built on any of these series can lose its universe
  overnight.
- **Rule ambiguity (unverified, not a trade).**
  - KXSECPRESSMENTION-27FEB01-NQE ("Event does not qualify/occur") trades at 2/3c, while KXPRESSSECNEXTBRIEF-27-27FEB01
    implies a 17-25% chance of no briefing before Feb 1.
  - The NQE leg's rules text is the generic word template, so the two may not be twins.
  - I did not resolve this. It is a reason not to quote the event at all.

## Side findings for the PM (outside this beat)
1. **A second earnings-mention family that P1-05 cannot see.** `KXMENTIONEARNSFD` (Smithfield, Mar 23, 2027) and
   `KXMENTIONEARNAIR` (AAR Corp., Jan 5, 2027) are earnings-call mention series under a different prefix.
   - P1-05's `prefixes` (`KXEARNINGSMENTION`), the engine's `series_prefixes_by_pod`, and taker_flb.py's
     `KXMENTION` group (which would catch them) disagree.
   - The AAR call on Jan 5 is 26 days out. Worth one PM check: how many `KXMENTIONEARN*` events exist.
2. Data/snaps hold no non-earnings mention ticker outside the 8 frames of Dec 9 (16:55-20:28Z), so `data/snaps` alone
   cannot census this category. The connector was the only source for supply.

## Sources (each opened by the author; the reviewer opens them again)
- [DeFi Rate, "Kalshi Pulls Sports Mention Markets Amid Reported CFTC Probe, Leaves Others Live"](https://defirate.com/news/kalshi-pulls-sports-mention-markets-cftc-probe/)
  (updated 2026-08-14).
  - All sports mention markets were removed "until further notice". Political, earnings and NASA mentions were left live.
  - "They are potentially very easy to manipulate" (source familiar with the CFTC inquiry).
  - 64 NFL games, over $47M in total, under $500K a game early in the season, $3.55M a game by the conference championships.
- [Al Jazeera, "Kalshi halts Trump speech bets after CFTC order"](https://www.aljazeera.com/economy/2026/11/17/kalshi-halts-trump-speech-bets-after-cftc-order)
  (2026-11-17).
  - Kalshi ended Trump-word wagers after a CFTC order the prior week.
  - Teleprompter operator: three-year ban, $65,000 penalty, $107,000 disgorged.
  - Other figures' mentions (Vance, Mamdani at DealBook, earnings calls) remain active.
  - Some sports markets were also stopped at the CFTC's request.
- [DeFi Rate, "Mention and Speech Markets"](https://defirate.com/odds/mention-markets/) (updated 2026-12-07).
  - Trump mention markets paused after a CFTC order (Nov 2026); Kalshi's written answer is due Dec 11, 2026.
  - Kalshi mention volume $20K over 24 h; mentions "<0.1%" of $34.0B over 30 days.
  - Secondary source; it cites no links for these claims.
- [CDC Gaming, "Mention market volume plunges as CFTC halts President Trump contracts on Kalshi"](https://cdcgaming.com/brief/mention-market-volume-plunges-as-cftc-halts-president-trump-contracts-on-kalshi/)
  (2026-11-22).
  - Nearly $977M of Kalshi mention volume Jan-Jul 2026, February peak $182.9M.
  - "fallen nearly 90% from its February peak".
- [DeFi Rate, Super Bowl mention markets](https://defirate.com/odds/super-bowl/mention-markets/).
  - "Kalshi settled 16 of its 37 outcomes Yes".
  - No pre-game prices are shown.
- [Federal Reserve, FOMC meeting calendars](https://federalreserve.gov/monetarypolicy/fomccalendars.htm).
  - Dec 8-9, 2026 (with a press conference).
  - 2027: Jan 26-27, Mar 16-17, Apr 27-28, Jun 8-9, Jul 27-28, Sep 14-15, Oct 26-27, Nov 16-17.
  - Start times are not on the page.
- [Le, "Decomposing Crowd Wisdom", arXiv 2602.19520](https://arxiv.org/html/2602.19520v1).
  - The Kalshi domains are Sports, Politics, Crypto, Finance, Weather and Entertainment.
  - **There is no Mentions domain**, so it gives no category evidence for this beat.
- Kalshi public connector, 2026-12-10 16:51-16:57Z:
  - `get_event_odds`: KXFEDMENTION-26DEC (sub_title "On Dec 9, 2026", closed), KXSECPRESSMENTION-27FEB01 (26 legs,
    quotes and rules), KXPRESSSECNEXTBRIEF-27 (4 legs), KXNFLMENTION-25DEC14BUFNE (closed). The following returned 404:
    KXFEDMENTION-27JAN, KXNFLMENTION-26DEC10MINNE, KXNFLMENTION-26DEC13BUFGB.
  - `get_market` (results, close times, rules) on KXFEDMENTION-26DEC-{TRUM, AI, VOLA, UNCE, CRED, INFL, FAMI, JAPA, CONS,
    DISS}. RECE, TARI, STAG, SOFT, CRYP, SHUT, PAND, LAYO and BALA returned 404.
  - `get_market_orderbook` KXSECPRESSMENTION-27FEB01-CRYP.
  - `search_markets`: 14 queries (e.g. "What will Trump say", "Powell press conference mention", "NFL announcers
    mention", "Mamdani say", "SNL podcast interview say word", "what will say during").
- Fund data (read-only):
  - data/snaps/2026-12-09 and 2026-12-10 (77 frames).
  - data/meta/settled.json and data/episodes/*/metadata.json (no non-earnings mention tickers).
  - config/fund.json `universe`.
  - engine/adapters/kalshi.py `prefix_series`.
  - strategies/p1_tail/p1_mention_no.py.
  - pods/P1/audits/2026-12-10-mention-clock.md.
- Not verified: the FOMC statement release time (14:00 ET by convention) and the presser start (14:30 ET by
  convention; the Dec 9 frames are consistent with a ~19:30Z start). Also how the halted Trump series' open positions
  settled, the full leg list and pre-event quotes of KXFEDMENTION-26DEC, and the KXSECPRESSMENTION fee flag.
