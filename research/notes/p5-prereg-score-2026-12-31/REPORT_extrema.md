# REPORT_extrema — pre-registered scorer for P5's running max/min model (built 2026-12-25, frames to 12-25 20:48Z)

Paper only; read-only on `data/`, engine, strategies. New files only, all in this folder. Every number below was computed by
the scripts here (`dryrun_extrema.out.txt`, `coverage_now.out.txt`, `validation_extrema.out.txt`); nothing is hard-coded.
Neither this report nor the protocol claims any edge.

## 1. What was built

| file | what |
|---|---|
| `PROTOCOL_extrema.md` | written first, revised once before any outcome existed (revision log §8): horizons T-48/24/6/1h, window start parsed from the rule text, candle-seeded extreme, 14-day hourly vol (no floor, no multiplier) with a 0.75x-1.25x bracket, mid price, event = cluster, Brier / bias / clearing-row P&L, strata that never enter the headline, and the decision rule verbatim |
| `score_extrema.py` | `--dry-run` (no outcome read), `--score` (venue outcomes via `panel.outcomes`, silently skips unsettled events, writes `results_extrema.json/.md`), `--rehearsal-score` (pseudo outcomes, plumbing only, prints NO VERDICT). numpy only (2.5.3 installed; pandas not used). `--asof`, `--candles PATH` (frozen candle copy), `--out DIR`. Runs in about 1.5 s (dry run, score) |
| `validate_extrema.py` -> `validation_extrema.out.txt` | 8 groups of checks, 13 s, all hard checks pass (section 3) |
| `coverage_now.py` -> `coverage_now.out.txt` | the counts in section 2 |

The protocol hash is printed by the scorer in every result, so an edit after the fact is visible. The files are untracked; **commit
`PROTOCOL_extrema.md` and `score_extrema.py` before 12-31 19:30Z** so the git timestamp proves they predate the outcomes (I did not
commit: not asked).

### Deviation from the brief that you should know about (fixed in the protocol before any outcome)
The brief said the window start of monthly series is the first instant of the contract month. The rule text says otherwise: all
HIGHM/LOWM series read "after 5:20 PM ET on Dec 9, 2026 and before 12 AM ET on Jan 1, 2027", and the market `open` field is
2026-12-09T22:20:00Z (checked for all 80 HIGHM/LOWM rungs in the last frame: rule text == open, 0 differ). The AAA monthly series
read "from December 1, 2026". The scorer therefore parses each rung's rule text (`rule_after` / `rule_from` / `issuance` -> the
market `open`). A Dec 1 start would have hidden Dec 1-9 prints from the seed that the venue does not count. This also settles
how bug B1 is fixed in a future seat: the start is Dec 9 22:20Z for these contracts, not the month start. I still ran the brief's
Dec 1 test as a pure unit test of the seeding function (section 3, V2).

## 2. Dry-run coverage as of now (277 frames, 12-19 23:36Z to 12-25 20:48Z; candle cache fetched 12-25 00:57Z; tape from 12-24 10:27Z)

**Real closes.** All 24 events x 4 horizons = 96 event-horizons are `future` (the T-48h frame of the earliest close, 12-31 04:59Z,
is 12-29 04:59Z). Nothing real can be sampled yet; the table below is therefore a **rehearsal** of the same code with every event's
close moved to 12-25 21:48Z (T-1h = the latest frame), which exercises the identical sampling, seeding, vol and classification on
recorded frames. Its row counts say what the recorder holds, not what 12-31 will hold (the recorder keep-rule for the 30 path series
went live on 12-25 (the PM note counts 96-98 keep-rows per frame at 12:38Z and 270-299 from 14:41Z); frames before it hold a fraction of the rungs).

Rungs per series in the frames (latest frame 12-25 20:48Z):

