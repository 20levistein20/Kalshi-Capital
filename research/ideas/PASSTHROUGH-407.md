---
id: PASSTHROUGH-407
title: Can any level model (pass-through or trend) beat the AAA national ladders by more than the fee-plus-spread wall at 1-7 day horizons? REJECTED - the wall is 2.3c in the body and under 1c only in the tails; the ledger holds 5.5 days of ladder prices and 25 settled rungs, and a break-even centre bias needs about 1,150 weekly clusters to detect; one model-free forward test (ladder-centre bias on 11 Monday weeklies) is pre-declared and nothing is seated
family: passthrough
desk: P4
mandate: P4
author: "Head of Research subagent"
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
The binding problem of P4 is not the wholesale pass-through model. It is that the book's centre is sharper than any level model a desk can build, so the model-minus-book gap almost never exceeds the wall of taker fee plus half-spread. Claim (stated so it can fail): **there is a cell of the AAA national D/W/M ladders (a rung bucket, a horizon) where a level forecast, from RBOB/diesel pass-through or from the AAA print history alone, differs from the quote mid by more than the wall, with enough two-sided size to trade, and where that difference is measurable on the ledger before the competition ends.** Verdict: **no such cell can be demonstrated.** What is left is one model-free forward measurement (below), and no seat.

## Mechanism (why the edge would exist, and who is on the other side)
Candidate counterparty: the templated makers on the weekly and month-end ladders (displayed sizes 1,000-4,000 per level on mid rungs, `ybs`/`yas` in the 12-24 09:06Z frame), who would be quoting off the last AAA print plus a damped trend and not off the wholesale perps. **I could not show that they are stale.** What the data shows instead:
- the D ladders are sharp: probit sd 0.32-0.71c at 12-24 h and 0.37-0.53c at 6-12 h before close (D events in the ledger: gas 12-21 to 12-24, diesel 12-22 to 12-24, 3-10 frames each), against a one-day change sd of 1.0-1.4c for the print history (P4 notes) and against CRACK-208's finding that the closing ladder puts 0.875 on the realised half-cent bin;
- the weekly ladders carry sd 2.60c (gas, median of 129 frames from 12-21) and 3.23c (diesel); a naive trend-persistence rule on the 58-day print history has a 5-day rms error of 3.62c (gas) and 2.74c (diesel) (random walk 9.35c and 13.37c): the naive rule is no sharper than the ladder, even on a one-direction sample that suits it (0 of 51 seven-day windows positive in either series, `p4-aaa-history-2026-12-24/findings.md`);
- the only descriptive gap to a trend rule is diesel: the W-28 ladder centre sits 5.3-10.6c above its own 7-day trend extrapolation on all four days (12-21 to 12-24), i.e. the ladder prices about 0.49-0.74 of the trend (lambda in `passthrough_407_ceiling.out.txt`, part D). Gas lambda is not defined (the 7-day trend flattened to -0.25c/day after two up-days). This is one cluster (W-28) and is already the pre-registered 12-28 test in PASSTHROUGH-405 and the P4 notes (diesel print <= 4.90 supports persistence once). It is not a second observation.
So there is no "who keeps paying" that the ledger can identify: where it can be measured (D) the quotes are sharp, and where it cannot yet (W/M) there is no outcome to score.

