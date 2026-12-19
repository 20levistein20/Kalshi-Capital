# P5 macro series census: where can a bot act every 5 days? (2026-12-13)

*P5 researcher (Opus), for PM Celeste Navarro. Read-only on `data/`. Kalshi public read tools only (search_markets,
get_market, get_event_odds), fetched 2026-12-13 08:12-08:16Z. Scratch scripts (not committed) are in the session scratchpad:
`census.py`, `perday.py`, `stats.py`, `bridge.py`. Every number below comes from one of those runs or one tool read.
"not measured" means exactly that.*

## 0. Bottom line
- **No series clears all three bars** (inside the mandate, a real fair that acts at least every 5 days, not already
  killed) **with a leak-free replay on the existing snapshots.** That is the honest result.
- The only short-cadence series in the mandate with real flow are the gas complex (KXAAAGASD daily, KXAAAGASW weekly)
  and weekly claims. They are already covered by P5-03, P5-05 and MACRO-008, and the measured gas maker markout is
  negative (flow census: -2.29c weekly, -4.41c daily).
- One new Kalshi-internal relation turned up: the gas **monthly-low ladder (KXAAAGASMINM) against the month-end ladder
  (KXAAAGASM)**. It is a lead for a shadow log, not a build: it exists in only 5 snapshots, and one month is one path.
  See §3.
- The engine rarely sees series outside `series_by_pod`; see §1.3. Several in-mandate weekly and daily series (10Y
  daily, continuing claims, PPI, retail sales, PCE, MBA applications) are **in no snapshot at all**. A bot on them
  needs a universe request first.

## 1. Method and data limits
1. **Snapshots.** 2026-12-09 (44 frames), 12-10 (48), 12-11 (33, to 16:41Z), 12-13 (5, 06:00-08:00Z, a weekend
   morning). 12-12 is missing. A market is "near money" when its mid is 15-85c. Spread = ya - yb. vol24 is the
   snapshot field. "Flow" is the share of consecutive same-market frame pairs (<45 min apart) with Δvol > 0. All are
   medians over every near-money observation across the four days.
2. **Live reads.** `get_event_odds` / `get_market` return page 1 only (12 outcomes, `more_available: true`), so the
   live strike counts are lower bounds.
3. **Engine universe (read in `engine/adapters/kalshi.py` `fetch`/`_finish`).**
   - Every ticker of a `series_by_pod` series is "priority". It skips the vol24 >= 25 and spread <= 25c filter.
     Only a market with no bid and no ask is dropped.
   - Every other market must pass that filter. It then competes for `max_markets` = 900 tier-1 slots ranked by
     vol24 (`config/fund.json`).
   - In practice, a series outside P5's list appears only if its strikes are among the top ~900 of all of Kalshi by
     24h volume.
     - KXUST10AD (near-money vol24 319-578, Dec 14 ladder) appeared in 0 of 130 frames.
     - KXCONTCLAIMS, KXUSPPI, KXUSRETAIL, KXPCECORE, KXPCEHEAD, KXMBAAPPS, KXNHSALES, KX10YRRATEEVENT: 0 frames.
     - KXAAAGASMINM-26DEC31-3.30 (vol24 169) is also absent. Only its 3.05/3.35/3.40 strikes appear, on 12-13.
   - Open discrepancy: KXFED is a P5 priority series, yet 12-13 frames hold only 6-8 KXFED markets (10-26 on
     12-09..11). The 12-11 Fed-chain note saw the same thing. I did not resolve why.
4. **ext feeds** (`data/health.json`): coinbase_btc/eth, deribit_dvol_btc/eth, nws_* and obs_* (7 cities). No macro,
   rates, fuel or oil feed. The only bot-visible macro data is Kalshi itself: books, tape for watched markets, and
   `ctx.settled`.

## 2. Census table
Columns: snaps = frames that hold any market of the series, out of 130. Spr/vol24 = median near-money spread (c) and
vol24 over all frames. Flow = share of frame pairs with Δvol > 0. Filter: P = P5 priority (no filter);
F = passes only through the volume/rank filter; ✗ = never in a snapshot.

