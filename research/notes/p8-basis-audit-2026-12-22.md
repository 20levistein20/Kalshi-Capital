# P8 settlement-source basis audit: perp `ref` vs where the daily ladders actually settle (2026-12-22, research, read-only)

Author: researcher, desk P8 (flow and market making). A measurement, not a trading claim: nothing below says any bot has or lacks an edge.
Reproduce: `python3 -I research/notes/p8-basis-audit-2026-12-22.py` from anywhere in the repo (about 60 s, deterministic: repeated runs, including from another working directory, give byte-identical output; the block bootstrap is seeded). **Every number in this note is printed by that script**, except the ones tagged *[read]* (file names and rules text read from the repo, not computed). The script reads only `data/snaps/*/*.json.gz`, `data/meta/{settled,rules,perp_tape}.json` and `data/fills/*.jsonl`; it writes nothing, calls no network and no Kalshi tool. Nothing in `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or `strategies/` was touched. Data end: last snapshot 2026-12-22 00:21:13Z, last tape row 00:44:40Z.

## 0. Counts, caveats, and what surprised me (read this first)

**Counts.** 96 snapshot frames (12-19 23:36Z to 12-22 00:21Z, `ok` true in all 96, spacing 29.7-46.6 min with one gap above 40 min). Six ladder series, 10,810 `greater` rung-rows, no other strike type. Ladder `und` equals the perp `und` for all six pairs (BRENT, WTI, GOLD, SILVER, COPPER, NG). 17 settled ids in `settled.json`: 14 in scope (Brent 4, copper 4, gold 2, WTI 4) plus 3 diesel ids (AAA-type source, skipped). The 12 settlement rows in `data/fills` agree with `settled.json` (0 mismatches); they add no rung that `settled.json` lacks. **So section 1 rests on 4 instrument-days, of which only 2 (Brent, WTI) give a two-sided bracket; gold and copper give a lower bound only.** Silver and natgas have **no** settled rung anywhere in the ledger, so for them the "basis" is ladder minus ref only and nothing says which side is right.
Section 2: 646 kept ladder-frame fits (event-frames; funnel in section 2); 541 are series-frames on the front event (primary), 105 are later-day events (secondary, not independent of the primary). Per series (front event): Brent 46 open + 48 closed, WTI 47 + 48, gold 96 + 0, silver 91 + 0, copper 41 + 29, natgas 49 + 46. Section 3 target frames (independent in the sense of distinct snapshots, each series from ONE settlement day): Brent 25, WTI 24, gold 74, silver 68, copper 26, natgas 32; effective n after autocorrelation 17, 16, 59, 41, 26 and **2** (natgas).

**Surprises (each is in the sections below).**
1. **`perp_tape` column 3 is the last trade, not a mid.** Row = `[ts, bid, ask, last, ref]`: col3 equals the snapshot's `last` in 506 of 506 same-second pairs, equals `(bid+ask)/2` in only 22, `mark` in 174; col4 = `ref` in 506 of 506.
2. **Brent: the settled ladder bracket lies entirely below the perp ref.** Brent settled in (88, 89] while the perp ref at 22:00:00Z was 89.32: settle minus ref is in **(−1.32, −0.32]** (−148 to −36 bps). The perp ref was outside the bracket by $0.32. The ladder's own open-perp basis (median −0.67, IQR −0.74 to −0.60) and the weekend closed-perp basis (−1.12) both lie inside that interval, which reproduces the desk's "$0.6-1.2 below". The bracket cannot tell −0.67 from −0.40.
3. **WTI shows no basis in open frames** (median −0.024, −3.0 bps, IQR −0.048 to +0.027) and its settled bracket (81.49, 81.99] contains the ref whichever of the two tape rows around 19:30Z is used. The Brent offset is not a "crude" offset. WTI is about 0 when open and −0.141 when the perp is closed (frozen ref).
4. **Natgas has by far the biggest offset: median −0.109 $/MMBtu = −344 bps (open), −0.157 = −479 bps (closed).** A ref-based fair at the ladder's centre rung is off by +41c (median). No natgas rung has settled, so this is unverified against any settlement.
5. **In the last two hours the ladders mostly disappear under the specified gates.** Share of event-frames with at least 5 qualifying rungs in the final 2 h to close: Brent 0.00, WTI 0.00, gold 0.00, silver 0.00, copper 0.00, natgas 1.00 (4 frames each). The requested "hours to close below 2" bucket is therefore empty for five of six series. WTI's `close` field is 23:30Z but its (assumed) print is 19:30Z; after the print the WTI ladder has 0-2 qualifying rungs in every frame (the 19:43Z frame has 3, too few to fit).
6. **The perp-quality gates never bind on open frames:** open-failing fits = 0 (open==1 always came with spread < 60 bps and |mid − ref|/ref < 1%). The only perp gate that mattered is `open == 1`.
7. **Gold's "basis" (median +0.51) is inside its own noise**: the frame-to-frame change in the offset has sd $1.22, while the perp's own 2-minute ref move has sd $1.52 and the ladder rungs are $10 apart.
8. **Natgas's trailing-median correction "works" (MAE 0.0982 → 0.0081) but its errors have lag-1 autocorrelation +0.86 (n_eff 2)**: the basis is trending (−0.116 first half to −0.085 second half), so this is one drift, not a constant.

**Caveats that bound every conclusion.**
- **One settlement day per series.** The perps reopened Sun 12-20 23:00Z; all open-perp frames are the 12-21 events (plus a handful of 12-22 frames). The weekend closed-perp frames have a frozen ref, so their offset is a stale-ref number, not a basis.
- **WTI's source time is an assumption.** The brief says 19:30Z; the rules text *[read]* says only "the daily settlement price for WTI crude oil (February 2027 contract) on December 21, 2026". The perp is titled "WTI Crude Oil" with no tenor *[read, P8-02 audit]*. The tape has rows at 19:28:42Z and 19:30:42Z (81.68 and 81.57), so the timing choice alone moves the interval; both are printed. INFERENCE (not measurable here): if the perp tracks a different month from the Feb-2027 contract the settle would carry a calendar spread that the ledger cannot show.
- **Pyth "close at 5:00 PM" timing**: I use the tape row at 22:00:00Z and print the ±5-minute range (Brent 89.32-89.34, gold 3618.8-3619.8, copper 5.4980-5.5005). Whether the 17:00 candle's close is the 22:00:00 or the 22:01:00 print is not in the data.
- **Snapshot timing.** Ladder quotes in a frame were fetched some 85-160 s after the frame stamp while the perp ref is at the stamp *[read, LESSONS + P8-02 audit; not re-verified]*. Section 4d shows the perp's own 2-minute move is 0.69-1.25 times the sd of the frame-to-frame change in the offset, so most of that jitter could be timing and perp noise (INFERENCE; I did not decompose it).
- **The centre is a fitted median of a normal CDF in price**, from mids. It is not a settlement forecast. Strike = `strike.floor` (checked equal to the rules-text threshold and the id suffix for all 17 settled ids). Rung quantisation and the strict `>` of the rules are ignored (at most half a tick).
- Frame-to-frame change sd counts only consecutive snapshots, same event, same perp class, at most 50 min apart.

## 1. Settlement brackets vs the perp ref at the settlement-source time (uses outcomes: information from after the frames, by construction)

Rule: "above K" resolves YES iff settle > K. Highest YES strike = lower bound L (settle > L); lowest NO strike = upper bound U (settle ≤ U). Basis = settle − ref/cs, as an interval from (L − ref, U − ref]. bps are of the ref. The tape ref is the row at or before the source time (the next row printed too).

| instrument-day | source time (UTC) | ref/cs at that row | bracket (settle in) | width | settle − ref ($) | settle − ref (bps) | with the ±5 min ref range | perp state at that row |
|---|---|---|---|---|---|---|---|---|
| Brent 12-21 (KXBRENTD, YES 88 / NO 89, 89.50, 90) | 22:00:00 (close field) | 89.32 (next row 89.32) | (88, 89] | **$1.00 = 112 bps** | **(−1.32, −0.32]** | **(−148, −36]** | (−1.34, −0.32] = (−150, −36] bps | book bid 0.8925 / ask 0.903 = 117 bps wide; snapshot open flag 1 before (21:47Z), 0 after (22:17Z) |
| WTI 12-21 (KXWTI, YES 80.49, 80.99, 81.49 / NO 81.99) | **19:30:00 ASSUMED** | 81.68 (row 19:28:42Z, 78 s before); 81.57 (row 19:30:42Z) | (81.49, 81.99] | **$0.50 = 61 bps** | (−0.19, +0.31] with 81.68; (−0.08, +0.42] with 81.57 | (−23, +38]; (−10, +51] | (−0.19, +0.53] = (−23, +65] bps | spread 2.4 bps, open 1 / 1 |
| Gold 12-21 (KXGOLDD, YES 3608, 3618) | 22:00:00 | 3618.80 | **settle > 3618, no upper bound** | not a bracket | **> −0.80** | **> −2** | > −1.80 | spread 0.3 bps, open 1 / 1 |
| Copper 12-21 (KXCOPPERD, YES 5.42, 5.44, 5.46, 5.48) | 22:00:00 | 5.4986 | **settle > 5.48, no upper bound** | not a bracket | **> −0.0186** | **> −34** | > −0.0205 | spread 6.4 bps, open 1 / 1 |

How wide each bracket is: Brent $1.00 (about 1.1% of price), WTI $0.50 (0.6%); gold and copper are one-sided and carry **no** information about how far *above* the ref the settle was. For gold the lower bound is only $0.80 below the ref (it says settle was not more than $0.80 under the ref, i.e. basis > −0.80); for copper it is $0.0186 under.
What the four days support, and no more: (a) Brent: the ref is *not* the settle, and the settle was between 0.32 and 1.32 *below* it. (b) WTI: the ref (either row) lies inside the bracket, so a zero basis is allowed, a basis up to +0.42 is allowed, and the data cannot separate them; the print time is assumed. (c) Gold and copper: consistent with a zero basis and with a large positive one; silver and natgas: nothing. The engine's `settled.json` timestamps are the engine's processing times (22:01:59Z Brent/copper, 22:11:59Z gold, 23:36:00Z WTI), not source times.

HINDSIGHT (outcomes were unknown at the frame): the last frame before the source time with at least 4 qualifying rungs, ladder centre vs bracket. These frames are 79-198 min before the source time, so this is a weak check, not a settlement forecast.

| | frame | min before source | rungs | centre | perp ref in that frame | centre in bracket? | ref in bracket? |
|---|---|---|---|---|---|---|---|
| Brent | 18:42Z | 197.9 | 4 | 88.4074 (w 0.4650) | 89.0100 | inside (88, 89] | outside (above) |
| Gold | 19:43Z | 136.6 | 4 | 3618.6047 (w 10.0367) | 3616.9000 | inside (>3618) | outside (below) |
| Copper | 19:43Z | 136.6 | 4 | 5.4840 (w 0.0164) | 5.4885 | inside (>5.48) | inside |
| WTI | 18:11Z | 78.7 | 4 | 81.1823 (w 0.5115) | 81.2400 | outside (81.49 not reached) | outside |

WTI around the print (HINDSIGHT; 3-rung fits are exactly determined, not evidence): 18:42Z centre 81.504 (ref 81.490), 19:12Z centre 81.512 (ref 81.520), both pre-print with 3 rungs; **19:43Z, after the assumed print, centre 81.743 (w 0.159) while the perp ref was 81.480**, i.e. the ladder centre is inside the settled bracket (81.49, 81.99] and the ref is just below its lower edge. At 20:14Z, 20:44Z and 21:16Z only 2 qualifying rungs remain and at 21:47Z-23:20Z none. The perp ref itself ran 81.52 (19:12Z frame), 81.68 (tape 19:28:42Z), 81.57 (tape 19:30:42Z), 81.48 (19:43Z frame), then 81.57, 81.67, 81.76, 81.86 at the 20:14Z, 20:44Z, 21:16Z and 21:47Z frames: the tape row chosen for the source time moves the WTI basis interval (−0.19, +0.31] to (−0.08, +0.42].

## 2. Ladder centre c minus perp ref/cs, every eligible frame (uses only the frame's own snapshot)

Method *(fixed before looking at results)*: per (series, event, frame) take the two-sided `greater` rungs with mid = (yb+ya)/2 in [0.03, 0.97], spread ≤ 5c, yb and ya present and > 0; require ≥ 5 rungs; least squares of mid on Φ((c−K)/w), free c and w > 0 (bounded, multi-start). Perp class: **open-ok** = `open==1`, spread < 60 bps, |mid−ref|/ref < 1%; **closed** = `open==0`; open-failing = open but failing the quality gates (0 cases). c − ref/cs in dollars of underlying (cs from the snapshot); front event = earliest close among the events with a kept fit in that frame.
Fit checks that passed: synthetic noise-free ladders recovered (max |c err|/w 1.2e-8, 0 failures in 188); on 60 random real fits the optimiser was never worse than a brute-force grid minimum (0 of 60); in-sample fit rms over all 646 kept fits: median 0.99c, p90 1.92c; 5 of 646 centres fall outside the rung strike range; 0 fits failed or hit a bound.

Funnel (event-frames): Brent 119 seen, 10 with < 5 rungs, 48 closed + 61 open-ok kept; WTI 190 seen, 34 < 5 rungs, 73 closed + 83 open-ok; gold 118 seen, 12 < 5, 106 open-ok; silver 116 seen, 11 < 5, 105 open-ok; copper 109 seen, 35 < 5, 29 closed + 45 open-ok; natgas 109 seen, 13 < 5, 46 closed + 50 open-ok. (No gold or silver fit fell in a closed-perp frame.)

### 2a. Primary table (one fit per series-frame; n fits = n frames in every row)
`IQR` = p25..p75. `sd chg` = sd of the frame-to-frame change in c − ref, in dollars (bps) [n changes]; a change is assigned to the later frame's hours bucket.

| series | perp | hrs to close | n | median c − ref ($) | IQR ($) | median (bps) | sd chg $ (bps) [n] | median w $ |
|---|---|---|---|---|---|---|---|---|
| Brent | open-ok | all | 46 | **−0.6695** | −0.7402 .. −0.5950 | −75.4 | 0.0805 (9.1) [42] | 1.3643 |
| Brent | open-ok | > 6 | 41 | −0.6898 | −0.7466 .. −0.6235 | −77.5 | 0.0726 (8.2) [37] | 1.3773 |
| Brent | open-ok | 2-6 | 5 | −0.5444 | −0.6452 .. −0.4969 | −61.4 | 0.1359 (15.3) [5] | 0.6334 |
| Brent | open-ok | < 2 | 0 | no fit (< 5 qualifying rungs) | | | | |
| Brent | closed | all (all > 6) | 48 | **−1.1175** | −1.1405 .. −1.1057 | −125.3 | 0.0240 (2.7) [46] | 1.5520 |
| WTI | open-ok | all | 47 | **−0.0241** | −0.0480 .. +0.0271 | −3.0 | 0.0826 (10.2) [44] | 1.2552 |
| WTI | open-ok | > 6 | 46 | −0.0251 | −0.0480 .. +0.0235 | −3.1 | 0.0828 (10.2) [43] | 1.2580 |
| WTI | open-ok | 2-6 | 1 | +0.0880 | n = 1 | +10.8 | n/a [1] | 0.5841 |
| WTI | closed | all (all > 6) | 48 | −0.1411 | −0.1692 .. −0.1292 | −17.4 | 0.0211 (2.6) [46] | 1.2894 |
| Gold | open-ok | all | 96 | **+0.5053** | −0.0298 .. +0.8739 | +1.4 | 1.2188 (3.3) [94] | 46.0930 |
| Gold | open-ok | > 6 | 89 | +0.4905 | −0.0206 .. +0.8584 | +1.3 | 1.2276 (3.4) [87] | 46.4597 |
| Gold | open-ok | 2-6 | 7 | +0.5460 | +0.0470 .. +0.7588 | +1.5 | 1.1866 (3.3) [7] | 15.4128 |
| Silver | open-ok | all | 91 | −0.0035 | −0.0305 .. +0.0120 | −0.8 | 0.0417 (9.7) [88] | 0.9220 |
| Silver | open-ok | > 6 | 85 | −0.0035 | −0.0312 .. +0.0121 | −0.8 | 0.0421 (9.8) [82] | 0.9247 |
| Silver | open-ok | 2-6 | 6 | −0.0046 | −0.0237 .. +0.0066 | −1.1 | 0.0370 (8.8) [6] | 0.3481 |
| Copper | open-ok | all | 41 | **−0.0064** | −0.0082 .. −0.0049 | −11.6 | 0.0028 (5.0) [38] | 0.0554 |
| Copper | open-ok | > 6 | 35 | −0.0073 | −0.0085 .. −0.0051 | −13.3 | 0.0029 (5.2) [32] | 0.0571 |
| Copper | open-ok | 2-6 | 6 | −0.0052 | −0.0066 .. −0.0038 | −9.4 | 0.0021 (3.9) [6] | 0.0261 |
| Copper | closed | all (all > 6) | 29 | +0.0028 | +0.0010 .. +0.0062 | +5.0 | 0.0023 (4.3) [27] | 0.0715 |
| Natgas | open-ok | all | 49 | **−0.1092** | −0.1156 .. −0.0856 | −344.1 | 0.0043 (13.4) [47] | 0.0830 |
| Natgas | open-ok | > 6 | 37 | −0.1127 | −0.1170 .. −0.1044 | −355.3 | 0.0045 (14.0) [35] | 0.0890 |
| Natgas | open-ok | 2-6 | 8 | −0.0835 | −0.0849 .. −0.0831 | −259.3 | 0.0037 (11.4) [8] | 0.0425 |
| Natgas | open-ok | < 2 | 4 | −0.0838 | −0.0852 .. −0.0832 | −260.5 | 0.0043 (13.3) [4] | 0.0112 |
| Natgas | closed | all (all > 6) | 46 | −0.1569 | −0.1655 .. −0.1478 | −479.2 | 0.0034 (10.5) [45] | 0.1159 |

Reading it: for **open perps**, the offset in dollars is large and stable only for **Brent (−0.67, IQR −0.74 to −0.60, median w 1.36)** and **natgas (−0.109, in bps the largest)**; copper is small in dollars (−0.0064, 11.6 bps) but a median 0.115 of the ladder width; WTI, silver and gold are zero within the noise (gold's IQR straddles zero and its frame-to-frame sd of $1.22 is about 2.6% of w). For **closed perps** (weekend, ref frozen at the last print) the offset is a different number: Brent −1.12, natgas −0.157, WTI −0.141, copper +0.003. The "closed" frames also include the 22:17Z and 22:49Z frames of 12-21 (Brent 2, WTI 2 front fits) when the energy perps were in their daily break. The sd of frame-to-frame changes is smaller when the perp is closed (Brent 0.0240 vs 0.0805 open, WTI 0.0211 vs 0.0826, copper 0.0023 vs 0.0028, natgas 0.0034 vs 0.0043): with a frozen ref that sd is the ladder's own wander, and the rest of the open-perp sd is ref movement between the stamp and the quote fetch plus fit noise (INFERENCE; see 4d).
Buckets: hours-to-close above 6 and 2-6 are populated for every series; **below 2 is populated only for natgas (4 frames)** because the other ladders have fewer than 5 qualifying rungs by then (counts in section 0 point 5; the median qualifying-rung count at < 2 h is Brent 2.0, WTI 0.0, gold 2.5, silver 1.5, copper 2.5, natgas 8.5). WTI's 2-6 h bucket has 1 fit.

### 2b. Later-day events (secondary; the same frames as 2a, not independent)
Brent open-ok n 15: median −0.6430, IQR −0.6688 .. −0.5613, −72.6 bps, sd chg 0.0814 [14]. WTI open-ok n 36: −0.0179, IQR −0.0628 .. +0.0635, sd chg 0.0967; WTI closed n 25: −0.1681. Gold open-ok n 10: +0.1236, IQR −0.5397 .. +0.8764. Silver n 14: +0.0123. Copper n 4: −0.0052. Natgas n 1: −0.0968. The later-day (12-22) Brent ladder shows the same offset as the 12-21 one (−0.64 vs −0.67), and per event first-half vs second-half medians (script 2d): Brent 12-21 open-ok −0.7505 then −0.6585; natgas 12-21 open-ok −0.1158 then −0.0852; copper −0.0077 then −0.0056; WTI −0.0414 then −0.0258.

### 2c. WTI around the assumed print
All 47 open-ok and 48 closed WTI front fits are pre-print (hours to close 5.8-29.3 and 24.7-47.9). There is **no** post-print WTI fit: after the assumed 19:30Z print the ladder has at most 3 qualifying rungs.

## 3. Is the basis a correctable constant? (no look-ahead: predictors known at frame j)

Design *(fixed in advance)*: front-event open-ok fits only. Target = ladder centre c_j at frame j. Predictors: `raw` = ref_j/cs (the perp at the same frame); `med12` = ref_j/cs + median(b) of the 12 immediately preceding eligible fits of the same event, b = c − ref/cs; `last1` = ref_j/cs + b_{j−1}. Gates: frame j is the next snapshot after j−1 (gap ≤ 50 min), the 12 history fits span ≤ 8 h, all open-ok, same event. A target needs 12 earlier fits in its event, so the first 6 hours after the perp reopens are never scored. Error share of w = mean(|err|/w_j), with w_j the fitted width at the target frame. `ref_j` is the same-frame ref, so this is a **nowcast of the centre** (the bot knows the ref; it is correcting the level it feeds the model); the true one-frame-ahead forecast with the stale ref_{j−1} is in the sensitivity block. Gate counts: Brent 21 of 46 open-ok fits had < 12 earlier fits (25 targets kept), WTI 23 of 47 (24), gold 22 of 96 (74), silver 23 of 91 (68), copper 15 of 41 (26), natgas 17 of 49 (32); no other gate removed a target.

| series | n target frames (all ONE event) | n_eff after autocorr. | MAE raw $ (bps, share of w) | MAE med12 $ (bps, share of w) | MAE last1 $ (share of w) | med12 beats raw (frames) | mean(\|raw\|−\|med12\|) $ [90% block-bootstrap CI] | mean signed error raw / med12 $ | median w $ |
|---|---|---|---|---|---|---|---|---|---|
| Brent | 25 | 17 | 0.6517 (73.5, 0.660) | **0.0697 (7.9, 0.077)** | 0.0719 (0.079) | 25/25 | +0.5820 [+0.5155, +0.6401] | −0.6517 / +0.0576 | 1.0907 |
| WTI | 24 | 16 | 0.0689 (8.5, 0.077) | 0.0732 (9.0, 0.082) | 0.0825 (0.089) | 12/24 | −0.0042 [−0.0144, +0.0066] | +0.0197 / +0.0509 | 1.0026 |
| Gold | 74 | 59 | 0.8224 (2.3, 0.023) | 0.7277 (2.0, 0.021) | 0.9083 (0.028) | 46/74 | +0.0947 [+0.0020, +0.2059] | +0.3389 / −0.0395 | 43.6806 |
| Silver | 68 | 41 | 0.0267 (6.2, 0.035) | 0.0256 (6.0, 0.035) | 0.0286 (0.039) | 33/68 | +0.0011 [−0.0038, +0.0054] | −0.0068 / +0.0018 | 0.8884 |
| Copper | 26 | 26 | 0.0061 (11.1, 0.143) | **0.0020 (3.7, 0.048)** | 0.0025 (0.055) | 23/26 | +0.0041 [+0.0028, +0.0049] | −0.0061 / +0.0008 | 0.0490 |
| Natgas | 32 | **2** | 0.0982 (306.6, 2.564) | 0.0081 (25.3, 0.139) | 0.0036 (0.079) | 32/32 | +0.0900 [+0.0789, +0.1004] | −0.0982 / +0.0070 | 0.0686 |

Lag-1 autocorrelation of the med12 errors: Brent +0.18, WTI +0.19, gold +0.11, silver +0.25, copper +0.01, **natgas +0.86**; of the raw errors: Brent +0.45, WTI +0.15, gold +0.12, silver +0.18, copper +0.13, natgas +0.95. n_eff = n(1−ρ)/(1+ρ). Target frames span: Brent 12-21 05:55Z-18:11Z, WTI 05:55Z-17:40Z, copper 05:55Z-18:42Z, natgas 05:55Z-21:47Z, gold 12-20 05:41Z-12-21 19:12Z, silver 12-20 08:15Z-12-21 18:42Z. The bootstrap resamples consecutive blocks of 4 (4,000 resamples, seed 20261222), so the CIs are indicative with n_eff this small.

Sensitivity (same gates): a 6-frame median gives MAE Brent 0.0654 (raw 0.6517), WTI 0.0727 (0.0689), gold 0.7184 (0.8224), silver 0.0263 (0.0267), copper 0.0020 (0.0061), natgas 0.0054 (0.0982). With the **stale** ref_{j−1} (a true one-frame-ahead forecast) the 12-frame correction gives MAE Brent 0.1531 vs raw ref_{j−1} 0.6641, WTI 0.1245 vs 0.1256, gold 2.9372 vs 3.0318, silver 0.0719 vs 0.0742, copper 0.0051 vs 0.0081, natgas 0.0132 vs 0.0975: the correction removes the level offset, and what is left is the perp's own 30-minute move, which a basis cannot fix.
LOOK-AHEAD reference (a whole-sample median applied to every target; not usable by a bot): Brent −0.6629, MAE 0.0714 (0.076 of w); WTI −0.0130, 0.0687 (0.077); gold +0.5053, 0.6750 (0.019); silver −0.0041, 0.0264 (0.035); copper −0.0060, 0.0020 (0.045); natgas −0.0978, 0.0136 (0.391). The trailing 12-frame median matches this floor for Brent (0.0697 vs 0.0714) and copper (0.0020 vs 0.0020); for natgas it beats the whole-sample constant (0.0081 vs 0.0136) because the basis drifted and a trailing window follows a drift, which is also why last1 (0.0036) is better still.

**Verdict (measurement):** the basis is a usable constant in the sense of the test only for **Brent** (MAE 0.652 → 0.070, 73.5 → 7.9 bps, 0.660 → 0.077 of w, 25 of 25 frames; but 25 frames from one day with n_eff 17), **copper** (0.0061 → 0.0020, 0.143 → 0.048 of w, 23 of 26, a $0.004/lb effect) and **natgas** (0.0982 → 0.0081 on a drifting basis, n_eff 2, the last-frame predictor beats the 12-frame median). **WTI and silver have no constant to correct** (raw and corrected MAE equal within the CI; WTI's correction loses 12 of 24), and **gold's** 0.822 → 0.728 is borderline (CI lower edge +0.002; 0.023 → 0.021 of w). Brent's closed-perp basis (−1.12) and open-perp basis (−0.67) differ, so a correction learned in one perp state cannot be carried into the other; and the whole test is one settlement day per series.

## 4. What this implies (measurement, not an edge claim)

**4a. A fair that uses the perp ref as the settle level with basis 0.** *[read]* All eight strategy files in `strategies/p8_flow/` (fade p8_ladder_overreaction_fade.py plus m1-m3, maker p8_perp_ladder_maker.py plus m1-m3) set `S = ref / cs`, commented "the index the ladder settles off". Section 1 refutes that for Brent (one day: settle in (88, 89], ref 89.32) and cannot test it for the others. Suppose such a fair uses the ladder's own width but assumes basis 0; the rung struck at the ladder centre (K = c) is then priced Φ(−b/w) instead of 0.50. Per open-ok front fit:

| series | n | median b/w | median error (c) | median \|error\| (c) | p90 \|error\| (c) | share of fits with \|error\| > 5c |
|---|---|---|---|---|---|---|
| Brent | 46 | −0.533 | **+20.30** | 20.30 | 26.56 | 1.00 |
| WTI | 47 | −0.019 | +0.75 | 1.51 | 5.30 | 0.15 |
| Gold | 96 | +0.011 | −0.46 | 0.64 | 2.13 | 0.00 |
| Silver | 91 | −0.004 | +0.17 | 1.12 | 2.61 | 0.02 |
| Copper | 41 | −0.121 | +4.82 | 4.82 | 7.56 | 0.49 |
| Natgas | 49 | −1.340 | **+40.98** | 40.98 | 49.91 | 1.00 |

Positive = the ref-based YES fair is too high at the centre rung (the ladder sits below the ref). The natgas row at hours-to-close below 2 (n = 4): median |error| 50.00c, i.e. the ref-based fair is at 0 or 1 where the ladder is at 0.5, because the ladder width has shrunk to $0.011 while the offset is $0.084. So a ref-based fair on **Brent and natgas** is mis-centred by 0.5 and 1.3 ladder widths, on **copper** by 0.12 widths (about 5c at the centre), and on **WTI, gold and silver** by less than the fit noise (median |error| 1.51c, 0.64c, 1.12c). For a bot with a ref-based fair that books the gap between that fair and the ladder price as "edge", on Brent or natgas most of what it books near the centre is this offset, which was already seen once (the P8-02 audit decomposed 20.0c of a 32.6c Brent edge as centre, not vol; that figure is from that note *[read]*; here the median centre-rung error is 20.3c). The ledger's usual held-out ladder error is 0.9-1.6c (4b below), so an apparent edge of that size is a basis flag in the sense of LESSONS ("a booked edge several times the usual one is a model error"). Natgas cannot be tied to a settlement from the ledger; in LESSONS the P3-01 post-mortem *[read]* reports the same −0.14 gap and names an untested Pyth feed.

**4b. A ladder-fit fair (centre and width from the ladder itself).** It carries no perp basis, so Brent, natgas and the closed-perp frames are mis-centred by 0 by construction. What it costs and what it still assumes:
- *Interpolation error.* Leave-one-out (hold out one rung, refit the other ≥ 4, predict its mid), open-ok front fits: mean absolute error in cents, all / interior / end rungs, held-out predictions: Brent 1.42 / 1.36 / 1.66 (490), WTI 1.26 / 1.16 / 1.67 (448), gold 1.44 / 1.39 / 1.78 (1,534), silver 1.36 / 1.13 / 2.28 (908), copper 1.61 / 1.50 / 1.96 (345), natgas 0.91 / 0.86 / 1.49 (1,150); p90 absolute error 1.91-3.11c; in-sample fit rms median 0.96-1.64c. This is the ladder against its own quotes, not against a settlement; by LESSONS an edge above about twice the held-out error is a bug flag, and below that it is not distinguishable from this.
- *Centre jitter.* The sd of the frame-to-frame change in the offset is 0.026-0.066 of the fitted width (Brent 0.059, WTI 0.066, gold 0.026, silver 0.045, copper 0.050, natgas 0.052); the median |offset|/w is Brent 0.491, natgas 1.316, copper 0.115, WTI 0.034, silver 0.022, gold 0.014. The perp's own 2-minute ref move has an sd of $0.0559 (Brent), 0.0570 (WTI), 1.5202 (gold), 0.0333 (silver), 0.0028 (copper), 0.0032 (natgas), which is 0.69 / 0.69 / 1.25 / 0.80 / 1.01 / 0.76 of the sd of the 30-minute change in the offset; so a ladder-fit centre is, at that level, as noisy as the quote-timing mismatch (INFERENCE as to cause).
- *What it still assumes.* That the ladder's centre is the settlement's median. The only settlement evidence in the ledger is Brent: the ladder-implied offsets (−0.67 open, −1.12 closed) are inside the settled interval (−1.32, −0.32], while the ref is not. For gold and copper the ladder centres in the last pre-settle frame were inside the one-sided brackets (hindsight, 137 min before) and for WTI it was below the bracket 79 min before the print (the ref was too). Nothing settles silver or natgas.
- *Availability.* It needs ≥ 5 qualifying rungs: it is available in 97%, 87%, 93%, 95%, 70% and 87% of Brent, WTI, gold, silver, copper and natgas event-frames more than 6 h from close, 62%, 12%, 88%, 75%, 75% and 100% at 2-6 h, and **0% for five of six series inside 2 h** (natgas 100%). On WTI it is gone after the print. A bot that needs the fit has no fair when the position is riskiest (LESSONS, P8-03), and a bot that falls back to the ref in the last two hours falls back to exactly the offset above.
- *By construction* a fit-based fair priced against the same ladder has an expected gap of about 0 on every rung (it is the market's own cross-section); it is a sanity bound or a centre estimate for a vol model, not an independent value (LESSONS "judge makers by markout against an independent value").

## 5. Look-ahead statement
- Section 1 uses settlement outcomes (post-frame information) by definition; the "HINDSIGHT" lines judge frames with outcomes that were not known at those frames. The ±5-minute ref range also uses tape rows after the source time.
- Section 2: each fit uses only that frame's own snapshot (ladder quotes and the perp quote stored in the same file). Hours-to-close uses the static `close` field. The WTI pre/post-print flag uses the assumed 19:30Z (a calendar assumption, not an outcome). The front-event choice uses only the events present in the frame.
- Section 3: the correction at frame j uses b from frames j−12..j−1 only; the target c_j and the same-frame ref_j are the only same-frame inputs (the ref is observable at j; the centre is the thing being predicted). The "LOOK-AHEAD reference" lines use the whole sample and are labelled; they are not used for any verdict. The pooled bootstrap, autocorrelation and n_eff use the whole sample for diagnostics only.
- Section 4 reuses the section 2 fits (4a, 4b, 4c); 4d uses tape rows only to measure the perp's own 2-minute moves.

## 6. Not done / limits
- No settlement exists for silver, natgas or any weekly/monthly ladder, so no claim about which of ladder and perp is right is made for them. Diesel (3 settled ids on an AAA-type source) was skipped as not in the brief.
- Only the six daily series were fitted; weekly (`KXBRENTW`, `KXWTIW` has no `greater` rungs) and month-end ladders are not in scope, and no drift-to-expiry model was fitted.
- I did not decompose the offset's jitter into fit noise, quote-timing mismatch and genuine basis change (4d is a bound, not a decomposition).
- The WTI interval rests on an assumed print time and on a perp whose tenor is not in the ledger; the engine's own `settled.json` timestamp (23:36:00Z) is not the source time.
- Fit centre is the median of a normal CDF in price; a lognormal or a fat-tailed form would shift c by a fraction of the width at most for symmetric ladders and by more for the narrow late-day ladders (not tested).
- n = 4 instrument-days with 2 two-sided brackets, 1 settlement day per series in the open-perp sample. This audits an input; it cannot prove any bot's P&L.
