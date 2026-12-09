---
id: LONGSHOT-006
title: "SHELVE: no durable non-award supply for exclusive-bucket tail NO (m1 seat rule unmet on 24/24 frames; weekly chart series leak their outcome before m1 pulls)"
family: longshot
mandate: P1
author: "P1 researcher"
status: open
claimed_by: null
created: 2026-12-09
---

## Hypothesis
P1-01's retired idea (and its unseated mutant `strategies/p1_tail/p1_bucket_tail_no_m1.py`) assumes that
mutually exclusive, 3+-leg events outside awards, weather, macro, sports, politics, crypto and finance list on
Kalshi often enough to keep a maker NO bot busy, and that their 3-15c legs are overpriced (favourite-longshot
bias, FLB). The pre-registered seat rule is that at least 5 non-award, 3+-leg exclusive events pass m1's
filters on one live frame. **Finding: the rule was met on none of the 24 synced frames, and the non-award
series that do recur weekly (Netflix Top 10 and Billboard Hot 100 rank buckets) have an information timeline
that makes m1's `exp − 30 h` pull unsafe. Recommendation: shelve m1. Do not seat it, and do not loosen its
filters to manufacture supply.**

## Mechanism (why the edge exists and who is on the other side)
- **Claimed counterparty.** Lottery-minded takers who buy cheap YES on "will X be #1". Becker's trade-level
  Kalshi table shows makers earning more than takers in this area. Entertainment: taker −2.40% / maker +2.40%
  (gap 4.79 pp, 1.5M trades). Media: −3.64% / +3.64% (7.28 pp, 0.6M). These are pooled across all prices; they
  are not tail-specific.
- **Evidence against a tail-specific FLB here.** BDW's price-slope (FLB) coefficient for Entertainment is 0.020
  (SE 0.012, **not significant**, N 25,541). Weather is 0.031***, Crypto 0.058***, Other 0.053***, Politics
  0.022 (n.s.). The Entertainment constant is −2.809*** (pre-fee profit regressed on price). I read that as
  buyers losing on average at every price in Entertainment, without the loss concentrating in the cheap legs.
  That is a maker-vs-taker effect, not a longshot effect, and I have not checked the units of the constant.
  BDW's table has no separate Science/Technology or Culture row.
- **Who really lifts our NO bid in the recurring series.** The outcome of a weekly chart is fixed by a tracking
  window that ends before the market closes. Netflix: hours Monday–Sunday, list published Tuesday. Billboard:
  the timing was not verified. Public partial data accumulates through that window. A taker who lifts a 4c YES
  ask late in the window is plausibly informed, which is the adverse selection the P3-01 lesson warns about. The
  lottery buyer exists, but mostly early in the week, when our fill rate is lowest.

## Markets and data
How the list was built: I re-implemented m1's `eligible()` and candidate logic in a scratch script that is not
committed: skip_prefixes, skip_cats, `mx == 1`, ≥3 two-sided legs, S ≤ 1.30, 30 h ≤ exp − now ≤ 14 d, close ≥ 30 h,
NO-bid band 3-15c, maker fee, min_edge 0.3c. I ran it over **every synced frame**: data/snaps/2026-12-02 (10 frames,
00:09–04:45) and data/snaps/2026-12-09 (14 frames, 01:36–08:14 UTC).

**Result: 0 non-award events passed on any of the 24 frames.** The only events that ever passed were KXGAMEAWARDS
(10/10 on 12-02 from 04:14, then 8–17 per frame on 12-09). Award series, excluded by the brief, also seen:
KXGGWINNER, KXGRAMMY/KXGRAMAOTY and KXOSCAR*. All of them fail max_days (exp ≥ 32 days).

Non-award exclusive series in m1's allowed categories, from all frames plus the Kalshi public tools on 2026-12-09
08:30Z:

