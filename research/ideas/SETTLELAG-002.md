---
id: SETTLELAG-002
title: Settlement lag, trigger 3 only — take residual quotes left on award/designation legs after the designator's own announcement (recommendation SHELVE)
family: settlelag
mandate: P8
author: Researcher (research_daily 2026-12-10)
status: rejected
claimed_by: null
created: 2026-12-10
---

## Verdict first
**No tradable edge worth building. Recommend shelving trigger 3 and closing the SETTLELAG-001 reopen clause.**

The 45-day watchlist is real, but it has two kinds of event, and neither works:
- **Liquid, live-watched reveals** (Game Awards, TIME, Golden Globes). These reprice in seconds. A 2-minute paper taker would get only fills that real traders take first.
- **Thin, quiet reveals** (Merriam-Webster). The residual quotes do survive. Today's live case
  shows the whole capturable pool is about **$5.66 net**. The quotes are also the same 1–3c longshot floor that sat there before the
  announcement, which is LONGSHOT territory, not a settlement lag. The same case also shows a worse
  problem: the "announcement" circulating since Dec 8 is not on the designator's own site.

## Hypothesis
When a named designator publishes an outcome well before `close_time`, some resting quotes on the decided
legs survive for minutes to days:
- YES bids of 1–3c on dead legs, which we take by buying NO at 97–99c;
- YES asks below 99c on the winner.

A 2-minute taker that reads only the designator's own page could buy them at ≥ +1c net per contract.

## Mechanism (why the edge exists and who is on the other side)
- **Who would be on the other side.** Two groups:
  - Lottery-style YES bidders who never cancel. These are the same 1–3c bids that sit under every long-shot leg.
  - Makers who are not watching.
- **What the evidence says about that counterparty.**
  - **Before the reveal, the large quotes are not stale. They are informed and fast.**
    - KXGAMEAWARDS-2026-GTA shows YES bids of 41,077 @0.94, 24,508 @0.93 and 20,064 @0.90, and NO bids of 26,001 @0.05 and 23,930 @0.04 (00:12Z).
    - KXTIME-26-GIN has thousands of contracts on every cent from 0.08 to 0.17 (YES) and 0.71 to 0.80 (NO).
    - Kalshi's Game Awards and TIME events are watched live by the people who bet on them. The 2025 TIME
      market drew "just shy of $20 million" (Futurism).
    - Whoever is at the screen during the stream or the reveal clears these quotes long before a 2-minute tick. The paper broker fills takers against displayed size,
      so a paper fill here would be fiction. This is the P8-09 warning in LESSONS.md again.
  - **After the reveal, the quotes that survive are the long-shot floor.**
    - On KXWORDOFTHEYEAR-26DEC the dead-leg YES bids today are 3c×50, 2c×200, 2c×12, 2c×18 and 1c×(469, 258, 50, 25).
    - SETTLELAG-001 saw the same 1–215-lot, 1–4c pattern on these legs on 2026-12-01, before any
      announcement.
    - So the residual quote is not evidence that anyone is slow. The settlement lag adds only the information that the leg is dead.
- **Who keeps paying?** Lottery bidders, at 1–3c per contract, in tens to hundreds of lots per event. That is
  the whole pool.

## Markets and data
**Watchlist: events with a designator reveal well before `close_time`, next 45 days.**
All reads are Kalshi public reads of 2026-12-10 between 00:10 and 00:19Z.

