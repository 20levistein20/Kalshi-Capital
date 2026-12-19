# Gas wholesale pass-through: does a "rockets and feathers" fair price the AAA ladders better than Kalshi? (2026-12-15)

*P5 researcher (Opus), for the P5 PM. Paper only. Read-only on `data/`. The Kalshi reads used only the public tools
(get_event_odds, get_market, search_markets), 2026-12-15 02:39:33Z-02:39:48Z. Web data came through WebSearch/WebFetch; the
shell's proxy refused every data host (§1). Script: `pods/P5/research/gas_passthrough.py` (stdlib; run from the repo root).
Its output is summarised below and is reproducible. Raw data, each row with its source URL:
`pods/P5/research/data_gas_wholesale/`. "n = 0" or "not obtained" means exactly that.*

## 0. Verdict: NOT MEASURABLE against the market. No edge claimed. Shadow-only forward test (§7).
- **The pass-through signal exists in-sample, from one episode.**
  - Pre-declared model PT: (AAA change per day) = a + b·(AAA − 5-day NY Harbor conventional spot). Over all 19 grid pairs
    (Sep 1 – Dec 13, 103 days) it fits b = **−5.87c/day per $ of margin (SE 1.26)** and a = +5.86c/day (SE 1.42).
    The implied equilibrium margin is $1.00/gal, with a gap half-life of about 12 days.
  - The sign is the rockets-and-feathers sign: a wide margin goes with retail falling.
  - It is identified almost entirely by one regime contrast. September had margins of 0.78-1.06 with retail flat or rising;
    Oct 15 – Dec had margins of 1.12-1.36 with retail falling 0.5-2.9c/day. That is one episode.
- **Against the random walk it wins. Against a simple trend it does not.** Walk-forward, Monday → next Monday (the
  KXAAAGASW target), n = 9:
  - PT RMSE **8.32c** against random walk **12.25c** (PT closer in 6/9).
  - The 14-day trend benchmark scores **6.91c** (PT closer than trend in only 4/9).
  - Adding wholesale momentum (PT-DL) gives 8.07c.
  - So the wholesale margin adds nothing measurable over "the recent decline continues".
- **Against the Kalshi ladder there is too little data.** The engine archive holds gas ladders only for Dec 9-15. The
  settled targets scoreable against the ladder's 50% level are W-26DEC14 (2 frames) and D-26DEC10/11/14 (one frame each),
  so n = 5 frames and 4 targets, not independent. PT RMSE 1.01c against market 1.48c, PT closer in 3/5. That is noise-level.
- **Live: the sign of the disagreement depends on how stale the wholesale input is.**
  - Headline PT uses only DGASNYH values released before the origin, which run to Dec 8. It misses the Dec 11
    −12.22c RBOB crash. It sits **+4.0c above** the W-26DEC21 ladder (3.365 vs 3.325) and **+3.9c above** M-26DEC31
    (3.291 vs 3.252).
  - Bridging Dec 9-11 with the sourced NYMEX RBOB moves (an assumption, §4) puts PT at W **3.329-3.354** and M
    **3.203-3.263**, which brackets the market (3.325 / 3.252).
  - So **the market already prices roughly what a wholesale pass-through model with up-to-date wholesale data would say.**
    The headline "edge" is the stale-input trap.
- **The Dec 11 M reprice the Dec 13 note could not explain is wholesale news.**
  - The M-26DEC31 ladder moved 67/68 → 34/35 on 3.30 between 13:07Z and 16:41Z on Dec 11 (Dec 13 note §3).
  - S&P Global reported the same day: NYMEX RBOB front-month settled $2.3563, **down 12.22c**, lowest since Feb 27, after a
    geopolitical selloff (§1).
  - The market absorbs wholesale moves within hours. A fair built on the weekly EIA/FRED release cannot be faster than that.
- **Most of the strike-level "edge" comes from dispersion, not location.**
  - PT's probability sd (the 8.32c weekly walk-forward RMSE, which comes from Oct-Nov weeks with 12-20c moves) is 2.7×
    the market's implied 7-day sd of **3.10c** (probit 3.30/3.34).
  - The flat PT distribution therefore "finds" +23 to +37c in every W wing (§5). That is the P4-09 pattern: the model
    disagrees with the whole ladder.
  - With the market's sd and the bridged mean, PT's W-3.36 P(YES) is 0.16-0.42 against a 0.145 mid.

