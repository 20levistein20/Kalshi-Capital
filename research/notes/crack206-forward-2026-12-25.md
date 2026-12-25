# CRACK-206 forward log, 2026-12-25 (P4 quant): the December gasoline CPI ladder with the engine's own frames — A LOG, NOT AN EDGE CLAIM

Script `research/notes/crack206-forward-2026-12-25.py` (`python3 -I` from the repo root, ~4 s, seed 206, 200,000 draws), raw output `research/notes/crack206-forward-2026-12-25.out.txt` (md5 `7cdc009b20bd5b92a9eb16c96aeea615`, two runs byte-identical). Read-only: `data/snaps` (260 frames, 12-19 23:36Z .. 12-25 12:08Z), `data/meta/settle_values.json`, the committed AAA csv and the CRACK-206 files. Nothing under `data/ engine/ fund/ config/ scripts/ tests/ strategies/` touched, no Kalshi connector call, nothing committed. Every number below is in the `.out.txt`.

**This is ONE expiry (December 2026, resolves 2027-01-13) and ONE path of seven unknown AAA prints. It cannot prove an edge. It can only fail to refute, or refute, the pre-registered claims.**

## 0. Pre-declared kill tests for this refresh (written BEFORE the model was run; I had read the raw frame quotes, not any model output)

CRACK-206's three tests, restated unchanged (they resolve only with the Dec CPI on 2027-01-13; nothing in this refresh can pass or fail them):
1. **Wing claim**: FRED CUSR0000SETB01 Dec 2026 > 318. Killed if the print is <= 318.
2. **Mapping claim**: `e = ln(NSA_Dec/NSA_Nov) − ln(AAA Dec mean/AAA Nov mean)`; supported if |e| < 0.011, falsified if |e| >= 0.011.
3. **Seasonal-ratio read** (information): implied `r = SA_Dec / (NSA_Dec × 1.03045)` in [1.045, 1.060] confirms the prior; outside drops it.

New for this refresh (the only one evaluable today):
4. **Staleness test**: if the model centre (base Monte Carlo median, new inputs) and the ladder centre on the latest frame (12-25 12:08Z) differ by more than **2.0 index points**, the 12-22 agreement was a coincidence of staleness and the "centre already matches" premise is dead. Ladder centre is declared as the 0.5 crossing of the rung mids with the bot's probit-linear definition (primary); the all-rung probit OLS median is reported as a second read. If the two straddle 2.0 the test is "not decisive", not a pass.
5. **Edge-reading rule** (my addition, from the W51 letter): a rung counts as a candidate only if its base EV (either side) is positive for both one lot and the displayed size, AND positive if the ladder's own leave-one-out P were true, AND not worse than −(base edge) in the declared stress run. Otherwise it is logged and not claimed.

## 1. December AAA observed prints (section 1 of the .out)

- **24 observed days**: 12-01..12-21 are the csv's 21 mids exactly as in the declared run; 12-22 **3.3506**, 12-23 **3.3592**, 12-24 **3.3541** come from `settle_values.json` (`KXAAAGASD-26DEC22/23/24`). **Observed mean 3.42200** (sum 82.1279). Nov mean 3.82567 (30 days). No December print after 12-24 exists (12-25 not yet settled).
- csv vs settle: the 51-day csv has **no row after 12-21**, so there is nothing to disagree for 12-22..24. Where both exist: 12-20 identical (3.3424); **12-21 differs: csv mid 3.3425 (a 0.5c bracket) vs settle 3.3403, +0.0022**. Replacing it would move the Dec mean by −0.00007 $ (about −0.007 index pts); the declared inputs were kept.
- Second source (the 12-24 rebuild `p4-aaa-history-2026-12-24-d24/gas_prints.csv`, bracket mids) vs settle: 12-22 +0.0019, 12-23 −0.0017, 12-24 −0.0016 (it is bracket mids, `settle_values` is the print; I used the print). It equals the 51-day csv on 12-01..12-21 to 0.0000.
- Measurement error left in the 21 csv days: 10 December rows are bracket-width fixtures (half-widths sum 0.0550 $); if all errors had one sign the Dec mean moves 0.0018 $ = at most about 0.17 index pts (my arithmetic, printed in the .out).
- **Quirk of the declared input, kept**: the csv lists 12-21 before 12-19 and 12-20, so the declared "51-day 1-day sd" (**0.0123**) is a pstdev of file-order differences; date-sorted it is 0.0121. Kept at 0.0123 as declared.

## 2. The KXUSGASCPI ladder in the ledger (section 2 of the .out; all 178 frames listed line by line there)

