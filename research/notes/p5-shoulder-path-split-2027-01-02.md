# P5 path split of the daily shoulder cell (HO-FUND-005), in sample only — 2027-01-02

Desk P5 (path and barrier), Sonnet quant. Question: does the path a rung took to reach its YES mid of 10-25c split the
pooled daily shoulder cell into a strong half and a weak half? Script `research/notes/code/p5_shoulder_path_split_2027_01_02.py`,
output `research/notes/p5-shoulder-path-split-2027-01-02.out.txt`. In-sample window only (markets closing on or after
2026-08-22; the readers' default). No hold-out reader was called, `data/` was not edited, no Kalshi tool was used.

## 1. Pre-registration (written before the first run of the script; nothing below is changed after results)

**What I had looked at before writing this.** (a) `scripts/cell.py` for the cell (the baseline, to have its pooled line to
reproduce: +7.85c, t 4.54, 90 close days, 12 losing); (b) one market record and the perp candle coverage per ticker (row
counts and first/last timestamps, no outcomes); (c) a unit check of each ladder's strike against its perp's candle close at
the same hour (ratio of strikes to perp/contract size at near-the-money rungs; no results, no feature). No feature has been
computed and no split has been scored.

**The cell.** The nine dailies KXAAAGASD, KXBRENTD, KXCOPPERD, KXDIESELD, KXGOLDD, KXNATGASD, KXSILVERD, KXTTFD, KXWTI;
buy NO; YES mid 10-25c (low inclusive); 0.5-1.5 h before the settle instant; spread at most 5c; `greater` rungs only; net
cents a contract after `engine.fees.kalshi_fee` on a 100 lot; held to settlement; nested rungs of one event are one bet
(the event's mean), events closing on one UTC day are one day (the mean of the day's event means). The observation frame of
an (series, event) is the newest `panel.history_frames` frame whose hours to the settle are inside the window: exactly
`scripts/cell.py` `collect` and `events_of`. These are Kalshi's hourly candle closes (closing best bid and ask of the hour,
sizes unknown), the same source as the cell's pooled row.

**The looks, and only these five:**
1. Baseline: the whole cell. Reproduced by my own event builder (rung-level rows with labels, rebuilt into events and
   days) and compared with `cell.study(...)["pool"]`. If the two differ I report by how much and stop the study there.
2. Feature A, Retraced: the same cell restricted to rungs with A = Retraced; mean per close day, t, close days, losing days,
   first/second half, and the bootstrap difference in means with Flat.
3. Feature A, Flat (the rest).
4. Feature B, Touched.
5. Feature B, Untouched.