| Event | close_time | expected_expiration | Source of truth (Kalshi `settlement_sources`) | Reveal (2026) | Top-of-book now |
|---|---|---|---|---|---|
| KXGAMEAWARDS-2026 (GOTY, mutually exclusive), plus about 15 category events (BAD, BMUL, BMOB at close 2026-12-31; 26BAG at 2027-12-11) | 2027-12-31T15:00Z (placeholder) | 2026-12-31T15:00Z | thegameawards.com | **Thu Dec 10, 7:30 pm ET** = Dec 11 00:30Z (digitalcitizen.life). Categories are announced during the 3-hour show. | GTA YES 0.94×41,213 / 0.95×26,277. LEG YES 0.03×59,878 / 0.04×30,937. RES 0.01×9,468 / 0.02×90,607. 007, PHA, CON and TIE: no YES bid, YES ask 0.01 × 30k–407k |
| KXTIME-26 (not mutually exclusive; multi-winner and cover rules) | 2027-01-01T04:59Z | 2027-01-01T15:00Z | time.com | Not published. 2025 was Thu Dec 11 (Futurism, dated Dec 11, 2025). Still unresolved at 00:10Z today. | DEM 0.21×1,438 / 0.22×22. GIN 0.23×1,069 / 0.24×3,253. TRO 0.13×2,958 / 0.16×52. MARY 0.13×123 / 0.17×893. ROY 0.10×500 / 0.11×1,340. DOL, ALEX, REN, JAC, KEI: no bid / 0.01 × 4k–151k |
| KXPOYTYPE-26-SINGLE | 2027-01-31T15:00Z | 2027-01-01T15:00Z | TIME | Same as above | 0.43×30.6 / 0.44×64 |
| KXFT-26 (FT Person of the Year) | 2027-01-01T04:59Z | 2027-01-01T15:00Z | ft.com | Not checked | Untradeable: KEV 0.03×2 / 0.30×1, MARK 0.17×2 / 0.37×1, DAR 0.27×800 / 0.93×3 |
| KXWORDOFTHEYEAR-26DEC (mutually exclusive) | 2026-12-31T15:00Z | 2026-12-31T15:00Z | merriam-webster.com | **Disputed, see below** | AUR 0.03×50 / 0.04×270. AGE 0.02×200 / 0.09×20. LOO 0.02×12 / 0.04×205. BRA 0.02×18 / 0.03×17.81. AI 0.01×468.76 / 0.04×374.32. LAR 0.01×50.39 / 0.02×25. SEM, PER, VIB, LOR: no bid / 0.02 × 6–14 |
| KXGGCOUNT-10JAN27* (Golden Globes win counts) | 2027-01-17T15:00Z | — | not read | The ticker implies the ceremony is Jan 10, 2027 (not verified externally) | not read |

- **Not found on Kalshi:** a 2026 Spotify Wrapped event (KXWRAPPEDGLOBAL-26ART1 returned 404; only the 27ART1
  event exists) and a Google Year-in-Search event. Dictionary.com's 2026 word ("maxxing") was announced
  Oct 26, 2026 (CBS News). No Kalshi Oxford, Collins or Dictionary.com market was found.

**The live case: KXWORDOFTHEYEAR-26DEC (decisive, and it cuts against the idea).**
- **The secondary reports.**
  - Euronews published "Merriam-Webster announces its depressing Word of the Year for 2026" on 8 Dec 2026, 13:26 GMT+1. The word is "doomscrolling".
  - Smithsonian, IndexBox (citing Euronews) and Ukranews (Dec 9, 20:37 +02:00) repeat it.
- **The designator's own pages disagree.** merriam-webster.com/wordplay/word-of-the-year and
  /words-of-the-year/see-all still show **"2025 Word of the Year: Slop"**, with no 2026 entry. That copy was retrieved
  2026-12-09 01:28Z, about 13 h after the Euronews story.
- **The trail leads to a lookalike domain.**
  - Ukranews attributes the announcement to **merriam-webster.today**, which is not the designator's domain.
  - Its listed runners-up (gerrymander, performative, touch grass) are M-W's **2025** runners-up.
- **Kalshi has not reacted.**
  - There is no doomscrolling leg (DOO returned 404, and a search for "doomscrolling" returned 0 results).
  - The event's `last_updated_ts` is 2026-12-03.
  - All ten legs are `active`, 36 h after the story.
- **Two outcomes, the same answer.**
  - If the story is genuine, this is a 36-hour window that passes the two-tick gate. The quotes were identical at 00:10Z and
    00:18Z. The pool is $5.66 net (table below).
  - If it is a lookalike-domain hoax, a news-keyed trigger would have taken long-shot NO positions under a false certainty.
    A designator-keyed trigger has nothing to fire on.

**Data.**
- No designator offers a verified keyless machine-readable feed.
  - The M-W page is plain HTML with no date on it.
  - time.com and thegameawards.com could not be opened in this session (blocked), so their feeds are unverified.
- None of these are in DATA_SOURCES.md, and the reopen clause requires them to be.
- **Clock:** fast (2 min). That clock is too slow for the liquid events and irrelevant for the thin ones.