| Series (cat) | Events seen | Legs on Kalshi / in engine frame | In-band legs (3-15c), 24 h vol | Reveal vs Kalshi dates | Why it fails m1 |
|---|---|---|---|---|---|
| KXNETFLIXRANKMOVIE, …SHOW, …MOVIEGLOBAL, …MOVIERUNNERUP (culture) | weekly; 26DEC07 and 26DEC14 seen (≈4 events/week ⇒ ~12 in 21 d) | 10 / 1–2 | MOVIE-26DEC14: one leg, In a Holidaze NO bid 0.96, vol 175. SHOW-26DEC14: Hunting Wives S2 YES 1/3c, vol 2,243; Trinity 32/36c. All other legs 1c with no bid | Tracking week ends Sun; list published Tue (time of day not stated by Netflix). close Mon 23:59 ET (Tue 04:59Z), exp Tue 15:00Z. m1 pulls at Mon 09:00Z, i.e. **after** the tracking week ends | <3 two-sided legs in the frame (vol24 < 25 and 1c/no-bid legs are dropped by the universe); 0–1 in-band legs |
| KXBBSINGLE (culture), one event per song per chart date | 4 (26DEC19JIN, 26DEC26DRA/JIN/LAS) | 11 / 1–2 | 26DEC26JIN-7T10 NO bid 0.96, **vol 0**; 1T2/3T4/5T6 spreads 49–50c | close Mon 15:00Z, exp Tue 18:00Z (chart dated Sat). Billboard's reveal schedule is **unverified** (page blocked) | <3 legs in frame; in-band legs untraded; tracking-week leak as for Netflix |
| KXLLM1 (tech), weekly + month-end | 26DEC07, 26DEC14, 26DEC31 | 7 / up to 7 | 26DEC31: Claude 9.2/10c, ChatGPT 3.6/3.8c (vol 8.6k–11k); weekly: favourite 96–98c, the rest ≤3c | Leaderboard is public continuously; flips on unscheduled model releases (a jump with no schedule). exp = settle date | 26DEC31 exp 22 d > max_days until Dec 17; weekly has no in-band legs; **maker fee charged** (`fee[2]=1`) |
| KXTECHRANKLISTAICODE (tech), weekly | 26DEC07, 26DEC14 | 9 / 1–9 | none (favourite 88/98c, rest 1–3c) | as KXLLM1 | no in-band legs; `mx` missing on 12-02 frames |
| KXWORDOFTHEYEAR (culture) | 1 (26DEC) | ≥4 / 4 | AI 4/6c, Aura 3/4c, larping 15/21c; vol 8–340 | Announcement date: not found; exp Dec 31 15:00Z | exp 22 d > 14 d; S = 0.28 (legs missing) |
| KXRANKLISTGOOGLESEARCH, KXGOOGLESEARCH-* (culture) | 1/yr | 7 / 7 | none (FLA YES bid 0.99, the rest ≤1c) | Already revealed (Google Year in Search); exp Dec 31 is a placeholder | exp > 14 d; outcome known |
| Spotify Wrapped: KXTOPARTISTUSA, KXTOPSONGRUNNERUPUSA, … (culture) | 1/yr each | ≤4 / ≤4 | none after the reveal (Drake 96/97c on 12-02) | Revealed early Dec; exp Dec 31 placeholder | exp > 14 d; annual |
| KXTIME-26 (Entertainment) | 1/yr | many | DEM 8/9c, Hinojosa 11/13c, Peltola 11/12c, … | Announcement date not verified; exp 2027-01-01 15:00Z | `mutually_exclusive: false` (multiple winners possible), so m1 never sees it as mx |
| KXCBDECISION*/KXCBD* (economics), KXFOMCDISSENTCOUNT, KXRATECUTCOUNT | per meeting | 1–6 / 1–6 | none in band | Release times known | **Mandate leak**: central-bank and Fed-count series are macro, but neither the skip_cats nor the skip_prefixes match them (KXRATECUTCOUNT and KXFOMCDISSENTCOUNT do not start with KXFED). They fail today only on leg count and price |

- **Box office:** no weekend box-office exclusive series surfaced in `search_markets` ("weekend box office",
  "box office opening weekend"). The hits were Golden Globes Box Office (an award), KXBIGBOXARRAY (an index ladder)
  and others. Not listed, as far as these searches show.