## 1. Data provenance (what worked, what was blocked)
| What | URL | Result |
|---|---|---|
| NYH conventional regular spot, daily (EIA via FRED DGASNYH), full table | https://fred.stlouisfed.org/data/DGASNYH (WebFetch at offsets 186000 and 193000) | **Worked.** Jun 1 – Dec 8 2026, 133 values (stored copy retrieved 2026-12-10 12:59 UTC; "last updated 2026-12-09 12:17 PM CST"; next release Dec 16). The two reads agree 33/33 on Sep 25 – Nov 10. Dec 2-8 matches the series page. Values came through WebFetch's summariser, not a raw CSV |
| DGASNYH series page | https://fred.stlouisfed.org/series/DGASNYH | Worked: last 5 obs (Dec 2-8: 2.374, 2.310, 2.258, 2.231, 2.289) |
| EIA weekly U.S. regular retail (GASREGW) | https://fred.stlouisfed.org/series/GASREGW/ and https://www.eia.gov/petroleum/gasdiesel/ | Worked, but only the last 5 weeks: Nov 9 3.995, Nov 16 3.805, Nov 23 3.642, Nov 30 3.505, Dec 7 3.464. Not used in the model (a different survey). Within 1.5c of the Kalshi/AAA Monday values on all 5 dates |
| GASREGW / WGASNYH full tables | https://fred.stlouisfed.org/data/GASREGW, https://fred.stlouisfed.org/data/WGASNYH | **Blocked** (WebFetch "permission request not answered"; URLs built by me, not surfaced by search) |
| AAA homepage / news index / Oct archive | https://gasprices.aaa.com/news, https://gasprices.aaa.com/2026/10/, https://gasprices.aaa.com/?p=5236 | **Blocked** (permission not answered) / site client_error / client_error |
| AAA weekly posts | https://gasprices.aaa.com/national-average-dips-following-record-setting-september/ (Oct 1: today 4.4137, week ago 4.4825, month ago 4.0954; header "$3.4171, Price as of 12/14/26") · https://gasprices.aaa.com/national-average-falls-6-cents-but-crude-oil-nears-100-barrel/ (Oct 22: 4.2701, week ago 4.3344, month ago 4.4750) · https://gasprices.aaa.com/news/page/3?lv=true (Sep 17 4.43, Sep 24 4.48, Oct 1 4.41, Oct 8 4.36, Dec 10 3.46) · https://gasprices.aaa.com/news/page/2?draft=live (Oct 15 4.33, Oct 22 4.27, Oct 29 4.22, Nov 5 4.10, Dec 10 3.46; first try rate-limited, second worked) | **Worked** |
| AAA post (wrong year, unused) | https://gasprices.aaa.com/gas-prices-continue-to-fall-2/ | Worked but dated Oct 9 **2025**. Not used |
| EIA Today in Energy daily prices (RBOB spot NYH/Gulf/LA, "Retail (AAA)") | https://www.eia.gov/TODAYinEnergy/prices.php (12/11 close: NYH 2.37 −5.0%, Gulf 2.22, LA 2.67, AAA 3.43); …?date=20261106 (11/05: NYH 2.89, AAA 4.07); …?date=20261110 (11/09: NYH 2.76, AAA 3.98); …?date=20261127 (11/25: NYH 2.44, AAA 3.56) | **Worked** for URLs surfaced by search; other dates were never surfaced. RBOB-spot is a different product from DGASNYH (22-33c higher on the 3 shared dates), so it is not mixed in. Its "AAA" label is 1 day behind AAA's own "as of" date in both checkable cases (12/11 label 3.43 = Kalshi Dec 12 (3.430, 3.435]; 11/05 label 4.07 vs AAA's Nov 5 post 4.10). Not used in the model |
| NYMEX RBOB Dec 11 | https://www.spglobal.com/energy/en/news-research/latest-news/refined-products/121126-us-gasoline-tumbles-to-lowest-price-since-march-on-geopolitical-selloff | **Worked.** Published 2026-12-11 21:26:46 UTC. Front-month settle 2.3563 (−12.22c); NYH RBOB/CBOB barges 2.3528; Gulf A-grade CBOB 2.2238 (−12.72c); cause: House War Powers Resolution (Iran) selloff |
| RBOB futures rounded levels | https://tradingeconomics.com/commodity/gasoline/news/608355 | Worked. Dec 9 "around $2.45 … near their lowest level in a week"; Dec 11 2.37; a later item (dated Dec 15 by the page, placement ambiguous) "held below $2.35 … lowest since late February" |
| NYSERDA weekly fuel report PDF | https://www.nyserda.ny.gov/-/media/Project/Nyserda/Files/EDPPP/Energy-Prices/Weekly-Report/WeeklyEnergyandFuelsReport_20260925.pdf | client_error, n = 0 |
| Shell (curl) to eia.gov, fred.stlouisfed.org, gasprices.aaa.com, cmegroup.com | — | **All 403** at the proxy (CONNECT rejected) |
| Daily RBOB futures settles Sep-Dec (CME, Barchart, Yahoo) | not attempted beyond search results | **n = 0.** No settle series was obtained. Only the three dated levels above |
| Kalshi settled brackets Oct 12 – Dec 14 | `pods/P5/research/2026-12-13-gas-trend-persistence.md` table 1 (get_market reads 2026-12-13); Dec 14 from that note's R1 row | Reused, not re-read |