| Series | Settles on | Cadence | Next settle (close, UTC) | Strikes (snap 12-13 08:00 / live p1) | Spr c / vol24 (source) | Flow | Filter | P5 bot |
|---|---|---|---|---|---|---|---|---|
| KXFEDDECISION | FOMC decision bucket | ~6 wk | 27JAN 01-27 18:59 | 24 (9 events) | 1 / 902 (snaps) | 0.30 | P | P5-02 |
| KXFED | upper bound after meeting | ~6 wk | 27JAN 01-27 18:55 | 8 | 24 / 137 (snaps) | 0.04 | P* | P5-02, P5-06 |
| KXFEDCOMBO | decision x dissent-type cells | ~6 wk | 27JAN 01-27 18:59 | 8 | 4 / 24 (snaps); 12-13: 3-7c, 1,252-1,629 | 0.25 | P | none (P5-01 retired) |
| KXCPI / KXCPICORE | BLS CPI MoM, 1 dp | monthly | 26DEC 01-13 13:29/13:25 | 14 / 7 | 2 / 3 ; 3 / 2,127 (snaps) | 0.09 / 0.22 | P | P5-04, P5-06, P5-07, P5-08 |
| KXCPIYOY / KXCPICOREYOY | BLS CPI YoY, 1 dp | monthly | 26DEC 01-13 | 14 / 7 | 2 / 5,553 ; 2 / 3,138 (snaps) | 0.41 / 0.26 | P | P5-04, P5-07 |
| KXCPICOMBO | headline x core cells | monthly | 26DEC 01-13 13:29 | 1 | 6 / 367 (snaps); 12-13: 9c | 0.02 | P | P5-08 |
| KXECONSTATCPI(CORE) | exact 1-dp CPI value | monthly | 27FEB11 | 1 | 1 / 859 (snaps, 15 obs) | 0.55 | F | none (MACRO-007 shadow) |
| KXPAYROLLS / KXU3 | BLS NFP / U-3 | monthly | 26DEC 01-08 13:29 | 6 / 5 | 5 / 12 ; 8 / 29 (snaps) | 0.03 / 0.04 | P | P5-05 |
| KXGDP | BEA Q4 GDP advance | quarterly | 27JAN28 | 3 | 1 / 168 (snaps) | 0.04 | P | P5-05 |
| KXJOBLESSCLAIMS | DOL initial claims SA | **weekly (Thu)** | 26DEC17 12-17 13:29 | 5 | 5 / 220 (snaps) | 0.16 | P | P5-05 |
| KXCONTCLAIMS | DOL continuing claims SA (lagged 1 wk) | **weekly (Thu)** | 26DEC17 12-17 13:29 | live: T1680 63/69, vol24 0, lifetime 50 | — | — | ✗ | none |
| KXAAAGASW | AAA national regular, Monday | **weekly (Mon)** | 26DEC14 12-14 04:59 | 12-13 | 1 / 29,209 (snaps) | 0.81 | P | P5-03 |
| KXAAAGASD | AAA national regular, that day | **daily** | daily 04:59 (no D event in 12-13 frames) | 6-10 per event | 3 / 34,193 (snaps) | 1.00 | F | none (MACRO-008 shadow) |
| KXAAAGASM | AAA on Dec 31 | monthly | 26DEC31 12-31 04:59 | 8 | 1 / 2,927 (snaps) | 0.40 | P | P5-06 (window from 12-17) |
| KXAAAGASMINM | AAA "lower than $x at any time" Dec 1-31 | monthly | 26DEC31 12-31 04:59 | 3 in snaps; live >= 8 (2.95-3.40) | 12-13 only: 3.35 93-94/97-98, vol24 ~5.1k | n/a (5 frames) | F (partial) | listed in P5-06 PARAMS |
| KXDIESELW / KXDIESELD | "Diesel Price" on date (source not in record) | weekly Mon / daily | 26DEC14 12-14 04:59 / daily | 2 / 6-7 | 3 / 14,955 ; 3 / 23,155 (snaps) | 0.61 / 0.87 | F | none; mandate borderline (fuel) |
| KX30YMORTW | Freddie Mac PMMS 30y, first print | **weekly (Thu noon ET)** | 26DEC17 12-17 16:59 | 3 in snaps; live 1bp strikes | 6 / 2,014 (snaps) | 0.23 | F (partial) | none |
| KXUST10AD | Treasury 10Y par yield, that day | **daily** | 26DEC14 12-14 20:30 | live: T4.86 76/78, T4.88 52/61, T4.90 39/45 | vol24 342 / 578 / 319 (get_event_odds 08:12:36Z) | — | ✗ | none; mandate: "market-implied rates"? |
| KX10YRRATEEVENT / 2Y / 5Y | Pyth yield at 8:45 ET on release days | per release | 15DEC 12-15 13:44 | live: T4.90 4/75, T4.95 5/78 | vol24 0 (get_event_odds 08:12:36Z) | — | ✗ | none |
| KXUSPPI / KXUSPPIYOY | BLS PPI final demand | monthly | 26DEC15 12-15 13:29 | live: T0.2 17/25 | vol24 0, lifetime 117 (get_market 08:16:18Z) | — | ✗ | none |
| KXUSRETAIL | Census retail sales MoM | monthly | 26DEC16 12-16 13:29 | live: T0.2 34/42 | vol24 0, lifetime 667 (get_market 08:16:22Z) | — | ✗ | none |
| KXPCECORE / KXPCEHEAD | BEA PCE MoM, 1 dp | monthly | 26NOV 12-23 13:25 | live: core T0.2 29/35 | vol24 0, lifetime 2,413 (get_market 08:16:22Z) | — | ✗ | none |
| KXMBAAPPS, KXNHSALES | MBA weekly apps; new home sales | weekly Wed; monthly | 12-16; 12-23 | not read | not measured | — | ✗ | none |
| KXWTI / KXWTIW, KXNATGASD/W | WTI 14:30 ET; Henry Hub | daily / weekly | weekdays 19:30Z | 11-18 / 1-6 | WTI 1 / 2,056; natgas W 3 / 2,847 (snaps) | 0.79 / 0.59 | F | none; **outside mandate** (oil/natgas) |
| KXRATECUTCOUNT, KXBILLS, foreign CB decisions | annual cuts; T-bills; BoE/ECB/BoJ etc. | annual / one-off | various | 1-3 | no near-money obs / not measured | — | F | none; out or no cadence |

