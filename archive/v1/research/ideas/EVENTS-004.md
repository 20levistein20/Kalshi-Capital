---
id: EVENTS-004
title: Forecaster beat — film reception (Rotten Tomatoes Tomatometer ladders, KXRT) from franchise/director base rates, entered early and exited before the review embargo
family: events
mandate: P7
author: P7 developer (committee rework round)
status: seated
claimed_by: null
created: 2026-12-02
---

## Hypothesis
KXRT ladders ("Avengers: Doomsday: Rotten Tomatoes score above N") are priced weeks before any review
exists. Until the review embargo lifts, the only information is the film's reference class (franchise,
director, studio slate) plus studio-managed hype: trailers, curated "first reactions" and second-hand
test-screening reports. The hypothesis is that, in this pre-embargo window, the ladder's centre is
anchored on hype rather than on the reference class, so that on some films the class puts a strike's
P(score > N) at least ~12c away from the ask. A forecaster that prices the whole ladder from the class,
enters only in that window and exits before the embargo lifts can beat the market there. The edge, if
any, exists only before the first reviews: after them the score is largely known.

## Mechanism (why the edge exists and who is on the other side)
- **Who is on the other side.** Pre-embargo takers on a tentpole's RT ladder are mostly fans and
  hype-followers. The only "news" they can trade on is studio-curated or second-hand. Example: the one
  widely circulated Avengers: Doomsday reaction is a scooper's account of a private, pre-reshoot test
  screening attended by Kevin Feige and studio staff ("some even called it the best Marvel movie yet").
  That is not a critic's review and it is selected to be positive.
- **Why the reference class should help.** The settlement number is a critics' aggregate with a wide,
  documented spread inside one franchise: the 12 post-Endgame MCU films (to Sept 2024) scored 46, 47, 62,
  63, 74, 78, 79, 82, 84, 91, 91 and 93. A ladder priced off "it's an Avengers film" can sit well away
  from that distribution in either direction.
- **Why this is not "the model is smarter".** The forecaster may trade only (a) before any review
  exists, (b) early in the market's life (TimeSeek's only positive cells for Claude: +0.167 BSS at Open+1,
  +0.059 at 25% of life, +0.301 on toss-ups; -0.829 at Close-1) and (c) when the class disagrees with the
  ask by more than the engine's conf-scaled hurdle. It must exit before the embargo lifts, the single
  most informative event.
- **The honest bear case (stated up front).** Bürgi, Deng & Whelan find no significant
  favourite-longshot slope in Entertainment (price coefficient 0.020, SE 0.012). These are among Kalshi's
  deepest entertainment ladders (KXRT-AVE-90 lifetime volume ~481k, open interest ~205k), and on
  2026-12-02 the MCU class AGREED with the market: 5/12 above 80 (0.42) against KXRT-AVE-80 at 0.46/0.48;
  3/12 above 85 (0.25) against KXRT-AVE-85 at 0.29/0.31. Neither passes the hurdle. The edge is therefore
  a hypothesis about other films (directors or franchises with a class far from the hype), not something
  observed. The kill condition tests it.

## Markets and data
- **Kalshi series:** KXRT exactly (events KXRT-<FILM>: KXRT-AVE, -VIO, -ZER, -DUNE, -WER, -ANG as of
  2026-12-01). Not the ~100 per-film KXRT<FILM> series that a prefix match would also catch. KXRT is in
  P7's `universe.series_by_pod`.
- **Kalshi fields:** yes/no bid/ask and sizes, `close` and `exp` (equal on KXRT-AVE: 2026-12-21 15:00Z),
  rules text, vol24, depth. Strikes are "Above N", strictly greater (a 75 resolves "Above 75" NO).
- **Rules trap found while filing.** On KXRT-AVE, strikes 72, 77, 82 and 87 settle "on Dec 21, 2026 at
  10:00 AM ET", while 45-70, 75, 80, 85, 90 and 95 settle "on the Monday after wide release at 10:00 AM
  ET". If the release date moves (the UK date is reported as Dec 16 against Disney's US Dec 18), those
  two groups could settle on different Mondays. Read every strike's rules_primary before forecasting a
  ladder as one curve.
- **External, keyless sources:** the Rotten Tomatoes film page (the settlement source, which shows
  whether reviews exist), franchise/director score histories from an opened source, studio or trade
  press for the release date and the review-embargo date.
- **Clock:** slow (30 min). Forecasts last 6 h and are refreshed each shift. The engine (ForecastTrader)
  HOLDS a position whose forecast has expired; the only exits are a fresh forecast more than 1c below the
  bid (`edge gone`) or a flip. So the beat must publish a final exit forecast (held side's probability at
  least 2c below its bid, conf 0.2 so it cannot open the other side) in the last shift before the
  embargo lifts.

## Expected edge net of fees and spread, and capacity
- **Fees (taker, C = 100):** at a 0.48 ask, ceil(0.07 x 100 x 0.48 x 0.52) = $1.75, so 1.75c per
  contract; at 0.31, ceil(0.07 x 100 x 0.31 x 0.69) = $1.50, so 1.50c; at 0.71, $1.45. KXRT charges no
  maker fee (series fee type "quadratic"), but the ForecastTrader takes.