Retail series used (26 points, `retail_aaa_points.csv`):
- AAA posts: 6 exact 4-decimal values and 4 rounded to the cent.
- The AAA Dec 14 header.
- Settled Kalshi brackets: W Mondays Oct 12 – Dec 7, and D Dec 8-13, as bracket midpoints (±1c W, ±0.25c D).
- Spot checks: AAA's Dec 10 post ($3.46) matches D-26DEC10 (3.460, 3.465]. AAA's header 3.4171 matches D/W-26DEC14
  (3.415, 3.420].

## 2. Model (declared in the script header before any fit; unchanged)
- **Wholesale availability (no look-ahead).** EIA/FRED publish DGASNYH weekly on Wednesday; the Dec 9 release held data
  through Tue Dec 8. Rule: a value dated d is released on the first Wednesday ≥ d+1 day. An origin dated t may use it only
  if that release date is < t ("strict"). This is the headline.
- **Lag1 variant.** Uses any value dated < t. It is used only as a sensitivity, and live it needs the bridge in §4.
- **Margin.** W̄_t = mean of the last 5 available values; m_t = R_t − W̄_t.
- **Grid.** All retail points, thinned greedily to spacing ≥ 3 days (20 points, 19 pairs, h = 3-16 days).
- **PT:** (R_next − R_t)/h = a + b·m_t, WLS with weight h. **PT-DL** adds c·(W̄_t − W̄_{t−7}).
- **Forecast:** R_T = R_t + (T − t)(a + b·m_t). The rate is held constant over the horizon; the margin is not evolved.
- **Walk-forward.** Fit only on pairs ending ≤ t (≥ 4 pairs).
- **Benchmarks.**
  - RW.
  - Trend: R_t + 7·(R_t − R_{t−14})/14.
  - The ladder's 50% crossing: linear interpolation of mids, spread ≤ 6c.
- **Probabilities.** σ_h = PT weekly walk-forward RMSE × √(h/7); P(YES at x) = 1 − Φ((x − mean)/σ_h).

## 3. Results
**Margin path (strict; script §1).**
- Sep 1: +0.78. Sep 17-22: +1.01/+1.06. Oct 1-12: +0.90 to +0.93.
- **Oct 15: +1.30** (wholesale fell 3.40 → 3.06 on Oct 6-7, entering the data with the Oct 14 release). Oct 15 – Nov 5:
  +1.25 to +1.36.
- Nov 9 – Dec 7: +1.18 to +1.31. Dec 10-14: +1.12 to +1.17.
- Retail fell 4.48 (Sep 24) → 3.42 (Dec 14). NYH conventional fell ~3.6 → 2.23-2.29.

**Full-sample fit (script §2, in-sample).**
- PT: n = 19 pairs, a = +5.863c/d (SE 1.415), b = −5.872c/d per $ (SE 1.256), residual sd 1.06c/d.
- PT-DL: b = −5.413 (SE 1.574), c = +0.962 (SE 1.906). The momentum term is not distinguishable from 0.

**Walk-forward weekly (script §3; errors forecast − realised, cents).**