\*KXFED: priority series, but only 6-8 of its strikes are present in the 12-13 frames (§1.3).

## 3. Kalshi-internal fairs, series by series: is there edge?
- **Fed (KXFEDDECISION / KXFED / KXFEDCOMBO).**
  - Fair: same-meeting identity (MACRO-001) and the cross-meeting chain (MACRO-006).
  - No edge. P5 already measured it. Sleeve A: 0 qualifying violations in 877 baskets. Sleeve B's fair came from
    proxied strikes. The FOMC-eve combo maker's EV at fair was +$4.92 with a -1.45c/lot markout.
  - Next meeting is Jan 27, so a taker cannot act before 2027-01-13.
- **CPI family (KXCPI*, KXCPICOMBO, KXECONSTAT*).**
  - Fair: MoM/YoY identity, neighbour/shape ladder fairs, exact-bucket twins.
  - All measured, all negative or unscored:
    - g estimate (MACRO-005): failed release 1 of 3;
    - probit/linear/PCHIP shape fairs: lose to the strike's own mid on Brier;
    - bridge B: shadow log only;
    - MACRO-007: the exact book was closer on 5 of 8 buckets.
  - Cadence is monthly (next Jan 13). Flow concentrates in the last 1-3 days.
- **Jobs (KXPAYROLLS, KXU3, KXGDP).**
  - Fair: KXEMPLOYMENTCOMBO/KXU3EOY twins (MACRO-007 survey). Gaps were 0 to +1.14c on 5 lots.
  - Books are 5-8c wide with vol24 12-29. Monthly or quarterly cadence. No edge.
- **Claims (KXJOBLESSCLAIMS).**
  - No twin. The only Kalshi-internal input is last week's settled print.
  - The holiday-week (W+2) hypothesis has a pre-registered shadow log (12-16 13:30Z, 12-17 12:30Z).
  - Weekly cadence fits, but P5-05 already trades it and its 28 YES is the exposed side.
- **Continuing claims (KXCONTCLAIMS).**
  - Fair: in principle last week's value plus persistence.
  - Not measured, and invisible to the engine.
  - The book is 63/69 on 5x1 lots with lifetime volume 50, so a resting quote would have nobody to trade with.
