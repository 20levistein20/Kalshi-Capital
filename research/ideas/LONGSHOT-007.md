---
id: LONGSHOT-007
title: Widen P1-02's pre-game underdog-NO series list to college basketball and football only; NHL, MLB, soccer, tennis, MMA/boxing stay out
family: longshot
mandate: P1
author: P1 researcher
status: claimed
claimed_by: P1
created: 2026-12-09
---

## Hypothesis
P1-02 (LONGSHOT-005, `strategies/p1_tail/p1_dog_ml_no.py`) rests post-only NO on the 6-25c underdog leg
of KXNBAGAME/KXNFLGAME from 26 h until 45 min before the scheduled start. The same lottery-ticket
overpricing of big moneyline underdogs is documented for **NCAA men's basketball and NCAA football**: those
two sports are 72% of the games in the paper LONGSHOT-005 rests on, and their low-probability premium is
larger there than in the NBA. Kalshi lists those games nearly every day (bowl season for football), and the
contracts share the 2-way, 45-h close-after-exp, close-minus-48-h-is-tip-off structure that P1-02's timing code
already handles. Adding KXNCAAMBGAME, KXNCAAWBGAME and KXNCAAFGAME to the series list (one parameter) should
fix the bot's supply problem without changing its logic. Every other game-winner series checked fails at
least one hard test: no favourite-longshot bias (or a reversed one), no supply in the band, a three-way
book, or a reveal time the bot cannot know. **Honest caveat:** no source measures this premium on Kalshi
for any single sport, and one Kalshi study finds pooled NBA/MLB/NHL moneylines roughly calibrated hours
before the close. The z-test kill rule is the real test.

## Mechanism (why the edge exists and who is on the other side)
- Counterparty: the same fans and parlay builders who lift the underdog's YES ask before a game. College
  slates are large, and many games involve small schools, so the lottery buyer is less likely to face a
  market maker pricing from a sharp line.
- Moskowitz & Vasudevan (NBER conference paper, 36,609 games 2005-May 2013: **21,982 NCAA basketball,
  4,392 NCAA football**, 8,392 NBA, 1,843 NFL): moneyline underdogs −8.5% on average, favourites −1.5%;
  biggest-underdog decile −22.60%, biggest-favourite decile −0.51%. Spread contracts show no significant
  pattern. Per sport (their Table 2, moneyline coefficient without controls): NCAAB −0.22, NCAAF −0.26,
  NBA −0.19, NFL −0.18. Implied-volatility premium on 5-15% win-probability contracts (Table 1A): NCAAB 9.2%,
  NCAAF 13.8%, NBA 0.0%, NFL 4.0%. On this evidence the college longshot premium is at least as large as
  the NBA's. Their returns include the ~10% sportsbook vig. Their sample is men's basketball only: **the
  women's series (KXNCAAWBGAME) is an extrapolation with no direct evidence.**
- Kalshi-wide: Bürgi, Deng & Whelan (2021-Apr 2025) find makers −11.99% vs takers −31.46% on average, and
  ≤10c contracts lose over 60%. They report no sports row; sports trading only began in January 2025, and they
  say results are not sensitive to excluding it. The bias weakened in 2025 (coefficient 0.021, SE 0.011,
  p<0.1, vs 0.048 in 2024). Becker (secondary, KuCoin republication): sports are 72% of Kalshi volume, the
  sports maker-taker gap is 2.23pp, contracts under 20c underperform their odds, and 5c contracts win 4.18%.
- Counter-evidence (Kalshi, by sport): Moshrefi (arXiv 2607.14430) uses 23 M Kalshi moneyline trades on NBA,
  MLB and NHL, March-May 2026. Calibration "sits near its perfect-calibration reference values" from hours
  before the close to about 30 min before. Pre-game trades are pooled into the ≥240-min bucket and not
  reported separately. The introduction says the opposite: contracts traded well before tip-off "are the
  most miscalibrated". The paper is internally inconsistent, gives no number for the pre-game bucket and
  does not cover college. Read it as "the premium on Kalshi may be near zero". That is why the plan below
  uses a planning premium of m = 0.10, well under the sportsbook figures.
