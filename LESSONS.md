# LESSONS.md — what Kalshi Capital has already paid for

Every PM, researcher and developer reads the newest lines here at clock-in. The CRO appends a
post-mortem within 24 h of every pod or bot death (`## <pod>-gen<N>` or `## <BOT>` headings).
Entries are mechanisms, not stories. Newest at the bottom.

## Inherited from the factory arena (2026-11-30 to 2026-12-01, live Kalshi, first 36 hours)

### Infrastructure
- GitHub cron skipped five scheduled ticks in a row (2 h 41 min without a tick). The engine is a
  self-dispatching loop (each run starts its successor); cron is only a watchdog. The repo is public.
- Session shells cannot reach Kalshi (proxy). Agents read the synced `data` branch
  (`bash scripts/sync_data.sh`) or the official read-only Kalshi connector (public tools only).
- Scheduled sessions have no `add_repo`: the repo is already cloned in the working folder; `cd` and `git pull`.
- 145 scheduled sessions a day used up the owner's plan in about two hours. Budget sessions; a failed
  bell costs nothing because the next session triages the backlog.
- Seating must be atomic (roster + card + validation in one step): bots were once seated and then
  failed validation for a missing card. `scripts/new_bot.py` does it in one step or not at all.
- More than 40,000 Kalshi markets close inside any 3-day window: scan by series in mandate priority,
  split close-time windows, re-quote held and watched markets by `tickers=` between full scans.
- A claude.ai artifact cannot fetch live data: the live tracker is GitHub Pages; the artifact is a snapshot.

### Strategy (weak evidence, but every item is a mechanism)
- Price-pattern takers (trend, momentum, breakout, drift, reversal) were removed: they pay the full
  taker fee and spread on every trade with no structural reason to win.
- A ladder is one SUBJECT (one player, one city, one number), not one Kalshi event. A props event holds
  a ladder per player. The "monotone arb" that paired different players' strikes lost 4.3%.
- The strikes of one ladder are one bet: size the ladder, not each strike.
- KA-014, a forecaster, lost 25% of its $10,000 (−$2,545) on one macro number: its engine kept buying
  until the forecast was replaced, and bought MORE as the price moved against it. Forecasts now
  expire (6 h), are capped per subject, and never add into an adverse move without a fresh forecast.
- Stops keyed on one market's NO bid fired on gaps in the book, not on news. Tight stops on favourites
  cost more than the carry they protect.
- A book that holds to settlement must settle inside its evaluation window.
- When a model's fair value disagreed with Kalshi, the model usually came to Kalshi's price, not the
  other way round. KA-008, a chain-implied pricer, lost 2.5%.
- Best after 36 hours: a politics forecaster +2.7%, a crypto realized-vol pricer +1.7%, a longshot NO
  harvester +0.8% over 112 fills. Not evidence: +0.8% over 112 fills has a standard error of ~2.2%.

## Outside evidence (seed research, 2026-12-01; sources in research/ideas)
- Prediction Arena (arXiv 2604.07355): six frontier models lost 16–31% on Kalshi in 57 days; research
  volume did not help, first-call accuracy did; most positions were weather.
- TimeSeek (arXiv 2604.04220): LLM forecasters beat the market early in a market's life and on
  toss-ups, and lose near resolution and on near-certain markets. Politics was negative for every model,
  and web search made politics worse on average. No ensemble beat the market.
- Bürgi, Deng & Whelan (UCD WP25/19): takers −31.5%, makers −12.0% on average; buyers of ≤10c
  contracts lose over 60%; contracts above 70c earn small positive returns after fees. The bias is
  significant in weather, economics, financials and crypto, not in politics or entertainment, and
  weakened in 2025.
- Kalshi's macro markets are accurate (Fed FEDS 2026-010): CPI MAE no worse than consensus, FOMC-day
  median error zero. Use nowcasts as a veto, never as a reason to fight the ladder.
- PredictionMarketBench's LLM baseline lost; its one profitable baseline relied on resting orders in a
  replay whose YES/NO print mapping is suspect. Treat maker P&L in any replay with caution.
- Sports markets close ~48 h after the game; `exp` (expected expiration) is when the outcome is known.
- No live structural arbs were seen at seed time (KXFEDDECISION, awards buckets, shutdown ladders):
  arb bots start as measurement and must not force trades.

- 2026-12-09 — One event is not one quantity. KXRAIN-<date> lists a market per city with the same strike; a ladder built by event pairs Austin with West Palm Beach. A ladder needs distinct strikes on one measured thing. (Risk code fixed; strategies that group by event must check it themselves.)

## P8-02
*Monotone ladder ordering (STRUCTARB-002, taker), hash 2abff41b36935924. Seated 12-09 01:56, retired by the
PM 05:17 (superseded by P8-07). CRO post-mortem 2026-12-09, from data/fills/2026-12-09.jsonl and data/accounts.*
- **The book:** 7 two-leg "locks", all inside KXRAIN-26DEC08/09, all pairing one city's YES with another
  city's NO: WPB/AUS, CMH/NOLA, IND/CLL, LEX/AUS, WPB/ATL, HOU/MIN, TPA/SATX. 14 taker buys, $219.47 cost.
  Not one leg was in another series, so none of the trades was the bot's real thesis.
- **What lost:** −$11.50 realised (reconciles to the ledger), of which $8.22 was fees: −$3.28 on price and −$8.22
  on the cost of entering and liquidating at retirement. One pair, HOU YES 0.04 + MIN NO 0.79 ×250, was 95% of
  the capital and −$9.78 of the loss. 0 settled, 0 wins.
- **Edge at fill vs realised:** the log claimed a locked gross of +16c to +59c per pair (fair 0.13–0.50, edge
  +8c to +29.5c per leg). Realised was −4c to −12c per contract-pair. The claimed edge was never there: the payout floor
  was 0, not 1. The Dec 8 pair shows it. West Palm Beach closed dry (last 1c) and Austin's YES bid was 99c at
  05:49 UTC, so the "≥$1 lock" was heading for $0. Liquidating it at retirement cost 10c instead of the full 84c.
- **Mechanism:** the bot grouped ladders by `(event, subject)`. `subject_key` falls back to `E:<event>`, so every
  city in KXRAIN-<date> shares one subject, and every market has the same YES set `(0, ∞)`. Identical sets pass
  `inside()` in both directions, so "WPB ask < AUS bid" read as a violated ordering. These are two independent
  rain bets: at today's books HOU/MIN pays about 0.82 in expectation against 0.83 + fees. Because the same
  identity ran in `fund/subjects.py::min_payout`, the risk gate scored the worst case as about $0, sized it to
  250 lots, and saw no risk. The engine fixed that in b4c5f1e. The strategy itself never could have.
- **The rule:** before you call two legs a lock, prove they are the same measured quantity: distinct strikes,
  one settlement source, one rules date. Identical strikes under one event are a red flag, not an arbitrage.
  Any "arb" with a 16c+ gross on a liquid book is a bug until you have opened both rules texts.

## P8-06
*Monotone sweep maker (STRUCTARB-002, maker), hash 7282ff3707cb9b74. Seated 12-09 01:56, retired by the PM 05:17
(superseded by P8-08). CRO post-mortem 2026-12-09.*
- **The book:** placed 164 post-only boundary bids (with requotes) across 14 subjects (KXAAAGASW, KXTSAW, KXCPI, KXRT-AVE/ZER/DUNE,
  Suez/Bab-el-Mandeb/Hormuz weekly, KXNCAAWB/MB totals, KXBRENTD, jobless claims). 0 fills, $0 P&L, $0 fees.
- **What lost:** nothing on the ledger. It was retired for a latent fake lock. `G:` was its only sports guard,
  and `_GAME` returns no game code for 9+-character team codes (UTRGVTXST, 100TFAL). For those games the subject
  falls back to `E:<event>`. Once that happens, `within()` would pair YES UTRGV −8 with NO TXST −9 as a lock that
  pays $0 if TXST wins by 9+.
- **Edge at fill vs realised:** none (no fills). In 3.4 hours of quoting none of its bids was swept.
  That counts toward its own kill test (fewer than 5 sets filled in 30 days).
- **Second latent defect, still live in P8-08:** the committee asked for a KXRT rules-date guard (KXRT-AVE
  72/77/82/87 settle on Dec 21, the other rungs the Monday after wide release). It was implemented as
  `skip_prefixes: ["KXRT"]` tested with `m.id.startswith(x)`. Market ids are `K:KXRT-…`, so the guard never
  matches. P8-06 held KXRT-AVE, ZER and DUNE quotes in memory at death. P8-08 (same block) still holds
  K:KXRT-AVE-45:Y, K:KXRT-ZER-80:N and K:KXRT-ZER-30:Y as of 05:40 UTC.
- **Mechanism:** a guard that is written down but never fires. Both defects are filters with no test against a
  real market record: the sports guard tested one subject-key shape, and the KXRT guard tested a string the
  engine never produces.
- **The rule:** for every exclusion you add (a series, a prefix, a subject shape), assert in the gate run that it
  removed at least one live market, and print which. A filter that removes nothing on today's frames is either
  unnecessary or broken. Find out which before you seat.

## P1-01
*Exclusive-bucket tail NO (LONGSHOT-001, maker), hash 74f5e9a4efbaef15 (in the graveyard). Seated 12-09 01:56,
retired by the PM 06:20 before the Game Awards ceremony. CRO post-mortem 2026-12-09, from data/fills/2026-12-09.jsonl,
data/accounts/P1-01.json and the pre-retirement ledger commit df152ac (06:17 UTC).*
- **The book:** 30 resting post-only NO bids at 86–95c ($364.84 notional). 29 were KXGAMEAWARDS-26* legs across
  15 categories, and one was KXECONSTATCPIYOY-26NOV-T3.5 (see the second defect). 3 maker fills, all Game Awards legs:
  FS2 ×14 @0.87, STS2 ×13 @0.94, TLOZOOT ×13 @0.92. 13 rejects, all "too many resting orders" (30/30 slots taken first come, first served).
- **What lost:** −$0.80 realised, which reconciles to the ledger. −$0.53 was on price and −$0.27 was taker fees.
  The whole loss is the retirement liquidation, which sold all 40 contracts at the NO bid (0.86/0.93/0.90) through a 4c spread.
  0 settled.
- **Edge at fill vs realised:** quoted edge +2.7c, +1.2c and +1.7c per contract (+1.9c weighted). Realised was −1.9c,
  −1.5c and −2.7c (−2.0c weighted). On these books the spread (4c) was wider than the edge (1–3c), so an early exit
  cost more than the entire edge. A maker NO edge here only exists at settlement.
- **What retirement avoided:** the bot pulled quotes at `exp − 6 h` = Dec 11 09:00 UTC. The ceremony is the evening
  of Dec 10 PT (4:30 pm PT, about Dec 11 00:30 UTC; pre-show winners come earlier), so all 30 bids would have rested through the announcements. `broker.py::_hits` fills a resting
  NO bid at its limit on any YES-taker print at ≥ 1−L. When a winner is announced, its YES lifts to ~99c, which fills our
  NO bid on exactly that leg. The losing legs print the other way and never fill. Expected cost on reveal
  = Σ P(win)·qty·L = **−$27.5 at the bot's own fairs, −$35.0 at market prices**. The PM's −$25–30 estimate checks out,
  and paying $0.80 to avoid it was correct.
- **Mechanism:** the bot's pull clock read Kalshi's dates, and neither date says when the outcome becomes known.
  For KXGAMEAWARDS, `expected_expiration` is Dec 11 15:00 UTC, about 14 h *after* the reveal, and `close_time` is
  **2027-12-11**, a one-year placeholder. So the `m.close − now < min_hours` guard could never fire. On CPI the same
  code was safe only by accident: KXECONSTATCPIYOY closes at 13:29 UTC on Dec 10, one minute before the 08:30 ET release.
  The adverse-move freeze (`fade_move`, `fade_n`) cannot help either: it reacts on the next tick, after the reveal print
  has already filled the bid in full. A resting maker bid that is still up when information is revealed is a free option
  sold to whoever learns first.
- **Second defect, a mandate leak (inherited by the unseated mutant `p1_bucket_tail_no_m1.py`):** the docstring says macro is
  out, and `skip_prefixes` lists `KXCPI`, but Kalshi also lists CPI as `KXECONSTATCPIYOY`, `KXECONSTATCORECPIYOY` and
  `KXECONSTATCPICORE` (category "economics", not skipped). P1-01 rested a CPI YoY NO bid, which is P1-04's mandate in its own
  pod. This is the P8-06 failure again: a prefix filter written against a name, not tested against every series that names the
  same quantity.
- **Fund check, same mechanism (snap 06:11):** among series with exp inside 14 days, eight have a placeholder close at least 7 days
  after exp: KXGAMEAWARDS (+365 d), KXCOSTREV (+102 d), KXEARNINGSMENTIONADBE (+90 d), KXNCAAWV, KXBOXING, KXCS2,
  KXPGATOUR and KXDPWORLDTOUR. The only live exposure is P8-04: 6 NO bids and 5 NO contracts on KXGAMEAWARDS-26BCS. Its
  30 h-before-exp skip cancels them at Dec 10 09:00 UTC, about 15 h before the reveal. It is safe, but only because of a
  margin, not a rule. The mention bots (P1-05, P2-02, P2-03) pull on the call date parsed from the ticker and are safe.
- **The rule:** a resting quote's pull time is set by **when the outcome becomes known**, never by `exp` or `close`. For every
  series a bot can quote, write down the reveal time (the ceremony, release or call) and assert that pull ≤ reveal − buffer
  in the gate run. A bot that cannot find the reveal time for a series must not quote that series. A maker edge
  smaller than the spread is only worth anything if you hold to settlement, so decide before seating whether the book
  holds through the reveal. Liquidating early costs the whole edge.

## P3-01
*Settlement-average maker probe (CRYPTOVOL-002, maker), hash d5666f94ff2ca1a0 (in the graveyard). Seated 12-09 01:56,
retired by the PM 07:11 after 8 settled fills, before its own 40-fill check. CRO post-mortem 2026-12-09, from
data/fills/2026-12-09.jsonl, data/accounts/P3-01.json (fair_ts per subject) and the data-branch commits 9d7cb05..8907071.*
- **The book:** one post-only bid of 10 contracts on 1–2 near-the-money strikes for each hourly KXBTCD/KXETHD event,
  posted when tau ∈ [240, 360] s. The fair was Kalshi's own mid sharpened by k = √(τ/(τ−40)) for the 60-second BRTI
  average. 8 maker fills across 5 hourly closes (22:00, 23:00, 00:00, 01:00 and 02:00 ET), $64.80 notional. 7 of the 8
  bought the favourite at 64–92c, and the eighth was ETH ≥1420 YES at 50c. Every fill was the full 10 lots, so the
  whole quote was taken each time. 0 fees: these series charge no maker fee.
- **What lost:** −$44.80 realised, which reconciles to the ledger (`real` −44.8, `n_wins` 2/8). By event:
  −8.80, −9.10, −5.50, −8.30, −13.10, so all 5 events lost. Corrections to the PM's write-up
  (`research/notes/averaging-window-pickoff.md`): the loss is −$44.80, not −$42.61. The pull was at τ < 240 s
  (`tau_lo`, the ":75 fix"), not at τ < 120 s; the docstring is stale.
- **Edge at fill vs realised:** quoted edge +1.5c to +2.6c (+1.96c per contract, `edge_sum` 1.57 over 80). Realised was −56c
  per contract. At its own fairs the bot expected 6.64 wins and got 2 (Poisson-binomial P(≤2) ≈ 0.0001 if the fills were
  independent; they cluster in 5 events, so the honest statement is 5/5 events lost).
- **Mechanism, timed from the ledger:** in every case the fill was booked exactly 120 s after the tick that posted the
  quote (fair_ts → fill ts: τ 325→205, 272→152, 319→199, 247→127, 300→180). The τ values 127–205 s are when the
  next tick *booked* the fill, not when the hitting print happened. The engine stamps an order with the tick's start
  time (`now`, before the snapshot fetch, `runner.py` `snap["ts"] = now`). It fills that order at the next tick from
  every print with ts > o.ts, and that tape is fetched *after* the next tick's `now`. It also runs `process_resting`
  before the strategy gets its chance to cancel. So a quote is exposed from the posting tick's start until the next
  tick's tape fetch: about 120 s plus up to ~90 s of fetch time, roughly **210 s, not the 120 s the code assumed**. The
  `tau_lo` comment ("≥ 2 ticks so no bid can rest into the averaging minute") was therefore false by design. The 01:00
  bid (posted at τ 247) was exposed to about τ 37, which is inside the averaging minute. The other four stopped
  between τ ≈ 60 and 115. Even those were hopeless. With τ ≈ 300 s left, the standard deviation of a strike's fair
  value over a 210 s exposure is **17–39c** (computed for each of the 8 fills from z, τ and the 60 s average). The edge
  was 2c. A static bid at the touch is hit when spot (BRTI, public, moving first) carries the strike away from the
  bid's side. Almost every taker who sells the favourite at the bid has already seen that move. The averaging
  edge is real but second-order. It is about 10–20× smaller than the move of the fair value during one exposure.
- **Fund check (all maker buy fills on hourly crypto ladders, 12-09):** no other bot filled within 10 min of a
  close. The nearest is P3-04, one fill at τ 893 s. The exposure-window error (tick start → next tape fetch) applies to every
  maker in the fund. It only matters where the fair value can move by more than the edge in about 3.5 min: hourly crypto/index
  ladders near the close, sports in-play, and any reveal (see P1-01).
- **The rule:** a resting quote is exposed from its tick's start to the *next tick's tape fetch*: about tick gap + 90 s,
  and longer when ticks stretch. It is not exposed only until your next cancel. Before seating a maker, compute the
  standard deviation of your own fair value over that window, at the worst τ you quote, and require edge > that
  standard deviation (or a fair that re-quotes faster than the underlying moves, which this engine cannot do). If the
  answer is "the edge is 2c and the fair moves 20c", the book is an option sold to the takers, and no sample size
  will make it profitable. Measure contract-term effects such as averaging from snapshots, not with fills that are
  selected on the outcome.

## P6-01
*Alt-line band maker (SPORTS-003, maker), hash 153e768ae8919162 (in the graveyard). Seated 12-09 01:56, retired by the
PM 09:00 and replaced by its m1 (P6-08). CRO post-mortem 2026-12-09, from data/accounts/P6-01.json, data/fund/graveyard.json
and a replay of the bot's own `build`/`quotes_for` on the 14 ledger snapshots taken while it was seated (data/snaps/2026-12-09, 02:07–08:45).*
- **The book:** post-only YES bids and NO bids (= YES offers) on maker-fee-free alt-spread and alt-total rungs: NCAA women's
  spreads and totals, NCAA men's 1H totals, NHL, NFL/NBA 1H. 10 lots per quote, at most 8 rungs per tick. In 7.1 hours
  (209 ticks) it posted 431 orders. **0 fills, $0 P&L, $0 fees.** The retire note says "0 fills in 8 days". That is wrong:
  the bot was live for 7.1 hours. The 8 days probably count from the 12-02 gate SHIP, and no live quote existed then.
- **What lost:** nothing on the ledger. It cost a seat and a day of the pod's sample. The thesis (alt-line takers pay the
  spread to a maker inside the no-arbitrage band) was never tested, because no taker could reach the quotes.
- **Edge at fill vs realised:** none (no fills). The replay shows where the quotes sat. Of 112 rung-quotes the bot would have
  picked (top 8 per snapshot), 64% were on rungs with a 30c+ spread. Their median quote was **0.54 bid / 0.98 ask around a
  median fair of 0.74**, so each side sat about 20c from its own fair. Example: MICHRUTG 1H totals, 08:14 and 08:45. Every rung
  showed the same 0.54–0.56 / 0.99 liquidity template. The bot bid 0.56/0.57 and offered 0.98 on Over 67.5/69.5 (its fair
  0.775/0.768). The full-game total was 162 at 0.53/0.54. A rough 1H ≈ 0.47 × full game, σ ≈ 9.5 pts (my estimate, not a market
  price) puts those rungs near 0.76–0.82. That is 20–25c above the bid. Nobody sells there.
- **Mechanism, three parts that compound:**
  1. *The price was set by the touch, not by the fair.* `bid = min(yb + tick, fair − edge)` and `ask = max(ya − tick,
     fair + edge)`. The fair could only make a quote *less* aggressive. It could never move it more than one tick inside the
     displayed book. Join+1 is a fine rule on an informative 3–6c book. On a 0.55/0.99 template it copies the template.
     90% of candidate bids (205/227) and 91% of asks (170/187) were exactly one tick inside the touch.
  2. *Ranking by widest spread selected the templates.* `plans.sort()` on −(ya − yb) with `max_rungs: 8` sent the budget
     to the widest books first. Those are the rungs with no information and no flow. On informative rungs (spread ≤ 15c)
     the same rule left quotes a median 3.8c from a probit value (1/spread-weighted, other informative rungs of the same ladder). Those quotes were tradable, and
     they were the ones ranked out.
  3. *The fair came from the templates too.* Fair = linear interpolation of the neighbouring rungs' mids. 123 of 263
     candidate quotes (47%) sat on ladders with no rung tighter than 15c, so the "fair" was the template mid (~0.77)
     whatever the game. Where an informative fit existed, fair and value agreed (mean |gap| 2.6c), so the interpolation
     was not the main bug. The inputs were.
  In the 30 min after a selected quote, its market printed in only 2 of 112 cases. Both prints were strictly between
  our bid and ask, so someone else was quoting inside us. None printed at or through our level.
- **Fund check, same pattern (12-09 09:10):** P2-05 (`p2_wx_ladder`) also prices `min(yb + imp, fair − offset)`. It quotes
  weather ladders, which are informative, and it has 5 fills, so it is not starved today. It would starve the same way on a
  template book. P4-07 deliberately quotes at the touch or worse and has 10 fills. P6-08 (the m1) prices from `fair ± edge`
  with no touch cap, and fits only informative rungs. That removes all three parts above. Its risk is now the fair's
  error, which the PM sized the edge for (leave-one-out 2.4c, >4c in 15% of cases).
- **The rule:** a maker's price comes from its fair, and the touch is only a bound (never cross it, never post-only into it).
  Before seating a maker, replay its quote function on real snapshots. For each quote, print the distance to an independent
  value and to the last trade. If the quotes sit 10c+ from value, the bot is not making a market. It is waiting for a
  mistake, and the gate cannot tell you how often one comes. Never rank or size by displayed spread. The widest books on
  Kalshi are liquidity templates with no information and no takers.

## P2-02
*Mention LP-inside maker (NEWLIST-001 + MAKER-003, maker), hash ecefe8af6d45b532 (in the graveyard). Seated 12-09 01:56,
retired by the PM 11:36. CRO post-mortem 2026-12-09, from data/accounts/P2-02.json at each of its 109 data-branch commits
(01:56–11:42), the 20 engine snaps of 12-09, and a rerun of the PM's `pods/P2/research/replay_p202_p203.py` (30 snaps).*
- **The book:** post-only quotes 1–2c inside the liquidity provider's band on KXEARNINGSMENTION strikes (maker-fee-free),
  leaning short YES (fair = mid − 1c, mid − 2c on "N+ times" strikes). A strike was eligible only if vol24 < 4, spread ≥ 5c,
  one side ≥ 50 lots, mid in 10–90c, and the call was 0–6 days away. In 9.7 hours it posted **18 orders on 5 strikes. It got
  0 fills, $0 P&L, $0 fees.** Every live order was a YES offer (a NO bid). A YES bid needs `yb + tick ≤ mid − 3c`, so a spread
  of 8c or more, and no live book met that. The book was mostly one order: a 7-lot NO bid at 0.84–0.85 on COST "GOYT" (YES offer
  0.15–0.16). It rested from about 02:07 to 11:36 on a strike whose lifetime volume was 5.72 contracts and did not change once in 20 snaps.
- **What lost:** nothing on the ledger. It cost a seat, $1,250 of allocation and 9.7 hours of the pod's sample. The thesis is that
  YES-optimistic takers lift a paid LP's quote on strikes nobody watches. It was never tested.
- **Edge at fill vs realised:** none (no fills). The quoted edge was +1–3c against its own fair. That fair is the touch's mid less
  a constant (replay: fair − mid = −1.0c on 35/35 quotes), so the edge was circular and measured nothing.
- **Mechanism: the universe was defined by the absence of takers, so a taker's arrival removed the strike.** Three rules
  in the code each fire on flow and switch the bot off:
  1. *vol24 < 4 (line 84).* A strike leaves the universe after its first 4 contracts of the day. It stays out for 24 h.
     Replay: 26 of 7,402 two-sided mention book-observations (0.35%) were eligible. The first gate that failed was vol24 on
     5,059 (68%). There were at most 2 eligible strikes at any tick.
  2. *Big-print pull (lines 115–116).* A print of 50+ lots on a quoted strike pulls it for 30 ticks.
  3. *Mid-move pull (lines 124–126).* A 3c move in the LP's mid pulls the whole call.
  The day's one taker event in its universe shows how these rules combine. COST "AUTO" traded about 104 contracts between the 03:08 and
  03:38 snaps (lifetime vol 601.9 → 706.3, last 0.22 → 0.25). Before the print the book was 0.18/0.22 with 6 × 1 lots, which fails
  the 50-lot test, so the bot was not quoting. After the print the LP refilled 100 lots and the strike became eligible
  (vol24 still read 2.0 at 03:38). The bot posted 2 orders (oids 7–8), and the next tick pulled AUTO to tick 46. The pull key is the
  market id, and with no fills only the big-print rule writes that key. By 04:09 vol24 read 106.4, so the strike was out for the day.
  So the bot could only fill on a strike's first taker of the day. It had to be quoting already when that taker arrived. It
  saw one such taker in 9.7 hours and was not quoting it. Its kill line needs 20 fills in 30 days. Its own universe could not
  produce that.
  Compare P2-03 on the same mention books, ranked by vol24: 514 replay quotes on 37 markets, 62/480 next-snap windows printed,
  19 live fills. P2-02 got 0/32 windows.
- **Corrections to the PM's retire note** (the retirement itself is sound):
  - (a) "Eligibility IS the template test" is wrong. Under the P6-01 definition (spread ≥ 15c, e.g. 0.55/0.99) these books were not templates. They were
    4–9c wide (replay p50 9c), and the PM's own script classes all 35 quotes as `dead` (vol24 < 4), not `template`. The defect
    is no flow, not uninformative prices. A 6c book with a 100-lot LP can be a fair price that nobody trades.
  - (b) "Ranked by widest spread (line 128)" did not matter. The sort is by call date, then spread. With `max_strikes` 12 and at
    most 2 eligible strikes, the ranking never dropped a strike.
- **Fund check (12-09 11:50):** three live makers also select on the absence of flow, and none has posted an order since
  seating (`oid` 0 in data/accounts): P6-05 and P6-07 (`p6_newrung_prop_maker[_m1]`: lifetime vol < 250 or listed in the last
  24 h; P6-07 also keys candidates on −(ya − yb), lines 165/167, which is P6-01's part 2), and P8-05 (`p8_newlist_maker`: new or
  vol == 0). Their code paths differ, and 0 orders can have other causes. Their PMs should run the count below before W51.
- **The rule:** a maker's eligibility filter must not be a filter on the absence of takers. Before seating, use snapshots to count
  (i) the prints that happened on a market *while it was in the bot's universe* and (ii) how many of those reached the bot's
  quote price. Divide by the window and compare with the thesis's fill floor. If a cap on vol24 or lifetime volume, an "untraded" flag or a
  print-triggered pull ejects a market on its first trade, the fill rate is bounded by first-trades-per-day. Compute
  that bound. If it is below the kill line's floor, the bot cannot pass its own test, and no amount of waiting will change that.

## P6-05
*New prop rung sibling-fair maker (NEWLIST-001, maker), hash 6a0dfdd18f084e3f (in the graveyard). Seated 12-09 01:56,
retired by the PM 13:11 as redundant with its m1 P6-07. CRO post-mortem 2026-12-09, from data/accounts/P6-05.json,
data/fund/graveyard.json, a rerun of both bots' real `start_of`/`ladders`/`on_tick` (default params, as on the roster) on all
34 ledger snapshots (12-02 00:09–04:45, 12-09 01:36–13:21), and the rules of KXNBAPTS-26DEC08SASMEM-SASVWEMBANYAMA1-25
(Kalshi public `get_market`). Replay: `research/notes/cro_p605_window_replay.py`.*
- **The book:** post-only 10-lot YES or NO bids, one tick inside the liquidity template, on player-prop rungs (NBA PTS/REB/AST/3PT,
  NFL yards, NHL points, WNBA) that were listed in the last 24 h or have lifetime volume < 250. The price is a leave-one-out probit
  fit of the same player's sibling rungs, clipped to the monotone band, with ≥ 1c edge after fees. Quoting stops 30 min before
  an *estimated* tip. Live 11.2 h: **0 orders (`oid` 0), 0 fills, $0 P&L, $0 fees.**