- **Fees.** Per-market `fee` in the frame is `['k', 1.0, 0]` (no maker fee) for KXNETFLIX*, KXBBSINGLE,
  KXWORDOFTHEYEAR, KXRANKLIST*, KXTOPARTIST* and KXTECHRANKLISTAICODE. It is `['k', 1.0, 1]` (maker fee charged) for
  KXLLM1 and KXRATECUTCOUNT. None of these is in `config/fund.json` `fees.maker_series`, so the flag comes from
  GET /series.
- **Why m1 cannot see the thin events even when Kalshi lists them.** `engine/adapters/kalshi.py::_finish`
  drops a non-priority market with vol24 < 25 (`universe.min_vol24`) or spread > 0.25 (`max_spread`), and keeps
  only the top 900 by vol24 (`max_markets`). Far-dated markets enter only through `discover_far`, which needs vol24 ≥ 150
  and keeps the top 400. A 10-leg Netflix event therefore arrives in `ctx.markets` with 1–2 legs, and m1's
  `len(legs) < 3` drops it. This is structural, not a one-day accident.
- Clock: slow, as in m1. Nothing here needs a faster clock.

## Expected edge net of fees and spread, and capacity
Typical in-band leg: NO bid L = 0.96, so y = 4c, and S ≈ 1 when the event is complete.
- m1 fair: fair_yes = y·(1−0.20)/max(1,S) = 3.2c. m1 edge = 1 − 0.032 − 0.96 − fee − 0.005 = **+0.3c**. That is exactly
  `min_edge`, so a full event only just qualifies.
- Maker fee where charged (KXLLM1): ceil(0.0175·50·0.96·0.04) = ceil(3.36c) = $0.04 per 50 lots (0.08c per contract).
  The engine's 100-lot average is ceil(0.0175·100·0.96·0.04) = $0.07, or 0.07c per contract. A taker NO at the same
  price would pay ceil(0.07·50·0.96·0.04) = $0.14 per 50 lots (0.28c per contract) and cross a 2–3c spread, so a
  taker version is dead on arrival.
- At y = 10c (the KXLLM1 26DEC31 Claude leg, maker fee charged): fair 8c, cost 0.90 + ceil(0.0175·100·0.9·0.1)/100 = 0.9016.
  Edge = 1 − 0.08 − 0.9016 − 0.005 = +1.3c **before** adverse selection from an unscheduled model release.
- Power: the per-contract SD at y = 4c is 19.6c. Detecting +0.8c at 2 SE needs (2·19.6/0.8)² ≈ **2,400 independent
  fills**. At 0–1 in-band legs per weekly event and ~0–2,000 contracts of 24 h volume per leg, this is years of flow.
- Capacity: optimistically 4 Netflix + ~4 Billboard events a week, each with ≤1 tradeable in-band leg, and our share of
  maker fills perhaps 50–100 contracts per leg. That is ≤800 contracts a week ≈ **≤$6/week** at +0.8c, before any
  adverse-selection loss. Not worth a seat.

## Kill condition (pre-declared)
This idea is filed as **shelved**. It may be reopened only if ALL of the following hold on at least 3 frames, each
on a different day, before 2026-12-30:
1. ≥5 non-award events pass m1's filters unchanged (this script re-run on `data/snaps`).
2. Each passing series has a written reveal time that comes **after** m1's pull time, and the gate run asserts this
   (LESSONS P1-01 rule).
3. Each passing series has a tracking-window end that comes after the pull.

Otherwise the shelf is permanent. If the idea is ever seated, kill it after ≥300 settled fills if z < 0 (z as in m1's
THESIS), or if cumulative net P&L < −3% of bot capital, whichever comes first.

## Risks and failure modes
- **P1-01 (pull clock reads the wrong date).** For Netflix, exp − 30 h is Monday 09:00Z. The tracking week (Mon–Sun)
  is already over, but close is still ~20 h away. m1 would rest bids through the whole week while daily public data
  points at the winner. This is a slower version of the Game Awards reveal. Netflix's published day is Tuesday; the
  time of day is unverified. Billboard's timing is unverified, so under the P1-01 rule ("a bot that cannot find the
  reveal time must not quote") m1 must not quote KXBBSINGLE.
