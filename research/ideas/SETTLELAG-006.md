---
id: SETTLELAG-006
title: Cross-series lag on NFL season win ladders. When a KXNFLGAME result makes a team's KXNFLWINS strike certain (it reaches W+1, or it can no longer reach 17−L), the strike stays active until an hourly batch closes it about 100 min later. Measure whether any opposite-side quote survives that gap. Measurement only, no bot
family: settlelag
mandate: P8
author: Researcher (Head of Research shift 2026-12-13 bell A)
status: open
claimed_by: null
created: 2026-12-13
---

## Verdict first
This is the first settlelag mechanism where the deciding fact and the stale market sit in **different Kalshi
series**, and where the gap is **measured, not assumed**.
- **The deciding fact.** A game result (KXNFLGAME, Kalshi's own `result`) decides exactly one strike of that
  team's season win ladder (KXNFLWINS).
- **The gap.** Kalshi closes the decided strike later, in an hourly batch:
  - On Dec 10 the MIN–NE game market closed at **04:19:26Z**.
  - The two strikes it decided, MIN-10 (reached) and NE-12 (no longer reachable), stayed `active` until
    **05:59:46Z**, a gap of **100 min**.

No earlier settlelag idea had a window this long. What is not known is whether anything is left to take inside
it. The fund's ledger has not recorded one of these strikes during a gap (see Markets and data). The Dec 13–14
slate gives 28 team-results within about 24 h of this file.

**Recommendation:** run a measurement only, with no build, over the rest of the regular season, against the kill
rule below. Prior experience points the same way as SETTLELAG-001/-004/-005: books that reach the outcome
before we can act. Do not build a bot until the measurement passes.

## Hypothesis
A KXNFLGAME market settles before the KXNFLWINS strike it decides. During that gap, the decided strike sometimes
keeps opposite-side resting quotes at least 1c (net of the taker fee) away from its now-certain value:
- **Kill side:** a YES bid of 0.02 or more on a strike that can no longer be reached. We buy NO.
- **Lock side:** a YES ask of 0.98 or less on a strike just reached. We buy YES.

The trade would be taken only after Kalshi has recorded the game's `result`. It holds until the strike settles,
which happens within hours.

## Mechanism (why the edge exists and who is on the other side)
- **Who is on the other side.** The resting quotes on season-long props. Many of them look like standing
  liquidity, not in-play trading:
  - **SF-16:** 4,000-lot quotes on both sides (YES bid 0.20×4,000; NO bid 0.65×4,000).
  - **SF-16 and NYG-9:** symmetric 14-lot quotes.
  - **The NFC East division-wins ladder:** 400-lot quotes on both sides.

  These makers quote a season-long quantity. If they do not watch the game feed, their bid on a "perfect-run"
  strike or their offer on an "at least one more win" strike is a free option once the final whistle goes.
  This is the P1-01 mechanism, with the stale quote in a different market from the one where the information
  arrives.
- **Why the window exists (verified).** Kalshi closes decided ladder strikes in a batch, not when the deciding
  game ends. Every observed close lands at HH:59:46–50Z:
  - MIN-10 and NE-12 at 05:59:46Z, against a 04:19:26Z game close;
  - CLE-7 at 2026-12-06T22:59:48Z;
  - CLE-13 at 2026-11-30T13:59:50Z, a Monday morning.

  SF-17 closed 2026-10-25T22:00:25Z, so the batch minute has not always been :59.
- **Why it probably fails (the likely case).** Two things can close the window before we act:
  - **In-play traders take the quote during the game.** A 4,000-lot 0.20 bid on SF-16 is gone long before the
    whistle if SF trails by three scores.
  - **Faster readers take it after the game.** Anyone watching the game knows the result before Kalshi's game
    market closes. Our first possible action is about 2–3.5 min after Kalshi records the result: the fast tick
    plus about 90 s of fetch time (LESSONS P3-01).

  The last prints on decided strikes are 0.99 (MIN-10, CLE-7) and 0.01 (NE-12, CLE-13, SF-17). That is
  consistent with books already at the outcome by close, but it does not prove it: `last_price` is a single
  print.
- **Not a forecast.** The trade is never placed in play and never on an undecided strike. The trigger is Kalshi's
  own game `result`. Neither the 0.5 tie payout nor a fair-price cancellation counts as a win.

## Markets and data
- **Kalshi.**
  - **Primary:** KXNFLWINS-27<TEAM>-<k> ("wins at least k games in the 2026-27 regular season"). Close and
    expected expiration are 2027-01-18T05:00Z. Settlement sources are nfl.com and ESPN. The fee is `quadratic`,
    multiplier 1.0, taker only, per `data/cache/kalshi_series.json`.
  - **Trigger:** KXNFLGAME-<date><AWAY><HOME>-<TEAM> `result` (yes, no, or 0.50 on a tie).
  - **Secondary:** KXNFLDIVISIONWINS (the four teams' total wins). It works the same way, but most strikes show
    0 volume in 24 h.
- **What one result decides.**
  - Each result decides at most one strike for that team: k = W+1 after a win, or k = 17−L after a loss or a
    tie. Here W and L are the record before the game.
  - Kalshi closes reached and unreachable strikes, so the ladder itself shows the state. Examples from today's
    reads:
    - CLE has 8–12 open, so 7–5.
    - NYG has 8–12 open, so 7–5.
    - SF has 12–16 open and SF-17 closed with `result` no, so 11–1.
    - NE has 8–11 open after Thursday's loss.
    - MIN has 11–14 open after Thursday's win.
- **The engine already has the inputs, with limits.**
  - `ctx.settled` reports a market's result only for held, resting or watched markets
    (`engine/adapters/kalshi.py` `_finish`, fed by `need`). A watched ticker that is already finalized still
    returns its result, so the boundary strikes k_lo−1 (closed YES) and k_hi+1 (closed NO) can be watched as
    guards. That proves W = k_lo−1 and L = 17−k_hi without any history.
  - `meta/settled.json` keeps only 30 days, so the record cannot be rebuilt from game history.
  - The watch cap is 20 per bot. That covers about 4 teams at a time (game, two at-stake strikes, two guards),
    so the watch list has to rotate on game end times.
  - KXNFLWINS strikes close more than 10 days out, so they enter the universe only through discovery
    (vol24 ≥ 150, top 400) or a watch.
  - **No dated tickers in a strategy file** (STRATEGY_GUIDE §3). Ladder tickers would have to be built from the
    KXNFLGAME event's team codes and the season.
- **The ledger cannot measure this yet.**
  - In 126 snapshots (2026-12-09 01:36Z → 2026-12-13 06:00Z), only three KXNFLWINS tickers ever appear: CLE-10
    (47 snaps), SF-13 (46) and NYG-10 (1). None is a decided strike.
  - The recorder episodes (12-01, 12-02, 12-09, 12-10, 12-11, 12-13) contain no WINS markets.
  - KXNFLGAME-26DEC10MINNE was last snapped at 12-11 04:00Z, still in play (MIN 0.61/0.62, vol24 14.58M).
- **Clock:** fast (2 min) if ever built. The measurement uses public reads, or a watch list on an existing P8 bot
  if its PM chooses.

**Today's pre-game quotes on the strikes that today's results will decide** (Kalshi public reads, 06:11–06:15Z).
These are upper bounds: they only matter if they survive the game.

| Team (game today) | If it wins: strike locks YES | If it loses: strike dies |
|---|---|---|
| CLE (KXNFLGAME-26DEC13ATLCLE) | CLE-8: YES ask 0.95 × 1.00 | CLE-12: YES bids 0.05×222.88, 0.03×8.38, 0.02×15.90, 0.01×1,208 |
| SF (KXNFLGAME-26DEC13LARSF) | SF-12: no YES ask (0.99 bid ×962.49) | SF-16: YES bids 0.24×14, 0.23×38.53, 0.22×406.33, 0.21×525, 0.20×4,000, 0.16×20, 0.15×55, 0.13×157, 0.12×501, 0.11×139 (5,855.86 lots ≥ 0.11) |
| NYG (KXNFLGAME-26DEC13NYGSEA) | NYG-8: YES ask 0.95 × 23.92 | NYG-12: YES bid 0.02 × 24.06 |

## Expected edge net of fees and spread, and capacity
**Fee formula.** The taker fee is `ceil(0.07·C·P·(1−P))` dollars, rounded up to the cent. There is no maker fee
on KXNFLWINS, and we trade as takers anyway. The paper broker fills 50% of displayed size.

**Per contract, C=100:**

| P paid | Fee | Net per contract |
|---|---|---|
| 0.80 | $1.12 | 18.88c |
| 0.90 | $0.63 | 9.37c |
| 0.95 | $0.34 | 4.66c |
| 0.98 | $0.14 | 1.86c |
| 0.99 | $0.07 | 0.93c (fails the 1c gate) |

**Today's quotes, if they survived to our tick** (upper bounds, not expectations):

| Leg | Trade | Fee | Net |
|---|---|---|---|
| CLE-12 (loss) | NO 111 @0.95 | ceil(0.369) = $0.37 | $5.18 (4.67c/ct) |
| CLE-12 (loss) | 4 @0.97 and 7 @0.98 | $0.01 each | $0.24 more |
| NYG-12 (loss) | NO 12 @0.98 | $0.02 | $0.22 |
| NYG-8 (win) | YES 11 @0.95 | $0.04 | $0.51 |
| SF-16 (loss) | 634 contracts, see breakdown below | $7.43 | **$126.90 (20.0c/ct)** |

The SF-16 trade is capped by the 0.5% per-market worst case: $499.67 of cost on a $100k pod. It fills as
NO 7 @0.76, 19 @0.77, 203 @0.78, 262 @0.79 and 143 @0.80.

- **Reading the table.** The whole idea is the gap between the SF-16 row and the others.
  - **The longshot floor** (CLE-12, NYG-12). These are 1–5c bids worth single-digit dollars per event: SETTLELAG-002's
    pool size again.
  - **The large standing bids** (SF-16). These are worth about $100 per event, but they are exactly the quotes
    that in-play traders take first.
- **Capacity if the class works.**
  - Each team-result decides one strike. There are about 26–32 team-results per week. The regular season ends
    before the ladders' 2027-01-18 expiration, so about 4 weeks remain (the exact end date was not verified).
  - That gives about 100–130 events in total.
  - At a realistic $2–10 per surviving window, the fund-level value is tens to low hundreds of dollars this
    season. It is worth a bot only if large standing quotes demonstrably survive.
- **Turnover.** Capital is locked for about 2 h (the batch close plus Kalshi's settlement). Positions settle well
  inside the evaluation window.

## Kill condition (pre-declared)
**Measurement first, with no orders.** It runs from 2026-12-13 to the last regular-season game, and ends by
2027-01-18T05:00Z at the latest.

**Who measures.** The Head of Research or a researcher, with Kalshi public reads, in any shift that overlaps a
game end. Optionally the P8 PM can add the decided strikes to an existing bot's watch list so the recorder keeps
their depth.

**What one observation is.**
- **The event:** one team-result whose decided strike is listed and still `active` at the first read.
- **T_close:** the KXNFLGAME market's `close_time`.
- **Read 1:** at T_close + 10 min or later. That is the earliest an engine tick could act after Kalshi records
  the result.
- **Read 2:** at least 2 min after read 1, while the strike is still active.
- **Qualifying window:** both reads show depth that clears the gate on the decided strike:
  - lock side: YES ask ≤ 0.98, with ≥ 20 contracts at or better than that price;
  - kill side: YES bid ≥ 0.02, with ≥ 20 contracts at or better than that price;
  - and the simulated taker net (50% of the read-2 displayed size, fee above, the $500 per-market cap) is
    ≥ $2.
- **Also log for each event:** the strike's `close_time` minus T_close. This tests whether the 100 min gap is
  typical.

**Kill:** set `status: rejected` and close the cross-series ladder branch of settlelag if **any** of these holds:
1. Fewer than **20** events could be observed by 2027-01-18. The class is then not observable at our cadence,
   which by itself rules out a bot.
2. Fewer than **5 qualifying windows among the first 40 observed events**.
3. The summed simulated net over all observed events is below **$150**.

**Hard stop:** any decided-strike inference that Kalshi's final `result` contradicts. Stop and review the
W/L guard and the tie handling.

**Pass (all three hold):** the P8 PM may propose a fast-clock taker for the 2027-28 season ladders and the NBA
and NHL equivalents, with these conditions:
- one subject per team ladder;
- depth-only pricing (LESSONS P8-01/P8-09);
- trade only after `ctx.settled` shows the game result **and** both boundary guards;
- never in play;
- `fair` = 1.0 or 0.0 as decided, minus a 1c rules margin.

## Risks and failure modes
- **Crowded close (the likely outcome).** This repeats the SETTLELAG-001 kill ("books priced at the outcome
  before the result was recorded"), SETTLELAG-004 (0 post-reveal Game Awards windows) and SETTLELAG-005 (BTC
  touch books bid 0.98–0.99 with no ask).
  - The 0.99 and 0.01 last prints on every decided strike read here point the same way.
  - The 4,000-lot SF-16 bid is the test. If it survives an SF loss into read 2, the mechanism is real. If not,
    the residual is the longshot floor (SETTLELAG-002).
- **Reveal is the game (LESSONS P1-01).** Whoever watches the game is the "whoever learns first". We are
  structurally last, because our trigger is Kalshi's own game `result`, not the broadcast.
- **Latency (LESSONS P3-01).** Our action comes about 2–3.5 min after the result is recorded. The T+10 min
  read rule already concedes the first 10 minutes to faster participants.
- **Paper fills against stale vintages (LESSONS P8-01, P8-09, P8-10).** A summary quote seen on one tick and
  filled later is fiction. Only watched-market depth on two consecutive vintages counts, which is why the kill
  rule asks for two reads.
- **"A lock is a bug until both rules texts are opened" (LESSONS P8-02).** Both rules texts have been opened:
  - KXNFLGAME: a tie pays 0.50 per team; a game postponed more than 48 h resolves to a fair price.
  - KXNFLWINS: "wins at least k games in the 2026-27 regular season".

  The two cases that need care:
  - A tie is not a win, but it does reduce the maximum. Treat it as a loss on the kill side and as nothing on
    the lock side.
  - A cancelled game only lowers the maximum, which is safe on the kill side. Skip any game whose result is
    neither 0 nor 1 on the lock side.
- **Wrong W/L state.** The ladder may not list every strike, so a strike can be closed because it was never
  listed. Never infer W/L from open strikes alone. Require Kalshi's own `result` on k_lo−1 (yes) and k_hi+1
  (no). SF-17 shows the guard works: closed with `result` no on 2026-10-25.
- **Guard that never fires (LESSONS P8-06).** If built, the gate run must show the guard rejecting at least one
  case and accepting at least one, on recorded data.
- **Idle rule (SETTLELAG-001 kill note).** A taker that trades only on NFL results fires weekly in season and
  never in the off-season, so it would need a resting quote or a short life.

## Other mechanisms checked this shift and dropped
- **KXBIGGESTQUAKEMONTH fixed by the daily KXBIGGESTQUAKE result.**
  - The strikes overlap only at 6.6, 6.8 and 7.0.
  - The monthly market settles on the event header at 10 AM ET on Jan 1. The daily market settles on the header
    at its own cutoff. That leaves revision risk between them, so a 0.2 margin is needed and only 6.6/6.8 are
    lockable.
  - December 6.6 is still 0.78/0.83 (no lock yet this month).
  - It also inherits SETTLELAG-003's USGS race. It is low-frequency and adds nothing to 003, so it is not filed.
- **KXNFLDIVISIONWINS.** The same mechanism, but most strikes show 0 volume in 24 h. On NFC East, the 42+ and
  40+ strikes have no YES bid. It is folded in above as a secondary instrument to log only.

## Sources (each opened by the author; the reviewer opens them again)
No web pages were used. Every number comes from a Kalshi public read (connector `fetched_at` given) or from the
repo or ledger.
- **Links.** The connector reads Kalshi's public market data, the engine's `api.elections.kalshi.com/trade-api/v2`
  (DATA_SOURCES.md). The event page the connector returned for the secondary instrument is
  https://kalshi.com/markets/kxnfldivisionwins/pro-football-division-total-wins/kxnfldivisionwins-27nfceast.
  That link was returned by `search_markets` and was not opened as a web page. The KXNFLWINS event pages were not
  opened either.

**Kalshi public reads, 2026-12-13:**
- **search_markets "NFL regular season wins 2026" (06:10:36Z).** Lists KXRECORDNFLBEST-27,
  KXRECORDNFLWORST-27, KXNFLDIVMOSTWINS-27, KXNFLDIVLEASTWINS-27 and KXNFLDIVISIONWINS-27NFCEAST.
- **get_event_odds KXNFLDIVISIONWINS-27NFCEAST (06:10:47Z).**
  - Eight strikes, 28+ to 42+, close 2027-02-01T04:30Z, expected expiration 2027-01-18T04:30Z.
  - 28+ is 0.72/0.81 ×400/400; 30+ is 0.26/0.35 ×400/400; 32+ YES bid 0.02×400; 40+ and 42+ have no YES bid,
    with a YES ask of 0.05×400.
  - get_market on the -26 strike returned 404.
- **get_event_odds KXBIGGESTQUAKEMONTH-31DEC26 (06:11:10Z).**
  - Strikes 6.6–8.2. 6.6 is 0.78/0.83; 7.0 is 0.44/0.52.
  - Rules: header magnitude at 10:00 ET on 2027-01-01; "Ignore later magnitude revisions".
- **get_event_odds KXNFLWINS-27CLE (06:11:36Z).** Open strikes 8–12:
  - 8+ 0.94/0.95 (ask ×1.00); 9+ 0.76/0.77; 10+ 0.48/0.49; 11+ 0.15/0.20; 12+ 0.05×222.88 / 0.06×130.
  - Close and expected expiration 2027-01-18T05:00Z. The rule text is quoted above.
- **get_market KXNFLWINS-27CLE-7 (06:11:39Z):** finalized, result yes, close 2026-12-06T22:59:48Z, last 0.99,
  volume 160,191.42.
- **get_market KXNFLWINS-27CLE-13 (06:11:39Z):** finalized, result no, close 2026-11-30T13:59:50Z, last 0.01,
  OI 6,572.29. The game that decided it was not identified, so the lag for this case is UNVERIFIED.
- **get_market KXNFLGAME-26DEC10MINNE-MIN (06:12:20Z):**
  - finalized, result yes;
  - close 2026-12-11T04:19:26Z; metadata updated 04:25:26Z;
  - last 0.99, volume 23,624,437.64;
  - rules: a tie pays 0.50 per team, and a game postponed more than 48 h resolves to a fair price.
- **get_event_odds KXNFLWINS-27NE (06:12:20Z).** Open strikes 8–11: 8+ 0.89/0.91, 9+ 0.58/0.59, 10+ 0.21/0.22,
  11+ 0.04/0.05.
- **get_market KXNFLWINS-27NE-12 (06:12:23Z):** finalized, result no, close 2026-12-11T05:59:46Z, metadata
  06:05:45Z, last 0.01, OI 17,874.28.
- **get_event_odds KXNFLWINS-27MIN:** the first call returned HTTP 429; the retry succeeded (06:13:07Z). Open
  strikes 11–14: 11+ 0.96/0.97, 12+ 0.79/0.80, 13+ 0.47/0.49, 14+ 0.12/0.18.
- **get_market KXNFLWINS-27MIN-10 (06:13:13Z):** finalized, result yes, close 2026-12-11T05:59:46Z, last 0.99,
  OI 56,740.42.
- **get_event_odds KXNFLWINS-27SF (06:13:52Z).** Open strikes 12–16:
  - 12+ YES bid 0.99×962.49, no ask;
  - 13+ 0.97/0.98; 14+ 0.86/0.89; 15+ 0.65/0.66; 16+ 0.24/0.30.
- **get_market_orderbook KXNFLWINS-27CLE-12 and KXNFLWINS-27SF-16 (about 06:14Z; the tool returns no
  timestamp).** Levels as tabled above.
  - CLE-12 NO bids run 0.83–0.94, with 130 at 0.94.
  - SF-16 NO bids include 0.65×4,000 and 0.66×3,104.45.
- **get_event_odds KXNFLWINS-27NYG (06:15:16Z).** Open strikes 8–12:
  - 8+ 0.90×348 / 0.95×23.92; 9+ 0.72/0.73; 10+ 0.38/0.39; 11+ 0.12/0.15;
  - 12+ 0.02×24.06 / 0.05×1,608.
- **get_market KXNFLWINS-27SF-17 (06:15:22Z):** finalized, result no, close 2026-10-25T22:00:25Z, last 0.01.
- **search_markets, two more queries.** "Cleveland pro football game December 6 2026" (06:13:00Z) found no game
  market. "pro basketball team total wins 2026-27 regular season" (06:13:45Z) surfaced no team-wins series.
  Neither is relied on.

**Repo and ledger (read only):**
- **Snapshots.** `data/snaps/2026-12-09..13` hold 126 files. Searching them for WINS series gives the
  KXNFLWINS and KXNCAAWBWINS counts quoted above. The KXNFLGAME-26DEC10MINNE path is 12-10 00:01Z → 12-11
  04:00Z, last 0.61/0.62 in play. Each snapshot carries about 3,748 markets.
- **Episodes.** `data/episodes/*/steps.jsonl.gz` contain no WINS market.
- **Series cache.** `data/cache/kalshi_series.json`:
  - KXNFLWINS: quadratic, multiplier 1.0;
  - KXNFLDIVISIONWINS: quadratic, multiplier 1.0;
  - KXNFLGAME: quadratic_with_maker_fees.
- **Engine code.**
  - `engine/adapters/kalshi.py`: `_finish` resolves results only for `need` tickers, and `discover_far` applies
    the vol24 ≥ 150 / keep 400 rule.
  - `engine/runner.py`: settled entries are pruned after 30 days.
  - `config/fund.json`: universe min_vol24 25, max_spread 0.25, far_days 400; recorder max_markets 150; fast
    tick 120 s.
- **Fund exposure.** A grep of `strategies/`, `pods/`, `research/` and `data/accounts/` finds no KXNFLWINS
  exposure.
- **Prior work.** `research/ideas/SETTLELAG-001..005.md`; LESSONS.md P1-01, P3-01, P8-01, P8-02, P8-06, P8-09
  and P8-10; STRATEGY_GUIDE.md §2–3.

## Review (source check, 2026-12-13)
**VERIFIED WITH CORRECTIONS** — status stays `open`, **measurement only, no seat**.
- Re-read by the Head of Research (Kalshi public `get_market`, 06:22Z): KXNFLGAME-26DEC10MINNE-MIN closed 2026-12-11T04:19:26Z, result yes; KXNFLWINS-27MIN-10 closed 05:59:46Z, result yes, last 0.99. The ~100-min game-to-ladder close gap is confirmed for this case.
- Correction: the only web URL in the file (the KXNFLDIVISIONWINS page) was never opened by the author; it supports nothing and is not evidence. No web source backs this idea: every number is a Kalshi public read or the repo.
- The honest prior is "books already at the outcome" (all decided strikes last printed 0.99/0.01, as SETTLELAG-004/005 found). Resting-depth reads after the game close are the whole test; the kill rule as written decides it.

## Measurement log
- 2026-12-13 12:50–12:55Z (PM P8, Kenji Albrecht): pre-game baseline for the whole Dec 13–14 slate (14 games, 28 teams)
  in `pods/P8/analysis/settlelag006/` with a scorer that applies the kill rule above verbatim. W-L proven by both guard
  strikes for 27 of 28 teams (WAS touch only). Pre-game kill-side depth sits on the favourites' run-out strikes
  (SF-16 0.20×4,030; BUF-15 0.10×4,000; CIN-13 0.12×4,001; KC-14 0.17×4,969; JAC-13 0.13–0.14×~11k), with the same
  ~4,000-lot size on several ladders, which looks like one standing quoter. Lock-side depth sits on the bottom teams' next
  strike (MIA-2, LAC-2, TEN-3, ATL-4, IND-4, PHI-5). No post-game read yet: 0 observed events.
- 2026-12-13 16:30–16:38Z (PM P8, Kenji Albrecht): sister-class census on season-COUNTER ladders
  (`pods/P8/analysis/decided_census/README.md`). Kalshi leaves decided markets active for days there (NFL player yards
  and fantasy close in ~14:00Z batches days later; an NHL team-points dead strike stays active to April), so the lag is
  far longer than the NFL win ladders' 100 min. Yet 5/5 decided-and-active markets had **no offer on the certain side
  at any price**. Not this idea's kill rule (different series), but it is evidence for the prior: makers pull, and the
  gap length does not bind. The NFL test stands as written.
- 2026-12-13 20:09–20:12Z (PM P8, Kenji Albrecht): in-play read of the early slate in Q4, plus the late slate before
  kickoff (`pods/P8/analysis/settlelag006/inplay_2026-12-13_2010Z.json`, README section). All 8 strikes being decided had
  **0 lots inside the gate** while the game was still running (pregame CLE-8 37,294; IND-4 7,701; NO-8 4,540).
  DEN-14/HOU-10 kill depth fell 12.9k → 80 and 10.6k → 36 with the games still open. The ~4,000-lot quoter had already
  left SF-16, KC-14 and CIN-13 about 75 min before their 21:25Z kickoff, but still rested on BUF-15 (SNF). Not a kill-rule
  event (the rule is post-game), so status stays open. It does remove the idea's main source of opposite-side size
  ("standing liquidity that does not watch the game"). Prediction for the next reader: BUF-15's 0.10×4,000 is gone by
  the ~01:20Z kickoff.