**Feature A (retraced).** For an observation (one rung at its frame, time `ts`, YES mid `m0` = (yb+ya)/2) take the earlier
frames of the SAME market id in `panel.history_frames` (default, in-sample) with `ts-24h <= t < ts` and a valid two-sided
quote (0 < yb < ya < 1). Retraced = at least 2 such frames AND max YES mid over them >= 1.5 x `m0`; otherwise Flat. The 1.5
is fixed and is never changed. **Source of the earlier frames:** the task text says `panel.frames`; I use
`panel.history_frames` because the cell's observation frames are history (candle) frames and cell.py never mixes them with the
recorded frames (different quote basis: closing hourly quote against the tick's top of book). Recorded frames exist only from
2026-12-19 and would give the last 8 close days a different path definition. State it as a deviation.

**Feature B (touched).** The ladder's own underlying perp, hourly candles `panel.perp_candles(DATA)[ticker]` rows
`[ts_end, o, h, l, c, vol]`, only candles with `ts - 24h < ts_end < ts` (ts_end strictly before the frame: the last usable
candle ends at `ts - 1h`, so the candle whose end equals the frame is never used, per `roles/_COMMON.md` 'The perp index was
newer than the quotes'). Every rung in the cell is a `greater` rung (`strike.type == "greater"`, `strike.floor` = K) with YES
mid 10-25c, so K is above the money: an upper strike, and Touched = max candle high / cs >= K (underlying = perp price / cs).
A lower-strike case does not occur in this cell (cell.py drops any non-`greater` rung); the low is not used.
Perp per ladder (tickers as in `panel.perp_candles` keys and `config/fund.json` perps): KXWTI -> KXWTIFUTURE (cs 0.01),
KXBRENTD -> KXBRENTFUTURE (0.01), KXGOLDD -> KXGOLDPERP (0.001), KXSILVERD -> KXSILVERPERP (cs 0.1: the documented 0.01 fails
the scale check, ladder strike / (perp close / 0.01) = 0.100 at every matched near-the-money hour (10,916 of them, range
0.090-0.103); the perp price is in tens of dollars less, so 0.1), KXCOPPERD -> KXCOPPERPERP (1, strike / (close/1) = 1.00),
KXNATGASD -> KXHHGASFUTURE (0.1; "HHGAS" in the desk's wording), KXTTFD -> KXTTFFUTURE (0.01). **Excluded from B with no
usable unit mapping:** KXAAAGASD (AAA retail gasoline vs the RBOB perp: strike / RBOB ranges about 1.36-1.47, retail = wholesale
+ taxes and margin, not a unit) and KXDIESELD (its title is the AAA retail diesel price, `und` AAADSL, vs the diesel perp:
ratio 1.51-1.67). KXTTFD has no observation in the cell (0 events in the lead note) and its perp starts 2026-12-22, so it is
moot. **Coverage rule (fixed now, not tuned):** an observation is B-classified only if its perp's first held candle is at or
before `ts - 24h` AND at least 6 candles fall inside the window; otherwise it is left out of B (counted by reason) and is in
neither B half. Basis risk to state: the perp is a proxy for the ladder's settlement print (WTI strike / perp ratio spans
0.67-1.07 over all hours, a roll and session basis), so Touched is "the proxy reached K", not "the settlement source did".

**Rung-to-class assignment.** The class is a property of the rung. An event's net in a class is the mean of that class's
in-band rungs of the event (same band, spread and one-frame rule); a day's net is the mean of the class's event nets that
close that UTC day. An event with rungs in both classes appears in both.

**Statistics per row.** Mean per close day (cents), t = mean / (sd / sqrt(n)) over close days, n close days, losing days
(day net < 0), worst day, and the first-half / second-half means (each row's own close days in date order, first
`n // 2` against the rest, as `cell.py` halves). **Difference:** class 1 minus class 2, mean per close day, with a
bootstrap over close days: the union of cell close days is resampled with replacement 2000 times, seed 20270102
(`random.Random`), each resample's class means use the resampled days that have that class (a resample with no day in a class
is skipped and counted), 95% percentile interval. The difference is printed for A (Retraced - Flat) and B (Touched -
Untouched).

**The bar for a lead (one bar for all four rows):** the row's t >= 3.12 (the forward board's bar) on at least 20 close days,
a positive mean, AND the bootstrap interval of the difference between the two halves of its feature excludes 0 in the row's
favour. Anything else: **not told apart from the pooled cell**, said plainly. There is no other threshold, none is fitted
after seeing data, and "per half" means per path-class half (Retraced, Flat, Touched, Untouched), not per time half; the
time halves are reported for every row but never used as a bar. One look is not several: the five looks above are all; the
counts and the B-eligible denominator printed next to them are descriptive and are read against no bar.

**Leak check.** For every rung both features record the latest timestamp they used; the script prints
`max(feature ts - observation ts)` over all rows for A and for B (A strictly < 0 by construction, B < 0 by the candle
rule); both must be <= 0 or the script stops.

**Caveats carried from the cell:** hourly closing quotes (one quote an hour, nothing between), no size, in sample, one cell
that was itself picked out of 798 counted, the pool is 90 close days (A or B halves are smaller), and a lead here would
still only be a proposal for `forward.py`, never a seat or a hold-out claim.

## 2. Results (script run three times, output byte-identical, sha256 88880d09e089a1f5...c65a)

Money is cents a contract net of the taker fee, per close day; "d" is the close days in that half. First/second half is each
row's own close days in date order.

### Look 1, baseline: reproduces `cell.py` exactly
`python3 scripts/cell.py --series KXAAAGASD,KXBRENTD,KXCOPPERD,KXDIESELD,KXGOLDD,KXNATGASD,KXSILVERD,KXTTFD,KXWTI --band 10-25
--side no --h 0.5-1.5 --tried 798` pools **90 close days, 261 events, +7.85c, t 4.54, 12 losing, worst -81.12c, halves +8.26c /
+7.43c**. This script's own event builder (rung-level rows rebuilt into events and days) gives the same line to 1e-9 on every
field, and the script checks that itself ("baseline matches cell.py: YES"). 306 in-band rungs in 651 (series, event) frames;
KXTTFD has none.

### Looks 2-5

| row | close days | events | rungs | mean / close day | t | losing days | worst day | first half | second half |
|---|---|---|---|---|---|---|---|---|---|
| baseline (all rungs) | 90 | 261 | 306 | +7.85c | 4.54 | 12 | -81.12c | +8.26c (45 d) | +7.43c (45 d) |
| A Retraced | 85 | 242 | 285 | +9.19c | 6.74 | 11 | -44.75c | +8.64c (42 d) | +9.73c (43 d) |
| A Flat | 20 | 21 | 21 | +1.11c | 0.14 | 3 | -81.12c | +16.40c (10 d) | -14.17c (10 d) |
| B Touched | 45 | 85 | 93 | +4.08c | 1.11 | 8 | -86.85c | -3.61c (22 d) | +11.44c (23 d) |
| B Untouched | 6 | 7 | 9 | -0.70c | -0.04 | 1 | -78.24c | -15.40c (3 d) | +14.00c (3 d) |
| (denominator, B-classified rungs, not a look) | 49 | 92 | 102 | +4.67c | 1.35 | 8 | -86.85c | -2.34c (24 d) | +11.40c (25 d) |

