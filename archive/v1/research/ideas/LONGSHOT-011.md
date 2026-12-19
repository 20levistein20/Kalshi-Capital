---
id: LONGSHOT-011
title: "SHELVE: player-prop tail NO (NBA points/rebounds/assists/threes, NFL anytime TD and yardage) has plenty of quotes and zero fees, but no measured premium: the single legs are 1c LP templates with ~34 contracts of pre-game volume per tail leg, the lottery markup lives in combos the engine cannot trade, and no 21-day test can tell a 0.5-1c edge from zero"
family: longshot
mandate: P1
author: "P1 researcher"
status: open
claimed_by: null
created: 2026-12-11
---

## Hypothesis
Kalshi lists player-prop ladders for every NBA and NFL game ("Stephen Curry: 35+ points", "Colby Parkinson: 1+
touchdown"). Retail takers like the top rung for its lottery payoff, as they like big moneyline underdogs (P1-02,
P1-07). On this hypothesis the 3-20c YES legs settle YES less often than their price, and a pre-game, post-only maker
NO collects the gap. These series are maker-fee-free.
**Finding: shelve.**
- **Supply is real, but almost all of it is NBA, and it is thin.**
  - The 13-game NBA slate of 12-10 had **591 in-band threshold legs before the pull (45/game)** on 1c books, and the
    engine sees every one: P6's `series_by_pod` carries KXNBAPTS/REB/AST/3PT with no volume gate.
  - The median tail leg had **34 contracts of lifetime volume** at the pull, against a **356-contract** queue at the
    NO touch.
  - NFL props trade heavily (the one TNF game in the frames: median 4.3k contracts per in-band leg). But they reach
    the frames only through the close-time windows (min_vol24 25). None of the 21 in-band anytime-TD legs of Sunday's
    LAR-SF game was in the newest frame.
  - College player props do not exist on Kalshi: no NCAA player-prop series is open in the series cache.
- **The premium is unmeasured, and the outside evidence points to zero on single legs.**
  - Polymarket sports longshots earn *positive* returns for their buyers, with CIs spanning zero.
  - Kalshi moneyline legs are calibrated mid-life, and cross-game parlays are overpriced relative to their legs.
  - The single-prop LP quotes Poisson-coherent ladders (LESSONS P6-07).
  - So the lottery premium on props is most plausibly charged in the combo (MVE) product, which the engine excludes
    (`mve_filter: exclude`) and no bot can make.
  - The fund holds **0 pre-game prop prints** and **0 scored pre-game prop prices**.
- **Even a real edge could not be seen in time.** At a mean YES of 11.6c, detecting +1c at 2 SE takes ≈ 4,100
  independent fills and +0.5c (the half-spread) takes ≈ 16,400. Capped, pulled and halved for taker side, the NBA
  bound is ≈ 390 contracts per game, spread over ~15 correlated player-games.

## Mechanism (why the edge exists and who is on the other side)
- **Claimed counterparty.** The fan who lifts "35+ points" at 18c, like the moneyline lottery buyer in LONGSHOT-005/007.
  On Kalshi that fan mostly builds **combos**: help.kalshi.com and SPORTS-004 describe the Combo builder as the retail
  path, and props are its main legs.
- **Moshrefi (arXiv 2607.14430, abstract opened).** Cross-game parlays are "systematically overpriced relative to the
  product of their contemporaneous leg prices", and the overpricing grows with leg count. It persists "even when the
  legs come from the TTE window where leg-level calibration is essentially perfect", which the author reads as "a
  separate markup applied at the parlay-pricing stage".
- **What that implies for single legs.** If the lottery premium is charged on the parlay, the single legs are priced
  by the professional combo/prop LP, and they are the side it hedges on. Both the parlay data and the leg data are
  moneylines, not props. Applying this to props is my inference, **unverified**.
- **Who actually lifts a tail YES ask on a single prop leg.** The book is an LP template:
  - spread 1c on 414 of 652 in-band legs;
  - touch sizes often 1-60 contracts (e.g. Curry 35+ NO touch 0.81 × 31, 02:4xZ 12-11);
  - the LP leaves the books for about 1.5 h around 08:40-10:10Z, when they show 0.01/0.58-0.90 templates (the
    `longshot011_moves.py` traces).