## Markets and data (census, all from commands run; `research/notes/passthrough_407_census.out.txt`)
- AAA/diesel series in `data/snaps` (207 frames, 2026-12-19 23:36Z to 12-24 09:06Z): KXAAAGASD (72 rungs, 5 events, max vol24 178,539, two-sided in 25% of rung-frames, median spread 1c), KXAAAGASW (38 rungs, 2 events, vol24 108,373), KXDIESELD (56 rungs, 5 events, 55,862), KXDIESELW (27 rungs, 2 events, 41,436), KXAAAGASM (36,370), KXDIESELMON (30,911), KXDIESELMINY (30,603), KXAAAGASMAX (30,102 but two-sided in 2% of frames), KXAAAGASMINM (26,600), KXDIESELYE (22,725); 45 state `KXAAAGASCD` books (vol24 at most 3,364, spread median 10c); thin state MAX/MIN, EOYNJ, MTX (vol24 under 1,000).
- **Settled outcomes held by the ledger** (`data/meta/settled.json`): 25 AAA/diesel rungs on 6 events (gas D 12-22, 12-23; diesel D 12-21, 12-22, 12-23; diesel W 12-21). **Zero weekly gas events, no month-end event.** The only way to price-vs-outcome test a weekly is the first weekly, 12-28.
- **AAA print history**: 58 contiguous daily prints, 2026-10-27 to 12-23, gas and diesel (`p4-aaa-history-2026-12-24/*_prints.csv`, rebuilt by the P4 quant from connector `result` fields; I did not re-read them from Kalshi). That is 57 daily changes and about 8 independent weeks.
- **Wholesale overlap**: `data/cache/perp_candles.json` holds 221 hourly candles for KXRBOBFUTURE and KXDIESELFUTURE, 2026-12-10 16:00Z to 12-24 00:00Z; `perp_bars.json` has about 4 days of 30-min bars. The lag cannot be identified on 14 overlapping prints and two wholesale shocks (P4 note, section 3; PASSTHROUGH-406 reaches the same verdict on 119 EIA-era prints).
- **What I did not have**: price history of the ladders before 12-19, any weekly or monthly outcome, any holiday-week history (see Sources: EIA's weekly page was refused, so the holiday-week effect was not tested).
- Clock: slow (30 min).

## Expected edge net of fees and spread, and capacity (the wall, measured)
Fee per contract on a 100-lot, taker, `engine/fees.py` `ceil(0.07*C*P*(1-P))` to the cent, maker fee 0 on these series (flag `['k', 1.0, 0]`): P=0.01 0.07c, 0.03 0.21c, 0.05 0.34c, 0.10 0.63c, 0.25 1.32c, 0.50 1.75c, 0.90 0.63c, 0.97 0.21c.
Wall = (ask minus mid) + that fee, cheaper side, over 12,937 national rung-frames (`passthrough_407_wall.out.txt`; 6,389 or 49% have no two-sided quote at all):

| mid bucket | two-sided rung-frames | median wall | share wall <= 1.0c and ask size >= 100 |
|---|---|---|---|
| < 0.03 | 1,709 | 0.57c | 0.865 |
| 0.03-0.10 | 1,162 | 0.84c | 0.664 |
| 0.10-0.25 | 606 | 1.78c | 0 |
| 0.25-0.75 | 1,003 | 2.35c | 0 |
| 0.75-0.90 | 556 | 1.74c | 0 |
| 0.90-0.97 | 730 | 0.90c | 0.649 |
| > 0.97 | 782 | 0.57c | 0.967 |

- **Body**: a model must be right by 2.35c of probability at the centre rung. A centre shift b (cents) moves the centre rung by about 0.399 b / sd: at sd 1.6c, b = 1c is 25c; the break-even bias is b* = 0.0235 x 1.6c / 0.399 = **0.094c** (W, sd 1.6c), 0.024c (D, sd 0.4c), 0.177c (sd 3.0c). That is easy to pay and impossible to detect: with outcome noise equal to the ladder's own sd, 2 standard errors on b* need n = (2 x 0.399 / 0.0235)^2 = **1,154 independent clusters whatever sd is**; 41 clusters for 0.5c, 11 for 1.0c, 3 for 2.0c (`passthrough_407_ceiling.out.txt`, part C). A weekly cluster arrives once a week per product.
- **Tails**: wall under 1c, but 49% of all national rung-frames have no two-sided quote, and the far rungs are typically a lone 0.99 bid or 0.01 ask (see the 12-24 09:06Z W-28 rungs 3.30, 3.22-3.28 and 3.40-3.50), so the other side of a taker trade often does not exist (only 0.66 of the 0.03-0.10 bucket and 0.65 of the 0.90-0.97 bucket have both a wall <= 1c and an ask size >= 100); the carry is at most 1c on 99c at risk (P at 0.01-0.03, tick 0.01). MAKER-814 measured the same carry on the sub-penny series (0.7c per contract, rejected on capacity); the AAA 1c-tick wings were not separately sized there, but the same locked cap applies (next line).
- **Capacity** under the locked limits (`fund/risk.py`: worst-case loss <= 0.5% of pod capital per market, 1.5% per subject; pod $100,000 per FUND.md): $500 per market is 1,000 contracts at 0.50 or 1,667 at 0.30. At a net edge of 1c / 2c / 5c that is **$10 / $20 / $50 per market-event** (0.50 price). Displayed depth on the W-28 centre rungs is 2,000-3,000, so size is not the limit; the cap is. The one case that would pay is a real bias of 2c or more, which the sample cannot show.
- Net edge claimed: **none.** Gross edge per contract is +0.399 b/sd and the wall is 2.35c in the body; I cannot supply a b.

## Why rejected (read this)
1. **The cell that clears the wall is the one the data cannot measure.** The body (wall 2.35c) needs a centre bias of at least 0.09c, which nobody can see in the ledger's lifetime (about 1,150 clusters); the tails (wall under 1c) are 49% one-sided books and carry at most 1c against 99c.
2. **The ledger has 5.5 days of ladder prices, 6 settled events and no weekly gas settlement.** Price-vs-outcome tests have n = 3 independent dates on D (OVERREACT-838) and n = 1 on W.
3. **The model side loses to the book on precision.** The best naive rule in this sample (trend persistence, h = 5 days) has rms 3.62c gas / 2.74c diesel against ladder sd 2.60c / 3.23c, and it does so in a monotone-decline regime that flatters it. PASSTHROUGH-406's fitted pass-through (CV h = 7 error 10.0c; December 4.4c against the ladder's 3.07c) is worse. A noise trade on a body rung pays 2.35c for nothing; a model with error larger than the ladder's can only add noise trades.
4. **The idea families already open on these ladders (405 slew on the 12-28 print, 616 W-to-M bridge, 838 D width, 828 print-morning lump, CRACK-210 tax steps) are the right places to wait.** Nothing here is better than they are.
5. **Not tested (and why)**: a holiday-week effect (Christmas / New Year demand and posting). EIA's weekly retail-gasoline page was refused (see Sources), the one third-party table I could open shows only the Monday-before-Christmas level and year-on-year change, no weekly change or wholesale, and the ledger has no prior holiday week. The one in-ledger holiday precedent is Thanksgiving: AAA posted a normal print (gas -3.0c, -1.0c on 11-26, 11-27; OVERREACT-838 side result 1).