| origin → target | realised | PT err | PT-DL err | RW err | trend err |
|---|---|---|---|---|---|
| Oct 12 → 19 | 4.2900 | +9.17 | +0.11 | +6.00 | +1.95 |
| Oct 19 → 26 | 4.2900 | −11.50 | −13.42 | 0.00 | −4.45 |
| Oct 26 → Nov 2 | 4.1700 | +3.79 | +4.37 | +12.00 | +9.00 |
| Nov 2 → 9 | 4.0100 | +9.09 | +9.47 | +16.00 | +10.00 |
| Nov 9 → 16 | 3.8100 | +14.46 | +14.44 | +20.00 | +6.00 |
| Nov 16 → 23 | 3.6300 | +5.33 | +4.66 | +18.00 | 0.00 |
| Nov 23 → 30 | 3.5100 | +1.19 | +1.25 | +12.00 | −7.00 |
| Nov 30 → Dec 7 | 3.4775 | −7.65 | −7.63 | +3.25 | −11.75 |
| Dec 7 → 14 | 3.4171 | −3.41 | −2.78 | +6.04 | −1.58 |
| **RMSE (n = 9)** | | **8.32** | **8.07** | **12.25** | **6.91** |

- PT bias: +2.28c. PT closer than RW in 6/9, closer than trend in 4/9.
- With 9 weekly errors from one declining episode, the PT-vs-trend difference (8.3 vs 6.9c) is not significant either way.

**Against the ladder (script §4; last archive frame of each UTC day).**

| frame | origin (R) | PT fair → ladder 50% (realised) |
|---|---|---|
| 12-09 23:31Z | Dec 9 (3.4625) | W-26DEC14 3.3994 vs **3.4477** (3.4171): PT err −1.77, mkt +3.06 · D-26DEC10 3.4499 vs 3.4628 (3.4625): −1.26 / +0.03 · M-26DEC31 3.1850 vs 3.4016 |
| 12-10 23:56Z | Dec 10 (3.4625) | W-26DEC14 3.4226 vs 3.4299: +0.55 / +1.28 · D-26DEC11 3.4525 vs 3.4518 (3.4525): 0.00 / −0.07 · M 3.2531 vs 3.3583 |
| 12-11 16:41Z | Dec 11 (3.4525) | M 3.2648 vs **3.2603** (after the RBOB crash) |
| 12-13 23:36Z | Dec 13 (3.4225) | D-26DEC14 3.4148 vs 3.4175 (3.4171): −0.23 / +0.04 · M 3.2833 vs 3.2611 |
| 12-14 23:51Z | Dec 14 (3.4171) | W-26DEC21 3.3652 vs 3.3262 · M 3.2911 vs 3.2539 |

- On Dec 9-10, PT's M fair was 10-22c **below** the ladder, and the ladder then moved to about PT's level on Dec 11. That is
  one path and is not scored. Fair B in the Dec 13 note showed the same pattern, so a trend model would have said it too.
- Since Dec 11 the sign has flipped: PT is 2-4c **above** the ladder, because PT's wholesale input is still Dec 8 and the
  market has seen Dec 11.

## 4. Live comparison (read 2026-12-15 02:39:33-48Z UTC; quotes in `kalshi_live_20261215T0239Z.csv`)
**Origin.** Dec 14 AAA 3.4171.

**Headline PT (strict).** W̄ = 2.2924 (Dec 2-8), margin +1.1247, rate −0.741c/d.

**Bridged lag1 (ASSUMPTION).**
- Bridge: DGASNYH(d) ≈ DGASNYH(Dec 8) + [F(d) − F(Dec 8)], with F(Dec 9) ≈ 2.45 (TE, rounded), F(Dec 10) = 2.4785
  (S&P settle + 12.22c), and F(Dec 11) = 2.3563 (S&P).
- F(Dec 8) was not found. It is gridded over 2.45/2.50/2.55, giving W̄ 2.264/2.234/2.204 and rates −0.91/−1.08/−1.26c/d.

**σ.** 8.32c × √(h/7), from PT's own walk-forward RMSE. It is too wide for the current regime: the market's implied 7-day
sd is 3.10c, and the Dec 13 note measured a daily-change sd of 0.95c.

| ladder | ladder 50% | PT strict mean | PT bridged mean (F8 2.45 / 2.50 / 2.55) |
|---|---|---|---|
| KXAAAGASD-26DEC15 (h 1) | **3.3975** (3.3950 98/99 × 2503/10835; 3.4000 1/2 × 15765/10705) | 3.4097 | 3.4080 / 3.4063 / 3.4045 |
| KXAAAGASW-26DEC21 (h 7) | **3.3248** (3.30 79/80, 3.34 31/33) | 3.3652 (+4.0c) | 3.3537 / 3.3413 / 3.3290 |
| KXAAAGASM-26DEC31 (h 17) | **3.2519** (3.20 77/78, 3.30 24/25) | 3.2911 (+3.9c) | 3.2631 / 3.2331 / 3.2032 |

