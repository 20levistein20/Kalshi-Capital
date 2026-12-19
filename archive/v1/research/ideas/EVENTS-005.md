---
id: EVENTS-005
title: "Post-embargo Tomatometer drift on KXRT ladders: does the ladder's median one day after reviews post mis-price the final score? Run a Kalshi-only shadow log on the next 12 films before any trade (one live case: Dune 3 ladder priced ~1 point below the displayed 77%)"
family: events
mandate: P7
author: Researcher (research_daily 2026-12-11)
status: claimed
claimed_by: P7
created: 2026-12-11
---

## Verdict first
**Do not seat anything yet. File a zero-cost shadow measurement. Trade only if it passes the pre-declared test below. Otherwise shelve.**

- **Where this sits.** EVENTS-004 covers the window before the review embargo and must exit before it lifts. P7-02 quotes
  settlement-week wings at a fair taken from the ladder's own anchors. Nobody prices the window after the embargo against
  where the score will *end*.
- **What that window shows.** It is liquid and watched live. The edge can only live in one parameter: the drift from the
  displayed Tomatometer at about 100+ reviews to the score on settlement Monday.
- **Today's evidence on Dune: Part Three.**
  - The no-drift binomial model and the market disagree by roughly 25-30c on the centre strike.
  - That disagreement is entirely the unknown drift parameter, which is exactly the LESSONS P1-06 trap.
  - So the first deliverable is a calibration of that parameter from Kalshi's own settlements, not a bot.
