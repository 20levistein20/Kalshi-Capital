# P1 blind test: is the fair 0.22 for KXEIACRUDEW-26DEC30-T418 NO real? (2026-12-25)

Paper-only measurement note (desk P1, blind subagent). Nothing under data/, engine/, fund/, config/, scripts/, tests/, strategies/ was edited; no account tools were called.
Files: `p1-eia-tail-oos-2026-12-25.py` (run `python3 -I research/notes/p1-eia-tail-oos-2026-12-25.py` from the repo root; two runs are byte-identical), `.out.txt`, `.connector.json` (raw public reads), this note.
Inputs: `inventory-eia-wcestus1-weekly-2016-2026.txt` (572 weekly changes), idea `research/ideas/INVENTORY-113.md`.

## Verdict first (adversarial)
1. **The year-end effect is not isolated by this test.** In the same seed-priced simulation, June and August weeks pay as much as or more than year-end weeks (+13 to +26c vs +21c), and the year-end calendar position ranks 5 of 52 (ties with 4 others). The all-weeks result at the same rung and price is **+1.07c [-2.6, +4.9]**, a null. What is cheap is the seed's width (sd 3.6 against an unconditional 5.4), not the calendar. The edge the idea books is "the ladder is too thin in the tails when read days before the API", which the data support weakly, not "year-end draws".
2. **Does the fair beat the seed shape out of sample?** Point estimates say yes on every candidate (log loss -0.09 to -0.13, Brier -0.02 to -0.04 against the seed), but at the live rung the 90% year-cluster intervals include zero (a minus c log loss -0.132 [-0.278, +0.013]). The advantage comes from the 5 years with a hit; in the other 5 years the seed scored better. **n = 20 weeks and 10 clusters is underpowered**: no result here is significant at 5% once the planning cell is recognised as chosen after the data were read.
3. The planning cell (-1.5, 5.0) is **not out of sample**: INVENTORY-113 section 9 scanned the grid after reading the table. The honest out-of-sample rows are the LOYO refits (b) and the walk-forward variant, which are statistically indistinguishable from "a".

## 0. Reproduction of the committed script
`python3 -I research/notes/inventory-weekly-crude-shape-2026-12-25.py` output vs `inventory-weekly-crude-shape-2026-12-25.out.txt`: **byte-for-byte identical** (`cmp` silent; md5 31ebbf2013c1dbfabd8ab4ee47cf89f6 for both).

## 1. Leave-one-year-out scoring (T = 418.000 - 423.309 = -5.309; 20 weeks, 7 hits; clusters = 10 seasons)
Season = year of the nearest Dec 25; the held-out season's weeks are excluded from every fit. Fits use mean and sd of weekly changes within +-10/+-17/+-24 days of Dec 25 in the other seasons (seasons 2015 and 2026 are partial and fit-only).
Mean predicted P(change <= T): a 0.223, b10 0.249, b17 0.224, b24 0.192, c seed 0.122, d 0.148, e 0.220 (observed 0.350).

| model | log loss | Brier |
|---|---|---|
| a planning (-1.5, 5.0) | 0.689 | 0.2436 |
| b10 LOYO normal | 0.705 | 0.2496 |
| b17 LOYO normal | 0.697 | 0.2465 |
| b24 LOYO normal | 0.731 | 0.2568 |
| c seed (-1.11, 3.6) | 0.822 | 0.2796 |
| d all-weeks frequency (LOYO) | 0.786 | 0.2715 |
| e constant 0.22 | 0.691 | 0.2444 |

Differences (first minus second, negative = first better), year-cluster bootstrap 90% (10,000 draws):

| pair | log loss | Brier |
|---|---|---|
| a - c | -0.132 [-0.278, +0.013] | -0.036 [-0.077, +0.005] |
| b10 - c | -0.116 [-0.291, +0.053] | -0.030 [-0.081, +0.019] |
| b17 - c | -0.124 [-0.274, +0.021] | -0.033 [-0.075, +0.007] |
| b24 - c | -0.091 [-0.199, +0.012] | -0.023 [-0.052, +0.004] |
| d - c | -0.036 [-0.077, +0.003] | -0.008 [-0.018, +0.001] |
| e - c | -0.130 [-0.272, +0.012] | -0.035 [-0.075, +0.004] |
| a - e | -0.002 [-0.006, +0.001] | -0.001 [-0.002, +0.000] |
| b17 - d | -0.089 [-0.204, +0.019] | -0.025 [-0.058, +0.007] |

