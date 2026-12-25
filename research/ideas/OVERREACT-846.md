---
id: OVERREACT-846
title: Fade-the-news-hour on the perp-less retail-fuel daily ladders (KXAAAGASD, KXDIESELD) scored on settled prints - REJECTED, the one-hour re-centres CONTINUE toward the print (slope +0.96, jackknife se 0.53, 7 settled events), so the fade loses 0 of 2; the opposite (follow) leg is an in-sample 2-bet observation registered for a dated forward test only
family: overreact
desk: P4
mandate: P4
author: Research subagent B
status: rejected
claimed_by: null
created: 2026-12-25
---

## Hypothesis
Original claim (the one tested): when a perp-less retail-fuel day-ahead ladder (KXAAAGASD gas, KXDIESELD diesel) re-centres by 0.5c or more within about one hour (a "news hour"), it has overshot, so a taker who buys the side against the move at the ATM rung and holds to settlement beats the fee. Equivalent statistic, with no trading rule: let `c_t` be the ladder centre at frame t, `m_t = c_t - c_{t-2 frames}` (about 60 min) and `R_t = print - c_t`. If the ladder is an efficient forecaster of the print, `R_t` is uncorrelated with `m_t` (the centre is a conditional mean, `m_t` is already in the information set). Overshoot means the slope b of R on m is negative, under-reaction means positive.

**Result: rejected as stated.** b = **+0.96** (n = 179 frames, **7 settled events**, delete-one-event jackknife se 0.53, 90% t-interval [-0.08, +2.00]); the fade made -15.9c per contract net on the 2 independent event-days that triggered (0 of 2 won). The sign is the opposite of the claim: after a one-hour re-centre the remaining distance to the print tends to have the same sign. That is **continuation** (under-reaction), not overshoot. It is an in-sample number on 7 events, so it is not an edge claim either; see Kill condition for the dated forward test of the follow leg.

## Mechanism (why the edge would exist and who is on the other side)
For the fade (rejected): the payer would be momentum-chasing retail takers who buy the side the last hour's move favours. The data say there is no such payer on these ladders: the ladders are slow, not jumpy (sd of the 60-minute centre move over 179 eligible frames is 0.17c; only 3 frames reach 0.5c), and a big re-centre is mostly the ladder converging on information it did not have at the open. Per event (script output): the centre error at the first frame (about 15 h before the 04:59Z close) was +1.89, -0.74, -1.05c (gas 12-22, 12-23, 12-24) and -0.38, +1.23, -1.14, -0.34c (diesel 12-21 to 12-24); at the last frame at least 90 minutes before close it was +0.01, -0.07, -0.03 and +0.01, +0.12, -0.43, 0.00c. So the day is a convergence from an anchored open to the print, and the early hours carry the moves.
For the follow leg (not tested to significance): the candidate payer is a slow maker who re-centres off the last AAA print plus a trend prior (the same candidate as OVERREACT-828) and lets his quote lag by part of the hour's news. That is stated so the forward kill can bite; nothing in `data/` identifies the quoter (no trade tape for these rungs), so it is **not observed**.

## Markets and data
- `KXAAAGASD-26DEC22/23/24` and `KXDIESELD-26DEC21/22/23/24` (the only events whose rungs are in `data/meta/settled.json`, so the print bracket is known from the ledger; each bracket is 0.5c wide and the bracket midpoint is the print used, error at most 0.25c). `data/snaps` frames (slow 30-min clock, 31-32 frames per event, listing opens about 15 h before the 04:59Z close). Excluded because no settled rung exists in the ledger: KXAAAGASD 12-20 and 12-21, KXDIESELD 12-20, KXAAAGASD 12-25 and KXDIESELD 12-25 (pending). I did not fetch AAA's pages, so 12-20/21 gas prints (quoted second-hand elsewhere in the repo) are not used.
- Fees: taker `ceil(0.07*C*P*(1-P))`, series fee flag `["k", 1.0, 0]`; maker 0 on these series, irrelevant to a hold-to-settle taker.
- Clock: slow (30 min) is enough to measure the hour; a trade would act on the next frame.

## Expected edge net of fees and spread, and capacity
Arithmetic printed by the script (C = 100): fee 1.75c per contract at P = 0.50, 1.68c at 0.60, 1.47c at 0.70, 1.12c at 0.80, 0.63c at 0.90; plus half the spread (the ATM rung was required to quote a spread of at most 4c). Realised, primary rule (first trigger of the event-day, ATM rung = the nearer-to-0.50 of the two rungs straddling the 0.5 crossing, ask, hold to settle):
- gas 12-22, trigger 12-21 16:39Z, centre +0.61c: fade bought NO at 0.22, net **-23.2c**; follow net +19.8c.
- diesel 12-23, trigger 12-22 14:11Z, centre -0.79c: fade bought YES at 0.08, net **-8.5c**; follow net +5.6c.
- Mean fade -15.9c, 90% bootstrap [-23.2, -8.5], 0 of 2 wins; follow +12.7c [+5.6, +19.8]. These are **2 independent bets** (the 12-21 17:10Z gas trigger is the same event); a binary ATM payoff has sd about 50c, so the minimum detectable mean (one-sided 5%, 80% power) is 88c at n = 2, 47c at n = 7, 23c at n = 30, and a 3c edge needs about 1,700 independent bets. Nothing about the sign of an edge can be read from these two trades; the slope across all 179 frames is the better-powered evidence, and it rejects the fade only at the weak level above.
- Capacity: the ATM rungs of these ladders show hundreds to thousands of lots, but the event-day count binds first: 2 triggers in 7 events (about 0.3 a day), one subject (AAA is one number). Not computed further, no claim.