- **The ledger does not hold the 15-rung ladder.** 178 of 260 frames contain at least one KXUSGASCPI rung (first 12-20 14:50Z). Only rungs with 24h volume are recorded: T314 only (12-20 14:50Z .. 12-21 14:36Z, 47 frames); T324 only (12-22 15:13Z .. 12-23); T324+T326 from 12-24 00:24Z; **five rungs (T322, T324, T326, T328, T330) in all 24 frames of 12-25**. **T316, T318, T320 appear in no frame; T314 last appears 12-21 14:36Z (0.94/0.95, 1/1 lots).** So the three claimed wings (>314, >316, >318) cannot be priced from the ledger today. Fee field on the rungs `['k', 1.0, 0]`: the standard taker fee.
- **Latest frame 12-25 12:08Z** (bid / ask (size bid / size ask), last): T322 0.81/0.99 (48/1.01) last .89 · T324 0.59/0.97 (0.39/21) last .63 · T326 0.38/0.51 (1.2/5) last .41 · T328 0.14/0.58 (1/2.01) last .59 · T330 0.05/0.08 (28/1) last .07. Spreads 0.18, 0.38, 0.13, 0.44, 0.03.
- **Stale or live (12-25's 24 frames; unchanged-bid / unchanged-ask counts out of 23 frame steps):**
  - T322: 19 / 19; bid .80-.82, ask .89-.99. T324: 19 / 20; bid .58-.61, ask .90-.97 (ask is a wide placeholder-like quote, 21 lots).
  - **T326 is the live rung**: 9 / 6 unchanged, bid .28-.51, ask .35-.77, one-frame jumps up to 0.19 (bid) and 0.42 (ask); vol24 504 at the end. T328: bid 17/23 unchanged, ask only 7/23, ask .36-.88 (jumps 0.30); its last trade .59 sits above T326's .41, so last prints are not monotone and are not used. T330: 21 / 21 unchanged, bid .01-.05, ask .02-.08, vol24 398.
  - The ladder moved as a whole once: at 05:31Z every rung re-priced up (T326 .32/.43 → .51/.65, T330 .02/.03 → .05/.08), the ladder crossing going 325.4 → 326.7. Cause not verified.
  - Ask sizes on the wide asks are 0.01-6 lots (T324 21), bids on T322 / T330 are 28-48 lots. Displayed ask sizes in the latest frame: 1.01, 21, 5, 2.01, 1 lots.
- **Ladder centre by frame on 12-25** (bot crossing / OLS median): 325.26 / 325.19 at 00:26Z, 325.42 / 325.51 at 05:00Z, 326.72 / 326.10 at 05:31Z, 328.02 / 326.48 at 08:35Z (a wide-ask frame), 325.70 / 326.03 at 12:08Z. The crossing wanders about 1.5 points frame to frame on stale/wide mids; the OLS median is steadier (325.2 → 326.5).

## 3. The re-run (section 3 of the .out): declared model unchanged, 24 observed days, new 7-day path

- **Replication check**: the same code fed the 12-22 inputs (21 days, old 10-day path, seed 206) reproduces the declared output exactly: median **326.73**, P(>324) 0.8962, P(>330) 0.0961.
- **New path — a new input, not tuned.** The latest frame holds only two AAA ladders, W-28 and M-31 (no D event: D-25 closed 04:59Z, D-26 not yet listed). Crossings use the bot's probit-linear 0.5 crossing (this definition reproduces the declared 12-22 W-28 3.3633 and M-31 3.3693 from the 12-22 06:29Z frame). **W-28 crossing 3.3383, M-31 crossing 3.3291** (12-25 12:08Z). Path: the settled 12-24 print 3.3541 → linear to 3.3383 on 12-28 → linear to 3.3291 on 12-31: 12-25 3.3501, 12-26 3.3462, 12-27 3.3422, 12-28 3.3383, 12-29 3.3352, 12-30 3.3322, 12-31 3.3291. (Information only: the last D-25 crossing on file, 04:30Z, was 3.3481 vs the path's 3.3501.) Noise per remaining day, rs/weights, mapping sd 0.0055, stress (sd 0.0110, r −0.015), NSA_Nov 337.531, SA_Nov 347.809 are the declared ones.
- **Result**: base median **326.19**, p5 322.82, p95 330.31 (12-22: 326.73, 323.20, 330.94). Stress median 321.63, p5 315.53, p95 328.02 (12-22: 322.17, 316.01, 328.60). Zero-noise deterministic centre at r = 1.0530: 325.80. The model centre fell 0.54 points since 12-22 (the AAA path now ends at 3.329 instead of rising to 3.369).

## 4. Per-rung table, latest frame (P from the model, EV per contract after the taker fee; base / stress)

| rung | bid(size) | ask(size) | P base / stress | BUY YES at ask, 1 lot | BUY YES, n lots | SELL YES at bid, 1 lot | SELL YES, n lots |
|---|---|---|---|---|---|---|---|
| >322 | .81 (48) | .99 (1.01) | .9807 / .4610 | −.019 / −.539 | same (C=1) | −.191 / +.329 | −.182 / +.338 (C=48) |
| >324 | .59 (0.39) | .97 (21) | .8532 / .2692 | −.127 / −.711 | −.119 / −.703 (C=21) | −.283 / +.301 | n/a (bid size < 1) |
| >326 | .38 (1.2) | .51 (5) | .5362 / .1285 | **+.006** / −.401 | **+.008** / −.399 (C=5) | −.176 / +.231 | same (C=1) |
| >328 | .14 (1) | .58 (2.01) | .2198 / .0505 | −.380 / −.550 | same (C=2) | −.090 / +.080 | same (C=1) |
| >330 | .05 (28) | .08 (1) | .0627 / .0166 | −.027 / −.073 | same (C=1) | −.023 / +.023 | −.016 / +.030 (C=28) |