In every pair the first model beat the second in **5 of 10 years** (the five years with a hit). Other thresholds: at -7 every fitted candidate beats the seed with intervals above zero (a - c log loss -0.175 [-0.336, -0.014]); at -3 and -4 the intervals include zero (a - c -0.059 and -0.073). The constant 0.22 is a bad fair at -3 and good at -7, as it should be. Walk-forward (fit only on earlier seasons, 8 years, 16 weeks, 5 hits): b10 - c -0.105 [-0.409, +0.184], same sign, wider, 3 of 8 years.
**Plain answer:** the fair (any of a, b, e) scores better than the seed shape on these 20 weeks, by about 0.12 nats and 0.03 Brier, but the interval does not exclude zero at the live rung, and the 0.22 constant is as good as the fitted normals (a - e is zero to the third decimal): the data cannot tell a calendar-fitted tail from a flat 0.22.

## 2. Trading simulation (price = the seed's own implied NO price, not a historical market price)
NO price for threshold T is the seed's P(change <= T) rounded up to the cent (T418: 0.1217 -> 0.13, as live); the task text wrote "1 - P_seed(change <= T)", which read literally is the YES price (0.878), so the economically correct reading was used (the script prints the exact-price variant too). Fee = ceil-to-cent(0.07*1000*p*(1-p)) / 1000 = 0.792c at 0.13; break-even 0.1379.

| sample at the live rung (T -5.309, NO 0.13) | n | hit rate | mean net c/contract | cluster-boot 90% |
|---|---|---|---|---|
| **year-end W1+W2** (10 clusters) | 20 | 0.350 | **+21.2** | [+1.2, +41.2] |
| all 572 weeks | 572 | 0.149 | +1.07 | [-2.6, +4.9] |
| all weeks outside +-24d of Dec 25 | 497 | 0.147 | +0.90 | [-2.6, +4.4] |
| June Fridays | 47 | 0.319 | +18.1 | [+7.0, +29.7] |
| August Fridays | 48 | 0.271 | +13.3 | [+2.9, +25.0] |
| +-10d around Jun 25 | 33 | 0.394 | +25.6 | [+13.5, +40.8] |
| +-10d around Aug 25 | 33 | 0.333 | +19.5 | [+7.4, +31.7] |
| year-end minus same seasons' weeks outside +-24d (paired) | 10 seasons | | +19.3 | [+0.6, +38.9]; year-end better in 5 of 10 seasons |

Calendar-position placebo (shift the W1/W2 pair by k weeks, k = 0..51): year-end ranks **5 of 52** by net (ties with 4); median position -1.3c; 26 of 52 positions net positive; the top positions are mid-June (k = 24-27: 8-9 of 20) not December. 9 positions have 7 or more hits in 20 where independence at the all-weeks rate would give about 1 (the weeks are not independent and neighbouring positions overlap by one week). Reading: the weekly change is fat-tailed against sd 3.6 in summer and in winter alike; the seed price only wins against the unconditional 0.149 by 2.7c before a 0.8c fee and cent rounding (+1.07c, interval spans zero). Other thresholds give the same pattern (T -7: all weeks +2.5c [+0.1, +5.1], year-end +18.6c; T -4: all weeks -0.65c, year-end +16.8c [-3.2, +41.8]; T -3: year-end +18.5c [-1.5, +38.5]).
Honest label: prices are the seed's own, applied to history; the historical rung prices are not in the ledger; "net +21c" is a simulation that assumes a 0.13 NO ask existed in each of those 20 weeks.

## 3. Data-quality red team (second source for the year-end changes; WebSearch/WebFetch, 2026-12-25)
Sources round to 0.1 Mbbl and are largely re-prints of the same EIA WPSR, so this checks transcription and revisions, not independence of origin.