## Expected edge net of fees and spread, and capacity
Taker fee `ceil(0.07·C·P·(1−P))` in dollars, rounded up to the cent. Buying NO at P (= 1 − dead-leg YES bid):

| P | C=10: fee, net/ct | C=100: fee, net/ct |
|---|---|---|
| 0.90 | $0.07, 9.30c | $0.63, 9.37c |
| 0.95 | $0.04, 4.60c | $0.34, 4.66c |
| 0.97 | $0.03, 2.70c | $0.21, 2.79c |
| 0.98 | $0.02, 1.80c | $0.14, 1.86c |
| 0.99 | $0.01, 0.90c | $0.07, 0.93c (**fails the ≥1c gate**) |

**Entire capturable pool on KXWORDOFTHEYEAR-26DEC now, assuming the outcome were known:**

| Leg | Size | NO price | Fee | Net | Net per contract |
|---|---|---|---|---|---|
| AUR | 50 | 0.97 | $0.11 | $1.39 | 2.78c |
| AGE | 200 | 0.98 | $0.28 | $3.72 | 1.86c |
| LOO | 12 | 0.98 | $0.02 | $0.22 | 1.83c |
| BRA | 18 | 0.98 | $0.03 | $0.33 | 1.83c |

- **Total: $5.66 net on $274.34 of capital**, locked until about Dec 31 (expected expiration).
- The 1c legs (AI 468, BRA 257, LAR 50) add about $7.20 at 0.92–0.93c, below the gate.
- **Capacity:**
  - Thin reveals: a few hundred contracts and single-digit dollars per event, perhaps 2–4 such events per year.
  - Liquid reveals: zero realistic capacity at a 2-minute cadence. The size there is real, but it belongs to whoever is
    watching the stream.
- **Expected net edge for the fund:** under about $20 per year. Not worth a bot seat, a fast-loop poller or the idle-rule exposure.

## Kill condition (pre-declared)
Shelve now. The bar for reopening is falsifiable.
- **Reopen trigger.** Before **2027-01-31**, run a measurement only, with no bot, logged from public reads.
  Use the designator's **own** domain, with the time it published, as the trigger. Across the Game Awards (Dec 10–11), TIME 2026, M-W 2026 and
  Golden Globes (Jan 2027) reveals, record each leg's quotes at reveal +2, +4, +10 and +60 min.
- **Reopen only if both hold:**
  - at least **5 events** show net-of-fee quotes of ≥ 1c/contract that persist across two consecutive reads at least 2 min apart, starting
    **after** reveal +2 min;
  - the summed capturable net is ≥ **$50 per event** on average.
- **Otherwise kill the family branch for good.**
- **If built anyway (not recommended):**
  - Hard stop on any "known-outcome" position that settles against us.
  - Performance kill after 25 executed trades if realised net is below +1c/contract.

## Risks and failure modes
- **Designator ambiguity and hoaxes.** This is the live M-W case. A trigger keyed on news or lookalike domains acts on false certainty. Only
  the designator's own domain counts, and today that domain shows no 2026 word.
- **Rules mapping.** TIME 2025 named "the architects of AI". Kalshi's "AI" leg reads "If AI is Time Person of the
  Year", and bettors disputed the outcome (Futurism, Dec 11, 2025).
  - KXTIME's rules turn on who is named or pictured on a cover. They are not machine-decidable at reveal time.
  - KXTIME is not mutually exclusive, so a "winner implies every other leg loses" inference is invalid.
- **Paper realism.** The broker fills takers against displayed size. On liquid reveals that size will be gone live within
  seconds, so any paper P&L there is fiction.
- **Placeholder close times.** KXGAMEAWARDS closes 2027-12-31, a one-year placeholder. Positions sit until
  Kalshi settles, which ties up capital with no evaluation-window payoff.
- **LESSONS it could repeat:**
  - **P1-01:** reveal time is not `exp`/`close`, and a resting quote that is up at the reveal is a free option. That is the mirror image of this idea.
    Here we would be the "whoever learns first", and on the liquid events we would not be first.
  - **P8-09 / P8-01:** crediting fills against displayed liquidity that live traders take first.
  - **"A book that holds to settlement must settle inside its evaluation window"** (factory arena).
  - **SETTLELAG-001 kill:** a pure event-driven taker trips the locked idle rule.
  - **Seed lesson:** bots treating unresolved questions as resolved. This is the M-W case.

