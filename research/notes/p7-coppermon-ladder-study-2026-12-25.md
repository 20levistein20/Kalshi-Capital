# P7: is the copper month-end ladder (KXCOPPERMON-26DEC3117) mispriced against the copper perp? (Quant P7, 2026-12-25, research only)

**Result: a null.** No taker edge: 0 of 873 rung-frames clear 3c after fee and half spread, and 0 clear 3c even after the fee alone. The best rung-frame is +0.5c after fee and half spread (+2.5c after the fee alone). Nothing is seated and nothing is claimed. `pods/`, `data/`, `engine/` untouched.

Code `research/notes/code/p7_coppermon_ladder_study.py` (stdlib only, `python3 -I` from the repo root, about 5 s). Output `research/notes/p7-coppermon-ladder-study-2026-12-25.out.txt`, byte-identical on two runs (PYTHONHASHSEED default and 7). Every number below is printed there unless tagged ASSUMED or CITED. The script header holds the protocol.

## What was computed (250 frames, 2026-12-19 23:36Z to 12-25 07:02Z; the event is in all of them)

1. **Horizon.** At the last frame the settle (12-31 22:00Z) is 158.95 h away. **63.95 h (40.2%) of that is closed hours** (perp closed until Sun 12-27 23:00Z), 95.0 h (59.8%) is trading. One reopen gap is priced once (rms 0.62% from 4 weekend closures in 30 days of hourly candles; the largest, 12-18 to 12-20 at -1.18%, is 91% of it). Total sd to the settle: 2.30% of price (2.21% from trading time, 0.36% from the gap).
2. **Realised vol** of the perp ref, open-only 30-min bars (closed and stale bars dropped, gap excluded): **0.2125** (178 returns, 3.75 days of continuous trading, mostly Mon-Wed; sampling error about 5%). Mid-based 0.2144; sdk "gap=time" 0.2107; last 96 bars 0.207. Hourly candles (trading hours only): last 96 closes 0.227, last 336 **0.309**, all 30 days 0.356. The vol sits in a wide band and the 14-day figure is 46% above the bar figure and outside the ±25% band.
3. **Ladder fit.** Fit on 3-7 usable rungs (mid 0.03-0.97, spreads 6-10c), 204 of 250 frames. Implied vol per open-year (gap variance removed) vs the bar vol: median **1.37 on live-ref frames, 1.21-1.23 on the frames after the 12-24 close** (last frame 0.256 vs 0.213; wall-clock implied 0.203). Against the 14-day candle vol the ratio is **0.83-0.85**, i.e. the ladder's vol sits between the two realised measures and does not decide anything.
4. **Centre offset vs the ref** (K+0.005 rule, `rule`; raw-K in brackets): full-fit median **+6.9 bp** (-2.3 bp raw) over 204 frames; +7.4 bp (-1.7) with the ref live; last frame **-4.4 bp** (-13.4 raw), ref 12.3 h old. Spread of the offset is wide (p10 -4 bp, p90 +17 bp). The sign of the offset depends on whether the 0.5c rounding is applied: this series does not repeat the "-6 to -15 bp on every close" of the daily ladders (LESSONS P7-01) once the rounding is taken out. At 0.17c of probability per bp at the money, 7 bp is about 1.2c of fair, below half the 4.5c half spread. Single-frame offsets are noisy: one frame at 12-24 09:36Z in the Thursday frozen-book window shows -104 bp with a 21c LOO error. The LOO fair reproduces the rung mid to a median 1.0c (1.05c live), so the ladder is internally consistent and the 6-10c spread is the only thing it is not.
5. **Taker economics** (fee `ceil(0.07 q p(1-p))` per order, q = min(100, ask size); edge = worst fair - ask - fee/contract - half spread; 3c bar). PRIMARY worst-of: vol x{0.75,1,1.25}, centre ref or ladder-fit (LOO), rounding rule. STRICT adds raw K, the 14-day candle vol, and the LOO's own (centre, vol).
   - PRIMARY: 873 rung-frames with an LOO fit, **0 above 3c** (all, live, stale, interior-only, ex-seed, 5.75 alone), 2 above 0 (best +0.49c, K5.27 YES, 12-24 02:26Z, an extrapolated-fit rung), mean -7.8c per contract. Frames with any passing rung: 0. Before the half spread: 0 above 3c, best +2.5c (K5.27, 12-22 01:54Z), 24 above 0.
   - STRICT: **0 above 0**, mean -14.3c.
   - Last frame (the quote the connector returned again at 07:23Z, unchanged for T5.51: 43/52): best side per rung is -5.8c to -12.6c after fee and half spread; the best-case rung (T5.75 buy NO) is -5.8c; the rest need a 87-300 bp centre error to reach +3c (more than 10 times the measured offset). 5.39 and 5.45 carry 500x506 / 506x500 sizes and 5.75 a 500x500 quote with 2.13 contracts of volume and open interest: seed quotes, not tested depth; counted separately and none passes.
   - Median spread 6c (half 3.0c), median fee at the ask 1.28c per contract: friction about 4.3c against any model-vs-mid gap of about 1c (model ref-centred fair minus mid: +1.0c median live, -1.8c median stale).
