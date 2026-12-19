# Kalshi commodity universe — 2026-12-19 (paper fund research, read-only)

Data pulled 2026-12-19 ~22:50-23:00Z (Saturday). Perp energy books were **closed** (`schedule.is_open=false`, last reference tick Fri 2026-12-18 21:59:59Z, next open Sun 2026-12-20 23:00Z), so energy-perp bid/ask below are stale/wide weekend quotes. Event-contract 24h volumes are weekend-light for futures-settled series. Nothing here placed orders; only public read tools were used.

**How numbers were computed** (all from `get_event_odds`, limit=50, page 1 of up to 3): vol24 = sum of `volume_24h_fp` over returned markets; OI = sum `open_interest_fp`; spread = median (yes_ask - yes_bid) in cents over markets with yes_bid>=0.10 and yes_ask<=0.90 ("near money"); `nm` = number of such two-sided near-money markets; `depth` columns not used for events (see notes). Counts of contracts are in contracts, not dollars. Series where `more_available` was true (KXWTI first call, KXNATGASD) are lower bounds; KXWTI row uses the complete 30-outcome pull.

## Event-contract series with opened events (sorted by 24h volume; * = top-15 liquid)

| # | Series (event opened) | Underlying | Structure | Cadence | Settlement source | Strike spacing | mkts | vol24 | OI | near-money two-sided mkts | med spread (c) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1* | KXAAAGASW (KXAAAGASW-26DEC21) | AAA US national average regular gasoline on Dec 21 | "above X" ladder | weekly (Monday event seen) | AAA gasprices.aaa.com | $0.02 | 24 | 167,244 | 431,550 | 1 | 3 |
| 2* | KXAAAGASD (KXAAAGASD-26DEC20) | AAA US national average regular gasoline, $/gal, on next day (Dec 20) | "strictly greater than X" ladder, 4-decimal strikes | daily (one event per day; close ~04:59Z the night before) | AAA gasprices.aaa.com national average regular | $0.005 | 17 | 131,288 | 89,834 | 0 | n/a |
| 3* | KXDIESELW (KXDIESELW-26DEC21) | AAA national average diesel Dec 21 | "above X" ladder | weekly | AAA | $0.02 | 31 | 39,635 | 165,180 | 1 | 3 |
| 4* | KXDIESELD (KXDIESELD-26DEC20) | AAA US national average diesel, $/gal, Dec 20 | "above X" ladder | daily | AAA gasprices.aaa.com (settlement source AAA) | $0.005 | 21 | 33,849 | 26,816 | 0 | n/a |
| 5* | KXAAAGASM (KXAAAGASM-26DEC31) | AAA US national average regular on Dec 31 | "above X" ladder | monthly | AAA | $0.10-0.20 (2.50..4.00) | 14 | 28,907 | 319,523 | 2 | 1 |
| 6* | KXGOLDD (KXGOLDD-26DEC2117) | Gold 1-min close 5pm ET, USD/troy oz | "above X" ladder (40 outcomes) | daily | Pyth Gold Metal.Index.1OZGOLD/USD (feed 3712) | $10 | 40 | 15,634 | 5,901 | 12 | 3 |
| 7* | KXDIESELMON (KXDIESELMON-26DEC31) | AAA national average diesel Dec 31 | "above X" ladder | monthly | AAA | $0.10 | 21 | 9,570 | 227,589 | 2 | 3 |
| 8* | KXWTIMAX (KXWTIMAX-26DEC31) | Max of WTI ICE front-month settles from issuance to Dec 31 2026 | path-dependent max-in-period, "reach X" thresholds (115-200) | yearly (resolves Dec 31 2026) | ICE front-month settle prices | $5 (115..200) | 10 | 6,184 | 3,875,466 | 0 | n/a |
| 9* | KXAAAGASMINM (KXAAAGASMINM-26DEC31) | AAA US national average regular, min within December | path-dependent min, "lower than X at any time" | monthly | AAA | $0.05 (2.80..3.30) | 11 | 4,806 | 60,373 | 2 | 8 |
| 10* | KXAAAGASMAXM (KXAAAGASMAXM-26DEC31) | AAA US national average regular, max within December | path-dependent max, "greater than X at any time" | monthly | AAA daily posted national average | $0.05 (3.55..4.10) | 12 | 4,774 | 28,542 | 0 | n/a |
| 11* | KXGOLDW (KXGOLDW-26DEC2413) | Gold 1-min close 1:45pm ET Thursday | "above X" ladder | weekly | Pyth Gold feed 3712 | $20 | 40 | 3,973 | 1,145 | 11 | 2 |
| 12* | KXWTI (KXWTI-26DEC2118) | WTI crude, ICE front-month (Feb-2027 contract, rolls 2 business days before last trade) daily settlement, USD/bbl | threshold "above X" ladder | daily (event dates seen: Dec 21 Mon; settle 23:30Z = 6:30pm ET) | ICE WTI futures daily settle (rules_primary: "daily settlement price for WTI crude oil(February 2027 contract)"), rounded 2dp | $0.50 | 30 | 3,719 | 4,276 | 7 | 4 |
| 13* | KXAAAGASMIN (KXAAAGASMIN-26DEC31) | AAA US national average regular, min from issuance (Mar 23 2026) to Dec 31 2026 | path-dependent min (2.00..3.20) | yearly | AAA | $0.20 | 7 | 2,988 | 37,332 | 0 | n/a |
| 14* | KXWTIHIT (KXWTIHIT-30DEC272359-73V81) | WTI first-passage race: hits $73 before $81 (event KXWTIHIT-30DEC272359-73V81) | first-passage head-to-head (2 barriers), single YES market per event | one-off (to Dec 30 2027) | Pyth WTI feed, candles within CME CL trading hours | n/a | 1 | 2,760 | 2,601 | 0 | n/a |
| 15* | KXBRENTMON (KXBRENTMON-26DEC3117) | Brent 1-min close at 5:00pm ET on Dec 31 | "above X" ladder | monthly (month-end) | Pyth Brent feed 3446 | $2 | 20 | 2,661 | 32,361 | 6 | 2 |
| 16 | KXAAAGASMAX (KXAAAGASMAX-26DEC31) | AAA US national average regular, max from issuance to Dec 31 2026 | path-dependent max (4.60..7.00) | yearly | AAA | $0.20 | 13 | 2,156 | 929,030 | 0 | n/a |
| 17 | KXBRENTD (KXBRENTD-26DEC2117) | Brent crude 1-minute candle close at 5:00pm ET, USD/bbl | threshold "above X" ladder | daily (Mon Dec 21 seen; 22:00Z) | Pyth Brent feed Commodities.Index.BRENT/USD (feed 3446) | $0.50 | 20 | 1,245 | 2,558 | 8 | 4 |
| 18 | KXNGASMAX (KXNGASMAX-26DEC31) | Henry Hub natural gas SPOT, max daily value to Dec 31 2026 | path-dependent max, "above X" (4.00..7.00) | yearly | EIA Henry Hub spot price (settlement source: Energy Information Administration) | $0.50 | 7 | 1,124 | 25,566 | 1 | 2 |
| 19 | KXBRENTW (KXBRENTW-26DEC2417) | Brent 1-min close at 5:00pm ET Thursday | "above X" ladder | weekly (Thursday) | Pyth Brent feed 3446 | $2 | 20 | 1,013 | 905 | 4 | 4 |
| 20 | KXWTIDIRY (KXWTIDIRY-26DEC31H1430) | WTI crude settlement at year end, Dec 31 2026 02:30pm ET | threshold "above X" ladder | one-off year-end (Dec 31) | ICE settlement price of WTI (Feb-2027 contract) at 02:30 PM EST on Dec 31 | $5 | 11 | 638 | 99,383 | 2 | 5 |
| 21 | KXNATGASMON (KXNATGASMON-26DEC3117) | Natural gas 1-min close 5pm ET Dec 31 | "above X" ladder | monthly | Pyth NATGAS feed 3265 | $0.10 | 40 | 496 | 28,663 | 9 | 3 |
| 22 | KXSILVERD (KXSILVERD-26DEC2117) | Silver 1-min close 5pm ET, USD/oz | "above X" ladder | daily | Pyth Silver feed | $0.25 | 40 | 463 | 463 | 10 | 2 |
| 23 | KXWTIVSBRENT (KXWTIVSBRENT-26DEC31) | 2026 calendar-year return, WTI vs Brent | head-to-head (2 markets: WTI outperforms / Brent outperforms) | yearly (resolves Dec 31 2026) | ICE and Pyth prices (settlement_sources: ICE,Pyth); return from Jan 2 open to Dec 31 close | n/a | 2 | 359 | 11,182 | 0 | n/a |
| 24 | KXWHENWTIHIT (KXWHENWTIHIT-90-14DEC261700) | WTI >= $90 touched on 1-min close, deadlines Jan..Jul 2027 (event KXWHENWTIHIT-90-14DEC261700) | first-passage / touch with nested deadline markets (one market per deadline month) | multi-deadline (monthly deadlines) | Pyth WTI feed 3063 (candle close >= $90 counts) | n/a (deadlines) | 7 | 285 | 1,755 | 6 | 6 |
| 25 | KXWTIMIN (KXWTIMIN-26DEC31) | Min of WTI ICE front-month settles from issuance to Dec 31 2026 | path-dependent min-in-period, "below X" (50-65) | yearly (resolves Dec 31 2026) | ICE front-month settle prices | $1 (50..65) | 12 | 210 | 153,395 | 0 | n/a |
| 26 | KXBRENTHIGHM (KXBRENTHIGHM-31DEC26) | Brent max 1-min close within month | path-dependent max | monthly | Pyth Brent feed 3446 | $2-4 (90..110) | 8 | 200 | 2,819 | 3 | 10 |
| 27 | KXWTIW (KXWTIW-26DEC2414) | WTI crude, same ICE daily settlement, Thursday Dec 24 | mix of range buckets (B, $1 wide e.g. "$81.00 to $81.99") and "above X" (T) strikes | weekly (Thursday; close 19:30Z = 2:30pm ET) | ICE WTI daily settle (Feb-2027 contract) | $1.00 | 27 | 142 | 179 | 4 | 3 |
| 28 | KXWTIHIGHM (KXWTIHIGHM-31DEC26) | WTI max 1-minute close within month (window starts Dec 9 5:20pm ET, ends 12am ET Jan 1) | path-dependent max, "strictly above X" thresholds | monthly | Pyth WTI feed Commodities.Index.PYTHOIL/USD (feed 3063), 1-min candle closes | $2 (84..102) | 7 | 111 | 4,305 | 1 | 6 |
| 29 | KXTTFMON (KXTTFMON-31DEC261659) | Dutch TTF gas USD price 4:59:59pm ET Dec 31 | "above X" ladder | monthly | Pyth Dutch TTF Gas | unverified | 40 | 100 | 1,205 | 7 | 8 |
| 30 | KXNGASMIN (KXNGASMIN-26DEC31) | Henry Hub natural gas SPOT, min daily value to Dec 31 2026 | path-dependent min, "below X" (1.60..2.40) | yearly | EIA Henry Hub spot | $0.20 | 5 | 66 | 4,153 | 0 | n/a |
| 31 | KXNATGASD (KXNATGASD-26DEC2117) | Natural gas (Pyth NATGAS feed) 1-min close 5pm ET, USD/MMBtu | "above X" ladder (50 outcomes on page 1, more_available) | daily | Pyth NATGAS Commodities.Index.NATGAS/USD (feed 3265) | $0.005 (2.900..3.145 on page 1) | 50 | 58 | 157 | 37 | 3 |
| 32 | KXAAAGASCDTX (KXAAAGASCDTX-26DEC20) | AAA Texas daily CHANGE in avg regular, cents/gal | 5 mutually exclusive change buckets (<=-1.5, -1.5..-0.5, -0.5..0.5, 0.5..1.5, >=1.5 cents) | daily (one series per state: KXAAAGASCD<ST>; seen TX UT CO NH WY SD OK IN IL ID IA FL DE) | AAA state page | 5 buckets | 5 | 54 | 54 | 0 | n/a |
| 33 | KXNATGASHIGHM (KXNATGASHIGHM-31DEC26) | Natural gas max 1-min close within month | path-dependent max | monthly | Pyth NATGAS feed 3265 | $0.1-0.2 (3.5..4.5) | 8 | 52 | 609 | 0 | n/a |
| 34 | KXCOPPERD (KXCOPPERD-26DEC2117) | Copper 1-min close 5pm ET, USD/lb | "above X" ladder (50 outcomes) | daily | Pyth Copper feed | $0.02 | 50 | 51 | 35 | 9 | 4 |
| 35 | KXNATGASW (KXNATGASW-26DEC2417) | Natural gas 1-min close 5pm ET Thursday | "above X" ladder | weekly (Thursday) | Pyth NATGAS feed 3265 | $0.10 | 40 | 13 | 13 | 7 | 2 |
| 36 | KXGOLDHIGHM (KXGOLDHIGHM-31DEC26) | Gold max 1-min close within month | path-dependent max | monthly | Pyth Gold feed 3712 | $50-100 (3850..4350) | 8 | 13 | 605 | 3 | 10 |
| 37 | KXWTILOWM (KXWTILOWM-31DEC26) | WTI min 1-minute close within month (same window) | path-dependent min, "strictly below X" | monthly | Pyth WTI feed 3063 | $2-4 (60..80) | 8 | 0 | 8,846 | 0 | n/a |
| 38 | KXBRENTLOWM (KXBRENTLOWM-31DEC26) | Brent min 1-min close within month | path-dependent min | monthly | Pyth Brent feed 3446 | $2-4 (68..88) | 8 | 0 | 2,795 | 1 | 9 |
| 39 | KXNATGASLOWM (KXNATGASLOWM-31DEC26) | Natural gas min 1-min close within month | path-dependent min | monthly | Pyth NATGAS feed 3265 | $0.1-0.2 (2.4..3.4) | 8 | 0 | 0 | 2 | 10 |
| 40 | KXTTFD (KXTTFD-21DEC261659) | Dutch TTF gas, USD price at 4:59:59pm ET | "above X" ladder (40 outcomes) | daily (Dec 21 seen) | Pyth Dutch TTF Gas (USD, per rules "USD price of Dutch TTF") | unverified | 40 | 0 | 0 | 0 | n/a |
| 41 | KXTTFW (KXTTFW-24DEC261359) | Dutch TTF gas USD price 1:59:59pm ET Thursday | "above X" ladder | weekly (Thursday) | Pyth Dutch TTF Gas | unverified | 40 | 0 | 0 | 0 | n/a |
| 42 | KXEIACRUDEW (KXEIACRUDEW-26DEC23) | US commercial crude inventories ex-SPR for week ending Dec 18, million bbl | "strictly above X" ladder (417..428) | weekly (EIA Wednesday report; close 2026-12-23 15:29Z) | EIA weekly petroleum status report | 1 million bbl | 12 | 0 | 5 | 9 | 2 |