| week ending | table level / change | second source (URL) | within 0.1? |
|---|---|---|---|
| 2016-12-30 | 479.012 / -7.051 | OGJ "inventories declined 7.1 million bbl during the week ended Dec. 30, 2016", 479 million bbl: https://www.ogj.com/general-interest/article/17288446/eia-us-crude-inventories-exited-2016-with-71-million-bbl-drop | yes |
| 2017-12-22 | 431.882 / -4.609 | OGJ "decreased by 4.6 million bbl for the week ended Dec. 22", 431.9: https://www.ogj.com/home/article/17289320/eia-us-crude-oil-inventories-drop | yes |
| 2019-12-27 | 429.896 / -11.463 | OGJ 429.9 million bbl, "decreased by 11.5 million bbl": https://www.ogj.com/general-interest/article/14074239/eia-us-crude-inventories-down-115-million-bbl | yes |
| 2020-12-25 | 493.469 / -6.065 | oilandgas360 (EIA summary) "At 493.5 million barrels ... decreased by 6.1": https://www.oilandgas360.com/crude-inventories-12-30/ | yes |
| 2021-01-01 | 485.459 / -8.010 | OGJ 485.5, "decreased by 8.0 million bbl": https://www.ogj.com/general-interest/article/14189897/eia-us-crude-inventories-down-80-million-bbl | yes |
| 2023-12-22 | 436.568 / -7.114 | Argaam 436.6 from 443.7, (7.1): https://www.argaam.com/en/article/articledetail/id/1694660 ; but WSJ/Harrup via MarketScreener says EIA **reported -6.9 to 436.6 and the levels imply -7.1** ("Disagreement in EIA inventory report"): https://ca.marketscreener.com/quote/commodity/WTI-2355639/news/Disagreement-in-EIA-Inventory-Report-Leads-to-Some-Confusion-45651244/ | level yes; published change differs by 0.2 (hit status unchanged: both <= -5.309) |
| 2023-12-29 | 431.065 / -5.503 | OGJ 431.1, "decreased by 5.5 million bbl": https://ogj.com/general-interest/article/14303306/eia-us-crude-inventories-down-55-million-bbl | yes |
| 2025-12-26 | 422.888 / -1.934 | RTTNews "fell by 1.9 million barrels ... week ended December 26th" (no level on the free part): https://www.rttnews.com/3607155/u-s-crude-oil-inventories-decrease-slightly-less-than-expected.aspx | change yes |

8 of 20 checked, all agree within 0.1 on the level and the change, except the 2023-12-22 published change (-6.9 vs level difference -7.1). That is the one week INVENTORY-113 corrected from 715's +1.84; it is confirmed a large draw by two sources, and it matters here because a Kalshi level market settles on the level (first publication), not on EIA's printed change. The 2023-12-29 value (-5.503) sits only 0.19 from the threshold: a 0.2 revision or a rounding convention would flip that hit (7/20 would become 6/20). One fetch was refused (OGJ 2018/01 "US crude stocks down 7.4 million bbl", permission timed out); 2017-12-29 W2 and the other year-end weeks were not second-sourced. Another wrinkle: this table is the current series, the sources are first prints; they agree, so revisions are small in this sample.

## 4. Live book (Kalshi public connector, 2026-12-25 14:51Z; raw in `p1-eia-tail-oos-2026-12-25.connector.json`)
- Event KXEIACRUDEW-26DEC30, 12 rungs T418..T429 in **1 Mbbl steps; T418 is the lowest listed** (`T417` returns HTTP 404), T429 the highest. Last level 423.309 sits between T423 and T424. Close 2026-12-30T15:29:00Z; `expected_expiration_time` 2027-01-06T15:30:00Z.
- Rules (T418): YES iff the EIA U.S. commercial crude (excl. lease stock, excl. SPR) level for the week ending Dec 25, 2026 is **strictly above** 418 million barrels; thousand barrels converted directly; **first EIA publication, revisions ignored**.
- **T418: YES bid 0.87 x 2,967, YES ask 0.88 x 20,501. NO ask = 0.13, depth at the touch = 2,967 lots** (it is the YES bid that you hit); NO bid 0.12 x 20,501. Next YES bids below the touch: 0.47 x 2, 0.39 x 1,800, 0.37 x 1, 0.32 x 2 (so beyond 2,967 lots NO costs 0.53 or more). Volume 1, open interest 1: the quote is not tested by flow.
- **Break-even probability including fee: 0.13 + 0.00792 = 0.1379** (fee $7.92 at 1,000 lots; the per-contract fee is the same at 2,967 lots).
- Other rungs read (yes bid/ask x size): T419 0.77/0.82, T420 0.72/0.74, T421 0.57/0.64 (volume 747, the only traded rung), T422 0.52/0.53, T423 0.41/0.42, T424 0.30/0.31, T425 0.21/0.22, T426 0.14/0.16, T427 0.09/0.10, T428 0.05/0.06, T429 0.03/0.04. Raw JSON has all sizes.
- **Next event (week ending 2027-01-01) is not listed**: `get_event_odds KXEIACRUDEW-27JAN06` returned 404 (ticker guessed from the 26DEC30 pattern) and `search_markets` for the series returned only KXEIACRUDEW-26DEC30. So the W2 leg is unmeasured for now.