6. **Independence.** The 250 frames x about 4 rungs are one outcome: the event has not settled, so the number of independent resolved bets here is 0 (1 on 12-31). Frames with a live ref: 179, 5 days; 71 frames have a ref frozen at the last Thursday quote or earlier, so after the close a centre different from the ref is news since 12-24 18:44:59Z (CME closed 12-25), not a mispricing.

## Frozen forecast (written 2026-12-25 from the 07:02:43Z frame; score after 2026-12-31 22:00Z)

Inputs: perp ref **5.5125**, `ref_ts` **1798137899.95** (2026-12-24 18:44:59Z), 12.29 h old at the frame, perp closed. Driftless lognormal around the ref, no basis term, YES iff the unrounded settle is at least K + 0.005 (rule: value rounded to 2 dp, "above K"; confirmed in the connector's rules_secondary today). Vol 0.2125 over 95.0 trading hours plus one reopen gap, s = 0.0230 (band x0.75 / x1.25 on s).

| K | P(close > K) base | s x0.75 | s x1.25 | ladder mid at 07:02Z | ask |
|---|---|---|---|---|---|
| 5.33 | 0.9212 | 0.9707 | 0.8698 | 0.880 | 0.92 |
| 5.39 | 0.8229 | 0.8928 | 0.7691 | 0.780 | 0.83 |
| 5.45 | 0.6718 | 0.7257 | 0.6371 | 0.640 | 0.69 |
| 5.51 | 0.4875 | 0.4861 | 0.4880 | 0.475 | 0.52 |
| 5.57 | 0.3078 | 0.2537 | 0.3420 | 0.325 | 0.37 |
| 5.75 | 0.0297 | 0.0061 | 0.0651 | 0.070 | 0.10 |

All 40 strikes in `rules.json` (4.79-7.13) are in the `FROZEN_JSON` line of the output; its SHA-256 is `c21711d55c26ba23e6406bbafc5091a5c458bcac1255503e831fbb7d8397ec6d`. Score after the settle with Brier/log loss against `data/meta/settled.json`; it is one bet, not six. This forecast is not committed or registered by me.

## Assumed, not measured

- Closure schedule (weekly Fri 22:00Z to Sun 23:00Z, holiday 12-24 18:45Z to 12-27 23:00Z, none at 22:00-23:00Z, Thursday maintenance window not removed). The 12-24 closure comes from the perp's own flag and `next_open`; applying it to frames before 12-24 is a calendar assumption, not data.
- Gap variance from 4 weekends; the holiday closure is 76 h, longer than a weekend.
- The Pyth settle equals the perp ref up to the rounding; no basis term (the 12-22 note: undetermined, leaning zero). Pyth's behaviour at the 22:00Z daily-break minute on Dec 31 is unverified.
- The vol window: bars (0.21) vs the 14-day candles (0.31) disagree by 46%; the primary uses the bars as asked, STRICT includes the candles.
- Frames before 12-21 11:02Z (fewer than 24 bar returns) use the 14-day candle vol as sigma: affects only the pre-open weekend frames and the first hours after the 12-20 reopen; those frames mostly have fewer than 4 quoted rungs and so no LOO fit.

## Not reproduced / limits

- Settlement value is not in the ledger; this is not scored against outcomes.
- `ref_ts` exists only from the 12-25 01:58Z frame; older closed frames show an inferred (">=") or backfilled ("b", from a later frame with the identical frozen ref, display only) age. Live frames are labelled "L" without an age.
- Quote depth beyond the touch and the order book are not in the frames; size at the touch is 2-6 contracts on many sides, so q = 100 is not always executable.
- The `-6 to -15 bp` of LESSONS (daily ladders) was not re-derived; this study is the month-end series only.
- Engine cross-check: bar flags, the open-only realised vol and the taker fee are identical to `engine/` code (section 0 of the output).
- The working tree carries other agents' edits (`p7_copper_settle_basis.*`, `p7-settle-basis-corrected-2026-12-25.md`); not mine, not touched.

## What would change the conclusion

- A live ref after the 12-27 23:00Z reopen with a ladder that has not re-centred (a 60-300 bp gap is what the last frame's rungs would need to clear 3c); look again on the first live frames, not on the stale ones.
- Quotes with sizes that are real (not 500-lot seeds) and spreads of 2-3c or less: friction here is about 4.3c, so a 3c edge needs a fair 7c or more off the ask at today's quotes.
- A vol input that is shown to be right: the ladder's 0.26-0.29 per open-year is 1.2-1.4 times the bar vol and 0.85 times the 14-day vol; a settled month-end series (this is the first) or more closes would be needed to choose between them.
- A measured Pyth-vs-ref basis at 22:00Z larger than the 0.5c rounding term.
