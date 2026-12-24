# WTI daily settle moment and the Christmas calendar — 2026-12-24 (P1 trader requests 2 and 3, pods/P1/desk/2026-12-24.md)
Script `wti-settle-holiday-2026-12-24.py` (`python3 -I`, read-only), raw output `.out.txt`, hand-copied connector reads `.live.json` (get_market, get_perps_market, get_event_odds, all fetched 2026-12-24 13:28-13:31Z). Label key: **[RULE]** stated in rule text, **[FIELD]** stated in a connector field (not rule text), **[DATA]** inferred from recorded data, **[NOT FOUND]** in no source I opened. Paper only; nothing under data/ engine/ fund/ config/ scripts/ tests/ pods/ strategies/ edited. No account tool called.

## 1. Verbatim rule texts (get_market, 2026-12-24 ~13:29Z)
**KXWTI daily, `KXWTI-26DEC2418-T80.99`** (status active, close_time 2026-12-24T23:30:00Z, expected_expiration_time 2026-12-24T23:30:00Z)
- rules_primary: "If the daily settlement price for WTI crude oil(February 2027 contract) on December 24, 2026 is above 80.99 USD/Bbl, then the market resolves to Yes."
- rules_secondary: "Settlement is based on the nearest listed contract month, rolling forward to the next contract 2 business days before the current contract's last trading day. For example, if the May 2026 contract's last trading day is April 28, the active month switches from May → June 2 business days prior to the expiry date.\n\nThe settlement contract and corresponding month represent standard exchange symbology where contracts are named after their delivery month, not their expiration date.\n\nThe settlement value is rounded to the nearest 2 decimal places. If no data is published by the specified source agency for the specified time, then the most recently available published data will be used to resolve the market."
- Same texts on `KXWTI-26DEC2818-T80.99` with "December 28, 2026" (close 2026-12-28T23:30:00Z).

**KXWTIW weekly, `KXWTIW-26DEC2414-B80.50`** (active, close_time 2026-12-24T19:30:00Z)
- rules_primary: "If the daily settlement price for WTI crude oil(February 2027 contract) on December 24, 2026 is between 80.00-80.99 USD/Bbl, then the market resolves to Yes."
- rules_secondary: "The settlement value is rounded to the nearest 2 decimal places. If no data is published by the specified source agency for the specified time, then the most recently available published data will be used to resolve the market."

**KXWTIDIRY, `KXWTIDIRY-26DEC31H1430-T80`** (active, close_time 2026-12-31T19:30:00Z)
- title: "Will the price of WTI oil be above 80 on December 31, 2026 at 02:30 PM EST?"
- rules_primary: "If the settlement price of WTI Crude Oil on December 31, 2026 at 02:30 PM EST is above 80 USD/Bbl, then the market resolves to Yes."
- rules_secondary: "Settlement is based on the February 2027 contract released on December 31, 2026."

Brent ladders for comparison (`KXBRENTD-26DEC2417-T88`, `KXBRENTW-26DEC2417-T88.99`, `KXBRENTMON-26DEC3117-T89.99`, same text, dates differ): rules_primary "If the close price of the 1-minute candlestick for brent crude oil on December 24, 2026 at 5:00 PM EST is above 88 USD/Bbl, then the market resolves to Yes." rules_secondary "The settlement value is rounded to the nearest 2 decimal places. When confirming the settlement value, note the close price for the 1-minute candlestick at a given time is the price at the end of the immediately preceding one-minute interval. For example, the candlestick timestamped 4:59 PM reflects trading during 4:59:00 PM to 4:59:59 PM and closes at 5:00:00 PM. If no data is published by the specified source agency for the specified time, then the most recently available published data will be used to resolve the market."

