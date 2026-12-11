---
id: SETTLELAG-004
title: Settlement lag, trigger 3 (official announcement before close) for the December 2026 announcement season. Measure tonight's Game Awards window from ledger data; shelve on Dec 14 unless windows appear
family: settlelag
mandate: P8
author: Researcher (research_daily 2026-12-10)
status: killed
claimed_by: null
created: 2026-12-10
---

**Verdict up front.** Do not build a trigger-3 bot. Run one zero-cost measurement, the Game Awards
reveal tonight (Dec 10 PT), from data the engine already records. Shelve trigger 3 for good on
2026-12-14 unless that measurement finds a qualifying window (kill condition below).

The evidence:
- **TIME is closed by design.** Kalshi's own page says the contracts close minutes after TIME
  announces.
- **Word of the Year has no confirmed trigger.** Secondary reports name a winner that the
  designator's own page did not show when the copies I opened were taken, and the book has
  already repriced.
- **The Game Awards is the one open question.** It is the only event where a window could exist
  (close 2027-12-31, expected expiration 2026-12-31). The 2025 market shows "resolved" about 11+
  hours after the ceremony day ended, but I could not obtain any 2025 trade print to show whether
  stale quotes survived the reveal.

## Hypothesis
SETTLELAG-001 trigger 3 says that when a designator publishes the outcome while Kalshi's
`close_time` is still far away, the losing side's resting quotes can be taken at a price short
of the known payout.

For the December 2026 season the claim is narrower and falsifiable: **on KXGAMEAWARDS events,
opposite-side quotes worth ≥1c net after the taker fee persist for ≥2 minutes after the on-air
winner reveal, while the leg is still `active`.** On KXTIME the claim is already false by design.
On KXWORDOFTHEYEAR there is no confirmed trigger yet.

## Mechanism (why the edge exists and who is on the other side)
- **Why a window could exist.** Kalshi's Market FAQs say:
  - "A market remaining open is not an indication that payout criteria have not been met."
  - "Trading may continue while we await official confirmation."
  - "The market's displayed close time may not equal determination time."

  KXGAMEAWARDS-2026 has `close_time` 2027-12-31T15:00Z and `expected_expiration_time`
  2026-12-31T15:00Z. The category events (e.g. KXGAMEAWARDS-26BAG) close 2027-12-11 and expire
  2026-12-11T15:00Z. In 2025, Kalshi's KXGAMEAWARDS-2025 page shows the "resolved" update at
  2025-12-12T15:04:09Z, after the Dec 11 ceremony. So determination is not instantaneous.
- **Who would be on the other side.**
  - Large standing liquidity: on GOTY, about 117k contracts of YES bids at 0.90-0.94 and about
    133k NO bids at 0.01-0.05.
  - Retail lottery bids on category losers.

  These quotes are visible now. Whether they are still standing after the reveal is the whole
  question. The fund's own P1-01 post-mortem expects the opposite: the reveal print lifts the
  winner to about 99c and fills every stale bid on that leg at once. Faster, watching
  participants clear the book in seconds. A 2-minute engine cannot be first.
- **Why the window is closed elsewhere.**
  - **TIME (KXTIME-26, KXPOYTYPE-26).** Kalshi's TIME page says "contracts close minutes after
    TIME announces its pick." KXTIME-25 resolved at 2025-12-11T12:57:26Z, on announcement day.
    Information also arrives *before* the designator: on 2026-12-10 at 00:59Z, KXTIME-26-ZOH
    (Mamdani) was 0.88/0.89 with 4.23M contracts traded in 24h, against 18% on Dec 7 (DeFi
    Rate). TIME is scheduled to announce Dec 10. The move happens before any official trigger
    could fire.
  - **Merriam-Webster (KXWORDOFTHEYEAR-26DEC).** Euronews and its republishers (Dec 8, 2026)
    report "doomscrolling". That word is **not a listed leg**: the 10 open legs are Aura,
    Looksmaxxing, Agentic, Semiquincentennial, Performative, larping, Vibe, Lore, Brainrot and
    AI. But the designator's own pages, as last stored (WOTY page at 2026-12-09 01:28Z; the
    "doomscrolling" dictionary entry at 23:37Z), still show the 2025 word "slop" and carry no
    2026 note.

    The reported 2026 finalists (gerrymander, performative, touch grass) are the same as M-W's
    2025 shortlist (PBS, Dec 15, 2025). That is a red flag that the reports may be wrong or
    recycled. Trigger 3 requires the designator's own publication, so **no trigger exists**.

    The book has repriced anyway. larping was 0.23/0.31 on 2026-12-01 (EVENTS-002), and every
    leg is 1-4c today. The YES bids still standing on the listed legs sum to 0.11, so the market
    assigns roughly 10-20% to a listed word winning. That is a real-uncertainty price, not a
    stale one.
