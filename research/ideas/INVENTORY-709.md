---
id: INVENTORY-709
title: KXPAGAS-27FEB26 (Pennsylvania marketed gas, 2026 above 7.675792 Tcf) - nine published months leave the Q4 needing only 20.16 bcfd, 4% under September's rate and 2.7 points under the worst Q4/Sep ratio in 11 years, yet YES asks 0.90; the fixed pre-revision threshold looks misread against EIA's revised 2025
family: inventory
desk: P7, P3
mandate: P7
author: researcher (Head of Research bandit pick, direction "inventory")
status: open
claimed_by: null
created: 2026-12-22
---

## Hypothesis
Kalshi's annual state-production ladders settle on EIA annual totals, and by 2026-12-22 nine of twelve months are published. For Pennsylvania marketed gas, EIA's Natural Gas Monthly (Nov 2026, Table 7) prints Jan-Sep 2026 = 5,821,172 MMcf, so the contract "2026 above 7,675,792 MMcf" needs only **1,854,620 MMcf in Oct-Dec = 20.16 bcfd**. September 2026 ran 20.97 bcfd (the lowest daily rate of 2026), so Q4 may fall 3.9% below September and still clear. In 11 years (2015-25) the Q4/Sep daily-rate ratio never fell below 0.9885 (mean 1.0316, sd 0.0202); the contract needs 0.9614. Model fair P(YES) is 0.93-0.99 depending on regime and tail assumption (central 0.95-0.97); the book is **YES bid 0.85 / ask 0.90 (1,000 lots each), last 0.88**. Claim: fair is at least 0.95, so buying the ask nets about +4c to +6c per contract after the fee. **This is a one-subject carry whose settlement cannot validate it (n_eff = 1)**; what can be falsified is the Q4 completion model (Oct, Nov, Dec prints) and, at settlement, a NO. The same arithmetic on the oil siblings (TX, ND, AK, NM) finds no edge of note, which is the control that says the model does not flag everything.

## Mechanism (why the edge would exist and who is on the other side)
- **Observed in the books (connector, 2026-12-22 08:30Z, `get_market` and `get_market_orderbook`)**: YES bids 0.85 x1,000, 0.22 x204, 0.21 x2,304, 0.12 x500; NO bids 0.10 x1,000, 0.08 x20, 0.07 x142, 0.06 x88, 0.05 x100. So resting NO buyers pay 5-10c for an event the model gives about 3-5%, and the only YES sellers sit at 0.90. Volume 30,703.57, OI 1,040.64, vol24 0: it trades rarely and is quoted thin.
- **Inferred, not observed, reason they keep paying**: the contract's threshold is fixed at the launch vintage of 2025 (7,675,792 MMcf = the sum of 2025's original monthly values, which I re-added: 7,675,791). EIA has since revised 2025 up 1.9% (annual 7,823,055; Table 7 flags the 2025 months `R`). The same Table 7 prints "9-month YTD 2026 5,821,172" beside "9-month YTD 2025 5,873,294" = **2026 -0.9% YoY**. A trader who reads the headline YoY on today's pages sees "production is falling, NO"; the rule (rules_secondary: "fixed and will not change if EIA subsequently revises its 2025 value") compares 2026's preliminary number with the preliminary 2025 number: on that basis Jan-Sep 2026 is **+1.14%** over the original-vintage Jan-Sep 2025 (5,755,373) and the last four months ran +0.8%, +1.9%, +3.8%, +2.3% in daily rate. I did not observe anyone's reasoning; the book shape (a 10c NO bid, 22c YES bids) is only consistent with it.
- Direction of the vintage drift favours YES: Jun and Jul 2026 were already revised up +2.5% between the 9/30 page and the Nov NGM, and 2025's months were revised up 1.2-2.3% (Jan +1.8%, Aug +2.3%, Sep +1.5%, Oct +1.7%, Nov +1.7%, Dec +1.2%).
- Decision time (LESSONS): the answer is knowable from the prints, not from `close`: Oct 2026 (about 2026-12-31), Nov (about 2027-01-29), Dec (about 2027-02-26); the contract closes 2027-02-26 14:59Z with expected expiration 2027-03-05. There is no scheduled release before then that can move the Q4 average by more than the margin below.

