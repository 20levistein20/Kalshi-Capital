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