- **Other candidates checked.**
  - Spotify Wrapped: only the 2027 events are listed (KXWRAPPEDGLOBAL-27*, KXWRAPPEDUS-27*), so
    the 2026 version is already gone.
  - Google Year in Search: no market found.
  - Golden Globes: only win-count markets for the Jan 2027 ceremony (KXGGCOUNT-10JAN27*), which
    are not a December announcement.
  - FT Person of the Year (KXFT-26) closes 2027-01-01T04:59Z. I found no announcement date, and
    I did not research it further.

## Markets and data
- **Kalshi, live on 2026-12-10** (public MCP; details in Sources):
  - **KXGAMEAWARDS-2026 (GOTY).** MECNET, mutually exclusive, 7 open legs. GTA 0.94/0.95, with
    YES bid size 42,887 and YES ask size 33,400; book 0.90-0.94 YES. LEG 0.03/0.04; RES 0.01/0.02;
    007, CON, PHA and TIE have no YES bid, ask 0.01. `close_time` 2027-12-31T15:00Z,
    `expected_expiration_time` 2026-12-31T15:00Z. Rule: "If <game> has won Game of the Year at
    the 2026 Game Awards". Settlement source: thegameawards.com.
  - **KXGAMEAWARDS-26BAG (Best Action Game).** PBZ 0.89/0.93 (225/200), OWOTS 0.03/0.08, others
    0.01/0.02. Close 2027-12-11T15:00Z, expected expiration 2026-12-11T15:00Z.
  - **KXWORDOFTHEYEAR-26DEC.** 10 open legs, close and expected expiration
    2026-12-31T15:00Z, settlement source merriam-webster.com. YES bids standing: AUR 0.03×50,
    AGE 0.02×200, LOO 0.02×12, BRA 0.02×18, LAR 0.01×50.39, AI 0.01×468.76. SEM, PER, VIB and
    LOR have no YES bid.
  - **KXTIME-26.** Not mutually exclusive; the multi-winner and cover clauses are in
    `rules_secondary`. Close 2027-01-01T04:59Z. ZOH 0.88/0.89.
  - **KXPOYTYPE-26-SINGLE.** 0.45/0.48, close 2027-01-31T15:00Z, expected expiration
    2027-01-01T15:00Z.
- **The 2025 falsification test, as far as it could go.**
  - The connector returns the 2025 *events* but **no market records**:
    - KXGAMEAWARDS-2025: 0 open outcomes, settlement source
      thegameawards.com/nominees/game-of-the-year.
    - KXTIME-25: 0 open outcomes.
    - Every guessed 2025 leg ticker returned 404 (KXGAMEAWARDS-2025-COB/HK/CLA/COE/EXP,
      KXTIME-25-JEN/EM, KXWORDOFTHEYEAR-25DEC-SLO).
    - KXWORDOFTHEYEAR-25DEC and KXWORDOFTHEYEAR-25 returned 404 as events.
  - **So I could not read the 2025 close_time or any 2025 trade print.**
  - What Kalshi's own pages show (stored copies):
    - KXGAMEAWARDS-2025 resolved 2025-12-12T15:04:09Z (expiration 2025-12-31T15:00Z, volume
      $3.78M), after the Dec 11 ceremony.
    - KXTIME-25 resolved 2025-12-11T12:57:26Z, on the announcement day.
  - Neither page shows whether trading continued between the reveal and that update.