## Kill condition (pre-declared; also the only reopen condition)
Nothing is seated. One model-free forward measurement, the **ladder-centre bias test**, runs on data that arrive anyway:
- **Unit**: one Monday weekly date (KXAAAGASW and KXDIESELW of the same close, averaged within the date; never pooled across dates). First date 2026-12-28; 11 dates are 12-28, 01-04, 01-11, 01-18, 01-25, 02-01, 02-08, 02-15, 02-22, 03-01, 03-08.
- **Decision frame**: the first `data/snaps` frame at least 96 h before the 04:59Z close with a probit centre (rule and filters exactly as `passthrough_407_ceiling.py`, `fit`: two-sided rungs with spread <= 4c, mid 0.05-0.95, at least 3 rungs). Outcome: the connector's finalized `result` bracket midpoint for the Monday print (public `get_market` by exact ticker, not an account tool). Error e = print minus centre, in cents.
- **Reject-and-close on 2027-03-09 (11 dates scored)**: if |mean e| < 1.0c, or the 90% bootstrap interval over dates includes 0, the family is closed on the weekly ladders: no PASSTHROUGH bot is seated on W for model reasons. **Supported (and only then a seat discussion, at the sizes in the capacity line) if** |mean e| >= 1.0c, the interval excludes 0 and the sign is the same on at least 8 of 11 dates; then trade only that sign, body rungs only, and re-test on the next 11.
- **Early kill**: if after 5 dates the mean e is within +-0.5c with date sd under 2c, the 11-date test cannot reach 1.0c and it is stopped on that date.
- Expected result by the author: a null. The test exists to put a number on the one structural bias the ledger can actually score, not to find a trade. Do not read one date: W-28 is also 405's pre-registered cluster and carries no extra weight here.