Liquidity caveats: KXAAAGASD/KXAAAGASW/KXDIESELD/KXDIESELW have the most volume but the sampled daily/weekly event was <=2 days from settlement so most strikes are already one-sided (few near-money two-sided markets). KXWTIMAX shows huge OI (3.88M contracts) mostly in far-OTM strikes (no near-money two-sided market) — treat as low-tradability. KXTTFD/KXTTFW had zero volume and zero two-sided quotes in the pulled events. KXWTIHIT is a single market (YES = $73 first) so vol24 is one market. Liquid flag = top 15 by vol24 only; check `near-money two-sided mkts` before relying on it.

## Event series seen in search but NOT opened (volume/OI/spread unverified)

| Series | What it is | Structure | Cadence | Notes |
|---|---|---|---|---|
| KXGOLDMON | Gold 1-min close 5pm ET Dec 31 | ladder | monthly | Pyth Gold (unverified: rules not opened); vol24 unverified |
| KXGOLDDIRY | Gold price at year end (Dec 31 5pm ET) | ladder | yearly | unverified; vol24 unverified |
| KXGOLDLOWM | Gold min within month | path min | monthly | Pyth Gold (unverified); vol24 unverified |
| KXGOLDEVENT | Gold at 9:30am ET Dec 23 (1h after PCE+GDP) | ladder around data release | event | unverified; vol24 unverified |
| KXWHENGOLDHIT | When will gold hit $4,000 (deadline Apr-Jul 2027) | first-passage multi-deadline | multi-deadline | unverified; vol24 unverified |
| KXGOLDHIT | Gold hit $3,500 before $3,850 | first-passage head-to-head | one-off | unverified; vol24 unverified |
| KXGOLDVSSILVER | 2026 annual return gold vs silver | head-to-head | yearly | unverified; vol24 unverified |
| KXSILVERW | Silver 1:45pm ET Thursday | ladder | weekly | unverified; vol24 unverified |
| KXSILVERMON | Silver 5pm ET Dec 31 | ladder | monthly | unverified; vol24 unverified |
| KXSILVERHIGHM | Silver max within month | path max | monthly | unverified; vol24 unverified |
| KXSILVERLOWM | Silver min within month | path min | monthly | unverified; vol24 unverified |
| KXSILVERHIT | Silver hit $40 before $45 | first-passage head-to-head | one-off | unverified; vol24 unverified |
| KXWHENSILVERHIT | When will silver hit $50 (deadlines Apr-Jul 2027) | first-passage multi-deadline | multi-deadline | unverified; vol24 unverified |
| KXSILVEREVENT | Silver 9:30am ET Dec 23 (PCE+GDP) | ladder | event | unverified; vol24 unverified |
| KXCOPPERW | Copper 1:45pm ET Thursday | ladder | weekly | unverified; vol24 unverified |
| KXCOPPERMON | Copper 5pm ET Dec 31 | ladder | monthly | unverified; vol24 unverified |
| KXCOPPERHIGHM | Copper max within month | path max | monthly | unverified; vol24 unverified |
| KXCOPPERLOWM | Copper min within month | path min | monthly | unverified; vol24 unverified |
| KXCOPPEREVENT | Copper 9:30am ET Dec 23 (PCE+GDP) | ladder | event | unverified; vol24 unverified |
| KXPLATINUMHIGHM | Platinum max within month | path max | monthly | unverified; vol24 unverified |
| KXPLATINUMLOWM | Platinum min within month | path min | monthly | unverified; vol24 unverified |
| KXPALLADIUMLOWM | Palladium min within month (no PALLADIUMHIGHM surfaced in search) | path min | monthly | unverified; vol24 unverified |
| KXDIESELYE | AAA diesel at year-end 2026 | ladder | yearly | AAA (unverified); vol24 unverified |
| KXDIESELMAXY | AAA diesel max in 2026 | path max | yearly | AAA (unverified); vol24 unverified |
| KXDIESELMINY | AAA diesel min in 2026 | path min | yearly | AAA (unverified); vol24 unverified |
| KXDIESELMONAK | Alaska diesel this month | ladder | monthly | AAA (unverified); vol24 unverified |
| KXAAAGASMTX | AAA Texas avg regular Dec 31 | ladder | monthly | AAA (unverified); vol24 unverified |
| KXAAAGASMAXTX | AAA Texas max in 2026 | path max | yearly | AAA (unverified); vol24 unverified |
| KXAAAGASMINTX | AAA Texas min in 2026 | path min | yearly | AAA (unverified); vol24 unverified |
| KXAAAGASMAXCA | AAA California max in 2026 | path max | yearly | AAA (unverified); vol24 unverified |
| KXAAAGASMAXNY | AAA New York max in 2026 | path max | yearly | AAA (unverified); vol24 unverified |
| KXAAAGASMINNY | AAA New York min in 2026 | path min | yearly | AAA (unverified); vol24 unverified |
| KXAAAGASMINFL | AAA Florida min in 2026 | path min | yearly | AAA (unverified); vol24 unverified |
| KXAAAGASEOYNJ | AAA New Jersey at year-end 2026 | ladder | yearly | AAA (unverified); vol24 unverified |
| KXHORMUZGASCOMBO | Strait of Hormuz traffic x July 2027 gas price (event KXHORMUZGASCOMBO-27AUG) | joint 2-factor combo buckets (traffic normal? x gas price band <3.40, 3.40-3.79, 3.80-4.19, >=4.20) | one-off | unverified; vol24 unverified |
| KXHORMUZWEEKLY | Weekly Hormuz transit calls | range | weekly | unverified; vol24 unverified |
| KXHORMUZPEAK | Peak Hormuz traffic in week | range | weekly | unverified; vol24 unverified |
| KXHORMUZMAX | Peak Hormuz traffic day in week | day buckets | weekly | unverified; vol24 unverified |
| KXHORMUZAVG | Max average weekly Hormuz traffic this year | threshold | yearly | unverified; vol24 unverified |
| KXHORMUZNORM | When Hormuz traffic returns to normal | multi-deadline | one-off | unverified; vol24 unverified |
| KXHORMUZZERO | Zero daily Hormuz transits again | multi-deadline | one-off | unverified; vol24 unverified |
| KXMAXSHIPSHORMUZ | Highest single-day Hormuz traffic in Dec 2026 | threshold | monthly | unverified; vol24 unverified |
| KXEIAGASINVM | US gasoline inventories end of Nov (EIA) | "below X" ladder | monthly | EIA (unverified); vol24 unverified |
| KXSPRLVL | US SPR level week ending Dec 18 | ladder | weekly | EIA/DOE (unverified); vol24 unverified |
| KXSPRLVLDATE | When SPR >300M bbl | multi-deadline | one-off | unverified; vol24 unverified |
| KXOILRIGS | Number of US oil rigs at end of 2026 | ladder | yearly | unverified (Baker Hughes presumably); vol24 unverified |
| KXBARRELS | US oil production per day in 2026 (>=14.00..14.40M bpd) | ladder | yearly | unverified; vol24 unverified |
| KXTXOIL | Texas crude production 2026 | ladder | yearly | unverified; vol24 unverified |
| KXUSGASCPI | US gasoline CPI for December | ladder | monthly | BLS (unverified); vol24 unverified |
| KXPOWERKWH | US electricity price in December | ladder | monthly | unverified; vol24 unverified |
| KXERCOTHOUM | ERCOT Houston Hub avg RT power $/MWh, Dec 2026 | ladder | monthly | unverified (sibling series KXERCOTNORTHM, KXERCOTWESTM, KXPJMWESTM, KXPJMDOMM, KXPJMAEPDAYM, KXMISOINDM); vol24 unverified |
| KXLUMBERPPIHIGH | Softwood lumber PPI max before 2027 | path max | yearly | BLS PPI (unverified); vol24 unverified |
| KXFAOFPI | FAO Food Price Index for December | ladder | monthly | FAO (unverified); vol24 unverified |
| KXCHICKENBREASTM | US wholesale boneless chicken breast avg price Dec | ladder | monthly | unverified; vol24 unverified |
| KXIAETHANOL | Iowa ethanol production 2026 | ladder | yearly | unverified; vol24 unverified |
| KXUSCORNYIELD | US corn yield in Jan 2027 USDA report | ladder | one-off | USDA (unverified); vol24 unverified |

