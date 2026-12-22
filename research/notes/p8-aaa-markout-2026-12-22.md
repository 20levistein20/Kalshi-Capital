# P8 passive-quote markout on the AAA gasoline and diesel ladders — 2026-12-22 (research, read-only)

Author: researcher, desk P8. Everything below is printed by `research/notes/p8-aaa-markout-2026-12-22.py` (run `python3 -I research/notes/p8-aaa-markout-2026-12-22.py` from the repo root, about 4 s, deterministic, reads only `data/`, writes nothing); the exact output is `research/notes/p8-aaa-markout-2026-12-22.out.txt` (two runs compared with `cmp`: byte-identical). Paper only. Nothing under `data/ engine/ fund/ config/ scripts/ tests/` was edited, no network, no Kalshi connector or account tool was called, nothing was committed. Tags: unmarked numbers are script output; INFERENCE = my reading; [read] = read from a file.

## 0. Verdict

**Null, and negative on this sample. No cell of either verdict family clears the pre-registered bar, none is bankable, and the pooled markout is below zero at the mid and at the bid mark. Nothing here looks like edge, so I did not look for capacity beyond the numbers in section 5.**

- **Pooled, variant A (the pre-registered base).** 976 quote-sides posted, **133 fills, 1,136 contracts, 74 rung x frame-run clusters (87 event x frame), 11 events, 3 UTC dates.** M_mid **-2.34c per contract** (raw 95% CI -3.51 to -1.38 with rung x frame-run clusters; -3.60 to -1.21 with event x frame), M_bid **-4.35c** (-5.59 to -3.30; -5.71 to -3.14). The static edge at posting is +1.49c: the quotes earn about the half-spread they post and give back about 3.8c to the next-frame move. Maker fee is 0 on five series and 0.34c per contract on KXAAAGASM ($0.22 in all); it is already inside M_mid and M_bid. The taker fee for the exit leg is shown separately: 1.09c per contract on average at the 10-lot, per-fill rounding ($12.22 on 1,136 contracts), on top of the bid mark. In dollars at 10 lots: -$26.25 at the mid, -$48.85 at the bid mark, before the exit fee. Variant B (strictly through) -2.84c, variant C (two ticks inside) -3.26c, +2 frames -3.29c.
- **F1 (series x hours-to-close, 18 cells):** 12 cells have fills, **7 are testable (>= 5 clusters under both definitions), 0 pass, 0 bankable.** The earlier note's literal bar (adjusted lower bound > 0, any cluster count) passes exactly one cell: **KXDIESELMON >24h, 1 cluster, 1 fill, 10 contracts, +1.00c at the mid and 0.00c at the bid mark**, a zero-variance artefact; with the minimum-cluster rule written into the pre-registration it is "untestable". Nothing passes at the strict 24-cell level.
- **Best testable cells, honestly:** KXDIESELW 6-24h **+0.01c** (5 clusters under both, 5 fills, 39 contracts, 1 event, 1 UTC date; adjusted CI -1.00 to +1.96; at the bid mark -1.23c, adjusted -2.00 to -0.00) and KXAAAGASM >24h **-0.05c** net of its maker fee (7 / 6 clusters, 8 fills, 64 contracts, 1 event, 2 dates; adjusted -0.93 to +0.23; bid mark -1.11c, adjusted -1.97 to -0.39). A point estimate of zero at the mid and negative at the bid is not an edge. The worst testable cell is KXDIESELD 6-24h, **-2.98c** at the mid and -5.78c at the bid mark (12 / 22 clusters, 40 fills, 341 contracts; adjusted C1 interval -8.21 to -0.61).
- **Print window vs not (F2, 6 cells pooled over series):** print window **-4.57c** (raw -9.98 to +0.43; 9 fills, 71 contracts, 8 clusters, 3 events, 2 dates), non-print window **-2.22c** (-3.40 to -1.25; 124 fills, 66 / 79 clusters). All three print-window cells have 2 to 4 clusters and are untestable; the three non-print cells are testable and negative, and none passes. There is no sign that quoting inside the daily AAA print window is better than outside it; on 8 clusters it looks worse.
- **The premise that a daily AAA print shifts the whole ladder in one frame is not visible in this ledger.** I could not find the print in the 30-minute frames (section 3). The window I tested is the structural gap between the close and the next listing of the daily ladders (04:59Z to 13:00Z), identified from the `close` and `open` fields of the ledger itself, ex post. The gas and diesel ladders re-centre gradually (median |centre step| 0.00 to 0.17c per frame; largest 1.77c, on a 20c-wide newly listed weekly diesel ladder), and drift by -1.6 to +4.2c over the 14 hours after the new ladders list on 12-21.
- **Why it can still not be called a proof:** about 2.5 days, 3 UTC dates carrying fills, a recorder tape that holds 17% to 35% of volume on the four D/W series and 1.8% / 4.2% on KXAAAGASM / KXDIESELMON (so the M and MON cells are untestable by construction, not by the market), and 11 events. Every pooled row with at least 5 clusters is negative at the mid and at the bid mark; the only positive H1 point estimates are cells of 1 to 2 clusters and one 5-cluster cell at +0.01c. The size is a statement about this sample.

## 1. Pre-registration (written before any fill, markout or cell result was computed; frozen)

**What I had already looked at before writing this section, in the interest of honesty.** I read the three earlier notes and the P8 markout script. I then listed, from `data/snaps`, every event of the six series with its `close`, `exp`, `open`, `tick`, `fee` and `status` fields, and printed the frame-to-frame change of the ladder-implied median, of the sum of |change in mid| over live rungs, and of cumulative `vol` for the long-lived ladders (weekly, monthly), to look for the daily AAA print. I computed no fill, no markout and no per-cell number of the kind tested below. Anything about the print window that rests on that look is **identified ex post, from the same ledger**, and is labelled so.

**Question.** Does a post-only quote one tick inside the best bid (and the mirror on the ask) on the AAA gasoline and diesel ladders have a positive markout after the paper broker's fill rule, in any series x hours-to-close cell, or in any print-window x hours-to-close cell?

**Series (6).** KXAAAGASD, KXAAAGASW, KXAAAGASM, KXDIESELD, KXDIESELW, KXDIESELMON. Frames: all `data/snaps` frames (identical timestamps to `data/episodes` steps; the script asserts it). An interval is a pair of consecutive frames with gap <= 2,700 s.

**Tick.** Taken from each market's `tick` field; the script asserts it is 0.01 for every market of the six series, and prints the census of it.

**Quote universe at frame k (all variants).** Market of the six series, status active, not stale, `close` > frame ts, both `yb` and `ya` present, spread >= (offset + 1) ticks, mid in [0.05, 0.95] (same as the earlier P8 note, for comparability). Bid: YES bid at yb + offset ticks. Mirror: YES ask at ya - offset ticks (a NO bid). Hypothetical size 10 contracts per quote-side. Both sides of a rung are posted independently, as in the earlier note; at a spread of exactly 2 ticks (offset 1) both sides are at the same price, which one real maker could not rest at once; I count and report those fills and also report the subset with spread >= 3 ticks, where both sides are postable.