## Risks and failure modes
- **LESSONS (P4-01..P4-04):** a bot that cannot see the live inputs trades 0 and teaches nothing; any seat on this idea must show its inputs non-empty on live ids first. Not a risk of this file (nothing is seated), but of whoever later reopens it.
- **LESSONS (CRO batch 2, P8-03):** "a realised gain on a position the code closed is unproven until the subject settles". P4-06's +$116.26 on two closed round trips (P4 notes, 12-23) is exactly that; it must not be read as a reopen signal for this idea.
- **LESSONS (P5-01):** a first-ever reading at several times the normal edge is a stale input; a centre bias of 1c is 25c of probability at the centre rung, which is why any apparent bias of that size should be checked against the fit before it is believed.
- **Measurement risks:** the probit fit on 3-5 rungs (collapsed fits inflate the apparent bias; the script uses the same rule every date); gas and diesel of one date are one cluster; the 96-h frame is about Thursday 05:00Z before the Monday close; dates 12-28 and 01-04 are holiday-week dates and are reported separately as well as pooled.
- **Part D (lambda)** uses prints published about 07:30-09:30Z as known from the next UTC day and a 7-day trend; frames between 00Z and 09Z use the print of two days earlier, which is conservative; four days of frames, one cluster. It is descriptive only.

## Sources (each opened by the author; the reviewer opens them again)
- [Gas Prices on Christmas by Year (usgasgauge.com)](https://usgasgauge.com/gas-prices/holidays/christmas) - opened with WebFetch on 2026-12-24. It lists the Monday-before-Christmas US regular gasoline price from EIA's weekly survey (e.g. $2.84 on 2025-12-22, -18c on a year earlier; $3.02 on 2024-12-23) and year-on-year changes only. **It contains no week-over-week or wholesale figure, so no conclusion in this file relies on it** other than "a holiday-week test needs weekly data the page does not give". The tool's answer is a summary, not the raw table.
- Refused, not retried (PROVENANCE_REQUIRED): `https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s=EMM_EPMR_PTE_NUS_DPG&f=W` (EIA weekly retail gasoline, the table that would test a holiday-week effect). A WebSearch for it returned other EIA pages that I did not open.
- Repo files read only (not web pages): `engine/fees.py` (fee formula and rounding), `fund/risk.py` lines 37-38 (0.5% per market, 1.5% per subject), `data/snaps` (207 frames), `data/meta/settled.json`, `data/cache/perp_candles.json`, `research/notes/p4-aaa-history-2026-12-24/` (prints and findings), `research/ideas/PASSTHROUGH-401, 402, 404, 405, 406`, `CRACK-208`, `OVERREACT-838`, `MAKER-814`, `pods/P4/NOTES.md`, `LESSONS.md` (tail).
- No Kalshi connector call was made by this author and no account tool was used.

## Reproduce
`python3 -W ignore -I research/notes/passthrough_407_census.py`, `passthrough_407_wall.py`, `passthrough_407_ceiling.py` from the repo root; outputs `research/notes/passthrough_407_*.out.txt` (re-run twice byte-identical apart from a deprecation warning that is suppressed). They read `data/` and the P4 print CSVs only.

## Review (source check, 2026-12-24)
VERIFIED WITH CORRECTIONS. Census and wall scripts re-run identically. The only web source (usgasgauge.com) is explicitly not relied on, and the holiday-week effect is untested because the EIA weekly page was refused; I did not retry it. The wall (median 2.35c mid 0.25-0.75; 0.57-0.90c only in the tails) comes from `engine/fees.py` plus the recorded books. Capacity figures used $100,000 from FUND.md, not `fund/pods.json`. Rejection stands. The registered model-free test (11 Monday weekly dates from 12-28, scored 2027-03-09) is the only reopen path and overlaps PASSTHROUGH-405's 12-28 test.