- **Gas weekly/daily (KXAAAGASW / KXAAAGASD).**
  - Fair: the identical daily strike on shared Mondays (MACRO-008).
  - Killed as a maker (the gas shared-date maker). Twin-taker and P5-03 anchor checks are pending on
    `gas_shared_date_log.py --date 26DEC14`.
  - Markouts are negative: takers here are informed (they see station prices), and the bot sees only Kalshi.
- **Diesel (KXDIESELW / KXDIESELD).**
  - Fair: the same D/W shared-date structure as gas. Daily levels implied by the last pre-close ladders: 5.4125,
    5.3727, 5.3375, 5.2977 (Dec 9-12), and W-26DEC14 5.2477. That is a steady fall of about 4c a day.
  - It is the killed mechanism on another fuel. At most, add KXDIESELD/W rows to MACRO-008's shadow log at no cost.
    Not a candidate.
- **Gas month-end vs monthly low (KXAAAGASM vs KXAAAGASMINM). New.**
  - **Hard bound.** {Dec 31 value <= x} implies {some December value < x}, apart from an exact-tie case at 3 dp. So
    MINM-x YES >= P(Dec 31 <= x) = 1 - P(M-x YES), minus a tiny tie term.
  - **Model part.** The rest of MINM's price is the dip-then-rebound probability. A Brownian bridge prices it from:
    - X0, the W-26DEC14 implied level;
    - the M-ladder distribution;
    - a daily sigma estimated from the bot's own D-ladder history.
  - At 08:00-08:16Z, MINM sits **above** the bound by 15-18c (numbers in the table below).
  - **The gap is not an arbitrage, and it may be M that is wrong.**
    - Ladder-implied gas levels: 3.4625, 3.4625, 3.4525 (Dec 9-11), 3.4335 (Dec 12, from a 16:41Z ladder),
      3.4116 (Dec 14 W).
    - Extending about -1c a day gives roughly 3.24 at Dec 31. M's median is about 3.27. So either ladder could be the
      one that moves (the MACRO-007 lesson: the deep ladder moved toward the thin book).
  - Daily sigma is **not measured**: 4 daily changes, mostly trend.

| Strike | Bound from M | Bridge fair, sigma 0.5c/d | Bridge fair, sigma 1c/d | Bridge fair, sigma 2c/d | MINM bid/ask (mid) |
|---|---|---|---|---|---|
| 3.30 | 0.645 | 0.650 | 0.666 | 0.725 | 76/83 (0.795) |
| 3.35 | 0.780 (linear interp. between M strikes) | 0.789 | 0.816 | 0.879 | 94/98 (0.96) |

- **Settlement lag on MINM after a crossing.** Checked and dead. MINM-3.40 already sits 99 bid with no ask while the
  level (~3.41) is still above it, so a post-crossing lift pays at most 1c.
- **Treasury / mortgage (KXUST10AD, KX30YMORTW, KX10YRRATEEVENT).**
  - Fair: PMMS on Thursday is roughly last PMMS + beta x the 10Y change over the Thu-Wed window, both read from
    Kalshi ladders.
  - beta and the residual sd are **not measured**.
  - KXUST10AD is invisible to the engine. KX30YMORTW enters only 2-4 strikes through the filter.
  - KX10YRRATEEVENT books are empty (vol24 0, 70c spreads).
  - Mandate: PMMS is a weekly data release, so arguably in. 10Y "market-implied rates" is a PM/CIO call.
- **PPI, retail sales, PCE, new home sales.**
  - Fair: the PPI MoM/YoY identity (the MACRO-005 looseness applies). A core-PCE map from the settled CPI core bucket
    would be a nowcast from a 1-dp input.
  - vol24 0 on every strike read. Not visible to the engine. No.
- **Oil/natgas (KXWTI, KXWTIW, KXNATGAS*).** Liquid and daily, but outside the P5 mandate as written. KXWTI15M is an
  up/down binary, not a level feed, so it gives no internal spot. Not pursued.