## Kill condition (pre-declared)
The fade is dead now: the claim "after a 0.5c one-hour re-centre the print retraces it" is contradicted by a +0.96 slope with the fade at 0 of 2.
**Dated forward test of the opposite sign (registered, claims no edge, does not reopen the fade):** statistic = slope b of `R_t` on `m_t` (same definition, lag 2 frames, frames at least 90 min before close, centres on both frames, over all eligible frames) on every settled KXAAAGASD and KXDIESELD event from 12-26 on, jackknife over events, run with `python3 -I research/notes/overreact_846_newsday_fade.py` after `bash scripts/sync_data.sh` (the 7 events here are in-sample and are not counted). Dec 25 and Jan 1 are excluded as AAA holiday-posting days (publication not stated).
- **K1 (kill):** at 15 new events (about 2027-01-12 with both series) b_hat <= 0.20, or its jackknife one-sided 95% upper bound is below 0.30.
- **K2 (kill, trade leg):** triggered event-days only (first |m| >= 0.5c frame, follow side at the ask, hold to settle, fee both as above): mean net <= 0 after 8 triggered event-days, or net P&L < 0 at 2027-02-15 with at least 4 triggers.
- **Support:** b_hat - 1.645 se >= 0.30 at n >= 15 events **and** K2 clear; that releases a seat decision only, and the follow side requires a trigger that exists 2 days in 7 (about 2-3 bets a month), so the K2 sample can only be reached slowly. Hard stop 2027-02-15 whatever the result.

## Risks and failure modes
- **n = 7 events and 2 triggered bets** ("a kill test the fund cannot reach"): the primary slope has a 90% interval that touches zero (-0.08); the exploratory 8-cell table shows b between +0.27 and +1.17 in all eight cells (jackknife se 0.20-0.84), which is a shape, not eight tests. The slope is dominated by the first hours (b +0.6 to +1.2 at more than 8 h before close, +0.3 to +0.6 inside 8 h), i.e. it is partly the open being stale.
- **Bias direction:** frame noise in the interpolated centre enters `m_t` positively and `R_t` negatively, which biases b toward a fake overshoot; a positive b despite that is conservative, but it is reasoning, not a measured correction.
- **Print resolution:** the bracket midpoint carries up to 0.25c of error, the same size as the 0.5c trigger; it adds noise to R and does not bias b if independent of m.
- **Overlap with open ideas:** OVERREACT-826 (closing centre vs last print, drift test), -838 (early-lead width of the same ladders), -828 (W/M re-centre after the D close). This file adds the intraday-hour martingale-orthogonality test with outcomes on the D ladders; it does not replace them. LESSONS "the model usually came to the market" applies to any reading of the follow leg.
- **Look-ahead:** none in the trigger or entry (centres and asks at frame t and t-2 only); the print enters only the outcome and the slope's dependent variable. ATM rung selection uses frame t quotes only.
- **Untested here:** the Hormuz ladders (no settled rungs in the ledger; one week outcome public only via the connector, which returned HTTP 429 on my one attempt at a state-book event, not retried) and OPEC/EIA/SPR ladders (separate, already covered by the INVENTORY family and OVERREACT-814). No fade-the-news-day measurement is possible on them today.

## Measurement
- Script: `research/notes/overreact_846_newsday_fade.py` (read-only on `data/snaps` and `data/meta/settled.json`; `python3 -I` from the repo root). Output saved beside it: `research/notes/overreact_846_newsday_fade.out.txt`. The primary rule (threshold 0.5c, lag 2 frames, 90-minute exclusion, ATM = straddling rung, first trigger per day) was fixed in the script header before any outcome-conditioned number was printed; the 8-cell lag/time table and per-event convergence table are labelled exploratory in the script.
- Numbers quoted above, all from that output: 7 settled events (3 gas, 4 diesel), 205 frames with lag 2, 179 eligible; 3 trigger frames on 2 event-days; slope b +0.96, leave-one-event-out range +0.54 to +1.30; sd of m 0.167c, sd of R 0.481c; fee table as printed. A first version of the script rounded the fee to whole dollars and a rung-selection bug picked non-straddling rungs; both were fixed before the numbers above were produced, and the saved output is from the fixed script.

## Sources (each opened by the author; the reviewer opens them again)
- No external web page was opened for this idea. Data: `data/snaps/*/*.json.gz` (246 frames, 2026-12-19 23:36Z to 12-25 05:00Z) and `data/meta/settled.json` (78 settled rungs; 7 events with a complete bracket), both synced read-only. One Kalshi connector call (`get_event_odds KXAAAGASCDTX-26DEC23`) failed with HTTP 429 and was not retried; nothing from it is used.

## Review (source check, 2026-12-25)
VERIFIED. No external source cited; the evidence is the repo ledger (data/snaps, data/meta/settled.json). Re-ran the script: output is byte-identical to the saved .out.txt. n = 7 events and 2 independent fade bets: the rejection is by sign and sample size, not by power; the +0.96 slope has a 90% interval that includes 0 and is exploratory. The forward K1/K2 test of the follow leg is registered and claims no edge. Status stays rejected.