- **When the flow arrives.** **42% of NBA in-band pre-game volume and 57% of NFL volume trade in the last 1.5 h
  before the start**, after the NBA game-day injury report and, for the NFL, inside the 90-minute inactives window.
  That is the informed window (see Risks). The flow a pre-pull quote can meet is the thin overnight and morning part.
- **Outside evidence on sports longshots.**
  - *Polymarket* (arXiv 2609.12878, opened; 586M purchases, Nov 2022-Mar 2026). Sports longshots (< 10c) return
    **+2.43% (equal child-market) / +18.11% (pooled)** to their buyers, with intervals that include zero. By contrast,
    crypto returns −14.84% / −12.63% and politics −16.34% / −46.15%. The paper does not report player props.
  - *Kalshi pooled* (Becker via KuCoin, opened). "All contracts priced below 20 cents performed worse than their
    odds", and 5c contracts win 4.18%. Sports are 72% of volume, with a "moderate" price-discrepancy gap of 2.23pp.
    This is not split by price inside sports, and not by props.
  - *BDW (UCD WP25/19)*: no sports row; sports trading began in January 2025 (per LONGSHOT-007's verified source
    list; **not re-opened this shift**).
  - **No source I could open measures a favourite-longshot bias on player props**, at a sportsbook or on an exchange.
    A NFL prop study I opened (Chanchani, 12,624 paired bets from DraftKings/ESPN BET/BetMGM/Pinnacle) reports no
    over/under hit rates. The "profit-bias identity" paper (arXiv 2609.06739) names props but analyses only MLB run
    lines.

## Markets and data
**Series** (exact tickers; `data/cache/kalshi_series.json`, open events from `event_flags.json`; every one is fee type
`quadratic`, i.e. taker-only, and the frame fee flag is 0 on every in-band leg):
- **NBA, per game:**
  - KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT: **in P6's `series_by_pod`**, so in every frame.
  - KXNBAPRA, KXNBASTL, KXNBABLK, KXNBA2D, KXNBA3D and the `…PROT` twins: window scan only.
  - 13 open events each on 12-11.
- **NFL, per game, all window scan only, 13-15 open events (the week-15 slate):**
  - yardage and counts: KXNFLPASSYDS, KXNFLRSHYDS, KXNFLRECYDS, KXNFLREC, KXNFLRRYDS, KXNFLPASSTDS, KXNFLPASSATT,
    KXNFLPASSCOMP, KXNFLPASSINT, KXNFLRSHATT;
  - touchdowns: KXNFLTD (anytime and 2+/3+ TD as rungs 1/2/3), KXNFL1HTD;
  - KXNFLFIRSTTD, which is a mutually exclusive bucket set (LONGSHOT-006 territory, excluded here);
  - the PROT twins (SPORTS-004).
- **College:** no player-prop series. The cache's NCAA sports series are team props (KXNCAAFTEAMRSHYDS …, 0 open events),
  AP-rank and conference ladders. `search_markets` "college basketball player points" and "college football bowl player
  touchdowns" return only game lines and NFL season props.
- **Leaders and season props** (KXLEADERNFL*, KXNFLSEASON*): out of scope. They are long-dated and close 2027-02-02,
  outside the 21-day window.

**Census.** `pods/P1/audits/longshot011_supply.py` over all 96 synced frames (12-09 01:36Z → 12-11 01:58Z).
- Band: two-sided book with YES mid 3-20c.
- Pre-game = observed between start − 26 h and start − 1.5 h, with start = close − 48 h. That start matches the
  same game's moneyline start on 3,525 of 3,543 legs, and close − exp = 45.0 h on all 3,543.
- Last such quote per leg. `data/snaps` keeps only vol24 > 0, so these counts are lower bounds (LESSONS P7-04). The
  live engine universe held 17,874 markets at 02:07Z, against 7,710 in the snap.

