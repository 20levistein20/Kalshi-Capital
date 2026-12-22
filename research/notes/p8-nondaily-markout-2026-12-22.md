# P8 passive-quote markout, non-daily commodity ladders (weekly, monthly, year-end) — 2026-12-22 (research, read-only)

Author: researcher, desk P8. Everything below is printed by `research/notes/p8-nondaily-markout-2026-12-22.py` (run `python3 -I research/notes/p8-nondaily-markout-2026-12-22.py` from the repo root, about 2 s, deterministic, reads only `data/` and `engine/fees.py`); the exact output is `research/notes/p8-nondaily-markout-2026-12-22.out.txt` (two runs, byte-identical). Nothing in `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` was edited, no network, no Kalshi account tool was called. The pre-registration (section 2) was written first, before the script was run; it is placed after the verdict only for reading order. It is the earlier note's design, `research/notes/p8-ladder-flow-markout-2026-12-22.md`, re-run on the 14 non-daily series.

## 1. Verdict

**Null, and slightly negative. No cell passes the pre-registered bar, none is bankable, none is a robust pass.** Variant A (one tick inside the touch, the paper broker's fill rule, 10 lots) filled 83 times (546 contracts) across the 14 series, but only 3 series have enough fills to measure (KXGOLDW, KXBRENTW, KXGOLDDIRY). Over those three: 74 fills, 500 contracts, 50 rung x frame-run clusters (51 event x frame), 3 events, 4 UTC dates, and the pooled markout is **-0.61c per contract at the next-frame mid (raw 95% CI -1.27 to -0.08), -1.98c at the best-bid mark (-2.65 to -1.44), -0.79c at +2 frames (-1.59 to -0.15)**; held to the end of the window it is -1.43c (-3.87 to +0.88), which is about three events' worth of information, not 50. Strictly-through (B, -0.91c) and two-ticks-inside (C, -1.01c) are not better. Maker fee is 0 on all 14 series; a taker entry at the same fills would cost about 1.5c per contract on top.

- **Only 2 of the 20 feasible cells have the 10 clusters the bar requires.** KXBRENTW > 72 h (13 clusters, 18 fills, 145 contracts, 1 event, 1 UTC date): M1_mid **+0.46c**, raw CI -0.13 to +1.24, adjusted 99.75% CI -0.37 to +1.80 (lower bound not > 0), and at the bid mark -1.09c (adjusted -1.98 to +0.20). KXGOLDDIRY > 72 h (27 clusters, 35 fills, 231 contracts, 1 event, 4 UTC dates): M1_mid **-1.28c**, adjusted CI -3.16 to -0.13: significantly negative even after the 20-cell adjustment, and -2.58c at the bid mark. The best-looking cell, KXBRENTW, is not edge: it is a point estimate of about half a cent with a 99.75% interval of -0.4 to +1.8c, from one event on one day.
- **The earlier note's literal bar (adjusted lower bound > 0, any cluster count) is cleared by exactly one cell here: KXGOLDMON > 72 h, +1.50c, 2 clusters, 2 fills, 9 contracts.** That is the same artefact the earlier note found in three 1-cluster daily cells; it is not evidence and the pre-registered minimum of 10 clusters excludes it. Its bid-mark markout is -1.44c.
- **Why so few cells are measurable (INFERENCE, with the numbers):** 11 of 14 series fail the 10-cluster data-sufficiency rule, mostly because the recorder's tape has almost no prints for them. Six series have zero recorded print contracts in 2.5 days (KXSILVERW, KXWTIW, KXNATGASMON, KXSILVERMON, KXCOPPERMON, KXTTFMON) and KXGOLDMON has 20 contracts against a `vol` increase of about 10,000. Only 1.6% of quoted rung-frames had any print in the interval. So "no fills" on those series means "nothing was recorded", not "no flow", and it is a limit of the measurement, not a finding about the markets.
- **The comparison with the daily ladders.** Pooled -0.61c here vs -2.88c on the dailies, and the daily >12 h cells were -0.00c (Brent) and -0.15c (gold), so the daily result was indeed mostly the last hours: far from the close the mid markout is about zero, here and there. But the bid-mark number, which is how the ledger marks longs, is -1.1c to -2.6c in every measurable cell here (-1.3c to -1.9c for the daily >12 h cells), i.e. roughly the half-spread plus a little. A passive quote one tick inside breaks even at the mid and loses the half-spread at the mark. Static edge at posting is only +0.04c (KXGOLDW) to +0.50c (KXBRENTW): 64% of filled quotes sat on a 2-tick spread, where one tick inside is the mid by construction, so there is no half-spread to earn.

INFERENCE: on this ledger there is nothing to build a market-making bot on for these ladders. If anything is to be tested next it is the Brent weekly ladder at spread >= 3 ticks (section 6), and it needs a longer tape first.

## 2. Pre-registration (written first, before the first run; text unchanged since)

**Question.** Does a passive quote one tick inside the best bid (and the mirror on the ask) on the weekly, monthly and year-end commodity ladders have a positive markout after the paper broker's fill rule, in any series x hours-to-close cell? The earlier P8 note measured this on the six daily ladders only (pooled M_mid -2.88c, >12h cell about -0.5c) and could not say anything about long-dated ladders, which have no last-hour adverse selection.

**Series (14).** Weekly: KXGOLDW, KXBRENTW, KXNATGASW, KXSILVERW, KXCOPPERW, KXWTIW. Monthly / year-end: KXGOLDMON, KXBRENTMON, KXNATGASMON, KXSILVERMON, KXCOPPERMON, KXGOLDDIRY, KXWTIDIRY, KXTTFMON. Nothing else (the daily ladders are in the earlier note; the other KXAAA*/KXDIESEL*/KXHORMUZ* ladders are not commodity price ladders for this desk and are out).

**Data.** The 101 frames in `data/snaps` (identical timestamps to `data/episodes` steps), 2026-12-19 23:36Z to 2026-12-22 02:55Z. An interval is a pair of consecutive frames with gap <= 2,700 s. All quote decisions at frame k use frame k only (status, stale, close, yb, ya, tick, mid, spread, hours-to-close). Prints in (frame k, frame k+1] decide the fill; the markout looks forward by design.

**Fill rule (copied unchanged from the earlier note, which copies `engine/broker.py` `_hits`, `process_resting`, `_queue_ahead`).**
- Quote universe at frame k: every market of the 14 series with status active, not stale, close > frame ts, two-sided (yb and ya present), spread >= 2 ticks (tick 0.01), mid in [0.05, 0.95]. Bid: YES bid at yb + 1 tick. Mirror: YES ask at ya - 1 tick (a NO bid at nb + 1 tick). Hypothetical size 10 contracts per quote-side, quote-sides independent.
- The order rests from frame k to frame k+1. A bid on the YES token is hit by a print with side 'no' and yes-price <= L; the ask mirror by side 'yes' and yes-price >= S. Prints are the de-duplicated union over all steps, with ts in (frame k, frame k+1]. Each print counts 50% (`config/fund.json` maker_print_fraction); an improving quote has 0 queue ahead, so a print at the level fills it; filled quantity is floor(min(10, 0.5 x sum of eligible print sizes)); a fill needs >= 1 whole contract.
- Variants (all printed, no others): **A** = base (fill at or through L, offset 1, spread >= 2 ticks); **B** = strictly through only (offset 1); **C** = at or through, offset 2 (spread >= 3 ticks, so the bid and the ask are never the same price). The verdict is read on A; B and C are robustness only.

**Markout horizons (cents per contract, contract-weighted).** Maker fee is 0 in the headline (see Fees below).
- **M1_mid** (primary) = mid at frame k+1 minus the fill price for a bid, sign-flipped for an ask. Needs a two-sided book at k+1.
- **M1_bid** = ledger-style mark at k+1: best bid of the token held minus fill price (no bid: 0.9 x last of the token; none: unmarked). Needed for "bankable".
- **M2_mid** = mid at frame k+2 minus fill price (needs the k+1 -> k+2 interval to have gap <= 2,700 s and a two-sided book at k+2; else unmarked).
- **M_end_mid** = mid at the LAST frame of the ledger (2026-12-22 02:55Z) minus fill price ("hold to the end of the window"). No rung of these series closes inside the window (earliest close is a weekly on 2026-12-24), so this is a mark to mid at a date, not a settlement; if a rung did settle it would be marked at `data/meta/settled.json` and reported as such. Every fill of an event shares this one terminal mid, so it carries at most about one independent observation per event (one event per series in this ledger). It is descriptive and can not pass the bar.
- Static edge at posting = mid at k minus fill price. Unmarked fills are counted and printed per cell.

**Hours-to-close buckets: > 72 h, 24-72 h (24 inclusive), < 24 h.** Why: these ladders close 2.7 to 9 days out (weeklies on 2026-12-24, monthlies and year-end on 2026-12-31), so the earlier note's > 12 h / 3-12 h / < 3 h buckets would put every fill in one bucket. 72 h separates a weekly with three or more days to run from one inside its last three days; 24 h isolates the final day, where gamma and the settle-window averaging begin. INSTEAD OF the daily "last hour" these buckets test whether adverse selection grows as a ladder nears its close. By the closes alone (checked before the run) the < 24 h bucket is empty on this ledger for all 14 series and the 24-72 h bucket exists only for the six weeklies from 2026-12-21 18:45Z (the earliest weekly close minus 72 h) onward; the monthlies / year-end are > 72 h for the whole ledger. The < 24 h bucket is kept in the design only so a later ledger can be rerun unchanged.

**Cells and multiplicity.** A cell = series x bucket. Cells that can exist given the closes: 6 weeklies x 2 buckets + 8 monthly/year-end x 1 bucket = **20 cells** (N = 20, fixed from the closes, not from fills). Bonferroni: alpha = 0.05 / 20 = 0.0025, so the adjusted interval is the 99.75% percentile interval (0.125 to 99.875). Raw 95% intervals are printed next to it. (The earlier note used 18 cells / 99.72%; this is the same rule with this study's N.)

**Unit of independence.** The cluster is **rung x frame-run**: one rung (market id) and a maximal run of its fills at consecutive frames (fill frames k, k+1, ... with no gap; both sides of the rung pooled; a gap of one or more frames starts a new run). Why: the same resting quote is re-posted every frame, and a fill at k and at k+1 share the same underlying move and overlapping markout windows (M1 of k and the fill at k+1 share frame k+1; M2 windows overlap), so adjacent fills are one observation, while fills on one rung two or more frames apart are not. This does NOT handle dependence across rungs of one event at the same frame (all rungs share the underlying's move, and each series has exactly one event / one close in the ledger). So every table also prints the earlier note's cluster, (event, frame), as a second count and a second bootstrap, and a cell is a **robust pass** only if it clears the bar under both. Estimator and bootstrap are the earlier note's: ratio estimator sum(qty x M) / sum(qty) over clusters, resample clusters with replacement, 20,000 draws, fixed seeds, percentile intervals.

**The bar.** A cell passes if (i) it has at least 10 rung x frame-run clusters (a bootstrap of fewer clusters has no usable variance; the earlier note let three one-cluster cells "pass" the literal bar, and I do not repeat that), and (ii) the adjusted 99.75% lower bound on M1_mid (variant A) is > 0. It is bankable if the adjusted lower bound on M1_bid is also > 0 (the ledger marks longs at the best bid). A robust pass also has an adjusted lower bound > 0 under (event, frame) clustering. Raw-only passes are listed as "not surviving". A cell with one cluster is not evidence.

**Data-sufficiency exclusion (written before the results).** A series with fewer than **10** variant-A fill clusters (rung x frame-run) summed over all its cells is excluded from the per-series, per-cell and the pooled inference. Its fill counts are printed before any markout is, and it is listed as excluded. Cells with fewer than 10 clusters inside an included series are shown as descriptive only and can not pass. Pooled rows are over included series; pooled over all 14 is printed as a second, descriptive line. N = 20 is NOT reduced by exclusions (conservative).

**Fees.** Maker fee per contract = `engine/fees.py` `fee(cfg, market, px, qty, maker=True)` / qty using each market's own `fee` field = [kind, multiplier, maker flag] (read from the frame, one value per series; the flag is 0 on these markets as far as the data checked before the run shows, and `config/fund.json` maker_series lists none of the 14). The taker fee for the same fill (what crossing would cost: `maker=False`, 0.07 x M x p x (1-p), rounded up to the cent per fill lot) is printed separately; headline numbers are gross of both. A column shows M1_bid minus a taker exit fee at the exit price, as a round-trip sanity figure.

**Perp mapping.** Mark-to-mid needs no perp, so no series is dropped for lacking one. The mapping is derived from the market `und` field against the perp `und` field (GOLD to KXGOLDPERP, WTI to KXWTIFUTURE, BRENT to KXBRENTFUTURE, SILVER to KXSILVERPERP, COPPER to KXCOPPERPERP, NG to KXHHGASFUTURE; TTF has no perp in `data/snaps`), compared with the earlier script's hard-coded map and printed. It is used only for the descriptive pooled flat / moving / perp-closed split (the earlier note's definition: top tercile of |ln perp mid move| over the interval, per underlying; contemporaneous, so a diagnostic and not a tradable filter).

**Capacity diagnostics (descriptive).** For filled quotes: spread in ticks, share at exactly 2 ticks (bid and ask at the same price: a real two-sided maker could not rest both), best-bid / best-ask size at the touch at frame k (`ybs` / `yas`, contracts) against our 10-lot, print volume per rung-frame.

**Nothing is tuned after looking.** The ledger is about 2.5 days. One UTC trading day is one observation; one event per series is one realisation of its underlying; adjacent frames are not independent. A null here is a statement about this ledger, not about the structure of these markets.

## 3. Data check (printed before any markout; the exclusion rule of section 2 is applied from it)
Counts only: frames, rungs per frame, two-sided share, mean spread, quotable rung-frames, events (= closes), recorded prints, fee field, perp mapping, hours-to-close ranges, and the fills per series that decide the exclusion. Every series has exactly one event (one close) in the ledger: weeklies close 2026-12-24 (18:45Z to 22:00Z), monthlies and year-end 2026-12-31 (19:30Z to 22:00Z).
```
DATA CENSUS (before any fill or markout is computed)
series       frames rung/frm rungfrm 2-sided meanSprd quotable events prints rungs w/ prints  close (UTC)            und       fee field [kind,mult,maker]
KXGOLDW         101      8.2     833    0.94     2.15      558      1    180               5  2026-12-24 18:45Z  GOLD      [('k', 1.0, 0)]
KXBRENTW        101      6.8     683    0.94     3.07      478      1     41               5  2026-12-24 22:00Z  BRENT     [('k', 1.0, 0)]
KXNATGASW        96      4.2     407    0.96     2.61      294      1      2               1  2026-12-24 22:00Z  NG        [('k', 1.0, 0)]
KXSILVERW       101      1.7     170    1.00     2.08      106      1      0               0  2026-12-24 18:45Z  SILVER    [('k', 1.0, 0)]
KXCOPPERW       101      4.2     420    0.89     4.03      366      1      1               1  2026-12-24 18:45Z  COPPER    [('k', 1.0, 0)]
KXWTIW          101      3.1     312    1.00     2.44      159      1      0               0  2026-12-24 19:30Z  WTI       [('k', 1.0, 0)]
KXGOLDMON       101      9.1     920    0.97     3.93      738      1      2               1  2026-12-31 22:00Z  GOLD      [('k', 1.0, 0)]
KXBRENTMON      101     11.2    1129    0.99     2.53      694      1      3               2  2026-12-31 22:00Z  BRENT     [('k', 1.0, 0)]
KXNATGASMON     101      9.1     923    0.95     5.04      753      1      0               0  2026-12-31 22:00Z  NG        [('k', 1.0, 0)]
KXSILVERMON     101      7.5     759    0.86     3.02      442      1      0               0  2026-12-31 22:00Z  SILVER    [('k', 1.0, 0)]
KXCOPPERMON     101      2.9     294    0.98     6.44      246      1      0               0  2026-12-31 22:00Z  COPPER    [('k', 1.0, 0)]
KXGOLDDIRY      101     11.7    1180    0.83     2.11      386      1    152               5  2026-12-31 22:00Z  GOLD      [('k', 1.0, 0)]
KXWTIDIRY       101      6.8     684    0.93     3.18      343      1     20               3  2026-12-31 19:30Z  WTI       [('k', 1.0, 0)]
KXTTFMON        101      2.2     226    1.00     8.34      226      1      0               0  2026-12-31 21:59Z  TTF       [('k', 1.0, 0)]
  rung/frm = mean rungs of the series present per frame; 2-sided = share of rung-frames with yb and ya; meanSprd = mean spread in ticks over two-sided rung-frames; quotable = rung-frames with spread >= 2 ticks, mid in [0.05,0.95], active, not stale (variant A quote universe, per side x2).
  TAPE COVERAGE: increase of the markets' cumulative `vol` field (first to last frame, rungs summed; its unit is not verified, treat as an order of magnitude) vs unique recorded print contracts, per series
    KXGOLDW      vol increase     17761   recorded print contracts    1425   ratio    8.0%
    KXBRENTW     vol increase      9814   recorded print contracts    2793   ratio   28.5%
    KXNATGASW    vol increase      2684   recorded print contracts      48   ratio    1.8%
    KXSILVERW    vol increase       630   recorded print contracts       0   ratio    0.0%
    KXCOPPERW    vol increase       181   recorded print contracts     100   ratio   55.2%
    KXWTIW       vol increase       357   recorded print contracts       0   ratio    0.0%
    KXGOLDMON    vol increase     10010   recorded print contracts      20   ratio    0.2%
    KXBRENTMON   vol increase     11180   recorded print contracts    1005   ratio    9.0%
    KXNATGASMON  vol increase      1090   recorded print contracts       0   ratio    0.0%
    KXSILVERMON  vol increase      1034   recorded print contracts       0   ratio    0.0%
    KXCOPPERMON  vol increase       125   recorded print contracts       0   ratio    0.0%
    KXGOLDDIRY   vol increase     21016   recorded print contracts    2771   ratio   13.2%
    KXWTIDIRY    vol increase      3518   recorded print contracts     424   ratio   12.0%
    KXTTFMON     vol increase         2   recorded print contracts       0   ratio    0.0%
  config/fund.json fees.kalshi {'taker': 0.07, 'maker': 0.0175}; maker_series (config) intersect the 14: none
  hours-to-close over the ledger KXGOLDW     :    64.3 to   115.1 h -> buckets that can exist: ['>72h', '24-72h']
  hours-to-close over the ledger KXBRENTW    :    67.6 to   118.4 h -> buckets that can exist: ['>72h', '24-72h']
  hours-to-close over the ledger KXNATGASW   :    67.6 to   118.4 h -> buckets that can exist: ['>72h', '24-72h']
  hours-to-close over the ledger KXSILVERW   :    64.3 to   115.1 h -> buckets that can exist: ['>72h', '24-72h']
  hours-to-close over the ledger KXCOPPERW   :    64.3 to   115.1 h -> buckets that can exist: ['>72h', '24-72h']
  hours-to-close over the ledger KXWTIW      :    65.1 to   115.9 h -> buckets that can exist: ['>72h', '24-72h']
  hours-to-close over the ledger KXGOLDMON   :   235.6 to   286.4 h -> buckets that can exist: ['>72h']
  hours-to-close over the ledger KXBRENTMON  :   235.6 to   286.4 h -> buckets that can exist: ['>72h']
  hours-to-close over the ledger KXNATGASMON :   235.6 to   286.4 h -> buckets that can exist: ['>72h']
  hours-to-close over the ledger KXSILVERMON :   235.6 to   286.4 h -> buckets that can exist: ['>72h']
  hours-to-close over the ledger KXCOPPERMON :   235.6 to   286.4 h -> buckets that can exist: ['>72h']
  hours-to-close over the ledger KXGOLDDIRY  :   235.6 to   286.4 h -> buckets that can exist: ['>72h']
  hours-to-close over the ledger KXWTIDIRY   :   233.1 to   283.9 h -> buckets that can exist: ['>72h']
  hours-to-close over the ledger KXTTFMON    :   235.6 to   286.4 h -> buckets that can exist: ['>72h']
  feasible cells = 20 (pre-registered N = 20)

PERP MAPPING (market und -> perp with the same und, from data/snaps)
  BRENT   -> ['P:KXBRENTFUTURE']; earlier script's map: P:KXBRENTFUTURE; agree: True
  COPPER  -> ['P:KXCOPPERPERP']; earlier script's map: P:KXCOPPERPERP; agree: True
  GOLD    -> ['P:KXGOLDPERP']; earlier script's map: P:KXGOLDPERP; agree: True
  NG      -> ['P:KXHHGASFUTURE']; earlier script's map: P:KXHHGASFUTURE; agree: True
  SILVER  -> ['P:KXSILVERPERP']; earlier script's map: P:KXSILVERPERP; agree: True
  TTF     -> NO PERP IN data/snaps; earlier script's map: None; agree: True
  WTI     -> ['P:KXWTIFUTURE']; earlier script's map: P:KXWTIFUTURE; agree: True
  perp for BRENT   valid intervals  50/99; |ln move| 2/3-quantile (moving threshold) = 0.1570%
  perp for COPPER  valid intervals  53/99; |ln move| 2/3-quantile (moving threshold) = 0.1231%
  perp for GOLD    valid intervals  99/99; |ln move| 2/3-quantile (moving threshold) = 0.0822%
  perp for NG      valid intervals  53/99; |ln move| 2/3-quantile (moving threshold) = 0.2667%
  perp for SILVER  valid intervals  99/99; |ln move| 2/3-quantile (moving threshold) = 0.1618%
  perp for TTF     none: regime = 'no perp'
  perp for WTI     valid intervals  50/99; |ln move| 2/3-quantile (moving threshold) = 0.1709%

DATA-SUFFICIENCY RULE (variant A fill clusters = rung x frame-run, summed over a series' cells; counts only, no markout yet)
  KXGOLDW      fills   20 contracts   114 clusters(rung x run)  10 clusters(event,frame)  12 events 1 dates 3  -> INCLUDED
  KXBRENTW     fills   19 contracts   155 clusters(rung x run)  13 clusters(event,frame)  13 events 1 dates 1  -> INCLUDED
  KXNATGASW    fills    0 contracts     0 clusters(rung x run)   0 clusters(event,frame)   0 events 0 dates 0  -> EXCLUDED (< 10 clusters)
  KXSILVERW    fills    0 contracts     0 clusters(rung x run)   0 clusters(event,frame)   0 events 0 dates 0  -> EXCLUDED (< 10 clusters)
  KXCOPPERW    fills    1 contracts    10 clusters(rung x run)   1 clusters(event,frame)   1 events 1 dates 1  -> EXCLUDED (< 10 clusters)
  KXWTIW       fills    0 contracts     0 clusters(rung x run)   0 clusters(event,frame)   0 events 0 dates 0  -> EXCLUDED (< 10 clusters)
  KXGOLDMON    fills    2 contracts     9 clusters(rung x run)   2 clusters(event,frame)   2 events 1 dates 1  -> EXCLUDED (< 10 clusters)
  KXBRENTMON   fills    2 contracts    12 clusters(rung x run)   2 clusters(event,frame)   1 events 1 dates 1  -> EXCLUDED (< 10 clusters)
  KXNATGASMON  fills    0 contracts     0 clusters(rung x run)   0 clusters(event,frame)   0 events 0 dates 0  -> EXCLUDED (< 10 clusters)
  KXSILVERMON  fills    0 contracts     0 clusters(rung x run)   0 clusters(event,frame)   0 events 0 dates 0  -> EXCLUDED (< 10 clusters)
  KXCOPPERMON  fills    0 contracts     0 clusters(rung x run)   0 clusters(event,frame)   0 events 0 dates 0  -> EXCLUDED (< 10 clusters)
  KXGOLDDIRY   fills   35 contracts   231 clusters(rung x run)  27 clusters(event,frame)  26 events 1 dates 4  -> INCLUDED
  KXWTIDIRY    fills    4 contracts    15 clusters(rung x run)   4 clusters(event,frame)   4 events 1 dates 1  -> EXCLUDED (< 10 clusters)
  KXTTFMON     fills    0 contracts     0 clusters(rung x run)   0 clusters(event,frame)   0 events 0 dates 0  -> EXCLUDED (< 10 clusters)
  included (3): ['KXGOLDW', 'KXBRENTW', 'KXGOLDDIRY']
  excluded (11): ['KXNATGASW', 'KXSILVERW', 'KXCOPPERW', 'KXWTIW', 'KXGOLDMON', 'KXBRENTMON', 'KXNATGASMON', 'KXSILVERMON', 'KXCOPPERMON', 'KXWTIDIRY', 'KXTTFMON']

==============================================================================================================================================================================================
```

Reading it: All 14 series have 101 frames (KXNATGASW 96), 1.7 to 11.7 rungs per frame, and are quoted two-sided in 83% to 100% of rung-frames, so the quote universe is large (5,661 rung-frames, 11,322 quote-sides in A). The mean spread is 2.1 ticks (KXGOLDW, KXSILVERW, KXGOLDDIRY) to 8.3 ticks (KXTTFMON). The perp mapping is the same as the earlier script's for every underlying with a perp, and the `und` fields confirm the one the earlier note had "assumed from the name" (NG to KXHHGASFUTURE). TTF has no perp in `data/snaps`; no series was dropped for that. Fee field is [k, 1.0, 0] on all 14 and none is in `config/fund.json` maker_series, so the maker fee is 0 on all 14. 11 series are excluded by the 10-cluster rule (printed above); 3 are included. The 24-72 h bucket exists only for the weeklies and the < 24 h bucket for none, as the closes imply.

## 4. Results, variant A (pre-registered base)
Cents per contract, contract-weighted. Counts table first (quotes = quote-sides posted; clRR = rung x frame-run clusters, clEF = (event, frame) clusters; static = mid at posting minus fill price; sprd = mean spread in ticks of filled quotes; touch(med) = median size at our side's touch at frame k):
```
VARIANT A (at or through, offset 1): quote-sides posted 11322; fills 83; contracts 546; quote-sides by spread (ticks): {'2': 3092, '3-4': 5274, '>=5': 2956}
  quote-sides in cells that cannot exist by the closes: 0 (must be 0)
----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
series      hours   quotes fills ctrcts clRR clEF events dates  static  sprd touch(med)   incl
KXGOLDW     >72h       888    17     93    9   10      1     2   +0.04   2.2       35.0    yes
KXGOLDW     24-72h     204     3     21    1    2      1     1   +0.00   2.0      200.4    yes
KXBRENTW    >72h       844    18    145   13   12      1     1   +0.50   3.1      500.0    yes
KXBRENTW    24-72h      90     1     10    1    1      1     1   +0.50   3.0        5.0    yes
KXNATGASW   >72h       484     0      0    0    0      0     0   (no fills)   EXCL
KXNATGASW   24-72h      88     0      0    0    0      0     0   (no fills)   EXCL
KXSILVERW   >72h       176     0      0    0    0      0     0   (no fills)   EXCL
KXSILVERW   24-72h      32     0      0    0    0      0     0   (no fills)   EXCL
KXCOPPERW   >72h       544     0      0    0    0      0     0   (no fills)   EXCL
KXCOPPERW   24-72h     164     1     10    1    1      1     1   +0.50   3.0      200.0   EXCL
KXWTIW      >72h       282     0      0    0    0      0     0   (no fills)   EXCL
KXWTIW      24-72h      30     0      0    0    0      0     0   (no fills)   EXCL
KXGOLDMON   >72h      1442     2      9    2    2      1     1   +1.06   4.0      208.3   EXCL
KXBRENTMON  >72h      1362     2     12    2    1      1     1   +0.50   3.0      273.5   EXCL
KXNATGASMON >72h      1480     0      0    0    0      0     0   (no fills)   EXCL
KXSILVERMON >72h       858     0      0    0    0      0     0   (no fills)   EXCL
KXCOPPERMON >72h       480     0      0    0    0      0     0   (no fills)   EXCL
KXGOLDDIRY  >72h       758    35    231   27   26      1     4   +0.17   2.3       65.4    yes
KXWTIDIRY   >72h       674     4     15    4    4      1     1   +0.27   3.0        8.1   EXCL
KXTTFMON    >72h       442     0      0    0    0      0     0   (no fills)   EXCL
```

Markouts per cell. M1 = next frame, M2 = +2 frames, END = hold to the last frame (2026-12-22 02:55Z). Raw 95% interval and the 20-cell adjusted 99.75% interval under rung x frame-run clustering; the adjusted interval under (event, frame) clustering is shown for M1_mid. Cells with 1 to 9 clusters are descriptive only; a one-cluster interval has zero width and means nothing:
```
MARKOUTS, cents per contract, contract-weighted; M1 = next frame, M2 = +2 frames, END = hold to the last frame of the ledger (2026-12-22 02:55Z).
  CIs: cluster bootstrap by rung x frame-run (RR); raw 95% then the 20-cell adjusted 99.75%; (event,frame) clustering (EF) shown for M1_mid.
series      hours   clRR | M1_mid [raw95 RR]        adj99.75 RR        adj99.75 EF        | M1_bid [raw95 RR]        adj99.75 RR        | M2_mid [raw95 RR]        | END_mid [raw95 RR]       | unmk(M1,M2,END)
KXGOLDW     >72h       9 |   +0.03 [  -0.09,  +0.15][  -0.16,  +0.35]  [  -0.13,  +0.64]  |   -1.15 [  -1.35,  -0.87][  -1.42,  -0.68]  |   +0.02 [  -0.09,  +0.14]|   -0.51 [  -4.39,  +2.79]| (0, 0, 0)
KXGOLDW     24-72h     1 |   -3.83 [  -3.83,  -3.83][  -3.83,  -3.83]  [  -4.00,  -3.68]  |   -5.10 [  -5.10,  -5.10][  -5.10,  -5.10]  |   -5.12 [  -5.12,  -5.12]|   -5.07 [  -5.07,  -5.07]| (0, 0, 0)
KXBRENTW    >72h      13 |   +0.46 [  -0.13,  +1.24][  -0.37,  +1.80]  [  -0.23,  +1.40]  |   -1.09 [  -1.68,  -0.32][  -1.98,  +0.20]  |   +0.09 [  -0.81,  +0.81]|   -1.64 [  -3.84,  +0.03]| (0, 2, 0)
KXBRENTW    24-72h     1 |   +0.00 [  +0.00,  +0.00][  +0.00,  +0.00]  [  +0.00,  +0.00]  |   -2.00 [  -2.00,  -2.00][  -2.00,  -2.00]  |   +1.00 [  +1.00,  +1.00]|   -0.50 [  -0.50,  -0.50]| (0, 0, 0)
KXCOPPERW   24-72h     1 |   -1.50 [  -1.50,  -1.50][  -1.50,  -1.50]  [  -1.50,  -1.50]  |   -3.00 [  -3.00,  -3.00][  -3.00,  -3.00]  |   -1.50 [  -1.50,  -1.50]|   +0.50 [  +0.50,  +0.50]| (0, 0, 0)  (series excluded)
KXGOLDMON   >72h       2 |   +1.50 [  +1.50,  +1.50][  +1.50,  +1.50]  [  +1.50,  +1.50]  |   -1.44 [  -2.00,  -1.00][  -2.00,  -1.00]  |   +1.50 [  -1.00,  +3.50]|   +4.56 [  +4.00,  +5.00]| (0, 0, 0)  (series excluded)
KXBRENTMON  >72h       2 |   -0.83 [  -1.00,  -0.00][  -1.00,  -0.00]  [  -0.83,  -0.83]  |   -1.83 [  -2.00,  -1.00][  -2.00,  -1.00]  |   -0.83 [  -1.00,  -0.00]|   +0.25 [  +0.00,  +1.50]| (0, 0, 0)  (series excluded)
KXGOLDDIRY  >72h      27 |   -1.28 [  -2.46,  -0.43][  -3.16,  -0.13]  [  -3.19,  +0.07]  |   -2.58 [  -3.84,  -1.68][  -4.70,  -1.33]  |   -1.32 [  -2.63,  -0.37]|   -1.37 [  -6.19,  +3.39]| (0, 2, 0)
KXWTIDIRY   >72h       4 |   -4.30 [  -6.14,  +0.75][  -6.50,  +1.00]  [  -6.50,  +1.00]  |   -6.53 [  -8.55,  -1.00][  -9.00,  -1.00]  |   -5.90 [  -8.41,  +1.00]|   -3.93 [  -9.03, +11.88]| (0, 0, 0)  (series excluded)
----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  cells with fills: 9 of 20 feasible; cells with >= 10 RR clusters in an included series: 2
  raw-95% lower bound on M1_mid > 0 (any cluster count; NOT surviving unless below passes): [('KXGOLDMON', '>72h', 2)]
  adjusted lower bound on M1_mid > 0 with no cluster minimum (the literal bar of the earlier note): [('KXGOLDMON', '>72h', 2)]
  PASS (>= 10 RR clusters, included series, adjusted 99.75% lower bound on M1_mid > 0): []
  BANKABLE (PASS and adjusted lower bound on M1_bid > 0): []
  ROBUST PASS (PASS and the (event,frame)-clustered adjusted lower bound on M1_mid > 0): []
```

Pooled rows, side split and regime split (descriptive, raw 95% CIs; pooled rows are over the 3 included series unless marked; the second pooled line is over all 14):
```
  POOLED ROWS (descriptive; raw 95% CIs; RR clustering). 'incl' rows use included series only.
  row                        fills ctrcts clRR clEF events dates | M1_mid                   | M1_bid                   | M2_mid                   | END_mid                  
  KXGOLDW                       20    114   10   12      1     3 |   -0.68 [  -2.07,  +0.11]|   -1.88 [  -3.31,  -0.96]|   -0.93 [  -2.79,  +0.10]|   -1.35 [  -4.64,  +1.79]
  KXBRENTW                      19    155   13   13      1     1 |   +0.43 [  -0.12,  +1.25]|   -1.15 [  -1.71,  -0.34]|   +0.15 [  -0.76,  +0.81]|   -1.57 [  -3.87,  -0.02]
  KXNATGASW                      0
  KXSILVERW                      0
  KXCOPPERW                      1     10    1    1      1     1 |   -1.50 [  -1.50,  -1.50]|   -3.00 [  -3.00,  -3.00]|   -1.50 [  -1.50,  -1.50]|   +0.50 [  +0.50,  +0.50]
  KXWTIW                         0
  KXGOLDMON                      2      9    2    2      1     1 |   +1.50 [  +1.50,  +1.50]|   -1.44 [  -2.00,  -1.00]|   +1.50 [  -1.00,  +3.50]|   +4.56 [  +4.00,  +5.00]
  KXBRENTMON                     2     12    2    1      1     1 |   -0.83 [  -1.00,  -0.00]|   -1.83 [  -2.00,  -1.00]|   -0.83 [  -1.00,  -0.00]|   +0.25 [  +0.00,  +1.50]
  KXNATGASMON                    0
  KXSILVERMON                    0
  KXCOPPERMON                    0
  KXGOLDDIRY                    35    231   27   26      1     4 |   -1.28 [  -2.43,  -0.44]|   -2.58 [  -3.80,  -1.67]|   -1.32 [  -2.63,  -0.36]|   -1.37 [  -6.09,  +3.36]
  KXWTIDIRY                      4     15    4    4      1     1 |   -4.30 [  -6.14,  +0.75]|   -6.53 [  -8.55,  -1.00]|   -5.90 [  -8.41,  +1.00]|   -3.93 [  -9.03, +11.88]
  KXTTFMON                       0
  bucket >72h (incl)            70    469   49   48      3     4 |   -0.48 [  -1.10,  +0.01]|   -1.84 [  -2.48,  -1.33]|   -0.63 [  -1.35,  -0.08]|   -1.28 [  -3.84,  +1.12]
  bucket 24-72h (incl)           4     31    2    3      2     2 |   -2.60 [  -3.83,  +0.00]|   -4.10 [  -5.10,  -2.00]|   -3.15 [  -5.12,  +1.00]|   -3.60 [  -5.07,  -0.50]
  bucket <24h (incl)             0
  weekly (incl)                 39    269   23   25      2     4 |   -0.04 [  -0.77,  +0.62]|   -1.46 [  -2.19,  -0.80]|   -0.33 [  -1.35,  +0.41]|   -1.48 [  -3.27,  +0.06]
  monthly/year-end (incl)       35    231   27   26      1     4 |   -1.28 [  -2.46,  -0.44]|   -2.58 [  -3.79,  -1.66]|   -1.32 [  -2.60,  -0.36]|   -1.37 [  -6.18,  +3.25]
  side bid (incl)               34    259   29   30      3     4 |   -1.13 [  -2.15,  -0.19]|   -2.50 [  -3.56,  -1.54]|   -1.34 [  -2.60,  -0.24]|  -10.46 [ -14.14,  -6.68]
  side ask (incl)               40    241   37   38      3     4 |   -0.07 [  -0.66,  +0.50]|   -1.42 [  -2.00,  -0.84]|   -0.21 [  -0.88,  +0.35]|   +8.28 [  +4.06, +12.55]
  ALL INCLUDED                  74    500   50   51      3     4 |   -0.61 [  -1.27,  -0.08]|   -1.98 [  -2.65,  -1.44]|   -0.79 [  -1.59,  -0.15]|   -1.43 [  -3.87,  +0.88]
  ALL 14 (descriptive)          83    546   59   59      7     4 |   -0.70 [  -1.34,  -0.16]|   -2.11 [  -2.77,  -1.55]|   -0.91 [  -1.74,  -0.26]|   -1.33 [  -3.61,  +0.82]
  ALL INCLUDED, M1_mid under (event,frame) clustering:   -0.61 [  -1.28,  -0.05] (clusters 51)

  FLAT / MOVING / PERP CLOSED / NO PERP (included series, descriptive, raw CI; the regime label uses the contemporaneous perp move, not tradable)
  flat         fills   47 ctrcts    305 clRR   33 events   3 | M1_mid   -0.44 [  -1.21,  +0.06] | M1_bid   -1.81 [  -2.69,  -1.20]
  moving       fills   24 ctrcts    165 clRR   19 events   3 | M1_mid   -1.05 [  -2.28,  +0.23] | M1_bid   -2.35 [  -3.48,  -1.17]
  perp closed  fills    3 ctrcts     30 clRR    1 events   1 | M1_mid   +0.00 [  +0.00,  +0.00] | M1_bid   -1.67 [  -1.67,  -1.67]
```

Fees (maker 0 vs taker, cents per contract; "taker entry" = the same fills if they had been taken at the fill price; "taker exit" = leaving at the next-frame bid mark by a taker):
```
  FEES (cents per contract; included series; maker fee from engine/fees.py with each market's own `fee` field; taker = what crossing would cost)
  series       maker flag maker fee taker@fill taker exit |  M1_mid gross M1_mid net maker M1_mid if taker entry M1_bid net taker exit
  KXGOLDW             [0]     0.000      1.789      1.807 |         -0.68            -0.68                 -2.47                 -3.68
  KXBRENTW            [0]     0.000      1.213      1.200 |         +0.43            +0.43                 -0.78                 -2.35
  KXCOPPERW           [0]     0.000      1.400      1.300 |         -1.50            -1.50                 -2.90                 -4.30
  KXGOLDMON           [0]     0.000      1.778      1.778 |         +1.50            +1.50                 -0.28                 -3.22
  KXBRENTMON          [0]     0.000      0.583      0.667 |         -0.83            -0.83                 -1.42                 -2.50
  KXGOLDDIRY          [0]     0.000      1.567      1.545 |         -1.28            -1.28                 -2.85                 -4.13
  KXWTIDIRY           [0]     0.000      1.200      1.400 |         -4.30            -4.30                 -5.50                 -7.93
  ALL INCL                    0.000      1.508      1.498 |         -0.61            -0.61                 -2.12                 -3.48
```

Capacity and realism:
```
  CAPACITY / REALISM (filled quotes, included series)
  spread in ticks at posting: mean 2.46, median 2.0; share exactly 2 ticks (bid and ask are the same price, a two-sided maker could not rest both): 64%; share >= 4 ticks 9%
  size at OUR side's touch (ybs for bids, yas for asks) at frame k, contracts: p25 14, median 104, p75 212; fills with touch size >= 50: 59%; filled qty per fill: mean 6.8, share that hit the 10-lot cap 50%
  rung-frames quoted 5661 (all 14 series); with any print in the interval 90 (1.6%); total print qty 6941; filled contracts (all 14, this variant) 546
  (rung, frame) pairs where BOTH the bid and the ask filled in the same interval: 13 of 61 filled (rung, frame) pairs
  mean half-spread 1.23c; mean static edge at posting +0.24c; mean M1_mid -0.61c; -> adverse move after the fill, M1_mid - static: -0.85c
```

Reading it. (1) The best well-populated cell, KXBRENTW > 72 h, is +0.46c at the mid and -1.09c at the bid mark, one event, one day. (2) KXGOLDW > 72 h has 9 clusters (one below the bar) and +0.03c [-0.09, +0.15]: a tight zero, 17 fills, 93 contracts. (3) KXGOLDDIRY is the largest cell and clearly negative at both marks: the static edge at posting was only +0.17c and the mid then moved against the fill by about 1.4c (the side rows pool all three series: bids -1.13c, asks -0.07c). (4) The END_mid column is one realisation of one underlying path: bids lose 10.5c and asks gain 8.3c pooled because the underlying moved the same way for every fill of an event (the side rows show it); pooled -1.43c has an interval of -3.87 to +0.88 and rests on 3 events. (5) The fee table shows maker 0 and taker about 1.5c per contract: a taker entry turns the pooled -0.61c into -2.12c, and a taker exit from the bid mark makes -1.98c into -3.48c.

## 5. Variants B and C (all printed in the .out.txt; no others were run)
| variant | quote-sides | fills / contracts (all 14) | included: fills / ctrcts / clRR / clEF | M1_mid pooled, included (raw 95%) | M1_bid pooled | pass cells | bankable | robust |
|---|---|---|---|---|---|---|---|---|
| A at or through, offset 1 | 11,322 | 83 / 546 | 74 / 500 / 50 / 51 | -0.61 [-1.27, -0.08] | -1.98 [-2.65, -1.44] | none | none | none |
| B strictly through, offset 1 | 11,322 | 72 / 487 | 65 / 448 / 46 / 48 | -0.91 [-1.63, -0.36] | -2.26 [-3.00, -1.68] | none | none | none |
| C at or through, offset 2 (spread >= 3 ticks) | 8,230 | 35 / 225 | 28 / 190 / 21 / 21 | -1.01 [-1.71, -0.42] | -2.65 [-3.54, -1.93] | none | none | none |

In B and C, as in A, the only cell with a raw or adjusted lower bound > 0 is KXGOLDMON > 72 h with 1 or 2 clusters. C has no cell with >= 10 clusters in an included series. Variant C is the only one in which a real two-sided maker could rest bid and ask at once (0% of its filled quotes at 2 ticks); it is also the worst at the mid.

## 6. What would have to be true for there to be edge, and the exact next test
Only one place even looks like a candidate, so the questions are about it: the **Brent weekly ladder (KXBRENTW), > 72 h, spread >= 3 ticks**. Its 13 clusters show +0.46c at the mid, +0.5c of static edge, and median touch size 500 contracts. For that to be real:
1. **Bid-mark break-even.** The fund marks longs at the best bid, so a quote one tick inside a 3-tick spread needs a next-frame mid markout of about +1.5c (the half-spread) to be flat at the mark, not +0.46c. It was -1.09c at the mark. A candidate must clear the mark, not the mid.
2. **Independence.** The cell is one event (the weekly closing 2026-12-24) on one UTC date. It needs at least 3 distinct weekly events and at least 30 rung x frame-run clusters, each with the adjusted lower bound on both M1_mid and M1_bid above 0. The 2026-12-24 weekly closes and its successor opens, so this accrues at one event a week.
3. **Capacity.** Fills here are 10 lots of an assumed 50% print share, in a ladder whose touch is 500 contracts deep (the fill is the print flow at or through our price, not queue position: an improving quote has 0 queue ahead only while nobody else improves). The recorder saw 28.5% of KXBRENTW's `vol` increase as prints; the unrecorded part is flow we can not see, some of which would also have filled a real quote. Real fill count and real adverse selection need the full tape.
4. **Two-sided posting.** 64% of filled quotes were at exactly 2 ticks, where the bid and ask are the same price, so a two-sided maker could not rest both; only spread >= 3 (variant C) can be posted two-sided and it measured -1.01c (-0.37c at KXBRENTW > 72 h: 9 clusters, raw CI -0.84 to +0.25).
5. **Fees.** Maker fee is 0 here, so none of the above is a fee effect; the taker cost (about 1.5c per contract) says never to take the other side to flatten.

**Exact next test (pre-register before running):** re-run `p8-nondaily-markout-2026-12-22.py` unchanged (same fill rule, same bar, min 10 clusters, N = 20) once the ledger holds at least three weekly events (the 12-24, 12-31 and 01-07 weeklies, so data through about 2027-01-10) AND a tape recorder that captures a materially larger share of prints on KXBRENTW, KXGOLDW and KXGOLDDIRY than the 8 to 28% seen here; if the pooled M1_bid for variant C (spread >= 3 ticks) across weekly Brent and gold is still below 0, retire the idea for these ladders. Do not add cells, buckets or horizons after looking. A separate engineering action (not mine, not done): record trades more completely for the weekly and year-end gold and Brent ladders and the six series with zero recorded prints, because most of this note's exclusions are a tape-coverage limit, not a finding.

## 7. Caveats, deviations and what did not carry over from the earlier note
- **Tiny n and one regime.** 101 frames, 2.5 days (Saturday, Sunday, Monday, the first 3 hours of Tuesday 12-22), 4 UTC dates. Each series is one event (one close), so 14 series are 14 realisations of 14 closes, three of which have enough fills to measure. 50 clusters are not 50 independent observations: the three events and four dates are the real count. Rung x frame-run clustering and (event, frame) clustering give nearly the same cluster counts here (50 vs 51) and nearly the same interval (-0.61 [-1.27, -0.08] vs [-1.28, -0.05]); neither handles the dependence of every fill of an event on the same underlying path.
- **Fills are replay fills,** not real fills: the paper broker's rule (print at or through our limit, taker on the other side, 50% of each print counts, an improving quote has 0 queue ahead), a hypothetical 10 lots, no other bots competing for the same print, no cancels or ttl. The recorder's prints are a thin sample of the true flow (recorded print contracts are 0.2% to 55% of the `vol` increase for the eight series that have any, and 0 for six series; unit of `vol` unverified), so n is a floor and the fills are the active moments. 68 of the 401 prints on these 14 series were listed in a step earlier than their own timestamp (engine/replay.py would drop them); they are used here, as in the earlier note (not re-split into a visible-only variant).
- **Marks.** Mid at k+1, k+2 and the last frame need a two-sided book there; a rung missing at that frame is unmarked (counts printed per cell: at most 2 per cell, all at M2). No rung of these series settles in the window (`data/meta/settled.json` has none of the 14), so there is no settlement markout and no hold-to-settlement. The best-bid mark falls back to 0.9 x last of the token held, as `Broker.mark` does.
- **Regime label** (flat / moving) is the contemporaneous perp move, a diagnostic and not a filter; it is descriptive only and was not adjusted for multiplicity. Perps for Brent, copper and natgas are closed about half the intervals; TTF has none.
- **Script changes after the first run, all disclosed:** (a) the first run printed the fee columns multiplied by 100 twice (taker fee 150c); I fixed the unit; no markout changed. (b) I added the tape-coverage census block and the late-print count (computes no markout and feeds nothing into the simulation; the pooled markout lines of the first and later runs are the same). (c) Nothing in the design, the bar, the cell count or the inclusion rule changed after the first run; the first run's included series and results are the ones reported.
- **Differences from the earlier note.** (1) Buckets changed (> 72 h, 24-72 h, < 24 h) and N is 20, not 18 (so 99.75%, not 99.72%); the < 24 h bucket is empty by the closes. (2) The earlier note's cluster was (event, frame); this one adds rung x frame-run as the primary and keeps (event, frame) as the second check. (3) A minimum of 10 clusters is part of the bar here; the earlier note had none and let three 1-cluster daily cells literally pass (and so would KXGOLDMON here). (4) Two extra horizons (M2, END). (5) The flat / moving threshold is per underlying here (same numbers as the earlier note's per-series thresholds for the underlyings they share: GOLD 0.0822%, WTI 0.1709%, BRENT 0.1570%, COPPER 0.1231%, NG 0.2667%, SILVER 0.1618%).
- **Anything wrong in the earlier note?** I found nothing wrong in its numbers (its perp-move thresholds and valid-interval counts reproduce exactly here). Two things do not carry over or are imprecise: its section 5 cites `data/cache/kalshi_series.json` for "maker fee 0 on all six", but that file only has category, fee type and multiplier; the maker flag is each market's `fee[2]` and `config/fund.json` maker_series (the value, 0, is right; the source was not). And its natgas perp mapping "assumed from the name" is confirmed by the `und` field (NG), so that caveat can go. Its "last-hour adverse selection" reading is supported: far from the close the daily >12 h cells were about -0.1c at the mid, as the long-dated ladders are here.
- **Not verified / not done:** the units of the `vol` field (so the coverage ratios are orders of magnitude); the depth books and queue ahead at the improved price (I used the summary best bid/ask and touch sizes in the snaps); taker-side or perp-hedged versions; any live or connector data; the other desks' fill models.