**D-26DEC15.** The book is 98/99 against 1/2 at 2.3 h before close. The Dec 15 print (≈ 3.3975, −2c on the day) is
effectively known to the market. PT has no 1-day information, and its √-scaled 3.1c sd is not a 1-day sd, so no strike
probabilities are given.

**Strike probabilities (headline PT, σ as stated; the "PT at market sd" column is a diagnostic, not pre-declared).**

| strike | YES bid/ask (size) | mid | PT P(YES) σ = 8.32c / 12.96c | PT mean at market sd (3.10c / 6.92c) | bridged F8 = 2.50 at market sd | PT net, buy YES @ask |
|---|---|---|---|---|---|---|
| W-26DEC21 3.30 | 0.79/0.80 (1043/3027) | 0.795 | 0.784 | 0.982 | 0.909 | −2.8c |
| W-26DEC21 3.34 | 0.31/0.33 (2009/1015) | 0.320 | 0.619 | 0.792 | 0.517 | +27.4c |
| W-26DEC21 3.36 | 0.14/0.15 (2000/1063) | 0.145 | 0.525 | 0.567 | 0.273 | +36.6c |
| M-26DEC31 3.20 | 0.77/0.78 (1898/4414) | 0.775 | 0.759 | 0.906 | 0.684 | −3.3c |
| M-26DEC31 3.30 | 0.24/0.25 (2224/2000) | 0.245 | 0.473 | 0.449 | 0.167 | +20.9c |
| M-26DEC31 3.40 | 0.05/0.06 (5647/1559) | 0.055 | 0.200 | 0.058 | 0.008 | +13.6c |

- Taker fees are included in the last column: ceil(0.07·100·p·(1−p)) cents on 100 contracts, which is 1-2c here.
- **Read:** the +20-37c "edges" need the stale wholesale input *and* the wide σ together. Swap in the bridged wholesale and
  the market's dispersion and they shrink to a few cents, or change sign.
- **Not a trade.**

## 5. Why this is not an edge
1. **Speed.** The input that matters, wholesale gasoline, trades all day on NYMEX. The Kalshi ladders moved within hours of
   the Dec 11 crash. The only complete free wholesale series we can reach (DGASNYH) arrives weekly, a week late, and it
   reached us only through WebFetch. The shell cannot reach any of these hosts.
2. **Identification.** b is identified by one regime change (September vs Oct-Dec). The walk-forward does not beat a plain
   trend. Nothing here shows the margin predicts the *market's* errors.
3. **Dispersion.** PT's σ comes from a fast-falling regime. The market's 3.1c weekly sd matches the recent realised
   behaviour (weekly changes −3.25c and −6c in the last two weeks; daily sd 0.95c in the Dec 13 note). PT's wings are wrong
   by construction (P4-09).
4. **Where it does agree.** PT with up-to-date wholesale lands on the market. That supports pass-through as the market's
   own model, and so as a *consistency check* rather than a source of edge.

## 6. Caveats
- **Transcription.** DGASNYH values came through WebFetch's summarising model, not a raw download. Two independent reads
  agreed 33/33 and five values matched the series page, but a transcription error elsewhere cannot be excluded.
- **Product and seasonality.** NYH *conventional* regular is a coastal benchmark. The national retail average also follows
  Gulf/Chicago/LA wholesale and RFG. Seasonal RVP grade switches (note the −35c jump on Sep 1) shift the margin level.
- **Retail measurement.**
  - Retail points mix exact AAA values (±0), cent-rounded posts (±0.5c) and Kalshi bracket midpoints (±1c W, ±0.25c D).
    Over 3-4 day pairs this is ±0.3c/d of noise on rates of 0.5-3c/d.
  - AAA's "one month ago" is assumed to be the same calendar date (Sep 1, Sep 22).
- **Futures data.** No daily RBOB futures series was obtained. The bridge rests on one exact settle (Dec 11), one derived
  one (Dec 10), and one rounded "around" level (Dec 9).
- **Lag rule.** The strict release rule is inferred from one observation: the Dec 9 release ended Dec 8.
- **Too short for hard conclusions.** The walk-forward is 9 weeks long and the archive comparison spans 5 days.

## 7. Pre-registered forward kill test (shadow rows only; no orders)
**Frozen.** a = +5.863c/d, b = −5.872c/d per $; σ_h = 8.32c·√(h/7); strict wholesale rule; W̄ = mean of the last 5
released DGASNYH values (the FRED series page lists exactly the last 5); origin R = latest settled KXAAAGASD value.