| series | close | rungs ever framed | in latest frame | two-sided | one-sided | model |
|---|---|---|---|---|---|---|
| KXWTIHIGHM / LOWM | 01-01 04:59Z | 7 / 8 | 7 / 8 | 2 / 0 | 5 / 8 | perp WTI |
| KXBRENTHIGHM / LOWM | 01-01 04:59Z | 5 / 6 | 3 / 6 | 1 / 1 | 2 / 5 | perp Brent |
| KXGOLDHIGHM / LOWM | 01-01 04:59Z | 8 / 8 | 8 / **0** | 1 / 0 | 7 / 0 | perp gold |
| KXSILVERHIGHM / LOWM | 01-01 04:59Z | 8 / 8 | 8 / 8 | 1 / 1 | 7 / 7 | perp silver |
| KXCOPPERHIGHM / LOWM | 01-01 04:59Z | 8 / 8 | 8 / 8 | 2 / 0 | 6 / 8 | perp copper |
| KXNATGASHIGHM / LOWM | 01-01 04:59Z | 8 / 8 | 8 / 8 | 2 / 2 | 6 / 6 | perp HH gas |
| KXPLATINUMLOWM, KXPALLADIUMHIGHM (extra) | 01-01 04:59Z | 1, 1 | 0, 0 | 0 | 0 | perps |
| KXWTIMAX / MIN | 12-31 19:30Z | 10 / 12 | 10 / 12 | 10 / 0 | 0 / 12 | perp WTI, daily prints, **unseeded** |
| KXNGASMAX / MIN | 01-01 04:59Z | 7 / 5 | 7 / 5 | 4 / 1 | 3 / 4 | HH perp as proxy for EIA spot, **unseeded** |
| KXAAAGASMAXM / MINM | 12-31 04:59Z | 12 / 11 | 12 / 11 | 1 / 1 | 11 / 10 | **no model** |
| KXAAAGASMAX / MIN | 12-31 06:25Z | 13 / 7 | 13 / 7 | 0 / 0 | 13 / 7 | **no model** |
| KXDIESELMAXY / MINY | 12-31 04:59Z | 13 / 8 | 13 / 8 | 0 / 2 | 13 / 6 | **no model** |
| total | | 190 | 178 | **32** | 146 | |

Rehearsal row labels for the 18 model-mapped events (one label per row; headline = what enters the decision):

| horizon | events with a frame | rows | headline | touched | one_sided | window_unseeded | stale_ref | no_vol | rows on a closed perp |
|---|---|---|---|---|---|---|---|---|---|
| T-48h | 18 / 18 | 43 | 7 | 3 | 7 | 26 | 0 | 0 | 0 |
| T-24h | 18 / 18 | 30 | 4 | 7 | 2 | 17 | 0 | 0 | 25 |
| T-6h | 18 / 18 | 122 | 8 | 28 | 36 | 34 | 16 | 0 | 90 |
| T-1h | 18 / 18 | 114 | 7 | 23 | 34 | 34 | 16 | 0 | 90 |

Headline rows pooled over the four horizons came from only **6 events** (COPPERHIGHM 4, GOLDHIGHM 4, GOLDLOWM 3, NATGASLOWM 6,
PLATINUMLOWM 1, WTIHIGHM 8) on 5 underlyings. So with today's quote structure the `N >= 6` clause is borderline: **the most likely
12-31 verdict is "NOT SEATED (insufficient events)"** unless the denser frames from 12-29 add two-sided rungs. That is a property of
the rule and the book, not a finding about the model.

## 3. Validation (`validation_extrema.out.txt`; every hard check passes)

- **V1, formula vs Monte Carlo** (martingale lognormal, exact Brownian-bridge crossing probabilities, 400k paths x 24 steps, 15
  cases over both kinds, oil/gold/gas/silver/copper parameters, 2 to 60 days): z-scores from -1.51 to +1.57, max |gap| 0.0007,
  **2 of 15 beyond 1.5 SE (chance alone predicts 2.0)**, pooled z = -0.38, sum z^2 = 13.7 on 15 df (p about 0.55). I deliberately did
  not make "every case within 1.5 SE" a hard gate: an exact formula fails that 13% of the time per case, so with 15 cases a clean
  pass is the unlikely outcome. The hard gates are no case beyond 3 SE, pooled z within 1.5, the joint chi-square, and the raw count.
  Information, not gates: against a **log-driftless** MC the martingale formula reads 0.0012 low (S=80, B=86, 6 d, vol 0.27: MC 0.0366
  vs 0.0354, SE 0.0003), the form of the 1c bias the notes mention; the BGK daily-print shift removes 82% of the continuous-monitoring
  gap for six daily observations (MC 0.0217, continuous 0.0354, shifted 0.0192: an approximation, over-corrected here).