- **P3-01 (exposure window / informed flow).** A fair value fixed at y·0.8 does not move as the week's data arrives.
  The edge (0.3–1.3c) is far smaller than the move in a leg's probability when one day's ranking comes out, and
  `fade_move` reacts only after the fill.
- **P8-06 (filters that never fire / leak).** m1 lets central-bank and Fed-count series (KXCBDECISION*, KXCBD*,
  KXFOMCDISSENTCOUNT, KXRATECUTCOUNT; cat "economics") through. Today they fail only on leg count and price. If m1 is
  ever revived, add them to the skip list and assert that the skip removes ≥1 live market.
- **"A book that holds to settlement must settle inside its evaluation window."** The annual "who will be" events
  (Word of the Year, Google Year in Search, Spotify Wrapped, TIME) have placeholder exps of Dec 31 or Jan 1 that come
  after their real reveal. That is exactly the KXGAMEAWARDS pattern, and not a separate supply of events.
- **Selection by fill.** The legs with any 24 h volume are the ones somebody has information about. Legs at 1c with
  no YES bid are the untouched ones, and they sit below m1's 3c floor anyway.
- **Data limitations.** Only 2 days of frames exist (snapshot_retention_days 7; 12-02 and 12-09 are synced). The
  21-day supply estimate for weekly series comes from ticker dates (26DEC07, 26DEC14, 26DEC19, 26DEC26) and is not an
  observed 21-day count.

## Sources (each opened by the author; the reviewer opens them again)
- [Bürgi, Deng & Whelan, Makers and Takers, UCD WP25/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf).
  Table 8 price-slope coefficients:
  - Entertainment 0.020 (SE 0.012, not significant), constant −2.809***, N 25,541.
  - Politics 0.022 (n.s.).
  - Climate & Weather 0.031***.
  - Crypto 0.058***.
  - Other 0.053***.
  - Overall makers −11.99% vs takers −31.46%.
  - No Culture or Science/Tech row.
- [Becker, prediction-market microstructure (reader mirror of jbecker.dev)](https://hn.jakechampion.name/reader/https://www.jbecker.dev/research/prediction-market-microstructure).
  Taker/maker excess return by category:
  - Entertainment −2.40%/+2.40% (1.5M trades).
  - Media −3.64%/+3.64% (0.6M).
  - World Events −3.66%/+3.66% (0.2M).
  - Weather −1.29%/+1.29%.
  - 5c contracts win 4.18%; 1c takers win 0.43%.
  - Secondary: the original domain was not opened directly.
- [Netflix, "Top 10 things about Netflix Top 10"](https://about.netflix.com/en/news/top-10-things-about-netflix-top-10).
  Hours are measured Monday to Sunday, and the lists are published on Tuesday. No time of day is given.
- Kalshi public connector, 2026-12-09 08:30–08:31Z:
  - `get_event_odds` on KXNETFLIXRANKSHOW-26DEC14 (rules: "The Netflix charts are updated on Tuesday. Therefore,
    the market will close at 11:59 PM ET the day before"; close 2026-12-15T04:59Z, exp 15:00Z).
  - `get_event_odds` on KXNETFLIXRANKMOVIE-26DEC14 (10 legs, Grinch 44/45c, In a Holidaze NO bid 0.96).
  - `get_event_odds` on KXBBSINGLE-26DEC26JIN (11 legs; close 2026-12-21T15:00Z, exp 2026-12-22T18:00Z).
  - `get_event_odds` on KXTIME-26 (`mutually_exclusive: false`; exp 2027-01-01T15:00Z).
  - `search_markets` "weekend box office", "box office opening weekend", "domestic box office weekend top movie",
    "Time Person of the Year", "top free app App Store".
- Fund data (read-only):
  - data/snaps/2026-12-02/*.json.gz and data/snaps/2026-12-09/*.json.gz (24 frames).
  - engine/adapters/kalshi.py `_finish`/`discover_far`.
  - config/fund.json `universe` and `fees`.
- Not opened (blocked or not found): the Billboard Hot 100 release schedule (Wikipedia fetch blocked), Merriam-Webster's
  2026 announcement date, TIME's 2026 announcement date, and FlixPatrol daily ranks. Every claim that depends on them
  is marked unverified above.