**Fill rule (copied from the earlier P8 note, `engine/broker.py` `_hits`, `process_resting`, `_queue_ahead`).** The order rests from frame k to frame k+1. A YES bid is hit by a print with side 'no' and yes-price <= L; the ask mirror by side 'yes' and yes-price >= S. Prints are the de-duplicated union over all steps with ts in (frame k, frame k+1]. Each print counts 50% (`config/fund.json` maker_print_fraction); an improving quote has 0 queue ahead; filled quantity is floor(min(10, 0.5 x sum of eligible print sizes)), >= 1 whole contract needed. Variants (all printed, no others): **A** = base (at or through, offset 1); **B** = strictly through, offset 1; **C** = at or through, offset 2 (spread >= 3 ticks). **The verdict is read on A**; B and C are robustness.

**Fees.** Maker fee from the market's own fee flag: `fee = ['k', M, maker01]`, `ceil(0.0175 x M x qty x p(1-p))` to the cent per fill when `maker01` = 1, else 0. By the census this is KXAAAGASM only. **M_mid is net of the maker fee** (so a KXAAAGASM cell cannot pass on a fee that is not paid). Taker fee for the exit leg is shown separately, never in M_mid: `ceil(0.07 x M x qty x p(1-p))` at the exit price (best bid of the token held at the mark frame), per fill, in cents per contract.

**Horizons.**
- **H1 (primary, verdict-bearing): next frame.** M_mid = mid at k+1 minus fill price (sign-flipped for an ask), net of maker fee. M_bid = ledger-style mark: best bid of the token held at k+1 minus fill price, minus maker fee (no bid: 0.9 x last of the token; none: unmarked). M_settle = settlement payout (`data/meta/settled.json`) minus fill price, only where the rung is in settled.json (3 AAA/diesel rungs). If the rung is gone at k+1 and in settled.json, the settlement value is its mark; if gone and not in settled.json the fill is counted and unmarked (unmarked counts printed).
- **H2 (descriptive): +2 frames.** Same, at k+2, only if the k+1 to k+2 gap is <= 2,700 s; a rung gone at k+2 is marked at settlement if known, else unmarked.
- **HE (descriptive): hold to the end of the window.** Mark = settlement payout if the rung is in settled.json; otherwise the mid at the last frame at or after k+1 at which the rung has a two-sided book (M_bid: best-bid mark at the last frame at or after k+1 at which the rung is listed). This is the last observed price in the ledger (2026-12-22 02:55Z at the latest); it is a proxy for the outcome only on rungs that have decided, not for live rungs. Not a settlement P&L; the count of fills marked at settlement versus last observation is printed.

**Buckets.**
- **Hours to close** at frame k, from the market's `close`: **>24 h; 6-24 h (inclusive); <6 h.**
- **Series x hours** = 6 x 3 = **18 cells (family F1).**
- **Print window.** The daily AAA print is not stated in the rules text or the ledger (earlier notes: "AAA's page states no update time"; "rules text gives no AAA hour"). I define the window by fields in the data, not by a price jump: the daily ladders (KXAAAGASD, KXDIESELD) close at `close` = 04:59Z and list at `open` = 13:00Z every day (the script derives both clock times from the data and asserts they are constant). **Print window (structural, F2) = an interval (t_k, t_k+1] that overlaps [04:59Z, 13:00Z] of the same UTC day.** Inference, labelled as such: the AAA print for date D is published after the date-D daily ladder closed and before the date-(D+1) ladder opens; the only ladders alive in that gap are weekly, monthly and diesel-monthly. This is identified from the `close`/`open` fields of the ledger itself, ex post (the fields were read from the 2026-12-19 to 12-22 ledger). Everything outside is **non-print window.** **Print-window x hours = 2 x 3 = 6 cells (family F2)**, pooled over series.
- **Narrow print window (descriptive only, identified ex post).** If the ladder look above shows a time of day at which the long-lived ladders step on both complete overnights (2026-12-20 and 2026-12-21), the interval containing that clock time is reported as a third, descriptive split with raw CIs only and no verdict. The script prints the evidence table (per interval: sum of |change in mid| over live two-sided rungs and volume change, for 04:00Z to 14:00Z), so the reader can check what I called a step.