| Series (scan) | In-band pre-game legs | Games | Spread | vol24 (median) | NO-touch queue (median) | queue / vol24 | Maker fee |
|---|---|---|---|---|---|---|---|
| KXNBA3PT (P6 list) | 163 | 13 | 2c | 27 | 141 | 3.9 | 0 |
| KXNBAPTS (P6 list) | 158 | 13 | 1c | 43 | 233 | 3.7 | 0 |
| KXNBAAST (P6 list) | 140 | 13 | 1c | 39 | 291 | 4.7 | 0 |
| KXNBAREB (P6 list) | 125 | 13 | 1c | 15 | 515 | 19.9 | 0 |
| KXNBA2D / 3D / PROT (window) | 3 / 2 / 1-2 | 1-2 | 1-3c | 1.6k-11k | 2-4k | 0.2-1.9 | 0 |
| KXNBAPRA / STL / BLK (window) | 0 | 0 | - | - | - | - | - |
| KXNFLTD (window) | 20 | 1 (MIN-NE, TNF) | 1c | 21,260 | 65,287 | 3.1 | 0 |
| KXNFLRECYDS / RSHYDS / PASSYDS / REC / PASSTDS (window) | 20 / 4 / 4 / 2 / 2 | 1 | 1c | 2.7k-4.4k | 0.4k-9k | 0.2-2.9 | 0 |

- **NBA, 12-10 slate:** 591 threshold legs in band before the pull, **45/game**, spread 1c on most.
- **NFL:** only the Thursday game was inside its pre-game window during the sample, so there is n = 1 NFL game.
- **Live check, LAR-SF anytime TD (12-13), 02:15Z.** `get_event_odds` KXNFLTD-26DEC13LARSF shows 40 legs, 21 in band,
  event vol24 34,155. **None of the 21 is in the newest frame.** In-band legs had vol24 0-615 (10 of 21 at 0); the window scan
  drops a leg under 25, and the rest were not reached. NO-touch queues were 1-25 contracts on 8 legs, ~580-1,200 on 11,
  and LP walls of ~26k on 2 (Parkinson 1+ TD NO touch 0.82 × 26,184).
- **Engine reach:**
  - NBA core props reach P1 only because P6 lists them. If P6 drops them the beat goes dark.
  - NFL props would need a P1 `series_by_pod` entry. P1's request `ops/requests/P1-prefix-budget-alpha-cut.md` shows
    the prefix budget (200) is already full, and the per-series fetch is capped at 4 × 1000 markets.

**Subjects** (`fund/subjects.py`, imported read-only in the census):
- A prop leg keys to `G:<game>|<player-entity>`, e.g. `G:26DEC10CHIORL|CHIIOKORO35`. **All of one player's
  PTS/REB/AST/3PT legs share one subject**: 175 of 200 in-band subjects carry legs from more than one series.
- The game lines key to `G:<game>` (e.g. `G:26DEC10INDWAS`). So a prop NO and P1-02/P1-07's underdog NO on the same game
  are **different subjects**, and neither the per-subject nor the fund-wide subject limit sees their correlation.
  - Example: NO on a dog's star 35+ and NO on the dog moneyline both lose when the star erupts.
- `min_payout` treats different stat series of one player as different quantities, so a player's worst loss is the sum
  of his legs. That is conservative.

**Data the bot would need.**
- No `ctx.ext` feed carries injury reports, inactives or sportsbook prop lines. The only fair is the book's own price,
  which is the P3-02 "no fair" problem.
- `data/meta/settled.json` holds no prop market (667 tickers, none in these series), because the engine records
  `resolved` only for held markets. Every outcome must come from the connector, one `get_market` call per leg.

## Expected edge net of fees and spread, and capacity
**Edge.** The maker fee is 0 on every prop series (fee type `quadratic`), so a join-the-touch NO at 1 − ya earns
ya − p per contract, where p is the true YES probability.
- If the mid is calibrated, which is what the leg-level evidence above suggests, that is **the half-spread, +0.5c on a
  1c book**, before adverse selection. That is ≈ 0.55% of the 89-91c at risk.
- P1-02's planning premium m = 0.10 (fair = 0.9y) would add 0.9-1.2c at y = 9-12c. **Nothing measured in this beat
  supports m > 0 on props.**
- The taker version pays the 7% quadratic taker fee (ceil(0.07·C·P·(1−P)), about 0.6-0.7c per contract at 9-12c over
  100 lots) plus a 1c spread, against at most the same premium. It is not viable.