- Not a forecast. The informed period (lineups, opt-outs, in-play) is left to others: quotes come off 45 min
  before tip-off, and a 2c rise in YES freezes the game. These are P1-02's existing rules, unchanged.

## Markets and data
- **Proposed series (exact) for a P1-02 mutant**, with game length used by `start_of`:
  `{"KXNBAGAME": 3.0, "KXNFLGAME": 4.0, "KXNCAAMBGAME": 3.0, "KXNCAAWBGAME": 3.0, "KXNCAAFGAME": 4.0}`.
  This is a one-parameter change (PARAMS `series`); no code change.
- **Reveal time (P1-01 rule).** All three college series have rules text that names the game "originally
  scheduled for <date>", with a 48-h postponement window. Close = scheduled start + 48 h. In snap
  2026-12-09/0814, close − exp = 45.0 h on every market: KXNCAAMBGAME 168/168, KXNCAAWBGAME 140/140,
  KXNCAAFGAME 91/91 (and 56/56 NBA, 62/62 NFL, 62/62 NHL). `start_of` therefore returns close − 48 h = exp − 3 h
  for basketball, and exp − 4 h (1 h earlier, so conservative) for football. Checked on one game against an
  outside schedule: KXNCAAMBGAME-26DEC09CBUUTAH close 2026-12-12T02:00Z → start 2026-12-10T02:00Z = 9:00 PM
  EST, which matches the listed tip-off. Second check: KXNCAAWBGAME-26DEC09IUINBALL exp 19:00Z and close
  12-11 16:00Z give an 11:00 ET tip; this one was not checked against an outside schedule. Before seating,
  the gate run must print, per added series, the computed start next to close − 48 h for every live market.
  Per LESSONS P8-06, it must also show that each new series adds at least one quotable live market.