Also seen: state gas daily-change series KXAAAGASCD<ST> (TX UT CO NH WY SD OK IN IL ID IA FL DE), plus KXLEAVEOPEC, KXIRAQQUOTA, KXVENEZOILCOS, KXCRUDEEXPORTBAN, KXMEXCUBOIL, KXRUSDIESELIMPORT, KXAKCRUDEOIL/KXNDKOIL/KXNMCOIL/KXOKOIL/KXPAGAS/KXMARCELLUSGAS/KXTXOIL (production YoY), crop-yield/drought series (KXIACORN, KXNECORNYIELD, KXSDCORNYIELD, KXWICORNYIELD, KXINCORNYIELD, KXDROUGHTCORN, KXMTCATTLE, KXSDCATTLE), KXEUBEEFQ, KXPBR/KXPBRA (Petrobras production). These are policy/data-release markets, not price-settled; not catalogued further.

**Not found on Kalshi (0 search results):** lithium, soybeans, sugar (only "Sugarbush"), cocoa (only Coca-Cola), coffee futures (only equity/foot-traffic), orange juice, uranium (only a US-Saudi nuclear agreement market), aluminum price (only tariff markets), propane, jet fuel, heating oil, wheat price (no price series), cattle futures (only inventory/import markets), carbon price. Lumber: only KXLUMBERPPIHIGH (PPI). Electricity: monthly hub averages and national price/CPI series exist.