- **What lost:** nothing on the ledger. It cost a seat, a $2,500 rookie allocation and 11.2 hours.
- **Edge at fill vs realised:** none (no fills). In replay, all 7 of its quotes in the fund's history were on one game (Dec 1
  MIN–POR, 3 distinct rungs), with 1.8–3.1c of edge against its own sibling fair. Four of the seven were NO bids at 0.95 on a
  0.03/0.06 longshot (fair 0.02).
- **Why 0 live orders: timing, the same for P6-07.** From 02:07 to 13:21 every snapshot held 0 in-window rungs for *both* bots.
  The Dec 8 slate had tipped, and the Dec 10 props were not listed yet. The only rungs were 1–2 KC–CIN NFL rungs, more than 3
  days out and below `min_rungs` 4. So the live record says nothing about the thesis. The defect below is why the bot was
  the wrong one to keep.
- **Mechanism: a fallback estimate silently overrode the primary one.** `start_of` (lines 81–90) returns
  `min(exp − 7 h, close − 48 h)`. The PARAMS comment says the exp branch is "used only when close − 48 h is unknown", but `min()`
  makes it bind whenever `exp − tip < 7 h`. Kalshi's rule gives the primary exactly: "If the game is postponed but begins within
  48 hours of its originally scheduled start time, the market will remain open". So `close − 48 h` *is* the scheduled tip. In
  the snapshots `exp − tip` was 3 h on every Dec 8 event, and 3 h or 6 h on Dec 1 events (two expected-expiration values inside
  one event). The exp branch bound on **7,309 of 7,309 rung-observations (100%)**. The bot stopped at tip − 4.5 h on 3 h-lag
  rungs and at tip − 1.5 h on 6 h-lag rungs. Replay totals vs P6-07: in-window rung-observations 302 vs 1,105, ladders 39 vs
  152, orders 7 vs 24. At the 12-09 01:36 snap P6-07 had 35 ladders and 11 quotes on SAS–MEM (tip 02:30). P6-05 had 0, because
  its SAS–MEM stop had been 22:00 the evening before. The hours it gave away are the ones that trade: the Wembanyama 25+ rung
  did 58,816 of its 59,734 lifetime contracts in its final 24 h. The snapshots cannot split that into pre-tip and in-game volume.
- **Why the gate and committee missed it:** the bot quoted *something*. All 7 historical quotes came from MIN–POR's 6 h-lag
  rungs, where `exp − 7 h` lands 1 h before tip. That lucky sample produced orders, and nobody asked which branch of the
  estimator produced them. Nobody printed in-window markets by hours-to-tip.
- **On the PM's retire note** (sound): "strict subset at identical prices" holds in the data. In all 34 snaps, P6-05's in-window
  set ⊆ P6-07's, and 7/7 of its orders appear unchanged in P6-07's order set. In theory there are two exceptions: P6-05 admits
  a rung up to 4 h earlier at the 3-day horizon, and P6-07's larger pool can push a P6-05 rung out of the `max_rungs` 8 cut.
  Neither occurred (`too_far` 33 vs 33). The "1 print window, 0 reached" figures are the PM's and were not re-checked here.
- **Watch item for P6-07:** the m1 fixed a parameter (7.0 → 3.0), not the logic. On Dec 8 events `exp − 3 h` = `close − 48 h`
  exactly, so the bind is a tie. `min()` still caps the stop at the true tip whenever `close − exp ≥ 1 d`, which held on 100%
  of rungs in sample. If a series ever lists props without the 48 h window, the exp branch alone governs. Then a 6 h-lag rung
  would quote 3 h *into the game*. The PM should make the condition explicit (primary when present; skip the rung otherwise).
- **The rule:** when code combines a primary estimate with a fallback, write `primary if known else fallback`. Never take a min
  or max of the two. A time window must come from the contract's rules (here, the 48 h postponement clause), not from a lag tuned
  until the replay quotes. Before seating anything with a time window, use snapshots to print (i) which branch bound, per series,
  and (ii) in-window markets by hours-to-event. A replay that "produces some quotes" can be a lucky subsample, and it does not
  validate the window.

## P8-01
*Bracket vs threshold lock (STRUCTARB-002, quant taker), hash 0f04fa6690c82941 (in the graveyard). Seated 12-09 01:56 as a
rookie ($1,250), retired by the PM 18:32 as superseded by its m1 P8-09. CRO post-mortem 2026-12-09, from data/fills (all 67
P8-01 fills), data/accounts/P8-01.json, engine/broker.py `_taker`/`levels`, engine/fetch.py, and a same-tick comparison of the
34 slow-tick summaries (data/snaps) with the depth books the recorder kept for those ticks (data/episodes). Script:
`research/notes/cro_p801_partial_sets.py`.*
- **The book:** three-leg taker locks on one number listed twice: a KXBTC/KXETH hourly bracket against two KXBTCD/KXETHD
  thresholds at its floor and cap (`bracket + above(cap) − above(floor)`). All three orders in one tick at limit = the summary
  quote, size `min(max_qty 250, ½ × summary size of every leg)`; a set left uneven is evened out at the bid next tick.
  Live 16.6 h: 17 sets, 67 fills, **realised −$40.34 after $32.60 fees**.
- **What lost:** **10 of 17 sets were partial, not 5.** The PM's count starts at 14:44; partials also hit at 02:40, 03:53,
  08:43 (two) and 12:53. In 10/10 the missing leg is the bracket; in the 7 full sets the bracket filled every time. The
  ledger splits cleanly: 7 full sets **+$23.73** (each paid its locked amount); 10 partial sets **−$64.07**. Nine of the
  partials were small (4–93 lots) and netted +$3.50 after even-out. One did all the damage: **16:53 KXETHD-26DEC0912,
  250 lots** (max_qty), T1509.99 YES @0.44 + T1504.99 NO @0.11, bracket B1507 missing, sold 2 min later at 0.30 / 0.02,
  **−$67.57**.
- **Edge at fill vs realised:** the bot booked +2.5c/contract of edge at fill (`edge_sum` 40.07 over 1,573). It realised
  −2.6c/contract. Full sets did exactly what the identity promised. The whole gap is the partials.
- **Mechanism (verified, not only inferred):** a fast tick re-quotes the whole universe first (`fetch_light`). Only then
  does it fetch top-5 depth `lv` for markets any bot holds, rests in or watches (P3's bracket makers watch the crypto
  brackets). The broker fills from `lv` when it exists. The strategy priced from the summary. When the depth ask is above the
  summary ask, `_taker` hits `px > limit` and `break`s: no fill, no reject, and the strategy never knows. The same-tick
  check shows how often the two sources disagree: on 461 hourly-bracket observations within 1 h of close, **the depth
  ask was worse than the summary ask on 36% of quotes** (299/831; 1c on 141, 2c on 63, ≥3c on 95). Every one of those
  is a silent miss for a leg priced 1–6c inside its own fair. The reverse shows in the fills: at 12:42 the B49250 YES leg
  walked four depth levels, 0.12→0.15, *under* a summary limit of 0.15.
- **Why the missing leg is the expensive one:** without the bracket, the two threshold legs are a short (or long) of
  exactly that bracket. The bracket leg's ask rose between the two fetches because the underlying moved against that pair: into the bracket
  for a YES-bracket set, out of it for a NO-bracket set. So the leg misses precisely when the remaining pair is losing. That is adverse selection built into the plumbing. The 16:53 set
  shows it: ETH moved into 1505–1510, and both threshold legs fell together.
- **The m1 (P8-09) fixes the miss but opens a worse hole (watch item).** Pricing the bracket from depth while the
  thresholds stay on the older summary means one set is priced from two vintages. On the 34 slow ticks (3,416
  bracket/threshold triples): **summary-only shows 4 gross gaps ≥3c; the broker view (depth where attached) shows 27, all 27
  mixed-vintage** (bracket on depth, thresholds on summary); the 105 triples with all three legs on depth show **0**.
  The new "locks" are the clock: a fresh bracket against threshold quotes tens of seconds old, which the paper broker then
  fills at the stale summary. That P&L would not exist live. Treat any P8-09 profit from a set whose legs were not all on
  depth as unproven. The fix is the PM's own fallback: `ctx.watch` the candidate thresholds a tick ahead, and trade a set only when
  every leg carries `lv` from the same fetch.
- **Caveats:** the snaps and episodes are slow ticks only, so the 16:53 tick itself cannot be replayed. The nearest steps
  show B1507 summary-only at 16:24 and on depth at 16:55. 02:40's B47250 shows no depth on either neighbouring step, so its
  miss is unexplained. `rej` is 2 (the last an averaging-down block; neither can be placed on a set), so at most 2 of the 10 misses were gate rejects.
- **The rule:** price every leg of a multi-leg set from **one book vintage, the one the broker fills from**: all legs on
  depth (watch them a tick ahead) or no trade. A gap that appears only across two quote sources is time, not
  mispricing. Size every set as if one leg will miss, too: the worst naked pair (here 250 lots ≈ $140 at risk)
  must be a directional bet you would make on purpose.

## P3-02
*Ladder favourite maker (LONGSHOT-004, quant), hash b8ade8f3974a01e3 (in the graveyard). Seated 12-09 01:54 as a Rookie
($2,500), retired by the PM at 19:11, liquidated by the engine at 19:13. CRO post-mortem 2026-12-09, from
data/fills/2026-12-09.jsonl, data/accounts/P3-02.json, the 18:56 snapshot and the PM's replay (re-run by the CRO).*
- **The book:** a post-only bid that joins the best bid on the 75–87c favourite side of KXBTCD/KXETHD/KXINXU/KXNASDAQ100U
  threshold strikes 3 h–7 d from close, held to settlement. 17 entries, 368 lots, $317.41 notional, over 8 underlying-closes
  (BTC and ETH Dec 9 and Dec 11, SPX and NDX at 10:00 and 16:00 ET Dec 9). The fills were all at 85–87c and all makers, with 0 fees.
- **What lost:** −$83.90 realised, which reconciles to the ledger (`real` −83.9, 3 settled, 1 win). By position, the
  **index rungs lost −$67.53 on 153 lots (7 positions, −44c/lot)**, and the crypto rungs lost −$16.37 on 215 lots
  (10 positions, −7.6c/lot). The worst losses were NDX 10:00 ≥26,800 NO settled at 0 (−$19.14) and the three SPX 16:00 rungs
  ≥7,195/7,200/7,205 YES (−$35.58 between them, 87 lots, one bet 5 points apart). All $3.70 of fees came from the
  retirement liquidation.
- **Edge at fill vs realised:** every fill logged +1.21c to +1.25c. Realised was −22.8c per contract. The markout is
  the cleaner measure because only 3 fills settled. The CRO re-ran `pods/P3/research/replay_p302.py`, which values each fill
  against a leave-one-out probit through the other rungs: at +60 min, local value − price = **−2.5c mean, −2.5c median,
  11/15 negative**. The global fit gives −5.0c, 14/15. The favourite-side book mid gives −2.5c median, 11/17. The PM's figures check out.
