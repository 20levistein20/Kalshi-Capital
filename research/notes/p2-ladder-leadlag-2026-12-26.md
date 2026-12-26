# P2 — do the WTI and Brent daily ladders price each other's news with a lag? (pre-registered, 2026-12-26)

Desk P2 (Energy spreads), paper money. Pre-registration: `p2-ladder-leadlag-2026-12-26.prereg.txt`. Script: `p2-ladder-leadlag-2026-12-26.py`; raw output: `p2-ladder-leadlag-2026-12-26.out.txt` (every number below is copied from it; a second run was byte-identical). Series KXWTI and KXBRENTD only. Nothing was tuned and no variant was added.

## Verdicts

| Test | Verdict | n days | Slope, origin (t HC1, R2 uncentered) | Slope, intercept (t HC1, R2) | Half-sample slopes, origin (1st / 2nd, n=22 each) | Half-sample slopes, intercept |
|---|---|---|---|---|---|---|
| **T1** Brent → WTI, x1 on 1h lag (primary) | **NO SIGNAL** | 44 | 0.016098 (t 0.0406, R2 0.000031) | -0.060775 (t -0.1601, R2 0.000448; intercept -0.001645) | -0.267640 / 1.514407 | -0.442366 / 1.556466 |
| **T2** WTI surprise → Brent (primary) | **NO SIGNAL** | 44 | -0.066194 (t -0.6571, R2 0.009227) | -0.061013 (t -0.6054, R2 0.007287; intercept 0.000122) | 0.025059 / -0.134675 | 0.016693 / -0.118511 |
| **Trade test** | **NOT RUN** (gated on a primary SIGNAL) | – | – | – | – | – |

Signal line (pre-registered): |t| ≥ 2.5, same slope sign in both halves (split at the median day, 2026-11-09), n ≥ 40 days. The pre-registration does not say which regression specification decides, so I fixed it before computing: SIGNAL needed both specifications to pass. Both fail on |t| (0.04 to 0.66, far under 2.5) and on half-sample signs: T1 flips sign between halves in both specs; T2 flips too. n = 44 ≥ 40, so the tests were testable; they are clean nulls, not "too small". Because the trade test is gated on a primary SIGNAL, it has no net cents, t or hit rate to report.

Reporting grid for T1 (not alternatives): 2h lag, n = 44: origin slope 0.087022 (t 0.3435, R2 0.001490), intercept slope 0.030355 (t 0.1176, R2 0.000183); 3h lag, n = 43: origin slope 0.104035 (t 0.4426, R2 0.002611), intercept slope 0.101944 (t 0.4474, R2 0.002574). Half-sample signs differ in both. Mean y (ln P_W/c_W) is -0.001616 with sd 0.009275, so on average the WTI ladder centre at t1 sits 0.1616% above the print (centre higher than print), small next to the 0.9275% sd; mean y2 for Brent is 0.000227 (sd 0.004426).

## Data used

- History frames (`history_frames`, hourly CLOSING bid/ask, sizes 0, no perps): 2191 frames loaded, all on the hour, first 2026-09-18 22:00Z, last 2026-12-19 04:00Z. Candle files start with closes on 2026-09-25, so earlier events have no frames.
- Events: 82 KXWTI and 64 KXBRENTD events in the history; 6 KXWTI and 5 KXBRENTD events from recorded frames (2026-12-19 on). Days with at least one event: 87 (2026-08-24 to 2026-12-29).
- **Eligible pair-days (one WTI event + one Brent event, clock established, settled, frames exist): 44**, from 2026-09-28 to 2026-12-17. T1 used 44 (1h, 2h) and 43 (3h: 2026-11-04 dropped, `B(t1-3h): 0.5 not bracketed`); T2 used 44. The decision-frame ladders had 5 to 14 (median 10) two-sided rungs in T1 and 4 to 15 (median 8) in T2.
- Days dropped before any test (43 of 87):
  - 19: no frames for the event (2026-08-24 to 2026-09-24, before the candle history starts).
  - 18: no KXBRENTD event that day. 17 are the Fridays 2026-08-28 … 2026-12-18 (my calendar reading: Brent has no daily event on Fridays here); the 18th is 2026-12-29, a future event.
  - 4: settle clock not established: 2026-12-21, 22, 23, 24, the recorded days (see below).
  - 1: duplicate events of one series: 2026-11-03 has `K:KXWTI-26NOV03` (75 rungs, exp 2026-11-04 15:00Z) and `K:KXWTI-26NOV0314` (40 rungs), same close and print. The pre-registration says one WTI event per day, so the day is dropped (my rule, set before computing).
  - 1: settlement print missing: 2026-12-28 (not settled yet).