- **Per-series evidence** (fund snapshot = data/snaps, 24 snaps 2026-12-02 00:09 to 2026-12-09 08:14 UTC, read
  only; "band" counts 2-leg events in the newest snap with underdog YES ask in 6-25c; "in window" =
  observed 0.75-26 h before start across all snaps; queue = YES-ask size, i.e. the NO-bid queue the bot
  joins; fee = market `fee[2]` after the engine's config override):

| series | events listed (engine scan) | dog in 6-25c (newest snap) | in-window dog: vol24 / queue (median) | maker fee | FLB evidence | verdict |
|---|---|---|---|---|---|---|
| KXNBAGAME (parent) | 31 for game dates Dec 8-14 | 6/27 (12-24c) | 12,922 / 27,362 (n=6) | 1 | M&V: yes | keep |
| KXNFLGAME (parent) | 12-13 per Sunday slate (Dec 13: 13, Dec 20: 12) | 6/31 (8-22c) | none in window | 1 | M&V: yes | keep |
| KXNCAAMBGAME | 146 for game dates Dec 8-12 (40-42 on busy days) | 16/60 (6-23c); 11 more below 6c | 420 / 5,308 (n=37) | 1 (API; not in config list) | M&V NCAAB: yes, strongest | **add** |
| KXNCAAWBGAME | 98 for game dates Dec 8-12 | 11/45 (7-25c); 7 below 6c | 152 / 111 (n=33) | 0 | none direct (extrapolated) | **add, flagged** |
| KXNCAAFGAME | 46 games Dec 11-Jan 2 (bowls, ~15/week) | 7/45 (11-25c) | none in window yet | 1 | M&V NCAAF: yes | **add** |
| KXNHLGAME | 50 for game dates Dec 8-14 | **1/25** (dogs 24-50c) | 0 of 12 in band | 1 | Woodland: favourites over-bet (reverse), faded after 3 of 10 later seasons | **exclude** |
| KXMLBGAME | none listed (off season) | - | - | 1 (config) | Woodland 1994: reverse FLB | **exclude** |
| KXUCLGAME / KXEPLGAME / KXLALIGAGAME | 16 / 12 / 9 events seen | 6/9 UCL (15-25c) | UCL 7,674 / 74,289; EPL 5,433 / 99,226 | 1 | Hegarty & Whelan soccer γ 0.075 (bookmakers) | **exclude**: 3-way |
| KXITFMATCH / KXATPCHALLENGERMATCH / KXATPMATCH | 50 / 18 / 3 events seen | ITF 6/25, Chall. 5/13 | ITF 2,000 / 493; Chall. 3,025 / 754 | 0 / 0 / 1 | McHale & Forrest: strong; H&W tennis γ 0.066 | **exclude**: reveal time |
| KXUFCFIGHT / KXBOXING | 22 / 4 events seen | UFC dogs 25-45c (LONGSHOT-005); boxing 1 (13c) | boxing 11,011 / 3,705 | 0 / 0 | none found for MMA | **exclude** |
| KXCS2GAME (esports) | 18 events seen | 5 in window | 4,598 / 762 | 0 | none found | exclude |

- **Why the exclusions:**
  - **NHL**: there is no supply. Hockey moneylines are compressed, and only 1 of 25 listed games had an
    underdog under 25c. The evidence also points the other way: Woodland & Woodland (2001, NHL 1990-96) find
    favourites over-bet, and their 2011 follow-up finds the reverse bias held for 3 of 10 later seasons and
    then disappeared.
  - **MLB**: off season until spring, and Woodland & Woodland (1994) find the bias reversed in baseball.
    Revisit in March only with new evidence.
  - **Soccer**: three-way books break P1-02's binary logic, and the code would mis-handle them. P1-02 skips
    events with more than 2 legs, but the engine scan often carries partial events. A 2-of-3 event with
    favourite 0.80 + draw 0.19 passes the 0.98-1.08 sum check, and the bot would then rest NO on the **draw**
    as if it were the underdog. A 1-leg event (13/108 NCAAMB and 19/85 NCAAWB in-window events had one leg)
    skips the sum check entirely, which is safe only where the sport has no tie leg. Soccer also has NO-bid
    queues 7-9× the daily volume (UCL/EPL), so it would not fill under the engine's queue model, and its
    maker fee is charged.
  - **Tennis**: the evidence is good, but the bot cannot know when the match starts. Matches run on an
    order of play ("followed by"), the rules give no scheduled start, and close = exp + 165 h, so the close −
    48 h rule does not apply. Under LESSONS P1-01, a bot that cannot find the reveal time must not quote the
    series. Also, a walkover resolves both legs to $0.50 (rules text, KXITFMATCH): a NO bought at 81-85c
    would lose 31-35c per contract with no game played.
  - **MMA/boxing**: underdogs sit mostly above the band, bout start times on a card are unknown, and
    KXBOXING closes exp + 333 h.
- **Engine scan coverage**: KXNCAAMBGAME, KXNCAAFGAME and KXNHLGAME are in other pods' `universe.series_by_pod`
  lists, and P6's prefix `KXNCAAWB` covers the women's series, so all three college series are already in
  every snapshot. P1's own list holds only NBA/NFL. No config change is needed now, but if P6/P2/P3 drop those
  series the mutant goes blind (see Risks).
- Clock: fast (2 min), unchanged, to pull on time and freeze on a 2c move.

## Expected edge net of fees and spread, and capacity
- Planning premium m = 0.10 (fair YES = 0.9y), haircut 0.4c, min_edge 0.4c, all unchanged from P1-02. Maker
  fee per Kalshi: `ceil(0.0175·C·P·(1−P))` on the NO price P = 1 − y, charged only where `fee[2] = 1`.
  On 30 lots:

| y (YES ask) | NO bid L | gross 0.1y | maker fee (charged series) | net, charged (NCAAMB/NCAAF/NBA/NFL) | net, fee-free (NCAAWB) |
|---|---|---|---|---|---|
| 6c | 94c | 0.60c | ceil(2.96c)=3c → 0.10c | 0.10c (fails) | 0.20c (fails) |
| 8c | 92c | 0.80c | ceil(3.86c)=4c → 0.13c | 0.27c (fails) | 0.40c (passes at the limit) |
| 10c | 90c | 1.00c | ceil(4.73c)=5c → 0.17c | 0.43c | 0.60c |
| 15c | 85c | 1.50c | ceil(6.69c)=7c → 0.23c | 0.87c | 1.10c |
| 20c | 80c | 2.00c | ceil(8.40c)=9c → 0.30c | 1.30c | 1.60c |
| 25c | 75c | 2.50c | ceil(9.84c)=10c → 0.33c | 1.77c | 2.10c |

  The effective band is about 10-25c on charged series and 8-25c on NCAAWB. In the newest snap that leaves
  11 of 60 NCAAMB games and 10 of 45 NCAAWB games. NCAAWB is fee-free on the engine's data; if Kalshi does in
  fact charge it, the paper result overstates it by about 0.2-0.3c per contract. Its edge should be read
  as the charged-series column.
- Taker version: same as LONGSHOT-005 (≈1c fee + 1-2c spread): not viable. Maker only.
- **Capacity: quotes are plentiful, but fills are uncertain.** Basketball runs almost every day through
  December. A game-date count from listings: NCAAMB ~40 events on busy days (146 in 5 days). Christmas week
  is usually light, which is unverified for 2026. Expect ~30-50 college quotes a week in the effective band,
  against ~5-15 for NBA+NFL. Resting quotes count against the idle rule's "nothing open", so the 5-day idle
  death that threatens the parent on NBA/NFL off-days goes away. Fills are the weak point. The engine fills a
  maker only after prints consume the displayed queue ahead (at 50% per print). The median in-window
  NCAAMB underdog had a 5,308-contract queue against 420 contracts of 24h volume (queue/vol ≈ 10;
  KXNCAAMBGAME-26DEC09CBUUTAH-CBU: NO bid 0.89 with 14,530.70 ahead, 24h vol 9,264). Most NCAAMB quotes will
  not fill. NCAAWB queues are small (median 111) but so is the flow (152/day). Plan on a few fills a day,
  not dozens. At the parent's Rookie cap (~30 contracts per game) the expected value is about $0.25-0.40 per
  filled game.
- Sizing and subjects are unchanged: one game = one subject (`G:<code>`), underdog leg only, never added to.

## Kill condition (pre-declared)
1. After ≥200 settled fills over ≥60 games: kill if z = (Σy − ΣYES)/sqrt(Σy(1−y)) < 0, pooled.
2. College subset, checked separately: once ≥100 settled fills on KXNCAAMBGAME/KXNCAAWBGAME/KXNCAAFGAME,
   if their own z < 0 the PM retires the mutant (the parent's NBA/NFL-only list is the fallback).
3. At any time: kill if cumulative net P&L < −3% of the bot's capital.
4. Park (capacity, not evidence) if fewer than 15 games fill in the first 21 days.
5. Seating precondition (not a kill test): the gate run must show each added series contributes ≥1 live
   quotable market, and must print the start-time check above. If either fails, do not seat.

## Risks and failure modes
- **Exposure window (LESSONS P3-01).** A resting bid is exposed from its tick's start to the next tick's tape
  fetch, about 210 s, not the 2-min review. Pre-game, a college underdog's fair value barely moves over
  210 s except on news. The last quote posted just before the 45-min pull stays exposed until about
  41.5 min before tip, still pre-game. The risk is news-driven: a star ruled out, or a **bowl opt-out**
  (NCAAF bowl rosters change through December). The 2c freeze reacts on the next tick, after the news print
  has already filled the bid (the P1-01 mechanism). College availability news is less standardised than the
  NBA injury report (unverified), so expect a larger adverse-selection tail than the parent's.
- **Reveal time (LESSONS P1-01).** Safe only while close − exp = 45 h holds. A series or tournament with a
  different offset falls to exp − game length, which for basketball is still the start if exp = start + 3 h.
  The gate print is the guard. Doubleheader delays (a men's game "following" a women's game) start later
  than scheduled, so quotes come off early, which is safe. A game that starts earlier than scheduled is not
  covered.
- **Calibrated market.** Moshrefi's pooled Kalshi result suggests the pre-game premium may be ~0 on liquid
  leagues. College is less liquid and may be priced off thinner lines in either direction. The z-test
  decides.
- **Fills selected on information.** Thin NCAAWB books fill on whoever trades; a small daily flow means the
  few prints that reach us are more likely informed (LESSONS P1-01: a maker edge smaller than the spread is
  worth anything only held to settlement; P1-02 holds to settlement).
- **Engine coverage dependency.** The college series reach P1 only through other pods' scan lists (P2, P3, P6
  and P6's `KXNCAAWB` prefix). Partial events (1 leg visible) are quoted without the pair-sum check, which is
  safe only because basketball and college football have no tie leg. **Never add a soccer series to this
  list**: the draw-leg failure above.
- **Overlaps (not edited, noted for the PM):** P8-04 (`p8_mx_overround_maker`, `any_series: True`) quotes NO on
  mutually exclusive legs only >30 h before exp; this bot quotes only within 26 h of the start (≤29 h of exp),
  so the queues do not meet, as for the parent. P6-01 (`p6_altline_band_maker`) anchors on KXNCAAWBGAME and
  KXNHLGAME moneylines and quotes maker-free series, so its quotes can sit on the same NCAAWB games: same game
  subject, fund-wide cap 3% AUM, negligible at these sizes. P6-04 (moneyline basket) and P6-03 (coherence)
  are takers on locks only. `p2_cbb_pregame_maker` (NCAAMB/NBA/NHL) is not seated.
- **Lesson "a ladder is one subject"**: one game is one subject, and only the underdog leg is held.
- **DSR trial count**: a mutant adds a trial. The PM deferred W50 evolution because P1-02 had no fills; this
  mutant changes supply, not the thesis, so it fits the W51 rule's purpose but still counts.

## Sources (each opened by the author; the reviewer opens them again)
- [Moskowitz & Vasudevan, NBER conference paper](https://conference.nber.org/conf_papers/f144718.pdf) — 36,609
  games 2005-May 2013: 21,982 NCAAB, 8,392 NBA, 4,392 NCAAF, 1,843 NFL; moneyline underdog −8.5%, favourite −1.5%;
  decile 1 −22.60%, decile 10 −0.51%; spreads no significant pattern; Table 2 moneyline coefficients NCAAB −0.22,
  NCAAF −0.26, NBA −0.19, NFL −0.18; Table 1A IV premium 5-15% contracts 9.2% / 13.8% / 0.0% / 4.0%. No MLB/NHL.
- [Bürgi, Deng & Whelan, Makers and Takers (UCD WP2025/19)](https://www.ucd.ie/economics/t4media/WP2025_19.pdf)
  and [GWU WP 2026-001 version](https://www2.gwu.edu/~forcpgm/2026-001.pdf) — 2021-Apr 2025; makers −11.99% (GWU
  version −9.64%), takers −31.46%; ≤10c lose over 60%; no sports category; sports began Jan 2025, results not
  sensitive to excluding it; 2025 bias coefficient 0.021 (SE 0.011) vs 0.048 in 2024.
- [Becker analysis, KuCoin republication](https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets)
  — secondary; sports 72% of volume; sports maker-taker gap 2.23pp; <20c underperform; 5c win 4.18%.
- [Moshrefi, Prices, Probabilities, and Parlays (arXiv 2607.14430)](https://arxiv.org/abs/2607.14430) (PDF at
  arxiv.org/pdf/2607.14430) — 23 M Kalshi moneyline trades, NBA 13.0 M / MLB 7.1 M / NHL 2.8 M, Mar-May 2026;
  near-perfect calibration from hours before close to ~30 min (pre-game pooled into ≥240 min, no number);
  intro contradicts; distortion in the final 10 min NHL > MLB > NBA; no college, no maker split.
- [Woodland & Woodland 2001, NHL (IDEAS abstract)](https://ideas.repec.org/a/wly/soecon/v67y2001i4p983-995.html)
  — NHL 1990-96: favourites over-bet, simple strategies profitable; abstract only, no numbers.
- [Woodland & Woodland 2011, reverse FLB in the NHL (IDEAS abstract)](https://ideas.repec.org/a/sae/jospec/v12y2011i1p106-117.html)
  — 10 more NHL seasons: reverse bias sustained 3 seasons, disappears in the last 7; baseball kept its bias.
  Abstract only.
- [Woodland & Woodland 1994, baseball (IDEAS abstract)](https://ideas.repec.org/a/bla/jfinan/v49y1994i1p269-79.html)
  — the racetrack favourite-longshot bias appears in reverse in MLB betting; not profitable after commission.
- [Forrest & McHale, Anyone for Tennis (Betting)?](https://www.researchgate.net/profile/IG_Mchale/publication/24080578_Anyone_for_Tennis_Betting/links/550809ff0cf27e990e08caef/Anyone-for-Tennis-Betting.pdf)
  — 8,233 ATP matches 2002-05, Bet365 closing odds: mean return 0.1-0.2 −0.326 (834 bets), 0.2-0.3 −0.257 (1,674),
  0.8-0.9 −0.018; positive longshot bias throughout.
- [Hegarty & Whelan, UCD WP24/03](https://www.ucd.ie/economics/t4media/WP24_03.pdf) — 84,230 soccer matches
  (22 leagues, 2011/12-2021/22) and 55,988 ATP/WTA matches (2011-22), bookmaker average closing odds: FLB γ 0.075
  soccer, 0.066 tennis, both significant at 1%; no exchange data; draws not reported separately.
- [Sportbusy schedule page, Cal Baptist at Utah 2026-12-09](https://www.sportbusy.com/games/ncaam/14464203-california-baptist-lancers-at-utah-utes-2026-12-09/)
  — "Tip-off is scheduled for 9:00 PM EST" (= close − 48 h of the Kalshi market).
- Kalshi public connector, 2026-12-09 ~08:30-08:31 UTC: get_market KXNHLGAME-26DEC11NYICAR-NYI (21/24c, vol24
  443, exp 12-12 03:00Z, close 12-14 00:00Z), KXNCAAMBGAME-26DEC09CBUUTAH-CBU (9/11c, vol24 9,264, exp 12-10
  05:00Z, close 12-12 02:00Z), KXUCLGAME-26DEC09LFCFCP-FCP (14/15c, 3-way with Tie leg, 90-min rule),
  KXITFMATCH-26DEC09KOMMAD-KOM (15/19c, walkover → $0.50, close 12-16 09:00Z); get_market_orderbook on
  the CBU and KOM legs; get_event_odds KXNCAAWBGAME-26DEC09IUINBALL; search_markets "NHL game December
  2026", "Premier League game December 2026", "tennis match December 2026" (capped, not used for counts).
- Fund data (read only): data/snaps/2026-12-02/* and 2026-12-09/* (24 snaps); config/fund.json `fees` and
  `universe`; engine/fetch.py (config maker_series forces `fee[2]=1`); engine/fees.py.