- **V2, window start and seeding.** `seed()` equals an independent brute-force loop over the raw candle file on **420** (perp, window
  start, kind) combinations (7 perps x 30 starts x 2 kinds, 0 mismatches). The brief's check: a December contract seeded from Dec 1
  gives gold hi 3855.80 / lo 3505.00 and WTI hi 87.70 / lo 75.16, equal to the max/min of the hourly highs/lows since Dec 1 (560 gold and 397 WTI candles at 12-24 12:00Z; at the last gold candle end, 572 candles and an empty tail, the match is exact). Unseeded cases are flagged, not silently seeded: windows starting Nov 1, Mar 4
  (KXWTIMAX issuance) and one hour before the first candle all return `candles_start`. Rule-text parsing: Dec 9 22:20Z, Dec 1 05:00Z
  (00:00 ET), issuance. Declared cost of excluding the straddling 22:00-23:00Z Dec 9 candle: it would change the seeded extreme for 1 of
  12 (perp, kind) pairs (silver high 47.104 vs 47.130; no live rung is between).
  **Not done as asked:** "three months of real perp candles" do not exist. The candle cache is a rolling 30 days (Nov 25 to Dec 24/25);
  the check ran on 30 window starts over that month instead.
- **V3** sampling: ok / 89-minute ok / 91-minute stale / future / missing / exactly 90 min ok, 90 min + 1 s stale; never picks a frame after
  the target. **V4** fee, YES/NO clearing P&L, `model-mid = 0.06` does not clear, Brier, bias, bootstrap determinism, binomial tail,
  reflect boundaries and monotonicity in vol. All against hand-computed values.
- **V5 look-ahead.** Poisoning 352 candles stamped after the frame (high x3 + 1000, low x0.1) leaves all 43 rows of 18 events byte-equal;
  a `Data` built with `asof` = the frame time reproduces the same rows; rows carry no outcome field; sampling is deterministic.
- **V6 outcomes.** `panel.outcomes` holds 30,003 results and **none** for these families (the only keys matching MAX/MIN/HIGHM/LOWM/HIT
  are `KXHORMUZMAX-26DEC20-*`, a transit-count market, and `KXWTIHIT-30DEC272359-73V81-YES`, payout 0, settled 12-21 15:51Z; an HIT race
  belongs to the other helper). Real-venue validation of the model is therefore **impossible today**. What was proved: the value shape is
  `[yes_payout, settle_ts]` (not a bare number as the brief assumed), the KXWTIHIT outcome joins its 77 frame rows by exact id,
  outcomes stamped after `asof` are ignored, an event with one rung settled is skipped, and `--score` today exits 0 with 0 scored
  events and "NOT SEATED (insufficient events, N=0 < 6)".
- **V7/V8 end-to-end on PSEUDO outcomes** (YES iff a perp candle crossed the barrier inside the window by a pseudo close of 12-24 12:00Z;
  recomputed independently for 52 rows, 0 differ). Real-shaped outcomes through the real `run_score` path reproduce the override path
  exactly. The model-vs-market numbers of this run are **meaningless** (the market prices the real 12-31 close while the pseudo close is
  7 days earlier; the run shows Brier model 0.0003 vs mid 0.0227 and 16 clearing rows only because of that mismatch). Do not quote them.
  The scorer prints "NO VERDICT" in this mode for that reason.

## 4. What the 12-31 / 01-01 scoring cannot answer (declared in advance)

1. **KXWTIMAX/MIN and KXNGASMAX/MIN** (open since March): the candle cache starts Nov 25, so every row is `window_unseeded` and sits in a
   secondary table only; they are settled on ICE daily settle / EIA spot prints, not on the perp, so even a seeded perp extreme would
   be the wrong object. The largest open interest in the mandate (KXWTIMAX) is therefore not in the headline.
2. **AAA gas/diesel path series (6 series, 64 rungs framed) have no model**: there is no AAA perp and the running-extremum model does not price
   them. They get a market-only Brier. The AAA path model (BARRIER-503) is a different thing and is not scored here.