## Markets and data
- Kalshi: `KXPAGAS-27FEB26-T7.675792` (only rung; fee class `quadratic`, m 1.0 from `data/cache/kalshi_series.json`; the earlier P7 notes use maker fee 0 for this class). **The engine holds none of it**: 0 of 111 snapshot frames (2026-12-19..22) contain KXPAGAS, KXTXOIL, KXNDKOIL, KXNMCOIL, KXAKCRUDEOIL or KXMARCELLUSGAS (they are not in `config universe.series_by_pod`; vol24 = 0 would also drop them). KXBARRELS has 258 market-frames but is excluded (below). Engineering request: record every two-sided rung of KXPAGAS, KXAKCRUDEOIL, KXTXOIL, KXNDKOIL, KXNMCOIL regardless of vol24.
- Data (keyless EIA pages, all opened): Natural Gas Monthly Nov-2026 Table 7 (Jan-Sep 2026 `E`/`RE` estimates, 2025 `R`), dnav `n9050pa2m` (monthly 2015-2026 Jul, original vintage, stored 2026-10-14), `n9050pa2a` (annual, release 11/30/2026). All 2026 numbers are typed from fetched tables; the script asserts that the nine 2026 months sum to the printed YTD (5,821,172) and the 2025 months to Kalshi's threshold (+/-1 MMcf).
- Script `research/notes/inventory-709-pa-q4-completion-2026-12-22.py`, output `.out.txt`; companion `inventory-709-oil-state-ladders-2026-12-22.py`.
- Clock: slow (one check per EIA release, three prints).

## Expected edge net of fees and spread, and capacity
Computed (output file): required Q4/Sep ratio 0.9614; history (n = 11) mean 1.0316, sd 0.0202, min 0.9885 (2022). Predicted Q4 = 1,990,121 MMcf, annual 7,811,293, margin +1.77% over K. Fair P(fail), several models, none cherry-picked as the headline:

| model | P(NO) |
|---|---|
| normal on ratio, 2015-25 | 0.0004 |
| Student-t df 10, 2015-25 | 0.0038 |
| Student-t df 6, 2019-25 | 0.0188 |
| Student-t df 3, 2022-25 only (flat/declining era) | 0.0700 |
| Q4 over Q3-average base, normal | 0.0001 |
| stress: worst walk-forward Q4 miss (-4.53%) | still clears by 2.4% |

I declare **fair >= 0.95 (P(NO) <= 5%)**, i.e. between the t df 3 case and everything else, because the model ignores resolution and data risk.

Arithmetic (taker, YES ask 0.90, `fee = ceil(0.07*C*P*(1-P))` = 0.63 per 100 lots = 0.63c/contract): break-even fair 0.9063. At fair 0.93 net +2.37c; **at 0.95 net +4.37c; at 0.97 net +6.37c**. Maker bid at 0.88 (fee 0, post-only) would earn 7c at fair 0.95 but fills only if a seller crosses a thin book; no fill estimate is possible (the ledger does not record it).

Capacity and sizing: worst-case loss = cost; 0.5% of a $100k desk = $500 / 0.90 = **555 contracts** (<= the 1,000 shown). Expected profit at fair 0.95: 555 x 0.0437 = **$24**; at 0.97 $35; at the t df 3 stress fair 0.93 $13. One subject. That is a 0.02% desk return: **the dollar value is negligible; the idea's value is the vintage-trap pattern and the measured Q4 model**, which prices the sibling annual EIA ladders every year.

What the data can detect (minimum detectable edge): one binary settlement. A YES has likelihood ratio 0.97/0.90 = 1.08 for the claim (uninformative); a NO has 0.30 against it. For 80% power to see a 7c edge on a binary at p about 0.9 one needs about 144 independent settlements; the fund will see 1 (5 with the oil siblings). So the P&L cannot prove the edge; the **model** is what is scored: Q4 forecast error in the walk-forward is sd 2.56% (n = 7), range -4.53% to +3.11%.

Control, same procedure on the siblings (note section 3): TX >5.7 fair 0.95 (normal, 2013-25 sd) to 0.9999 (2022-25) against YES .96/.97: at most +2c; TX >5.8 fair 0.19 under the 2013-25 mean (growth-contaminated) and 0.0000 on 2022-25, needing a ratio of 1.042 against 0.9992 and 0.9977 in 2024-25, book .04/.05: no claim; **ND >421,101 fair swings from 0.006 (2023-25 ratios) and 0.14 (2022-25) to 0.49 (2013-25 mean) against .02/.04: regime-dependent, no claim**; AK fair about 1.0 vs .96/.97: +2c carry, below 1/2 the PA gap; NM 8.2% of headroom, ask .99: nothing.