**Unit of independence and clusters.** Two cluster definitions, both reported; a cell must pass under both.
- **C1 (primary, as instructed): rung x frame-run.** For each rung (market id) and variant, the set of intervals in which any quote-side of that rung filled; a frame-run is a maximal run of consecutive interval indices in that set; the cluster is (rung, run).
- **C2 (the earlier note's): event x frame**, the cluster is (event, k). C2 treats all rungs of a ladder at the same frame as one observation, which is the right unit if a ladder-wide jump hits every rung at once.
- Inference: cluster bootstrap resampling clusters with replacement, ratio estimator sum(qty x M) / sum(qty), numpy default_rng with a fixed seed per cell, 20,000 draws, percentile CIs. Reported: raw 95%, family-adjusted (Bonferroni, alpha = 0.05 / family size), and the 24-wide level (alpha = 0.05 / 24).

**Multiplicity.** Verdict-bearing cells: F1 = 18 (series x hours, variant A, H1), F2 = 6 (print window x hours, variant A, H1), **24 in all.** Bonferroni is applied within the family (F1 at 99.72%, F2 at 99.17%) and, as the strict statement, at 24 (99.79%). Everything else is descriptive with raw 95% CIs only and cannot support a verdict: H2 and HE cells (36), variants B and C (all cells), pooled rows, the narrow window, the spread >= 3 subset, the 0.10-0.90 subset, per-cell splits.

**Bar (copied from the earlier note, plus one rule I did not pre-register last time).**
1. A cell "has a positive markout" iff the family-adjusted CI lower bound on M_mid (H1, variant A) is > 0.
2. It is "bankable" only if the family-adjusted lower bound on M_bid (H1) is also > 0 (the ledger marks longs at the best bid).
3. Raw-only passes are listed as "not surviving".
4. **New, fixed now: a cell is testable only with >= 5 clusters under C1 and under C2.** A cell with fewer is printed "untestable" and cannot pass; a one-cluster bootstrap has zero variance (the earlier note's literal bar passed three such cells and had to label them afterwards).
5. A pass must hold under both C1 and C2.

**Exclusion rules (written now).** Dropped from the quote universe: markets outside the six series; inactive or stale markets; markets with `close` <= frame ts; one-sided books; spread < (offset + 1) ticks; mid outside [0.05, 0.95]; intervals with a gap > 2,700 s; the last frame (no next frame). Nothing is dropped after seeing a result. Fills whose only eligible prints were listed in a step before their window end are kept (the live broker would see them) and counted in a diagnostic, as in the earlier note.

**Counts reported per cell.** quote-sides posted, fills, filled contracts, clusters under C1 and C2, distinct events, distinct UTC dates, static edge (mid at k minus fill price), maker fee, exit taker fee, unmarked fills, settled fills. Also touch sizes (`ybs`, `yas`) at posting for filled quotes, and tape coverage (contracts in recorded prints against the change in `vol`).

**Census (descriptive).** Frames, rungs per frame, events, spread in ticks, two-sided share, two-sided with mid in [0.10, 0.90], two-sided with mid in [0.05, 0.95] and spread >= 2 ticks (the quote universe), by series.

**Limits stated in advance.** About 2.5 days (101 frames, 4 UTC dates, one weekend and one weekday), at most 6 daily-ladder events per series, a recorder tape that holds a minority of volume and exists only for markets the bots held, rested on or watched. A null here is a null on this sample, not a statement about the structure of the market.

## 2. Data census (script output; all frames, 2026-12-19 23:36Z to 2026-12-22 02:55Z)

- 101 frames; 100 gaps, 99 usable (<= 2,700 s); one 47-minute gap (12-21 01:03Z to 01:50Z) is dropped. **Tick: 0.01 on every one of the 4,720 listed rung-frames of the six series (asserted); status always active; no stale flag.** Fee flag `['k', 1.0, 0]` on five series, `['k', 1.0, 1]` (maker fee) on KXAAAGASM only; `data/cache/kalshi_series.json` says `quadratic` for five and `quadratic_with_maker_fees` for KXAAAGASM, category 'Economics' for all six.
- Daily ladders (KXAAAGASD, KXDIESELD): `close` 04:59Z and `open` 13:00Z every day (one distinct value each); `exp` is 15:00Z for gas and 08:30Z a week later for diesel. Settled rungs in `data/meta/settled.json` for these series: 3 (KXDIESELD-26DEC21 T5.020 and T5.025, KXDIESELW-26DEC21 T5.02).
- Census table (events, frames listed, rung-frames, rungs per frame, two-sided rung-frames and share, share of two-sided rung-frames at a 1-tick spread, spread mean / median / p90 in ticks, two-sided with mid in [0.10, 0.90] and its distinct events, quote-universe rung-frames and events):
```
series       events frames  rungf rungs/f 2sided   2s%   1c%    sprd mean/med/p90 (ticks, 2-sided)  2s & mid.10-.90  ev quote-univ rf  ev
KXAAAGASD         3     70    842    12.0    199  23.6  71.4                   2.14 / 1.0 / 5.0               63   2            53   2
KXAAAGASW         2     81    964    11.9    302  31.3  76.2                   1.51 / 1.0 / 3.0              152   2            64   2
KXAAAGASM         1    101    889     8.8    613  69.0  90.7                   1.14 / 1.0 / 1.0              202   1            57   1
KXDIESELD         3     70    639     9.1    190  29.7  48.4                  3.42 / 2.0 / 10.0               51   2            65   3
KXDIESELW         2     86    813     9.5    394  48.5  47.7                   2.68 / 2.0 / 4.0              203   2           165   2
KXDIESELMON       1    101    573     5.7    418  72.9  77.0                   1.27 / 1.0 / 2.0              191   1            96   1
ALL              12    101   4720           2116  44.8                                                       862               500
```

  Reading: **12 events** in all. Of 4,720 listed rung-frames 2,116 (44.8%) are two-sided; **862 are both two-sided and priced in [0.10, 0.90]** (18.3% of rung-frames), which is the only place a quote can earn anything; the quote universe (two-sided, spread >= 2 ticks, mid in [0.05, 0.95]) is 500 rung-frames, and 976 quote-sides were posted in variant A after the interval filter. The monthly ladders (KXAAAGASM, KXDIESELMON) are two-sided 69% and 73% of the time but sit at a 1-tick spread 91% and 77% of the time, so there is nothing inside to improve; the daily and weekly gas ladders are one-sided 69% to 76% of the time (decided tails).
- Two-sided, mid in [0.10, 0.90], by series and hours to close (rung-frames):
```
series          >24h   6-24h     <6h
KXAAAGASD          0      55       8
KXAAAGASW        124      28       0
KXAAAGASM        202       0       0
KXDIESELD          0      42       9
KXDIESELW        185      17       1
KXDIESELMON      191       0       0
```
  Note the daily ladders have 8 and 9 such rung-frames inside 6 h of close and none above 24 h (they live 16 h), so the ">24h" and "6-24h" cells are populated by different series.
- Tape coverage (recorded prints / change in cumulative `vol` over the same intervals):
```
  KXAAAGASD    tape     162385  vol change      730258  coverage   22.2%
  KXAAAGASW    tape      49391  vol change      284833  coverage   17.3%
  KXAAAGASM    tape        930  vol change       52408  coverage    1.8%
  KXDIESELD    tape      96326  vol change      274245  coverage   35.1%
  KXDIESELW    tape      22093  vol change      100152  coverage   22.1%
  KXDIESELMON  tape        398  vol change        9483  coverage    4.2%
```
- **Cross-check of the P4 census on its own window** (frames to 12-21 02:20Z, four series): 
```
cross-check of research/notes/p4-ladder-maker-economics-2026-12-21.md section 2 on its own window: 53 frames up to 12-21 02:20Z
  KXAAAGASD    rung-frames   419  two-sided   53 (12.6%)  two-sided with mid 0.15-0.85: 12
  KXAAAGASW    rung-frames   559  two-sided   86 (15.4%)  two-sided with mid 0.15-0.85: 36
  KXDIESELD    rung-frames   279  two-sided   85 (30.5%)  two-sided with mid 0.15-0.85: 9
  KXDIESELW    rung-frames   301  two-sided   83 (27.6%)  two-sided with mid 0.15-0.85: 24
  total rung-frames 1558, two-sided 307 (19.7%), in band 81; spreads (cents) of the in-band rung-frames: {1: 15, 2: 20, 3: 26, 4: 8, 5: 12} (5 = 5 or more).  P4 note: 1,558 / 19.7% / 81; 1c 15, 2c 20, 3c 26, 4c 8, 5c+ 12
```
  My census reproduces P4's section 2 exactly (1,558 rung-frames, 19.7% two-sided, 81 in-band, and the spread histogram 15 / 20 / 26 / 8 / 12).

**Exclusion rules (written before results, section 1):** markets outside the six series; inactive or stale; `close` <= frame ts; one-sided books; spread < 2 ticks (3 for variant C); mid outside [0.05, 0.95]; intervals with a gap > 2,700 s; the last frame. Nothing was dropped after seeing a result. Unmarked after the fill: 2 fills (13 contracts), both quotes posted on the last frame before a close, with the rung gone at the next frame and not in settled.json.

## 3. The daily AAA print: what the data show, and how the window was identified

- **What I looked for.** A frame at which the ladder centre jumps. Method (script, section "PRINT-WINDOW EVIDENCE"): for each interval the sum of |change in mid| over live two-sided rungs of the ladders that are alive overnight (weekly, monthly), their volume change, and the 0.5 crossing of each ladder (linear between adjacent two-sided rungs).
- **Result.** There is no step common to both full overnights (12-20 and 12-21). On 12-20 (weekly and monthly ladders alive) the summed gas |step| over live rungs is 0.5 to 21c per interval, largest at 12:49 to 13:19Z (21.0c), 08:15Z (15.5c) and 09:16Z (15.0c), none at a fixed clock time that 12-21 repeats; on 12-21 (only the monthlies alive) it is 0.0 to 1.5c for gas in every interval from 04:54Z to 13:05Z. The per-event centre steps:
```
ladder-centre steps (0.5 crossing between adjacent two-sided rungs, linear; cents per gallon), per interval and event, both ends defined
  KXAAAGASD    intervals   41  median |step| 0.034c  p90 0.160c  max 0.475c at 12-21 16:08Z
  KXAAAGASW    intervals   27  median |step| 0.167c  p90 0.433c  max 0.818c at 12-21 18:11Z
  KXAAAGASM    intervals   99  median |step| 0.000c  p90 0.182c  max 0.733c at 12-21 18:11Z
  KXDIESELD    intervals   54  median |step| 0.012c  p90 0.111c  max 0.320c at 12-21 14:36Z
  KXDIESELW    intervals   56  median |step| 0.034c  p90 0.416c  max 1.770c at 12-21 14:05Z
  KXDIESELMON  intervals   99  median |step| 0.054c  p90 0.213c  max 1.598c at 12-21 21:16Z
  ten largest centre steps across all events (cents/gal, interval start, event): 1.77 12-21 14:05Z KXDIESELW-26DEC28; 1.60 12-21 21:16Z KXDIESELMON-26DEC31; 0.82 12-21 18:11Z KXAAAGASW-26DEC28; 0.78 12-21 15:37Z KXAAAGASW-26DEC28; 0.73 12-21 18:11Z KXAAAGASM-26DEC31; 0.71 12-21 23:50Z KXDIESELW-26DEC28; 0.68 12-21 14:05Z KXAAAGASM-26DEC31; 0.66 12-20 03:09Z KXDIESELW-26DEC21; 0.55 12-20 02:39Z KXDIESELW-26DEC21; 0.55 12-21 13:35Z KXDIESELW-26DEC28

```
  The two largest steps (interval starts 12-21 14:05Z and 21:16Z, both outside the 04:59 to 13:00Z gap) are KXDIESELW-26DEC28 (20c-wide quotes around the centre and a changed rung set, checked in a scratch listing) and KXDIESELMON (two rungs re-priced +5c and +11c in one frame, a genuine one-frame jump but not at the gap). INFERENCE: the print is anticipated and priced mostly continuously, and a one-cent daily change in AAA is small against the 0.5 to 2c rung spacing, so the ladders mostly do not jump at 30-minute resolution; any jump inside a frame is invisible to this ledger.
- **Drift over each event's life** (two-sided centre, first to last defined frame):
```
ladder-centre drift over each event's life (first and last frame at which the centre is defined from two-sided rungs; cents per gallon)
  KXAAAGASD-26DEC21      centre defined in  17 frames; first 12-20 13:19Z 3.3380; last 12-21 00:01Z 3.3375; change -0.05c
  KXAAAGASD-26DEC22      centre defined in  28 frames; first 12-21 13:05Z 3.3336; last 12-22 02:55Z 3.3517; change +1.82c
  KXAAAGASM-26DEC31      centre defined in 101 frames; first 12-19 23:36Z 3.3394; last 12-22 02:55Z 3.3688; change +2.94c
  KXAAAGASW-26DEC21      centre defined in   9 frames; first 12-20 03:09Z 3.3369; last 12-20 21:58Z 3.3350; change -0.19c
  KXAAAGASW-26DEC28      centre defined in  23 frames; first 12-21 15:37Z 3.3253; last 12-22 02:55Z 3.3668; change +4.15c
  KXDIESELD-26DEC20      centre defined in   6 frames; first 12-20 01:07Z 5.0573; last 12-20 04:09Z 5.0575; change +0.02c
  KXDIESELD-26DEC21      centre defined in  28 frames; first 12-20 13:49Z 5.0263; last 12-21 04:54Z 5.0222; change -0.41c
  KXDIESELD-26DEC22      centre defined in  27 frames; first 12-21 13:05Z 5.0052; last 12-22 02:55Z 5.0169; change +1.17c
  KXDIESELMON-26DEC31    centre defined in 101 frames; first 12-19 23:36Z 4.8709; last 12-22 02:55Z 4.8791; change +0.82c
  KXDIESELW-26DEC21      centre defined in  30 frames; first 12-19 23:36Z 5.0265; last 12-20 14:20Z 5.0297; change +0.32c
  KXDIESELW-26DEC28      centre defined in  28 frames; first 12-21 13:05Z 4.9216; last 12-22 02:55Z 4.9060; change -1.56c
```
  The ladders re-centred upward after the new events listed on 12-21: +1.82c (gas D-22), +4.15c (gas W-28), +2.94c (gas M-31), +1.17c (diesel D-22) from 13:05Z to 02:55Z. INFERENCE: that is the move the ask-side quotes lose to (ask-side quotes -3.21c vs bid-side -1.11c at the mid).
- **How the window was identified (using only what could be known when I describe it).** Structural rule, fixed in the pre-registration before any markout: the daily ladders close at 04:59Z and list at 13:00Z (both read from the `close` and `open` fields), so the print for a given date is published in the gap if it is published after the date's daily ladder closes and before the next lists (INFERENCE from the P4 and P8 notes that the D ladder is decided before it closes and that no AAA hour is stated in the rules text; I have no source for the publication hour). **This identification is ex post: I read those fields from the same 2026-12-19 to 12-22 ledger, and I looked at the ladder-step table before writing the rule.** The interval-level label uses only the schedule (frame timestamps and the two clock times), no price, so it introduces no look-ahead into a fill. The "narrow 05:30Z" split in the pre-registration was conditional on the evidence showing a common step; it does not (the 05:10 to 05:41Z interval on 12-20 sums 5.5c against a 21c maximum), so it is printed for completeness only, 2 fills, not read.

## 4. Results (variant A is the verdict; every number printed in the .out.txt)

**F1: series x hours to close, variant A, next frame (H1).** Cents per contract, contract-weighted; M_mid and M_bid are net of the maker fee (0 except KXAAAGASM, `mkfee`); `exfee` = taker fee on the exit leg at the bid mark, not deducted; CIs: cluster bootstrap, 20,000 draws, raw 95% and the 18-cell family-adjusted 99.72% under C1 (rung x frame-run) and C2 (event x frame):
```
cell                   quotes fills ctrcts cl C1 cl C2  ev dt static mkfee | M_mid c/ctr raw95 (C1)         adj (C1)           adj (C2)           |   M_bid raw95 (C1)         adj (C1)           adj (C2)           |  exfee  unmk | settled n/ctr/mean
KXAAAGASD >24h              0     0   (no fills)
KXAAAGASD 6-24h           100    36    303    18    24   2  2  +1.28  0.00 |    -1.40 [  -3.10,  +0.12]  [  -4.00,  +0.86]  [  -4.56,  +1.54]  |   -3.56 [  -5.30,  -2.18]  [  -6.36,  -1.64]  [  -6.84,  -0.58]  |   1.05     0 | 0
KXAAAGASD <6h               4     3     30     2     2   1  2  +0.83  0.00 |    -3.50 [ -11.50,  +0.50]  [ -11.50,  +0.50]  [ -11.50,  +0.50]  |   -4.00 [ -12.00,  +0.00]  [ -12.00,  +0.00]  [ -12.00,  +0.00]  |   1.63     0 | 0  untestable(<5 cl)
KXAAAGASW >24h             78     8     80     7     6   2  3  +0.06  0.00 |    -1.63 [  -2.57,  -0.56]  [  -3.14,  +0.07]  [  -4.00,  +0.50]  |   -2.75 [  -3.88,  -1.43]  [  -4.43,  -0.68]  [  -5.00,  -0.50]  |   1.52     0 | 0
KXAAAGASW 6-24h            40     6     47     5     5   1  1  +0.43  0.00 |    -3.84 [  -9.75,  +0.09]  [ -12.59,  +0.95]  [ -12.59,  +0.95]  |   -4.74 [ -11.20,  -0.59]  [ -14.55,  -0.10]  [ -14.55,  -0.10]  |   1.04     0 | 0
KXAAAGASW <6h               2     2     13     1     1   1  1  +0.50  0.00 |      n/a                                                          |     n/a                                                          |    nan     2 | 0  untestable(<5 cl)
KXAAAGASM >24h            110     8     64     7     6   1  2  +0.29  0.34 |    -0.05 [  -0.52,  +0.20]  [  -0.93,  +0.23]  [  -0.68,  +0.24]  |   -1.11 [  -1.61,  -0.65]  [  -1.97,  -0.39]  [  -1.37,  -0.56]  |   1.17     0 | 0
KXAAAGASM 6-24h             0     0   (no fills)
KXAAAGASM <6h               0     0   (no fills)
KXDIESELD >24h              0     0   (no fills)
KXDIESELD 6-24h           102    40    341    12    22   2  2  +2.45  0.00 |    -2.98 [  -6.86,  -1.13]  [  -8.21,  -0.61]  [  -7.75,  +0.23]  |   -5.78 [ -10.44,  -3.58]  [ -12.12,  -2.92]  [ -11.13,  -2.13]  |   0.92     0 | 4/34/-18.82
KXDIESELD <6h              26     4     36     4     4   3  2  +2.92  0.00 |    -8.75 [ -21.50,  -0.31]  [ -27.50,  +0.00]  [ -27.50,  +0.00]  |  -10.44 [ -25.00,  -1.00]  [ -32.00,  -1.00]  [ -32.00,  -1.00]  |   0.58     0 | 1/10/-6.00  untestable(<5 cl)
KXDIESELW >24h            258    18    153    13     9   1  2  +1.61  0.00 |    -2.13 [  -4.20,  -0.16]  [  -5.23,  +0.63]  [  -6.59,  +0.22]  |   -4.10 [  -6.19,  -1.98]  [  -7.35,  -1.03]  [  -7.53,  -1.18]  |   1.42     0 | 0
KXDIESELW 6-24h            58     5     39     5     5   1  1  +0.47  0.00 |    +0.01 [  -0.96,  +1.37]  [  -1.00,  +1.96]  [  -1.00,  +1.96]  |   -1.23 [  -1.95,  -0.27]  [  -2.00,  -0.00]  [  -2.00,  -0.00]  |   0.97     0 | 5/39/+0.72
KXDIESELW <6h               8     2     20     2     2   1  2  +1.00  0.00 |    -6.75 [ -13.00,  -0.50]  [ -13.00,  -0.50]  [ -13.00,  -0.50]  |   -7.50 [ -13.00,  -2.00]  [ -13.00,  -2.00]  [ -13.00,  -2.00]  |   0.20     0 | 2/20/-10.00  untestable(<5 cl)
KXDIESELMON >24h          190     1     10     1     1   1  1  +0.00  0.00 |    +1.00 [  +1.00,  +1.00]  [  +1.00,  +1.00]  [  +1.00,  +1.00]  |   +0.00 [  +0.00,  +0.00]  [  +0.00,  +0.00]  [  +0.00,  +0.00]  |   1.50     0 | 0  untestable(<5 cl)
KXDIESELMON 6-24h           0     0   (no fills)
KXDIESELMON <6h             0     0   (no fills)
```

Bar lists (script): raw-95% lower bound on M_mid > 0, any cluster count: KXDIESELMON >24h (1 cluster); on M_bid: none. Pre-registered bar (adjusted lower bound on M_mid > 0 under C1 and C2, >= 5 clusters in each): **none**. Bankable: **none**. Strict 24-cell: **none**. 5 cells with fills are untestable (< 5 clusters); the 6 cells without fills are structurally empty (the dailies KXAAAGASD and KXDIESELD are never > 24 h from close; the monthlies KXAAAGASM and KXDIESELMON are never inside 24 h), so the 18-cell Bonferroni is conservative (12 cells can have fills).

**F2: print window x hours, pooled over series, variant A, H1** (adjusted level 99.17%):
```
cell                   quotes fills ctrcts cl C1 cl C2  ev dt static mkfee | M_mid c/ctr raw95 (C1)         adj (C1)           adj (C2)           |   M_bid raw95 (C1)         adj (C1)           adj (C2)           |  exfee  unmk | settled n/ctr/mean
print >24h                118     2     17     2     2   1  1  +0.21  0.41 |    -0.32 [  -0.93,  +0.10]  [  -0.93,  +0.10]  [  -0.93,  +0.10]  |   -0.82 [  -1.43,  -0.40]  [  -1.43,  -0.40]  [  -1.43,  -0.40]  |   1.59     0 | 0  untestable(<5 cl)
print 6-24h                56     4     31     4     4   2  1  +0.66  0.00 |    -4.18 [ -12.68,  +1.86]  [ -13.53,  +1.98]  [ -13.85,  +1.95]  |   -5.81 [ -14.55,  -0.00]  [ -15.48,  -0.00]  [ -16.00,  +0.00]  |   1.52     0 | 3/21/+1.62  untestable(<5 cl)
print <6h                   6     3     23     2     2   2  1  +1.15  0.00 |   -13.00 [ -13.00, -13.00]  [ -13.00, -13.00]  [ -13.00, -13.00]  |  -13.00 [ -13.00, -13.00]  [ -13.00, -13.00]  [ -13.00, -13.00]  |   0.00     2 | 1/10/-13.00  untestable(<5 cl)
non-print >24h            518    33    290    26    20   5  3  +0.92  0.05 |    -1.53 [  -2.85,  -0.40]  [  -3.36,  -0.12]  [  -3.73,  -0.18]  |   -3.12 [  -4.49,  -1.89]  [  -4.97,  -1.58]  [  -5.07,  -1.49]  |   1.39     0 | 0
non-print 6-24h           244    83    699    36    52   6  2  +1.78  0.00 |    -2.13 [  -3.69,  -0.97]  [  -4.26,  -0.68]  [  -4.49,  -0.22]  |   -4.49 [  -6.24,  -3.19]  [  -6.89,  -2.84]  [  -6.98,  -2.43]  |   0.96     0 | 6/52/-12.42
non-print <6h              34     8     76     7     7   5  3  +1.71  0.00 |    -5.59 [ -14.07,  -0.26]  [ -17.50,  +0.16]  [ -17.50,  +0.13]  |   -6.79 [ -16.29,  -1.00]  [ -20.24,  -0.53]  [ -20.57,  -0.55]  |   0.97     0 | 2/20/-6.50
```

Pre-registered bar: **none**; 3 of 6 cells testable (all non-print), all negative.

**Pooled and split rows, variant A (descriptive, raw 95% CIs under C1 and C2; not part of the verdict families):**
```
  KXAAAGASD                    39    333   19   26   2  3  +1.24 | M_mid C1   -1.59 [  -3.14,  -0.14] | C2   -1.59 [  -3.62,  +0.31] | M_bid C1   -3.60 [  -5.21,  -2.21] | C2   -3.60 [  -5.69,  -1.67] | exfee  1.10 | settled 0
  KXAAAGASW                    16    140   13   12   2  3  +0.23 | M_mid C1   -2.44 [  -4.80,  -0.80] | C2   -2.44 [  -5.04,  -0.68] | M_bid C1   -3.49 [  -6.09,  -1.65] | C2   -3.49 [  -6.37,  -1.55] | exfee  1.35 | settled 0
  KXAAAGASM                     8     64    7    6   1  2  +0.29 | M_mid C1   -0.05 [  -0.52,  +0.20] | C2   -0.05 [  -0.43,  +0.20] | M_bid C1   -1.11 [  -1.60,  -0.65] | C2   -1.11 [  -1.31,  -0.76] | exfee  1.17 | settled 0
  KXDIESELD                    44    377   15   26   3  3  +2.50 | M_mid C1   -3.53 [  -7.91,  -1.42] | C2   -3.53 [  -6.65,  -1.09] | M_bid C1   -6.22 [ -11.18,  -3.84] | C2   -6.22 [  -9.57,  -3.49] | exfee  0.89 | settled 5/44/-15.91
  KXDIESELW                    25    212   19   16   2  3  +1.34 | M_mid C1   -2.17 [  -4.12,  -0.40] | C2   -2.17 [  -4.54,  -0.45] | M_bid C1   -3.89 [  -5.83,  -2.08] | C2   -3.89 [  -5.87,  -2.11] | exfee  1.22 | settled 7/59/-2.92
  KXDIESELMON                   1     10    1    1   1  1  +0.00 | M_mid C1   +1.00 [  +1.00,  +1.00] | C2   +1.00 [  +1.00,  +1.00] | M_bid C1   +0.00 [  +0.00,  +0.00] | C2   +0.00 [  +0.00,  +0.00] | exfee  1.50 | settled 0
  >24h                         35    307   28   22   5  3  +0.88 | M_mid C1   -1.46 [  -2.69,  -0.39] | C2   -1.46 [  -2.93,  -0.40] | M_bid C1   -2.99 [  -4.31,  -1.81] | C2   -2.99 [  -4.37,  -1.76] | exfee  1.40 | settled 0
  6-24h                        87    730   40   56   6  2  +1.73 | M_mid C1   -2.22 [  -3.77,  -1.06] | C2   -2.22 [  -3.89,  -0.74] | M_bid C1   -4.55 [  -6.28,  -3.27] | C2   -4.55 [  -6.32,  -2.96] | exfee  0.98 | settled 9/73/-8.38
  <6h                          11     99    9    9   6  3  +1.58 | M_mid C1   -6.45 [ -13.95,  -1.23] | C2   -6.45 [ -13.87,  -1.20] | M_bid C1   -7.51 [ -15.86,  -1.81] | C2   -7.51 [ -15.86,  -1.85] | exfee  0.86 | settled 3/30/-8.67
  print window                  9     71    8    8   3  2  +0.71 | M_mid C1   -4.57 [  -9.98,  +0.43] | C2   -4.57 [  -9.93,  +0.42] | M_bid C1   -5.59 [ -11.03,  -0.65] | C2   -5.59 [ -11.03,  -0.66] | exfee  1.28 | settled 4/31/-3.10
  non-print window            124   1065   66   79  11  3  +1.54 | M_mid C1   -2.22 [  -3.40,  -1.25] | C2   -2.22 [  -3.54,  -1.07] | M_bid C1   -4.28 [  -5.59,  -3.21] | C2   -4.28 [  -5.67,  -3.03] | exfee  1.08 | settled 8/72/-10.78
  narrow 05:30Z (cond. not met)    2     17    2    2   2  2  +0.50 | M_mid C1   +0.79 [  -0.93,  +2.00] | C2   +0.79 [  -0.93,  +2.00] | M_bid C1   -0.59 [  -1.43,  +0.00] | C2   -0.59 [  -1.43,  +0.00] | exfee  1.53 | settled 1/10/+29.00
  spread >= 3 ticks            87    716   47   64  10  3  +2.36 | M_mid C1   -2.63 [  -4.61,  -0.96] | C2   -2.63 [  -4.50,  -1.06] | M_bid C1   -5.01 [  -7.17,  -3.26] | C2   -5.01 [  -6.94,  -3.38] | exfee  1.13 | settled 8/69/-11.77
  spread == 2 ticks            46    420   33   39  10  3  +0.00 | M_mid C1   -1.85 [  -2.94,  -0.91] | C2   -1.85 [  -3.07,  -0.87] | M_bid C1   -3.24 [  -4.83,  -1.92] | C2   -3.24 [  -4.85,  -2.00] | exfee  1.02 | settled 4/34/-1.76
  mid in [0.10, 0.90]         113    962   66   78  10  3  +1.69 | M_mid C1   -2.55 [  -3.87,  -1.46] | C2   -2.55 [  -4.02,  -1.27] | M_bid C1   -4.67 [  -6.07,  -3.45] | C2   -4.67 [  -6.19,  -3.32] | exfee  1.17 | settled 7/61/-12.39
  bid-side quotes              55    470   46   45  10  3  +1.81 | M_mid C1   -1.11 [  -2.36,  +0.03] | C2   -1.11 [  -2.50,  +0.20] | M_bid C1   -3.14 [  -4.54,  -1.87] | C2   -3.14 [  -4.67,  -1.67] | exfee  1.13 | settled 5/44/-4.77
  ask-side quotes              78    666   51   65  10  3  +1.25 | M_mid C1   -3.21 [  -4.96,  -1.74] | C2   -3.21 [  -4.96,  -1.60] | M_bid C1   -5.21 [  -7.15,  -3.62] | C2   -5.21 [  -7.08,  -3.48] | exfee  1.06 | settled 7/59/-11.22
  UTC date 2026-12-20          31    259   22   27   5  1  +0.79 | M_mid C1   -2.53 [  -4.21,  -1.16] | C2   -2.53 [  -4.19,  -1.06] | M_bid C1   -3.74 [  -5.73,  -2.17] | C2   -3.74 [  -5.63,  -2.10] | exfee  0.92 | settled 11/93/-7.98
  UTC date 2026-12-21          90    757   42   52   8  1  +1.80 | M_mid C1   -2.22 [  -3.71,  -1.06] | C2   -2.22 [  -3.88,  -0.76] | M_bid C1   -4.64 [  -6.22,  -3.37] | C2   -4.64 [  -6.36,  -3.09] | exfee  1.11 | settled 1/10/-13.00
  UTC date 2026-12-22          12    120   10    8   5  1  +1.00 | M_mid C1   -2.65 [  -8.20,  +0.16] | C2   -2.65 [  -8.54,  +0.23] | M_bid C1   -3.90 [ -10.05,  -0.70] | C2   -3.90 [ -10.46,  -0.59] | exfee  1.30 | settled 0
  ALL                         133   1136   74   87  11  3  +1.49 | M_mid C1   -2.34 [  -3.51,  -1.38] | C2   -2.34 [  -3.60,  -1.21] | M_bid C1   -4.35 [  -5.59,  -3.30] | C2   -4.35 [  -5.71,  -3.14] | exfee  1.09 | settled 12/103/-8.47
  ALL, dollars (10-lot fills, sum of q x M): mid mark $-26.25, bid mark $-48.85, exit taker fee $12.22, maker fee $0.22, contracts 1136
```

INFERENCE: every pooled row with at least 5 clusters is negative at the mid and more so at the bid mark; the worst are the daily diesel ladder (-3.53c, the widest spreads and the thinnest books), the last 6 hours (-6.45c) and ask-side quotes (-3.21c, the side that the 12-21 upward re-centring hit). Postable-both-sides fills (spread >= 3 ticks, 87 fills) are -2.63c (raw -4.61 to -0.96): quoting only where a maker could rest both sides does not help. The 2-tick fills (46 of 133) carry zero static edge by construction (bid = ask = mid). Per UTC date: 12-20 (Sunday) -2.53c, 12-21 (Monday) -2.22c, 12-22 (first 3 h) -2.65c: the same sign every day.

**Other horizons (descriptive; raw 95% CI; the hold-to-end mark is the last observed price in the ledger, not a settlement, except on the 3 settled diesel rungs):**
```
H2 (+2 frames), series x hours (descriptive; raw 95% CI, C1 clusters; M net of maker fee)
  cell                   fills marked ctrcts cl C1 |   M_mid raw95 (C1)         |   M_bid raw95 (C1)         
  KXAAAGASD 6-24h           36     36    303    18 |   -3.22 [  -4.55,  -1.99]  |   -4.69 [  -6.18,  -3.27]  
  KXAAAGASD <6h              3      3     30     2 |   -2.83 [  -9.50,  +0.50]  |   -5.33 [ -10.00,  -3.00]  
  KXAAAGASW >24h             8      6     60     5 |   -1.33 [  -2.57,  +0.40]  |   -2.50 [  -4.00,  -0.40]  
  KXAAAGASW 6-24h            6      6     47     5 |   -6.97 [ -16.51,  -0.76]  |   -7.68 [ -17.40,  -1.26]  
  KXAAAGASW <6h              2      0      0     0 |     n/a                    |     n/a                    
  KXAAAGASM >24h             8      8     64     7 |   +0.20 [  -0.63,  +0.83]  |   -0.87 [  -1.75,  -0.06]  
  KXDIESELD 6-24h           40     40    341    12 |   -4.83 [ -12.98,  -0.63]  |   -7.26 [ -15.37,  -3.16]  
  KXDIESELD <6h              4      3     30     3 |   -5.83 [ -37.00, +20.00]  |   -7.13 [ -32.50, +12.50]  
  KXDIESELW >24h            18     18    153    13 |   -0.82 [  -2.10,  +0.63]  |   -3.00 [  -4.69,  -1.39]  
  KXDIESELW 6-24h            5      5     39     5 |   -2.13 [  -2.91,  -1.18]  |   -3.62 [  -4.69,  -2.57]  
  KXDIESELW <6h              2      2     20     2 |   -6.75 [ -13.00,  -0.50]  |   -8.00 [ -13.00,  -3.00]  
  KXDIESELMON >24h           1      1     10     1 |   +1.00 [  +1.00,  +1.00]  |   +0.00 [  +0.00,  +0.00]  
  ALL                      133    128   1097    70 |   -3.29 [  -5.42,  -1.58]  |   -5.11 [  -7.23,  -3.43]  

HE (hold to end of window), series x hours (descriptive; raw 95% CI, C1 clusters; M net of maker fee)
```
```
HE (hold to end of window), series x hours (descriptive; raw 95% CI, C1 clusters; M net of maker fee)
  cell                   fills marked ctrcts cl C1 |   M_mid raw95 (C1)         |   M_bid raw95 (C1)         
  KXAAAGASD 6-24h           36     36    303    18 |   -5.15 [ -11.22,  +0.22]  |   -6.49 [ -12.34,  -1.25]  
  KXAAAGASD <6h              3      3     30     2 |   +7.50 [  +0.50, +21.50]  |   +4.00 [  -3.00, +18.00]  
  KXAAAGASW >24h             8      8     80     7 |   +4.62 [  -4.79, +12.60]  |   +3.25 [  -6.00, +11.10]  
  KXAAAGASW 6-24h            6      6     47     5 |   +0.31 [  -9.86, +12.86]  |   -1.19 [ -11.43, +11.36]  
  KXAAAGASW <6h              2      0      0     0 |     n/a                    |     n/a                    
  KXAAAGASM >24h             8      8     64     7 |   -4.80 [ -13.91,  +1.60]  |   -6.25 [ -15.48,  +0.07]  
  KXDIESELD 6-24h           40     40    341    12 |  -18.82 [ -32.05,  -7.25]  |  -19.99 [ -34.66,  -7.58]  
  KXDIESELD <6h              4      4     36     4 |   -8.19 [ -25.50,  +6.00]  |  -11.64 [ -30.00,  +1.50]  
  KXDIESELW >24h            18     18    153    13 |   -2.19 [  -4.42,  -0.10]  |   -3.36 [  -5.49,  -1.24]  
  KXDIESELW 6-24h            5      5     39     5 |   +0.72 [ -18.93, +19.40]  |   +0.72 [ -18.93, +19.40]  
  KXDIESELW <6h              2      2     20     2 |  -10.00 [ -13.00,  -7.00]  |  -10.00 [ -13.00,  -7.00]  
  KXDIESELMON >24h           1      1     10     1 |   +9.50 [  +9.50,  +9.50]  |   +9.00 [  +9.00,  +9.00]  
  ALL                      133    131   1123    73 |   -7.46 [ -12.32,  -2.51]  |   -8.79 [ -13.90,  -3.76]  

capacity context (variant A fills): displayed size at the touch we jumped (ybs for bids, yas for asks), contracts filled per fill, fills per UTC date
```
INFERENCE: the loss grows with the horizon at +2 frames (-3.29c at the mid, -5.11c at the bid) and the hold-to-end row (-7.46c) is dominated by KXDIESELD 6-24h (-18.82c on 12 clusters, a diesel fall that the ladder had mostly priced) and by decided-tail last prints; it is a proxy and I do not read it as P&L. Settlement-marked fills (3 rungs, 12 fills, 103 contracts) average -8.47c and are not evidence.

**Robustness variants (all printed; no others were run):** B (strictly through) 117 fills, 1,001 contracts: pooled M_mid -2.84c (raw -4.20 to -1.77), M_bid -4.97c; no cell passes. C (two ticks inside) 90 fills, 751 contracts: -3.26c (-5.03 to -1.71), M_bid -5.67c; no cell passes. Print window: A -4.57c, B -7.53c, C -6.54c (6 to 8 clusters each); non-print A -2.22c, B -2.65c, C -3.03c.

## 5. Capacity, both sides, and the exact next test

Nothing is positive, so there is no edge to size. For the record, what a seat would face:
- **Touch size** at posting (the displayed size we jump ahead of: `ybs` for bids, `yas` for asks), variant A fills: median 1,001 contracts, mean 1,109, p10 2, p90 2,359 (n 133); by series median 100 (KXAAAGASD, thin on the live rung), 1,056 (W), 2,784 (M), 1,000 (KXDIESELD, KXDIESELW), 75 (MON). Fills were 8.5 contracts on average against a 10-lot cap; the tape sees 17% to 35% of D/W volume, so fill counts are floors.
- **Both sides.** 46 of 133 fills (35%) are at a 2-tick spread where bid and ask are the same price, which one maker cannot rest at once; 87 are at >= 3 ticks and are postable, and they are -2.63c (raw -4.61 to -0.96).
- **The closest cells to zero** (KXDIESELW 6-24h, KXAAAGASM >24h) have 5 and 7 clusters on 1 event each, and at the bid mark are -1.23c and -1.11c; add the exit taker fee of about 1c per contract and they are about -2.3c. KXAAAGASM pays 0.34c per contract of maker fee on top of its 1-tick spread (91% of the time), where a quote inside is not possible and joining a 2,784-lot touch is queue-limited (P4, MAKER-803).
- **Exact next test** (only if someone wants to re-open; thresholds are the earlier notes' own, none new): re-run this script unchanged when the ledger holds at least 5 weekday sessions, so that every daily-ladder F1 cell has >= 5 clusters under both definitions; and only after Engineering raises the recorder's tape coverage of KXAAAGASM and KXDIESELMON from 1.8% / 4.2% (their cells cannot be tested otherwise); then seat a bot only if it clears the P4 and MAKER-803 condition on live fills (>= 200 fills measured on `ctx.trades`, bid-marked +1-step markout >= +0.5c with a CI above zero, no rung over 40% of contracts). Today the sign of every cut is negative.

## 6. Earlier notes and the brief: what held and what I found wrong

- **Held:** the P4 census (section 2 cross-check, exact match) and its fee statements (fee flag 0 on D/W/DIESELMON, maker fee only on KXAAAGASM, verified on all 4,720 rung-frames; I also re-implemented `engine/fees.py`'s taker and maker formulas in the script and checked 20,000 random price-size pairs against the engine's own function in a scratch run: 0 mismatches); the P8 flow-markout fill rule and bootstrap (reused unchanged; I re-implemented the fill count independently in a scratch script and got the same 976 quote-sides, 133 fills, 1,136 contracts).
- **Wrong or too weak:** (1) **The brief's premise that "a daily AAA print shifts the whole ladder" is not supported at this ledger's resolution** (section 3): no ladder-wide jump at a repeating time, drift of 1 to 4c over 14 hours instead. (2) The earlier P8 flow note's literal bar passes 1-cluster cells (it said so and labelled them post hoc); here the minimum-cluster rule was pre-registered. It still passes one cell on the literal reading (KXDIESELMON >24h, 1 cluster). (3) P4's regime description ("AAA moves only a few tenths of a cent per day, each ladder is effectively one live rung") holds for its window (to 12-21 02:20Z) but not for 12-21 afternoon: the new weekly gas ladder (W-28) re-centred +4.15c and the daily D-22 +1.82c. I do not call this an error in P4, only a limit of its sample, but its "stale quote" conclusion is strengthened, not weakened, by the longer window. (4) **Observation, not an error:** `data/cache/kalshi_series.json` lists all six AAA series under category 'Economics', while the earlier P8 flow note's fee table shows 'Commodities' for its metals and energy series; any gate that keys on category would treat them differently.
- I did not find a numeric error in the three earlier notes beyond what is listed. I did not re-audit their scripts (another agent's audit file is in `research/notes/`).

## 7. Caveats and what I did not verify

- **Small, one regime.** 99 usable intervals, 3 UTC dates with fills (12-20 Sunday, 12-21 Monday, 12-22 first 3 h), 11 events with fills, falling then rising gas. A sign test across days is 3 observations. Adjacent frames of one rung are clustered (C1) and all rungs of one ladder-frame are clustered (C2); neither handles dependence across days or across gas and diesel, which co-move through wholesale.
- **Replay fills, not live fills.** The paper broker's rule on recorded prints; 10 lots; no competition from other bots for the same print; no cancellations, TTL or order-count limits; prints stamped just after the tick start flatter fills (LESSONS: quotes go live 91 to 121 s after the tick).
- **Prints listed one step early.** 28 of 133 fills (244 of 1,136 contracts) depend only on prints the recorder lists in a step before the window end (`engine/replay.py` would drop them); without them 889 contracts fill. They are in the numbers. Does not change the sign.
- **Marks.** Mid at the next frame needs a two-sided book there (2 fills unmarked); bid mark falls back to 0.9 x last as `Broker.mark` does; the hold-to-end mark is the last observed price, a proxy. Exit fee is rounded up per fill at 1 to 10 contracts, which overstates it against a 100-lot exit (the unrounded schedule is 0.07 p(1-p), at most 1.75c per contract).
- **Print window identified ex post** (section 3) and defined by the schedule, not by observing the print; I have no source for the AAA publication hour.
- **Not done:** no hedge, taker-entry or join-the-touch variant (join-the-touch needs queue modelling P4 already found fills mostly after a sweep); no depth-book check beyond the summary touch; no external data; the earlier scripts were not audited.

## 8. Changes after the pre-registration was written (none touches a verdict-family number)

- The pre-registration text (section 1) is verbatim as first written; sha256 of the section from its heading to its last line, 9,954 characters: `42298fc7ff5c4dac3718e102e026cd5abb894e769876c6de7e411414a93cd1c0`. The note file was written before the script existed.
- After the first run of the script: (a) the "literal earlier-note bar" line had a bug that listed a no-fill cell as a pass; fixed (diagnostic line only); (b) added descriptive output not named in the pre-registration: rows per UTC date, the ladder-centre drift block, the P4 census cross-check, and the label "narrow 05:30Z (cond. not met)". The verdict-family numbers (F1, F2, bar, seeds, draws) are identical before and after.