get_event_odds (event block), the source field: KXWTI-26DEC2418 settlement_sources "ICE" (https://www.theice.com/products/213/WTI-Crude-Futures), strike_date 2026-12-24T23:30:00Z; KXWTIW-26DEC2414 "ICE" (same url), strike_date 2026-12-24T19:30:00Z; KXWTIDIRY-26DEC31H1430 "ICE" (https://www.theice.com/index), strike_date 2026-12-31T19:30:00Z.

## 2. Q1: what time does the KXWTI daily resolve on; does close differ from the settle moment?
| statement | label |
|---|---|
| The KXWTI daily rule text names a **date** (December 24, 2026) and a product ("daily settlement price ... February 2027 contract"), and **no clock time, no timezone** in rules_primary or rules_secondary. | **[RULE]** (searched both strings for AM/PM/ET/EST/UTC/":": none) |
| The KXWTIW weekly rule text also names **no time** (same sentence, bracket instead of "above"). Its 19:30Z appears only as close_time, expected_expiration_time and event strike_date. | **[RULE]** no time; **[FIELD]** 19:30Z |
| The only WTI rule text with a clock time is **KXWTIDIRY**: "on December 31, 2026 at 02:30 PM EST" (02:30 PM EST = 19:30Z; EST is UTC-5 on 12-31). It governs 12-31 only. | **[RULE]** |
| Source named for the daily: "ICE" (event settlement_sources); rule text says only "the specified source agency", unnamed. | **[FIELD]** |
| KXWTI daily close_time = expected_expiration_time = strike_date = **23:30Z** (18:30 ET). KXWTIW is 19:30Z on the same date, same "daily settlement price ... December 24" sentence. | **[FIELD]** |
| So the settle moment is **not stated** for the daily. 19:30Z (14:30 ET) as the ICE settle time is carried over from the KXWTIDIRY text and the weekly's close field; no text on the daily or weekly says it. The close field (23:30Z) is 4 h after 19:30Z and is **not** the settlement moment under the rule text (the rule says daily settlement price on the date). | **[NOT FOUND]** exact moment; the 19:30Z assumption is **[DATA]/convention**, not rule |
| If no data is published: "the most recently available published data will be used". | **[RULE]** |
| Early close / holiday / shortened session clause in any of the seven rule texts opened (KXWTI x2, KXWTIW, KXWTIDIRY, KXBRENTD, KXBRENTW, KXBRENTMON): none (word search: holiday, early close, christmas, closed, shortened: 0 hits). | **[RULE]** absent |

**Contradiction with the desk belief** "the daily's own rule text names no time; settle assumed 19:30Z from the KXWTIW/KXWTIDIRY text": first half confirmed. Second half is only half right: the KXWTIW **text** names no time either (19:30Z there is a field, not text); only KXWTIDIRY text names 14:30 ET, and for 12-31. The daily's 19:30Z settle is therefore an assumption from one product's wording plus a field, with no rule text behind it, and the daily's own close (23:30Z) is a different clock.

## 3. Q2: holiday calendar, Dec 24 / Dec 25 / the weekend after
| item | finding | label |
|---|---|---|
| WTI and Brent perps today | `schedule.is_open` true, `halt_sources` [], `next_close_ts` 1798137900 = **2026-12-24 18:45:00Z (13:45 ET)** on both KXWTIFUTURE and KXBRENTFUTURE; `next_open_ts` null; `next_pre_open_ts` null. | **[FIELD]** |
| Normal close for comparison | Bars/candles: ordinary weekday break about 22:00-23:00Z (engine open flag 0 for 1-3 half-hour bars: 12-21 21:30-22:30Z, 12-22 22:00-22:30Z, 12-23 22:00Z; WTI ref flat in them, Brent ref 1-2 values). Candle labels on normal weekdays run 0..22. So today's 18:45Z close is **3.25 h earlier** than the normal ~22:00Z break. | **[DATA]** |
| Reopen time after today's close | `next_open_ts` null: **not found**. | **[NOT FOUND]** |
| 12-25 (Christmas Day) perp status | Not in any field I opened (schedule only gives today's close). The P2 note `p2-holiday-halt-2026-12-24.md` §2 reports Kalshi's help page "What are perps trading hours" says Fri 12-25 closed, Thu 12-31 5pm ET, Fri 1-1 closed; that was read by P2 through WebFetch, **I did not open it**. | **[NOT FOUND]** by me; second-hand from P2 |
| Weekend 12-26/27 | No perp field for it. Last weekend (12-19 23:30Z to 12-20 22:00Z) = 46 bars with flag 0 and **1 distinct ref** on both perps; open flag 1 again from the 12-20 22:30Z slot (Sunday ~17:30 ET). Hourly candles: none on Sat 11-28, Sun 11-29, Sat 12-19, Sun 12-20. Expect the same on 12-26/27 with a Sunday 12-27 ~22:30Z reopen if 12-25 is also shut, but nothing recorded covers a Fri-closed-then-weekend block. | **[DATA]** for the ordinary weekend; the 12-25..27 block **[NOT FOUND]** |
| Past holiday analogue (Thanksgiving) | Candles (hourly, labels as stored, WTI and Brent identical): Wed 11-25 labels 0..22; **Thu 11-26 last label 20** (missing 9, 10 = the Thursday window, and 21, 22); **Fri 11-27 last label 20** (missing 21, 22); Mon 11-30 0..22. So Thanksgiving and the day after ended **2 h earlier** (20:00Z label vs 22:00Z), not closed. No Christmas candle yet (candle file ends 12-24 00:00Z). | **[DATA]** |
| Thursday maintenance window today (not a holiday) | Tape, 2-min: 08:02-09:58Z WTI 60 ticks, **1 distinct last**, spread 69.1 bps (vs 1.2-3.7 before), **28 distinct ref** (index kept moving); Brent 1 distinct last, 181.3 bps, 31 distinct ref. Open flag stayed **1** in every bar (bars 12-23 22:30Z..12-24 13:00Z are one run). `schedule` did not flag it. The open flag and `is_open` are therefore not a reliable closure signal. | **[DATA]** |
| Ladders on 12-24 | All dailies/weeklies run to their own close fields: KXWTIW 19:30Z, KXWTI 23:30Z, KXBRENTD/KXBRENTW 22:00Z (rule: "5:00 PM EST"). The WTI perp stops at 18:45Z: **45 min before the KXWTIW close/assumed 19:30Z settle and 4.75 h before the KXWTI close**; Brent perp stops 3.25 h before the 22:00Z Brent print. No ladder text gives a different 12-24 schedule. | **[FIELD]** closes; gap arithmetic **[DATA]** |
| Does ICE / the "daily settlement price" move earlier on 12-24? | **Not found.** Rule texts are silent; the ICE page was not opened (settlement_sources url only). Whether the venue's early close implies an earlier settlement window than 14:30 ET is unknown; if the settle stays at 14:30 ET (19:30Z) it falls after the perp's 18:45Z close. | **[NOT FOUND]** |
| Ladders for 12-25 / 12-26 / 12-27 | No KXWTI event for those dates in search_markets (page 1 of 217 results, partial) or in the 13:11Z snapshot (partial: drops vol24=0). Next KXWTI event: **KXWTI-26DEC2818 close 2026-12-28T23:30:00Z**. No KXBRENTD event after 12-24 in the Brent search (8 of 8 results, complete): next Brent print is KXBRENTMON 12-31. | **[DATA]** (absence in partial lists is not proof) |

## 4. Q3: markets listed and open now (search_markets 13:28Z + get_market; rung counts from the 13:11Z engine snapshot, which drops vol24=0 so counts are lower bounds)
| series | event | close_time (UTC) | ET | status | rungs seen (13:11Z frame) |
|---|---|---|---|---|---|
| KXWTI | KXWTI-26DEC2418 | 2026-12-24 23:30 | 18:30 Thu | active | 18 (get_event_odds page returned 12 of more) |
| KXWTI | KXWTI-26DEC2818 | 2026-12-28 23:30 | 18:30 Mon | active (T80.99 bid 0.40 ask 0.44, volume 0) | 4 |
| KXWTIW | KXWTIW-26DEC2414 | 2026-12-24 19:30 | 14:30 Thu | active | 8 |
| KXBRENTD | KXBRENTD-26DEC2417 | 2026-12-24 22:00 | 17:00 Thu | active | 11 |
| KXBRENTW | KXBRENTW-26DEC2417 | 2026-12-24 22:00 | 17:00 Thu | active | 8 |
| KXBRENTMON | KXBRENTMON-26DEC3117 | 2026-12-31 22:00 | 17:00 Thu | active | 9 |
Also open (not asked): KXWTIDIRY-26DEC31H1430 (12-31 19:30Z, 6 rungs), KXWTIH-26DEC2409 (12-24 14:00Z), KXWTITHRESHOLD-24DEC26 and KXBRENTTHRESHOLD-24DEC26 (12-24 22:00Z), KXWTI15M/KXBRENT15M (12-24 13:30Z), KXWTIMAX/MIN (12-31 19:30Z), KXWTIHIGHM/LOWM and KXBRENTHIGHM/LOWM (2027-01-01 04:59:59Z).

## 5. What would settle the open points
(a) A settled KXWTI value after today's print compared with the interpolated perp at 19:30Z vs at the early-close time (the p8-prereg-settle-2026-12-24 logger). (b) The ICE product page / CME holiday calendar for 12-24 and 12-25 (not opened; fetch tool refused ICE earlier per settlement-spec note). (c) Kalshi's help page on perps hours, first-hand. (d) `next_open_ts` once the 18:45Z close passes.

## Memory-worthy
None written (memory read-only for this run).
