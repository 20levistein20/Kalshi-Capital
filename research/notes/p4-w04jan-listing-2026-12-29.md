# P4 / CRACK-210: the W-04JAN listing centre against the day ladder and a drift model, with the earlier weeklies as the no-step control (2026-12-29 ~03:30Z)

Author: P4 quant subagent. Paper money, measurement only: **no edge claimed, no trade proposed**. Nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` or `research/ideas/` was edited. Public Kalshi read tools only (`get_market`); no account tool.
Script `research/notes/p4-w04jan-listing-2026-12-29.py`, output `.out.txt` (`python3 -I` from the repo root, deterministic; two runs agree). Ledger synced 03:09Z (tick 429, newest recorded frame 12-29 02:46Z). Every number below is in that output unless it names a tool call or URL.

## Method (fixed in the script header before any number)
- Interior rung: both sides quoted, mid in (0.04, 0.96). **Centre and sd = least-squares normal fit to the rung MIDS** (same estimator as `p4-k2-power-2026-12-27.py`); weekly needs >= 4 interior rungs, daily >= 3. No size filter (history frames have no sizes), so dust-size quotes count.
- Day ladder at a frame = the nearest-closing KXAAAGASD still open. `D = weekly centre - day centre`.
- **Drift model** = last settled AAA print (newest `panel.prints` daily print with settle ts <= the frame ts) + h x (mean 1-day change of the 4 previous weekly cycles over the same h-day lead). At the first frame: last print 12-28 = **3.3348** (also in `data/meta/settle_values.json`), h = 7 d, cycles 28DEC/21DEC/14DEC/07DEC changed -0.079/-1.097/-0.883/-0.394 c/day, mean **-0.613 c/day**, so the model centre is **3.2919**. `G = ladder centre - drift model`.
- Controls = every earlier weekly with a qualifying frame within +-1 h of the W-04JAN first-frame lead (156.98 h before close), same D and G recipe, no look-ahead. 12 of 19 qualify (reasons in the output). **11 of the 12 are hourly history frames (closing bid/ask of the hour); only W-28DEC is a recorded 30-minute frame.**

## Part 1 result

KXAAAGASW-27JAN04 opened 12-28 15:30Z; first recorded frame 12-28 16:00Z (lead 6.541 d, 6 interior rungs, which satisfies K2's "4 interior rungs"). 22 recorded frames; all 22 have >= 4 interior rungs.

| frame (Z) | lead d | centre | sd c | day ladder (D-29) centre | D c | drift model | G c | centre - last print c |
|---|---|---|---|---|---|---|---|---|
| 12-28 16:00 | 6.541 | 3.3374 | 4.08 | 3.3294 | **+0.79** | 3.2919 | **+4.55** | +0.26 |
| 12-28 16:29 | 6.520 | 3.3414 | 3.61 | 3.3289 | +1.24 | 3.2919 | +4.95 | +0.66 |
| 12-28 17:01 | 6.498 | 3.3372 | 3.60 | 3.3280 | +0.92 | 3.2919 | +4.53 | +0.24 |
| 12-28 17:31 | 6.477 | 3.3375 | 3.54 | 3.3268 | +1.07 | 3.2919 | +4.56 | +0.27 |
| 12-28 18:03 .. 19:36 | 6.455-6.390 | 3.3338 -> 3.3226 | 3.5-3.7 | none (< 3 interior) | n/a | 3.2919 | +4.20 -> +3.07 | -0.10 -> -1.22 |
| 12-28 20:07 | 6.369 | 3.3229 | 3.65 | 3.3236 | -0.07 | 3.2919 | +3.10 | -1.19 |
| 12-28 20:38 .. 12-29 02:15 | 6.347-6.113 | 3.3200 -> 3.3155 | 2.9-3.4 | none | n/a | 3.2919 | +2.81 -> +2.37 | -1.48 -> -1.93 |
| **12-29 02:46** | 6.092 | **3.3175** | 2.66 | none | n/a | 3.2919 | **+2.56** | -1.73 |

(All 22 rows are in the output; a day ladder with >= 3 interior rungs exists in only 5 of 22 frames, because D-29 prices collapse to its likely print within hours.)

- **D_w04 = +0.79c** at the first frame. Over the lead, to the newest frame that has a D (12-28 20:07Z, 152.9 h): **-0.87c** (to -0.07c). The ladder centre itself fell **1.99c** by 02:46Z (3.3374 -> 3.3175), so **G fell from +4.55c to +2.56c**; the drift model did not move (no new print since 12-28 14:20Z).
- **Normal D at this lead** (12 earlier weeklies, no step): mean **-3.34c, sd 5.71c, n 12** (min -13.91, max +8.42). W-04JAN's +0.79c is +4.13c above that mean = **+0.72 sd**. Wide window (+-6 h, a counted look): mean -3.91, sd 5.85, n 13, z +0.80. The only recorded-frame control, W-28DEC: D -0.39c.
- **Normal G** (centre minus the same drift model): mean **-0.58c, sd 7.23c, n 12** (min -12.50, max +10.75). The drift model does **not** shrink the noise (7.23c against D's 5.71c). W-04JAN's G = **+4.55c** is +0.63 sd of G, +0.80 of D's sd.
- **Above or below?** The listing centre sits **above** the carry-forward drift model by **4.55c** (2.56c now), about 0.6-0.8 of the normal sd: inside normal noise. The ladder at listing was simply flat on the last print (centre minus last print +0.26c, the control mean is -4.80c, sd 6.41c): it did not extrapolate the -0.61 c/day fall of the previous four weeks, while the model did.
- It is not new: G was positive at the listing frame in the last four controls (W-30NOV +3.62, W-07DEC +10.75, W-14DEC +7.28, W-28DEC +6.75c); the later half of the controls has mean G +3.09c (sd 6.94, n 6), the earlier half -4.24c. In a market whose fall is decelerating, a 4-week-mean drift overshoots, so the positive G is a property of the model in this regime, not a sign the ladder holds a tax step.
- Change over the lead, controls versus W-04JAN: D (152.9 vs 157.0 h) controls mean -0.86c sd 2.81c n 7, W-04JAN -0.87c (z 0.00); the centre/G over 157.0 -> 146.2 h controls mean -1.51c sd 3.37c n 12, W-04JAN -1.99c (z -0.14). Ordinary.
- Robustness of the first frame: other bands (0.10-0.90, 0.02-0.98) and spread <= 3c rungs only move D to +0.76..+1.00c and G to +4.46..+4.76c. The first frame is also the first quote 30 minutes after listing, and 8 of 21 rungs were not quoted both sides.
- Live cross-check (tool call, not ledger): `get_market KXAAAGASW-27JAN04-3.3400` at 2026-12-29T03:14:37Z shows yes bid 0.21 / ask 0.22 (sizes 2000 / 2050), against 0.50/0.52 at 12-28 16:00Z in the ledger: the ladder has moved down, consistent with the centre falling to about 3.32.

### What W-04JAN can and cannot say about the tax step
W-04JAN settles on the Mon 01-04 AAA print, day +1 after Ohio's 38.5c returns (Sun 01-03). `CRACK-210.md` gives the day-0/1 share f = 4-25%, i.e. **<= 0.33c** (its own table); the 12-27 follow-ups (`p4-tax-step-status-2026-12-27.md`) argue day +1 could be about half (0.66c). Either number is **far below the 5.7c control sd of D**, so neither the presence nor the absence of a step is expected, or detectable, in this ladder. If Georgia lapses 12-31 its step (1.19c at full pass-through, conditional) also falls inside this print window.
What the listing does give: **the bias at listing, +4.55c over the drift model, is ordinary for this regime (+0.6 sd; four of four recent controls positive)**. For W-11JAN (which carries about 50-100% of both steps, 0.66-1.33c) K2 is unchanged by this measurement: the noise on D_w11 - D_w04 is the 5.96c from `p4-k2-power-2026-12-27.md`, so W-11JAN D_w11 and G_w11 can only be recorded and compared with this table; a step would have to be above ~5c to show.

### W-11JAN
`KXAAAGASW-27JAN11` is **not in the ledger** (`engine.panel` over 3,000 history and 429 recorded frames: no event) and `get_market KXAAAGASW-27JAN11-3.3000` returned **HTTP 404** at 2026-12-29 ~03:13Z. W-04JAN opened 12-28 15:30Z (the day of the 12-28 print), so W-11JAN is expected to open about **Mon 01-04 ~15:30Z**. The frame needed is the first 30-minute frame at or after that (about 01-04 16:00Z, lead about 157 h) with >= 4 interior rungs, together with the open day ladder (D-05), the 01-04 print (settles 12:05-15:50Z in the ledger) and the four newest weekly cycles (W-04JAN, 28DEC, 21DEC, 14DEC) for G_w11.

## Part 2: legal status of the tax steps as of 2026-12-29 ~03:30Z
Every URL below was opened by me today through WebFetch, which answers from a **stored copy** of the page (retrieved_at shown). WebSearch gives no dates. "Verified" means a page I opened says it, not that nothing happened after it.

1. **Georgia 33.3c gasoline suspension (ends 11:59 pm Wed 12-30 under Executive Order 11.30.26.01): UNVERIFIED whether renewed or not, no renewal and no non-renewal announcement found.** Latest items opened: WEIS Radio, published 2026-12-28 12:25Z (https://weisradio.com/2026/12/28/georgia-gas-tax-rome-gadsden-prices; copy retrieved 12-28 19:22Z): "Gov. Brian Kemp could still extend the suspension. As of Monday, Dec. 28, WEIS found no further extension in the governor's published orders." Yahoo/Georgia, 2026-12-28 14:56Z (https://www.yahoo.com/news/politics/articles/georgias-gas-tax-suspension-set-145625468.html): "Georgia's gas tax suspension will end on Wednesday, Dec. 30" and no Kemp statement beyond October. Georgia DOR FAQ (https://dor.georgia.gov/2026-suspension-georgia-motor-fuel-taxes-faqs; undated, retrieved 12-28 11:28Z): newest item 11-30, end 12-30. A search for "Kemp executive order gas tax December 29" and one for the governor's press-release page found nothing after 11-30 (the press-release page fetch was blocked, not read). Kemp renewed on the expiry day before (11-30), so silence now is weak evidence either way.
2. **Ohio 38.5c holiday (ends Sat 2027-01-02, tax back Sun 01-03): no extension story found; base case expiry.** Opened: Yahoo/Ohio Capital (updated 2026-12-04 17:02Z; copy retrieved 12-07): DeWine "no plan to extend it"; a Senate Republican spokesman said it will expire Jan. 2 and the incoming lawmakers "could decide what comes next". Spectrum News 1 Columbus (2026-12-24 20:00 ET; copy retrieved 12-28 06:18Z): "the full 38.5 cent tax returns Sunday Jan. 3", no extension named. Motoring Chronicle (2026-12-04): no extension. I found no story dated after 12-24 on an extension, bill or order; the legislature went home 12-17 per `p4-tax-step-status-2026-12-27.md` (statenews.org, which I did not reopen today). VERIFIED only for "DeWine had no plan on 12-04" and "no extension in the 12-24 article"; a later extension is **UNVERIFIED-absent** (no story found).
3. **Utah reduced rate: VERIFIED to end 12-31.** KUTV, published 2026-12-26 (https://kutv.com/news/local/utah-gas-tax-set-to-rise-in-january-as-legislatures-six-month-cut-expires; copy retrieved 12-28 14:04Z): "the legislature's six-month tax cut is set to expire on Dec. 31"; the tax rises **3.6c, 31.9c -> 35.5c**; no extension mentioned. Size resolves the earlier 3.6-6c range to 3.6c for this source only (at 0.95% of US gasoline, about 0.03c of national).

## What I could not verify
- Whether Kemp will renew by 12-30 (nothing after 12-28 found); whether any Ohio action happened after 12-24 (search shows nothing, not a check); the wdtn/wkbn Ohio pages and the gov.georgia.gov press-release page could not be fetched.
- The drift model is my reading of "previous 4 weekly cycles at the same lead" (four weekly changes, h = 7 d); it adds noise rather than removing it (G sd 7.2c > D sd 5.7c), so G is a record, not a gate.
- 11 of 12 controls are hourly closing quotes with unknown size, W-04JAN is a 30-minute top of book; n = 12, with a trend regime that changed (G earlier half -4.2c, later half +3.1c); z-scores are rulers, not tests.
- AAA's national weights are not EIA's; 0.33c/0.66c are the idea's/follow-up's numbers, not measured.
