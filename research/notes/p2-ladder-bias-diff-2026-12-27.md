# P2: is the WTI-minus-Brent ladder-centre bias difference a persistent, tradable signal? (pre-registered 2026-12-27)

Desk P2 quant. Paper money only; read-only on `data/`; no network; no Kalshi account tool called.
The PRE-REGISTRATION below was written BEFORE any centre, bias, persistence or P&L number was computed. Before writing it I
looked only at structure: series tickers, how many events and closes each series has, the close clock of each event, which
weekdays have events, and whether a print exists (listing, no values). Results are appended below the rule line
"=== RESULTS ===" and the prereg text above it is not edited afterwards (its sha256 is printed by the script).

## PRE-REGISTRATION

**Question.** Per close day, with bias(E) = 1e4 * (c(E) - P(E)) / P(E) in bp of price, where c(E) is the implied centre of
event E's ladder at the decision frame and P(E) its settlement print: is d = bias_Brent - bias_WTI a stable relative-value
signal? The strategy-free statistics are the mean, sd and t of d over close days, and its persistence (does yesterday's d
predict today's?). A trade test is run ONLY if persistence passes the bar.

**Series (checked in the panel).** WTI daily = `KXWTI` (event ids `K:KXWTI-26DECDDHH`), Brent daily = `KXBRENTD`. Strikes are
`greater` (YES iff print > floor). Weekly (`KXWTIW`, `KXBRENTW`) and monthly ladders are not used. Brent has no Friday events,
so pairs exist Monday to Thursday only.

**Data.** Two samples, never mixed and each reported on its own:
- HISTORY: `panel.history_frames` (hourly; yb/ya are the CLOSING bid and ask of the hour ending at ts; sizes 0; no perps), events
  from `panel.history_markets`, prints from `panel.prints`.
- RECORDED: `panel.frames(data)` (the 30-minute full frames, no fine frames), events found in those frames, prints from
  `panel.prints`, results from `panel.outcomes`.
History ends 2026-12-19 04:00Z and recorded frames start 2026-12-19 23:36Z, so no close day is in both.

**Centre.** For event E at frame t: rungs with yb and ya both present, ya >= yb and ya - yb <= 0.20 (a rung quoted wider
than 20c carries no information); mid = (yb+ya)/2; need >= 4 such rungs; make mid non-increasing in strike by
pool-adjacent-violators; c = strike where the pooled mid crosses 0.5 by linear interpolation; no extrapolation; if 0.5 is not
bracketed the event-day is dropped. The bias statistic scores the centre against the print and scores no rung, so it uses all
rungs. The count of rungs removed by the 20c filter is reported.

**Decision frame (ONE fixed horizon).** For each event, the last frame with ts <= T_ref - 90 min, where T_ref is the reference
time below; the frame must lie within 65 min of that target time or the event-day is dropped (stale). The ladder is read at that
frame only; nothing later than it is used by the bias or the signal.
- HISTORY cell **H-A**: T_ref = the event's `close` (all history WTI events used here close at 14:30 ET; the one 23:30Z WTI event
  has no Brent partner and drops out by itself). Because history frames are hourly, the realised lead before close is 90 min
  (WTI 18:30Z/19:30Z closes) or 120 min (Brent 21:00Z/22:00Z closes); the script prints the realised lead.
- RECORDED cell **R-literal**: T_ref = `close` for both (WTI 23:30Z, Brent 22:00Z), the literal "90 minutes before the close".
- RECORDED cell **R-settle**: T_ref = the settle clock, Brent = `close` (17:00 ET), WTI = 14:30 ET that day (19:30Z in EST), because
  the WTI daily has closed 23:30Z since the 12-18 event while its print is the 14:30 ET settle (NOTES.md, 12-25 and 12-26): at 22:00Z
  the print is probably public, so R-literal's WTI ladder may already know the answer. This is why R-literal and R-settle are both run.
  WTI regime split: closes at 14:30 ET until 2026-12-17 (HISTORY, cell H-A), at 18:30 ET from 2026-12-18 (RECORDED, cells
  R-*). The two regimes are not pooled. No day is excluded for its clock; each is placed in the cell where its clock belongs.

**Data-quality rules, all fixed now.**
1. Day = the date in the event id. A date with two events of one series (KXWTI 26NOV03 is one) is dropped.
2. Print check: for every rung of the event with a result in `panel.outcomes`, result must equal (print > floor). Any
   inconsistent rung, or a missing print, drops the event (reported by id; this is the audit for the bad Brent print noted 12-26).
3. A close day is a PAIR only if both events survive. d = bias_B - bias_W.
4. "Yesterday" = the previous pair-day with a calendar gap <= 4 days (covers Thursday to Monday); otherwise the day has no lag.

**Statistics, reported per cell.** n pair-days; mean, sd and t = mean / (sd/sqrt(n)) of d with one observation per close day
(the day is the cluster), plus a lag-1 Newey-West t for the mean; the same for bias_B and bias_W alone. PERSISTENCE: OLS of
d_t on d_{t-1} with intercept over pairs of consecutive pair-days: slope, HC1 t (n/(n-2)), n pairs, R2; reporting only: the share
of pairs where sign(d_t - mean) = sign(d_{t-1} - mean) and the slopes of the first and second half by date.

**Bar.** Persistence passes iff |t_HC1| >= 2 on >= 20 pairs in the cell. The trade test runs in a cell only if it passes. If no
cell passes, the verdict is a measured null and nothing further is computed beyond the descriptive tables above.