## Commodity perps (every Energy/Metals perp in catalog; searches for corn, wheat, soy, coffee, nickel, uranium returned none)

Conversion rule (verified by comparing perp price/contract_size to the Kalshi event-contract strike ladders for the same underlying, e.g. WTI 0.8116/0.01=81.16 vs KXWTI strikes 73.5-88; gold 3.6596/0.001=3659.6 vs KXGOLDD strikes 3448-3838): **underlying price = perp price / contract_size**, i.e. one contract = contract_size units of the underlying; notional of 1 contract = perp price in $. `reporting_contract_size` (WTI 100, Brent 100, HH 1000, diesel/RBOB/copper 10000, gold/Al 10, silver 1000, Pd/Pt 50) is returned by the API; its exact meaning is **unverified** (it does not equal the exchange contract size for most products), so do not use it for conversion. Quantities in books are in contracts; min quantity 0.01; fractional trading enabled; tick 0.0001 for all.

| Ticker | Title | Class | underlying_ticker | contract_size | reporting_cs | price -> unit | funding cap / deadband (unit) | schedule | 24h notional $ | OI notional $ | bid | ask | spread bps | top-3 depth (price x qty) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXWTIFUTURE | WTI Crude Oil | Energy | Commodities.Index.WTI1M/USD | 0.01 | 100 | $/bbl = price / 0.01 (0.8116 -> $81.16/bbl) | 0.01 / 0.0001 (dollar) | closed; next open 2026-12-20 23:00Z | 1,926,090 | 886,489 | 0.7985 | 0.8125 | 173.8 | bids [0.7985x10.01, 0.7947x49.88, 0.7779x21.05]; asks [0.8125x196.92, 0.8200x1735.23, 0.8300x43.00] |
| KXBRENTFUTURE | Brent Crude Oil 1M Future | Energy | Commodities.Index.BRENT1M/USD | 0.01 | 100 | $/bbl = price / 0.01 (0.8911 -> $89.11/bbl) | 0.01 / 0.0001 (dollar) | closed; next open 2026-12-20 23:00Z | 1,346,005 | 695,378 | 0.8591 | 0.9479 | 982.8 | bids [0.8591x41.88, 0.4725x102, 0.0400x111]; asks [0.9479x5.00, 1.1200x10516, 1.2000x65] |
| KXHHGASFUTURE | Henry Hub Natural Gas 1M Future | Energy | Commodities.Index.HHGAS1M/USD | 0.1 | 1000 | $/MMBtu = price / 0.1 (0.3247 -> $3.247/MMBtu) | 0.01 / 0.0001 (dollar) | closed; next open 2026-12-20 23:00Z | 1,092,647 | 628,495 | 0.324 | 0.3259 | 58.5 | bids [0.3240x14094, 0.3187x58, 0.3100x786]; asks [0.3259x78245, 0.3297x1000, 0.3338x1000] |
| KXDIESELFUTURE | Diesel | Energy | Commodities.Index.RDIESEL/USD | 1.0 | 10000 | $/gal = price / 1 (3.3515 -> $3.3515/gal); underlying tag RDIESEL (ULSD-type futures; exact contract unverified) | 0.05 / 0.0001 (dollar) | closed; next open 2026-12-20 23:00Z | 894,430 | 378,261 | 3.3367 | 3.3891 | 155.8 | bids [3.3367x3.06, 3.1500x0.32, 3.0000x2187.86]; asks [3.3891x2.00, 3.5000x43.61, 300.0x1.6] |
| KXRBOBFUTURE | RBOB Gasoline | Energy | Commodities.Index.RRBOB/USD | 1.0 | 10000 | $/gal = price / 1 (2.4647 -> $2.4647/gal) | 0.05 / 0.0001 (dollar) | closed; next open 2026-12-20 23:00Z | 3,168,030 | 95,315 | 2.27 | 2.4994 | 962.0 | bids [2.2700x9.76, 2.2262x1.48, 2.1000x2581.85]; asks [2.4994x7.40] only 1 ask level |
| KXGOLDPERP | Gold | Metals | Metal.Index.1OZGOLD/USD | 0.001 | 10 | $/oz = price / 0.001 (3.6596 -> $3,659.6/oz) | 0.02 / 2e-05 (percentage) | schedule null (no hours returned) - book live/tight | 8,263,517 | 13,916,639 | 3.6598 | 3.66 | 0.5 | bids [3.6598x72.03, 3.6596x1036.93, 3.6595x2460]; asks [3.6600x80.99, 3.6601x750.83, 3.6602x4793.93] |
| KXSILVERPERP | Silver | Metals | Metal.XAG/USD | 0.1 | 1000 | $/oz = price / 0.1 (4.2884 -> $42.884/oz) | 0.02 / 2e-05 (percentage) | schedule null - book live/tight | 1,634,137 | 4,374,792 | 4.2884 | 4.2885 | 0.2 | bids [4.2884x569.15, 4.2878x814.06, 4.2875x583.08]; asks [4.2885x4197.26, 4.2893x349.70, 4.2898x116] |
| KXCOPPERPERP | Copper | Metals | Commodities.Index.COPPER/USD | 1.0 | 10000 | $/lb = price / 1 (5.4698 -> $5.47/lb; unit lb inferred from Kalshi copper ladder USD/Lbs) | 0.02 / 2e-05 (percentage) | closed; next open 2026-12-20 23:00Z | 199,612 | 210,167 | 5.4531 | 5.6334 | 325.3 | bids [5.4531x1.70, 5.4058x20.34, 5.3500x0.84]; asks [5.6334x6.00, 5.7234x5.00, 6.9000x1740] |
| KXALUMINUMPERP | Aluminum | Metals | Metal.AL3M/USD | 0.001 | 10 | $/tonne = price / 0.001 (2.7474 -> $2,747/t; unit inferred, LME 3M tag) | 0.02 / 2e-05 (percentage) | closed; next open 2026-12-20 23:00Z | 208,981 | 66,872 | 2.6413 | 3.07 | 1,501.2 | bids [2.6413x2.26, 2.4590x314]; asks [3.0700x3711] only 1 ask level |
| KXPALLADIUMPERP | Palladium | Metals | Metal.XPD/USD | 0.001 | 50 | $/oz = price / 0.001 (0.9268 -> $926.8/oz) | 0.02 / 2e-05 (percentage) | closed; next open 2026-12-20 23:00Z | 6,814,653 | 329,107 | 0.8 | 0.9583 | 1,800.6 | bids [0.8000x4505] only 1 bid level; asks [0.9583x54.97, 0.9763x29, 1.1741x2] |
| KXPLATINUMPERP | Platinum | Metals | Metal.XPT/USD | 0.001 | 50 | $/oz = price / 0.001 (1.3261 -> $1,326.1/oz) | 0.02 / 2e-05 (percentage) | closed; next open 2026-12-20 23:00Z | 3,488,744 | 447,179 | 1.295 | 1.3401 | 342.3 | bids [1.2950x1003, 0.0080x29]; asks [1.3401x9.55, 1.3843x30, 1.7700x7485] |