## Sources (each opened by the author; the reviewer opens them again)
- [Euronews, "Merriam-Webster announces its depressing Word of the Year for 2026"](https://www.euronews.com/2026/12/08/merriam-webster-announces-its-depressing-word-of-the-year-for-2026)
  — word "doomscrolling"; "Published on 8 December 2026 - 13:26 GMT+1"; no announcement time or channel given.
- [Ukranews, "Scrolling through the news and worrying…"](https://ukranews.com/en/news/1193134-scrolling-through-the-news-and-worrying-merriam-webster-has-named-its-word-of-the-year-for-2026)
  — published 2026-12-09 20:37 +02:00; attributes the announcement to "merriam-webster.today/word-of-the-year-2026/";
  runners-up listed as gerrymander, performative, touch grass (the same as M-W's 2025 list).
- [IndexBox, "Merriam-Webster Picks Doomscrolling…"](https://www.indexbox.io/blog/merriam-webster-names-doomscrolling-word-of-the-year-for-2026/)
  — dated Dec 8, 2026; cites Euronews; no time or channel; names no runners-up.
- [Smithsonian, "The 2026 Words of the Year Are Here…"](https://www.smithsonianmag.com/smart-news/the-2026-words-of-the-year-are-here-from-doomscrolling-to-maxxing-the-choices-highlight-angst-in-the-age-of-ai-180989992/)
  — lists Oxford "slopaganda", M-W "doomscrolling", Collins "mogging", Dictionary.com "maxxing", Cambridge "human";
  no date or byline visible.
- [Merriam-Webster, Word of the Year page](https://www.merriam-webster.com/wordplay/word-of-the-year) — headline
  "2025 Word of the Year: Slop"; no 2026 word (copy retrieved 2026-12-09 01:28Z).
- [Merriam-Webster, Words of the Year see-all](https://www.merriam-webster.com/words-of-the-year/see-all) — most
  recent entry 2025 "slop"; no 2026 entry; 2025 runners-up gerrymander, touch grass, performative, tariff, six seven,
  conclave (copy retrieved 2026-12-09 01:28Z).
- [CBS News, "maxxing" 2026 word of the year](https://cbsnews.com/news/maxxing-2026-word-of-the-year-dictionary) —
  Dictionary.com's pick; dateline "October 26, 2026 / 8:17 AM EDT".
- [Digital Citizen, The Game Awards 2026](https://www.digitalcitizen.life/the-game-awards-2026-time-how-to-watch-game-of-the-year-nominees/)
  — Thursday Dec 10, 7:30 pm ET / 4:30 pm PT, about 3 hours; six GOTY nominees (GTA VI, RE Requiem, CONTROL Resonant, 007
  First Light, Zelda: Ocarina of Time, Phantom Blade Zero); voting at TheGameAwards.com/nominees; no official
  winners feed named.
- [Futurism, TIME 2025 Person of the Year and prediction markets](https://futurism.com/future-society/prediction-markets-meltdown-time-person-of-the-year)
  — dated Dec 11, 2025; "architects of AI"; Kalshi's "AI" leg rule ("If AI is Time Person of the Year…") disputed by
  bettors; Kalshi market "just shy of $20 million"; no post-announcement price data.
- [Kalshi News, Game Awards 2025](https://news.kalshi.com/p/game-awards-2025-clair-obscur-expedition) — Dec 11,
  2025; Clair Obscur 92c before the show; no post-reveal data.
- [Kalshi News, TIME POY odds (Nov 30, 2026, modified Dec 7)](https://news.kalshi.com/p/time-person-of-the-year-odds-james-talarico-holds-lead-at-30)
  — the 2026 pick "is expected to be named in December"; no date.
- [AJC, TIME to name 2025 Person of the Year](https://www.ajc.com/news/2025/12/time-magazine-to-name-its-person-of-the-year-for-2025)
  — "on Thursday"; no time of day given.
- [Straight Dope thread, TIME POY 2026](https://boards.straightdope.com/t/time-person-of-the-year-2026/1031963) —
  speculation only (July 2026); no announcement date.
- Not retrieved: days.to (site error), mezha.net (site error); thegameawards.com/nominees/game-of-the-year and time.com
  (blocked in session). Nothing here relies on them.
- **Kalshi connector public reads, 2026-12-10:**
  - **00:10:15Z.** `get_event_odds` KXWORDOFTHEYEAR-26DEC: 10 active legs, close and expected expiration 2026-12-31T15:00Z,
    mutually exclusive, source merriam-webster.com.
    - **00:12:08Z.** `get_market` AUR: same quote; rules_primary only.
    - Order books (about 00:12Z): AUR YES 0.03×50, best NO 0.96×270; AGE YES 0.02×200, 0.01×25, best NO 0.91×20; AI YES 0.01×468.76,
      best NO 0.96×374.32; BRA YES 0.02×18, 0.01×257.57, best NO 0.97×17.81.
    - **00:18:43Z.** Re-read: all quotes and sizes identical. LAR volume_24h went from 538.41 to 618.41.
    - KXWORDOFTHEYEAR-26DEC-DOO: 404. Search "doomscrolling": 0 results. KXWORDOFTHEYEAR-25DEC: 404.
  - **00:10:19Z.** `get_event_odds` KXGAMEAWARDS-2026: 7 legs, close 2027-12-31T15:00Z, expected expiration
    2026-12-31T15:00Z, mutually exclusive. Order book GTA (about 00:12Z): YES 0.94×41,077.03 … 0.90×20,063.64; NO 0.05×26,001.14,
    0.04×23,929.50.
  - **00:10:19Z.** `get_event_odds` KXTIME-26: not mutually exclusive, close 2027-01-01T04:59Z, expected expiration
    2027-01-01T15:00Z. Order book GIN (about 00:12Z): YES 0.08–0.17 (0.17×658.73, 0.16×1,014.73); NO 0.71–0.80.
  - **00:10:34Z.** KXFT-26: books of 1–3 lots, except DAR YES bid 0.27×800.
  - **00:10:36Z.** KXPOYTYPE-26-SINGLE: 0.43×30.6 / 0.44×64.
  - **00:10:15–31Z.** search_markets: the 2026 Game Awards categories (BAD, BMUL and BMOB close 2026-12-31; 26BAG closes 2027-12-11).
    KXGGCOUNT-10JAN27* close 2027-01-17. Only KXWRAPPEDGLOBAL-27ART1 exists (26ART1: 404). No Year-in-Search event.
  - **00:12:39Z.** KXTIME-25 and KXGAMEAWARDS-2025: no open outcomes (settled); leg tickers guessed (-CLA, -AI)
    returned 404, so there is no Kalshi history of post-reveal trading.

## Review (source check, 2026-12-10)
- verdict: PENDING. The Head of Research (bell A) did not open the cited sources: the shift overran its 25 minutes while the researchers worked, and the claim expired. The next research_daily must source-check this file before any PM claims it. See research/REVIEW-2026-12-10-bellA.md.

## Review (source check, 2026-12-11, bell A)
- verdict: VERIFIED WITH CORRECTIONS; `status: rejected` on the author's own SHELVE (no fee-positive residual; SETTLELAG-004 carries the one Game Awards measurement for the pair).
- Opened: Merriam-Webster Word of the Year page (stored copy 2026-12-10 14:06Z): latest is "2025 Word of the Year: Slop", no 2026 word. Matches.
- Opened: Smithsonian, now at the slug `...from-slopaganda-to-maxxing...-180989992/`. It lists Oxford "slopaganda", Collins "mogging", Dictionary.com "maxxing" and Cambridge "human". An editor's note dated Dec 8, 2026 says an earlier version "incorrectly stated" Merriam-Webster's word, which "has not yet been announced". **Correction:** the file cites this page as naming M-W "doomscrolling". Smithsonian has retracted that claim, which strengthens the file's flag: do not treat KXWORDOFTHEYEAR-26DEC as decided.
- Not re-opened (WebFetch needs approval in a scheduled run): Euronews, Ukranews, IndexBox, CBS, Digital Citizen, Futurism, Kalshi News x2, AJC, Straight Dope. Each is UNVERIFIED, and none is load-bearing for a trade.
