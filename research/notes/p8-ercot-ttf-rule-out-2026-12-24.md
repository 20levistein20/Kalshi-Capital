# P8 — KXERCOTHOUM and KXTTFW: is there an edge after fees? (2026-12-24, written ~07:10Z)

**Verdicts: KXERCOTHOUM = untestable (null on the evidence found). KXTTFW = untestable / null (sign of the edge flips inside any plausible vol range).** No trade recommended; nothing here beats the 1-cent minimum taker fee plus the spread on a *documented* number.

Scripts (stdlib, `python3 -I`, run from repo root), outputs beside them:
- `p8-ercot-ttf-rule-out-2026-12-24-quotes.py` -> `...-quotes.out.txt` (all 202 frames 12-19 23:36Z .. 12-24 06:33Z, rungs of both series, printed on change; fee table for the newest frame).
- `p8-ercot-ttf-rule-out-2026-12-24-model.py` -> `...-model.out.txt` (needed-remaining-average table, sensitivity grids, fees).

Prior coverage (`grep -r "ERCOTHOU\|KXTTF" research/ pods/`): only universe listings (`commodity-universe-2026-12-19.md`: "unverified", KXTTFW zero volume), census rows (`maker-813-census.out.txt`: KXERCOTHOUM 3 rungs vol 1877, KXTTFW 3 rungs), `maker-813-ceiling-all.out.txt` (KXERCOTHOUM "NO"), `crosstenor-611-census.out.txt`, and `spreadmr-216-ttf-gap.py` (no TTF perp/level path in the ledger). No settlement-level research on either. Not repeated here.

## 1. Rungs, newest frame (data/snaps/2026-12-24/0633.json.gz, ts 06:33Z) and live check (connector get_market / get_market_orderbook, fetched 06:52Z)
| id | yb / ya | ybs / yas (lots) | vol24 | oi | last |
|---|---|---|---|---|---|
| KXERCOTHOUM T20 | .96 / .99 | 192 / 100 | 65.8 | 179 | .95 |
| KXERCOTHOUM T30 | .02 / .08 | 100 / 100 | 115.8 | 846 | .08 |
| KXERCOTHOUM T35 | .01 / .06 | 100 / 101 | 1559.6 | 932 | .02 |
| KXTTFW T74 | .05 / .13 (live .08 / .15) | 100 / 100 | 50 | 50 | .19 |
| KXTTFW T76 | none / .04 | 0 / 100 | 450 | 450 | .06 |
| KXTTFW T78 | none / .03 | 0 / 105 | 306 | 306 | .02 |

Only 3 rungs per series carry quotes in the frames (rules.json lists T20..T100 for ERCOT and T36..T114 for TTFW). Both series carry fee = ['k', 1.0, 0] (maker 0, taker ceil(0.07 C P(1-P)), 1 cent minimum per order at 1 lot).

Quote movement (quotes.out.txt, change-only): 
- ERCOT T20 YES ask drifted .96 (12-19) -> .99 (12-23 12:09Z onward); bid .92 -> .93-.96; last .95. T30 YES ask .11 -> .08, last .10 -> .08. T35 last .12 -> .02 after a 1,560-lot burst on 12-23 13:11Z (oi 803 -> 932). Month-end distribution therefore priced roughly: >20 ~97%, >30 ~5%, >35 ~3%.
- TTFW T74 rung ran ask .13 .. .31 overnight (peak .31 at 04:00Z), now .13; OI flat at 50, vol24 50 (one 50-lot print). T76 oi 100 -> 450 on 12-24 01:57Z. Quotes move with the underlying but the book is a single 100-lot resting layer per side.

## 2. Rules (rules.json / get_market rules_secondary)
- ERCOT: all-hours simple average of ERCOT 15-minute real-time SPPs (NP6-905-CD), Houston Hub, Dec 1 00:00 CST (= 1:00 AM EST) to Jan 1; negatives count; rounded to 2 decimals; equality -> No; first-published prices; resolves from >=95% of intervals. All 31 days count (2,976 intervals).
- TTFW: "USD price of Dutch TTF" above 74.000 at 1:59:59 PM EST Dec 24 (= 18:59:59Z), rounded to 3 decimals. **The rules_secondary text still talks about "the candlestick timestamped 4:59 PM ET"** - template text from the 4:59 PM series; for this 1:59:59 PM read the intended candle is ambiguous (flag for any trader). The settlement feed is not named in the rules (earlier universe note says Pyth Dutch TTF; I did not verify).