**Trade test (only if a cell passes).** One bet per close day. For day t, fit the expanding OLS of d_k on d_{k-1} on pairs
strictly before day t (need >= 10 pairs); predicted d_t = a + b * d_{t-1}; predicted > 0 means Brent's ladder is the overpriced one,
< 0 means WTI's. On that ladder, at the decision frame, take the rung whose strike is nearest the centre (centre recomputed leaving
that rung out, to score it leave-one-out) and BUY NO at its ask (1 - yb), hold to the result in `panel.outcomes`. Fee per contract
0.07 * p * (1 - p) with p the NO price. Net cents per contract = 100 * (payoff - p - fee). Report mean, t over days, hit rate and n
days. Bar for calling it tradable: mean >= 2c, t >= 2.5, n >= 15; anything less is not a seat.

**`tried`.** Counts every distinct (cell x test) I compute. Pre-registered: three cells x persistence = 3. Any variant added after seeing
results is added to the count and labelled EXPLORATORY.

**Not tested here (named so nobody reads them as tested):** bias against the perp ref and against a rolling mean of its own bias;
other horizons; other series; pairing both legs.

=== RESULTS ===

Script: `research/notes/p2_ladder_bias_diff_2026_12_27.py`; unedited output: `research/notes/p2-ladder-bias-diff-2026-12-27.out.txt`
(`python3 -I research/notes/p2_ladder_bias_diff_2026_12_27.py`, deterministic, read-only). The script printed the prereg hash
`52665536ae06ae66`, which matches the text above. Everything below is read from that output.

**VERDICT: measured null. Persistence of bias_Brent - bias_WTI is t -0.71 on 58 pairs (62 close days) in the only cell large enough to
test; the bar was |t| >= 2 on >= 20 pairs, so the trade test was not run and nothing is seated. `tried` = 4.**

### H-A (hourly history frames; WTI closes 14:30 ET; 2026-08-24 to 2026-12-17)
Decision frame = last hourly frame at least 90 min before close: realised lead 90 min for WTI, 120 min for Brent (hourly frames,
Brent closes on the hour; this is the horizon actually tested). Closing quotes of the hour, sizes unknown.
| | n days | mean (bp) | sd (bp) | t | NW lag-1 t |
|---|---|---|---|---|---|
| d = bias_B - bias_W | 62 | -8.44 | 77.60 | -0.86 | -0.92 |
| bias_B | 62 | -1.44 | 50.62 | -0.22 | -0.22 |
| bias_W | 62 | +7.00 | 62.89 | +0.88 | +0.96 |

Persistence, d_t on d_(t-1) (previous pair-day, gap <= 4 calendar days): n = 58 pairs, slope -0.093, HC1 t -0.71 (classic -0.71),
R2 0.009; the sign of d agrees with yesterday's in 27 of 58 pairs (a coin); half-sample slopes -0.113 and -0.074. The standard error of
the slope is about 0.13, so a persistence slope of roughly 0.26 or more would have been detected; anything smaller than that this sample
cannot rule out, but it would also be too small to trade against a 1-3c fee wall. EXPLORATORY (added after the first run, counted):
corr(bias_W, bias_B) = +0.08 on 62 days, i.e. the two ladders' centre errors are close to independent, which is why sd(d) (78 bp)
is about the root of the sum of squares of the two sd (51 and 63).
Neither ladder has a mean bias distinguishable from zero at this horizon (|t| < 1), so the first-order "Brent centre runs high"
premise is not there either.

### Recorded cells (R-literal, R-settle; WTI at 23:30Z / 18:30 ET, 2026-12-21 to 12-24)
Not testable, by data: the recorded sample holds only 4 close days with prints (12-21 to 12-24; the 12-28 and 12-29 events have none yet),
so the 20-pair bar cannot be reached by any rule. At 90 min before the close only 0-6 rungs of a 11-30 rung ladder have both a bid and
an ask (WTI 0-2 on every day, Brent 3-6), so the >= 4-rung rule leaves R-literal with WTI 0 / Brent 1 usable events and R-settle (WTI
referenced to the 14:30 ET settle) with WTI 4 / Brent 1 and ONE pair-day (12-22: bias_W -4.9, bias_B -24.6, d -19.7 bp). No statistic is
drawn from it.

### Not tested
Bias against the perp ref and against a rolling mean of own bias (no look-ahead-safe perp ref exists in hourly history frames, and the
bias difference itself is not persistent), other horizons, other series, a two-legged pair. The trade test was gated off by the bar, so
no P&L is reported; none is implied.

### Data problems found
1. Recorded daily ladders are one-sided early: 0-6 two-sided rungs 90 min before the close (above), so a recorded-frame study of the
   centre needs a one-sided-mid rule or a closer horizon; I did not add one after seeing this.
2. `KXWTI` has a duplicate date key: events `K:KXWTI-26NOV03` (no hour suffix) and the 11-03 hourly one; both dropped by the prereg rule
   (with their Brent partner left unpaired).
3. The 12-18 KXWTI event closes 23:30Z (18:30 ET) with no Brent partner (Brent has no Friday events); recorded WTI closes are 23:30Z while
   the print is the 14:30 ET settle, so a ladder read 90 min before the literal close is read after the print is probably public
   (this is why R-settle exists; unconfirmed, as in NOTES.md).
4. Print audit: every history and recorded event with a print has every rung result equal to (print > floor); 0 inconsistent. Three
   recorded events (12-28, 12-29) have no print yet.
5. History frames are hourly with closing quotes and no sizes, and carry no perps; Brent and WTI decision frames sit 120 and 90 min
   before their closes, not the same time.