Bootstrap of the difference in means per close day (2000 resamples of close days, seed 20270102, 95% percentile):
- **A: Retraced - Flat = +8.07c, interval [-5.56c, +24.95c]** (90 close days in the union; interval includes 0).
- **B: Touched - Untouched = +4.78c, interval [-16.39c, +40.00c]** (49 close days in the union; 1 of 2000 resamples skipped for
  an empty class; interval includes 0).

Leak check: max(latest feature ts - observation ts) = -3600 s for A and for B (both <= 0; the latest earlier frame and the
latest candle are one hour before the observation).

### Reading against the fixed bar
No row is a lead. A Retraced has t 6.74 on 85 close days but its difference from Flat has an interval that includes 0, so it
fails the second condition; A Flat (t 0.14), B Touched (t 1.11) and B Untouched (6 close days, under the 20 needed) fail the
first. **Verdict: not told apart from the pooled cell.**

## 3. What the split actually is (read this before reading the table as a path result)

The pre-registered cut does not divide the cell into two comparable halves, and I did not change it after seeing that:
- **A.** 285 of 306 rungs (93%) are Retraced: a rung that sits at YES 10-25c an hour before the settle almost always traded at
  1.5x that mid or more at some hour of the day before (a ladder's wing decays as the day runs out; that is the ladder's time
  decay, not a separate retrace event). Retraced is therefore "the cell minus 21 rungs", and its t 6.74 against the baseline's
  4.54 is mostly the cell losing the Flat class (20 close days, one of them the -81.12c day, halves +16.40c / -14.17c), not
  a separate finding. Flat is 20 close days, exactly the floor, and 3 of its 21 rungs have under 2 earlier frames.
- **B.** Only 102 of 306 rungs could be classified: the AAA gasoline and AAA diesel ladders have no unit mapping to a perp (68
  rungs) and the other 136 rungs fall in the months before the perp candle archive begins (WTI 2026-10-14, Brent and HH gas
  2026-11-16, copper 2026-10-06, gold and silver 2026-09-10; the window starts 2026-08-22), which is the pre-registered coverage
  rule. Of those 102, 93 are Touched (a 24 h perp high reaching an upper strike that is 10-25c out is the common case) and 9
  Untouched on 6 close days. B is a 49-close-day cell with a 6-day comparison class: the bootstrap interval runs from -16c to
  +40c.
- Because the classes are that lopsided, the test cannot say "no path effect", only that **this** cut (1.5x retrace, perp
  touch) does not pick a strong half out of this cell on 90 in-sample close days. A cut that splits the cell evenly (for
  instance a retrace size in tertiles, or the distance travelled in sigma) would be a different, new look with its own
  multiplicity; it was not run and is not proposed as a lead.

## 4. Caveats and what I could not do
- Hourly closing quotes only (one quote an hour, nothing between; a mid inside an hour is unknown), sizes unknown, taker fill at
  the closing best bid.
- In sample (markets closing on or after 2026-08-22), one cell that the lead scan picked out of 798 counted cells, so the
  baseline itself is selected; the split rows add four more looks on it.
- Feature A's earlier frames come from `panel.history_frames`, not `panel.frames` (deviation stated in section 1): the
  observations are history frames and the recorded frames have a different quote basis. Every row is therefore scored on
  hourly history quotes only.
- The perp is a proxy for the ladder's settlement print (WTI ladder strike / perp ratio spans 0.67-1.07 over the window, Brent 0.92-1.12,
  gold 0.95-1.02 at the matched hours), so Touched is "the proxy reached K". Silver's perp contract size is taken as 0.1 from
  the scale check (0.01 in the written spec fails it by a factor of 10); the B result for silver (23 Touched, 1 Untouched)
  rests on that reading and was not re-run with the other one.
- No unit mapping: KXAAAGASD and KXDIESELD (AAA retail prices; strike / perp ratio 1.36-1.47 and 1.51-1.67). KXTTFD has no
  rung in the cell, so its perp (from 2026-12-22) did not matter.
- Nothing was committed or pushed, nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/` or `tests/` was edited, no
  hold-out reader was called, and no Kalshi tool was used. `scripts/cell.py --no-write` and the script were the only runs.
