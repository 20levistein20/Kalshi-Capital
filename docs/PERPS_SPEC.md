# Kalshi perps — what the paper engine assumes (verify monthly)

Status: written at the 2026-12-19 relaunch from Kalshi's docs and help pages and from live public quotes
(Kalshi connector). Items marked UNVERIFIED must be confirmed against live engine data (`data/health.json`
`stats.perps`, `data/meta/perp_tape.json`) by Engineering or the Fable improver.

## Endpoints (public GETs; base `https://external-api.kalshi.com/trade-api/v2`)
- `GET /margin/markets` — every perp (paged by `cursor`). `GET /margin/markets/{ticker}` — one perp.
- `GET /margin/markets/{ticker}/orderbook`, `GET /margin/markets/orderbooks` (several) — bid/ask levels.
- `GET /margin/trades` — public trades (cursor-paged; filter by ticker). Needed for perp maker fills.
- `GET /margin/markets/{ticker}/candlesticks` — OHLC history (`start_ts`, `end_ts`, `period_interval`).
- Docs: docs.kalshi.com/margin (perps = "margin" in the API); production REST "rolling out member by member".
- UNVERIFIED: that these GETs answer without authentication from GitHub Actions (the Kalshi connector reads
  them as public). If `health.stats.perps.err` shows 401/403, the perps desk sees no quotes and trades nothing.
- UNVERIFIED: exact JSON shapes of orderbook and candlesticks; `engine/adapters/perps.py` parses several shapes.

## Contract economics (observed live, 2026-12-19)
- Quote = dollars per contract; one contract = `contract_size` units of the underlying; underlying = price / cs.
  WTI 0.8116 (cs 0.01) = $81.16/bbl · Brent 0.8911 (0.01) · HH gas 0.3247 (0.1) = $3.247/MMBtu · diesel 3.3515
  (cs 1, $/gal) · RBOB (cs 1, $/gal) · gold 3.6596 (0.001) = $3,659.6/oz · silver (0.01) · copper 5.47 (cs 1).
- `reference_price` = the underlying index (energy: front-month futures index, e.g. WTI1M); `settlement_mark_price`
  = the exchange mark; `tick_size` 0.0001; `minimum_quantity` 0.01; "no ask" is reported as 922337203685477.58.
- Schedule: energy and most metal perps closed at weekends (last tick Fri ~22:00 UTC, reopen Sun 23:00 UTC)
  with a daily break; `schedule.is_open` says which. Gold and silver showed live books on Saturday.

## Funding
- Every 8 h at 12:00 AM, 8:00 AM and 4:00 PM US Eastern; positive rate: longs pay shorts; clamped to ±2% per
  interval; |rate| < 0.01% set to zero (help.kalshi.com "What are Perpetual Futures?", news.kalshi.com
  "funding rate"). The engine uses a published rate field when the API carries one, else the premium of mid
  over the reference index with the same deadband and cap. UNVERIFIED: the API field name for the rate. An estimated rate is zero while the book is closed.

## Fees
- Tiered by 30-day perps + prediction volume (CFTC filings by KalshiEX, 2026; help.kalshi.com "Fees"); base
  tier 0 taker 12 bps, maker 5 bps of notional (fee schedule PDF, effective 2026-07-07); energy and FX perps carry fees since the October 2026 filing.
  The paper broker charges tier 0: taker 12 bps, maker 5 bps (`config perps.fees`).

## Engine integration
- Every fast tick: `GET /margin/markets` (one page) + orderbooks for the configured perps (`books_always`).
- Daily: hourly candlesticks for 30 days → `data/cache/perp_candles.json` (backtest `--mode candles`).
- Paper broker: taker orders (`ctx.perp_order`) and, since 2026-12-25, post-only MAKER orders (`ctx.perp_quote`,
  `engine/perpmaker.py`): see "Perp maker" below.