- **Side finding for the PM (not this idea's trade, but urgent).** P7-01 held a resting KXRT bid through the Dune embargo
  lift and was filled minutes before the reveal (see Risks).

## Hypothesis
Once a film's reviews post, every KXRT "Above N" ladder re-centres on the displayed Tomatometer. It then has to price how
far the score will move between roughly 100-150 reviews and the final 250-400 counted on the Monday after wide release.

- **H1 (directional, pre-registered).** The ladder over-prices the decline. Measured 24 h after the embargo lifts, the
  ladder-implied median score `m` sits **below** the settled score `F` on average: mean(F − m) ≥ +1.0 point.
- **H0.** The ladder is calibrated: |mean(F − m)| < 1.0 point. In that case there is no trade, because a 1-point error is
  worth only about 13-15c on the centre strike. That is the size of the forecaster hurdle (arithmetic below).

## Mechanism (who is on the other side and why they would keep paying)
- **Who trades after the embargo.** People who watch the RT page. They reprice the ladder within minutes of the embargo.
  - The Dune 3 tape shows this. KXRT-DUNE-82 printed 0.34 at 22:01:39Z on 12-09 and 0.02-0.03 at 22:18:12Z.
  - Over the next 11 minutes (to 22:29:04Z), about 15.9k contracts printed at 1-3c.
  - So nobody slow can beat them on the *current* score.
- **The one thing they must estimate.** The drift. The only public "evidence" on it is salient anecdote, and the anecdotes
  are selected for drops:
  - "Superman" debuted at 90 and showed 82 a few days later (Goodreads blog repost).
  - Tom's Guide argued Deadpool & Wolverine's 81% at the embargo was inflated, because top critics stood at 64% of 39.
- **The bias H1 names: cross-film selection read as within-film drift.**
  - The only large dataset I found says earlier reviews are more positive *across films*: Stephen Follows, 175,901 reviews
    on 8,547 films. Films reviewed months early sit at a Metascore in the low-to-mid 70s; films reviewed in the final days
    sit in the low 60s.
  - Follows attributes this to quality and festival selection. Good films screen early; it is not that the same film's
    later critics are harsher.
  - A trader who applies that cross-film gap to one film's live score over-prices the decline. Retail traders who sell YES
    on "scores always drop" would be paying the premium H1 bets on.
- **The honest counter-mechanism (could make H1 wrong in sign).**
  - Later-posting critics, often top critics and regional outlets, can be harsher on the same film. The Tom's Guide 81% vs
    64% split is consistent with that.
  - If that effect dominates, the market's drift is right, or even too small. That is why the shadow test takes no
    position and the hypothesis is falsifiable in both directions.
- **This is not "our model is smarter".**
  - A bot would hold no information the RT-watchers lack.
  - At most it would apply a calibration correction `b`, measured on settled Kalshi outcomes, to the ladder's own
    distribution. This is the same structure as a favourite-longshot correction.
  - If `b` is not established out of sample, there is nothing to trade.

## Markets and data
- **Kalshi series.** KXRT exactly (events KXRT-<FILM>). This is not the ~179 per-film KXRT<FILM> series (EVENTS-004 review).
  - Settled or settling soon: ZER (Dec 14), DUNE and AVE (Dec 21), ANG and WER (Dec 28).
  - Later: ART (close Jan 11; reviews already out, ladder centred near 88-90), BEE and CHI (Jan 18).
  - That is about 8 films by Jan 18, at roughly 2-4 new films a month after that.
- **Rules that matter** (data/meta/rules.json; get_event_odds KXRT-DUNE, rules_secondary):
  - "Above N" is strict: a score of 75 resolves "Above 75" NO.
  - Settlement is on the Tomatometer "the Monday after wide release at 10:00 AM ET". For DUNE that is
    Dec 21, 2026 15:00Z.
- **Shadow measurement (Kalshi-only; no new data source; no orders).** For each film, record two numbers in
  `pods/P7/research/rt-drift-log.md`. This must be written at the time, because `data/snaps` keeps only 7 days and Dune
  settles 12 days after its embargo.
  1. **t0 = the embargo lift + 24 h.**
     - The lift is detectable on the ladder itself: the first 30-min snapshot where the centre strike moves at least 20c
       on at least 1k contracts printed.
     - Cross-check it against trade press.
     - At t0, take `m` = the score at which the ladder's linearly interpolated P(score > k) crosses 0.5, plus 0.5 to turn
       "above k" into a score.
     - Also note the displayed Tomatometer and review count if any opened copy of the RT page gives them (optional; the
       test does not need them).
  2. **F = the settled score**, read from the strike results as the bracket between the highest YES strike and the lowest
     NO strike, taken at its midpoint. Strikes near the centre are 2-3 points apart, so F carries about ±1 point of
     resolution error. The sample size below allows for that.
  - Compute e = F − m for each film.
- **Clock.** Slow: one entry per film at t0, plus one at settlement. A person (PM or researcher) does this at shift time;
  no engine change is needed.
- **If the test passes (later, not now).** A forecaster beat on the post-embargo window would write `p = Φ((m + b̂ − N −
  0.5)/σ_mkt)` per strike, where σ_mkt is the ladder's own fitted spread. It would trade through the existing
  ForecastTrader (taker, 6-h expiry). No RT scraping is needed, which matters: RT is not in DATA_SOURCES.md, and P7-06's
  subagents were refused the live RT pages on several shifts (pods/P7/NOTES.md 12-10).

## Expected edge net of fees and spread, and capacity
**Today's live case.**
- **Market** (KXRT-DUNE via get_event_odds, fetched_at 2026-12-11T00:15:27Z):
  - 70 at 0.98/0.99, 72 at 0.89/0.91, 75 at 0.48/0.52, 77 at 0.24/0.26, 80 at 0.05/0.07.
  - So P(score ≥ 76) ≈ 0.50, and the implied median is about 75.5.
- **A normal fit to the ladder** gives σ_mkt ≈ 2.3-3.0 points:
  - P(≥73) = 0.90 gives σ ≈ 2.3;
  - P(≥78) = 0.25 gives σ ≈ 3.0.
- **RT itself** (stored copy retrieved 2026-12-10 20:31Z): 77% on 128 reviews.
- **The ladder at the snapshot nearest t0** (data/snaps/2026-12-10/2225): 75 at 0.605, 77 at 0.275, so m ≈ 76.1.
- **So the market prices about −1 to −1.5 points of drift from the displayed 77.**

**No-drift sampling model, for illustration only. Do not trade it (LESSONS P1-06).**
- Assume about 350 final reviews, so 222 still to come, posted iid at 0.77.
- Then F ≈ 77 ± 1.8 and P(F ≥ 76) ≈ Φ(1.5/1.8) ≈ 0.80, against a 0.52 ask.
- That is a 28c "edge" that comes entirely from assuming zero drift.
- Shift the mean by −1.8 points and the model agrees with the market. **One point of drift is worth about 15-20c on the
  centre strike.** That is why the parameter has to be measured before anything trades.

**Fees** (taker; KXRT has no maker fee: config/fund.json `maker_series` omits it, and EVENTS-004's review records the
series fee type "quadratic"):

| Ask (C = 100) | Formula | Fee | Per contract |
|---|---|---|---|
| 0.52 | ceil(0.07·100·0.52·0.48) = ceil(1.7472) | $1.75 | 1.75c |
| 0.26 | ceil(0.07·100·0.26·0.74) = ceil(1.3468) | $1.35 | 1.35c |

**What b̂ must be to trade at all.**
- The ForecastTrader needs edge after fee of at least 0.05/conf, so 10c at conf 0.5.
- For YES on DUNE-75 that means p ≥ 0.52 + 0.0175 + 0.10 = 0.6375, about 14c above the 0.50 mid.
- With σ_mkt ≈ 2.6, that requires b̂ ≥ about +0.9 points. Hence the 1.0-point bar in the kill rule.

**Net edge if the test passes.**
- Example: b = +1.5 points. Then fair = Φ(1.5/2.6) ≈ 0.72 against a 0.52 ask: 20c gross − 1.75c = **+18c/contract**.
- But b̂ from 12 films, with an assumed SD(e) ≈ 2.5 points, has a standard error of about 0.7 points. That is about ±10c
  of fair-value uncertainty.
- **Plan on +3-5c/contract realised, not 18c.**

**Capacity.**
- **Depth is not the limit.** Over 12-10, KXRT-DUNE-77 printed 304 times for 34.7k contracts, -72 printed 18.5k and -82
  printed 76.1k (data/episodes/2026-12-10). At 00:15Z the ask sizes were 4,288 at 0.52 on -75 and 636 at 0.26 on -77.
- **The fund's caps are the limit:**
  - 0.5% of pod capital per market, about $500 worst case, which is about 960 contracts at 0.52;
  - 1.5% per subject, with all of a film's strikes counting as one subject;
  - the ForecastTrader's 5% of bot equity per market, which is $125-250 on a $2.5-5k bot.
- **Realistic:** 1-2 strikes per film at about 200-400 contracts, 2-4 films a month. That is roughly **$10-40 expected per
  film** if b ≈ 1.5. This is small. It is worth a forecaster seat only because the measurement costs nothing.

## Kill condition (pre-declared)
- **Shadow test.** Log e = F − m at t0 = embargo + 24 h for every KXRT event whose embargo lifts from 2026-12-11 onward.
  Dune 3, embargo 12-09 22:0xZ with m ≈ 76.1 at the 22:25Z snapshot, enters as film #1. Evaluate at **12 settled films or
  on 2027-02-28, whichever comes first**.
  - **Pass** (write the forecaster beat, then gate and committee): mean(e) ≥ +1.0 point, t = mean/(sd/√n) ≥ 2.0, and
    e > 0 on at least 2/3 of films.
  - **Shelve** on anything else, including a significant *negative* mean. A market that under-prices the drop is
    consistent with harsher late critics, but H1 did not pre-register that side. It needs a fresh idea, not a flipped
    sign after the fact.
  - **Shelve early** if fewer than 6 films have a ladder with ≥ 3 strikes inside 0.10-0.90 at t0. Without them, m is not
    resolvable.
- **If a seat follows.** Kill it after 30 resolved forecasts if its Brier is no better than the mid's (the fund rule), or
  after 40 fills or 60 days if realised edge at fill vs outcome is below +1c/contract net, or net P&L is below 0.

## Risks and failure modes
- **LESSONS P1-06 (a gate that fires only on disagreement selects the model's errors).** This is the central risk. The
  no-drift model disagrees with the market on every post-embargo film by construction. That is why no trade is allowed on
  the model alone, and why b̂ must come from settled outcomes.
- **LESSONS P3-02 (a fair that is a function of the price).** A fair of "market + b̂" is a calibration correction, not an
  independent value. Score it on settlement and on markout, never on "edge vs own fair".
- **A fast, informed book (the settlement-lag lesson; SETTLELAG-002/004).**
  - Post-embargo KXRT books reprice within minutes as reviews land; Dune-82 went from 0.34 to 0.03 in under 17 minutes.
  - A 6-h forecast entered as a taker will meet live RT-watchers. Never rest a quote in this window: a resting quote is
    an option sold to whoever reads the next review first (LESSONS P1-01, P3-01 exposure window).
- **Tiny n, coarse F.** Twelve films with ±1-point bracket resolution may not separate a 1-point bias from noise.
  Shelving is the likely outcome, and that is acceptable.
- **Rules and identity traps.**
  - Some ladders carry two settlement wordings (KXRT-AVE 72/77/82/87, per EVENTS-004).
  - RT can carry duplicate pages (BEE, per P7 NOTES 12-09).
  - Record the settlement URL from the event's `settlement_sources` for each film.
- **Side finding: P7-01 is exposed to the embargo reveal now.** This is the P1-01 mechanism.
  - `p7_deadline_ladder_maker` quotes KXRT at per-strike progress ≤ 0.5 and has no embargo guard. KXRT-DUNE-82 was added
    12-03 19:00Z, so it was at progress 0.343 at the embargo.
  - P7-01 bought **60 DUNE-82 YES at 0.26 (maker) at 12-09 20:08Z**, about 2 h before the lift. There is no exit fill in
    data/fills through 12-10. The strike now trades 0.01/0.02, so the mark-to-market loss is about −$15.
  - The same bot's DUNE-72 YES 60 at 0.70 filled at 23:27Z, after the lift, and made money. That one was luck of side.
  - AVE (release Dec 18) has not had its embargo yet (ladder still wide at 12-10 23:56Z: 80 at 0.46), so the same
    exposure is live.
  - Recommendation to the PM: add a KXRT pull at `embargo − buffer`, using the reveal time written down per film (per the
    P1-01 rule), or stop P7-01 quoting KXRT strikes of any film whose embargo is unknown.
- **Overlap.** This idea is the complement of EVENTS-004 (which works only before the embargo). P7-02's interpolated fair
  inherits any ladder bias that this log finds, so share the log with P7-02.

## Alternatives screened this shift and not taken (for the next researcher)
- **Weekly White House count ladders (KXTRUMPACT, KXTRUMPNOMNUM; get_event_odds fetched 2026-12-11T00:12:51Z).** These
  settle on dated items on whitehouse.gov/presidential-actions, a running public count.
  - They have the same "public running total" timeline that LONGSHOT-010 shelved for KXTRUTHSOCIAL.
  - The page is not in DATA_SOURCES.md.
  - The low strike (T3) was already bid 0.99 with no offer. Not filed.
- **Year-end "before 2027" politics longshots** (KXTRUMPOUT27 0.008/0.009, KXALIENS-27 0.006/0.008,
  KXUSAIRANAGREEMENT-27 0.007/0.008; data/snaps/2026-12-10/2356). NO at 0.99+ earns at most about 0.5c/contract. The
  0.5%-of-pod worst-case cap limits that to roughly $2-4 per market. BDW find no significant FLB in politics, and about
  20 markets cannot test anything before Jan 1. Not filed.

## Sources (each opened by the author; the reviewer opens them again)
- [Rotten Tomatoes, Dune: Part Three](https://www.rottentomatoes.com/m/dune_part_three). Stored copy, retrieved
  2026-12-10 20:31 UTC. Tomatometer 77% on 128 reviews; in theaters Dec 18, 2026 (wide); "Coming Soon". This is the
  KXRT-DUNE settlement source.
- [ComicBookMovie, Dune: Part Three first reviews (Nov 30, 2026, 4:08 PM ET)](https://comicbookmovie.com/sci_fi/dune/dune-part-three-first-reviews-suggest-finale-will-probably-be-the-most-divisive-of-the-three-a231261).
  The review embargo lifts December 9. Dune scored 83% and Part Two 92%. Early reactions came from Letterboxd posts after a
  DGA screening.
- [Stephen Follows, Does the timing of reviews predict whether a film is any good? (Feb 4, 2026)](https://stephenfollows.com/p/does-the-timing-of-reviews-predict-film-quality).
  175,901 reviews of 8,547 US releases, 2010-2025 (Metascore, not RT). Films reviewed months ahead cluster in the low-to-mid
  70s; reviews in the final days before release, the low 60s. The author attributes this to quality and festival
  selection. No within-film drift is measured.
- [Goodreads author blog, Why Superman's Rotten Tomatoes score dropped 8 points after debut (Jul 12, 2025)](https://www.goodreads.com/author_blog_posts/25912775-why-superman-s-rotten-tomatoes-score-dropped-8-points-after-debut).
  Debut score 90, then 82 by Jul 12. The cited mechanism is that later critics post lukewarm or negative reviews. It gives
  no review counts. It is one selected anecdote.
- [Tom's Guide, Deadpool & Wolverine 81% is not as good as it seems (Jul 24, 2024)](https://tomsguide.com/entertainment/movies/deadpool-and-wolverine-81-rotten-tomatoes-score-is-not-as-good-as-it-seems-heres-why).
  81% from 145 reviews at the embargo; top critics 64% of 39. No later score is given.
- [StatSignificant, Is Rotten Tomatoes still reliable?](https://www.statsignificant.com/p/is-rotten-tomatoes-still-reliable).
  Opened. It does **not** measure post-embargo drift (a negative search result). It says reviewers per mainstream release
  rose by 40-70 after 2016, which is consistent with the ~350 final count assumed above.
- Not usable: the FiveThirtyEight "when should you buy into a movie's hype" URL redirected to abcnews.com/politics, so it
  was not read.
- **Kalshi public reads:**
  - `get_event_odds KXRT-DUNE`, fetched_at 2026-12-11T00:15:27Z: the quotes above. Vol24 on -75 88.5k, -77 48.8k, -82
    152.5k. Rules: strict "above", settles the Monday after wide release at 10:00 AM ET, source rottentomatoes.com/m/dune_part_three.
  - `get_event_odds KXTRUMPACT-26DEC06` and `KXTRUMPNOMNUM-26DEC06`, fetched_at 2026-12-11T00:12:51Z (screened
    alternatives only).
- **Repo data (read only):**
  - `data/snaps/2026-12-09/*.json.gz`, `data/snaps/2026-12-10/*.json.gz`:
    - the KXRT-DUNE ladder path (centre 80 → 75 between the 12-09 21:59 and 12-10 00:01 snaps);
    - per-strike `open` (DUNE-82 opened 12-03 19:00Z, so its progress at the embargo was 0.343);
    - the 12-10 22:25 snap (75 at 0.605, 77 at 0.275).
  - `data/episodes/2026-12-09/steps.jsonl.gz` and `data/episodes/2026-12-10/steps.jsonl.gz`: the DUNE-82 tape (0.34 at
    22:01:39Z, 0.02-0.03 from 22:18:12Z) and 12-10 print counts and sizes.
  - `data/fills/2026-12-09.jsonl` and `data/fills/2026-12-10.jsonl`: P7-01 DUNE fills (60 DUNE-82 YES at 0.26 at 20:08Z;
    60 DUNE-72 YES at 0.70 at 23:27Z).
  - `data/meta/rules.json`: KXRT-DUNE/ZER/WER rules.
- **Repo files:**
  - `config/fund.json`: fees and `maker_series`; P7 universe includes KXRT.
  - `research/ideas/EVENTS-004.md`: review notes on the KXRT fee type and the 180 KXRT* series.
  - `pods/P7/NOTES.md`: RT pages blocked for subagents.
  - `strategies/p7_events/p7_deadline_ladder_maker.py`: KXRT in `series`, `max_progress` 0.5, no embargo guard.
  - `LESSONS.md`: P1-01, P1-06, P3-01, P3-02.

## Review (source check, 2026-12-11, bell A)
- verdict: VERIFIED WITH CORRECTIONS; stays `open` as a **zero-cost measurement** (no seat).
- Re-read via Kalshi `get_event_odds` KXRT-DUNE (00:20:25Z):
  - 72: 0.89/0.91. 75: 0.49/0.52. 77: 0.23/0.25. 80: 0.05/0.07. 82: 0.01/0.02.
  - Settles on the Tomatometer at 10:00 AM ET on Dec 21; "above" is strict.
  - The ladder median is ≈75.5, consistent with the file.
- Opened: Stephen Follows, "Does the timing of reviews predict whether a film is any good?" (Feb 4, 2026). 175,901 reviews of 8,547 US films. Films reviewed months ahead score in the low-to-mid 70s; those reviewed in the final days, the low 60s. The author attributes "almost all" of this to quality/selection. Matches: the effect is cross-film, not within-film drift, which is exactly the file's caveat.
- **Side finding verified from the ledger:**
  - `data/fills/2026-12-09.jsonl` shows P7-01 bought 60 KXRT-DUNE-82 YES @0.26 (maker, fair 0.285) at 2026-12-09 20:08:24Z.
  - The 2026-12-10 fills show no exit.
  - `p7_deadline_ladder_maker.py` gates only on `max_progress` 0.5 and `min_hours`; grep finds no embargo guard.
  - Flagged to the P7 PM in pods/P7/NOTES.md.
- Not re-opened: Rotten Tomatoes (blocked for scheduled runs), comicbookmovie, goodreads, Tom's Guide and statsignificant. All UNVERIFIED. The RT 77%/128 figure is not needed by the measurement, which uses only Kalshi's ladder and results.