3. **Perp vs venue basis is inseparable from model error.** The venue settles on Pyth 1-minute closes (HIGHM/LOWM), the model and the
   seed use the perp's own candles and index ticks. The desk's note on KXWTIHIT (not re-verified by me) says the perp printed above the
   barrier four days before a venue NO; the `touched` stratum measures exactly that (share of already-crossed rungs that resolved YES), and
   is excluded from the headline for that reason. Candle series definition (mark vs trade vs index) is not documented in the repo.
4. **Closed perps and holiday calendar time.** On the rehearsal frames 90 of 114-122 rows at T-6h/T-1h sit on a closed perp (oil, gas,
   copper closed for Christmas). `T` is calendar time, so for the 01-01 closes, whose last hours are CME holiday, the model gives
   variance to hours that cannot trade; the open/closed split is reported as a sensitivity, not corrected.
5. **Stale references.** The silver feed was frozen about 21 h at the T-6h rehearsal frame while the perp showed open: 16 rows
   (silver HIGHM/LOWM x 8) carry `stale_ref` and never score. Frames before 12-25 01:58Z carry no `ref_ts`; there the age is the upper
   bound since the previous different ref (flagged `ref_derived`). Gold LOWM had **0 rows in the latest frame** (8 rungs earlier):
   flicker still exists for some events.
6. **Power.** At most 14 HIGHM/LOWM events plus 4 daily-print events (WTIMAX/MIN, NGASMAX/MIN) on 8 underlyings; HIGHM and LOWM of one underlying share a path.
   The decision rule's first clause is a sign test on events (a no-skill model passes `>= 6 of 12` with probability 0.61; the scorer
   prints that number for the actual N), and the clearing P&L pools four correlated horizons of the same rung. A "SEAT" verdict
   would be necessary, not sufficient, evidence; a "NOT SEATED" is the safe reading. The scorer prints the pooled Brier gap with its
   cluster-bootstrap 90% interval next to the verdict.
7. **Candle cache rolls.** `perp_candles.json` is refreshed daily (last 12-25 00:57Z) over 30 days. The Dec 9 22:20Z window start falls out
   of the cache after about 2027-01-08; run `--score` before then, or freeze it: `cp data/cache/perp_candles.json <path>` and pass
   `--candles <path>`. The tape archive starts 12-24 10:27Z (append-only) and fills the gap between the last daily candle and each frame.
   Frames are kept forever in the panel, so frame loss is not an issue.
8. **Recorder.** Rungs not framed in the T-48..T-1h frames have no row. Rows exist only for the 30 keep-series with a quote side; rungs with no
   quote (the 5 Brent rungs the notes mention) are never in a frame. Early-resolved rungs (touched barrier) disappear from later frames.

## 5. How to run on 12-31 / 01-01

```
cd /home/claude/kalshi-capital && git pull && bash scripts/sync_data.sh      # as the role files say
cp data/cache/perp_candles.json /tmp/candles_20270101.json                      # freeze the rolling cache
python3 research/notes/p5-prereg-score-2026-12-31/score_extrema.py --dry-run   # coverage of the real horizons
python3 research/notes/p5-prereg-score-2026-12-31/score_extrema.py --score --candles /tmp/candles_20270101.json
python3 research/notes/p5-prereg-score-2026-12-31/validate_extrema.py          # plumbing still holds
```
Events settle at different times (12-31 04:59Z, 06:25Z, 19:30Z; 01-01 04:59Z) and the engine files a result with a delay; `--score` may
be re-run as results arrive, it only scores events whose sampled rungs all have a result, and it overwrites `results_extrema.*` (keep
copies if you want the history, and note that the freeze rule applies from the first run that sees any outcome).

## 6. Things I could not verify
- Any real outcome of these families (none exist); the model's calibration against the venue is untested here.
- The candle series' definition and its relation to Pyth/ICE/EIA.
- Whether the recorder keep-rule will frame every rung at every horizon on 12-29..12-31 (it was live for about 7 hours of frames at the time of
  writing); the dry run will show it from 12-29.
- The 14-day vol estimator was not re-validated beyond the desk's earlier bias measurement (-1.9pp at 24 h, SE 3.5-7.1pp) and the vol itself
  (WTI 0.27, gold 0.20, silver 0.37, HH gas 0.49 at the rehearsal frames) is a point estimate of calendar-time vol with 14 days of data.