## 4. Shortlist (at most 3). Read §0 first: none is ready to build.
**1. Gas monthly-low premium vs month-end ladder (KXAAAGASMINM vs KXAAAGASM). A shadow-log lead.**
- **Fair:**
  - floor = 1 - M(x) mid, interpolated in probit space between M strikes;
  - plus a Brownian-bridge premium with sigma_d = the robust sd of daily changes in the bot's own D-ladder-implied
    level history (detrended, at least 7 settled days);
  - X0 = the latest W/D implied level.
  - The quote would be a NO bid on MINM strikes 3.20-3.35, only when the MINM mid exceeds the fair by more than 5c.
- **Who is on the other side:** YES buyers of "gas goes below $x this month", a falling-price narrative. Volume is real
  on 3.35 (vol24 5,135) and thin on 3.30 (169).
- **Pre-declared kill (shadow log, no orders):**
  - Log every slow tick until 12-31 04:59Z: MINM mid, the floor, the bridge fair at 3 sigma values, and M mids.
  - Kill if any MINM-x settles NO while M-x settled NO (bound broken: rules mismatch).
  - Kill if at settlement the bridge fair's Brier over all MINM strikes is not below the MINM mid's Brier.
  - Kill if, in more than half of the slow ticks where gap >= 5c, the gap closed by M moving toward MINM rather than
    MINM moving toward the fair.
  - Repeat on the Jan MINM before any build.
- **Cheapest leak-free replay:** none possible for fills. MINM is in only the 5 frames of 12-13, all at the same gap
  (3.35 at 93-94/97-98). The M-ladder side can be replayed over all 130 frames, but there is no MINM to compare it with.
  The test must be forward. Engineering would also need to add KXAAAGASMINM to `series_by_pod.P5`, or the 3.30 strike
  stays invisible.
- **Honest weakness:** one month is one path, and all strikes are one subject. 30+ settled trades would take many
  months. The "edge" is a model of reversal risk that the market prices 7-15c higher.

**2. Weekly PMMS mortgage ladder (KX30YMORTW) with a 10Y fair from KXUST10AD. Research only, needs a universe request.**
- **Fair:** last PMMS (settled KX30YMORTW) + beta x Δ(10Y over Thu-Wed), with Δ10Y from settled and live KXUST10AD
  ladders. beta and the residual sd are to be fitted offline on public weekly history. Not measured here.
- **Other side:** a 1bp-strike retail ladder; near money 6c spread, vol24 ~2,000.
- **Kill:** before any build, residual sd of PMMS minus the fair must be under 3bp on 2 years of history. Then, on a
  4-week forward shadow log, the fair's Brier must beat the 24h-before-close mid.
- **Replay:** impossible on snapshots (KXUST10AD in 0 frames). Weekly cadence fits the 5-day rule only if the bot is
  quoting on a real fair.

**3. Nothing else qualifies.** The idle-rule problem is better addressed with the bots P5 already has on weekly series:
- P5-03's identical-D-strike anchor mutant, already pre-registered;
- the P5-05 claims W+2 rule, after the 12-17 score.
I found no third new series worth a seat.

## 5. Re-checkable row
- **Call 1:** `get_market(market_ticker="KXAAAGASMINM-26DEC31-3.30")`, fetched_at **2026-12-13T08:15:41.924Z**.
  - YES bid 0.76 (size 102.00), YES ask 0.83 (size 45.00), last 0.78.
  - vol24 168.80, volume 5,433.55, OI 1,935.89. Close 2026-12-31T04:59Z.
  - Rule: "lower than $3.30 at any time from December 1, 2026 through December 31, 2026".
- **Pair, call 2:** `get_market(market_ticker="KXAAAGASM-26DEC31-3.30")`, fetched_at **2026-12-13T08:15:04.877Z**.
  - YES 0.34 (2,038.00) / 0.37 (3,085.10), vol24 4,667.24.
  - Rule: "strictly greater than $3.30 on Dec 31, 2026".
- **Arithmetic:** floor for MINM-3.30 YES = 1 - 0.355 = 0.645. MINM mid 0.795, so MINM is 15c above the hard bound.

**Correction (PM, 2026-12-13 18:3xZ):** the §1.3 "open discrepancy" is resolved in `2026-12-13-archive-vs-live-universe.md`.
The live engine view keeps every KXFED strike (priority series). The **archive** frames keep only markets with vol24 > 0
or held/resting/watched (`engine/runner.py` slow-tick record), so quiet strikes vanish from frames, not from bots.