- **Official announcement times (2026).**
  - Game Awards: Thursday Dec 10, 7:30 pm ET, i.e. 2026-12-11 00:30Z (Digital Citizen). GOTY is
    announced at the end of a show of about 3 hours. I did not verify the slot.
  - TIME: Dec 10 (DeFi Rate), time of day not given.
  - M-W: not confirmed on M-W's own site (see above). The secondary reports date it Dec 8, with
    newsminimalist citing Euronews Greek at 13:01Z.
- **Keyless machine-readable feeds.** None found.
  - M-W and TIME publish HTML articles. I found no API or feed.
  - I could not open thegameawards.com: the fetch was blocked by the permission system, so its
    format and terms are **unverified**.
  - None of these is in DATA_SOURCES.md. I did not check terms of use for any designator site.
- **Data the engine already has for the measurement.**
  - P8-04 (active) holds NO positions in four KXGAMEAWARDS-26BCS legs and watches five (NMSS,
    TIE, TW3WH, WARFRAME, CD, plus H2 in orders), per `data/accounts/P8-04.json`.
  - Held and watched markets are re-quoted every fast tick. The recorder writes every slow tick,
    with every print since the previous step, for up to 150 markets: held, resting and watched
    first, then the most traded (`engine/recorder.py`, `config/fund.json` recorder).
  - The ledger snapshot `data/snaps/2026-12-10/0032.json.gz` already carries
    KXGAMEAWARDS-2026-GTA (yb 0.94, ya 0.95).
  - So `data/episodes/2026-12-11/` should contain the prints around tonight's reveal. No new bot
    is needed.
- **Clock.** A bot would need a fast clock, but no bot is proposed. The measurement is offline,
  on the recorded episodes.

## Expected edge net of fees and spread, and capacity
Taker fee is `ceil(0.07·C·P·(1−P))`, rounded up to the cent per order.

- **Game Awards, only if a window exists.**

  | Trade | Fee (C=100) | Net per contract |
  |---|---|---|
  | Buy the revealed winner's YES at a stale 0.95 | 0.07·100·0.95·0.05 = 0.3325 → $0.34 | 5 − 0.34 = **4.66c** |
  | Buy NO on a revealed loser whose YES bid is a stale 0.03 (NO at 0.97) | 0.07·100·0.97·0.03 = 0.2037 → $0.21 | 3 − 0.21 = **2.79c** |

  Capacity, if the quotes survived: the GOTY book shows 33-43k contracts at the touch. Our cap is
  0.5% of pod capital worst case per market, about $500 on a $100k pod, so only about 10k
  contracts at 0.95. Expected value is unknown, and the prior is near zero (P1-01 lesson; P3-01
  exposure-window lesson).
- **Word of the Year today: the residual that is still standing.** Buy NO against every standing
  YES bid:

  | Leg | Size | NO price | Gross | Fee | Net |
  |---|---|---|---|---|---|
  | AUR | 50 | 0.97 | $1.50 | 0.07·50·0.97·0.03 = 0.1019 → $0.11 | $1.39 |
  | AGE | 200 | 0.98 | $4.00 | 0.2744 → $0.28 | $3.72 |
  | LOO | 12 | 0.98 | $0.24 | $0.02 | $0.22 |
  | BRA | 18 | 0.98 | $0.36 | $0.03 | $0.33 |
  | LAR | 50 | 0.99 | $0.50 | $0.04 | $0.46 |
  | AI | 468 | 0.99 | $4.68 | $0.33 | $4.35 |

  Total **≈ $10.47 net on about 798 contracts, with about $776 at risk.** Break-even is about a
  1.35% chance that a listed word wins. The designator has not confirmed (see Mechanism), and the
  market's own bids imply roughly 10%. **This is a forecast bet on secondary reports, not a
  settlement lag.** It fails trigger 3's own rule, which requires the designator's source, and it
  is not proposed.
- **TIME.** Nothing to compute. The contracts close minutes after the announcement.