**Capacity.** Script: `pods/P1/audits/longshot011_capacity.py`. Engine queue model: prints at our price first consume
the queue ahead, and each counts at 50%.
- **NBA, 12-10:**
  - The fill bound max(0, 0.5 × lifetime volume − queue) is positive on **93/591 legs**: 40,719 contracts, or 3,132/game.
  - Capped at a $500 worst loss per market (0.5% of P1's ≈ $100k): **17,450 contracts, 1,342/game**.
  - That bound assumes every print was a YES lift at our price. Halving for taker side and keeping only the 58% of
    in-band volume that trades before start − 1.5 h (`longshot011_moves.py`) gives **≈ 390 contracts/game**.
  - At an assumed ~45 NBA games a week (**unverified** schedule density; the 12-10 slate had 13), that is ≈ 17,500
    contracts/week: **≈ $90/week at +0.5c, ≈ $175/week at the unsupported +1c**. This is before back-of-queue
    optimism (LESSONS P8-01/P8-09) and before adverse selection.
- **NFL, TNF only:**
  - Capped bound 12,425 contracts for the one game. Halved, with the ≤ 43% of volume that trades more than 1.5 h before
    kickoff, that is ≤ 2,670/game.
  - Sunday games are thinner 3 days out (LAR-SF legs vol24 0-615) and are not in the frames.
  - About 4 regular-season weeks remain (12-13 → 01-03). n = 1 game; I do not extrapolate a weekly figure from it.
- **Per subject.** The subject limit is min(1.5% × $100k, 0.30 × room to Amber). At the HWM that is 0.30 × $2,500 =
  **$750 per player-game across all his stat legs**, about 830 NO contracts at 0.90.

**Power** (`longshot011_capacity.py`).
- At the NBA in-band mean YES of 0.116 the NO payoff has an SD of 32.0c per contract.
- At 2 SE: +2c needs ≈ 1,030 independent fills, +1c needs ≈ 4,100, and +0.5c needs ≈ 16,400.
- Fills inside one player-game are one outcome, and fills inside one game share pace and blowout. The NBA slate gave
  ≈ 15 in-band player-games per game, and about 16% of legs (93/591) have any fill bound at all. That is on the order
  of 100 independent filled player-games a week (**rough**).
- A +1c edge would take roughly 40 weeks to show. The 21-day ranking window and the bot ladder would judge it on noise:
  one 35+ point night at 500 × 0.90 NO is −$450.

## Kill condition (pre-declared)
This idea is filed as **shelved**. It may be reopened only if ALL of the following hold before **2027-02-28**:
1. **Calibration, no code in `strategies/`.**
   - Score the pre-pull NBA tail legs against Kalshi `result`, starting with the 696 legs already captured in
     `pods/P1/audits/longshot011_legs.csv`. The 12-10 slate settles 12-11.
   - Add later slates from the same frames, which P6's series list already records in full. Price each leg at its last
     quote at or before start − 1.5 h, and score it against Kalshi `result`.
   - Reopen if **≥ 1,500 legs on ≥ 60 games** show a YES rate ≤ 0.8 × mean price (a ≥ 2c premium at 10c) with a
     game-clustered t ≤ −2.
2. **Outcomes at scale.** One connector call per leg is not workable for 1,500 legs. The reopen needs Engineering to
   record `result` for priority-series markets in `data/meta/settled.json`, or an equivalent. That is a request for the
   PM to file; I have not filed it.
3. **NFL only.** For the NFL to count, P1 must have the NFL prop series in the frames. That needs an entry in
   `series_by_pod`, and it competes with the full prefix budget.

If any of the three fails by that date, the shelf is permanent for this beat. If the idea is ever seated:
- quote only before the pull (below);
- kill after ≥ 300 settled player-games if z = (Σy − ΣYES)/√Σy(1−y) < 0;
- kill if net P&L < −3% of bot capital;
- park if fewer than 15 player-games fill in the first 21 days.

## Risks and failure modes
- **P1-01, the reveal clock.**
  - *When the outcome is fixed.* The outcome is fixed at the final whistle, and a leg settles early once it is
    determined (`cce` = 1). Maxey 15+ closed at 01:43Z mid-game, once he reached it. Dosunmu 20+ closed at 06:37Z after
    the game. `close` is a 48-h placeholder.
  - *exp is not a stable clock.* On 12-10 legs, exp = start + 3 h. On 12-01 legs it ranged from start + 3 h (MEM-PHI) to start + 6 h
    (MIN-POR props exp 10:00Z, tip 04:00Z, while the same game's lines had exp 07:00Z). Only close − 48 h is stable.
  - *A player who never plays.* "If a player is inactive, or active but never takes the court, the market settles to a
    fair price" (NBA). The NFL rule covers "active but does not appear in any live play" → "fair market price before
    game start". So a DNP of **our own** player is roughly neutral for the NO, but it erases the edge, and Kalshi sets
    the price at its discretion (SPORTS-004).
  - *The adverse reveal is a teammate's absence*, which raises a role player's tail.
  - *Scheduled clocks for that news:*
    - **NFL**: inactives at **kickoff − 90 min**, and teams may hold game-time decisions until then (PFT/NBC).
    - **NBA**: official report "by 5 p.m. local time the day before", a game-day report "between 11 a.m. and 1 p.m.
      local" (8-10 a.m. for tips ≤ 5 p.m.), and "updated on a continual basis throughout the day" (official.nba.com).
  - *Pull a bot would need:* **NFL ≤ start − 2 h** (90 min + the ~3.5 min exposure window + buffer). **NBA: no single
    clock.** The last scheduled one is the game-day report (11 a.m. local ≈ 16:00Z for an ET game). Pulling there keeps
    only the ≈ 20% of in-band volume that trades more than 6 h out.
  - *What the frames show.* On informative books (≤ 5c wide at both ends of a 30-min step), YES-ask rises of ≥ 5c in
    the last 12 h before tip were **0 of 8,708 NBA steps and 0 of 633 NFL steps**, and rises of ≥ 2c were 0.1-1.7%.
    This understates news: a news move usually widens the book first, and such steps are excluded. 26 informative books
    went > 5c wide inside 12 h of tip.
- **P3-01 (exposure window ≈ tick + 90 s).** Small on informative pre-game books (SD of the 30-min mid change ≈ 0.45-0.65c
  NBA, 0.14-0.39c NFL). The risk is the discrete teammate scratch, not drift.
- **P2-02 / P6-08 (a filter on the absence of takers).** In-band NBA legs have a queue/volume ratio of 4.4. The legs
  where a maker could fill are the 16% with real flow (star players, TNF), which is also where the LP is sharpest.
- **P8-01 / P8-09 (paper fills).** The touch sizes are LP sizes that flick between 1 and 5,000. A paper broker that
  credits prints through a 1-lot touch books fills a live queue would not give.
- **P6-07 (the LP is coherent).** Kalshi's single-prop ladders are Poisson-coherent templates, so there is no sloppy
  rung to sell.
- **Overlap.**
  - *P6.* P6's mandate is "internal coherence only … props arithmetic", and a directional tail NO is not coherence, so
    there is no mandate collision. On tickers: P6-06 (`p6_prop_ladder_pair`, live, 0 fills) and P8-07
    (`p8_ladder_order_m1`, live; its series list includes KXNBAPTS/REB/AST and NFL yardage) are **taker** scanners on
    these ladders. A join-the-touch NO does not create the violations they take. P6-05 and P6-07, the only prop makers,
    are retired, so no live bot would split the prints (P5-01/P8-09).
  - *P1's own book.* Different subject keys (above) hide the correlation with P1-02/P1-07 underdog NOs on the same
    game.
- **Dependency.** NBA coverage exists only because P6 lists the four series. NFL coverage is incidental.

## Evidence (what was measured, with n)
- **Snapshot supply:** 96 frames; 591 NBA + 61 NFL in-band pre-pull threshold legs (696 rows including PROT and
  first-TD) in `longshot011_legs.csv`.
- **Pre-game taker prints** (`longshot011_taker_props.py`, `taker_flb.py` method; prints from `data/episodes`):
  - 238 prop prints on 8 markets, **all in-game**, from the 12-01 games, and **0 pre-game**.
  - The in-game cheap side paid 6.3c and won 0% over 4,068 lots on 8 markets. That is no inference, and it is the wrong
    window.
  - Outcomes came from `get_market` (`longshot011_outcomes.csv`).
- **Scored pre-game prop prices:** none. The 12-08 games were first seen in-game, there was no NBA slate on 12-09, and
  the 12-10 slate was still being played at writing (02:15-02:55Z 12-11).
- **Price paths:** `longshot011_moves.py`, 11,787 informative NBA steps and 1,970 NFL steps.

## Sources (each opened by the author; the reviewer opens them again)
Kalshi public connector, 2026-12-11, 02:13-02:5xZ:
- `get_event_odds` KXNBAPTS-26DEC08SASMEM (no open outcomes: it returns open legs only).
- `get_market` KXNBAPTS-26DEC10NYKCHA-NYKJBRUNSON11-35 (rules: inactive → fair price; stats final at exp; exp 03:00Z,
  close 12-13 00:00Z).
- `get_event_odds` KXNFLTD-26DEC13LARSF (40 legs, rules_secondary on no live play → fair price).
- `get_market_orderbook` KXNBAPTS-26DEC10DENGSW-GSWSCURRY30-35 (YES 0.18 × 1 / NO 0.81 × 31) and
  KXNFLTD-26DEC13LARSF-LARCPARKINSON84-1 (YES 0.17 × 35.5 / NO 0.82 × 26,184).
- `get_market` on 8 12-01 legs: MINADOSUNMU13-20/-30 (no), NYKJBRUNSON11-20 (yes), LACDGARLAND10-20 (yes),
  INDTHALIBURTON0-15 (no), LACRHACHIMURA28-6 REB (no), UTAJGREEN5-5 (no), PHITMAXEY0-15 (yes). Each record also gives
  the early close times cited above.
- `search_markets` "college basketball player points" and "college football bowl player touchdowns".

Web (opened):
- [Polymarket FLB, arXiv 2609.12878](https://arxiv.org/pdf/2609.12878): sports longshot returns +2.43% / +18.11% with
  CIs spanning zero; longshot posted (maker) −3.50% / accepted (taker) −31.17% (equal child-market weighting, all categories); no props.
- [Moshrefi, arXiv 2607.14430 (abstract)](https://arxiv.org/abs/2607.14430): legs calibrated mid-life; parlays overpriced
  vs leg product, with the markup at the parlay stage; moneylines only.
- [Becker via KuCoin](https://www.kucoin.com/news/flash/analysis-reveals-systematic-wealth-transfer-in-prediction-markets):
  sports 72% of volume, gap 2.23pp, < 20c underperform, 5c wins 4.18%. Secondary source.
- [NBA official injury report rules](https://official.nba.com/nba-injury-report-2025-26/) (stored copy): 5 p.m. local
  day-before deadline; 1 p.m. on back-to-backs; game-day report 11 a.m.-1 p.m. (8-10 a.m. for early tips); continual
  updates.
- [theScore, "NBA tweaks injury reporting rules…"](https://www.thescore.com/nba/news/3432280): the game-day resubmission
  rule; the NBA wants control over prop types.
- [PFT/NBC, game-time decision loophole](https://nbcsports.com/nfl/profootballtalk/rumor-mill/news/game-time-decision-loophole-helps-teams-avoid-having-to-downgrade-players-from-questionable):
  inactives at 90 minutes; status can be withheld until then.
- [Chanchani, NFL player props via line deviations](https://shaanchanchani.github.io/articles/sportsbook-props): 12,624
  paired closing-line props; **no over/under hit rates**, no alt-line analysis.
- [Profit-bias identity, arXiv 2609.06739](https://arxiv.org/html/2609.06739): names props in its framework; data is MLB
  run lines only.

Not opened:
- nba.com/injury-report (fetch failed).
- ESPN box-score API: blocked by the proxy, so outcomes for the 12-10 slate were not taken from it.
- BDW UCD WP25/19 and Moskowitz & Vasudevan: cited only through LONGSHOT-007's verified list.
- **No academic measurement of longshot bias on player props was found.** Lineup-announcement timing (≈ 30 min before
  an NBA tip) is folklore here and **unverified**.

Fund data (read-only):
- data/snaps 2026-12-09 → 2026-12-11 (96 frames);
- data/episodes/*/ (steps, metadata);
- data/cache/kalshi_series.json and event_flags.json;
- data/meta/settled.json; data/accounts (P1/P6 status); data/fund/state.json;
- config/fund.json `universe` and `fees`;
- engine/adapters/kalshi.py `_finish` / `prefix_series` / `fetch`; fund/subjects.py;
- strategies/p6_sports/p6_prop_ladder_pair.py and strategies/p8_arb/p8_ladder_order_m1.py (scope only);
- research/ideas/SPORTS-001, SPORTS-004, LONGSHOT-006/007/010.