- **Hurdle.** The ForecastTrader needs edge after fee of at least 0.05 / conf. The beat caps conf at 0.5,
  so it needs 10c after fees. Worked example on KXRT-AVE-80 (0.46/0.48): YES needs p >= 0.48 + 0.0175 +
  0.10 = 0.5975; NO (ask 0.54) needs p <= 1 - (0.54 + 0.0175 + 0.10) = 0.3425. The MCU class (0.42) is
  inside that dead zone, so no trade, which is the correct answer for this film today.
- **Expected net edge (planning assumption, not a measurement).** +3c per contract on the few forecasts
  that clear the hurdle, i.e. a 12c+ class-vs-ask gap realised at about a quarter. No study measures this
  on Kalshi; BDW's entertainment result argues against a structural bias.
- **Capacity.** Deep: thousands of contracts at the touch on tentpole strikes (KXRT-AVE-80 ask 46k,
  -90 ask 21k). The binding limits are the ForecastTrader's 5% of bot equity per market and the risk
  gate's subject cap (one film = one subject). Realistic volume: 0-3 qualifying films a month, at most 3
  strikes each.

## Kill condition (pre-declared)
Kill (retire the bot from this beat) on any of these:
- (a) The fund rule: after 30 resolved forecasts, Brier is no better than the market mid's Brier at
  forecast time.
- (b) After 40 fills or 45 days, whichever comes first, realised edge at fill vs outcome is below +1c per
  contract net of fees, or net P&L is below 0.
- (c) Hygiene: any forecast published after a film's first reviews posted, or more than 20% of
  forecasts at progress above 0.25 or mid outside 0.20-0.80. Fix the process and restart the sample.
- (d) Exit discipline: two positions held through an embargo lift (exit forecast missed) pause the beat.
- Parked (not proven) if fewer than 5 forecasts clear the engine's hurdle by 2027-01-31: the
  class-vs-ask gap the mechanism needs does not occur often enough to test.
- Report independent films beside every forecast count: all strikes of one film are one outcome.

## Risks and failure modes
- **The market is simply right** (LESSONS: "your model usually moves to Kalshi's price"). The bear case
  above already shows the class agreeing with the market on the flagship film.
- **Small, drifting classes.** n is about 10-30 per franchise, and the MCU class above stops at Sept 2024
  (it excludes the 2025 releases). Add entries only from an opened source.
- **Embargo timing unknown.** If reviews post earlier than assumed, the position rides through the most
  informative event (the engine holds). Assume 7 days before release when the date is unknown.
- **Release-date and rules ambiguity.** See the rules trap above (two settlement wordings on one ladder;
  conflicting UK/US dates).
- **Overlap.** p7_deadline_ladder_maker also quotes KXRT strikes 4c or wider; the subject cap is shared.
- **Lessons repeated.** Prediction Arena: research volume did not help, so keep the search budget at
  4-7 queries and never adjust on trailer buzz.