## 5. Conclusion
**Independent units.** Historically 10 (years). W1 and W2 are different weeks of the same year (corr 0.04 across 10 years, so they are close to independent as weeks, but the years with a hit are 2016, 2017, 2019, 2020, 2023: 5 of 10; both weeks hit in 2 of 10). Live: n_eff = 1 (Dec 30) and 0 until the Jan 6 event is listed. The exact binomial P(>= 7 of 20 | p = 0.149) = 0.021 (p = 0.125: 0.008) assuming independent weeks, a favourable assumption, before any correction for choosing the calendar slot among 52 (rank 5 of 52, i.e. about 0.1).
**What LOYO shows:** a normal with the winter-window mean (-1.8 to -2.9) and sd 3.6-4.9 beats the seed's (-1.11, 3.6) by about 0.12 nats on 20 weeks, and the flat 0.22 is just as good. **What it does not show:** that December is special (June and August do equally well), that the effect survives (5 of 10 in 2016-20, 2 of 10 in 2021-25), that any historical price was 0.13, or any significance at 10 clusters.
**Is 0.22 defensible?** It is inside the evidence but at its optimistic end. My estimate for P(change <= -5.309) is **0.19, 90% interval [0.12, 0.30]**: pooled window normals give 0.227 [0.132, 0.281] (+-17d) and 0.194 [0.120, 0.249] (+-24d), window empirical 0.189 / 0.160, the exact year-end weeks 0.35 [0.15, 0.55] (year-cluster), shrinkage of 7/20 toward the window rate 0.22-0.27 (arbitrary prior strength), all weeks 0.149 [0.112, 0.188]; I pull down for the choice of slot after seeing the data, the fading 5/10 -> 2/10 and the borderline 2023-12-29 value. At 0.19 the edge over the 0.1379 break-even is +5.2c per contract, with an interval [-1.8c, +16c]: positive in expectation, not distinguishable from zero. Size is at most the 2,967 lots at the touch (about $0.40k at risk) and only as a probe.
**Kill conditions I would add** (to K0-K4 of INVENTORY-113): (K5) declare the calendar claim dead if the same rung's hit rate in the matching June/August weeks stays at or above year-end's, i.e. judge the rung as "thin seed tail", not "year-end", and size it as the all-weeks edge (+1c) unless year-end beats the pre-registered placebo; (K6) record the T418 NO ask and depth at 15:00Z on Dec 29 and Dec 30 and kill if the ask is above 0.17 or the depth below 500 lots (no fill at the quoted price); (K7) after the Dec 30 print compute the realised hit and the LOYO log score of fair 0.19 and seed for the new week and append to a running 11-year ledger: stop if the running 11-year year-end hit rate (W1+W2) drops below 0.20 or the walk-forward log-score difference against the seed turns positive; (K8) hold the quote pre-API only: never add after the Tuesday API; (K9) require a second-source check of the printed level (first publication) before booking any settlement for edge accounting, because the 2023-12-22 week shows EIA's printed change can differ from the level difference by 0.2.

Not mine, noticed while running: untracked `strategies/p1_crude/p1_eia_yearend_tail.py`, `research/backtests/p1_eia_yearend_tail.json` and `research/gate/p1_eia_yearend_tail.json` appeared in the working tree during this session (I did not create or read them).