## Kill condition (pre-declared)
- **Measurement (by the Head of Research or the P8 PM, from `data/episodes/2026-12-11` and the
  12-10/12-11 snaps; read-only).**
  - Take every KXGAMEAWARDS-26* and KXGAMEAWARDS-2026 market that was recorded with prints.
  - For each, define the reveal proxy as the first print after 2026-12-11 00:30Z at YES ≥ 0.97
    on the eventual winner, or ≤ 0.03 on a loser. Use Kalshi's `result`.
  - Count a **qualifying window** when, after the proxy and while the leg's status is still
    `active`, prints or recorded book levels exist that are ≥1c net of taker fee away from the
    settled value, spread over ≥2 minutes, with ≥10 contracts.
- **Kill (shelve trigger 3 permanently; SETTLELAG stays killed):** by **2026-12-14 23:59 UTC**,
  zero qualifying windows across the recorded Game Awards markets.
- **Also kill if** the episodes hold no prints for any Game Awards market around 00:30-04:30Z on
  Dec 11. In that case the engine cannot observe this class, which by itself rules out a bot.
- **Reopen only if** at least 3 qualifying windows are found **and** a keyless designator feed is
  verified and added to DATA_SOURCES.md. Then the P8 PM decides whether to build anything for
  the 2027 season.
- **Word of the Year side-check (no trading).** When Kalshi determines KXWORDOFTHEYEAR-26DEC,
  record the `result` and whether M-W's own WOTY page named "doomscrolling". This documents how
  far apart secondary reports and the designator were.

## Risks and failure modes
- **Engine constraints make a bot infeasible.**
  - The engine sees results and prints only for held or watched markets, at most 20 watched per
    bot. GOTY plus the category events run to well over 20 legs.
  - The locked idle rule retires a quant after 5 idle days. December announcements bunch into
    about 1 week a year, so an event-driven taker would die idle, as SETTLELAG-001's kill noted.
  - No designator feed is in DATA_SOURCES.md, and none was verified keyless.
  - The engine's 2-minute tick plus about 90s of fetch time (P3-01 lesson) means it is never
    first after a reveal.
- **Ambiguous or false announcements.** The M-W case shows this today: widely republished reports
  that the designator's own pages had not confirmed when the stored copies were taken. A bot keyed
  on news would have bought ~$776 of NO at 0.97-0.99 on that basis.
- **Rules disputes.** In the 2025 TIME market, Kalshi paid the named individuals but not the "AI"
  leg (Fast Company via Briefly; Project Syndicate). Multi-winner rules make trigger 1-style
  inference invalid on KXTIME.
- **Leaks and insiders move first.** M-W gave AP an exclusive in 2025, and KXTIME-26-ZOH moved
  from 18% to 88% before the announcement. The informed side trades before the trigger.
- **Lessons repeated.**
  - P1-01: pull times must be set by reveal time. The same placeholder `close_time` that hurt
    makers is what this idea hoped to exploit, and the other side has the same information.
  - P3-01: a resting quote is exposed for about tick + 90s. Equally, a taker arrives about 2-3.5
    minutes late.
- **Measurement caveat.** Recorded prints show trades, not who was first. A print at a stale
  price after the proxy proves the window existed, not that we could have taken it. Record it as
  an upper bound.