- Weekdays with neither a KXWTI nor a KXBRENTD event: 2026-09-07, 2026-10-12, 2026-11-11, 2026-11-26, 2026-12-25.
- **Recorded-frame sample (reported separately): 0 usable days.** Recorded WTI/Brent pairs exist for 2026-12-21 to 2026-12-24 (4 pairs), and every one was dropped by the clock rule. 2026-12-28 and 2026-12-29 are unsettled. No regression was run on recorded frames; the history sample is the only one.

## Settle clocks, measured

From `close`, `exp` and outcome `ts` (ET = US Eastern, EDT until 2026-11-01 06:00Z):

- **KXBRENTD:** close = exp = 17:00 ET in every event: 21:00Z (38 events, 2026-08-24 to 2026-10-29) and 22:00Z (31 events, 2026-11-02 to 2026-12-28). Outcome `ts` minus close: min 2.0, median 61.5, max 180.9 minutes (n = 68). The venue settles about an hour after the close.
- **KXWTI:** close = exp = 14:30 ET for 80 events: 18:30Z (48, 2026-08-24 to 2026-10-30) and 19:30Z (32, 2026-11-02 to 2026-12-17), plus one event with close 19:30Z but exp ≠ close (the duplicate `K:KXWTI-26NOV03`). **From the 2026-12-18 event on, KXWTI closes at 23:30Z = 18:30 ET** (7 events, 2026-12-18 to 2026-12-29), which is after Brent's 22:00Z. Outcome `ts` minus close for WTI: min 5.7, p25 325.6, median 466.0, p75 615.5, max 4331.2 minutes (n = 86), so the outcome `ts` is when the engine learned the result, not a settle clock; only the `close`/`exp` fields give the clock.
- Consequence: for 2026-12-18 and the four recorded days, the WTI clock is not the pre-registered 14:30 ET, and the print's real publication time cannot be tied to the `close` field. The pre-registered rule is to drop such days, so they are dropped. If `close` were taken at face value, T2's window (W_settle+30min to B_settle-60min) would be empty for those days anyway.
- EXPLORATORY, no weight: at the frames around 14:30 ET, the 2026-12-22 and 12-23 WTI ladders show 0 two-sided rungs in the first frame after 14:30 ET (19:50Z, 19:49Z) versus 3 and 2 live rungs before. 12-18 and 12-21 still show 2 live of 4 two-sided after 14:30 ET, and 12-24 had none before or after. This is inconclusive about when the print is public.

## Limits

- 44 days, one regime (WTI at 14:30 ET), from 2026-09-28 to 2026-12-17. With 44 observations a null rules out only fairly large lead-lag effects; no power calculation was run.
- Quotes are hourly closing bid/ask only, nothing in between, sizes unknown (depth would have to be assumed), no perps in these frames. t1 is the last on-the-hour frame, which is about 2.5 hours before the WTI close (WTI closes at :30), so "t1-1h" is a full hour back and the lead-lag window is coarse.
- Ladder centres use only two-sided rungs (4 to 15 per ladder) and interpolate between strikes; the sd of x is 0.003229 for T1 at 1h.
- Nested rungs of one event are one bet; one pair per day.
- The recorded sample is empty because of the WTI clock change, so the fund has no out-of-sample days for this test yet. The clock change is itself a finding: from 2026-12-18 a WTI-then-Brent design (T2) cannot be run on KXWTI with this timing.
- A null is a valid result: no lead-lag was found, and the trade test was not run.