## Sources (each opened by the author; the reviewer opens them again)
- [/Film, MCU movies after Endgame ranked by Rotten Tomatoes (Sept 8, 2024)](https://slashfilm.com/1657286/mcu-movies-after-endgame-ranked-rotten-tomatoes) —
  12 films: 46, 47, 62, 63, 74, 78, 79, 82, 84, 91, 91, 93. Recounted: 5/12 above 80, 4/12 above 82,
  7/12 above 75, 3/12 above 85.
- [Rotten Tomatoes, Avengers: Doomsday](https://www.rottentomatoes.com/m/avengers_doomsday) — the KXRT-AVE
  settlement source. Opened 2026-12-02 ~03:52Z: "Tomatometer 0 Reviews", release date (theaters)
  Dec 18, 2026, wide.
- [TimeSeek, arXiv 2604.04220](https://arxiv.org/html/2604.04220) — Claude Opus 4.5 BSS (with search):
  +0.167 at Open+1, +0.059 at 25%, -0.829 at Close-1, +0.301 on toss-ups. No entertainment/culture
  category (its five are politics, sports, macro, science/tech, financial markets).
- [Bürgi, Deng & Whelan, Makers and Takers, UCD WP2025/19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf) —
  Entertainment price coefficient 0.020 (SE 0.012), not individually significant; takers -31.46% and
  makers -11.99% post-fee on average.
- [Gulf News, Avengers: Doomsday early reactions (updated Apr 13, 2026)](https://gulfnews.com/entertainment/avengers-doomsday-early-reactions-call-it-marvels-best-film-yet-1.500505110) —
  second-hand reports from a private pre-reshoot test screening (Feige and studio staff attending);
  "some even called it the best Marvel movie yet". No embargo date.
- [Inside the Magic, Doomsday release date (Sept 25, 2026; updated Nov 20, 2026)](https://insidethemagic.net/?p=848452) —
  US Dec 18, 2026 per Disney; UK/Ireland Dec 16 per a cinema calendar, conflicting with Disney's UK page.
- [Kalshi fee schedule (effective July 7, 2026)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?) — opened
  2026-12-02: taker "round up(M x 0.07 x C x P x (1-P))", maker "round up(M x 0.0175 x C x P x (1-P))",
  default M = 1 for taker and 0 for maker unless the market specifies otherwise. Note: the PDF says the
  round-up is "such that the fee + positionCost is rounded to a centicent", while engine/fees.py rounds
  the fee up to the whole cent. The fee figures above follow the engine (a floor on paper P&L); flagged
  for Engineering.
- Kalshi MCP public read, `get_event_odds` KXRT-AVE, 2026-12-02 03:50Z: 15 strikes 45-95, close = exp =
  2026-12-21 15:00Z, settlement source rottentomatoes.com/m/avengers_doomsday. Quotes: 70 0.76/0.77,
  72 0.74/0.77, 75 0.67/0.68, 77 0.57/0.61, 80 0.46/0.48, 82 0.39/0.41, 85 0.29/0.31, 87 0.17/0.20,
  90 0.15/0.16, 95 0.04/0.05. Strikes 72/77/82/87 settle "on Dec 21, 2026"; the others "the Monday after
  wide release".

## Review (source check, 2026-12-02)
- verdict: VERIFIED WITH CORRECTIONS
- https://slashfilm.com/1657286/mcu-movies-after-endgame-ranked-rotten-tomatoes — opened; Sept 8, 2024; 12 films 46, 47, 62, 63, 74, 78, 79, 82, 84, 91, 91, 93. Recount: 5/12 above 80, 4/12 above 82, 7/12 above 75, 3/12 above 85. Found.
- https://www.rottentomatoes.com/m/avengers_doomsday — opened 2026-12-02 ~04:20Z; "Tomatometer 0 Reviews", theaters Dec 18, 2026, wide, no embargo date. Found.
- https://arxiv.org/html/2604.04220 — opened; Claude Opus 4.5 BSS +0.167 (Open+1), +0.059 (25%), -0.829 (Close-1), +0.301 (toss-ups); five categories (politics, sports, macro, science/tech, financial markets), no entertainment. Found. Not checked: the claim that these are Claude's ONLY positive cells (the four values exist; the full table was not swept).
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened; Table 8 Entertainment 0.020 (0.012), no stars; takers -31.46%, makers -11.99%. Found.
- https://gulfnews.com/entertainment/avengers-doomsday-early-reactions-call-it-marvels-best-film-yet-1.500505110 — opened; "Last updated: April 13, 2026" (no original date shown); private pre-reshoot test screening, Feige and studio staff, scooper quote "some even called it the best Marvel movie yet"; no embargo date. Found.
- https://insidethemagic.net/?p=848452 — opened; published Sept 25, 2026, updated Nov 20, 2026; US Dec 18 per Disney, UK/Ireland Dec 16 per Digital Cinema Media, Disney's UK page still Dec 18. Found.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; effective July 7, 2026; taker round up(M x 0.07 x C x P x (1-P)), maker round up(M x 0.0175 x ...), M defaults 1 (taker) and 0 (maker); "rounded to a centicent" wording present; KXRT not in any non-standard table. Found. engine/fees.py:28 does round the fee up to the whole cent, as flagged.
- Kalshi KXRT-AVE (public get_event_odds, 2026-12-02 04:21Z) — 15 strikes 45-95, close = exp = 2026-12-21 15:00Z, source rottentomatoes.com/m/avengers_doomsday; -90 lifetime volume 481,430, OI 205,252; -90 ask 20.8k. Quotes match except drift: 72 now 0.74/0.76 (filed 0.74/0.77), 77 0.57/0.60 (0.57/0.61), -80 ask size 42.0k (46k). Events -VIO and -WER seen in the fund's 23:08Z snapshot; -ZER, -DUNE, -ANG not re-checked.
- Engine claims — checked in code: engine/forecast_trader.py min_edge 0.05 / max(conf, 0.3) (:31, :92), 5% of equity per market (:33), expired forecasts held (:65-66), exit only on a fresh forecast with side prob - bid < -0.01 (:67-70), conf < 0.3 opens nothing (:84-85). KXRT is in P7's series_by_pod (config/fund.json:157); KXRT fee type "quadratic" on GET /series. Found.
- Correction 1 (count): GET /series lists 180 KXRT* series, i.e. about 179 per-film series besides KXRT, not "~100". The rule (match KXRT exactly) stands.
- Correction 2 (rules trap): the split is real (72/77/82/87 rules_primary say "on Dec 21, 2026"; the other 11 say "the Monday after wide release"), but every strike's rules_secondary says "determined the Monday after wide release", and Dec 21, 2026 is the Monday after both Dec 16 (UK) and Dec 18 (US). The UK/US conflict therefore does NOT split the groups; only a US wide release moved outside Dec 14-20 would.
- Correction 3 (arithmetic, immaterial): the NO-side fee at 0.54 is ceil(0.07 x 100 x 0.54 x 0.46) = ceil(1.7388) = $1.74, so the NO hurdle is p <= 0.3426, not 0.3425. Other fee figures (1.75c, 1.50c, 1.45c) and the YES hurdle 0.5975 are correct.