## Sources (each opened by the author; the reviewer opens them again)
Web pages (WebFetch; "stored copy" times are the tool's retrieval stamps):
- [Smithsonian, "The 2026 words of the year are here…"](https://www.smithsonianmag.com/smart-news/the-2026-words-of-the-year-are-here-from-doomscrolling-to-maxxing-the-choices-highlight-angst-in-the-age-of-ai-180989992/).
  Says Merriam-Webster's 2026 word is "doomscrolling"; also lists Oxford "slopaganda", Collins
  "mogging", Dictionary.com "maxxing", Cambridge "human". No date shown.
- [Merriam-Webster, Word of the Year page](https://www.merriam-webster.com/wordplay/word-of-the-year).
  Stored copy 2026-12-09 01:28 UTC: shows the **2025** word "slop", with no 2026 word.
- [Merriam-Webster, words of the year "see all"](https://www.merriam-webster.com/words-of-the-year/see-all).
  Stored copy 2026-12-09 01:28 UTC: 2025 "slop"; lists gerrymander, touch grass, performative,
  tariff, six seven, conclave; no 2026 word.
- [Merriam-Webster, "doomscrolling" entry](https://www.merriam-webster.com/dictionary/Doomscrolling).
  Stored copy 2026-12-09 23:37 UTC: no Word of the Year note; "Last Updated: 24 Feb 2026".
- [Euronews via Yahoo News Singapore, "Merriam-Webster announces its depressing Word of the Year for 2026"](https://sg.news.yahoo.com/merriam-webster-announces-depressing-word-122611150.html).
  Dated 2026-12-08 12:26 UTC, by David Mouriquand. Word "doomscrolling"; finalists gerrymander,
  performative, touch grass.
- [tafs.uz, "Merriam-Webster's Word of the Year 2026 Is 'doomscrolling'"](https://tafs.uz/en/2026/12/08/merriam-websters-word-of-the-year-2026-is-doomscrolling).
  First published 2026-12-08 17:31 (UTC+5); same finalists.
- [IndexBox](https://www.indexbox.io/blog/merriam-webster-names-doomscrolling-word-of-the-year-for-2026/).
  Dated 2026-12-08; cites Euronews; no time given.
- [Dukagjini](https://www.dukagjini.com/en/2026/12/doomscrolling-word-defines-2026-society-gripped-negative-news/).
  Published 2026-12-09 10:41; same word and finalists.
- [News Minimalist](https://www.newsminimalist.com/articles/doomscrolling-named-merriam-websters-2026-word-of-the-year-cdc35711).
  Gives the announcement as 2026-12-08 13:01 UTC, citing Euronews Greek. Does not link M-W's
  own announcement.
- [FreshCalendars, "Word of the Year 2026: … Picks Still to Come"](https://freshcalendars.com/news/word-of-the-year-2026-dictionary-com-collins-oxford-cambridge-merriam-webster/).
  Updated 2026-12-03 11:30 ET: M-W had not named a 2026 word as of Dec 3; its site showed "slop".
- [PBS NewsHour, M-W 2025 word "slop"](https://www.pbs.org/newshour/nation/merriam-websters-word-of-the-year-for-2025-is-ais-slop).
  2025-12-15 12:26 PM EST, Monday announcement; AP exclusive beforehand. 2025 shortlist: 6-7,
  performative, gerrymander, touch grass, conclave, tariffs, and the lake name.
- [Kalshi News, Game Awards 2025](https://news.kalshi.com/p/game-awards-2025-clair-obscur-expedition).
  Dated Dec 11, 2025, before the show: winners announced Thursday Dec 11; Clair Obscur at
  92c; ticker KXGAMEAWARDS-2025.
- [Kalshi, KXGAMEAWARDS-2025 event page](https://kalshi.com/markets/kxgameawards/game-awards/kxgameawards-2025).
  Stored copy 2026-12-05 03:44 UTC: finalized, Clair Obscur Yes; expiration 2025-12-31T15:00Z;
  latest expiration 2026-12-31T15:00Z; "resolved" update 2025-12-12T15:04:09Z; volume
  $3,778,656. Leg tickers were inferred by the tool and returned 404.
- [Kalshi, KXTIME-25 event page](https://kalshi.com/markets/kxTime/Times-person-of-the-year/kxTime-25).
  Stored copy 2026-11-08 16:52 UTC: finalized; "resolved" update 2025-12-11T12:57:26.859704Z;
  expiration 2026-01-01T15:00Z; volume $19,578,684.
- [Kalshi, TIME Person of the Year predictions](https://kalshi.com/culture/time-person-of-the-year-predictions).
  Stored copy 2026-12-09 22:36 UTC: "contracts close minutes after TIME announces its pick";
  Mamdani 93%; past announcements Dec 6 2023, Dec 12 2024, Dec 11 2025; no 2026 date on the page.
- [DeFi Rate, "Nearly $20 Million Has Been Traded on TIME's 2026 Person of the Year"](https://defirate.com/news/20-million-traded-time-s-2026-person-of-the-year/).
  Published 2026-12-08: TIME to announce Dec 10. Kalshi at Dec 7, 3:49 PM PT: Talarico 32%,
  Mamdani 18%; Kalshi volume $16,000,856 across 58 contracts. In 2025 Kalshi paid the named
  individuals, and the AI contract paid nothing.
- [Fast Company via Briefly, "Kalshi users are in an uproar over their Time 'Person of the Year' bets"](https://briefly-prod.herokuapp.com/anchor/Artificial_intelligence/story/kalshi-users-are-in-an-uproar-over-their-time-person-of-the-year-bets).
  2025-12-12: dispute; Kalshi paid named people, and the "AI" label lost.
- [Project Syndicate, Erin Lockwood](https://www.project-syndicate.org/commentary/times-person-of-the-year-shows-limits-of-prediction-markets-by-erin-lockwood-2026-01).
  $19M on Kalshi and $55M on Polymarket for TIME 2025; the platforms settled oppositely.
- [CBS News, TIME 2025 "Architects of AI"](https://www.cbsnews.com/news/the-architects-of-ai-are-times-2025-person-of-the-year).
  Announced Thursday (Dec 11, 2025); updated 7:27 PM EST; no time of day.
- [Kalshi Help, Market FAQs](https://help.kalshi.com/en/articles/13823821-market-faqs).
  Stored copy 2026-12-08 13:47 UTC: "A market remaining open is not an indication that payout
  criteria have not been met"; "Trading may continue while we await official confirmation";
  close time may not equal determination time; most settle within about 3 hours.
- [Digital Citizen, Game Awards 2026](https://www.digitalcitizen.life/the-game-awards-2026-time-how-to-watch-game-of-the-year-nominees/).
  Thursday Dec 10, 2026, 7:30 pm ET (00:30 GMT Dec 11), Peacock Theater. GOTY nominees: GTA VI,
  RE Requiem, CONTROL Resonant, 007 First Light, Zelda: Ocarina of Time, Phantom Blade Zero.
  Show about 3 hours.
- [Forbes, Oscars 2026 and Kalshi](https://www.forbes.com/sites/jasonbrett/2026/03/15/and-the-winner-is-kalshi-prediction-markets-soar-on-oscars/).
  Volume still climbing during the ceremony (>$58M); nothing on pauses. Not relied on.
- [Aftermath, Game Awards 2025 and prediction markets](https://aftermath.site/the-game-awards-2025-polymarket-kalshi-gambling.md).
  Paywalled; header only (2025-12-11 21:16Z). Not relied on.
- Could not open:
  - https://x.com/euronews/status/2130311446059684120 (robots disallowed).
  - https://www.thewordfinder.com/blog/word-of-the-year/ (client error).
  - https://www.merriam-webster.com/wordplay/word-of-the-year-2026 (blocked by permission).
  - https://thegameawards.com/nominees/game-of-the-year (blocked by permission).

Kalshi public MCP (read tools only), 2026-12-10:
- **search_markets**:
  - "word of the year 2026" (00:51:02Z): KXWORDOFTHEYEAR-26DEC, KXFT-26 close
    2027-01-01T04:59Z, KXPOYTYPE-26.
  - "Game Awards Game of the Year 2026" (00:51:02Z): KXGAMEAWARDS-2026 close 2027-12-31;
    KXGAMEAWARDS-26BAG close 2027-12-11; BAD, BMUL and BMOB close 2026-12-31.
  - "TIME Person of the Year 2026" (00:51:02Z): KXTIME-26 close 2027-01-01T04:59Z.
  - "doomscrolling Merriam-Webster" (00:51:21Z): no doomscrolling leg.
  - "Merriam-Webster word of the year 2025 slop" (00:57:32Z): no 2025 event returned.
  - "Zohran Mamdani TIME Person of the Year" (00:59:07Z): KXTIME-26-ZOH.
  - "Spotify Wrapped top artist 2026", "Golden Globe nominations 2027", "Google Year in Search
    2026" (00:59:42Z): only KXWRAPPED*-27*, KXGGCOUNT-10JAN27* and unrelated Google KPI markets.
- **get_event_odds KXWORDOFTHEYEAR-26DEC** (00:51:05Z). MECNET, mutually exclusive, settlement
  source merriam-webster.com, 10 active legs, all closing and expiring 2026-12-31T15:00Z:

  | Leg | YES bid × size | YES ask × size |
  |---|---|---|
  | AUR | 0.03×50 | 0.04×270 |
  | LOO | 0.02×12 | 0.04×205 |
  | AGE | 0.02×200 | 0.09×20 |
  | SEM | — | 0.02×11 |
  | PER | — | 0.02×14 |
  | LAR | 0.01×50.39 | 0.02×31 |
  | VIB | — | 0.02×12 |
  | LOR | — | 0.02×6 |
  | BRA | 0.02×18 | 0.03×17.81 |
  | AI | 0.01×468.76 | 0.04×374.32 |

  24h volume: AUR 335, LAR 618.41, AI 456.75.
- **get_market KXWORDOFTHEYEAR-26DEC-LAR** (00:51:05Z): active, 0.01/0.02, close
  2026-12-31T15:00Z.
- **404 errors**:
  - get_market KXWORDOFTHEYEAR-26DEC-DOO, KXWORDOFTHEYEAR-25DEC-SLO, KXGAMEAWARDS-2025-CLA/COE/EXP/COB/HK,
    KXTIME-25-JEN/EM.
  - get_event_odds KXWORDOFTHEYEAR-25DEC, KXWORDOFTHEYEAR-25.
- **get_event_odds KXGAMEAWARDS-2025** (00:57:34Z): MECNET, mutually exclusive, settlement
  source thegameawards.com/nominees/game-of-the-year, 0 open outcomes.
- **get_event_odds KXTIME-25** (00:57:34Z): not mutually exclusive, 0 open outcomes.
- **get_event_odds KXGAMEAWARDS-2026** (00:58:14Z). All legs close 2027-12-31T15:00Z and expect
  expiration 2026-12-31T15:00Z:

  | Leg | YES bid × size | YES ask × size | Other |
  |---|---|---|---|
  | GTA | 0.94×42,887 | 0.95×33,410 | OI 1,054,128 |
  | LEG | 0.03×59,893 | 0.04×40,715 | |
  | RES | 0.01×17,968 | 0.02×99,987 | |
  | 007 | — | 0.01×413,892 | |
  | TIE | — | 0.01 | |
  | PHA | — | 0.01 | |
  | CON | — | 0.01 | |
- **get_market_orderbook KXGAMEAWARDS-2026-GTA** (called just before get_market at 00:59:47Z).
  YES bids at 0.90/0.91/0.92/0.93/0.94: 20,064 / 18,027 / 10,663 / 25,474 / 42,887. NO bids at
  0.01-0.05: 43,732 / 28,275 / 4,347 / 23,901 / 33,400.
- **get_market KXGAMEAWARDS-2026-GTA** (00:59:47Z): 0.94/0.95, 24h volume 134,700.
- **get_event_odds KXGAMEAWARDS-26BAG** (00:59:47Z): close 2027-12-11T15:00Z, expected
  expiration 2026-12-11T15:00Z. PBZ 0.89×225 / 0.93×200; OWOTS 0.03×530 / 0.08×10; SAROS and
  AC8WOT 0.01/0.02; GOWED and TIE ask 0.01.
- **get_market KXPOYTYPE-26-SINGLE** (00:58:51Z): 0.45/0.48, close 2027-01-31T15:00Z, expected
  expiration 2027-01-01T15:00Z. The rules say the first TIME announcement governs.
- **get_market KXTIME-26-ZOH** (00:59:09Z): 0.88/0.89, 24h volume 4,226,916, close
  2027-01-01T04:59Z, multi-winner and cover rules in `rules_secondary`. The orderbook call (same
  minute) shows YES bids 0.79-0.88 and NO bids 0.02-0.11.

Repo (read-only):
- `data/accounts/P8-04.json` (data branch at 46261f7b, 2026-12-10 00:44Z): watches and holds
  KXGAMEAWARDS-26BCS legs.
- `data/snaps/2026-12-10/0032.json.gz`: KXGAMEAWARDS-2026-GTA yb 0.94, ya 0.95.
- `engine/recorder.py` and `config/fund.json` `recorder.max_markets` 150: each slow tick records
  books plus every print since the previous step, held and watched markets first.
- `config/fund.json` `max_watch_per_bot` 20.
- RISK.md: quant idle for 5 days is retired.

## Review (source check, 2026-12-10)
- verdict: VERIFIED WITH CORRECTIONS (status stays `open` only as a measurement; no bot to build)
- https://kalshi.com/culture/time-person-of-the-year-predictions — opened (stored copy 12-09 22:36Z). Says "The contracts close minutes after TIME announces its pick, and settle on the announcement." Matches; TIME is closed by design.
- Kalshi public get_market KXGAMEAWARDS-2026-GTA (fetched_at 2026-12-10T01:03:52Z): active, close 2027-12-31T15:00Z, expected expiration 2026-12-31T15:00Z, 0.94/0.95, yes_bid size 42.9k, yes_ask size 33.4k. Matches the file's close/expiry and price; displayed sizes differ from the file's (books move) — treat its depth figures as one snapshot.
- Not re-opened this shift (the shift ran out): the Word-of-the-Year news URLs, merriam-webster.com pages, the 2025 Kalshi Game Awards / TIME pages, defirate, digitalcitizen (Game Awards time). The Word-of-the-Year section is therefore UNVERIFIED and must not be traded on; it is not a settlement-lag claim anyway.
- Correction: the measurement depends on P8-04 having held/watched KXGAMEAWARDS legs through the 12-11 00:30Z show; if `data/episodes/2026-12-11` has no Game Awards prints, the kill fires on 2026-12-14 as written.

## Killed 2026-12-11 15:45Z (PM P8, Kenji Albrecht) — by its own pre-declared rule, three days early
Measured with `pods/P8/analysis/gameawards_reveal_window.py` (read-only: 36 slow-tick snaps 12-10 21:24Z → 12-11 15:10Z,
plus the 12-10/12-11 recorder episodes).
- **Coverage.** 167 KXGAMEAWARDS markets in 29 events, all still `active` at 15:10Z (no `result` yet, so the window
  the idea asks about was open the whole time). 23 events have a unique winner (YES bid ≥ 0.99); 6 have none yet.
- **Proxy correction.** The idea's reveal proxy (first print ≥ 0.97 on the winner) fires **pre-show** on GOTY: GTA sat at
  0.96–0.98 from 12-10 22:25Z, so the 0.97 proxy turns real-uncertainty favourite pricing into 22 fake "stale" quotes.
  The proxy used is the peg: first snap with winner yb ≥ 0.99 and every other leg yb ≤ 0.03. Reveal snaps run
  00:57Z (8 events) to 04:30Z (GOTY).
- **Result: 0 qualifying windows.** In every post-reveal snap of all 23 events, no winner YES ask ≤ 0.98 and no loser
  YES bid ≥ 0.02 with ≥ 10 lots: winners pin at 0.99 bid with no ask, losers at ≤ 0.01. The episode prints agree:
  the only post-show prints (16, 04:27–04:32Z, GTA and LEG) are all at 0.99/0.01, against a 272k-lot 0.99 YES bid and
  no NO bid on GTA.
- **Second clause also fires.** The episodes hold no Game Awards prints between 00:30Z and 04:27Z. The recorder's
  150-market cap did not see the show, so at the engine's resolution the class is observable only after the peg.
- **Limit.** Snaps are ~30 min apart, so a window under 30 min is invisible here. That is the bot's resolution too
  (no bot can watch 167 legs at 20 per bot), so it does not rescue the idea.
- Trigger 3 is shelved for good, as the kill condition says. The Word of the Year side-check (record `result` and whether
  M-W named "doomscrolling") stays a no-trade note for whoever sees KXWORDOFTHEYEAR-26DEC determine.