## History and quote fields exposed to strategies (2026-12-25)
- Quote (`engine/adapters/perps.py` `normalise`, kept in `data/snaps` by `runner._compact`): `next_close` =
  `schedule.next_close_ts` (null when none; it also reports the 22:00Z daily pause on ordinary days), `next_open` =
  `schedule.next_open_ts`, `ref_ts` = `reference_price.ts_ms / 1000` (checked on the public market read 2026-12-25: a
  closed HH perp carried the reference stamp of its 2026-12-24 18:44:59Z close, so it is the last real index quote
  time; the book itself has no timestamp, and `settlement_mark_price.ts_ms` keeps advancing while closed so it is NOT
  used), `halt_sources` = the market's top-level `halt_sources` list (also read from `schedule` if it ever moves there;
  carried only when non-empty; its element shape is UNVERIFIED because it was empty when read). Snapshots written
  before 2026-12-25 lack all four: they read `None`.
- Bars (`meta/perp_bars.json`, format unchanged: `[ts, mid, ref, spread, open]`): `PerpHistory.series(res='bars')`
  adds the fields `open` and `stale` and the argument `open_only=True`. `stale` is derived at read time (an open bar
  whose mid, ref and spread equal the previous stored bar's); it is not stored, so existing rows and new rows behave
  alike and no migration or write-path change is needed. `bar_flags(rows)` in `engine/perptape.py` is the one definition.
- Candles (`cache/perp_candles.json`, `[ts, o, h, l, c, vol]`): ts is the period END (the close matches the engine's
  bar labelled ts - 30 min to ~2-4 bp, against 10-20 bp for the other offsets); there is no candle while a perp is
  closed (gaps of 2 h to 50 h in the cache). `res='hourly'` accepts `field` mid (close) / high / low / open.
- No look-ahead: the runner builds `PerpHistory(..., now=frame time)`, which hides every tape row, bar or candle
  stamped after the frame. `scripts/backtest.py` seeds its sandbox with no candle cache, so `hourly` there holds only
  the bars the replay itself wrote (ops/requests/P6-backtest-candle-cache.md); if it is seeded later the cut applies.
- Vol: `engine.sdk.realized_vol_bars`, `gap_returns` and `ctx.perp_realized_vol` skip closed and stale bars and price
  the reopen gap as one return over its elapsed time (or exclude it). Fit models on `open_only=True` series: a closed
  block is a flat line at another level and shows as a fake level shift at every close and reopen.

## Perp maker (2026-12-25, engine/perpmaker.py)
- `ctx.perp_quote(ticker, qty, fair, limit, ttl=, reduce_only=)` rests a post-only order (qty > 0 bids, < 0 offers) in
  `acct["perp_orders"]`. Rejected if it would cross the displayed book, the perp is closed, HALT is on, or the stress gate
  allows none of an increase. `q_ahead` = the size displayed on its side at its price (0 when it improves the best
  price; a full last visible level when deeper than the book we see). TTL as for event orders
  (`execution.max_order_ttl_ticks`). `ctx.perp_resting` lists them; `ctx.cancel(id)` / `cancel_all()` remove them.
- It fills ONLY on public prints (`GET /margin/trades`, fetched each tick only for perps where some bot has a resting
  order; deduped by trade id; `stats.perps.trades` = [tickers, prints, errors]). A print strictly THROUGH the limit
  fills it whatever the print's side says (and so does a print whose side is unknown); a print AT the limit counts only
  when its taker side is the right one, and it first consumes `q_ahead`. Each print is worth
  `execution.maker_print_fraction` (50%) of its size and is allocated once fund-wide, oldest resting order first.
- Fills book at the limit price with the perps MAKER fee (`perps.fees.maker_bps`, tier 0: 5 bps). Increases are
  re-checked against the stress gate and free cash at fill time (a resting order reserves no cash); reductions never are.
  `cancel_buys` (blocked pod, pause, Amber/Red close-outs) drops every resting perp order except `reduce_only` ones;
  `liquidate` drops all.
- UNVERIFIED: the JSON shape of `/margin/trades` (`adapters/perps.parse_trade` accepts `price|price_dollars`,
  `count_fp|count|quantity|size`, `created_time|ts|ts_ms`, `taker_side|side`). If `stats.perps.trades.errors` stays
  above 0 or prints stay 0 while orders rest, Engineering reads the live shape and fixes the parser.
- Not modelled: queue position changes when displayed size at our level is cancelled (the queue only shrinks by prints),
  and iceberg/hidden size.

## Funding: what the primary sources say (read 2026-12-25 by Engineering; NOT yet applied to the engine)
Sources reached with WebFetch (stored copies dated 2026-12-25; help.kalshi.com pages came back paraphrased, the CFTC
filings quoted):
- CFTC GOLDPERP self-certifications (cftc.gov/filings/ptc/ptc07212611017.pdf, ptc09082624176.pdf): funding "At 10:00 AM ET
  on each Monday through Friday (once per day)", Monday covering 72 h; deadband 0.002%, clamp +-2.00%, every premium in
  the period "receives identical weight regardless of its chronological position".
- CFTC WTIPERP (ptc10202635057.pdf) and WTIFUTURE (ptc10072632195.pdf): "At 2:30:00 PM ET on each day on which the
  Reference Contract is open", the per-second premiums weighted equally, at least 3,600 qualifying observations or the
  rate is zero; deadband $0.01/bbl, clamp +-$1.00/bbl (= $0.0001 and $0.01 per 100-bbl contract).
- help.kalshi.com/en/articles/15357613 and /19008083: the 12 AM / 8 AM / 4 PM ET three-a-day schedule is the CRYPTO
  class; metals 10:00 ET, energy 14:30 ET, once a day; "The funding rate has no interest-rate component"; payment =
  quantity x funding mark x |rate|, longs pay when positive; settled in the next settlement cycle.
- Conflict left open: docs.kalshi.com's estimate endpoint calls the rate "a time-weighted average of the premium index
  over [last_funding_time, now)" while the help page says non-crypto classes use equal weighting.
- Metals filings read 2026-12-25 bell F (subagent via WebFetch, which returns short quoted fragments; NOT diffed against the
  PDFs, so confirm any number before hard-coding it): silver ptc07212611023 (Jul 21, 50 oz) and ptc09082624183 (Sep 8, 1,000 oz),
  platinum ptc09212628701 (50 oz), palladium ptc09212628707 (50 oz), copper ptc08182617967 (Aug 18, 1,000 lb) and
  ptc10042631343 (Oct 5, 10,000 lb), aluminium ptc10042631349 (10 t, LME 3-month feed). All carry the gold funding terms: 10:00 ET
  Mon-Fri, Monday 72 h, equal-weight mean of per-MINUTE premiums (premium = (one-minute VWAP - reference)/reference; minutes
  with no trade excluded), deadband 0.002%, clamp 2.00%, no interest term, no premiums or transfer on a holiday session. The
  3,600-observation floor of the WTI filings is NOT IN the metals filings (only "if N is zero the rate is zero"). Silver and
  copper each have two filings with different contract sizes: which one KXSILVERPERP / KXCOPPERPERP lists is not in the filings.
- Energy (HH, Brent, RBOB, diesel): NO filing found (about 15 searches; cftc.gov/filings/ptc index fetch was refused). Public perps
  metadata (search_perps_markets, not filing text): funding_cap / funding_deadband per contract, HH 0.01 / 0.0001 (contract_size
  0.1), Brent 0.01 / 0.0001 (0.01), RBOB 0.05 / 0.0001 (1.0), diesel 0.05 / 0.0001 (1.0), WTI 0.01 / 0.0001 (0.01, matches its
  filing: $1.00 and $0.01 per bbl); invalid-premium handling "dampen" for WTI, HH, Brent but "exclude" for RBOB and diesel.
  Funding time and observation floor for these four are unknown. Do not reuse the WTI clock for them without a source.
So the paper engine's 3 instantaneous charges a day (0/8/16 ET on the mid-ref premium) are NOT Kalshi's commodity rule.
They stay for now because they are the dearer of the two and the change moves every desk's measured P&L: see
ops/requests/ENG-perp-funding-rule.md for what remains to be done before it is switched.

## Funding: the energy filings (Engineering 2026-12-26 bell D; read, NOT applied)
Three subagents read 22 CFTC filings found by search through WebFetch. WebFetch summarises each PDF with a small model, so every
number below is a PARAPHRASE that has NOT been diffed against the PDFs (the shell cannot reach cftc.gov: 403 from the proxy); confirm
before hard-coding. What the filings are: the energy products are listed as cash-settled FUTURES with a 10-year expiry and a daily
funding transfer ("The Contract is not a perpetual contract"), not as perpetuals; the engine's tickers (KX*FUTURE) match.
| product (filing) | funding time | observations | min obs | deadband | clamp | size |
|---|---|---|---|---|---|---|
| Brent (ptc11132652394, Nov 12) | 2:30 PM ET, days the Reference Contract (ICE Europe) is open | equal-weight per-second premiums | 3,600 | $0.01/bbl | +-$1.00/bbl | 100 bbl |
| WTI perp (ptc10202635057, Oct 20) | 2:30 PM ET, NYMEX days | equal-weight per-second | 3,600 | $0.01/bbl | +-$1.00/bbl | 100 bbl |
| WTI future (ptc10072632195, Oct 7) | same | same | 60 qualifying seconds (one reader; the other says 3,600: CONFLICT) | $0.01/bbl | $1.00/bbl | 100 bbl |
| Henry Hub (HHGASFUTURE, ptc11122652305, Nov 12) | 2:30 PM ET, NYMEX days | equal-weight per-second | 3,600 | $0.001/MMBtu | +-$0.10/MMBtu | 1,000 MMBtu |
| RBOB (RBOBFUTURE, ptc12092666588, Dec 9) | 2:30 PM ET, NYMEX days | equal-weight per-second | none (zero if n = 0) | $0.0001/gal | $0.05/gal | 10,000 gal |
| TTF (TTFFUTURE, ptc12202672083, Dec 20; RECORD-ONLY since 2026-12-26: `perps.candles_only`, candles and nothing else) | 2:30 PM ET every day | equal-weight per-second | not stated | $0.01/MWh | +-$1.00/MWh | 100 MWh |
| diesel / ULSD | NO FILING FOUND | | | | | |
Common: positive rate, longs pay shorts; no interest term; impact notional $1,000; per-second premium
PI = max(0, IBP - UPI) - max(0, UPI - IAP); no transfer on a day the Reference Contract is shut, an early close moves the window end.
Cross-check that does NOT depend on the paraphrase: the public perps metadata (search_perps_markets, read 2026-12-25) gives the same
per-contract deadband and cap: Brent 0.0001 / 0.01 (size 0.01 bbl = $0.01 and $1.00 per bbl), HH 0.0001 / 0.01 (size 0.1 = $0.001 and $0.10 per MMBtu),
RBOB 0.0001 / 0.05 (size 1.0 = $0.0001 and $0.05 per gal), WTI 0.0001 / 0.01. Diesel's metadata is 0.0001 / 0.05 like RBOB, which is NOT a source for its
funding time. Resolved: the equal-weight vs "time-weighted" conflict for ENERGY: every energy filing says each observation is weighted equally (the docs'
"time-weighted" is a per-second equal-weight mean). Still unresolved: HH's Section I says per-interval prices are volume-weighted while its Appendix A says
equal-weighted per-second observations; the WTI minimum (60 vs 3,600); diesel's whole schedule.
`python3 scripts/funding_whatif.py --energy` (read-only, 14:30 ET weekdays, dollar premiums per contract, the 3,600-second floor of Brent and HH applied as 2 open 30-minute bars (`engine.perps.min_obs_for`, config `min_open_s`; WTI none until its 60 vs 3,600 conflict is settled), bars stamped at their END since 2026-12-26 so no window looks past its instant, diesel's terms ASSUMED = RBOB's): on the 3 days of open non-stale bars in data/meta/perp_bars.json, long side bp of notional per ET day,
legacy 0/8/16 ET rule vs the filing rule: WTI +2.24 vs 0.00, Brent -13.43 vs -1.05, HH -171.93 vs -36.00 (4.8x; the HH long is PAID under both: the premium is
negative), RBOB +1.23 vs 0.00, diesel +0.46 vs +1.28. One short regime, 3 days: the size of the change, not a forecast. Energy stays on the legacy rule
(`check_funding_rule` still refuses it) until diesel's filing is read, the min-obs/volume-weighted conflicts are settled against the PDFs and the CRO has noted it.

## Funding: the size of the change (Engineering 2026-12-25 bell B; measured, not applied)
`python3 scripts/funding_whatif.py` (read-only) replays the engine's 0/8/16 ET instantaneous rule against the once-a-day
10:00 ET Mon-Fri equal-weight rule (deadband 0.002%, clamp 2%) on the open, non-stale 30-minute bars in
data/meta/perp_bars.json, for a long dollar of notional, bp per ET day: gold 9.5 vs 3.5, silver 3.5 vs 0.2, platinum 30.8 vs
8.5, palladium 27.0 vs 12.3, copper 5.1 vs 1.6, aluminium 19.2 vs 8.1 (3-5 days of bars each, one regime, premiums mostly
positive so longs pay). The pure pieces are `engine/perps.py weekday_instants` and `commodity_funding_rate` (tests/
test_funding_commodity.py); `apply_funding` still uses the old rule until the CRO has noted the switch (ops/requests/
ENG-perp-funding-rule.md).

## Funding: the switch (Engineering 2026-12-25; built, OFF by default)
`apply_funding(acct, quotes, cfg, prev_ts, now, premiums=None)` now has an opt-in commodity rule behind `perps.funding_rule`
(`{"default": "legacy", "METALS": "legacy"}`; lookup: `tickers[<t>]`, `<ticker>`, class METALS/ENERGY from the perp's grp, `default`) and
`perps.funding_effective_from` (UTC epoch or ISO string; null = never). With "commodity" for METALS, instants before
`effective_from` still use the legacy 0/8/16 ET charge, then each 10:00 ET weekday charges `q x px x commodity_funding_rate` of the open,
non-stale premium samples in (previous instant or `effective_from`, instant]; terms in `perps.funding_commodity.METALS`. Energy can never
be switched: `check_funding_rule` raises, `apply_funding` ignores it with a log note. The engine keeps premium history only on disk
(`perp_bars.json`, 30 min bars, 30 days): `premium_samples(data, tickers)` builds the samples, and until `engine/runner.py` passes them
the switch is inert (legacy kept, noted once). Tests: tests/test_funding_wiring.py.

## Funding: the energy rule in code (Engineering 2026-12-26 bell B; built, OFF)
`engine/perps.py` now carries the energy terms next to the metals': `perps.funding_commodity.ENERGY` (config/fund.json) = 14:30 ET, `unit: "usd"`,
deadband $0.0001 and cap $0.01 per contract (RBOB and diesel cap $0.05), `min_obs` 1 plus `min_open_s` 3600 on Brent and HH (2 open 30-minute bars; WTI none, RBOB none), `holidays_et` ["2026-12-25", "2027-01-01"], `enabled: false`.
Units: the perp books are quoted per contract (WTI/Brent 0.01 bbl, HH 0.1 MMBtu, RBOB/diesel 1 gal), so the filings' dollars-per-unit terms are
the contract dollars above and the charge is `q x clamp(mean(mid - ref))`, NOT `q x px x rate` (`commodity_charge`; `premium_samples(..., pc=)` hands
energy tickers dollar premiums and metals fractions). `weekday_instants(..., skip_dates)` drops holiday dates, so the next instant's window runs back to
the last real one (Thursday 12-24 14:30 ET -> Monday 12-28 14:30 ET). Gates, in code: `check_funding_rule` refuses `ENERGY`/WTI/Brent/HH/RBOB
"commodity" unless `ENERGY.enabled` is true, `default` always, and a diesel ticker always (`unread: true`: no filing found, its cap is RBOB's by assumption);
naming the ENERGY class leaves diesel on legacy at run time. `apply_funding` ignores a slipped config with a log note. Default behaviour is byte-identical
(tests/test_funding_wiring.py, tests/test_funding_energy.py). Before `enabled` can be true: the PDFs diffed against the WebFetch paraphrase, the WTI
minimum-observation (60 vs 3,600) and HH volume- vs equal-weight conflicts settled, the 3,600-second floor accepted as the 2-open-bar approximation (a bar open at its last tick is not 1,800 open seconds)
for Brent and HH, the NYMEX holiday list checked, diesel's filing, the CRO's note, then ONE commit at a Sunday 23:59 UTC boundary.
Sanity check (2026-12-26 bell B, start-stamped bars, no floor) on the real bars (WTI +2.1, Brent -11.5, HH -220, RBOB -0.5 bp of the reference over 4 instants; the what-if now reads WTI +0.85 vs 0.0, Brent -9.0 vs -1.0, HH -162 vs -36 bp/day with end-stamped bars and the floor) agrees in sign and order of magnitude with `funding_whatif.py --energy`.


## Record-only perps: `perps.candles_only` (2026-12-26)
`KXTTFFUTURE` (Dutch TTF 1M future, contract size 0.01, listed about 2026-12-16) is in `perps.candles_only`, not in `perps.tickers`. The engine
files its hourly candles in `cache/perp_candles.json` (`engine.perptape.backfill`, one candle GET a day) and does nothing else with it: no live
quote, book, tape, bar, funding charge, stress limit or order, so no desk can trade it and the slow tick gains no GET. A ticker added to the
config is fetched on the next slow tick (not tomorrow) without moving the daily stamp; a failed early fetch waits for the daily refresh, and a
failed daily fetch keeps that ticker's previous copy. `ctx.perp_hist("KXTTFFUTURE", "mid", "hourly")` reads it (`und=True` divides by the entry's `cs`).
`scripts/backtest.py --mode candles` offers it no step but seeds its candles (cut at the first step) as history. The backfill cannot reach before the
listing: about 8 calendar days at the start. To trade a record-only perp a desk files an idea with a measured edge and Engineering moves the entry into
`tickers` (its `grp`/`idio` are already there); until then do not size TTF carry from the ledger (energy funding is still the legacy schedule).
Tests: tests/test_candles_only.py.

## Funding: what bell E read (Engineering 2026-12-26 ~21:0xZ; 3 subagents, WebFetch/WebSearch, NOT applied)
WebFetch summarises each PDF with a small model and limits quotes to about 125 characters, so "verbatim" below means a sentence the fetch returned
under a verbatim prompt; the rest is paraphrase. Two fetches were refused by the tool (`PROVENANCE_REQUIRED`: no permission answer, do not retry), so
**Henry Hub (ptc11122652305) and Brent (ptc11132652394) were NOT read this shift** and every HH/Brent number above stays a paraphrase from bell D.
- **WTI 60 vs 3,600: settled as two products.** WTIFUTURE (ptc10072632195, Oct 7), Appendix A, Funding Rate: "If N is less than the Minimum Qualifying
  Intervals of sixty (60), the Funding Rate shall be zero." (twice, two wordings; a search for 3,600 found nothing in its first 100,000 characters; its
  other "60"s are the settlement window). WTIPERP (ptc10202635057, Oct 20): "If n is less than the Minimum Qualifying Observations of three thousand
  six hundred (3,600), the Funding Rate shall be zero." (twice). Both: arithmetic / equally weighted mean of per-second premiums, 2:30 PM ET each day the
  Reference Contract is open, $0.01 and $1.00 per bbl, 100 bbl (those three are paraphrase for the perp). The engine's KXWTIFUTURE is the future
  (inferred from the name; Kalshi's help page "Energy futures perpetuals" lists WTIFUTURE.pdf, BRENTFUTURE.pdf, HHGASFUTURE.pdf, RBOBFUTURE.pdf,
  DIESELFUTURE.pdf under kalshi-public-docs.s3.amazonaws.com/regulatory/product-certifications/), so it carries `min_open_s` 60 = one bar = no floor in
  practice (config + test, behaviour unchanged). Open sub-point: the future's Concise Explanation was paraphrased as "a one-tick deadband and a $1.00
  clamp"; check that sentence against "$0.01".
- **RBOB (ptc12092666588) read in full (112,954 chars), mostly confirmed.** Verbatim: "The Periodic Transfer Time is 2:30:00 PM ET every day (once
  per day)"; "every computed Premium Index observation receives the same weight irrespective of its chronological position"; "If n is zero, the Funding
  Rate shall be zero."; deadband "$0.0001 per gallon", clamp "$0.05 per gallon"; "an amount equal to the Funding Rate multiplied by the Trading Unit
  (10,000 gallons)"; "Impact Notional (IN) is $1,000"; "Each Funding Period runs from the immediately preceding Periodic Transfer Time to the current
  Periodic Transfer Time."; "Premium Index observations are computed only during the one-second intervals in which the Reference Contract is open". No
  minimum count found. Two corrections to the table above (paraphrase, medium confidence): (1) an EARLY CLOSE does not move the 2:30 PM ET transfer time,
  the contract just stops producing observations (verbatim only "On a day on which the Reference Contract closes early, the Contract closes at the
  same time;"); (2) the filing says "every day" and handles a shut Reference Contract through n = 0 (rate zero), not through a "no transfer" sentence;
  "no interest term" was NOT found in the RBOB text (it IS stated on Kalshi's help page 19008083: "no interest-rate component"). The rate is dollars per
  gallon, not divided by the index; an undefined IBP/IAP term counts as zero, so a one-sided book still yields an observation (paraphrase: check before
  coding the sample rule).
- **Diesel / ULSD: still unread, but located.** Kalshi's help page lists its certification as dated "Dec 9, 2026", rulebook name DIESELFUTURE, 10,000
  gallons, tracks "Pyth's index of NYMEX NY Harbor ULSD futures" (blend of two delivery months, rolling in five steps), trading Sun 6pm to Fri 5pm ET,
  funding limits "set in dollar amounts". The Kalshi-hosted PDF (URL above, DIESELFUTURE.pdf) is the fastest route to its terms; the tool refused it
  and cftc.gov neighbours of ptc12092666588 (Dec 9 filings run at least ptc12092666569 to ptc12092666816). Generic Kalshi Energy terms (help 19008083,
  summariser quotes): one funding event a day at 2:30pm ET, equal weighting, impact notional $1,000, no interest term, seconds counted only while the
  underlying market is open; diesel at 2:30 PM ET is INFERRED, not read. The perps API has `GET /margin/funding_schedule?asset_class=Energy`
  (docs.kalshi.com get-funding-schedule), a public way to confirm the time.
- **Holidays (energy and metals), 2026-12-26 to 2027-03-31.** Kalshi's own help page (trading hours, summariser quotes) lists for WTI, Brent, HH, RBOB and
  diesel: Dec 24 closes 1:45pm; Dec 25 closed; Dec 31 closes 5pm; Jan 1 closed; MLK and Presidents' Day "pause 2:30pm to 6pm" (the funding minute falls
  INSIDE the pause); Good Friday "closed from 5pm Thursday". Exchanges: CME "No trading for Friday March 26th trade date in observance of Good Friday"
  (verbatim) and ICE Europe Good Friday "UK and US Holiday Closed"; Dec 25 and Jan 1 closed at both (ICE verbatim; CME inferred). CME settles nothing
  Jan 1, Jan 18 (MLK) and Feb 15 (Presidents' Day) ("will not derive or disseminate settlement prices"); whether Brent trades on MLK and Presidents' Day was
  not retrieved (ICE key A exception list). ICE Dec 24 early close about 14:00 ET (before the funding minute), Dec 31 about 15:00 ET (after it): column
  meaning inferred. Done in config: `holidays_et` now also holds 2027-03-26 for METALS and ENERGY (test_funding_floor.py). NOT added: MLK/Presidents' Day
  (the pause reading says the funding minute is inside a pause, so the day yields observations only before 2:30pm; the day-level rule needs the filing
  text on pauses) and Dec 24/31 (open sessions).
Still gating `ENERGY.enabled`: HH and Brent read from the PDFs (volume vs equal weight, 3,600), the diesel filing, the pause/early-close rule, the CRO's
note, a Sunday 23:59 UTC boundary.


## The perp trade tape (Engineering 2026-12-27)
`engine/perpprints.py` records every public print of every traded perp (`GET /margin/trades`, one GET per perp every ~5 min, `perps.print_record` in
config) in `data/meta/panel/perp_prints/<day>.jsonl[.gz]`, kept for good; read it with `panel.perp_prints(data, start, end, tickers)` ->
`{t, ts, px, n, side (the TAKER's), id}`. Bookkeeping only: the broker keeps its own fetch for resting orders, nothing here reaches a bot or the
funding rule. Limits are in the module docstring (paging, 30 s overlap, cadence, venue row shape checked live on gold and silver only, see below: a row `parse_trade` cannot read is not
recorded, so check `stats.perp_prints` and the file after the first live ticks). `python3 scripts/perp_markout.py` joins the prints to the quote
tape (taker-signed markout at 1-60 min, maker edge net of the 5 bp fee, slot-clustered t, a verdict fixed in code); it needs weeks of prints before
its verdict can leave "NOT TOLD APART FROM ZERO". tests/test_perp_prints.py, tests/test_perp_markout.py.

Live check of the print rows (Engineering 2026-12-27 bell B, 09:13Z-11:24Z, a Sunday: only KXGOLDPERP and KXSILVERPERP were open): 7,815 prints recorded
(6,446 gold, 1,369 silver), 0 repeated trade ids, no gap longer than 1.5 min between prints of a ticker, sides buy 4,381 / sell 3,434. Units: the print price
is dollars per contract like the quote tape (median |print - mid| 0.14 bp gold, 1.4 bp silver; 72% / 87% of prints sit inside the tape's bid-ask). The
taker side is consistent with the price: of the prints not exactly at the mid, 91.3% (6,945 of 7,606) are above the mid when the side is "buy" and below
it when "sell" (the rest is the tape's up-to-2-minute-old quote). So the `/margin/trades` row parsed by `parse_trade` (`price`, `count_fp`, `created_time`,
`taker_side`, `trade_id`) is confirmed for the two metals perps. The energy perps and the other metals were closed (weekend), so their rows stay unchecked
until a weekday: re-run this check then (`python3 scripts/perp_markout.py` prints a ticker's prints and the units line). `perp_markout` verdicts are still
all "NOT TOLD APART FROM ZERO": 2.2 hours of prints is 4 thirty-minute slots, the verdict wants 30.

## Hourly candle glitches (Engineering 2027-01-01 bell A)
The venue served two impossible hourly candles on 2026-12-31 (KXWTIFUTURE high 1.9999 on a 0.79-0.81 hour; KXTTFFUTURE low and close 0.1 on a 0.70 hour).
`engine.adapters.perps.clean_candles(rows, tol=0.30)` (pure, idempotent, tests/test_candle_glitches.py): a row whose CLOSE is more than 30% from
the close of every neighbour it has is DROPPED; a high more than 30% above max(open, close, neighbours' closes), or a low more than 30% below the
min, is CLAMPED to max/min(open, close). It runs at intake (`fetch_candles`, so the cache, the archive and the deep walk are clean from now on) AND
on every read (`panel.perp_candles`, `PerpHistory.candles`), because rows already filed keep the glitch: the archive is never rewritten by it.
`health.json` stats `perp_candle_glitches` ({ticker: [clamped, dropped]}, slow ticks) counts what the readers still clean. Measured on the ledger
today: exactly those two rows, none on the other 10 perps' 17,000+ candles. A real gap that the next hour confirms is kept. Limit: two or more
consecutive glitch hours confirm each other and pass.