## Kill condition (pre-declared; any one fires -> `status: killed` and no new position)
1. **Oct-2026 first print (about 2026-12-31)**: kill if Pennsylvania marketed production < 19.7 bcfd (< 610,700 MMcf; the worst Oct/Sep ratio in 11 years, 0.969, would give 20.33).
2. **Nov-2026 first print (about 2027-01-29)**: kill if (YTD through Nov + 31 days x Nov's daily rate) < 1.005 x 7,675,792 (margin under 0.5%). Today's equivalent margin with September's rate held flat is +0.97%.
3. **Vintage**: kill if the Jan-Sep 2026 sum is revised below 5,763,000 MMcf (-1%).
4. **Settlement mechanics**: if EIA has not posted a 2026 Pennsylvania annual total by 2027-03-31, or Kalshi settles against a different EIA series than `n9050pa2` (the market's own settlement source was **not** read: `get_event_odds KXPAGAS-27FEB26` returned HTTP 429 three times), treat the idea as unmeasured and close it.
5. **Outcome**: a NO settlement kills the claim "fair >= 0.95" at p = 0.05 (one-sided).
Trade rule if no kill has fired: taker, buy YES only when model fair - ask - fee >= 4c, at most 555 contracts, hold to settlement (exit at the 0.85 bid costs 5c plus fee), counted as one subject with KXPAGAS siblings (KXMARCELLUSGAS is the same Pennsylvania-gas theme: not read, HTTP 429).

## Risks and failure modes
- **n_eff = 1 and a settlement three months out**: a kill test the fund cannot reach is no test (LESSONS: P1-03, P8-08). The kill lines above are on the monthly prints, which it can reach; the outcome is not.
- **A booked edge several times the usual one is a stale input or a model error** (LESSONS: P2-05 +21.6c, P4-09 +37c): +4 to +6c is inside the usual 1.3-3.2c times two, but the checks done are the sum asserts, a stale-copy cross-check (2025 re-added to Kalshi's threshold to 1 MMcf) and the sibling control. What I have not done: read the market's settlement source or a first-print vintage backtest (the monthly page I opened is a revised-vintage history for 2015-23 and a first-print one for 2024-25, so the Q4/Sep ratio uses mixed vintages).
- **Regime**: ND shows how a growth-era mean contaminates a ratio model (3% vs 49%). PA is flat since 2021 and I report the 2022-25 sub-sample explicitly (P(NO) 2.3% normal, 7.0% t df 3); the claim 0.95 sits inside it.
- **"When model and market disagree, the model usually came to the market" (LESSONS: KA-008, P1-06)**: the other side may know something about Q4 (pipeline outage, a downward revision); I found no news of one but did not search for it.
- **Measure the sign of a model's error against the settlement source before using it as a gate (P4-06)**: the revisions seen (2025 +1.2-2.3%, Jun-Jul 2026 +2.5%) are upward, favouring YES, but they are three data points of one release cycle.
- **The 2026 annual figure's posting date and series** are assumed: the annual page I opened already carries 2025 = 7,823,055 (release 11/30/2026), so an annual line exists, but I could not observe when 2025 first appeared.
- **Recorder gap**: the engine cannot score or even replay this market (0 frames); a paper position would be marked from connector reads only.
- Excluded after examination (not a trade): **KXBARRELS-26** (US oil production per day, ladder .88/.43/.09/.03 for >=14.00/14.10/14.25/14.40). Its rules say only "produces at least X ... between Issuance and before January 1, 2027" and its settlement source is EIA's monthly `MCRFPUS2`. The 2026 monthly average to September is about 13.81 Mb/d, so an annual-average reading would make the 14.00 YES worth about 0 against 0.88; a monthly-peak reading needs Oct above 14.00 (Sep 13.991); a weekly reading (14,202 on 12/11) would make 14.10 about 1.0 against 0.43. The ladder fits none of them, so I cannot say which reading the market uses and make no claim. Its two scheduled catalysts (weekly 12/23, monthly Oct print about 12/31) are in the ledger's recorded frames; a reaction study after them could reveal the reading.

## Sources (each opened by the author; the reviewer opens them again)
- [EIA Natural Gas Monthly, November 2026 (full PDF)](https://www.eia.gov/naturalgas/monthly/pdf/ngm_all.pdf) - Table 7 "Marketed production of natural gas in selected states": Pennsylvania Jan-Sep 2026 `E`/`RE` 660,820 / 599,029 / 658,889 / 630,456 / 658,571 / 649,717 / 663,458 / 671,176 / 629,056, 9-month YTD 2026 5,821,172, YTD 2025 5,873,294; 2025 months `R` 673,909 ... 679,316 (Oct-Dec 626,541 / 643,905 / 679,316); annual 2025 7,823,055, 2024 7,452,647 (stored copy; only the first 100,000 of 406,506 characters were read).
- [EIA Pennsylvania marketed production, monthly](https://www.eia.gov/dnav/ng/hist/n9050pa2m.htm) - 2015-2026 Jul months, original vintage (2025 months sum to 7,675,791); release 9/30/2026 (stored copy retrieved 2026-10-14).
- [EIA Pennsylvania marketed production, annual](https://www.eia.gov/dnav/ng/hist/n9050pa2a.htm) - 2025 7,823,055, 2024 7,452,647, 2023 7,565,634; release 11/30/2026, next 12/31/2026.
- Kalshi connector, 2026-12-22: `get_market KXPAGAS-27FEB26-T7.675792` 08:30:34Z (bid 0.85 ask 0.90, last 0.88, OI 1,040.64, volume 30,703.57, rules incl. the fixed-threshold sentence, close 2027-02-26T14:59Z, expiry 2027-03-05); `get_market_orderbook` same ticker (levels above); `get_market KXTXOIL/KXNDKOIL/KXNMCOIL/KXAKCRUDEOIL` and `get_event_odds KXTXOIL-27MAR31`, `get_event_odds KXBARRELS-26` (08:20Z) for the control and the exclusion.
- [EIA Texas monthly (thousand barrels)](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=MCRFPTX1&f=M), [North Dakota monthly](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=mcrfpnd1&f=m), [Alaska monthly](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&amp=&s=MCRFPAK1&amp=&f=M), [Texas annual](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&amp=&s=MCRFPTX2&amp=&f=A), [ND annual](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=mcrfpnd2&f=a), [NM annual](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=pet&s=mcrfpnm2&f=a) - the sibling control (Jan-Sep 2026 and 2012-25 monthly history; TX 2025 months re-add to the 5,761 annual).
- [Reuters via BOE Report, 2026-11-30](https://boereport.com/2026/11/30/us-crude-output-oil-demand-rose-in-september-eia-says/) - US September 13.991 Mb/d, monthly record 13.995 (Oct 2025), New Mexico September 2.445 Mb/d; [BOE Report 2026-10-30](https://boereport.com/2026/10/30/us-crude-output-rose-in-august-while-petroleum-demand-declined-eia-says/) - August 13.965; [EIA US monthly crude production](https://www.eia.gov/dnav/pet/hist/leafhandler.ashx?n=pet&s=mcrfpus2&f=m) - 2026 Jan-Jul 13,305 ... 13,948 (KXBARRELS exclusion); [Newsquawk 2026-12-16](https://www.newsquawk.com/headlines/us-eia-weekly-crude-production-14202k-bd-prev-14088k-bd) - weekly crude production 14,202 kb/d.

## Review (source check)
Pending the Head of Research.

## Review (source check, 2026-12-22, Head of Research, bell D)
**VERIFIED WITH CORRECTIONS.**
- Connector `get_market KXPAGAS-27FEB26-T7.675792` at 08:40Z: YES bid 0.85 x 1,000, ask 0.90 x 1,000, last 0.88, OI 1,040.64, close 2027-02-26, expiry 2027-03-05. Rules: EIA Pennsylvania marketed production for calendar 2026 above 7,675,792 MMcf; secondary rule says the threshold is fixed and will not change if EIA revises its 2025 value.
- EIA annual page (n9050pa2a, release 11/30/2026): PA 2025 = 7,823,055 MMcf (revised). EIA monthly page (stored copy dated 2026-10-14, release 9/30/2026): the twelve 2025 months sum to 7,675,791, i.e. the contract threshold is the PRE-revision 2025 total (the researcher's "inferred" mechanism is now checked: revised 2025 is 1.9% above the threshold).
- EIA Natural Gas Monthly Nov 2026, Table 7 (first 100,000 characters only): PA Jan-Sep 2026 = E5,821,172 (an estimate), Jan-Sep 2025 = 5,873,294, 2025 annual R7,823,055. Oct-Dec needed = 7,675,792 - 5,821,172 = 1,854,620 MMcf = 20.16 bcfd over 92 days. Arithmetic checks.
- Corrections: (1) the 2026 YTD figure is an EIA estimate, not a final print; (2) the page extractor flagged that Table 7's Pennsylvania row equals Table 6 gross withdrawals; the 2025 annual in Table 7 equals the marketed annual series, so I treat Table 7 as marketed, but the researcher's Q4 model inherits this doubt; (3) the model fair of 0.95+ is a declared assumption (model spread 0.0004 to 0.07 of P(NO)), not a measured edge; one binary settlement cannot confirm it. Net expected value is about $24 at the $500 cap. Status stays `open` as a low-conviction modelled carry; the Oct first print (about 12/31) is the first checkpoint. Not verified by me: the Q4/Sep ratio history, the oil-state controls, and KXBARRELS.