**Rows** (PM records with public get_market / get_event_odds and https://fred.stlouisfed.org/series/DGASNYH). Each row
records fetched_at, W̄ and its last date, the PT mean for each open target, the ladder 50% level, and bid/ask/size for
strikes with mid 5-95c. The bridged variant is recorded only if a dated RBOB settle is found, and is never scored for kill.
- **R0:** this note, 2026-12-15 02:39Z. W-26DEC21: PT 3.3652 / ladder 3.3248. M-26DEC31: PT 3.2911 / ladder 3.2519.
- **R1:** Wed Dec 16, after the FRED update (adds Dec 9-15). M and W-26DEC21.
- **R2:** Thu Dec 17, ~16:00Z. M and W-26DEC21.
- **R3:** Mon Dec 21, after 15:00Z. M and W-26DEC28.
- **R4:** Wed Dec 23, after the FRED update. M and W-26DEC28.

**Scoring targets.** W-26DEC21 (Dec 21), W-26DEC28 (Dec 28) and M-26DEC31 (Dec 31), using the Kalshi `result` brackets.

**Kill PT as a ladder fair if ANY of:**
- **K1 (both R0 Brier tests lose).** The R0 PT probabilities lose to the R0 mids on Brier in BOTH of:
  - W-26DEC21, strikes 3.28/3.30/3.34/3.36/3.38/3.40. PT wins only if the realised Dec 21 AAA is **> 3.36**; it loses if
    ≤ 3.36.
  - M-26DEC31, strikes 3.20/3.30/3.40. PT wins only if the realised Dec 31 is **> 3.30**; it loses if ≤ 3.30.
  - Both thresholds are from script §6.
- **K2 (point errors).** |PT mean − realised| > |ladder 50% − realised| in ≥ 4 of the 6 W-row comparisons (R0-R2 on Dec 21,
  R3-R4 on Dec 28, plus R0 on M).
  - For R0 alone, the point midpoints are **3.3450** (W-26DEC21) and **3.2715** (M-26DEC31). A realised value at or below
    the midpoint means the market was closer.
- **K3 (calibration).** A realised value falls outside R0's PT mean ± 2σ: W-26DEC21 **[3.1989, 3.5315]**, M-26DEC31
  **[3.0319, 3.5503]**.

**Power.**
- At the market's own prices, P(W > 3.36) ≈ 0.145 and P(M > 3.30) ≈ 0.245, so the market expects K1 to fire.
- Under PT's own distribution, the chance of surviving K1 is roughly 0.5 or more.
- n = 2 targets is weak either way.

**Survival is not edge.** Surviving all of K1-K3 earns only a January re-run with the same frozen a, b and a faster
wholesale input (a daily RBOB settle source, which needs compliance sign-off). It does not earn a bot.

## 8. Script output (abridged; full output from `python3 pods/P5/research/gas_passthrough.py`)
```
## 2. Full-sample fits
   PT: n pairs 19, total days 103; a = +5.863c/d (SE 1.415), b(margin) = -5.872c/d per $ (SE 1.256); resid sd 1.062c/d
      implied equilibrium margin a/-b = 0.998 $/gal; half-life of a margin gap = 11.8 days
   PT-DL: a = +5.402 (SE 1.711), b = -5.413 (SE 1.574), c(dWbar7) = +0.962 (SE 1.906)
## 3. Walk-forward: RMSE (n 9): PT 8.32c, RW 12.25c; PT closer than RW in 6/9
   PT-DL 8.07c; TR 6.91c vs PT 8.32c; PT closer than TR in 4/9; PT bias +2.28c
## 4. scored rows (settled targets): n 5; RMSE fair 1.01c vs market 1.48c; fair closer in 3/5 (not independent)
## 5. strict: W-26DEC21 PT 3.3652 sd 8.32c | ladder 3.3248; M-26DEC31 PT 3.2911 sd 12.96c | ladder 3.2519
   market probit W (3.30/3.34) mean 3.3255 sd 3.10c; M (3.20/3.30) mean 3.2523 sd 6.92c
   bridged F8 2.45/2.50/2.55: W 3.3537/3.3413/3.3290; M 3.2631/3.2331/3.2032
## 6. W-26DEC21: PT beats mids on Brier iff realised > 3.36; M-26DEC31: iff realised > 3.30
```