## 3. KXERCOTHOUM: what I could and could not find
Pages attempted (retrieval time = the "stored copy" time WebFetch printed):
- https://www.ercot.com/mktinfo/prices - **blocked** (permission not answered; not retried).
- https://www.ercot.com/content/cdr/html/hb_lz (opened; page "Last updated Dec 24, 2026 00:55:19"): HB_HOUSTON 5-min LMP **27.52**; one number, no history.
- https://www.ercot.com/content/cdr/html/real_time_spp (stored copy retrieved 2026-12-23 13:09Z; page updated Dec 23 07:02): HB_HOUSTON 15-min prices, **Dec 23 intervals 0015-0700 only (28 of 96)**: mean 22.30, min 16.25, max 27.81, sd 3.06 (script).
- https://callmepower.com/energy-markets/ercot-prices (stored copy 2026-12-23 22:51Z; page's own dates are internally inconsistent): Houston Hub Dec 21 RT 17.73 / DA 18.95; Dec 22 DA 17.75 (low 13.06, high 23.96); Dec 23 DA 15.81. No month-to-date average offered.
- https://www.ercot.com/files/docs/2026/12/17/ERCOT-Monthly-Operational-Overview-November-2026.pdf: no hub-level or December numbers. https://commercial.vistracorp.com/market-reports/ercot-weekly-market-update/ (dated Dec 14): no December prices. https://www.ice.com/products/62245667/... (ERCOT Houston forward expiry page): no Dec-26 price.

**Result: the month's average to date cannot be established.** Nothing opened covers Dec 1-20. Documented: 3 full-day values (Dec 21-23) of 15.8-18.95, i.e. below 20; one partial overnight RT (22.3). That is 3-4 days out of 24 elapsed (Dec 24 in progress) and does not carry the month.

Arithmetic that does not depend on missing data (model.out.txt): month needs sum of daily means > 31 x 20 = 620. After 23 complete days with month-to-date mean M, the remaining 8 days (Dec 24-31) must average R = (620 - 23M)/8: M=19 -> R>22.88; M=20 -> >20.00; M=21 -> >17.12; M=22 -> >14.25; M=24 -> >8.50. If the early-December mean was ~22+ the remaining days only need to hold roughly the Dec 21-23 documented level (~17); the market's 97% on >20 says it believes M is comfortably above 21. Whether that is right is **not testable from what I could open**.
Probability: an *assumed* grid (remaining-days average ~ Normal(17, sR), 17 = documented Dec 21-23 level, sR in 3/5/8 - dispersion NOT documented) gives P(>20) of .48-.49 at M=21, .64-.82 at M=22, .76-.97 at M=23; .16-.35 at M=20. Market 0.97 corresponds to M >= ~23 on this grid. Daily-dispersion evidence that I do have is only one day's range (page low-high 13.06-23.96 on Dec 22 DA; 28 intervals sd 3.06 on Dec 23), which does not give day-to-day dispersion.

Net edge/contract after taker fee (live 06:52Z book): 
- Buy YES @ .99 (100 lots): needs true P > .991; fee $0.0007/contract at size (1 cent at 1 lot). Edge <= 0 unless certain.
- Buy NO @ .04 (192 lots displayed = the .96 YES bid): needs P(avg <= 20) > ~.043 (192 lots) / .05 (1 lot). Prior-free edge = P(NO) - .043. With M unknown I cannot say P(NO) is above or below 4%. Quoted NO price is exactly the market's 4%.
- Maker fee is 0 on this series: a post-only NO bid at .03 or YES bid .97 is fee-free but needs a fill and the same unknown P. 
Capacity displayed: NO 192 lots at .04, YES 100 lots at .99.
**Verdict: untestable** (month-to-date average not found on a page I could open; the documented Dec 21-23 days lean slightly toward NO, which is a reason to find the Dec 1-20 numbers from ERCOT NP6-905-CD / the MIS download, not an edge).