Spread caution: energy/Cu/Al/Pd/Pt spreads are weekend/closed-market quotes (stale, wide). Only gold and silver showed continuously tight books (1-2 bps). Funding cap/deadband units are exactly as returned (`funding_limit_unit` dollar vs percentage); funding interval and exact formula are **unverified** (not exposed by the read tools used).

## Relative-value links

**Same underlying, different structure/time**
- **WTI**: KXWTIFUTURE perp (Commodities.Index.WTI1M, 1M continuous) vs KXWTI daily ladder (ICE Feb-27 settle, Mon 23:30Z) vs KXWTIW weekly (ICE settle Thu) vs KXWTIDIRY (ICE settle Dec 31 2:30pm ET) vs path markets KXWTIMAX/KXWTIMIN (ICE front-month settles, to Dec 31) vs KXWTIHIGHM/KXWTILOWM (Pyth 1-min closes, December) vs KXWHENWTIHIT/KXWTIHIT (Pyth touch). Basis risks: ICE settle vs Pyth 1-min feed (PYTHOIL); Feb-27 contract vs generic "1M" index; settlement timestamps differ.
- **Ladder vs ladder consistency**: KXWTI (daily) vs KXWTIW vs KXWTIDIRY imply a term structure of vol; the P(max>=X) of KXWTIHIGHM(Pyth) should dominate P(close>X) of KXWTIDIRY by reflection-principle bounds (hit prob ~2x terminal prob for driftless).
- **Brent**: KXBRENTFUTURE perp vs KXBRENTD/W/MON ladders (Pyth Brent, 5pm ET) vs KXBRENTHIGHM/LOWM. Brent-WTI spread (perp implied ~$7.95 = 89.11 - 81.16) vs KXWTIVSBRENT (2026 return head-to-head; ICE/Pyth).
- **Cross-crude**: KXBRENTFUTURE vs KXWTIFUTURE perps (spread trade); KXWTIVSBRENT as a return-based expression.
- **Natural gas**: KXHHGASFUTURE perp (HHGAS1M, ~$3.25) vs KXNATGASD/W/MON (Pyth NATGAS 5pm ET; first-page strikes ~2.9-3.15) vs KXNATGASHIGHM/LOWM (Pyth, path) vs KXNGASMAX/MIN (EIA Henry Hub SPOT daily — spot vs futures basis) vs KXTTFD/W/MON (Dutch TTF USD price, Pyth; essentially no volume) for HH-TTF spread. Check the level gap: NATGASD ladder centre vs HH perp.
- **Gasoline/diesel (futures vs retail)**: KXRBOBFUTURE perp (RBOB $/gal 2.46) vs AAA retail KXAAAGASD/W/M/MAXM/MINM/MAX/MIN (national avg ~$3.3-3.4): retail ~ RBOB + ~$0.9 with a lag of days-weeks; KXDIESELFUTURE perp (RDIESEL 3.35) vs AAA diesel KXDIESELD/W/MON (~$5.0-5.1; spread ~$1.7). Futures move leads retail, so perp returns may lead next-days AAA ladder moves (hypothesis only — not tested here). State series (KXAAAGASCD<ST>, KXAAAGASMTX etc.) vs national KXAAAGAS*: state/national spread mean reversion.
- **Within AAA family**: KXAAAGASD (next day) vs KXAAAGASW (Dec 21) vs KXAAAGASM (Dec 31) vs KXAAAGASMAXM/MINM (path in month) vs KXAAAGASMAX/MIN (year path): monotonic/no-arb bounds across thresholds and horizons; path markets bound by terminal ladders.
- **Hormuz/geopolitics**: KXHORMUZGASCOMBO (traffic x July-2027 gas band) vs KXAAAGASM / KXWTI-family; Hormuz traffic weekly series vs Brent/WTI vol.
- **Inventories/macro**: KXEIACRUDEW (crude stocks, Wed 15:29Z) and KXEIAGASINVM vs WTI event ladders around release; KXSPRLVL, KXOILRIGS.
- **Metals**: KXGOLDPERP vs KXGOLDD/W/MON/HIGHM/LOWM/DIRY and KXGOLDHIT/KXWHENGOLDHIT; KXSILVERPERP vs KXSILVERD/...; KXGOLDVSSILVER (return head-to-head) vs gold/silver perp ratio (3659.6/42.88 = 85.3); KXCOPPERPERP vs KXCOPPERD/...; KXPLATINUMPERP/KXPALLADIUMPERP vs KXPLATINUMHIGHM/LOWM, KXPALLADIUMLOWM. Same Pyth feed underlies the perp reference and ladders (gold feed 3712), so perp vs ladder mispricing is mostly pure vol/probability, little basis risk. Aluminum has only a perp (no event series).
- **Event-window**: KXGOLDEVENT/KXSILVEREVENT/KXCOPPEREVENT (Dec 23 9:30am ET, after PCE+GDP) vs daily ladders — event-vol vs daily-vol.