n lots = min(floor displayed size, 100). The only positive base-case cell is BUY YES on >326 (+0.6c for 1 lot, +0.8c for 5), and it becomes −40c in the stress run and −1.2c against the ladder's own LOO fit. **Test 5 fails on every rung (>326 fails its LOO and stress clauses): no rung is a candidate.** Stress SELL YES cells are positive on every rung only because the stress run moves the whole distribution 4-5 points down; that is the stress case, not a view.
- **The wings of the 12-22 idea (>314, >316, >318; also >320)**: **absent from the latest frame and from every frame since 12-21 14:36Z.** Model P under the new inputs: >314 1.0000 / .9810, >316 1.0000 / .9355, >318 1.0000 / .8350 (12-22: .9502 and .8655 in stress for >316, >318), >320 .9992 / .6683. Against the stale 12-22 13:17Z asks (not current prices) the 1-lot EVs would be +.040/+.030/+.030/−.001 base and +.021/−.035/−.135/−.332 stress: the base wing case is unchanged and the stress case is slightly worse than on 12-22 because the AAA path is lower. **No current price exists in the ledger, so the wing claim is neither confirmed nor refuted by a quote.** The wing claim (test 1) depends on SA_Dec > 318, i.e. the model's p1 321.51 stays 3.5 points above 318; it will be decided by the 2027-01-13 print.
- **Leave-one-out (the W51 letter's rule)**: OLS of probit(mid) on strike over the other four rungs, scored on the dropped rung. LOO fit minus mid: T322 +.028, T324 −.041, **T326 +.073 (outside its bid/ask)**, **T328 −.147**, **T330 +.078 (outside its bid/ask)**; mean |error| 0.073, max 0.147. That is 7c of unexplained mid wobble per rung before any model comparison: the mids of 0.13-0.44-wide books are weak anchors. Model P minus LOO P: T322 +.053, **T324 +.114 (the rung the 12-22 idea called a bet on r; 2.8× that rung's own LOO error of .041, 1.6× the mean)**, T326 +.018, T328 +.006, T330 −.080. EV if the LOO P were true: buy at ask −.072 / −.241 / −.012 / −.387 / **+.053 (T330 ask .08 vs LOO .143, 1 lot)**; sell at bid −.138 / −.169 / −.158 / −.083 / −.103. T330's +5c rests on a LOO P of .143 fitted from rungs 322-328 whose mids are 0.18-0.44 wide and a 1-lot ask; the model itself says .0627 and gives −2.7c. Nothing survives.
- **Model centre minus ladder centre: +0.50 index points against the crossing (325.70), +0.17 against the OLS median (326.03, ladder spread sd 2.98 vs the model's 2.27)**. Across all 24 12-25 frames the same latest-model-centre-minus-crossing figure ranges −1.82 .. +0.98 (illustrative: the model centre is not point-in-time for earlier frames).

## 5. Results against the pre-declared tests

- Test 4 (staleness): gap +0.50 (crossing) and +0.17 (OLS) < 2.0 → **not triggered**. The 12-22 agreement was not shown to be a coincidence of staleness. Caveat: both centres rest on wide mids; the crossing alone moves 325.2 → 328.0 inside one day, so a 2-point test is a coarse test (it cannot see a 1-point disagreement) and the model sd is 2.3 points.
- Tests 1-3: **not evaluable** until the Dec CPI (2027-01-13) and BLS NSA Dec; no information here bears on them except that the model's p1 for the SA print is 321.5 (base) and 313.1 (stress) versus the 318 threshold.
- Test 5: **no candidate rung**; the 12-22 "wing" rungs cannot even be quoted from the ledger. The pre-registered measurement continues; the idea's capacity point (wings 1 lot) is unchanged and, in the ledger, the wings now have no recorded quote at all.
- **Still one expiry, one subject. This log cannot show or refute an edge; it shows that the ladder's centre has stayed near the model's while the model moved down 0.54 points.**

## Could not verify / not done
- BLS inputs (NSA_Nov 337.531, SA_Nov 347.809, the four `r` values, the 0.0055 mapping sd) are copied from CRACK-206 unchanged and were not re-opened (shell cannot reach bls.gov).
- The 15-rung ladder and the wing quotes of 12-25: not in the ledger; I did not use the connector. The 12-22 comparison "market median about 326" is the idea's text; no 12-22 13:17Z frame exists in the ledger.
- No D-25 print yet (not in `settle_values.json`); D-26 not in any frame; the path for 12-25..12-31 is a ladder-implied input, not data. Frames after 12-25 12:08Z, if any exist upstream, are not in this synced copy.
- Cause of the 05:31Z re-pricing of the whole CPI ladder; whether the T324/T328 wide asks are market-maker placeholders or real; the CPI collection calendar versus a calendar-month AAA mean; whether FRED (resolution) and BLS first print match at 13:30Z.