## 4. KXTTFW
Level evidence (all secondary; no ICE Endex page opened):
- https://kalshi.com/markets/kxttfw/dutch-ttf-gas-weekly/kxttfw-24dec261359 (stored copy, retrieval time not printed): AI digest "The Dec. 24 quote was $72.37 per unit at 03:00 UTC"; ladder shown 70: .70, 72: .36, 74: .19 (a digest, not the settlement feed).
- https://oilprice.com/Latest-Energy-News/World-News/Europes-Gas-Price-Drops-Below-70-for-First-Time-Since-September.html (Dec 16, 2026, 8:30 AM CST): front-month TTF "$74 (69.075 euros) per MWh" after -3.6%.
- https://kalshi.com/markets/kxttfmon (stored copy 2026-12-14 14:15Z): digest cites -2.8% front-month move on Dec 11.
- Rejected: tradingeconomics.com article (dated 2025-12-31, EUR 28); tradingview TTFZ2026 page (35.07 EUR, no date; incompatible with the $74 on Dec 16 so stale); barchart TGZ26/TDZ26 empty; https://tradingeconomics.com/commodity/eu-natural-gas **blocked** (not retried). The ledger holds no TTF level (spreadmr-216 note; perps list has no TTF).
- Today's TTF front-month **settlement or last on an exchange page was not found**. Best available: ~$72.4 at 03:00Z vs strike 74.000 -> 1.63 away (ln 2.23%). Time to the 18:59:59Z read: 728 min from the 06:52Z quote check (960 min from the 03:00Z level).
- Early close: I did not find an ICE Endex Dec 24 schedule; whether the underlying stops trading before the 18:59:59Z read is **unverified** (if it does, the settling price is a stale last print, which narrows the effective horizon and the ladder's effective vol).

Consistency: rungs are monotone and consistent with a level near 71-72 (T74 mid .115, T76 ask .04, T78 ask .03), i.e. implied sigma ~1.9% to the read (interpolating the grid). Ladder is sane, not obviously off.
Sensitivity (zero-drift lognormal, horizon sigma assumed; documented single-day moves 2.8-3.6%): P(YES) = .013 / .069 / .133 / .186 / .229 / .289 for sigma 1 / 1.5 / 2 / 2.5 / 3 / 4%.
Net edge per contract after taker fee (1 cent min at 1 lot; $0.009 YES / $0.005 NO per contract at 100 lots), live book YES ask .15 x100, YES bid .08 x100 (NO ask .92 x100):
- Buy YES @ .15: -0.147 / -0.091 / -0.027 / +0.026 / +0.069 / +0.129 (same sigma order).
- Buy NO @ .92: +0.057 / +0.001 / -0.063 / -0.116 / -0.159 / -0.219.
Break-evens: YES needs P > .16; NO needs P(YES) < .07. Displayed capacity: 100 lots each side at the top (YES ask .15 x100, YES bid .08 x100); OI is 50.
The sign flips between sigma 1.5% and 2.5%, the whole plausible band, and I cannot document the intraday vol or the settlement feed. **Verdict: untestable / null.** The only candidate is NO if sigma <= ~1.5% over a stale-quote horizon (Christmas Eve), +0.001 to +0.057 per lot, 100 lots, and that depends on the unverified early close and a secondhand level.

## 5. What would change the verdict
- ERCOT: HB_HOUSTON NP6-905-CD 15-minute data for Dec 1-23 from the MIS (public download) -> M exactly; then R table above gives the answer and a day-to-day sd is directly estimable.
- TTF: a dated ICE Endex front-month settle/last for Dec 23/24, the Dec 24 close time, and the named settlement feed + candle convention (rules text points at a 4:59 PM ET candle).

## Numbers from memory instead of a file or page
- None used in the computations. In this note, the "1 cent minimum" taker fee follows from the stated formula ceil(0.07*C*P*(1-P)) at C=1 (script). Unverified background I did NOT rely on: ICE Endex's normal close of about 18:00 CET (I did not use it; the early-close time is marked unverified).