- **Mechanism 1: the fair was the price.** `fair_side = bid × 1.019 − 0.004`, so edge = 0.019 × bid − 0.004, which is
  1.03–1.25c everywhere in the 75–87c band. `min_edge` (0.8c) can never bind. The logged edge is a constant, not a
  measurement. Fills tell you nothing about whether a given quote was good. The bot's only information was a
  spot+vol lognormal **veto**, and it existed only for crypto (`veto_margin` 0). **Index strikes had no veto at all** ("no
  index level feed exists"). They took 42% of the lots and 80% of the loss.
- **Mechanism 2: who sells you the favourite at your bid.** A resting favourite bid is hit by a taker who sells the
  favourite, that is, who buys the underdog. On a threshold ladder, those takers are mostly the ones who have already seen the
  underlying (BTC spot, or ES/NQ futures that trade through the night) move toward the strike. So the fill selects the moment
  the favourite has just become less likely. Index quotes rested pre-market (fills at 04:39, 08:37 and 10:22 UTC on 10:00 ET
  closes) against a futures market that was already moving. The expected value is the half-spread (+0.3c by the PM's replay) minus
  about 2.5c of adverse selection, which is negative by construction, whatever the outcome luck.
- **Mechanism 3: the book was a short strangle.** On each underlying-close, it bought the favourite on *both* wings. BTC Dec 9
  was YES ≥45.5k and NO ≥49.0k/49.25k/49.5k. BTC Dec 11 was YES ≥43–44k and NO ≥51k. So a trend pays the near wing
  55–82c a lot, and the far wing earns 8–14c. Adjacent rungs of one close are one bet. The engine's subject cap sized them as one
  bet, but the bot still put 87 of its 368 lots on three SPX rungs 5 points apart.
- **Retirement timing (not the cause, recorded so the number is read right):** at the 18:56 snapshot the book marked
  −$62.86 at the bid (index −$35.17, crypto −$27.69). The engine liquidated at 19:13 into a sharp risk-off move.
  The bot's own spot log shows BTC at 50,893 → 49,662 between 18:56 and 19:09. The SPX 16:00 rungs went 0.73–0.78 bid → 0.43–0.51.
  The BTC drop *helped* the NO ≥49k wing. Liquidation is at the bid, which is the mark, so retiring cost only the $3.70 taker
  fee plus whatever value lay between the bid and the outcome.
- **The PM's override was right, and why:** the pre-registered "retire after 30 settled fills if mean(outcome − fill) < 0" test has SE
  ≈ √(0.86 × 0.14 / 30) ≈ 6.3c at 86c fills. It is less powerful still when 3 rungs settle on one print. So it would have been decided by luck
  against a true edge of about −2c. A markout against an independent value has far lower variance. It is the right kill test
  for a maker whose fair carries no information.
- **Fund check (watch items, not findings):** P1-03 (`p1_fav_maker`, the same LONGSHOT-004) also sets
  `fair_s = bid × (1 + ret)`. It excludes underlying-driven and futures-driven series, which removes mechanism 2's worst
  case, but its logged edge is just as constant. It has 1 fill. P5-04 and its m1 P5-07 (`fair = ymid × (1 − premium)`) are the same shape. Each of
  these needs an independent-value markout before its fill count means anything.
- **The rule:** if your `fair` is a function of the price you pay, you have no fair. Your edge is the half-spread
  minus adverse selection, and only a markout against an *independent* value (other rungs, the underlying, a model) can
  measure it. Before seating such a maker, either give it an information-bearing filter on **every** series it quotes,
  or keep it off markets whose underlying trades elsewhere while your bid rests (crypto spot, index futures overnight).
  Count adjacent rungs of one close as one position when you size the tail. Kill it on markout, not on a settled-fill
  count that luck decides.

## P1-03
*Short-dated favourite maker (LONGSHOT-004, quant), hash 6dd4f8837c72510a (in the graveyard). Seated 12-09 01:56 as a
Rookie ($2,500), retired by the PM at 19:55 under the P3-02 rule, liquidated by the engine at 19:57. CRO post-mortem
2026-12-09, from data/fills/2026-12-09.jsonl, data/accounts/P1-03.json, the 06:42–19:57 snapshots, the PM's markout
(pods/P1/audits/2026-12-09-markouts.md), Kalshi's public market record and NVIDIA's SEC filings (sources at the end).*
- **The book:** a post-only bid that joins the best bid on whichever side of an "economics"/"finance" market sits at
  75–87c, settling 2 h–7 d out, held to settlement, with `fair_s = bid × 1.019`. In 18 h it quoted 9 markets: jobless
  claims Dec 10 (2), SNB Dec 10 (2), TSA daily Dec 8 (2), TSA weekly, core CPI Nov (KXECONSTATCORECPIYOY), and
  KXNVDA10Q-Q32027-10DEC26 ("Will NVIDIA file its Q3 FY2027 10-Q before Dec 10, 2026?"). It got one fill:
  **15 YES @ 82c, maker, 16:29:09 UTC**, logged fair 0.8356 (edge +1.56c).
- **What lost:** liquidated 15 @ 66c as taker (fee $0.24): **−$2.64 realised**, −17.6c per lot. That reconciles to the
  ledger (`real` −2.64, fees 0.24, 1 fill, 1 closed, 0 settled). Small money, but the loss is a clean specimen.
- **Edge at fill vs realised:** +1.56c logged, a constant of the price (LESSONS P3-02). Mid markout −6c at 30 m, −13c at
  19:27 (PM's script, hand-checked by the PM). Exit −16c before fees. No settlement yet (see below).
- **Mechanism 1: the decisive clock was not the close.** The market closes Dec 16 15:00 UTC, so `min_hours`/`max_days`
  saw 7 days. But its rules settle it on "the official filing date on SEC EDGAR" being before Dec 10, so the outcome
  was fixed on **Dec 9 itself**: EDGAR dates a filing made after 17:30 ET to the next business day, so the real cutoff
  was about 22:30 UTC, six hours after the fill. NVIDIA reported Q3 on Nov 17 by 8-K ("10-Q to follow in the coming
  weeks"), missed the Dec 4 deadline and filed an **NT 10-Q at 16:45 ET Dec 4** (board investigation of the CEO,
  material weaknesses, a review of Taiwan shipments of controlled products), taking Rule 12b-25's five days to Dec 9.
  So on deadline day, every hour with no filing is evidence for NO: with no news the YES price drifts down, and a
  resting bid in a falling book fills as a matter of course. The TSA daily rungs it quoted at 09:46 UTC are the same
  class in a purer form: the Dec 8 count was fixed at midnight and only its publication (~14:30 UTC) remained. That
  quote did not fill, and its YES settled YES; that was luck, not design.
- **Mechanism 2: the band caught a news price, not a favourite.** The favourite-longshot evidence behind LONGSHOT-004
  is about a price that sits at 75–87c while the uncertainty resolves later. This book was a running estimate of one
  corporate event. It was listed Dec 8 22:00 UTC, then went 0.62/0.71 (06:42) → 0.55/0.63 (10:17) → 0.79/0.85 (13:51)
  → 0.93/0.95 (14:52) → 0.92/0.94 (15:53) → **0.82/0.84 (16:24; filled 16:29)** → 0.71/0.81 (17:25) → 0.66/0.71 (19:57),
  and Kalshi showed 0.71/0.75 at 20:09. It crossed the band four times in seven hours. 7,989 of its 8,189 lifetime
  contracts traded in the last 24 h. The bot joined the bid 5 minutes into a 10c fall, which is exactly when a seller
  who reads EDGAR and the news wires sells to a bid that reads neither. The `cats` filter trusted Kalshi's
  label "finance" as a stand-in for the categories where the slope was measured. It admitted a single-company
  deadline market whose price is set by news.
- **Mechanism 3: no fair, and the independent value was free.** The P3-02 rule again: `fair = bid × 1.019` cannot say
  that 82c was too high. Here an independent value existed, was public and cost nothing (the EDGAR filing index plus
  the NT 10-Q). The PM's markout correctly found "none in the snapshots": it was outside the ledger, not outside reach.
- **Secondary (design leak, no loss):** the committee's rule "never hold the same release as LONGSHOT-003" was
  enforced by ticker prefix (`KXCPI`). That misses **KXECONSTATCORECPIYOY** and **KXUSGASCPI**, which are the same Dec 10
  CPI print on which P1-04 holds 26 NO lots of KXCPIYOY-26NOV-T3.8. P1-03 had a reference quote on core-CPI T3.0 NO at
  ~80c. A prefix list is not a release list.
- **The kill test could not have fired.** The thesis is wrong "after ≥300 settled fills across ≥50 subjects". The bot
  made 1 fill in 18 h, so at that rate the test would take years. A kill test the fund cannot reach is no kill test.
- **Retirement timing (so the number is read right):** liquidated at 66c about 2.5 h before the EDGAR cutoff, with
  the market at 0.66/0.71. At the time of writing the outcome is unknown. Holding was a −$12.30 / +$2.70 bet at
  about 70/30. Exiting at the bid cost about $0.62 against the mid (half-spread plus fee). It was a risk decision, not
  a call on the outcome, and it would be right whichever way NVIDIA files.
- **The PM's call was right**, and so was its restraint: "one fill, not evidence of the mechanism" is true of the
  markout alone. The filing record (NT 10-Q on Dec 4, deadline Dec 9) supplies the mechanism that one markout
  could not.
- **Fund check (watch items, not findings):** P8-08 (`p8_sweep_maker_m1`) rests boundary bids on
  KXJOBLESSCLAIMS-26DEC10, KXCPI/KXCPIYOY-26NOV, KXTSAD-26DEC09 and KXTSAW-26DEC13. A sweep at a scheduled print
  comes from informed takers, and the hedge leg's book moves in the same second. P8's PM should confirm the bot pulls
  quotes before each release or publication time. P2-04 (`p2_tsa_ladder`) is the model: it stops quoting a TSA daily
  ladder hours before the count is fixed.
- **The rule:** before you rest a bid, know **when the answer becomes knowable**, not when the contract closes. If the
  outcome is fixed or published on a public clock before close (a filing deadline, a count already taken and
  awaiting publication, a scheduled release), either price it from that source or stop quoting before that clock.
  Never let `close` stand in for decision time. Exclude by release or subject, not by ticker prefix. A
  favourite-longshot premium is a property of stable prices, and a market that crosses your band four times
  in a day is not one.
- Sources: [StockTitan, NT 10-Q 12-04 16:45 ET](https://www.stocktitan.net/articles/nvidia-late-10-q-material-weaknesses-december-2026);
  [Stock Analysis, NT 10-Q and reasons](https://stockanalysis.com/news/nvidia-delays-10-q-material-weaknesses/);
  [sec-api.io, Q3 FY2027 8-K of 11-17 ("10-Q to follow")](https://sec-api.io/insights/nvidia-nvda-q3-fy2027-earnings-revenue-115-8bn-data-center-107-6bn-q4-outlook-130-0bn-sec-filing-analysis);
  Kalshi `get_market` KXNVDA10Q-Q32027-10DEC26 and KXTSAD-26DEC08-T1800000 (rules, 20:09 UTC).

## P6-07
*New prop rung sibling-fair maker m1 (NEWLIST-001, maker), hash c87af3877ae29f2c (in the graveyard). Seated 12-09 04:38 UTC as
the W50 mutant of P6-05, retired by the PM 22:12 after its first fill. CRO post-mortem 2026-12-09 22:30 UTC, from
data/accounts/P6-07.json (incl. the bot's own `mem.mid` ladders at its last tick), data/fills/2026-12-09.jsonl, snapshots
12-09 20:28/20:58/21:29/21:59, a rerun of the bot's own `probit_fit` leave-one-out on the 11 stored KXNBA3PT ladders, and the
PM's audit `pods/P6/research/2026-12-09-prop-ladder-fit-audit.md`.*
- **The book:** post-only 10-lot YES or NO bids one tick inside the liquidity template on new or untraded NBA/NFL/NHL/WNBA
  player-prop rungs. The fair was a 1/spread-weighted probit-linear fit, z(k) = a + b·k, of the same player's other rungs,
  clipped to the monotone band. It needed ≥ 1c edge after fees. Live 17.6 h. It sat idle until the Dec 10 props listed at
  ~20:20Z, then had about 15 resting orders.
- **What lost:** one fill. At 21:09:32Z it bought 10 NO on `KXNBA3PT-26DEC10CHIORL-CHIIOKORO35-1` (Isaac Okoro 1+ threes) at
  0.39, maker, $0 fee. That is selling YES at 0.61. The PM liquidated at 22:12:46 at the NO bid 0.33, taker fee $0.16.
  Ledger: **realised −$0.76** (−$0.60 price, −$0.16 fee), n_fills 1. One subject: the CHI–ORL Okoro 3PT ladder.
- **Edge at fill vs realised:** the fill claimed fair (YES) 0.464, an "edge" of **+14.6c**/contract. The rung was a zero-volume
  template before the fill (absent from the 20:28 and 20:58 snaps). By 21:29 it had printed 21 lots, last 0.64, book 0.60/0.67.
  At 21:59 the book was 0.62/0.67. Markout against the mid was **−2.5c at +20 min and −3.5c at +50 min**, and −7.6c at the exit
  including the fee. The model was wrong by about 17–18c on this rung. Tip was ~Dec 11 00:00Z, 27 h after the fill, so this was
  not lineup news. The taker bought the cheapest ask of a correctly priced rung, and that ask was ours.
- **Mechanism: the wrong distribution family, extrapolated onto an end rung that nothing checked.**
  1. *Family.* Made-count stats (threes, rebounds, assists, low points lines) are discrete and Poisson/negative-binomial
     shaped, so z(k) = Φ⁻¹(P(X ≥ k)) is concave in k, not linear. A straight probit line underprices both end rungs and
     overprices the interior. CRO rerun on the bot's own 3PT ladders (equal weights, last tick): **bottom rung −10.8c (11/11
     negative), interior +3.1c, top −2.2c (11/11 negative)**. This matches the PM's live 1/spread audit (−11.5c / +3.1c /
     −2.2c). The template is Poisson-coherent: Okoro 1+ at 0.645 gives λ = 1.036, which gives 2+ = 0.277 against a mid of
     0.295. Our line was not coherent.
  2. *Extrapolation.* The bottom rung has no looser sibling, so the band's upper edge `hi` defaulted to 1.0. The fair was an
     extrapolation past the last anchor, and the band could not clip it.
  3. *The guard measured the wrong thing.* `max_resid` 6c checks how well the 3–4 **siblings** fit the line. Over three
     rungs the curvature is small enough to pass, while the error at the held-out end rung is large. Nothing compared the
     fair with the rung it priced.
  4. *The size of the edge was the alarm, and it went unread.* On a two-sided template book, a 14.6c edge after fees is far
     beyond any sibling-fit error. The bot never quotes at its fair: it steps one tick inside the template whenever the edge
     is ≥ 1c. So a large model error turned straight into being the best price.
- **Why the seating process missed it:** the W50 seating replay counted quotes and reported "+1.1c..+9.4c vs sibling fair".
  That measured the model against itself, which is circular. It never scored the fair against held-out mids by rung position.
  The P6-05 replay showed the same signature: 4 of its 7 historical quotes were NO bids at 0.95 on a 0.03/0.06 rung with fit
  fair 0.02, where the fit runs low. The PM's 22:10 audit is the test that should have come **before** seating. It took
  two connector calls per event.
- **On the PM's call (sound, and fast):** it retired on mechanism evidence after one fill. The NEWLIST-001 kill (60 fills, or
  < 20 fills in 30 days) would have taken weeks to read. The PM also ran the negative-binomial control and the game-total
  control (probit LOO < 1c on KXNBATOTAL CHI–ORL). That rules out a cheap "count-aware m2": NB removes the bias but still
  misses held-out mids by 1.4–3c, more than the 1c edge. Minor: NOTES says "all 175 rungs", while the fit used 147 rungs in 34
  ladders of 4+ two-sided rungs (decisions.jsonl). 175 is the listed count.
- **Fund check (no finding).** Every other live sibling-fair maker interpolates only, between an anchor on each side:
  P5-06 (skips end rungs, probit between direct tight neighbours), P6-08 (needs informative rungs on both sides; alt-line
  margins and totals, where probit LOO < 1c), P7-02 ("no extrapolation into a tail"), P8-05 (non-sports ladders, between two
  quoted neighbours) and P3-04 (bracket = threshold difference, no fit). P6-06 is a taker monotone-arb scanner with no fair.
  The P6-05 watch item (the `min()` start fallback) died with this bot.
- **The rule:** a fitted fair is only as good as its **held-out error at the rung position you quote**. Before seating a
  sibling-fair maker, score the fit leave-one-out against live mids, split by bottom, interior and top rung, in each series it
  will quote, and pick the family to match the variable: counts are not normals. Quote only rungs with an informative
  anchor on **both** sides. Never extrapolate past the last anchor. Treat any computed edge larger than about twice the
  validated held-out error as a bug: skip the quote, don't improve the touch with it. A replay that reports edge against
  your own fair has validated nothing.

## P8-03
*ME bucket-sum basket (STRUCTARB-001, quant taker), hash 10b14b910ce165b2 (in the graveyard). Seated 12-09 02:20 as a launch bot
($2,500 account allocation; the roster entry says $5,000), retired by the PM 12-10 00:06, replaced by its m1 P8-10. CRO post-mortem
2026-12-10 bell B, from data/fills (all 60 P8-03 fills, every other bot's fills on the same events) and data/accounts/P8-03.json.*
- **The book:** buy NO on every outcome of a mutually exclusive event (two-way games, matches, maps) when the NO asks sum
  below the guaranteed payoff: a sum of 0.92–0.98 pays exactly 1. All legs in one tick at the **summary** quote.
  Live 21.8 h: 16 baskets, 31 orders, **realised −$25.97 after $29.19 fees**.
- **What lost:** 14 full baskets paid their lock every time: **+$17.14 net** (gross $36.98, fees $19.84). Two baskets filled one
  leg only. 06:59 KXBTC-26DEC0902 B47550:N ×1 (−$0.02). **20:32 KXNCAAMBGAME-26DEC09WSUWEB: WSU:N ×375 @0.28 filled, WEB:N never
  did, the naked leg was dumped 100 s later @0.19: −$43.09 with fees**, 166% of the bot's lifetime loss.
- **Edge at fill vs realised:** booked edge was 2–9c per basket. On full baskets, fees took **54% of gross**: 4c per lot on a 2-lot
  basket that locked 5c. Only the 400-lot HEREGO basket (+$10.05) earned more than pocket change. Realised was −1.5c/contract
  across 1,780 contracts. The whole gap is the one partial.
- **Mechanism (the P8-01 mechanism on a second bot, verified in the fills):** WEB:N had a resting holder since 15:01
  (P1-07 bought WEB:N ×9 and held it to settlement), so the tick fetched top-5 depth for WEB and the broker filled WEB from `lv`.
  WSU had no holder, so the broker filled it at the summary. The basket was priced on the summary for both legs. The depth ask on WEB
  was above the summary limit, so `_taker` broke without a fill, a reject or a signal. The leg that misses is the one whose price
  moved against the basket. That is why the naked WSU:N lost 9c in 100 seconds.
- **The process failure is the lesson.** The P8-01 post-mortem (12-09 afternoon) named this exact mechanism: summary-priced
  legs against a depth-filling broker. Its fix went to P8-09 only. P8-03 was the pod's other multi-leg taker, with the same
  plumbing and max_qty 400. It took its loss at 20:32, hours later. The P8-10 m1 (all legs on depth or no trade, max_qty 150) is
  the right fix and came one shift late.
- **The rule:** when a post-mortem finds a mechanism in the plumbing (how the broker fills, which book it reads), it is a finding
  about **every bot that uses that plumbing**, not about the dead bot. The same shift, list every live bot that fires multi-leg
  sets and cut each one's max_qty until it carries the fix. Cap the worst single-leg fill (max_qty × the leg's adverse move)
  at a loss you would take on purpose: 375 lots at 0.28 was $105 of naked risk to lock 4.9c.

## P8-09
*Bracket vs threshold lock m1 (STRUCTARB-002, m1 of P8-01, quant taker), hash e94ce3988538beaa (in the graveyard). Seated
12-09 18:31 ($1,250), retired by the PM 12-10 00:06 in favour of m2 (all legs on depth, max_qty 50), still to be seated.
CRO post-mortem 2026-12-10 bell B, from data/fills (all 82 P8-09 fills, plus every P3-04 fill on the same ticks),
data/accounts/P8-09.json, and the slow-tick depth books in data/episodes.*
- **The book:** P8-01's three-leg lock `bracket + above(cap) − above(floor)` on KXBTC/KXETH hourlies, plus KXINX and KXNASDAQ100.
  The one change: each leg priced from the book the broker fills against (depth when attached, else summary). Live 5.6 h:
  26 sets, 2,906 contracts, **realised +$25.10 after $32.50 fees**. It died on a PM upgrade, not on losses.
- **What it did:** 24 full sets **+$40.13**; 2 partials **−$15.03**. 19:43 ETH-15 (B1492:N + T1489.99:Y ×25, T1494.99:N missed)
  was evened out at +$0.90. **20:44 BTC-16 (B50150:Y + T50199.99:Y ×51, T50099.99:N missed) was dumped at 0.04–0.06: −$15.93.**
  Booked edge was $73.54 (≈2.5c/contract). Fees took 44% of it.
- **The partials were a collision, not vintage (verified).** On both partial ticks, P3-04 (`p3_sibling_maker.lock`, tag `lock`)
  bought **the same three legs at the same prices on the same tick**. At 19:43 it took T1494.99:N ×25 @0.95. At 20:44 it took
  T50099.99:N 33 + 18 = 51. P3-04 comes first in roster order and consumes the displayed size (`broker.taken`), so P8-09 got 0 of its 51.
  P8-09's 2 partials both came on the 2 ticks where it overlapped P3-04's lock. That confirms the PM's request
  `ops/requests/P8-shared-lock-collision.md`. **P3-04 also partials** (11:20 bracket 12 of 60, 19:43 a lone
  T1474.99:N ×60, 20:44 a 13-lot short leg, 12-10 00:08 bracket missing) and has no even-out path, so it carries naked pairs to settlement.
- **The profit is unproven (the P8-01 watch item came true).** Two of P8-09's fill ticks were slow ticks with recorded books. At
  18:56:28 (ETH-14 NO-bracket ×3, booked 9c/set) and 19:57:32 (BTC-15 YES-bracket ×91, +$5.71) **the bracket had depth and both
  threshold legs had none**. Those are mixed-vintage sets: a fresh bracket against threshold summaries that may be tens of seconds
  old, which the paper broker filled at the stale quote. P8-01's same-tick study found 0 gaps ≥3c when all three legs were on depth.
  Treat the +$40 on full sets as an upper bound on what this would have made live, not as evidence of edge.
- **The rule:** two bots in two pods that hunt **the same identity on the same tickers** split one displayed book: the first in
  roster order eats the size, and the second fills partially. That is a structural partial, invisible to the strategy. A lock is
  owned by **one** bot fund-wide. Before seating a lock or arb, grep the live roster for the same identity, and file a request
  instead of competing. Separately: a "repair" fix (price the missing leg differently) is not a fix until every leg of the set
  is on the same vintage. Book only all-depth sets as evidence.

## P7-04
*Year-end designations forecaster (EVENTS-002, `engine.forecast_trader`, species forecaster, no strategy hash). Seated 12-09 01:54
UTC as a Rookie ($1,250 live of $2,500), retired by the PM 12-10 03:52 after 25.7 h. CRO post-mortem 2026-12-10 bell C, from
data/accounts/P7-04.json (`fc_pending`, `fc_n`), the 50 slow-tick snapshots 12-09 01:36 → 12-10 03:36, engine/forecast_trader.py,
engine/adapters/kalshi.py `fetch`/`_finish`, engine/runner.py (snapshot writer), fund/referee.py, pods/P7/decisions.jsonl, and a
public `get_market` read of KXGRAMMYCOUNT-07FEB27ELAN-5 at 03:51Z.*
- **The book:** one-shot taker buys toward an Opus forecast, fractional Kelly × conf, on M-W Word of the Year, TIME POY and Game Awards
  legs, with a beat filter of progress ≤ 0.25, mid 0.20–0.80 and ≥ 72 h to the announcement. That beat had **zero** eligible legs
  at seating: TIME/WOTY were at progress 0.8–0.94 or out of band, and TGA was inside 72 h of Dec 10. The committee's "one or two legs"
  was never checked against the frame. At 06:18 the PM folded the bot into Grammy legs. That gave 1 leg for the rest of its life.
- **What it did:** 5 briefs, 6 forecasts on 2 subjects, **0 orders, 0 fills, $0.00**. ELAN-5 (Langley ≥5 wins) 0.41 / 0.33 / 0.36 /
  0.35 / 0.33 against mids 0.36–0.375. BDER69-MEL 0.45 against 0.515, and that leg was already at progress 0.261, outside the bot's
  own filter. Median |p − mid| was **4.0c**, max 6.5c. No Brier evidence either, since nothing resolves before Feb 7.
- **Mechanism 1: the engine's hurdle made every forecast untradeable.** `forecast_trader` enters only if
  `edge ≥ min_edge / max(conf, 0.3)` = 0.05 / 0.3 = **16.7c after fees** at the conf this bot (correctly) used. The method caps conf at
  0.3–0.5 for n < 20 reference classes, and every P7 forecast is n < 20. On ELAN-5's 0.31/0.41 book that means trade YES only if
  p ≥ 0.594 and NO only if p ≤ 0.128: **a 47c dead zone around a 0.36 mid.** On MEL (0.51/0.52) the dead zone is 38c. A forecaster
  this close to the market cannot trade under this rule, however good it is. `research/notes/forecaster-method.md` §4 says conf
  "scales fractional Kelly". It does not say conf also divides the entry hurdle, or that conf < 0.3 opens nothing, and the method's
  own table permits "≤ 0.3". The engine claim is recorded in research/ideas/EVENTS-004.md:147, but not in the method the
  forecasters follow.
- **Mechanism 2: no supply (pre-declared by the committee, then confirmed).** The bot was seated knowing supply was thin, onto a beat
  that was already empty. The fold bought one in-band leg, and that leg would have crossed progress 0.25 on **12-13 13:52Z** (life
  Nov 24 20:00 → exp Feb 7 19:30).
- **The retirement premise was wrong (no harm done).** The retire note says ELAN-5 "left the engine frame (vol24<25) by 03:04Z".
  It did not. KXGRAMMYCOUNT is in P7's `series_by_pod`, so `_finish` keeps every leg as `priority` with **no** volume gate (the
  `min_vol24` 25 gate applies only to non-mandate markets). At 03:51Z the market was active, 0.31/0.41 (200 × 100), mid 0.36,
  in band, `volume_24h` 0. What it left was the **synced snapshot**: runner.py keeps only markets with `vol24 > 0` (or held, resting
  or watched) in `data/snaps`. Its `vol24` read a flat 123 for 24 h while one old print aged out, then hit 0 at 02:34Z. The outcome
  is the same: the leg had 3.5 days of eligibility left at a 47c dead zone. **But "not in data/snaps" ≠ "not in the frame"** for any
  mandate-series leg with no trades in 24 h. That matters to every forecaster beat whose filter says "must be in the frame
  (`sync_data.sh`)".
- **Pod consequence (code, not a CRO call):** the Referee retires a forecaster as `idle` after `FORECASTER_IDLE_BRIEFS` = 6 briefs
  since its last fill with no position (`fund/referee.py` `daily_exits`, first tick of each UTC day). P7-04 was at 5. **P7-06
  reached 6 at 12-10 03:37Z** (34 forecasts, 0 with |p − mid| ≥ 17c, median 3.5c, 0 fills). **P7-03 is at 5** with zero forecasts.
  P7-05 traded only on its 3 largest disagreements in 29 forecasts (fills at edge 0.17–0.22). Two of its four live forecasts are at
  conf 0.25, below `min_conf`, so they can never trade. Across P7 that is 69 forecasts, 3 tradeable. The hurdle selects exactly the
  "big contrarian disagreement" trades the method's own TimeSeek row warns against.
- **The rule:** before seating or briefing a forecaster, compute its **dead zone**: `ask + fee + 0.05/conf` for YES and
  `bid − fee − 0.05/conf` for NO, at the conf the method will actually let you write. If your honest forecasts sit inside it, the bot
  will place no orders and will die idle after 6 briefs, so every brief is research with no trade and no evidence. Either the beat
  has legs where you expect ≥ 17c disagreements at conf 0.3 (and then check you are not just the TimeSeek contrarian), or it should
  not be a seat. And count supply from the **frame** (mandate series are always in it), not from `data/snaps`, which drops any
  leg that has not traded in 24 h.

## P7-03
*Fiscal-deadlines forecaster (EVENTS-001, `engine.forecast_trader`, species forecaster, no strategy hash). Seated 12-09 01:54
UTC as a Rookie ($2,500 live of $5,000), retired by the PM 12-10 04:51 after 27.0 h. CRO post-mortem 2026-12-10 bell A, from
data/accounts/P7-03.json, the 54 slow-tick snapshots 12-09 01:36 → 12-10 04:37 (`open`/`close`/quotes of every fiscal leg),
pods/P7/beats/fiscal-deadlines.md, pods/P7/decisions.jsonl, engine/forecast_trader.py, and public `get_event_odds`
KXSTOPGAPLEN-27JAN01 at 05:09Z.*
- **The book:** one-shot taker buys toward an Opus forecast on CR-length (KXSTOPGAPLEN) and shutdown-count (KXNUMSHUTDOWNS) legs,
  with the beat filter progress ≤ 0.25 to min(close, exp) (≤ 0.50 for a sourced toss-up), mid 0.20–0.80, ≥ 72 h to close.
- **What it did:** 5 briefs, **0 forecasts, 0 orders, 0 fills, $0.00** (`fc_n` 5, `fc_pending` [], `n_fills` 0). It made no
  forecasts, so there is no Brier evidence and nothing about the thesis was tested.
- **Mechanism: the beat's only supply had expired before the seat, and the dates to see that were in the beat file.** The beat had
  one live subject, KXSTOPGAPLEN-27JAN01 (open 11-13 19:00, close 01-01 13:59, a 48.8-day life). Its ≤ 0.25 window closed
  **11-25 23:44** and its toss-up window (≤ 0.50) closed **12-08 04:29**. The beat was written 12-01 at progress 0.37, so it was
  live only through the toss-up exception on AL110 (0.43/0.53). The committee seated it **12-09 01:54 at progress 0.518**, 21.4 h
  after the last window closed. The other legs never qualified: KXNUMSHUTDOWNS-27JAN01 opened 2026-02-13 (progress 0.905 on the
  research day, 0.927 at the seat); KXNUMSHUTDOWNS-27DEC31 and KXNUMCR-27OCT01 fail the beat's ~30-day horizon; KXGOVTFULLFUND-26DEC
  (not in `series_by_pod`) opened 12-02 18:45 and was at progress 0.67 and 75 h from close at the seat. The committee's "resolves
  within two weeks" was true of the **information**. It was not true of the **eligibility**, and no one recomputed progress on the
  seating day. The bot was empty from its first tick, and every brief after that could only write an empty file.
- **The information arrived during its life, in the window the filter forbids (correctly).** AL80 went from 0.61/0.90 at the seat
  to 0.92/0.99 by 02:34Z on 12-10; AL110 went from 0.22/0.70 to 0.05/0.14. Most of the move came between 12-09 22:30 and 12-10 02:34.
  The ladder repriced to an end date of 80–109 days. The PM's note attributes this to "the House CR to Mar 19". The CRO has not
  independently confirmed that date; the prices are consistent with it. A forecaster that is late in life is the TimeSeek
  "trade the news" case, and the filter exists to stop it. The filter did its job; the problem was the seating.
- **It would not have traded even inside its window.** On the research day, AL110 was 0.43/0.53 with a ~2c fee. At the beat's
  illustrative conf 0.4, the hurdle is 0.05/0.4 = 12.5c, which gives a **39c dead zone** (YES only if p ≥ 0.675, NO only if
  p ≤ 0.285) around a 0.48 mid. The beat's own example forecast (p 0.44) sits inside it. At the seat, the spreads were 29c (AL80)
  and 48c (AL110). For AL80 that put the YES threshold above 1.0. This is the P7-04 mechanism again, and it was already present
  in the beat file's illustrative forecast.
- **The PM's handling was sound.** At 03:37Z on 12-10 the PM caught a drafted KXNUMSHUTDOWNS-27DEC31 forecast and did not submit it. The beat excludes
  that event because a fill there would be held for ~16 months. The PM then retired the bot at brief 5, about 19 h
  before the Referee's 6-brief `idle` exit would have done it.
- **The rule:** a forecaster beat's supply has an **expiry date**, and you can compute it at research time:
  `open + 0.25·(min(close, exp) − open)` for every listed event, or 0.50 for the toss-up exception. Write the latest of those dates
  in the beat file as `supply ends <date>`. A committee or PM may seat the beat only if the seat date is before that date, **or** a
  successor event that has not yet reached that progress is already listed in the frame. Recompute on the **seating day**, not
  the research day: the launch book sat 7 days between research (12-01) and seating (12-09), and that delay consumed this beat's
  whole window. Then run P7-04's dead-zone test on the same legs. A beat built around one dated deadline (a CR cliff, a ceremony,
  a vote) has one short window per event. On a 49-day event the 0.25 window is 12 days. Reseat EVENTS-001 only once a new
  KXSTOPGAPLEN event is listed for the post-Dec-11 CR and both tests pass.

## P8-04
*ME overround NO maker (STRUCTARB-001, quant maker), hash b09b5a358a63f030 (in the graveyard). Seated 12-09 01:56 UTC as a Rookie
($2,500), retired by the PM 12-10 05:42 after 27.8 h, liquidated by the engine the same minute. CRO post-mortem 2026-12-10 bell C,
from data/fills (all 44 P8-04 rows), data/accounts/P8-04.json, the 56 slow-tick snapshots 12-09 01:36 → 12-10 05:38, the strategy
file, the seat memo `pods/P8/committee/p8_mx_overround_maker.md` and the m1 memo `p8_mx_overround_maker_m1.md`.*
- **The book:** in mutually exclusive events whose YES **mids** sum to ≥ 1.02, strip the "overround" proportionally
  (`fair_i = mid_i / Σ mid`) and rest post-only NO bids ≥ 1.5c under `1 − fair_i`, top 4 events by overround, any series.
  35 maker fills, 456 NO contracts in 4 events: KXGAMEAWARDS-26BCS 181 (TW3WH 80, CD 45, NMSS 44, WARFRAME 12),
  KXWTESTMATCH-26DEC090300INDRSA 214 (RSA 80, IND 54, TIE 80), KXLOWTNYC-26DEC10-T40 42, KXNCAAMBGAME-26DEC12KUCONN-KU 19. 0 settled.
- **What lost:** realised **−$20.41**, which reconciles to the ledger. Against the 05:38 mid it splits into price drift **−$1.00**,
  exit half-spread **−$12.64** and fees **−$6.77** ($6.68 of them the taker fees on the liquidation). **95% of the loss is the
  cost of leaving.** By event: BCS −$11.42 (drift −2.99, spread −5.77, fees −2.66); Test −$5.19 (drift +0.04, spread −2.27,
  fees −2.96); LOWT −$3.56 (drift +1.57, but sold into a 0.40/0.63 observation-day book: −$4.41, 10.5c a contract); KUCONN −$0.24.
- **Edge at fill vs realised:** quoted +$9.17 (+2.0c/contract, 1.6–4.3c per fill). Realised −4.5c/contract. The live-match fills
  the PM retired it for were **not** where it lost: the 214 Test contracts had a 1 h markout of **+$1.51** and drift +$0.04. The
  eve-of-observation LOWT fills were adverse (1 h markout −$2.32). The Test book was only partly a set: 54 complete NO triples at
  1.969 (pays 2, lock +3.1c/set) plus 26 RSA:N + TIE:N, which is a naked long-IND position.
- **Mechanism 1: the "overround" was the spread.** KXGAMEAWARDS-26BCS, its #1 event in almost every snap, had YES mids summing to
  1.07–1.145 but YES **bids** summing to **0.93–0.98 in all 56 snaps**. There was no price at which anyone was paying the overround.
  Across the bot's whole candidate frame (mx events passing its own filters, mid-sum ≥ 1.02): 772 event-snaps, median mid overround
  3.5c against a median sum of half-spreads of 6.5c. The overround was smaller than the half-spreads in **80%**, and YES bids
  summed to ≥ 1 in only 22%, almost all two-leg games at exactly 1.00–1.01. Dividing by a spread-inflated sum then gives the most
  cents to the **favourites**: at 16:55, TW3WH 3.8c, CD 2.5c, the longshots 0.2–0.3c. 125 of the 181 BCS contracts were TW3WH and
  CD. Bürgi et al. (Outside evidence) find no significant bias in entertainment and small positive returns above 70c, so
  this is the leg where the evidence says there is least to strip. The fair is a function of the quoted prices: the P3-02 rule.
- **Mechanism 2: one constant offset from `exp` is not a clock.** The seat memo knew `exp` was "game end, or the morning after for
  weather". It still fixed a single `exp − 30 h` and wrote that this "keeps it out of live games and observation days". That holds only
  for families where `exp − (first information) ≤ 30 h`. Measured: NBA/NCAA ≈ 3 h (safe); KXLOWT 39 h (exp 20:00 UTC the day
  after, so it could quote until 14:00 UTC, nine hours into the observation day); Test cricket 120 h (it quoted 90 h of a live
  five-day match; the first fill came 15 h after the 08:00 start); KXGAMEAWARDS exp 14 h *after* the reveal (safe by a 15 h margin,
  P1-01). `any_series: True` let in families that nobody had measured. The seed line "`exp` is when the outcome is known" is
  true for when information *ends*, and the guard needs when it *starts*.
- **Process:** the P1-01 post-mortem (12-09 06:40) named this bot and this clock: "safe, but only because of a margin, not a rule".
  The CRO fund check behind it looked only at placeholder-`close` families, and the PM queued the fix for "the next mutation". The
  Test match started 80 minutes later. At retirement, the PM priced the exit at "~$7–11 of quoted edge forgone". The bill was
  $19.32 in half-spread and taker fees, about twice that, because crossing the spread costs money even when the edge is zero. The
  retirement was still defensible (no params override could stop the live quoting), but it was priced wrong.
- **Fund check (live resting makers whose code I read):** P6-08 pulls on a per-sport `exp_after_start_h` table, and P2-05/P1-06
  compute the observation-day start: both are the right shape. P8-08 skips games and sports events. P8-07 is a taker. None of them
  rests quotes on a constant `exp` offset over an open universe. **The unseated m1 `p8_mx_overround_maker_m1.py` keeps mechanism 1
  as it is** (:130 `tot = sum(m.mid …)`, :204 `fair = m.mid / tot`), so its kill test, a markout against `fair`, measures nothing.
- **The rule:** an overround exists only **at the touch**, when the YES bids of a mutually exclusive set sum to ≥ 1 plus fees. If the
  mids sum above 1 and the bids do not, you are stripping the spread. That fair is price-derived, so the edge it books is a
  bookkeeping entry that can only be cashed at settlement, and an early exit costs spread plus fee on every contract. Before you seat
  any identity maker, print from snapshots each event's Σ YES bid next to its Σ mid, and quote only the events where the bids clear.
  Its pull clock must be a per-family table of **first-information** times (start, observation-day start, reveal), measured from
  snapshots, and a family not in the table is not quoted.

## P2-01
*Crypto threshold tail maker (LONGSHOT-001, quant maker, cadence fast), hash 797ed83fda20451a (in the graveyard). Seated
12-09 01:53 UTC as a Rookie ($2,500), retired by the PM 12-10 09:22 after 31.5 h. CRO post-mortem 2026-12-10 bell C, from
data/accounts/P2-01.json, the P2-01 account and `cache/ext.json` in all 361 ledger commits of its life (slow ticks 13–76),
`health.json` per commit, the 64 snapshots of 12-09/12-10, the strategy file, `engine/runner.py`, `scripts/admit.py`,
pods/P2/decisions.jsonl:1/7/13/22 and the m1 memo `pods/P2/committee/rejected/p2_crypto_tail_no_m1.md`.*
- **The book:** post-only bids on the favourite side (88–97c) of KXBTCD/KXETHD threshold strikes ≥ 2 spacings and ≥ 1.25σ
  from Coinbase spot, i.e. selling the 3–12c tail to whoever lifts it, behind a spot-jump guard. **0 fills, 0 positions,
  P&L $0.00.** It posted 16 orders between 01:56 and 02:07Z on 12-09 and never another (`oid` 16 at death).
- **What lost:** no money. It spent 31.5 h of a $2,500 seat, and the fund's only crypto test of LONGSHOT-001 died untested.
  Edge at fill vs realised: none to compare. The only evidence is a guard-off replay (m1 memo): 13 replay fills, all through
  prints, next-snapshot markout −3.96c (PM) / −5.69c (committee rerun); at settlement 12/13 won, +1.62c/contract, but 12 of the
  13 are one BTC close.
- **Mechanism 1: the pull clock and the trigger clock were different clocks, so the guard was an absorbing state.**
  - The trigger (:159–164) is `|Δspot| ≥ jump_frac × sp_min × √(Δt/120 s)`, with `sp_min` the narrowest strike spacing among up
    to 3 live closes: an hourly ladder whenever one is live (BTC $100 in 35 of 64 snaps, ETH **$5** on a $1,440 coin in 33).
    It is checked on **every fast tick** (observed every ~6 min: spot-memory Δt p50 360 s). At 0.5 the BTC bar is $50 per
    2-min-equivalent, hit on **35.8%** of 355 fast-tick steps; ETH $2.50, hit on 17.7% (at daily spacing: 7.0% and 0%).
  - The pull (:163) is `tick + pull_ticks`, and `ctx.tick` is the **slow-tick** counter (runner.py:130 adds 1 only on slow
    ticks). So `pull_ticks: 10` is 5 h, not the ~1 h the parameter reads as.
  - The check runs **while the pull is live** (:159–164 come before the `if und in pulled: continue` at :165), and each hit
    resets the expiry to tick + 10. To quote again needs ≈50 consecutive fast ticks with no hit, against a 36% per-step rate
    on hourly hours. Ledger: after the first pull at slow tick 13 the BTC pull was re-armed on **52 of 62** slow ticks (longest
    gap 6, never the 10 needed), ETH on 38 (longest gap 5 until its last hit at tick 67). The pull never lapsed once in 355
    commits. ETH's would have lapsed at tick 77, one tick after the retirement.
- **Mechanism 2: the gate cannot see mechanism 1.** `admit.py` (:125, :153), `risk_check.py:69` and `simulate.py:48` call
  `run_tick` without `fast=`, which makes **every call a slow tick** (runner.py:117–118). In the gate a 10-tick pull is 10
  decision steps and can re-arm at most once per step. Live it is ~50 steps, each a chance to re-arm. The gate smoke showed
  16/11/10 maker fills. Live it posted for 11 minutes.
- **Mechanism 3 (why the line ended instead of being fixed): the price never needed the guard.** With the guard off, 309 of
  316 replay quotes join the touch behind p50 1,605 contracts with p50 0 at-level volume in 30 min (m1 memo, diag C/D). It can
  only fill through a sweeping print, which is the adverse fill (the P3-02 rule). A wider `jump_frac` (the m1) moves the guard,
  not the queue.
- **Process:** the PM found the clock on 12-09 at 03:30 (decisions.jsonl:7: "pull_ticks 10 = 5 h because ctx.tick counts slow
  ticks") and then pre-registered a mutant of the **threshold**, not the clock. At 2.0 that guard is near-off (BTC 2.98σ per
  2 min) but still re-arms inside its own pull. Credit where due: the retire-the-line rule was written before any fill and
  applied as written, without seating a 59th Deflated-Sharpe trial. STRATEGY_GUIDE §2 calls `ctx.now`/`ctx.tick` "the only
  clock" and never says that `ctx.tick` counts 30-minute ticks (only `ttl` is documented that way). Filed
  `ops/requests/CRO-tick-clock.md`.
- **Fund check:** no live quant bot outside P2 counts a duration in `ctx.tick`. **All four live P2 makers do**, all fast cadence:
  P2-03 `flow_pull_ticks` 30 (15 h), P2-04 `pull_ticks` 15 (7.5 h), P2-05 `pull_ticks` 15, P2-06 `hold_ticks` 15, plus 5-tick
  fades (2.5 h). At tick 76 **all four have 0 resting orders** and live holds: P2-03 7 strikes to tick 91; P2-04 2 events to
  88; P2-05 KXHIGHLAX-26DEC10 to 81; P2-06 4 markets to 85. P2-03's flow guard (`flow_guard`, called at :108 on every eligible strike, before the pulled skip at :119)
  and P2-05's ladder-move pull (:173–174, before the `ev in pull` skip at :175) are also evaluated while held, so they can re-arm the way P2-01's
  did. Not every 0-resting tick is a hold (weather windows, mention calendars). The P2 PM should print each bot's quoting duty
  cycle (share of fast ticks with ≥ 1 resting order) from ledger history.
- **The rule:** a duration is **seconds**, `until = ctx.now + s`, never `ctx.tick + n`. `ctx.tick` counts 30-minute slow ticks,
  a fast bot decides every few minutes, and the gate runs every step as a slow tick, so a tick-counted pull is 5–15× longer
  live than in the gate. A guard must not re-arm on the noise it waits out: before seating, print the trigger's hit rate per
  **fast** step from ledger spot history; above ~5% it is a switch, not a guard. After 24 h live, print the duty cycle. If it
  is 0, the bot is not running its test, and that is a finding, not a quiet day.

## P5-01
*CPI combo Frechet maker (MACRO-002, quant maker, cadence fast), hash 7c3462975d2841b0 (in the graveyard). Seated 12-09 01:56
UTC as a Rookie ($2,500), retired by the PM 12-10 15:21 as a duplicate of its m1 P5-08 (pre-registered rule). CRO post-mortem
2026-12-10 bell B, from data/fills, data/accounts/P5-01.json and P5-08.json in every ledger commit 12-09 21:25Z → 12-10 15:25Z
(205 commits), the slow-tick snapshots 12-09 20:28Z → 12-10 13:16Z, the strategy and its m1 diff, `engine/runner.py:363–364`,
`engine/broker.py` `process_resting`, pods/P5/decisions.jsonl:1/8/9/20, NOTES and `research/2026-12-10-nov-cpi-preprint.md`.*
- **The book:** post-only quotes on KXCPICOMBO-26NOV cells 3c outside the Frechet band `[max(0, pH+pC−1), min(pH, pC)]` built
  from KXCPI/KXCPICORE ladder mids, inside the combo's own spread. Seated as the parent the PM expected to post nothing
  (`ladder()` drops a strike with no YES bid, and KXCPI T0.1 often had none). Whenever T0.1 showed its 1c bid, it quoted.
- **What lost:** 1 fill. 12-09 21:43:55, NO 0102E (headline ≤ 0.1 and core exactly 0.2) ×1 @0.61 of a 20-lot bid. It settled YES
  12-10 13:45 (headline −0.1, core 0.2): **−$0.61, no fees, the whole lifetime P&L.**
- **Edge at fill vs realised:** booked +3.5c (fair-NO 64.5c = 1 − 0.985 × 0.36). Realised −61c. One coin carries no edge
  evidence. Two things do. (a) Its own fair moved against the fill before the print: core T0.1/T0.2 went from 81/82 and 45/46 at the
  fill to 81/82 and 42/43 by 11:44Z, so the cell's upper bound rose from 36.0 to 39.0 and the booked 3.5c shrank to ~0.5c on its
  own model. (b) At the fill, three prices existed for the same number: ladder difference 36 (the bot's fair), combo book 36/44
  (last 40), and the exact twin KXECONSTATCPICORE 0.2 at about 42 (preprint, 41/42 to 42/44 on 12-09/10). The bot's 39 offer was
  the **cheapest YES on the event across three books**. The real print went *through* 39, because both bots set the 1-h fade at
  21:43:55, and `adverse()` fades only on a YES print above the ask level. Whoever bought it paid more than 39 in the real market.
- **Mechanism 1 (verified, the reason the test was void): the parent wins every tie.** From the 21:25Z commit to the fill,
  P5-01 and P5-08 rested **the identical order**: 0102E:N buy 20 @0.61, q_ahead 0, the same placement ts (21:09:32). P5-08's
  only change matters only when a ladder side is empty. With the 1c bid shown, the two are the same code. The runner processes
  maker fills account by account, sorted by each account's oldest resting-order ts (`runner.py:364`). Equal ts keeps roster
  order, and `print_left` lets a print fill the fund once. The print was 2–3 lots × `maker_print_fraction` 0.5 = 1–1.5. P5-01
  took floor → 1, and P5-08 got floor(≤ 0.5) → 0. Sampling every 6th commit, the pair held identical orders on 0101B, 0102E,
  0103E and 0104A in up to 16 of 34 samples. decisions.jsonl:9 kept the parent "so P5-08 is judged against an untouched
  parent". That comparison could not exist: while the parent quoted, the child could only fill on prints the parent left over.
- **Mechanism 2 (the strategy's own risk, one observation): a derived fair is not a price.** A difference of two ladder mids
  (each 1c wide) sat 4–8c below the exact-value twin, and below the combo's own last trade, all night. Quoting "3c outside the
  band" from the lowest of three estimates of one number puts the offer at the cheapest point on the event, where the taker who
  arbitrages the twins lifts it first. P5's MACRO-007 scoring (NOTES 12-10 15:09) found the exact book closer than the ladder
  on 5 of 8 core buckets.
- **Fund check (verified in data/fills):** one other live parent/mutant pair quotes identical levels. **P4-02 and P4-07** (m1,
  one change `sanity_pp`) held identical weather-bracket orders in up to 10 of 34 samples. Same-tick, same-price fills split
  between them on 12-09: 18:36:45 CHI B40.5:N @0.64 (P4-02 20, P4-07 10), 21:09:32 NY B49.5:N @0.68 (P4-07 10, P4-02 3),
  21:29:18 PHIL B54.5:N @0.57 (P4-02 20, P4-07 5), 23:29:34 NY B49.5:Y @0.28 (P4-02 20, P4-07 11). P4's plan "judge P4-02 vs
  P4-07" (decisions.jsonl:14) compares fill counts that come from one shared print allocation. Read only the buckets where the
  change (`sanity_pp` 0.25 → 0.45) made them quote differently. Cross-pod same-level overlaps also exist (P2-05/P4-07 AUS B70.5,
  P3-04/P3-06 ETH). Those are independent strategies, so they are not a voided test, but they double one cell's exposure.
  Filed `ops/requests/CRO-maker-priority.md`: priority is per account (its oldest order), not per order.
- **The rule:** a mutant that quotes the same levels as its live parent is not a live experiment. The broker gives each print
  to one account first, ties go to roster order, and the child sees only leftovers. Seat a mutant as a **replacement** and
  retire the parent the same shift. If the comparison matters, run it in replay on the same snapshots. Keep both live only if
  the change makes them quote different levels on most ticks, and then score only those ticks. Separately, before a maker
  prices off a derived fair, print every direct market on the same number next to it. If the twin disagrees by more than the
  quoting edge, quote outside **both**, or not at all.

## P6-08
*Alt-line maker m1, probit anchors (SPORTS-003, quant maker, cadence fast), hash 6486c6120fdb1092 (in the graveyard). m1 of
P6-01. Seated 12-09 08:58 UTC as a Rookie ($5,000), retired by the PM 12-10 16:12 (131 orders, 0 fills in 31.2 h; the retire note's "37 h" overstates it). CRO
post-mortem 2026-12-10 bell B, from data/accounts/P6-08.json at each of its 355 data-branch commits (101 of the 131 orders
seen resting; the other 30 lived less than one commit), data/fills (no P6-08 rows), and the 18 quoted rungs in every engine
snap 12-09 01:36Z → 12-10 16:20Z. Script: the order history was rebuilt with `git show <sha>:accounts/P6-08.json`.*
- **The book:** post-only YES bids and YES offers (NO bids), 10 lots, on alt-total rungs whose own book was 30c+ wide
  (`min_spread` 0.30, "template rungs only", a committee condition), priced at a 1/spread-weighted probit fit of the ladder's
  informative rungs (≤ 15c wide) ± max(4c, half the nearest anchor's spread). It quoted 18 rungs on 10 games: 10 WBB totals
  rungs (NKUIND, UNIMINN, SCSTCSU on 12-09; ARSTTEX, LMUGONZ, VILLMARQ on 12-10) and 8 NBA 1H totals rungs (CLEMIA, NOPBKN,
  OKCPHX, TORMIL, one commit at 12-10 05:10). It never quoted a spread ladder, NCAAMB 1H or NFL 1H. **0 fills, $0 P&L, $0 fees.**
- **What lost:** nothing on the ledger. It cost a seat for 31 h and the second maker attempt on this thesis.
- **Edge at fill vs realised:** none (no fills). What can be measured is where the quotes sat. Quotes sat a median **7.1c**
  from their own fair (range 4.0–8.5c). The edge was usually the half-spread of a 14–15c anchor, not the 4c floor. All 101 were
  posted 11.5–23.6 h before tip (median 14.3 h). **The fair was right.** I scored the last fair on each rung against the
  first later pre-tip book ≤ 15c wide (another maker's quote). Over 17 rungs the mean error was +0.9c, mean |error| 1.7c and
  max 5.2c (NKUIND-126), all inside the quoted edge. VILLMARQ was 4c low on all three rungs, which looks like a level shift of
  its anchors. m1 fixed P6-01's 20c miss.
- **Mechanism: the universe was "rungs no maker has quoted yet", so the first competitor removed the rung, and the takers
  followed the competitor.**
  1. *Lifetime volume on all 18 rungs was 0 in every snapshot while P6-08 quoted.* A rung is 30c wide because nobody has
     made it yet. The filter selects that state by construction.
  2. *The state lasts minutes to a few hours.* The NBA 1H ladders were 23–37c wide at 05:07. P6-08 posted at 05:10. By the
     05:38 snap, another maker had every rung at 2–8c wide, and the bot could no longer quote any of them. The WBB rungs
     lasted 8 min (SCSTCSU), 46 min (LMUGONZ, VILLMARQ) and 2.2 h (NKUIND). On 12 of 17 rungs, the next informative book
     sat strictly inside **both** of P6-08's last quotes, and on the other 5 it sat inside one side. The competitor quoted
     fair ± 1–3c in 5-lot size. P6-08 quoted fair ± 7c.
  3. *The takers came, but to the competitor.* On these 18 rungs, **50,744 contracts traded more than 6 h before tip** (39.5k
     in one NKUIND-126 window at 0.53, 6.6 h out; 3.6k LMUGONZ-140; 5.7k VILLMARQ-133). Another 29 traded 1–6 h before tip,
     and 16.5k after tip (12-09 games only; the 12-10 games have not tipped in the data). Only 214 contracts printed in a
     window that began on a ≥ 30c book. Those were the first 70-lot prints on CLEMIA-121 at 0.35 and TORMIL-104 at 0.72, and
     both printed inside P6-08's 0.26/0.42 and 0.64/0.78, at the new maker's price. Every other print happened after the rung
     had left the universe.
  So "no pre-game takers" (the PM's retire note and the m2 replay) is true of the bot's *eligible windows*, not of the rungs.
  The rungs traded heavily 10–19 h before tip. The bot was gone by then, and if it had stayed at 7c it would have been
  outbid. One side note: the one large print on a rung it had bid was NKUIND-126, 39.5k at 0.53. That is 3–4c below its
  0.56–0.57 bids and 11c below its last fair (0.642). Had it still rested, it would have been filled through. That is one
  observation, and it is the adverse case.
- **Replay check for P6:** the m2 replay's 0.30 control found 6 quotes on 2 games. Live, the bot posted on 18 rungs and
  10 games over the same period. On a 30-min snapshot grid, the template state (a wide rung between informative anchors) is
  usually invisible: at 05:07 the NBA anchors were not informative yet, and by 05:38 the rung was not a template any more.
  A snapshot replay of a filter on a transient book state undercounts it. Count the state from the bot's own order history,
  or from a connector poll every few minutes.
- **Fund check (16:35):** the nearest live relative is **P7-02** (`p7_rt_wing_maker`). It has the same "wing strictly between
  two anchors" eligibility, but at `min_spread` 0.06 with a 2c edge. It has 3 fills on 109 orders, so it survives a
  competitor's arrival on most wings. P7 should check how many of its wing quotes were exited because another maker narrowed
  the wing below 6c. P2-02's rule (12-09) already covers the volume-cap form of this failure. P6-08 is the spread-cap form.
  A minimum spread is the same filter as a volume cap, because the first maker or the first taker ends eligibility.
- **The rule:** a maker that may quote only books nobody else is making will meet every taker second. Before seating, take
  the bot's universe and measure, from its own order history or a connector poll at least every 5 min, (i) how long a market
  stays eligible, and (ii) the spread of the first competing quote when one arrives. If the first competitor quotes inside
  your edge, size the edge to the competition (your fit error, not the anchor's spread) or do not seat. The thesis "takers
  pay the spread to the only maker" needs you to be the only maker when the taker arrives. Check that, not the fair.

## P4-01
*KXHIGH ladder bucket-sum basket (STRUCTARB-001, quant taker, cadence fast), hash c1bdb0fba3e5481a (in the graveyard).
Seated 12-09 01:56 UTC as a Rookie ($1,250), retired by the PM 12-10 18:48 (40.9 h). CRO post-mortem 2026-12-10 bell A, from
data/accounts/P4-01.json, data/fills, data/ticks.jsonl, all 82 slow-tick snapshots 12-09 → 12-10 18:21Z (re-run independently,
script below), the strategy, `engine/fees.py`, pods/P4/committee/p4_bucket_basket.md, decisions.jsonl:1/9/25 and
`pods/P4/research/2026-12-10-zero-fill-funnels.md`.*
- **The book:** none. Taker baskets on KXHIGH* city-day ladders: NO on the richest k legs when Σ YES-bid − 1 beat the exact
  taker fees by ≥ 0.5c/unit, or YES on every leg of a ladder whose strikes provably tile the line when 1 − Σ YES-ask did.
  Legs under 2c and legs showing < 2 contracts were never used.
- **What lost:** nothing in dollars. **0 orders, 0 fills, 0 rejects, 0 errors in 1,124 fast ticks + 80 slow ticks**; lifetime
  P&L $0.00, fees $0.00. No edge at fill exists. What the seat did cost: one more trial in the Deflated Sharpe N (`fund/perf.py:45`,
  every bot ever seated, so every future graduate's bar rose a little), a roster slot for 41 h, a committee + CIO review, a
  researcher's funnel replay and this post-mortem.
- **Mechanism (verified): the taker fee wall is wider than any dislocation the ladder ever shows.** Taker fee per basket unit is
  Σ ceil(7c·p_i(1−p_i)) — symmetric in YES/NO, so ≈ **7c × (1 − Σp_i²)** on a full ladder, plus up to 1c per leg ÷ q from the
  cent ceilings. My own re-run over the 82 snapshots: 929 full KXHIGH ladder-frames; median Σ YES-bid **0.96** (the makers'
  spread keeps the ladder 4c *under* 1); Σ bid exceeded 1 in 53 frames, by 1c ×26, 2c ×18, 3c ×7, 4c ×2; the wall at those
  same frames was 1.23–4.90c (median 3.56c). **0 frames net-positive at any subset or size**; the best was KXHIGHDEN-26DEC09
  0.91/0.09/0.01 at 1c gross vs 1.23c wall (−0.23c). The researcher's funnel (1,424 ladder-frames incl. subsets and YES-baskets,
  on_tick-matched 9/9 runs) agrees: 0 PASS live, 0 PASS at min_px 0.01; best nets −0.66c (NO, KXHIGHAUS 09:46Z, checked by hand:
  NO legs 0.52/0.65/0.85/0.95/0.99 cost 3.96 for 4.00, fees at q=100 1.75+1.60+0.90+0.34+0.07 = 4.66) and −1.24c (YES). The
  dislocations are small because KXHIGH ladders reprice slowly (forecast updates, not ticks) and the few makers re-tile them
  within the spread; when one leg *is* swept the sum moves 1–4c, never the 4–5c a mid-ladder basket needs.
- **Mechanism 2 (the process failure, verified): the seat was a replay that had already returned.** The committee memo records
  "Smoke: −$16 in every world", "Replay: 0 fills", "Live frequency ≈ 0" and "STRUCTARB-001's own snapshot found no event
  clearing fees", and seated it "as measurement". Two hours later the PM wrote (decisions.jsonl:9) that live sums "leave no
  room after ~4-5c basket fees". A taker on displayed books is fully determined by the book: the paper broker fills it from what
  the snapshot shows, so a live seat measures nothing a replay on the fund's own ticks cannot. And the gate's "Replay: 0 fills"
  carries no information: **33 of the fund's 51 committee memos (`pods/*/committee/`) contain "Replay: 0 fills"**, mostly because no gate episode is in
  the bot's market. The committee could not tell P4-01's informative zero (the fee wall) from the gate's empty one.
- **Fund check (snapshots, one caveat):** the same NO-basket scan over **38,629 non-weather mx=1 ladder-frames** finds Σ bid > 1
  in 411 and net-positive after fees in **1** (KXATPCHALLENGERMATCH 0.84/0.18, +0.01c on 0.15 contracts). KXLOW: 966 frames,
  0. So the live basket takers that *have* filled — **P8-10** (KXBTC hourly ranges: 3 legs 0.39/0.61/0.91 at 00:56Z and 4 legs
  0.46/0.57/0.89/0.91 at 05:54Z, 9c and 17c gross, each 6–8 min before close, +$0.68 net) and **P6-04** (LAL/UTA 0.70+0.24,
  6c gross vs 2.75c wall, open) — earn only in windows shorter than a 30-min snapshot, where this check is blind. That is also
  where the P3-03 committee's bear point 4 bites: `fetch_light` quotes 100 tickers per call, so legs can come from calls seconds
  apart and the paper broker fills both at once. **P8 should confirm, from the tick that filled them, that P8-10's legs came
  from one fetch** before reading +$0.68 as edge. Unverified here; not a compliance matter.
- **The rule:** before seating any **taker** arb, compute its fee wall (7c × Σp(1−p) per unit, plus 1c per leg ÷ q) and run its
  own `on_tick` over the fund's `data/snaps` for its series (`pods/P4/research/zerofill_replay.py` is the template; it needs the
  `nbs`/`nas` restore it documents). If no frame clears the wall at any parameter, do not seat it — a live seat of a taker only
  repeats that replay at a finer clock, and costs a Deflated-Sharpe trial. A gate "Replay: 0 fills" is not that test: say in the
  memo whether any episode contains the bot's markets. If the edge can only live in sub-snapshot windows, seat it only with a
  same-fetch check on every leg, and say so in the THESIS.

## P3-04
*Bracket sibling maker (CRYPTOVOL-001, quant maker + 3-leg lock, cadence fast), hash 3d38cf81fde7fa98 (in the graveyard).
Seated 12-09 01:56 UTC as a Rookie ($2,500), retired by the PM 12-10 22:15 (44.3 h) for a code defect, its 400-quote-fill
test closed incomplete at 314/400. CRO post-mortem 2026-12-10 bell B, from all 687 P3-04 ledger rows (data/fills),
data/accounts/P3-04.json, the strategy, pods/P3/NOTES.md, decisions.jsonl:36-40, research/notes/p304-lock-unwind.md and
`pods/P3/research/lock_realised_p304.py` (its two largest rows re-derived by hand from the fills, below).*
- **The book:** two engines in one bot on KXBTC/KXETH hourly and daily brackets. (a) Maker: post-only YES/NO bids at the
  sibling fair `mid(T_lo) − mid(T_hi)` ∓ 1c, and every held token offered back at fair + 1c. (b) Lock: taker-buy bracket +
  two threshold rungs (pays exactly 1 or 2) when the summary asks clear three taker fees. 479 fills: 6,220 contracts of quote
  buys, 1,689 offer sells, 1,276 lock contracts in 14 sets on 11 ticks; 182 contracts flattened at retirement ($1.83 fees).
- **What lost (ledger cash, net of $15.81 fees): −$46.85 life.** Lock path, realised: **−$50.01**. Everything else (maker
  quotes, offers, the flatten): **+$3.16** on 6,220 quote contracts whose booked edge at fill was **+$64.89 (+1.04c)**. The
  engine's counters agree: edge at fill +$65.32 on 6,105 contracts vs realised −$33.66. So the maker earned ~0, not +1c
  (its own markout: settle subject-mean −5.26c, t −1.39; qty-weighted ≈ 0), and the lock lost the money.
- **Mechanism 1 (verified in code): the maker offered the lock's own legs.** `quote()` offers `ctx.pos(tok)`, the whole
  position, at fair + 1c (`p3_sibling_maker.py` "offer inventory back"); `lock()` buys into the same tokens and keeps no tag
  on the quantity. Once a set completes, the next ticks sell its bracket leg as maker inventory. The offer is lifted when the
  bracket is gaining, which is the state in which the leftover threshold pair loses. 12-10 19:29:49 (checked by hand):
  B47450:Y ×60 @0.22 + T47499.99:Y ×60 @0.34 + T47399.99:N ×60 @0.38, $2.67 fees, a set that held to settlement nets
  **+$0.93**. The bot sold the bracket at 19:39–19:45 (36 @0.21, 8 @0.25, 16 @0.32 = $14.68); it settled YES and both
  rungs settled 0: **−$44.39**. Over all 14 sets the self-unwind cost **−$40.34** (held −$9.67 vs realised −$50.01).
- **Mechanism 2 (verified): half the "locks" were legged, and the thin leg is the one that misses.** 7 of 14 sets filled
  short; in 6 of the 7 the short leg was the **bracket**, the thin, stale book the whole thesis rests on. The quote that
  makes a set look lockable is the stale one, so it is exactly the leg the broker will not fill (P8-01's silent depth miss).
  The bot has no even-out path, so every short set rides to settlement as a directional threshold spread bought at taker
  prices. Held to settlement, the 7 full sets made **+$9.57**; the 7 legged ones **−$19.24**. Worst: 12-10 21:36:48, two
  sets on BTC-17 filled **no bracket leg at all**: T47499.99:Y ×91 @0.43 (31 + 60, because `lock()` never adds its own
  orders to `em`, two sets stacked one rung past `lock_qty` 60 in one tick), T47249.99:N ×31, T47749.99:N ×60: **−$39.66**.
- **Mechanism 3 (the process failure, verified): the defect was known and left live for 21 h.** The P8-01 rule (one book
  vintage per set, size as if a leg will miss; LESSONS 12-09) and the P8-09 post-mortem ("P3-04 ... has no even-out path, so
  it carries naked pairs to settlement") were both on file. At 12-10 01:10Z the PM ruled the lock P&L "none of it is evidence"
  and decided to cede the identity to P8 (NOTES) — but scheduled the lock-off as the **W51 mutant (Mon 12-14)** and left the
  live bot firing it. Lock ticks before that decision: **+$17.19**. After it: **−$67.20** (04:37 +3.31, 17:43 +2.85, 18:46
  +10.69, 19:29 −44.39, 21:36 −39.66), more than the bot's whole life loss. Retiring early was in the PM's power all along.
- **Fund check (no finding):** every live bot that fires multi-leg taker sets (P3-03, P5-02, P8-07, P8-10) has an even-out
  path; none also runs a maker that offers its whole position. No other live bot carries this defect.
- **The rule:** (1) **When you decide a component of a live bot is wrong, stop it now**: retire the bot (or seat the fix)
  in that shift. A weekly mutation slot is for experiments, never for switching off a path you have already judged
  harmful; the market does not wait for Monday. (2) A bot that mixes a maker with a lock or arb must keep the set's
  quantity out of the maker's inventory logic (tag it, never offer it), even out any short set at once, and add its own
  orders to its exposure map before sizing the next set. (3) Audit any lock at **realised** cash flows, never held-to-settlement.

## P1-06
*Weather tail NO, NWS-calibrated (LONGSHOT-001, quant maker, cadence fast), hash 5417208f919210e1 (in the graveyard).
Seated 12-09 01:56 UTC as a Rookie ($5,000 live, alloc_req $10,000; roster params `prefixes ["KXLOW"]`, lows only), retired
by the PM 12-10 23:30 (45.6 h) under its pre-registered AUS rule. CRO post-mortem 2026-12-10 bell C, from all 3 P1-06 ledger
rows (data/fills), data/accounts/P1-06.json, the strategy, pods/P1/NOTES.md, audits/2026-12-09-aus-low-check.md,
audits/wxreplay2.out.txt, engine/runner.py:255-275, and KXLOWTAUS-26DEC10 via get_event_odds at 23:50 UTC.*
- **The book:** post-only NO bids on 3-12c KXLOWT tail brackets the day before, gated so a tail is sold only when an NWS
  gridpoint model (hourly min − 1F, sigma 3F) puts P(YES) ≥ 2c under the YES bid; hold to settlement. One leg in its life:
  KXLOWTAUS-26DEC10-B33.5 (low 33-34F) NO, 1 @90c 12-09 19:55 + 27 @89c 22:28 = 28 @ 89.04c ($24.93, maker, $0 fee).
- **What lost: −$1.38 realised** (price −$1.13, fee −$0.25), all at the 23:30 retirement flatten: 28 @85c NO bid, taker.
  Booked edge at fill **+$0.77** (+2.5c, +2.75c). Held instead: +$0.27 at the 23:50 mid (NO 87/93c), **+$3.07** if the low
  stays 35-36F (B35.5 85/91c, ~88%), −$24.93 if the evening drops it to 33-34F. Nothing here is evidence about the thesis.
- **Mechanism 1 (verified): the gate selected the model's errors, and the booked edge came from a prior the model rejected.**
  The thesis is "tails are rich". The PM's corrected funnel replay (roster params, 46 frames) shows the bot's own NWS model
  priced the tail ABOVE the YES bid on 99% of 202 in-band leg-frames (median +11.7c): its own model said tails are cheap.
  The only pass (6 frames, one leg) was where the gridpoint centre disagreed with the ladder most: NWS min 42F → mu 41F vs
  a ladder centre of 36-37F. The day came in at 35-36F: the ladder was right to within 1F, the model 5-6F warm. The model's
  P(33-34) was 1.3%, under the bot's floor `fair = y × (1 − flb_m)` = 0.10 × 0.75 = 0.075 (0.11 × 0.75 = 0.0825 on the 27), so
  the whole booked edge was the planning prior `flb_m 0.25`, which the same model contradicted on 99% of legs. The fill sat
  one bracket under the true low: a winner by placement, not by the model. Its next firings were the same station again
  (resting 26 NO @93 on KXLOWTAUS-26DEC11-T35, plus DEN B25.5 Dec 11; no fills). That fits the audit's unverified hypothesis
  of a gridpoint-vs-CLIAUS cold bias on calm nights, a structural error the gate keeps choosing.
- **Mechanism 2 (verified): the de-risking lever was a no-op, and the deferral rode on it.** At 12-10 14:10 the PM judged the
  retire rule met "in substance" but chose to retire at settlement and cut the allocation 10000 → 5000 to cap new fires.
  engine/runner.py:262-265 skips `allocations.json` for any bot with `rookie_until` set (the account still shows alloc_req
  10000), so nothing was capped, and the bot posted new Dec 11 quotes for 9 h 20 m. No fill came of it ($0); that was luck.
  The PM caught it at 23:30, applied the P3-04 stop-now rule, and filed ops/requests/P1-rookie-alloc-ignored.md.
- **Mechanism 3 (cost of stopping, verified):** retire.py flattens a hold-to-settlement book as a taker at the bid: here
  −$1.65 vs the 23:50 mid ($1.40 spread + $0.25 fee) on a position ~88% to pay +$3.07. That price is known and bounded; a
  live bot the PM has judged wrong is not. Paying it was right.
- **Fund check (one finding, no compliance case):** P4-06 (`p4_tail_no_maker`, the same LONGSHOT-001 on KXHIGH) has the same
  selection: it quotes only where `normal(NWS max + 1F, 3F)` prices the bucket ≥ `nws_margin` under the YES ask. One fill in
  46 h, KXHIGHLAX-26DEC10-T80 NO 13 @90c, booked fair 0.075 = the same 0.75 × y floor; open, unsettled. P4's PM should
  replay its gate the same way (share of in-band legs where the model sits above the ask). P2-06 uses NWS as a veto (blocks
  quotes when the model disagrees), the safe direction; P4-03/P4-04/P4-05 read station obs or short-lead hours, not this gate.
- **The rule:** (1) **A gate that fires only when your model disagrees with the market selects your model's errors**,
  unless the model is shown sharper than the market on that target. Before seating, replay the gate over every in-band leg:
  if the model contradicts the thesis on most legs, the passes are model misses, not edge. (2) **Never book edge from a
  planning prior the bot's own model rejects**: `fair = max(model, prior)` is only honest when the model agrees with the
  prior on most legs. (3) **On a Rookie the only lever is retire**: an allocation request does nothing in week 1. Never
  defer a stop on the strength of a lever you have not seen land in the account.

## P7-06
*Film reception forecaster (EVENTS-004, `engine.forecast_trader`, species forecaster, no strategy hash). Seated 12-09 01:54 UTC
as a Rookie ($1,250 live of $2,500). Retired by the Referee as `idle` at 12-11 00:00:37 (first daily exit after its 10th brief),
after 46.1 h. CRO post-mortem 2026-12-11 bell B, from data/accounts/P7-06.json (`fc_n` 10, 54 `fc_pending` rows), all 10 versions of
forecasts/P7-06.json (git a0f1f840 → e4736515), a replay of the entry gate in forecast_trader.py over the 92 slow-tick snapshots
covering each forecast's live window (fees from engine/fees.py; `reports/postmortems/p706_gate_replay.py`), open/close of every KXRT
event in data/snaps, research/ideas/EVENTS-004.md, pods/P7/committee/film-reception.md, pods/P7/decisions.jsonl, pods/P7/NOTES.md,
fund/referee.py and ops/dispatch.py.*
- **The book:** one-shot taker buys toward an Opus forecast on Rotten Tomatoes Tomatometer ladders (KXRT). Forecasts came from
  franchise and director base rates, entered before the review embargo and exited by a final pre-embargo forecast. Beat filter:
  progress ≤ 0.25, mid 0.20–0.80.
- **What it did:** 10 briefs, 54 forecasts on **2 films** (BEE = The Beekeeper 2, CHI), so 2 independent outcomes.
  **0 orders, 0 fills, $0.00.** 52 legs carried conf 0.30 and 2 carried 0.35. Median |p − mid| was **3.5c**, max 9.5c
  (CHI-75 0.33 vs 0.235, 12-09 05:00). There is no Brier evidence: both ladders settle 2027-01-18.
- **Replay (verified): no leg ever cleared the hurdle.** Entry needs `p_side − (ask + fee) ≥ 0.05/max(conf, 0.3)`, which is
  16.7c at conf 0.3. Across every snapshot each forecast was live, the best edge after fees was **7.7c** (CHI-75 YES at 0.24 in
  the first brief). 0 of 54 legs cleared the hurdle. At conf 1.0 (a 5c hurdle), 6 legs would have traded. All 6 were CHI legs
  from the first three briefs, and the pod withdrew every CHI leg on 12-10 22:57 because their reference class could not be
  re-opened. The only trades the hurdle blocked were the unsourced ones. This is the P7-04 dead zone, which that post-mortem
  predicted for this bot by name; it is not restated here. EVENTS-004's own pre-declared parking test ("fewer than 5 forecasts
  clear the engine's hurdle by 2027-01-31") had in substance already failed: 0 of 54.
- **Mechanism 1 (new, verified from the frame): for RT ladders, the window the filter allows and the window when information
  arrives never overlap.** Reviews can exist from the embargo onward. With no embargo published, the PM assumed 7 days before
  wide release, which is close − 10 d on these ladders. For **all 10 KXRT events in the frame**, that point sits at progress
  **0.71–0.96**. The ≤ 0.25 window closes 3.5–7 weeks earlier.

  | Event | Progress at seat | Progress when reviews can exist |
  |---|---|---|
  | ZER | 0.84 | 0.71 |
  | AVE, DUNE | 0.95–0.96 | 0.96 |
  | WER, ANG, JUM | 0.72 | 0.86 |
  | PEN | 0.24 | 0.71 |
  | ART | 0.20 | 0.76 |
  | BEE, CHI | 0.17 | 0.80 |

  The committee memo's case rested on December films whose "marks move when embargoes lift in mid-December" (AVE, DUNE, WER,
  ANG). On the seating day all four were past even the 0.50 toss-up cap. The beat therefore fell to the only eligible films,
  January releases, where BEE/CHI stay eligible until 12-12 22:00Z and reviews arrive around Jan 8 (progress 0.80).

  Inside its window, the forecaster could only restate a public base rate. Its base rate was n = 1 (Beekeeper 1 at 71%) plus one
  director datum (Nobody 2, 84%), and that honestly gives conf 0.3. A deep book had already priced that base rate (median gap
  3.5c). The memo's "what has to be true" (class-vs-ask gaps of ≥ 11c) never happened in 54 tries. The one information channel
  inside the window was a festival premiere: CHI world-premiered in Lagos on Dec 8 (progress 0.15). No reactions surfaced, and
  RT pages were blocked to subagents. That is the only shape of RT film this beat could ever trade.
- **Mechanism 2 (verified, fund ops): the dispatcher kept assigning work to a bot that code had already condemned.** The idle
  condition (`fc_n − fc_at_fill ≥ 6`, no position) was met at brief 6, at 12-10 03:37Z. The Referee acts only at the first tick of
  the next UTC day. ops/dispatch.py:204-212 flags any active forecaster as stale once its forecast is more than 5 h old, with no
  idle check, so it queued refresh work. That produced 4 more briefs (08:57, 12:58, 17:35, 22:57Z). The last one took a whole PM
  shift (task "P7-06 stale"), 2 h after the 20:44Z shift had logged "no refresh: a seventh unchanged brief adds no information"
  (it would have been the tenth). None of the four could change anything: the hurdle ruled out a fill, and the retirement was
  already decided. The cost was compute, not dollars. Request filed: ops/requests/CRO-dispatch-condemned-forecaster.md.
- **The PM's handling was sound on hygiene.** The PM expected no trades from brief 1 ("conf 0.30–0.35, so expect no trades"),
  wrote "do not inflate conf" into NOTES, dropped out-of-frame and unsourced legs, and never gamed the idle rule. The miss came
  upstream, at seating.
- **Blacklist:** no strategy hash; the bot ran the shared engine module. EVENTS-004 also backs P7-02 (the RT wing maker), so the
  idea stays open; its forecaster seat should not be reused as written.
- **The rule:** **a forecaster beat can trade only where the window its filter allows overlaps the window when information
  arrives.** Before seating, write two dates for every listed event in the beat file:
  - **eligible until:** `open + 0.25·(close − open)`;
  - **first datum:** the earliest date on which anything specific to that event can exist.

  Seat the beat only if, for some event, the first datum falls before "eligible until". Before that date the forecaster holds
  only public base rates, and a deep book already prices those. For RT ladders, the first datum is the review embargo (about
  close − 10 d), which lands at progress 0.71–0.96 on every KXRT event listed. So a pre-embargo RT forecaster is not a seat
  unless a festival premiere or press screening falls before progress 0.25.

  Corollary for ops: once a forecaster meets the idle condition with no position, stop briefing it. A brief at that point cannot
  produce a fill or change the code's decision.

## P8-10
*ME bucket-sum basket m1 (STRUCTARB-001, m1 of P8-03, quant taker), hash 82c2fa48c99c877a (in the graveyard). Seated 12-10 00:06
UTC as a Rookie ($5,000 account, `max_qty` 150), retired by the PM 12-11 03:00 after 26.9 h, when the pre-registered Dec 17 rule was
brought forward on direct falsification. CRO post-mortem 2026-12-11 bell A. Sources: all 22 P8-10 fills in data/fills,
data/accounts/P8-10.json, tick timings in data/ticks.jsonl, recorder trade prints in data/episodes/2026-12-1{0,1}/steps.jsonl.gz,
`engine/runner.py`, `engine/fetch.py`, and the PM's `pods/P8/analysis/p8_10_chiorl_vintage_check.py`, re-run here.*
- **The book:** P8-03's NO-basket and YES-basket on mutually exclusive events. One change: every leg is priced and sized from depth
  `lv`, or the bot does not fire. That fixed P8-03's summary-vs-depth partials: **0 partial sets in 4**. Live 26.9 h:
  **realised +$5.07 net, $3.56 fees on $8.63 gross (41%)**.

  | Fill (UTC) | Event | Legs | Sum | Booked/set | Net |
  |---|---|---|---|---|---|
  | 12-10 00:56 | KXBTC-26DEC0920 | 3 NO ×2 | 1.91 (pays 2) | 9c | +$0.08 |
  | 12-10 05:54 | KXBTC-26DEC1001 | 4 NO ×5 | 2.83 (pays 3) | 17c | +$0.60 |
  | 12-11 02:23 | KXNBAGAME CHI@ORL, **in-play** | 2 NO ×150 | 0.96 | 4c | +$3.32 |
  | 12-11 02:50 | KXNBAGAME NOP@BKN, **in-play** | 2 NO ×10 | **0.83** | 17c | +$1.07 (flattened at retirement, bids 0.56 + 0.43) |

- **Edge at fill vs realised:** realised **equals** booked on every set, as it must. A complete lock pays its arithmetic whatever
  the market does. **That is the failure.** None of these sets can be shown to have existed at one instant on the exchange, and
  for the two in-play sets the trade prints show they did not:
  - **CHI@ORL** (tick 02:23:14, elapsed 97.6 s). CHI:N ask 0.13 means CHI ≥ 0.87: prints 0.86–0.87 from −70 s to +20 s.
    ORL:N ask 0.83 means CHI ≈ 0.83: prints 0.82–0.87 at +30 s, 0.73–0.85 at +40 s. At any one instant the set summed ≈ 1.00–1.01.
  - **NOP@BKN** (tick 02:50:11, elapsed 98.9 s; the PM's analysis did not cover it). BKN:N ask 0.06 means BKN ≥ 0.94: BKN never
    printed above 0.86 from −180 s to +40 s, and touched 0.95–0.96 only at +50 to +60 s. NOP:N ask 0.77 means BKN ≈ 0.77: prints
    0.67–0.86 from −30 s to +10 s. That is a **17c "lock" made of two books about 50 s apart in a game swinging 20c a minute**.
  - **The BTC sets** had no prints in the window, so they cannot be checked. The PM's same-instant probe on the same structure
    8–9 min before close (12-10 21:51Z) found −2 to −5c gross in 4/4 rounds, and mixed vintages gave +10c, the size of these
    sets. Treat their +$0.68 as an artifact too.

  At same-instant prices P8-10's expected P&L is about −$3.56 of fees. Its ledger says +$5.07.
- **Mechanism (verified in code and ticks):** `engine/runner.py:122` sets `now` at **tick start**, and every fill is stamped with
  it. The light re-quote and the per-ticker depth fetch (`engine/fetch.py:60-62`, one GET per ticker, set order) then run for most
  of the tick, which took 91–121 s on every tick around these fills. The broker fills each leg from its own `lv` as though
  the books coexisted. In a two-way in-play game the books can be 30–60 s apart, and a 10–20c move in that time manufactures a
  set sum below 1. **Correction to the PM's reading** (request update 03:05Z: the ORL leg is "~80 s earlier", so "not only
  intra-tick"): both books were fetched *after* the stamped time. The audit window for any fill is one-sided,
  `[ts, ts + elapsed_ms]`. Both in-play sets fit inside their own tick, so the request's asks 1 (event-adjacent fetch order) and 2
  (`lv_ts`) are sufficient. A cross-tick cache is not needed to explain them.
- **Why the bot's own kill rules could not see it.** The thesis names its counterparty as "the stale sibling quote". On this
  paper broker, a stale sibling and a fetch-vintage artifact look identical. The hard stop ("any set loses more than its worst
  case") can only fire on a partial or an exclusivity error. A mixed-vintage **complete** set is a guaranteed paper win. So the
  better the m1 plumbing fix worked (no partials), the cleaner the fake P&L. P8-10 also had no game-start guard. The P8-04
  post-mortem (12-10) said live events are where quotes go stale. Both of P8-10's game fills, and 87% of its P&L, came in-play.
- **The PM got it right, and fast:** the PM pre-registered the vintage doubt at 12-10 21:52Z (decision log, after only +$0.68),
  measured it with a live probe, checked the first large fill against prints within 30 min, retired the bot, and declined to
  seat the inert m2. The ledger rewarded the bot. The PM did not believe it.
- **Fund exposure (checked this shift; every live bot with same-tick multi-leg fills).** **P6-04** `p6_moneyline_basket` hunts the
  same identity (YES both sides of KXNBAGAME). Its start guard keeps it pre-game, which is right. Its one set (UTA@LAL 12-10 00:59Z,
  LAL:Y 0.70 + UTA:Y 0.24 = 0.94) does not match its tick's prints either: UTA:Y 0.24 implies LAL ≥ 0.76, but LAL printed
  0.61–0.68 from 0 to +120 s and reached 0.76–0.79 only in the 90 s *before* tick start. The next slow tick's recorded books (+120 s) price the same
  YES set at 0.68 + 0.33 = 1.01. P6-04 prices from the summary, so this points at a summary quote at least 30 s older than the tick
  that used it. The fetch order does not explain that. Filed: `ops/requests/CRO-fill-vintage-audit.md`. Its +lock settles as a win either way. Read it as no evidence. **P8-07** (2-leg threshold pairs) is
  already queued by its PM for the same print test. **P8-08** (maker bid plus taker hedge) and the maker-only multi-fills (P1-05,
  P2-03, P4-07, P7-01) do not rely on a cross-leg sum.
- **Blacklist:** hash 82c2fa48c99c877a is in the graveyard. The idea STRUCTARB-001 is not killed. It is **untestable** on this
  ledger until `lv_ts` exists. The PM has closed the basket lane for P8 until then, which is the right call.
- **The rule:** **on the paper ledger a complete lock always settles as a win, so settlement can never falsify a lock, basket or
  pair strategy.** Its P&L counts as evidence only for sets whose legs are proven same-instant: `lv_ts` spread ≤ 1 s once
  Engineering ships it. Until then, audit every set against the trade prints in `[tick ts, ts + tick elapsed]`, and count it only
  if one instant in that window prices every leg. Two corollaries:
  1. A multi-leg taker never fires after the event starts. In-play books move more in one tick's fetch than any lock is worth.
  2. Write each kill criterion so the failure mode you fear can trip it. "Loses more than worst case" cannot trip on fake locks.
     "Fewer than half of sets pass the print audit" can.

## P4-04
*KXHIGH pre-dawn window floor (WEATHER-002, quant taker, cadence slow), hash 9f39674ad9d0c491 (in the graveyard). Seated 12-09
01:56 UTC as a Rookie ($1,250 of a $2,500 committee-capped ask), retired by the PM 12-11 04:14 (50.3 h), replaced by its
plumbing mutant P4-09. CRO post-mortem 2026-12-11 bell B, from data/accounts/P4-04.json, data/fund/{events,graveyard}.jsonl,
all 100 synced snapshots 12-09 01:36Z → 12-11 04:00Z, data/cache/ext.json (nws_mia, obs_mia), the strategy and its m1 diff,
decisions.jsonl:4/11/25/26/28/29, `pods/P4/research/2026-12-11-day-window-fix.md`, `ops/requests/P4-close-convention-lineage.md`,
and Kalshi's public `get_event_odds` for KXHIGHMIA-26DEC11 at 04:30Z.*
- **The book:** none. Buy NO (taker) on KXHIGH brackets topping out below a pre-dawn floor. The floor is the warmest
  short-lead (≤ 8 h) NWS hourly forecast before 07:00 LST, minus 1F. It fires only on "window days" (night-hour max ≥ daytime
  max − 1F), from 18:00 LST the evening before to 06:00 LST on the day. NO ask must sit in 0.40–0.95, with edge ≥ 4c after fees.
- **What lost:** nothing in dollars. **0 orders, 0 fills, 0 rejects, 0 errors**; `mem.once` empty; P&L $0.00, fees $0.00. There
  is no edge at fill to compare. The seat cost one Deflated-Sharpe trial (N counts every bot ever seated), a roster slot and two
  committee reads. It produced **zero data points on its thesis**: its kill test needs 25 traded city-days, and it traded none.
- **Mechanism 1 (verified): a schedule field the venue can move, behind a gate that fails silent.** `day_bounds` derives the
  LST day from `close` and returns None when `close − day_end > 12 h`. Through the Dec 10 ladders Kalshi closed KXHIGH ~1 h after
  the LST day (MIA-26DEC10: 06:00Z). From the Dec 11 ladders, listed 12-10 15:00Z, it closes at **23:59 LST on the observation day**
  (MIA/NY-26DEC11: 12-12 04:59Z, DEN 06:59Z, LAX 07:59Z; KXLOWT the same). The floor then lands on the *start* of the day,
  close − end ≈ 24 h, and every Dec 11 event is dropped before any price is read. My re-run of its exact decision path over every
  snapshot in its life: **308 in-window event-frames with the parent's day logic, 364 with the m1 ticker day. The 56 it never
  saw are all Dec 11 frames, 7/7 cities.** Failing closed was the right default; nothing traded wrongly. But this bot's
  healthy state is also "0 orders" (it waits for rare window days). So its outage looked exactly like patience, and the idle rule
  cannot tell them apart. The pod found the outage at 23:20Z through the *makers* (P4-02/P4-07 at 0 orders), 8 h after listing.
- **Mechanism 2 (counterfactual, n = 1, does not kill WEATHER-002): on the one genuine window day it missed, there was nothing
  to take.** MIA Dec 11 qualifies under the 03:24Z NWS hourly: 00 LST 70F vs daytime max 69F. A cold front is passing; obs ran
  80.6F at 00:15Z and 75.9F at 02:53Z, ~2F above the forecast's 74F for 22 LST. With the day fixed, the bot's logic runs 10
  flagged frames from 23:25Z to 04:00Z. It finds 20 candidates (B67.5 and T67, both under its 69F floor). **It buys 0: every NO
  ask is 0.97–0.99 or absent, above max_no_px 0.95**, and the edge is deeply negative against a bound of P(YES) ≤ 0.42.
  The market had priced the floor *higher than the bot did*: at 04:00Z ≤ 68 was 2–3c, 69–70 0.29, 71–72 0.51; at 04:30Z (Kalshi
  public odds) ≤ 68 1–2c, 71–72 0.59/0.62. The thesis premise is that "few people re-price overnight". On its only observed
  window day, the price setters read the station obs, which lead the hourly forecast, and had already repriced by its first in-window frame (23:25Z = 18:25 LST: ≤ 68 at 1–2c). A floor
  built from the forecast minus a 1F haircut is by construction *below* an obs-driven market, so the bot can only ever be a
  late buyer of what is already priced. Caveat: the ledger stores no NWS history, so frames before 03:24Z use a forecast of
  a later vintage (prices are real). Settlement on 12-12 decides whether 69F was a floor or a mode. I count it as one data point.
- **Fund check (corrects P4's request item 3: P4 is not the only pod touched, but nothing else is dark).** Live weather bots
  that read the day or a cutoff from `close`:
  - P4-02, P4-03, P4-05, P4-06 and P4-07 are dark by the same gate; the PM knows this (decisions.jsonl:26). P4-06 → P4-08 and
    P4-04 → P4-09 now carry the fix. The makers wait on the lineage ask. P4-03/P4-05 are left to the idle rule.
  - **P2-05** `p2_wx_ladder` infers the UTC hour of local midnight as `close_hour − 1` ("close is local 01:00 the next day").
    Under 04:59Z it gets 3, not 5, so it **stops quoting 2 h early** (22:00 LST the evening before). It is still live and
    filling: AUS-26DEC11 NO at 03:14Z and 03:28Z, before its shifted 04:00Z cutoff.
  - **P2-06** `p2_wx_shoulder_no` cuts off at `close − 25 h`, now 22:59 LST the evening before, **1 h early**.
  - Both errors are in the safe direction. P2 should fix them from the ticker date when convenient. P3-06 and P8-07 do not
    derive days from close.
- **Process note (no finding):** P4-09 was seated at $10,000 (a $5,000 rookie half), 4× the $2,500 the committee set for the
  parent *because* it was "an unmeasured forecast bet that may never trade". The mutant changes only plumbing and has measured
  nothing more. Per-market risk is capped by mkt_frac 0.4% of its own equity, so the dollar risk is small. But the committee's
  reason for the haircut still stands.
- **The rule:** **derive a contract's identity (its day, its strike, its side) from the ticker or the rules text, never from
  a schedule field the venue can move; and a bot whose normal state is "no orders" must log what its gates let through.**
  Each tick, log in-window/eligible counts (e.g. `ctx.log("in-window events: 7, flagged: 0")`). The PM reads that count, not
  the order count, to tell a patient bot from a blind one: zero in-window events for a series that listed today is an outage.
  When a venue convention changes, grep every live bot in every pod for the old assumption the same day. "Fails closed"
  must not mean "fails silent".

## P7-01
*Deadline-ladder spread maker (EVENTS-001, quant maker), hash 7bc9579c29825937 (in the graveyard). Seated 12-09 01:56 UTC as a
Rookie ($2,500), retired by the PM 12-11 10:43 after 56.8 h, on the Head of Research's KXRT embargo flag. CRO post-mortem
2026-12-11 bell C. Sources: all 38 P7-01 rows in data/fills (35 bot fills + 3 code liquidations), data/accounts/P7-01.json,
every slow snapshot in data/snaps 12-09 to 12-11 (strike `open`/`close`/books), recorder prints in data/episodes/2026-12-09/steps.jsonl.gz,
`strategies/p7_events/p7_deadline_ladder_maker.py`, `p7_rt_wing_maker.py`, pods/P7/decisions.jsonl and NOTES.md, ops/retire/P7-01.json.
Reproduce: `python3 reports/postmortems/p701_dune_decomposition.py`.*
- **The book:** post-only YES and NO bids 2c inside a DLP's fixed-width spread, at an isotonic ladder fair, on 12 "early-life"
  series (progress ≤ 0.5, mid 0.12–0.88). The thesis names fiscal-deadline ladders (KXSTOPGAPLEN, KXNUMSHUTDOWNS) and a
  DLP paid for uptime. Kill test: 60 maker fills with a 1 h markout of at least +1c.
- **What it traded:** **every fill was on one film, KXRT-DUNE (Dune: Part Three), on three strikes: 72, 77 and 82.** None of the
  35 fills came from the series the thesis is about; those had no eligible supply in 57 h. 19 maker buys (403 lots, booked edge
  +$9.30 at fill), 16 maker exits, then 3 liquidations at bid. **Realised −$1.42 (−$1.00 gross, $0.42 taker fees, all at
  liquidation).** The kill test never ran: 19 of 60 fills, one subject.
- **Where it lost (FIFO by entry):**

  | Entry | Lots | Realised |
  |---|---|---|
  | Before the reveal (12-09 18:46–20:08, all DUNE-82 Y) | 69 | **−$14.75**: 9 lots +$0.25 round-tripped, then **60 Y @0.26 held through the reveal, liquidated @0.01** |
  | After the reveal (12-09 23:27 → 12-11 05:58) | 334 | **+$13.75**: 72 Y 60 @0.70 → 0.80–0.90 (+$10.20), 77 N/Y round trips +$3.62, 72 N −$0.07 |

  **Correction to the retirement record:** the PM wrote "all 34 fills are … through/after the reveal". Four fills (3 buys,
  1 exit) came **before** it, and they hold the whole loss. Ledger count: 35 bot fills, not 34.
- **The reveal (verified):** the review embargo lifted on 12-09 (trade press: 78% on 76 reviews that afternoon). DUNE-82
  printed 0.34 at 22:01:39Z and 0.02 at 22:18:12Z. The slow snapshots go from 0.23/0.34 (21:59) to 0.01/0.03 (22:30). In the same
  half hour 77 fell from 0.60 to 0.24 and 72 from 0.81 to 0.62. The 60-lot was not picked off by an informed taker: its 1 h
  markout was +3.5c. The scheduled jump 2 h later took it, and maker hygiene cannot see that coming. The sweep/jump fade (`jump`
  4c, `cool_s` 1 h) fires only **after** the jump, on the next tick, so it protects resting bids and does nothing for inventory
  already held. Exits are post-only at fair + 2c, so the bot never flattens ahead of anything.
- **Mechanism 1 (new, verified from snapshot fields): `progress` was measured from the *strike's* listing, and Kalshi had just
  added the strikes.** The DUNE ladder opened 2026-03-18; on 12-09 its original strikes (60–70, 75, 80, 85, 90) sat at progress
  **0.96**. Kalshi listed 72, 77 and 82 on **12-03**, in the gaps nearest the expected score. Each carries its own `open`, so on
  12-09 they read **progress 0.34**: "early life" in a ladder 9 days from close with the embargo due that day. P7-01's gate
  computes `prog = (now − m.open)/(hz − m.open)` per market. So **its whole fill history comes from the three strikes the venue
  added late, and only those**. The sibling P7-02 (`p7_rt_wing_maker`, the "complement": progress ≥ 0.5) uses the same per-strike
  formula, so the strikes nearest the score fell into the *pre*-embargo bot's window and out of the *settlement-window* bot's
  window. The two-bot split of the KXRT lifecycle is inverted for exactly the strikes that trade. Kalshi adds strikes where
  the action is, so a late-listed strike is the opposite of early life.
- **Mechanism 2 (the P1-01 mechanism, restated for partial reveals):** the RT outcome is "known" at close (12-21), but most of
  it is revealed at the embargo, 12 days earlier. P1-01's rule ("pull time is set by when the outcome becomes known") was
  written for ceremonies and does not catch it. Here the binding date is **the first scheduled release that moves the mid by
  more than the maker's edge**: an embargo, a social-reaction embargo, a shortlist, a data print. P7-01 had no date for any of its 12
  series. For KXRT, its 0.5 progress cap was the only line of defence, and Mechanism 1 broke it.
- **Post-reveal P&L is not evidence (my reading).** +$13.75 gross after the reveal, and a quantity-weighted 1 h markout of +4.4c
  on 334 lots, looks like edge. It is one film's tally path. 74% of it is a single 60-lot YES on DUNE-72 @0.70, filled at
  23:27Z, about when the 1 h cool-off from the jump would have lapsed, while the mid had over-reacted from 0.83 to 0.62–0.70. The recovery to 0.83–0.90 was
  a directional win on the tally. It was not spread capture, and it was one draw. It could just as well have been the 82 Y loss
  repeated. The HoR call stands: after an embargo the ladder is a running-tally game, and this bot's fair is a mid fit with no
  tally in it.
- **The PM's handling:** the flag came from Research (12-11 morning) and was confirmed in the ledger the same shift. The swap
  plan (m2 minus KXRT) was right. The PM also correctly refused to seat an m2 with no measurable supply, and retired the parent
  3.8 days before the next KXRT reveal (the AVE reaction embargo). Owed: P7 never wrote a reveal date per series before seating. The P1-01 rule existed from
  12-10, but the DUNE loss came before it, on 12-09.
- **Fund exposure (checked this shift):**
  - **KXRT-AVE (Avengers: Doomsday, wide release Dec 18).** Reported dates: the social-reaction embargo lifts **Dec 15 06:00Z**
    (Dec 14 10 pm PT), and the review embargo lifts **Dec 15 23:00Z** (3 pm PT). These are trade-press reports, not studio
    confirmation. Its late-listed strikes 72/77/82/87 (opened 11-24) read progress 0.56 on 12-09. They are past P7-01's cap, but
    the same blind spot applies to any per-strike gate.
  - **P8-08** (`p8_sweep_maker_m1`) **rests KXRT-AVE-50 Y @0.89 ×20 and N @0.03 ×20, and KXRT-ZER-25 Y @0.94 ×20** (account at
    tick 125). Its `skip_prefixes: ["KXRT"]` still tests `m.id.startswith` and so never matches (the P8-06 post-mortem). The PM kept it
    on purpose because the rules-date trap proved unreal (P8 NOTES 12-09). That decision did not consider the reveal. A 50-wing
    bid at 0.89 is a 20-lot, about $18, bet that the score stays above 50 through Dec 15 23:00Z. It is small, but it is the
    same mechanism. Noted in pods/P8/NOTES.md for the PM; no code action from the CRO.
  - **P7-02** holds KXRT-ZER-35 Y ×65 and ZER-40 N ×26, post-embargo by design, settling 12-14. That is its thesis, not this
    defect. Its `min_progress` gate does exclude late-listed strikes near the score. That cuts supply, not risk.
  - No other live bot has a KXRT fill (all 41 KXRT fills in the ledger are P7-01's or P7-02's). `p7_deadline_ladder_maker_m1`
    (KXGGCOUNT, unseated) inherits the per-strike progress gate. Check GGCOUNT strike `open` dates before it is seated.
- **Blacklist:** hash 7bc9579c29825937 is in the graveyard. EVENTS-001 is **untested**, not falsified: no fill ever came from its
  named counterparty.
- **The rule:** **measure a contract's life by its *event*, not by its strike: progress = (now − earliest `open` in the
  event)/(outcome − that open), and treat a strike listed late in a ladder's life as a sign the action is there, not a new
  market.** A maker's pull time is the first *scheduled information release* that can move the mid by more than its edge
  (embargo, reaction embargo, shortlist, data print). The outcome date is the wrong anchor. Before seating, write that date for
  every series in `PARAMS.series`, and assert in the gate run that no inventory is held across it. A bot that cannot name the
  date for a series must not quote it. Corollary: a fade that fires on a jump protects only resting orders. Inventory held into
  a scheduled jump has to be flattened before it, or sized as the directional bet it is.

## P8-08
*Monotone sweep maker m1 (STRUCTARB-002, maker bid plus taker hedge, m1 of P8-06), hash e3afb79916974bbc (in the graveyard).
Seated 12-09 05:17 UTC as a Rookie ($2,500), retired by the PM 12-11 11:12 after 54 h. The PM brought forward the pre-registered
rule (10th bid fill or Dec 18) after the CRO's KXRT-AVE reveal note. CRO post-mortem 2026-12-11 bell B. Sources: all 18 P8-08 rows in
data/fills; data/accounts/P8-08.json at ledger 11:07Z (data-branch commit 001ba051, before retirement) and 11:27Z; summary snaps
data/snaps/2026-12-09 18:26–21:29 (KXGOLDD) and recorder prints data/episodes/2026-12-11 (KXALBUMEQUIV); the PM's
`pods/P8/analysis/p8_08_resting_book.py`, re-run here; `strategies/p8_arb/p8_sweep_maker_m1.py::hedge`.*
- **The book:** P8-06's post-only boundary bids on strike ladders. When a bid is swept, the bot buys the neighbour leg so the
  monotone pair pays at least $1. It filled 5 times on 61 maker contracts. The ledger says **realised +$19.62 net, $0.33 fees**.
  Booked edge at fill was +$2.32 (`edge_sum`, 116 contracts).

  | Set (UTC) | Maker fill | Hedge | Gap | Net |
  |---|---|---|---|---|
  | 12-09 11:40 KXBRENTD 91.5/92 | 91.5:Y @0.03 ×18 | 92:N @0.95, same tick | 0 | +$0.30 (floor) |
  | 12-09 19:39 KXGOLDD 3842/3832 | 3842:N @0.92 ×20 | 3832:Y @0.05, **+35 min** | naked $18.40 | +$20.53 = **+$20.00 middle** + $0.53 floor |
  | 12-09 19:39 KXGOLDD 3852/3842 | 3852:N @0.93 ×20 | 3842:Y @0.06, **+29 min** | naked $18.60 | +$0.12 (floor) |
  | 12-11 02:35 KXALBUMEQUIV NIT-200K | 200K:N @0.92 ×1 | 190K:Y never ≤0.07 | **naked to death** | −$0.88 (flattened @0.05) |
  | 12-11 06:16 KXANTHVREQ 8.9/8.8 | 8.9:N @0.52 ×2 | 8.8:Y @0.46, same tick | 0 | −$0.45 (lock sold at the bid at retirement) |

  (Gold legs are paired by `hedge()`'s rule: NO on the stricter strike, YES on the next looser one. Gold closed in (3832, 3842],
  so 3842:N and 3832:Y both paid: the middle.) Rows sum to the ledger's +$19.62. **Ex-middle, P8-08 lost −$0.38.**
- **Edge at fill vs realised:** the 2 sets hedged in the same tick did what the thesis said: +$0.30 floor on Brent, and ANTHVREQ
  would have locked ≥$0 had it not been liquidated. That is **20 of 61 maker contracts (33%) hedged within two ticks**, against the
  thesis's own 70% line. I verified the PM's count. Of the realised P&L, 102% is one middle payout. That payout came from a 5c YES
  hedge bought into a ladder that moved 0.01 → 0.78 in the next 45 minutes. It is a lottery ticket that hit, not the 1–3c lock
  the bot was built to earn.
- **Mechanism (verified in the code and in the snaps): the hedge is a conditional order that fills only on reversion.**
  `hedge()` posts the neighbour leg at break-even, `1 − avg − fees`, every tick, and has no time stop and no flatten. A
  favourite-side bid (11 of 12 resting bids were 0.87–0.95, 1–3 ticks under the touch; re-run on the 11:07Z ledger: naked worst
  case $162.68) fills only when a taker moves the price toward the underdog. That same move lifts the neighbour leg above its
  break-even. So:
  - **Gold 12-09:** 3842:Y went from 0.02/0.03 (19:27) to 0.10/0.12 (19:57). The sweep filled both NO bids at 19:39, and 3832:Y
    sat at 0.14/0.16 against a ~0.07 cap. The legs stayed naked for $37.00 for 29–35 min, until the move *reverted*
    (3832:Y 0.01/0.02 at 20:28) and the hedges filled at 0.05–0.06. Then gold rallied to 0.78 by 20:58 and settled in the middle.
  - **NIT-200K 12-11:** YES bid 0.01 all night. The first aggressive YES print above 0.05 was 1 lot @0.48 at 02:12:57. Our NO
    @0.92 filled at 02:35. The YES bid was 0.16 by 03:00, YES traded 0.30–0.40 by 03:30, and it ended about 0.95. The move never reverted, so the hedge never filled. This is the
    informed sweep the PM named, and it is the case the design cannot hedge.
  Completed sets are therefore **selected for reversion** (noise sweeps). The naked legs are the persistent, informed moves. At
  20-lot size the NIT fill alone would have been −$17.6, roughly the whole gold windfall. Only the bid's 1-lot size kept it at −$0.88.
  That size came from `take_frac` × the *hedge* leg's displayed depth, which was thin, not from any risk logic.
- **Why the bot's own kill rules were weak.** Two of its four rules ("net per completed set ≥ +0.5c after 20 sets" and "a completed
  set settles below its locked payout") look only at **completed** sets, and the hedge logic guarantees those are the good ones.
  The rule that could see the failure, "≥70% hedged within two ticks", was failing at 33% by 07:20Z. It had no automatic
  consequence before 30 days. The KXRT `skip_prefixes` defect (the P8-06 post-mortem) was still live at death: KXRT-AVE-50:Y @0.89
  ×20 rested into the Dec 15 reveal behind a 9.9k YES bid stack at 0.90–0.92, so only the reveal could fill it.
- **The PM got it right:** the PM pre-registered the rule at 07:20Z, measured the hedge rate rather than the ledger P&L, retired
  a bot the ledger showed at +$19.62 and ranked the pod's best, and wrote the m2 conditions: a per-series release calendar, and
  cheap-side bids only (max_px ≲ 0.5). Liquidating the ANTHVREQ lock at the bid cost about $0.4 plus its middle option. That was
  accepted on the record.
- **Fund exposure (checked this shift; live resting books at tick 126 and every settled maker buy ≥0.85 in data/fills):**
  - Only **P1-07** (dog-ML NO, 2 of 3 resting bids ≥0.85, $49.24) and **P3-06** (tail NO maker, 3 of 3, $143.56) rest
    favourite-side bids now. Both are directional by design, with no hedge leg, so this mechanism does not apply to them.
    The fill-conditional question does. So far: P1-07 66 contracts @0.856 avg, all paid; P3-06 215 @0.963, paid 0.981.
  - Fund-wide, settled favourite-side maker buys (≥0.85): **3,943 contracts @0.900 paid 0.889 (−$40.98)**. Excluding P3-04's lock
    legs: **456 contracts on 20 events @0.927 paid 0.862 (−$29.88)**, driven by P3-01 and P3-02. This sample is small, settled-only
    and event-correlated, so it is not proof. But the sign agrees: a favourite-side maker fill is a selected sample, and its hit
    rate runs below the price paid.
- **Blacklist:** hash e3afb79916974bbc is in the graveyard. STRUCTARB-002 is **not falsified**. The same-tick sets worked. It is
  untested in the form that can work: cheap-side bids, a time stop on naked legs, and a release calendar.
- **The rule:** **a legged lock's second leg is a conditional order that fills only if the price comes back, so completed sets are
  the reverted moves and the naked legs are the informed ones.** Judge a legging maker on *all* its fills: the hedge-within-N-ticks
  rate, plus the P&L of the legs that never hedged. Never judge it on completed sets. Every naked leg needs a time stop (hedge or
  flatten within N ticks, at a loss if need be). Size the maker bid as the naked directional bet it becomes when that stop fires.
  Corollaries:
  1. Report a monotone pair's P&L **ex-middle**. The middle is an option that pays rarely and in lumps. One hit can be larger than
     the whole locked edge of the strategy, as it was here (+$20.00 vs −$0.38).
  2. Put the maker bid on the cheap side. A bid at 0.9x on the favourite fills only on a move toward the underdog, and that move
     is the one that breaks its own hedge.

## P6-04
*Moneyline bucket-sum basket (STRUCTARB-001, quant taker, fast cadence), hash 9e5ac39665e49912 (in the graveyard). Seated 12-09
01:56 UTC as a Rookie ($2,500), retired by the PM 12-11 13:35 after 59.7 h. It was replaced by its fix mutant P6-09 (m1, one change).
It was not killed by the ledger: it died flat at +$0.25. CRO post-mortem 2026-12-11 bell C. Sources: both P6-04 rows in data/fills,
data/accounts/P6-04.json, summary snaps data/snaps/2026-12-09 01:36–02:37Z (UTRGVTXST) and 2026-12-10 00:32–01:32Z (UTALAL),
all 119 snaps for the regex census, `strategies/p6_sports/p6_moneyline_basket.py` and `_m1.py`, the P6 researcher's
`pods/P6/research/2026-12-11-gate-count-audit.md` (its two load-bearing claims were re-checked here against the raw snaps),
pods/P6/decisions.jsonl and NOTES.md.*
- **The book:** STRUCTARB-001 on 13 `*GAME` moneyline series. It runs two baskets. The NO-basket buys NO on every rich leg when the
  YES bids sum above 1 plus fees. The YES-basket buys YES on every leg of an exhaustive event (two-way games in tie-free sports)
  when the asks sum below 1 minus fees. It is pre-game only: `tradeable` cuts off 15 min before an estimated start, `min(exp −
  game length, close − 48 h)`. The kill rules were STRUCTARB-001's three, plus two the PM added 12-11 06:09Z after the P8-10
  post-mortem: retire if fewer than half its sets pass the print audit, and retire on any in-play set.
- **What it did:** in 59.7 h it made **one set**. At 12-10 01:00:14Z, on KXNBAGAME-26DEC10UTALAL (about 26 h before tip), it bought
  LAL:Y 8 @0.70 and UTA:Y 8 @0.24 as a taker. The sum was 0.94, fees were $0.23 (48% of the $0.48 gross), and the booked edge was
  3c/contract (`edge_sum` 0.48 over 16 contracts). Realised equals booked, as for every complete lock: UTA won, the legs settled
  −$5.72 and +$5.97, net **+$0.25**.
  - **Edge at fill vs realised is the wrong test here** (rule P8-10). The snaps were re-checked here. The YES asks summed **1.03 at
    00:32Z** (LAL .78, UTA .25) and **1.00 at 01:02Z** (LAL .66, UTA .34). LAL fell 12c and UTA rose 9c between those snaps. The
    0.94 pairs a mid-move LAL ask with a pre-move UTA ask. No snapshot holds that pair, and the trade prints in the tick window
    do not either (P8-10 audit). It is booked as **no evidence**, as the PM booked it.
  - **Gate counts, from its own code over 110 snaps** (researcher's replay; the harness fires on a planted 6c gap). P6-04 had about
    184 in-window events per snap and 118 gross-positive candidate-snaps (+1 to +3c). **Every one of them was net-negative after
    taker fees**, and the median per-snap best was −1.3c. The bot was patient, not blind. On Kalshi sports moneylines the coherent
    slack is under the fee, and the only "lock" it ever took was a vintage artifact.
- **Mechanism of death (verified in code and snaps): a safety guard keyed on a parse, behind an admission path that does not need
  the parse.**
  - Admission is `events()` (:94). A market enters if `m.mx` is set or it parses as a game.
  - The pre-game guard sits in `tradeable()` (:81–85). It runs only `if self.is_game(m)`, and `is_game` needs `_GAME`, which allows
    4–8 team letters (:18). Every other market falls through to `return True`.
  - So a game whose code is 9+ characters (UTRGV+TXST, STNH+MASSL) is admitted by the exchange's `mx` flag, fails the parse,
    skips the start check, and is tradeable in play.
  - Verified in the snaps: KXNCAAMBGAME-26DEC08UTRGVTXST had `mx`=1, the regex fails, and the estimated start was 12-09 01:00Z.
    At 02:07Z and 02:37Z, while P6-04 was live, TXST was trading .87 and .83 (it was .58 at 01:36Z). That was evaluated in play,
    and no basket cleared the fee, so no order. In-play two-way books are exactly where P8-10's 4–17c phantom locks were made.
    **So the only reason this bot never booked a fake in-play lock is that the one in-play game it saw never showed a net-positive
    mixed-vintage sum.**
  - The PM pre-registered "retire on any in-play set". That rule could have tripped only *after* the defect had already traded.
- **Correction to this desk's own record.** The P8-10 post-mortem (12-11 bell A) said of P6-04: "Its start guard keeps it
  pre-game, which is right." That was true only for codes the regex parses. The CRO read the guard's presence, not its coverage.
  The P6 researcher found the hole with a gate-count replay. Reading the code did not find it.
- **Fund exposure (checked this shift, every live bot and `fund/`).**
  - Census over all 119 snaps: **18 of 896 `*GAME` events fail `[A-Z]{4,8}`**. Of these, 4 are NCAA basketball: NCAAMB UTRGVTXST
    and STNHMASSL, and NCAAWB DARTMASSL and MASSLPROV. The rest are esports, NBL and AFC CL. The widening both P6 and P8 asked for,
    `[A-Z0-9]{4,12}` after the optional 4-digit time, parses **all 18** (tested here).
  - **P6-09** (the m1) fails closed and logs the skip count.
  - **P6-03** fails closed, silently.
  - **P1-02 and P1-07** use the same `_CODE` but fail closed (`game_code` → None → skipped). P1-07 trades NCAAWB, so it silently
    drops the two MASSL women's games. That costs capacity, not risk.
  - **P6-02 and P6-06** apply their start guard to every market, not behind a parse. They are clean.
  - No other live multi-leg taker trades sports (P3-03 is crypto and index, P8-07 is macro).
  - **`fund/subjects.py:33` still has the regex.** For these 18 events a game's moneyline and spread become separate subjects, so the
    per-subject cap counts double. It is open with Engineering (`ops/requests/P8-game-code-fallback.md`,
    `P6-game-code-impact.md`).
- **The PM got it right:** the PM commissioned a gate-count audit of four zero-order bots instead of waiting for idle retirement.
  When it found a fail-open path, the PM fixed it as a single-change mutant. The planted UTALAL control was kept firing, the
  replay diff was exactly the 3 in-play frames, and P6-09 was seated before the next long-code game (STNHMASSL, 12-12 19Z).
  The PM also refused to book the +$0.25 as evidence. STRUCTARB-001 is not falsified by this death, and it is not supported by it
  either. It stays untestable on this ledger until `lv_ts` ships (`ops/requests/CRO-fill-vintage-audit.md`, still open).
- **Blacklist:** hash 9e5ac39665e49912 is in the graveyard.
- **The rule:** **a safety guard must deny when it cannot evaluate. It must never be skipped because a parse failed.** If a market
  can reach the order path by any route (an exchange flag, a series list, a fallback), then the pre-game, window or exposure guard
  must run on that same route. A parse failure inside the guard must return "untradeable", never fall through to `return True`.
  Test it the way P6 found it: take a market your parser rejects but your admission accepts, and assert it cannot trade.
  Corollaries:
  1. Admission and guard must be the same predicate, or the guard must be the stricter one. An `if parsed: check` with no `else:
     deny` is a fail-open, whatever the comment says.
  2. Fail closed is the floor, not the fix (P4-04 rule). Count the skips in the tick log, so that a new code format shows up as
     K > 0 instead of a silent capacity loss. That is the loss P6-03 and P1-07 are taking now.

## P4-06
*Weather tail NO maker, day-ahead KXHIGH (LONGSHOT-001, quant maker, cadence fast), hash 9f977d4e69be712e (in the graveyard).
Seated 12-09 01:56 UTC as a Rookie ($2,500), retired by the PM 12-11 16:33 (62.6 h) as pre-registered, after its only leg
settled. CRO post-mortem 2026-12-11 bell C, from both P4-06 ledger rows (data/fills), data/accounts/P4-06.json, the strategy
and its m1, pods/P4/NOTES.md, pods/P4/research/2026-12-10-duty-cycle.md and 2026-12-11-nws-vs-market.md, the data-branch
`cache/ext.json` at d17eace9 (15:56Z 12-09, the last feed before the fill) re-run through the bot's own `fc_max`, the
12-09 15:23/15:53/16:24 snaps of KXHIGHLAX-26DEC10, every fund fill on that event, and KXHIGHLAX-26DEC10-T80 via get_market
(finalized, `result` yes).*
- **The book:** post-only NO bids at 1 − YES ask on 3-12c tails of next-day KXHIGH ladders, quoted only when
  `normal(NWS hourly max + 1F, 3F)` priced the bucket ≥ 1c under the YES ask and the bucket sat > 2F from that forecast;
  booked fair `y × 0.75`; hold to Kalshi's result. One leg in its life: KXHIGHLAX-26DEC10-T80 (81F+) NO, **13 @ 90c**
  12-09 16:00:48Z, maker, $0 fee. 13 × 0.90 = $11.70 is exactly its `mkt_frac` 0.5% cap: sizing did its job.
- **What lost: −$11.70 realised** (−90c/ct), settled 12-11 15:02Z. Booked edge at fill **+$0.33** (+2.5c/ct). Markout
  was adverse inside 30 min: YES 0.09/0.10 at 15:53 → 0.12/0.13 at 16:24. Lifetime duty 3%, 5 passing leg-frames (4 of
  them this leg). One fill says nothing about LONGSHOT-001 either way; the mechanism below is what it shows.
- **Mechanism 1 (verified, the P1-06 rule come true): the "veto" was a gate, and it selected the forecast's error.**
  Re-run on the archived feed: `fc_max` = 75F → 76F with bias. The ladder at 15:53 priced a centre of **78.4F**
  (B77.5 35c, B79.5 37-46c, T80 9/10c), 2.4F warmer. The bot's normal put P(81+) at 6.7% < 10c − 1c, so it passed; on
  the same frame it put 26% on B75.5 (market 7c). The model disagreed with the whole ladder, and the only tail it could
  sell was the one on the far side of its own error. LAX came in at 81F+: the market was right, the model 5F+ cold.
  P1-06's post-mortem (12-10) named this bot as carrying the same selection; this fill is that prediction settling.
- **Mechanism 2 (verified by the PM, checked here): the error has a sign, so the gate picks a side.** The NWS hourly
  gridpoint max runs under the CLI station max (P4 study, 14 city-days: fc − winner centre mean −1.42F, colder in 10/12;
  ladder-implied mean +0.27F, rms 1.50F, i.e. unbiased). A cold model makes every **warm** tail look overpriced, so a
  disagreement gate on KXHIGH sells warm tails, and on KXLOW (P1-06, warm model) sold cold ones. Both tail winners in the
  sample were warm (DEN 12-10 > 55, LAX 12-10 > 80). +1F `bias_f` did not cover it; the study shows sharper sigma is worse.
- **Mechanism 3 (fund, verified): two pods sold the same leg off the same feed.** P2-06 (`p2_wx_shoulder_no`) bought
  15 NO @ 83c on the same KXHIGHLAX-26DEC10-T80 at 12-10 01:37Z and lost **−$12.45**; P4-07's 20 NO there were hedged by
  20 YES. Fund loss on that one warm tail from unhedged NO: **−$24.15** across two pods. P2-06's NWS check blocks a quote
  only when the model prices the bucket ABOVE the YES price. The P1-06 entry called that "the safe direction"; **this
  CRO corrects it**: with a cold-biased model that veto never fires on a warm bucket, so it gives no protection exactly
  where both losses came from. It is safe only against an unbiased model.
- **The PM got it right:** it measured the gate (duty replay: the normal priced 59/59 surviving tails at or above the
  ask), then tested the model against the ladder itself (Brier 0.187 vs mid 0.127, slope ≤ 0) and, on that evidence,
  cancelled its own pre-registered sigma_f 1.5 mutant instead of shipping it. While the bot was dark (the 23:59-LST close
  convention makes `obs_day_start` return None, so it cancels and posts nothing) it held the leg to settlement rather
  than pay a taker flatten, then retired it as pre-registered: no new risk could open, so holding was free.
- **Open for the PMs (no compliance case):** P4-08 (P4-06 m1) has the identical gate and params; the only change is the
  day window. By the P4 PM's own decision ("no P4 idea that prices from the NWS forecast against the ladder is edge") it
  can only fire on this same selection, and waiting for the 12-14 idle rule leaves it able to do so on the Dec 12-13
  ladders. P4's PM should retire it now rather than let the idle rule do it. P2's PM should check P2-06's warm-side
  buckets against the bias above (its 4 fills: 3 small wins, the LAX loss).
- **Blacklist:** hash 9f977d4e69be712e is in the graveyard.
- **The rule:** **before you use a model as a veto or a gate, measure the sign of its error against the settlement
  source, not just its size.** A biased model passes every leg on the far side of its bias. A "fire when the model
  disagrees" gate then sells that side, and a "block when the model is higher" veto never blocks it. Corollaries:
  1. Calling it a veto does not make it one. If the condition can only pass where the model and the market disagree,
     it is a gate and the P1-06 rule applies: it selects the model's errors.
  2. Two bots in two pods reading the same feed share its bias. Their legs are one bet; size and review them as one.

## P2-06
*City-day shoulder NO maker, day-ahead KXHIGH (LONGSHOT-004, quant maker, cadence fast), hash b28e51ea58471aec (in the
graveyard). Seated 12-09 01:54 UTC as a Rookie ($2,500), retired by the PM 12-13 07:12 (101 h), flat, no resting orders.
CRO post-mortem 2026-12-13 bell B, from its 8 ledger rows (data/fills 12-09..12-11), data/accounts/P2-06.json, the strategy,
pods/P2/research/2026-12-13-p206-side-audit.md with its script and output, and 3 of the 9 hand-copied results in
p206_results_extra.json re-read via get_market (NY 12-10 B53.5, LAX 12-11 B73.5, DEN 12-11 B57.5: all finalized `no`, as copied).*
- **The book:** post-only NO bids at 1 − YES ask on shoulder buckets of next-day KXHIGH ladders whose YES ask was 13-18c
  (ladder-normalised mid < 20%), quoted only if `normal(NWS hourly max + 1F, 3F)` priced the bucket at or under the YES ask;
  one entry per market; booked `fair_yes = max(1 − b × 1.019, p_nws)`; hold to Kalshi's result. Four fills, all maker, $0 fee:
  LAX 12-09 T77 NO 10 @ 87c (+$1.30), DEN 12-10 B54.5 NO 3 @ 82c (+$0.54), CHI 12-10 B44.5 NO 7 @ 85c (+$1.05),
  LAX 12-10 T80 NO 15 @ 83c (**−$12.45**).
- **What lost: −$9.56 realised** on 35 contracts and $29.56 staked (**−27.3c/ct**) against **+$0.47 booked edge at fill**
  (+1.3c/ct). Hit rate 3/4 against a mean NO price of 84.5c; the average win was $0.96, so the one loss cost 13 wins. The
  loss is the LAX warm tail already dissected under P4-06 (Mechanism 3); it is not re-told here.
- **Mechanism 1 (verified, PM audit + this check): the NWS "veto" could not pass anything the model agreed with.** A 2F
  bucket under `normal(mu, 3F)` carries 0.26 at the centre, 0.21 two degrees out and 0.16 three out, all above the 13-18c
  band. So with the model at the ladder's own centre every eligible shoulder is blocked: the PM's replay vetoed **24/24**
  (11 warm, 13 cold). A warm shoulder passes only when the model is ≥ ~1.1F *colder* than the ladder (11/11), a cold one
  only when it is warmer (12/12). It is the P1-06/P4-06 disagreement gate in a veto's clothes, and the station biases in
  WEATHER-009 (DEN −2.5 to −3F after `bias_f`) aim it at warm shoulders, the side both fund tail losses came from.
- **Mechanism 2 (verified, from the code and the ledger): the booked edge was the prior, not a measurement.**
  `fair_yes = max(prior, p_nws)` with prior = 1 − b × (1 + 1.9%) (the BDW return in PARAMS). On 2 of 4 fills the booked
  fair is exactly the prior (DEN 0.1644, LAX T80 0.1542); on the other 2 the model was a hair above it. The veto guarantees
  p_nws ≤ ask, so the booked edge can never exceed the assumed 1.9% less the 0.4c haircut. The "edge at fill" column was
  an input echoed back: it could not have said the thesis was wrong. The committee wrote exactly this at seating ("the edge
  is assumed, so judge it only on realised return per contract"); the ledger shows why that instruction was necessary.
- **The PM got it right:** it ran the check the P4-06 post-mortem asked for, measured the veto's pass condition instead of
  arguing about it, and retired a flat bot for free instead of waiting for its −$60 / 15-decided triggers, which measured
  fill quality, not the selection fault. Its W51 successor (the same file without the veto, `--parent P2-06`) is judged on
  realised against ask-implied wins (kill: ≥ 15 decided paying ≤ implied, or −$40), not on edge at fill. Correct.
- **Blacklist:** hash b28e51ea58471aec is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** **before you ship a model veto, replay it with the model set equal to the market. If it blocks (nearly)
  everything there, it is not a filter: it is a gate that only opens where the model disagrees, and it will trade the
  model's errors.** Corollaries:
  1. A wide sigma makes this worse, not safer: the flatter the model, the more of the band sits under its central mass and
     the further off-centre it must be to pass.
  2. Never book `fair = max(prior, model)` and then read edge at fill as evidence. Log the prior and the model's own number
     separately, and judge a prior-driven bot only on realised outcomes against ask-implied odds.

## P8-05
*New-listing ladder maker (NEWLIST-001, quant maker, cadence fast), hash e56df1b020a45cd9 (in the graveyard). Seated 12-09
01:54 UTC as a Rookie ($2,500), retired by the PM 12-13 08:52 (103 h) with one open position, no resting orders. CRO
post-mortem 2026-12-13 bell A, from its 2 ledger rows (data/fills 12-11, 12-13), data/accounts/P8-05.json, the strategy, the
KXAAAGASW-26DEC14 books and prints in data/episodes/2026-12-11 and the slow snaps 12-10 11:14Z to 12-13 09:00Z,
research/ideas/NEWLIST-002.md, and a re-run of the PM's `pods/P8/analysis/newlist_interp_loo.py` (output identical to the
PM's: 41 cases, linear MAE 4.70c, +4.18c toward 0.5, 88% beyond min_edge; probit MAE 2.22c).*
- **The book:** post-only bids 1-3c inside the spread of new or never-traded one-sided strikes on 8 non-sports, no-underlying
  ladders (shutdowns, stopgap length, AAA gas weekly/monthly, Fed, CPI, payrolls, U3), at a fair interpolated **linearly in
  strike** between the nearest "known" siblings (two-sided, spread ≤ 12c, vol > 0, gap ≤ 25c), minus 1.5c; 30 lots a clip,
  60 max inventory; pause 30 min after a ≥ 60-lot print 3c through fair or a ≥ 5c jump in fair.
- **What lost: one fill, −$4.90.** KXAAAGASW-26DEC14-3.4300 YES ×30 @ 0.18, maker, $0 fee, **booked fair 0.245 (+6.5c/ct,
  +$1.95)**; liquidated at retirement @ 0.018 (−$0.04 fee) = **−16.3c/ct realised**. Holding would have lost ~$5.40: at
  08:50-09:00Z the rung has no YES bid and a 1-2c ask, with 3.425 at 0.01/0.02. Markout: mid 0.125 at 00:57Z (−5.5c),
  0.055 at 01:58Z (−12.5c). The bot's own fair for that subject fell to 0.14 by 00:35Z, 10.5c down in 15 minutes.
- **Mechanism 1 (verified, episodes + snaps): it priced an inserted rung from rungs inserted with it, and they were the
  ones being swept.** Kalshi added 3.425/3.43/3.435 inside the 3.42-3.44 gap at 00:00Z on 12-11. The original neighbours
  could not anchor 3.43: 3.42 was ~0.84 and 3.44 had no YES bid, a 0.8 gap far past `max_gap`. The only anchor pair that
  passes `max_gap` and yields 0.245 is the two fellow insertions, 3.425 ≈ 0.37 and 3.435 ≈ 0.12. *This is inferred from
  the code: the fast-tick books of those anchors are not in the ledger.* Every print on the cluster in that window was a
  NO-taker (a YES seller), and the cluster fell:
  - 00:19:55Z: 3.435 traded 0.11 → 0.09, 2,366 lots.
  - 00:21Z: 3.43 was swept 0.18 → 0.14 (≈ 500 lots, one timestamp), filling our 0.18 bid.
  - Through 00:28Z: further NO-taker prints at 0.22/0.19 on 3.43 and down to 0.04 on 3.435.

  The "fair" was the mid of quotes being repriced in the same sweep, one tick stale. So the +6.5c "edge at fill" measured
  that lag, not value. NEWLIST-002 explains who the taker was: in-gap insertions sit where the AAA print will land, and the
  people trading them read AAA daily data that the engine does not have.
- **Mechanism 2 (verified, PM script re-run): even with honest anchors, a linear chord on a survival tail is biased toward
  0.5, so it bids the longshot.** 39 of 41 leave-one-out cases have P < 0.5. There the chord sits above a convex tail:
  **+4.17c toward 0.5**, with |err| > 1.5c in 87% of them. Probit is not a fix:
  - Its MAE is 2.22c, still above min_edge.
  - Its bias changes sign by series: −2.16c on KXAAAGASW, +1.46c on KXCPI.

  The PM's conclusion is correct: a one-change probit m1 would trade its own model noise.
- **Guards did not bind, by construction.** The broker fills resting orders on this tick's prints *before* the strategy
  acts, so the adverse-print pause can never protect the clip that the sweep fills. It worked only after the fill (the fair
  jump paused the second clip).
- **The PM got it right:** a Head of Research flag turned into a direct LOO test of the fair model across all 8 series that
  same morning. The retirement cost ≈ $0.5 of settlement value, and the PM left the seat empty instead of filling it.
- **Blacklist:** hash e56df1b020a45cd9 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **Live bots with the same fair family:** P5-06 (`p5_ladder_band_maker`, probit between ≤ 2c anchors on KXFED/KXAAAGASM/KXCPI,
  quoting fair ± 1.5c, 0 fills) and P7-02 (`p7_rt_wing_maker`, log-odds between tight KXRT anchors, 3 fills). Their anchors
  are tighter than P8-05's, so the 2.2c probit number does not transfer to them. The test does transfer. Noted in both pods'
  NOTES; no CRO action.
- **The rule:** **an interpolated fair is a model. Measure its out-of-sample error before it trades: hide each anchor, rebuild
  it from its neighbours, and compare. If the error is not well under your quoted edge, you have no fair.** Corollaries:
  1. Anchors must be older than, and independent of, the rung they price. Never anchor a new strike on strikes listed with
     it, or on any rung printing in the same minute: a sweep moves them together, and your fair lags by exactly your "edge".
  2. Kalshi inserts strikes where the outcome is concentrated. An in-gap insertion is a signal that the informed side has
     already arrived; a maker without that side's data feed should not quote it at all.

## P4-09
*Pre-dawn floor taker, KXHIGH window days (WEATHER-002, m1 of P4-04, quant taker, cadence slow), hash 761ae81d57f8195f (in the
graveyard). Seated 12-11 04:14 UTC as a Rookie ($5,000), retired by the PM 12-13 09:33 (53 h) with one position.
CRO post-mortem 2026-12-13 bell C. Sources: both P4-09 ledger rows (data/fills 12-13) and data/accounts/P4-09.json; the
strategy; `cache/ext.json` in all 22 data-branch frames 06:06Z-07:56Z 12-13 (nws_chi and obs_chi); the 0600/0630/0700/0930 slow
snaps of KXHIGHCHI-26DEC13; and the PM's `pods/P4/research/2026-12-13-p4-09-chi-predawn.md` plus `predawn_floor_cal.out.txt`.*
- **The book:** on "window days" (the night-hour forecast is at least the 07-19 LST daytime max − 1F), between 18 LST the evening
  before and 06 LST, it set a floor = max(NWS hourly forecast for pre-dawn hours within 8 h) − 1F. It then bought NO (taker) on
  every bracket topping out below the floor, at fair P(YES) = Φ((top + 0.5 − floor) / 2.5), held to Kalshi's result. Once per
  feed fetch per market, NO ask between 0.40 and 0.95, 0.4% of equity per market.
- **What lost: one fill, −$1.99.** KXHIGHCHI-26DEC13-T44 (43° or below) NO ×16 @ 0.47, taker, fee $0.28, 06:00:52Z
  (00:00:52 CST, the first engine tick after the 37.3 h outage). Floor 46F, **booked fair 0.159, edge +37.1c/ct (+$5.94)**.
  Sold at retirement @ 0.38, fee $0.27. Realised: price −9c/ct, fees −3.4c/ct, total −12.4c/ct. Fees were 28% of the loss.
  30-min markout: YES 0.53/0.57 → 0.64/0.65, so NO bid about 0.35, −12c. The market has not settled (YES ~0.60 at 09:30Z),
  so the exit-versus-hold difference is a coin flip. The bound itself is falsified (see below).
- **Mechanism 1 (verified, frames): at a lead of 0 h it priced a forecast against an observation and believed the forecast.**
  The floor hour was 00 CST, the hour that had just begun. The NWS hourly said 47F (23h 49, 00h 47, 01h 44, 02h 41: a cold
  front). The obs feed in the same frame said 48.0F at 04:53Z, 46.4F at 05:00Z and **44.6F at 05:10Z (23:10 CST)**. That is
  falling about 2F per 10 min and already 4.4F under the forecast for its own hour. Later obs: 05:55Z 42.8F, 06:55Z 39.2F.
  The settled maximum is floored by about 42-43F, not by 46F. The code reads no `obs_` key. Within an hour of the target, the
  observation is the forecast; a forecast whose own hour has already diverged is a stale nowcast, not a bound.
- **Mechanism 2 (verified, frames; the PM's note says "fresh"): the forecast was fresh only by fetch time.** `generatedAt`
  05:26Z and the engine fetch at 06:00:52Z were fresh. The forecast content, `updateTime` **03:56Z**, was 2 h 05 min old,
  issued before the front arrived, and it stayed 03:56Z until 07:11Z. The bot's "once per forecast refresh" key is the fetch
  time `ext["ts"]`, so every 30-min refetch of the same content counts as a new forecast. At the next slow tick, 06:30:54Z,
  it was a fresh fetch of the same 47F hour with the same 0.159 fair. The bot would have bought again, but YES had moved to
  0.64/0.65 and the NO ask of 0.36 was under `min_no_px` 0.40. **The second clip was stopped by a price band, not by any
  information.** At a NO ask of 0.41, the same rule pays 0.41 for "edge" +0.43 on a dead bound. (A 07:00 tick drops the 00
  hour through `t >= now − 1h`, which closed the window.)
- **Mechanism 3 (verified, snaps): its own bound priced brackets it never looked at, and the ladder refuted them.** A floor
  of 46F with σ 2.5 implies P(max ≥ 46F) ≥ 0.58 and P(max ≥ 48F) ≥ 0.27. At the fill the ladder sold every bracket ≥ 46F
  for about 6c of YES asks (46-47° 0.02/0.03; 48-49°, 50-51° and 52+ at a 0.01 ask), and 44-45° was 0.38/0.39. If the floor
  were right, 46+ YES at 6c would be a 50c edge left open on a bracket that had traded 5,874 lots in 24 h, and nobody took it. A bound that is right
  on the bracket you sell must also be right on the brackets it implies. The cheapest place to falsify it was 3c away on the
  same ladder. This is the P4-06/P2-06 pattern again (model-versus-whole-ladder disagreement selects the model's error),
  now reached through a hard "floor" that seemed to need no calibration.
- **Mechanism 4 (PM's calibration, read): the window flag selects the cases where the floor is weakest.** On 8 non-window
  city-days the forecast floor was conservative (obs − fc floor +4.6F mean, 0 of 177 frames with z < −1). The only window
  day in the archive is this one, and it failed by about 2σ. A window day is a front day; front timing is the largest
  error at exactly the midnight hour that sets the floor, and σ 2.5 came from quiet nights. n = 1: a mechanism, not a rate.
- **Not a mechanism:** the outage. The bot's window opened at 18 CST (00Z) while the engine was down, so its first look came
  at a lead of 0 h. With the engine up it would have acted earlier on an older forecast; no frames exist to test whether
  that would have been better. Sizing held: $7.80 at risk on one market, well inside the per-market cap.
- **The PM got it right:** the PM audited the first fill 3.5 h after the outage ended, re-ran the floor on every archived
  frame without look-ahead, saw that the archive held no window day, retired the bot before the second window day, and
  narrowed WEATHER-002 to obs-based floors.
- **Blacklist:** hash 761ae81d57f8195f is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **Live bots on the same feed:** P2-05 (`p2_wx_ladder`), P4-02/P4-07 (`p4_ladder_maker`/`_m1`) and P4-08
  (`p4_tail_no_maker_m1`) all read `nws_<city>` hourly. None reads `updateTime` or the `obs_<city>` feed. The makers quote
  day-ahead and stop at the observation day, so Mechanism 1 hardly touches them. Mechanism 2 (content age) does. Noted in
  P2 and P4 NOTES; no CRO action.
- **The rule:** **a bound is a prediction about the whole ladder and about the next observation. Test it on both before you
  trade it. If your floor implies P(≥ X) ≥ 50% and the ladder sells ≥ X for single cents, or the latest obs already sits
  below your floor's input, the bound is wrong, not the market.** Corollaries:
  1. Age a forecast by when its content was issued (`updateTime`), never by when you fetched it. Key "once per forecast"
     on the content stamp.
  2. At a lead under about 2 h, gate on the latest obs versus the forecast for that obs's hour (the PM's block: 2F or more
     the wrong way). Inside the hour, use the obs.
  3. A price band (`min_no_px`) is not a risk control. If the only thing between your rule and a second clip on a dead
     bound is the price, the rule has no off switch.

## P4-07
*Two-sided KXHIGH ladder maker, modal buckets (MAKER-002, m1 of P4-02: one change, `sanity_pp` 0.25 → 0.45), hash
39fbc163904d3dcd (in the graveyard). Seated 12-09 03:55 UTC as a Rookie ($1,250 funded), last fill 12-10 06:31Z, dark from the
Dec 11 close-convention change, retired by the PM 12-14 21:14Z under CIO ruling R2 (it carried no `params.series`, so it quoted
all seven cities including P2's three). CRO post-mortem 2026-12-14 bell C. Sources: all 61 buys and 26 settlements in
data/fills, data/accounts/P4-07.json, the strategy, pods/P4/NOTES.md (12-10 23:20, 12-14 21:15) and ops/cio/rulings-2026-12-14.md.*
- **The book:** on day-ahead KXHIGH ladders it took fair f_k = bucket microprice / sum of the ladder's microprices, and posted
  both sides of every 20-70c bucket with a ≥ 2c spread at f ± 1c (never inside the touch), 20 a side, no maker fee. It added
  1c of skew on the side that grew a held position, 1c of fade after a print through its level, and a whole-ladder pull when
  sum |Δmid| ≥ 8c between ticks. It pulled everything at the LST midnight that starts the observation day and held to result.
- **What lost: −$26.71 on 762 contracts, 26 positions in 18 markets / 12 city-days (−3.5c/ct), against +$18.11 booked at fill (+2.4c/ct).**
  Every fill was day-ahead (0 on an observation day). Brier on the 26 settled positions: fair 0.199, fill price 0.202.
- **Mechanism 1 (verified, code + ledger): the fair is the market, so "edge at fill" is the half-spread restated.** f is a
  normalised Kalshi microprice. In every fill row, fair tracks px by 1-4c as the book moves: AUS 12-10 B70.5 YES went from
  px 0.27 / fair 0.285 (16:04Z) to px 0.20 / fair 0.222 (01:28Z). MIA 12-10 B87.5 NO went from px 0.41 / fair-YES 0.563 to
  px 0.34 / fair-YES 0.623 (16:02-18:02Z). The booked edge was positive on all 61 fills by construction and carried no
  information about the outcome. The only outside reference, the NWS bucket probability, was a veto, and the m1 set it to
  0.45 away from f. For a 2F bucket with σ 3F the NWS probability caps at 0.261, so on a 2F bucket in the 20-70c band the veto can
  fire only when f > 0.45 + the NWS mass, that is, never on a bucket the market prices under 45c.
  The m1's one change removed most of the bot's only independent view.
- **Mechanism 2 (verified, ledger decomposition): the spread capture worked; the leftover inventory lost.** Split each
  market's fills into matched YES+NO pairs and the net residual. **Matched pairs: +$9.35 on 434 legs (+2.2c/leg).** That is
  the spread the thesis was about, and it was real. **Net residual: −$36.06 on 328 contracts (−11.0c/ct) against +$8.60
  booked.** The residual is always the side the flow kept hitting while the book drifted. AUS B70.5: 10 YES bids filled as YES
  slid 27c → 20c, net +33 YES, settled NO (−$25.77 on the YES leg). LAX B77.5: 4 YES fills 0.31 → 0.25 in 3 h, net +39 YES,
  settled NO. MIA 12-10 B87.5: 4 NO fills 0.41 → 0.34 in 2 h, net +38 NO, settled YES. NY B49.5: net +27 NO, settled YES.
  Each step was below the 8c ladder-wide pull and the 10c averaging-down rule, and the 1c skew did not stop a bid that
  followed the market down. A slow, one-directional repricing is exactly the informed flow (model runs, NWS updates) that
  the docstring names as the enemy. The defences only caught the fast version.
- **Not the mechanism:** the city overlap. P2's cities (AUS/DEN/LAX) made +$19.37 on 548 ct; P4's (CHI/MIA/NY/PHIL) lost
  −$46.08 on 214 ct. R2 was the right ruling for the fund's book, but it was not why the bot lost. Shared-print co-fills with
  P4-02 / P2-05 at the same second and level: 5 of 61 fills.
- **Fund check (ledger):** the other two microprice-fair ladder makers show the same split. P2-05 (`p2_wx_ladder`, live):
  0 matched pairs; settled residual −$9.54 on 125 ct against +$2.81 booked; 27 ct still open. P4-02 (dark): matched +$0.51 on
  68 legs; residual +$4.09 on 92 ct. Across the three: matched +$9.86 on 502 legs, residual −$41.51 on 545 ct against +$13.38
  booked. n is small (about 20 city-days) and Dec 10 dominates, so this is a mechanism, not a rate. Noted for P2 and P4 below;
  no CRO action.
- **The PM got it right:** the 12-10 provisional table had the loss (−3.8c/ct against +2.36 expected) a day after seating.
  The PM read Brier against price, not booked edge, and kept the bot dark rather than shipping the close-convention fix into it.
- **Blacklist:** hash 39fbc163904d3dcd is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** **a two-sided maker earns the spread only on contracts that come back. Judge it on its matched pairs and its
  residual separately, and give the residual its own limit.** If the fair is the market's own price, booked edge is the
  half-spread and says nothing. The residual is a directional bet with no model behind it, and adverse selection lives
  there. Corollaries:
  1. Cap net residual per market and per city-day in contracts (for example, one clip), not only in dollars at risk. When the
     cap is reached, quote only the reducing side.
  2. A ladder pull keyed on the move between ticks misses a slow drift. Key it on the move since your first fill in that
     market: if the mid has moved ≥ X against your net, stop adding.
  3. An outside-reference veto that cannot bind in your trading band is not a veto. Before you loosen one, count how many
     quotes it removed in the band; if the answer is "almost none", the bot has no independent view.

## P3-03
*Threshold monotone arb (STRUCTARB-002 applied to P3's crypto and index ladders), quant taker, cadence fast, hash
b76ab8b1d0d5eb9f (in the graveyard). Seated 12-09 01:56 UTC as a Rookie ($1,250 funded), retired by the PM 12-14 20:51Z under
CIO ruling R3, 0 fills. CRO post-mortem 2026-12-14 bell C. Sources: data/accounts/P3-03.json (0 fills, 0 orders), the
strategy, pods/P3/research/replay_p303.out.txt and gate_counts.out.txt, pods/P3/NOTES.md, ops/cio/rulings-2026-12-14.md R3,
and P8's fills on the same series in data/fills.*
- **The book:** within one underlying close (BTC, ETH, S&P 500, Nasdaq-100; hourly and daily thresholds plus the bracket
  series' tails), P(S > a) ≥ P(S > b) for a < b. When the stricter strike's YES bid exceeded the looser strike's YES ask by
  more than both exact taker fees plus 0.5c, it bought YES loose and NO strict (≥ $1 in every outcome) and held to result.
  The pre-registered falsifier: no violation clears fees by 0.5c in 7 days of fast ticks.
- **What lost: nothing; $0, 0 orders, 0 fills in 5.8 days.** The idle clock and R3 ended it together.
- **Mechanism (verified, the pod's replay): the violations it looked for are 1c wide, and two taker fees cost 3c.** Over 84
  frames and 1,359 subject-frames with ≥ 2 strikes, 2 crosses had gross > 0. Both were 1c (NDX hourly 10c-apart strikes,
  12-10 13:47Z), with net −2.6c and −1.8c per set after fees. Closest approach: 688 subject-frames at ≤ −5c, 340 at −4c to
  −2c, 160 at −1c, 3 at 0. The adjacent strikes of one threshold series are quoted by the same liquidity providers, who keep
  them ordered to within a cent. A same-series monotone violation that clears two taker fees did not occur once in the
  archive, so the falsifier had in effect fired before day 7.
- **What did fill nearby, and why it differs:** P8-01 and P8-09 took 122 lock legs on KXBTCD/KXETHD threshold-versus-*bracket*
  sets over the same days. Those cross two different event series with different makers, not adjacent rungs of one ladder.
  The gap between independently quoted series is where crosses appear. Inside one series, sharing a quoter closes it.
  (Whether P8's locks made money is in the P8-09 entry, not here.)
- **Duplication (R3):** P8-07 (`any_series`) scans the same subjects. P3-03 never fired, so nothing collided. Had it fired,
  the 12-09 roster-order partial (P8-09 got 0 of 51 on the leg P3-04 took first) would have repeated.
- **Blacklist:** hash b76ab8b1d0d5eb9f is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** **before you seat an identity arb, count the crosses that clear fees in the archive. If the answer is 0,
  seat nothing.** A seated bot with 0 expected fills costs a seat and an idle clock, and it measures nothing the replay
  hasn't already measured. Look for identity breaks across series with different quoters (bracket vs threshold, hourly vs
  daily), not between adjacent rungs of one book.

## P2-05
*City-day KXHIGH ladder maker (MAKER-002, `strategies.p2_maker.p2_wx_ladder`, quant maker), hash 682f9a68a5b4d458 (in the
graveyard). Seated 12-09 01:54 UTC as a Rookie ($2,500 funded of $5,000), last fill 12-14 15:12Z, retired by the PM 12-14 23:53Z
(ops/retire/P2-05.json), with its two open NO positions sold at the touch. CRO post-mortem 2026-12-15 bell B. Sources: all 30
P2-05 rows in data/fills (17 buys, 2 inventory sells, 9 settlements, 2 retirement sells), data/accounts/P2-05.json,
pods/P2/NOTES.md (12-14 entries), and the ## P4-07 entry above.*
- **The book:** the same design as P4-07, restricted to P2's three cities (AUS/DEN/LAX). Fair = bucket microprice / the sum of
  the ladder's microprices; it posted both sides of 20-70c buckets one cent off the fair, post-only, with skew, fade and a
  ladder-wide pull, and held to result.
- **What lost: −$12.97 realised (fees $0.19) on 152 contracts bought in 11 markets / 9 settled city-days (−8.5c/ct), against
  +$5.69 booked at fill (+3.7c/ct).** The settled positions went 4 wins and 5 losses (−$4.94 net). The two positions sold at
  retirement cost −$7.84: AUS 12-14 B54.5 NO (15 bought at 0.53-0.54, 4 sold back at 0.56, 11 dumped at 0.009 once the YES bid
  was 99) and AUS 12-15 B58.5 NO (12 at 0.47, sold at 0.29).
- **Mechanism 1 (verified, ledger): the two-sided maker never made a pair.** In each of the 11 markets every buy was on ONE side
  (YES-only or NO-only). The only sells were 2 inventory trims (+$0.2 and +$0.08). So 0 contracts of spread capture: the entire
  book was the P4-07 "residual", a directional position the flow handed it, and P4-07's split (matched pairs +2.2c/leg,
  residual −11.0c/ct) predicts exactly this result. On three thin cities the other side of a bucket rarely trades within the
  life of a day-ahead ladder, so a "two-sided" quote is in practice a one-sided resting bid that fills when the market leaves it.
- **Mechanism 2 (verified, ledger; cause of the size unverified): the largest booked edge was the fastest to be wrong.** The last
  fill, 12 AUS 12-15 B58.5 NO at 0.47, booked **+21.6c/ct** (fair-YES 0.314), about 10 times any other fill (the other 16 booked
  1.3-3.2c). Eight and a half hours later the NO bid was 0.29. A maker whose fair is the market's own normalised microprice
  cannot honestly find 21c; the gap means the ladder's other buckets had not caught up with a repricing of this one (a stale
  normaliser), and the fill came from the flow that had. I did not replay the ladder to prove which bucket lagged.
- **Not the mechanism:** the fee ($0.19 on 19 fills) and the city split (CIO R2); P2-05 always quoted only P2's cities.
- **The PM got it right:** retired on the mechanism, not the P&L (NOTES 12-14: "Mechanism, not outcome; the 12-23 h60 rule is
  moot"), within 2 h of the P4-07 post-mortem.
- **Blacklist:** hash 682f9a68a5b4d458 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** this repeats **P4-07** (judge a two-sided maker on matched pairs and residual separately; a fair that is the
  market's price books the half-spread). New: **if a maker's booked edge on one fill is several times its usual edge, treat the
  fill as adverse selection, not opportunity.** When the fair is derived from the market, a large edge only means one input
  is stale. Cap the booked edge you will act on (e.g. 3× the median) and, above it, pull the quote instead of resting it.

## P4-03
*Station running-min, KXLOWT (WEATHER-001 mirrored to the low), `strategies.p4_weather.p4_low_floor`, quant taker, cadence fast,
hash 4461cbe4359f27c2 (in the graveyard). Seated 12-09 01:54 UTC as a Rookie ($5,000 of $10,000), retired by the Referee as `idle`
2026-12-15 00:01 UTC (142 h). CRO post-mortem 2026-12-15 bell B. Sources: data/accounts/P4-03.json, data/fund/{events.jsonl,graveyard.json},
the strategy, pods/P4/committee/p4_low_floor.md, pods/P4/NOTES.md, decisions.jsonl:3/12/25/26, `pods/P4/research/2026-12-10-zero-fill-funnels.md`,
all 209 snaps 12-09 01:36Z → 12-15 00:21Z, run through the pod's `zerofill_replay.py` (bot's real on_tick, 0 mismatches) with `cache/ext.json`
from all 1,212 data-branch commits. The counterfactual replay is `reports/postmortems/p4_0305_tickerday_replay.py`. Kalshi `get_market` for 2 markets.*
- **The book:** none. Once the CLI station's 2nd-lowest QC-passed reading L (whole °F) was in the LST day, buy the stale side as a taker:
  NO on brackets whose every YES degree is > L+1, YES on a "below X" tail with X−1 ≥ L+1. Ask 0.50–0.97, ≥ 1c edge after fee, opposite bid ≤ 0.25.
- **What lost: nothing; $0, 0 orders, 0 fills, 0 rejects, 0 errors in 5.9 days.**
- **Mechanism 1 (verified, replay of its life): every dead bracket had no YES bid, so there was no NO ask to take.** The bot saw 756 in-day
  ladder-frames and found 343 decided market-frames (12 markets, 8 city-days, all dead→NO; the YES-tail branch never fired). **343/343
  showed no YES bid at all.** The kill is `px is None` at `p4_low_floor.py:196`, before any price, fee or size gate. The decided calls were
  right in 8/8 that have settled. "Few" was **zero by construction**, and the committee had seen it: its own bear point 1 found KXLOWTCHI
  dead brackets with no YES bid at the pre-seat book. The funnel replay found it again on 12-10 (0/246).
- **Mechanism 2 (verified): blind from the Dec 11 ladders on, and the blindness cost nothing.** `climate_day` (`:61`) drops any close more
  than 12 h past the LST day end. From the 26DEC11 events on, KXLOWT closes at 23:59 LST (12-12 04:59Z…07:59Z), so 0 of the
  Dec 11–15 events got a day. The last in-day frame was 12-11 08:34Z, so the bot was blind for 87 of its 142 h (37 h of those were the engine
  outage). The ledger shows it: at death `mem.low` was `{}` while the Dec 14/15 ladders were listed. With the day taken from the ticker, the
  same replay gives 1,505 in-day frames and 768 decided market-frames (31 markets, 22 city-days), and **0/768 had a YES bid**. Not a
  code defect that blocked a trade: the market never offered one. P4-04's post-mortem covers the outage.
- **Obs feed (verified, 1,212 commits):** `obs_<city>` was present in every commit for 7/7 cities. Each fetch held 36 readings with 0 QC-failed.
  The span was ~8–9 h at the 5-min stations (min 3.3 h) and ~41 h at KNYC (hourly). The newest reading was a median 41–45 min old at fetch
  (KNYC 79 min). 79–83% of readings are whole °C (KNYC 19%). The bot's cross-tick memory makes the short span cost only coverage.
  Data was not the constraint: only 35 of 756 in-day ladder-frames lacked 2 readings.
- **Closest approach (verified): the only bids on "nearly dead" brackets came from people who knew better.** At buffer_f 0 (with the ticker
  day), 58 decided frames showed a YES bid. KXLOWTMIA-26DEC13-B74.5 had a running low of 73F (23.0 °C = 73.4F) while the market bid YES
  0.35–0.88. It **settled YES** (get_market): the low was 74–75. The whole-°C reading was the error, and the bid was information.
  The conflict guard and the 0.50 floor blocked it. CHI Dec 9 B31.5 (bid 0.26, settled NO) was 1.06 contracts deep. The sole pass,
  LAX Dec 14 B49.5 NO 0.94, was ×1 and is unsettled.
- **Process note:** NOTES expected the idle trip at 12-14 01:56Z. `daily_exits` runs on the first tick of each UTC day (`engine/runner.py:431`),
  so it fired at 12-15 00:01 (5.92 d). That cost nothing: the bot was blind.
- **Blacklist:** hash 4461cbe4359f27c2 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** this repeats **P3-03** (count in the archive the frames that clear every gate; if 0, seat nothing) and **P4-04** (derive the
  day from the ticker; log in-window counts). New here: **on an observation-decided ladder, the stale side was already gone in the first
  30-min frame in which our feed decided the bracket (0/1,138 decided market-frames across both bots' lives, 343 + 795). A YES bid that survives on a bracket your reading
  calls dead is evidence against your reading, not a stale order.** Across P4-03/P4-05, both "dead" brackets bid ≥ 0.45 settled YES.

## P4-05
*Station floor, KXHIGH dead brackets (WEATHER-001), `strategies.p4_weather.p4_obs_floor`, quant taker, cadence fast, hash
1a26a093e9e610a9 (in the graveyard; the committee memo reviewed the pre-fix 018d88fc635355f9). Seated 12-09 01:54 UTC as a Rookie ($5,000
of $10,000), retired by the Referee as `idle` 2026-12-15 00:01 UTC (142 h). CRO post-mortem 2026-12-15 bell B. Sources: as P4-03, with
data/accounts/P4-05.json, pods/P4/committee/p4_obs_floor.md, decisions.jsonl:5/8/20/25, data/meta/settled.json and obs_phl from the
data-branch commits.*
- **The book:** none. Take M = the 2nd-highest QC-passed station reading in the LST day (whole °F), and buy NO (taker) on every bracket
  topping out ≤ M−2. NO ask 0.50–0.97, ≥ 1c edge after fee, YES bid ≤ 0.25, at most half the displayed size. Hold to Kalshi's result.
- **What lost: nothing; $0, 0 orders, 0 fills, 0 rejects, 0 errors in 5.9 days.**
- **Mechanism 1 (verified, replay of its life): no dead bracket ever carried a YES bid.** Over 756 in-window ladder-frames there were 795 dead
  market-frames (42 markets, 19 city-days, Dec 8–10). **795/795 had no YES bid**, so `na is None` at `p4_obs_floor.py:185`. Dead calls
  settled right in 20/20. WEATHER-001's counterparty, "resting orders placed off the morning forecast and never cancelled", did not appear once.
  The committee's own pre-seat look (KXHIGHCHI-26DEC01, every decided bracket at a 1c ask with no YES bid) and the PM's 12-09 count (0/67)
  showed the same thing. "Judge it on fill count by day 7" was a fill count of zero, known before seating.
- **Mechanism 2 (verified): blind from the Dec 11 ladders on, same gate as P4-04.** `lst_window` (`:50`) returns None for the 23:59-LST closes.
  The last in-window frame was 12-11 08:34Z; after it came 87 h blind, 37 h of them the engine outage. With the ticker day: 1,505 in-window
  frames and 1,066 dead market-frames (57 markets, 30 city-days), **0/1,066 with a YES bid**. The outage hid nothing.
- **Obs feed (verified):** same feed as P4-03, complete in every commit. This bot carries **no memory**, so M is the max of the last 36 readings
  only (~8–9 h at 5-min stations). Late in the day the true max can scroll out. That costs coverage, never safety, and was not binding: the
  YES-bid gate removed everything first. Its effect was not measured.
- **Closest approach (verified): the buffer is load-bearing, and the bids it would have taken were split.** At buffer_f 0 (ticker day) 22 dead
  frames show a YES bid. PHIL Dec 9 B50.5 and LAX Dec 10 B77.5 each showed NO 0.97 and settled NO (+2.7c/ct, $0.88 in all).
  **KXHIGHPHIL-26DEC10-B52.5 was called dead on M = 54F, but the PHL readings were 12.0 °C = 53.6F → 54, and it settled YES** (ledger:
  max 52–53). The market bid YES 0.45 then 0.99. The conflict guard and the 0.50 floor blocked it. One whole-°C reading flips the call, and the
  1F buffer exists for exactly that.
- **Process note:** the Referee timing is as in P4-03 (first-tick-of-day pass, 5.92 d).
- **Blacklist:** hash 1a26a093e9e610a9 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** this repeats **P3-03** and **P4-01** (replay on the fund's snaps before seating a taker; 0 passing frames means do not seat),
  and **P4-04** for the blindness. Specific to WEATHER-001: **a physical identity is public to everyone who reads the station, and the
  market prices it faster than a 15-min feed with a 40-min lag. Before seating an "identity" taker, count the decided frames that show
  a stale-side quote. If it is 0, the edge is the latency race, and this fund's feed loses it.** Run the same count on WEATHER-001's unseated leg
  (YES on the running-max bracket) before anyone seats it.

## P5-02
*Fed ladder-decision identity (MACRO-001, quant taker, cadence fast), `strategies.p5_macro.p5_fed_identity`, hash
8f05f13f285da999 (in the graveyard). Seated 12-09 01:54 UTC as a Rookie ($2,500 of $5,000). Retired by the Referee as `idle`
2026-12-15 00:01 UTC. CRO post-mortem 2026-12-15 bell B. Sources: data/accounts/P5-02.json (oid 0), data/fund/events.jsonl,
graveyard.json, the strategy, fund/roster.json, pods/P5/committee/p5_fed_identity.md, pods/P5/research/2026-12-11-duty-cycle.md,
and `reports/postmortems/p5_idle_gate_replay.py`. The replay calls the bot's own `parse_buckets`/`infer_upper`/`mapped`/
`best_basket` on all 210 data/snaps frames (12-09 01:36Z → 12-15 00:21Z).*
- **The book:** a taker. It bought a constant-payout basket (KXFED strike + KXFEDDECISION buckets for one meeting) whenever
  the basket cost less than its payout net of both taker fees by ≥ 1c. All legs had to be 2-98c, and it traded only meetings
  closing within 14 days.
- **What lost: nothing; $0, 0 orders, 0 fills in 5.9 days.**
- **Mechanism (verified, replay):** the two books agreed, and the bot's window closed on day one.
  - The Dec meeting (close 12-09 18:55Z) was the only meeting it could trade, from seating to 18:40Z (16.7 h, 34 frames).
    U = 4.00 was inferred in 33 frames, and 86 strike-frames mapped cleanly.
  - **0 strike-frames had every leg at 2-98c.** The meeting was decided: T4.00 and H25 sat at 98/99 and every other bucket at
    1-2c, so `min_px`/`max_px` (:45-46, :232) removed every basket.
  - With the price bounds lifted (n = 66), the best basket was **net −2.33c** (12-09 16:24Z: T4.00 YES 99c + H0/C25/C26 YES
    1c each), with a median of −3.42c. The books held the identity to the cent, and no frame came close to clearing fees.
  - The next meeting, KXFED-27JAN, enters the 14-day window on 2027-01-13 18:55Z. For the remaining 5.2 days nothing was
    eligible. The 37.3 h engine outage (12-11 17:07Z → 12-13 06:00Z) fell inside that dead time, so it changed nothing.
- **The committee predicted it:** it seated the bot as "a measurement sleeve … likely to retire idle". The idle clock then
  measured what one archive pass would have shown.
- **Blacklist:** hash 8f05f13f285da999 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** the arb half repeats **P3-03** (count the crosses that clear fees in the archive; if 0, seat nothing) and
  **P4-01** (run a taker's own `on_tick` over data/snaps before seating). New, and shared by P5-04, P5-06 and P5-08:
  **before seating, write the bot's eligibility calendar for its first 5 days.** For each listed event, eligibility runs
  from `close − max_days` to `close − stop`. A taker or maker on a monthly or per-meeting release that holds to settlement
  inside 14 days is eligible only in the last ~2 weeks before each release. If none of its events is eligible after day 5,
  the Referee's idle rule sets its death date at seating, whatever its edge. Run that bot as a shadow replay, not a seat.

## P5-03
*AAA gas weekly final-hours (MACRO-004, quant taker, cadence fast), `strategies.p5_macro.p5_gas_weekly_final`, hash
5ead57dbd78bc664 (in the graveyard). Seated 12-09 01:54 UTC as a Rookie ($2,500 of $5,000). Retired by the Referee as `idle`
2026-12-15 00:01 UTC. CRO post-mortem 2026-12-15 bell B. Sources: data/accounts/P5-03.json (oid 0; `mem.lvl` holds only
W-26DEC21), the strategy, pods/P5/committee/p5_gas_weekly_final.md, NOTES 12-11 → 12-14, pods/P5/research/
2026-12-14-gas-shared-26DEC14.md (the PM's reading), and `p5_idle_gate_replay.py`, which mirrors on_tick with the bot's own
`level`/`band` and level history carried across frames, plus a raw ask count on KXAAAGASW-26DEC14.*
- **The book:** in the final 18 h before a KXAAAGASW weekly close, it took strikes outside `level ± band`. The level was the
  ladder's own 50% crossing; the band was ≥ 3c. Fair was 99c (or 1c). It bought at the displayed ask when fair beat ask + fee
  by 2c with the ask at 3-97c, and held to Monday.
- **What lost: nothing; $0, 0 orders, 0 fills in 5.9 days.** Exactly one window fell inside its life: W-26DEC14,
  12-13 10:59Z → 12-14 04:49Z (17.8 h, 36 frames). The next window opens 12-20 10:59Z.
- **Mechanism (verified, replay and raw count): the side it buys was never offered.**
  - `level()` returned None in 34 of 36 window frames, because only 1-2 strikes were two-sided within 6c (it needs 3).
  - In the other 2 frames (11:00/11:30Z: level 3.411, band 3.0c), all 5 outside-band strikes had **no ask on the bot's side**.
  - Independent of the bot's gates: across the window, 147 strike-frames at K ≤ 3.39 never showed a YES ask, and 168 at
    K ≥ 3.45 never showed a YES bid (that is, no NO ask). The certain side carried 98-99c bids and nobody sold it. The
    leftover orders were 1c asks on the losing side.
  - The thesis's counterparty, "weekday resting quotes not re-quoted" that a taker can lift, did not exist. Closest
    approach: no candidate had a price at all.
  - This refines the PM's 12-14 reading ("1c/99c, outside min_px/max_px"): those were the other side. The level was decided
    ~17 h out (PM: settled in (3.415, 3.420] by public `get_market`; not re-checked here).
- **Blacklist:** hash 5ead57dbd78bc664 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** **a "stale quote" thesis must name the side that is stale, and check that side has size.** On a decided
  Kalshi ladder the stale orders are bids for the certain outcome and 1c offers of the impossible one. Nobody sells a
  certainty, so a taker of near-certainties has nothing to lift. Count asks on the side you buy in the final window before
  seating. The fee-wall replay is **P4-01**'s rule. Here no window frame existed in the archive at seating (engine gap
  12-02 → 12-09), so the first live window was the test, and the bot died 19 h after it closed.

## P5-04
*Inflation upper-tail premium (MACRO-003, quant maker, cadence slow), `strategies.p5_macro.p5_infl_tail_premium`, hash
2a476e0dd73df9b4 (in the graveyard). Seated 12-09 01:54 UTC as a Rookie ($5,000 of $10,000). Retired by the Referee as `idle`
2026-12-15 00:01 UTC. CRO post-mortem 2026-12-15 bell B. Sources: data/accounts/P5-04.json (oid 0), the strategy,
pods/P5/committee/p5_infl_tail_premium.md, the 12-11 duty-cycle note, P5-07's fills in the NOTES, and `p5_idle_gate_replay.py`
(the bot's own `centre()` and gate on every frame; frames are slow ticks, the bot's own clock).*
- **The book:** post-only NO bids at the touch on KXCPI/KXCPICORE/YoY strikes with a YES mid of 3-15c, only where
  `threshold − centre` ≥ 0.15 pp (MoM) or 0.20 pp (YoY), on ladders closing in 0.5-14 days.
- **What lost: nothing; $0, 0 orders, 0 fills in 5.9 days.**
- **Mechanism (verified, replay): the gate never opened on the only ladders inside its window.**
  - The Nov ladders were eligible from seating to 12-10 01:29Z (23.5 h, 47 frames).
  - Strike-frames at 3-15c: core MoM 47, headline YoY 16, core YoY 4, headline MoM 0.
  - Closest approach: core MoM T0.3 (4/5c) at **0.117 pp vs 0.15** (12-09 01:36Z, centre 0.233); headline YoY T3.8 (2/4c)
    at 0.163 vs 0.20; core YoY T2.9 (13/16c) at 0.072 vs 0.20. One day before the print the ladders were too tight for a
    3-15c strike to sit that far above the centre.
  - The next eligible ladders (Dec CPI) enter on 12-30 13:25Z.
  - Its m1, P5-07 (`max_days` 36), did pass the gate on the Dec ladders ~5 weeks out and filled 2 × 26 NO @0.95. So the gate
    opens where the distribution is wide, and `max_days` 14 cut the bot off from exactly that horizon. The committee's bear
    case said so ("cutting the window to 14 days removes the horizon the evidence is about").
- **Not a mechanism:** sizing. At $5,000, `int(25/px)` ≥ 25 = `min_qty` for every px ≤ 1.00, so the committee's `min_qty`
  block would have bound only at $2,500. Unexercised either way.
- **Blacklist:** hash 2a476e0dd73df9b4 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** this repeats **P5-02**'s eligibility-calendar rule. The specific form here: **if the gate opens only at a
  horizon the hold rule forbids, the bot has no live window.** Check that the gate passes on frames inside `max_days`
  before seating. A pass on wider, earlier ladders does not count.

## P5-06
*Macro ladder band maker (NEWLIST-001 on P5 ladders, quant maker, cadence fast), `strategies.p5_macro.p5_ladder_band_maker`,
hash 9d24142d82239244 (in the graveyard). Seated 12-09 01:54 UTC as a Rookie ($2,500 of $5,000). Retired by the Referee as
`idle` 2026-12-15 00:01 UTC. CRO post-mortem 2026-12-15 bell B. Sources: data/accounts/P5-06.json (oid 0), the strategy,
pods/P5/committee/p5_ladder_band_maker.md, the 12-11 duty-cycle note, and `p5_idle_gate_replay.py` (the bot's own
`plan_event` on every frame, plus a thin-rung census).*
- **The book:** post-only quotes at the probit-interpolated fair ± 1.5c on a thin rung (≥ 3c wide) whose two neighbours were
  tight (≤ 2c). Fair had to be 10-90c and inside the rung's own quotes. It covered KXFED, KXAAAGASM/MAXM/MINM and KXCPI
  ladders closing in 14 days, and stopped 6 h before close.
- **What lost: nothing; $0, 0 orders, 0 fills in 5.9 days.**
- **Mechanism (verified, replay): the rung it quotes did not exist inside its window.**
  - In-window frames were KXCPI-26NOV (59 frames, to 12-10 07:29Z) and KXFED-26DEC (23 frames, to 12-09 12:55Z): 504
    rung-frames, 311 tight, **2 thin**.
  - One thin rung had two tight neighbours: KXCPI-26NOV-T-0.2 at 71/74 (12-09 20:58Z) between 92/93 and 22/23. Its probit
    fair, 0.634, sat 7.6c under the rung's own bid, so it stood aside (:190). **0 rungs planned in 82 ladder-frames.**
  - The next eligible ladders, KXAAAGASM/MINM-26DEC31, enter on 12-17 04:59Z. The committee's only live example
    (AAAGASM-26DEC31-3.50 at 48/52) was outside `max_days` at seating. The PM was offered that choice and kept 14.
- **Blacklist:** hash 9d24142d82239244 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** this repeats **P5-02**'s eligibility-calendar rule, and **P6-08**'s "a minimum spread is the same filter as a
  volume cap": on 1c release ladders, a ≥ 3c rung with tight neighbours appeared in 1 of 504 rung-frames. Count the
  eligible rungs in the archive inside the window before seating, not on a live example outside it. Any reuse of the
  neighbour-probit fair also owes **P8-05**'s leave-one-out test.

## P5-08
*CPI combo Frechet maker m1 (MACRO-002, W50 child of P5-01, quant maker, cadence fast),
`strategies.p5_macro.p5_cpi_combo_maker_m1`, hash 54a22ff18c5d764a (in the graveyard). Seated 12-09 04:16 UTC as a Rookie
($2,500 of $5,000). Retired by the Referee as `idle` 2026-12-15 00:01 UTC. CRO post-mortem 2026-12-15 bell B. Sources:
data/accounts/P5-08.json (`orders` 0 at death but **oid 137**: it sent 137 orders), data/fills (the only KXCPICOMBO fill
in the fund is P5-01's), LESSONS ## P5-01, the 12-11 duty-cycle note, and `p5_idle_gate_replay.py` (the m1's own
`parse`/`ladder`/`band` and quote levels on each frame, with cell volume changes between frames).*
- **The book:** P5-01's post-only combo quotes, 3c outside the Frechet band, with one change: an empty ladder side counts
  as 0/1.
- **What lost: nothing; $0, 0 fills in 5.8 days.** It was not a zero-order bot: it quoted KXCPICOMBO-26NOV from 12-09
  04:19Z to 12-10 12:25Z. Its own pull then left it with nothing resting, which made it idle-eligible.
- **Mechanism (verified, replay; the fill split was verified in ## P5-01 and not re-run, because the local data branch is
  shallow): one print through its level in 32 h, and the parent took it.**
  - Over 69 quotable frames (148 cell-frames with a quote), combo volume rose in only 2 cell-intervals:
    - 0104A, +4 lots at 0.01. The bot had no quote on that cell.
    - 0102E, +3.7 lots between the 21:29Z and 21:59Z frames, last 0.44, through the 39c YES-ask level both bots rested.
  - That print gave P5-01 1 lot and P5-08 0 (roster-order tie, `print_left`).
  - The duty print had already shown 750 of 773 resting order-ticks sitting above the real best bid, a quote nobody hit.
  - The next combo, KXCPICOMBO-26DEC, enters `max_days` on 12-30.
- **Blacklist:** hash 54a22ff18c5d764a is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** this repeats **P5-01** (a mutant quoting its parent's levels sees only leftovers) and **P2-02** (count the
  prints that reach your quote price before seating; here there was 1 in 32 h, on a book that lists monthly). It also
  repeats **P5-02**'s calendar rule. Nothing new.

## P6-02
*Game ladder monotone sweep (STRUCTARB-002 on one game's totals ladder or one team's spread ladder, quant taker, cadence fast),
`strategies/p6_sports/p6_game_ladder_sweep.py`, hash c2ac3dc2a2bf3349 (in the graveyard). Seated 12-09 01:54 UTC as a Rookie ($2,500
funded of the committee's $5,000), retired by the Referee as `idle` 2026-12-15 00:01 UTC. CRO post-mortem 2026-12-15 bell B. Sources:
data/accounts/P6-02.json, data/fund/events.jsonl and graveyard.json, data/ticks.jsonl, the strategy, fund/roster.json,
pods/P6/committee/p6_game_ladder_sweep.md, pods/P6/research/2026-12-11-gate-count-audit.md and its script re-run here over all 210
snaps (12-09 01:36Z → 12-15 00:21Z), engine/adapters/kalshi.py, config/fund.json, and `reports/postmortems/p6p3_idle_replay.py` (new).*
- **The book:** inside one game's KX*TOTAL ladder or one team's KX*SPREAD ladder (7 leagues), buy YES on the looser rung and NO on
  the stricter one when the stricter rung's YES bid tops the looser rung's YES ask by both taker fees + 1c, walking displayed depth.
  Pre-game only, ≤ $150 per game. Committee: "violations may be rare"; its bear: the maker quotes the ladder "as one smooth curve".
- **What lost: nothing; $0, 0 orders, 0 fills in 5.9 days** (3,131 engine ticks, 2,923 fast). The idle clock is wall time, and
  36.9 h of the 5.9 days were the 12-11 17:07Z → 12-13 06:00Z engine outage (ticks.jsonl), so the bot had 4.4 engine-up days.
- **Mechanism (verified, its own `collect` replayed over 210 snaps): markets present, condition never met. This is P3-03's
  mechanism on sports ladders, not a new one.** In-window events were never 0 (min 36, median 81 per snap). Every line came from
  `strike`, so no ladder was dropped for mixed sources. Over 17,591 ladder-frames on 413 ladders, the best gross (stricter bid −
  looser ask) was +3c ×1, 0c ×13, −1c ×335, −2c ×1,852, and ≤ −3c on all the others.
  - The one cross was KXNCAAMBSPREAD-26DEC10BLUEVMI VMI2 ask 0.35 vs VMI7 bid 0.38 (12-10 02:34Z). It showed < 2 lots, so net was
    −1.0c at q = 1.
  - All 13 0c frames were rungs tied at a 0.03–0.07 floor (NFL SFLAC LAC6/7, NCAAMB NDSUILST NDSU7/12, NBA MILDAL DAL32/34), best net
    −0.7c. 300 of the 335 −1c frames had a leg ≤ 0.10 or ≥ 0.90.
  - Net > 0: 0. The audit harness plants a 6c violation and the bot's own `on_tick` orders both legs, so the zero is not wiring.
    The live bot, at about 15× the snapshot cadence, also never ordered.
  - One game's alt rungs are one maker's curve and stay ordered to the cent. Two taker fees (about 3.5c mid-ladder) are never covered.
- **Not the cause (code read):** non-priority series (NCAAMB/NHL/MLB/NCAAF/WNBA spreads and totals) lose rungs with vol24 < 25 or
  spread > 25c at fetch (engine/adapters/kalshi.py:293-297). Those are the "lifetime volume 0-300" rungs the THESIS names. NBA and NFL
  are priority (`series_by_pod.P6`), are fetched whole, and show the same zero.
- **Blacklist:** hash c2ac3dc2a2bf3349 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** **repeats P3-03 (count the crosses that clear fees in the archive before seating; if 0, seat nothing) and P4-01
  (run the taker's own `on_tick` over `data/snaps` first).** The sports-specific addition: same-event alt-total and alt-spread
  ladders are closed to a taker monotone arb on Kalshi. 17,591 ladder-frames gave one sub-2-lot cross.

## P6-03
*Same-game ML vs spread coherence (SPORTS-002, quant taker, cadence fast), `strategies/p6_sports/p6_game_line_coherence.py`, hash
bcc556b2ca0b26c2 (in the graveyard). Seated 12-09 01:54 UTC as a Rookie ($2,500 funded of $5,000), retired by the Referee as `idle`
2026-12-15 00:01 UTC. CRO post-mortem 2026-12-15 bell B. Sources: data/accounts/P6-03.json, events.jsonl, graveyard.json, the
strategy, fund/roster.json, pods/P6/committee/p6_game_line_coherence.md, the P6 gate-count audit re-run over 210 snaps,
`reports/postmortems/p6p3_idle_replay.py`, pods/P6/research/2026-12-10-ingame-coherence/README.md.*
- **The book:** cross-event identities in one game. (1) Buy YES on ML A and NO on spread A_k when the spread's YES bid tops the
  ML's YES ask. (2) Buy NO + NO on disjoint outcomes when the two YES bids sum above 1. Each must clear both fees + 1c at final size.
  Pre-game only, ≤ $150 per game. Committee: "expect few or no trades"; its bear: identity 1 has a built-in gap of P(A wins by less
  than k), about 3c at the first NBA rung, so it needs a ~7c dislocation on the deepest book in the game.
- **What lost: nothing; $0, 0 orders, 0 fills in 5.9 days** (4.4 engine-up days).
- **Mechanism (verified, its own `games` replayed over 210 snaps): markets present, both inequalities held every time.** In-window
  games never fell to 0 (min 146, median 213; median 44 had both ML and spread).
  - Over 8,919 game-frames on 195 games, the best gross was 0c ×3 and −1c ×98, never > 0, for either identity.
  - The three 0c frames were ties, not crosses: TORMIL, MIL ML ask = MIL2 bid 0.27 (12-10 23:56Z, 12-11 00:26Z); CHIBUF, BUF ML
    ask = BUF2 bid 0.54 (12-14 03:10Z).
  - The best net was −2.0c (NFL CHIMIA, 12-13 08:30Z). Net > 0: 0.
  - The slack is the probability of the margins between the lines, and the spread maker prices off the deep ML. So the
    inequality stays at least a tick inside the bound, and two fees sit on top of that.
- **Code defect, not the cause (verified):** `_GAME` (p6_game_line_coherence.py:19, :30) silently drops 9+-letter game codes: 192
  market-frames from UTRGVTXST, STNHMASSL and FISHMASSL. Re-run with `[A-Z0-9]{4,12}`, these give 0 evaluable identities in window.
  UTRGVTXST was in play by the first snap, and the MASSL games listed ML only. It fails closed and silent (see P6-04).
- **In play would not have helped:** P6's two-read connector check found 0 of 1,188 in-game identity checks gross > 0 (P6 research
  12-10). I read that result and did not re-run it.
- **Blacklist:** hash bcc556b2ca0b26c2 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** **repeats P3-03 and P4-01.** One addition: an inequality arb (P(cover) ≤ P(win), a bid sum ≤ 1) carries structural
  slack. It fires only when a dislocation beats that slack plus two fees. Measure the slack's distribution in the archive before
  seating. Here its maximum over 8,919 game-frames was 0c, against a wall of about 3-4c.

## P6-06
*Prop ladder monotone pair (SPORTS-001, quant taker, cadence fast), `strategies/p6_sports/p6_prop_ladder_pair.py`, hash
fb20041d4df2461a (in the graveyard). Seated 12-09 01:54 UTC as a Rookie ($2,500 funded of $5,000), retired by the Referee as `idle`
2026-12-15 00:01 UTC. CRO post-mortem 2026-12-15 bell B. Sources: data/accounts/P6-06.json, events.jsonl, graveyard.json, the
strategy, fund/roster.json, pods/P6/committee/p6_prop_ladder_pair.md, the P6 gate-count audit re-run over 210 snaps,
`reports/postmortems/p6p3_idle_replay.py`, config/fund.json, engine/adapters/kalshi.py.*
- **The book:** within one player's ladder in one stat series, keyed (series, `G:<game>|<player>`): KXNBAPTS/REB/AST/3PT, four NFL
  yardage and reception series, KXNHLPTS/SOG and KXWNBAPTS. Buy YES on the looser rung and NO on the stricter one when the stricter
  rung's YES bid tops the looser rung's ask by both fees + 1c. Pre-game only, ≤ $150 per ladder. The committee called it "a near-free
  option on rare prop-ladder breaks". Its bear: rungs sit 15-30c apart, so a break needs a ~30c dislocation of one rung.
- **What lost: nothing; $0, 0 orders, 0 fills in 5.9 days** (4.4 engine-up days).
- **Mechanism (verified, its own `ladders` replayed over 210 snaps): markets present, condition never close.** Ladders with ≥ 2 rungs
  were in window on 154 of 210 snaps. The audit traces the empty snaps to listing gaps: no pre-game slate yet, or the slate in play.
  - Over 32,225 ladder-frames on 1,577 player ladders, the best gross was −1c ×11, then −3c ×13 and −4c ×110. It was never ≥ 0.
  - All 11 −1c frames were penny rungs outside the bot's 3c-97c band: Sabonis 3PT 3+/4+ at 0.02/0.01, and Gafford 3+/4+ at
    0.03/0.02. Inside the band, the best was −3c (2 frames) and the median per-snap best net was −9.0c. Net > 0: 0.
  - The slack of this identity is P(k1 ≤ X < k2), the probability mass between adjacent rungs, and on prop ladders that mass is
    large. One template maker quotes the whole ladder as a coherent curve (the P6-07 entry found it Poisson-coherent). So this is
    P3-03's mechanism with a much wider gap.
- **Not the cause (code read):** the NFL, NHL and WNBA prop series are not P6 priority, so only rungs with vol24 ≥ 25 and spread ≤ 25c
  are fetched (kalshi.py:293-297). NBA props are priority and fetched whole, and they show the same zero. P6-04's audit lists this
  bot's start guard as clean (applied to every market).
- **Blacklist:** hash fb20041d4df2461a is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** **repeats P3-03: count the fee-clearing crosses in the archive before seating, and if the count is 0, seat nothing.**
  For player props the archive's answer was not even close: −3c at best in band, over 32,225 ladder-frames. The committee's bear had
  the live evidence on seating day (13 TOR@HOU ladders, gaps of −27c).

## P3-05
*Stale bracket pickoff (CRYPTOVOL-003, quant taker, shadow-first, cadence fast), `strategies/p3_ranges/p3_stale_pickoff.py`, hash
0f1fcca51cb80a74 (in the graveyard). Seated 12-09 01:54 UTC as a Rookie ($1,250 funded of $2,500), retired by the Referee as `idle`
2026-12-15 00:01 UTC. CRO post-mortem 2026-12-15 bell B. Sources: data/accounts/P3-05.json (`mem` at death), events.jsonl,
graveyard.json, data/ticks.jsonl, the strategy, research/ideas/CRYPTOVOL-003.md, pods/P3/committee/p3_stale_pickoff.md,
pods/P3/decisions.jsonl:5/13/29/39/51, pods/P3/NOTES.md, research/notes/p3-failopen-audit.md, engine/fetch.py,
engine/adapters/kalshi.py, `reports/postmortems/p6p3_idle_replay.py`.*
- **The book:** after a Coinbase spot jump between two fast ticks (≥ max(0.16%, 2.5σ)), lift a KXBTC/KXETH bracket quote whose price
  AND size are unchanged from the last tick, when the sibling KXBTCD/KXETHD fair (both siblings ≤ 2c wide) beats ask + fee by ≥ 3c.
  The bot shadows first. It goes live only after day 4, with ≥ 10 qualifying events in 7 days and ≥ 50% of them persisting to the
  next tick (:93-94). Committee bears: it is sparse, and the 5-day idle rule leaves almost no live time.
- **What lost: nothing; $0, 0 orders, 0 fills in 5.9 days** (4.4 engine-up days).
- **Mechanism (verified from its memory): no order was possible, because its own shadow counted 0 qualifying events.** At death,
  `mem.evs` = [] and `pers` = [0, 0]. `t0` equals `born`, so memory was never reset. `live` was therefore never true. CRYPTOVOL-003's
  own shelve test (< 10 events a week) fired. The trigger did fire:
  - The P3 PM counted 9 BTC and 10 ETH jumps in the first 28 h (decisions.jsonl:29; not re-run here).
  - My count over its last 61 spot samples (12-14 21:55Z → 15 00:01Z) is about 3 BTC and 2 ETH jumps under its rule, including
    −0.9% BTC and −1.4% ETH in one 2-minute step at 22:32Z. `evs` stayed 0.
  - Feed and engine were fresh. Sample gaps were 115–235 s, and `fetch_light` re-quotes the whole carried universe every fast tick
    (kalshi.py:415-427). It is not an engine constraint and not a code defect: the live gate fails closed (P3 fail-open audit).
- **Which link broke: unverified.** The bot stored only the final count, not its funnel, so the record cannot separate "quote moved"
  (:134) from "sibling > 2c" (:127) from "edge < 3c" (:136). The 30-min snaps bound only the price leg: its own `collect`, `sibling`
  and `tight` on 210 snaps, with spot proxied by the threshold ladder's 0.50 crossing.
  - Of 5,761 near-spot bracket-frames, 1,184 had a sibling wider than 2c, 281 had no sibling within tolerance, and 4,294 were priced.
  - Brackets sat at sibling fair: the best-side edge rounded to 0c in 1,425 frames and to −1c in 1,666.
  - **Edge ≥ 3c held in 20 bracket-frames, in 13 of 210 snaps.** In the crash-evening snaps (12-14 22:19–23:51Z) the best edge was
    +2.3c.
  - So a static ≥ 3c gap was rare (0.5%), and the live count says it never coincided with a jump and an unchanged quote.
- **Blacklist:** hash 0f1fcca51cb80a74 is in the graveyard; `new_bot.py` refuses it without `--parent`.
- **The rule:** **a shadow-first bot must count every link of its funnel each tick (trigger fired, candidates in reach, fair usable,
  quote unchanged, edge cleared), not only the final event, so that a null names the link that broke.** This extends the P4-04 rule
  ("log what the gates let through") to shadows. P3-05's 5.9-day shadow returned one bit, and the fund still cannot say whether
  set-and-forget bracket orders are absent or are present but never 3c off a tight sibling. Two corollaries:
  1. A live gate that opens on day 4 of a 5-day idle clock makes the seat a measurement. The memo should say so and size it as one.
  2. The fund records no frames faster than 30 min, so a thesis about 2-minute staleness can be tested only live. Log it that way
     from tick 1.
