# P1 settle scoring and reopening gaps — 2026-12-25 (quant P1; answers the three requests in `pods/P1/desk/2026-12-24.md`)

Measurement only: no bot built or seated, no edge claimed, nothing under `data/ engine/ fund/ config/ scripts/ tests/` or another desk's files touched, paper only, no account tool called.
Script `p1-settle-scoring-2026-12-25.py` (`python3 -I`, read-only, run twice and byte-identical); every number below is printed in `p1-settle-scoring-2026-12-25.out.txt` (section numbers = the script's). Hand-copied public connector reads: `p1-settle-scoring-2026-12-25.connector-rungs.json`.

## 0. Sources and method

| input | where | what |
|---|---|---|
| settled rungs | `data/meta/settled.json` (78 rungs) + connector `get_market`, status `finalized`, fetched 2026-12-25 01:59:31Z, 02:01:33Z, 02:01:54Z, 02:04:06Z (23 rungs; 0 disagreements with the ledger where both exist) | `result` yes/no only. **The connector gives no settlement value**, so every settle is a bracket (highest YES strike, lowest NO strike]. |
| frames | `data/snaps/*` (239 frames, 12-19 23:36Z to 12-25 01:27Z, 30 min apart) | rung bid/ask, perp ref/open flag. Ladder fit = least squares of rung mids on Phi((c-K)/w), two-sided rungs, spread <= 0.05, mid in [0.03, 0.97], >= 3 rungs. |
| perp ref | `perp_bars.json` (slot 21:30 = last tick before 22:00Z) for 12-21..23, `perp_tape.json` for 12-24 (cross-checked to the committed 2-min archive `ladderfair-108-interim-2026-12-23-tape-archive.json`: 89.32 and 92.16, identical) | $/bbl = price/cs, cs = 0.01. |
| sd of a one-day move | `data/cache/perp_candles.json`, trailing 14 days. Candle `ts` is the END of the hour (tested: median tick-vs-close error 0.0001 for END vs 0.0022 for START) | hourly-sum measure 1.8-1.9% (Brent and WTI); close-to-close at 22:00Z is 2.6-3.3% (n = 9-10 days). I use the first, and say where the second would shrink a z by about 0.6-0.7. |
| rule text, perp status | connector `get_market` / `get_perps_market` (fetched 01:59-02:01Z) | Brent: "close price of the 1-minute candlestick ... 5:00 PM EST" (22:00Z). WTI daily: "daily settlement price ... (February 2027 contract) on December 24", no clock. Both perps `is_open` false, `next_open_ts` 1798412400 = 2026-12-27 23:00Z. |

A bracket makes every error interval-valued. I report `e` = prediction minus bracket midpoint (resolution +-0.25 on the 0.50-wide daily grid) and `iv` = distance to the bracket (0 inside). "Cents of fair at the centre rung" = 100 x (Phi(e / w) - 0.5) with w the ladder's own fitted width at that horizon.

## 1. Request 1 — Brent settle offset (OVERREACT-812), 12-21..12-24

**Settled brackets (KXBRENTD, 22:00Z), ref at 22:00Z, realised offset (bracket mid - ref):**

| day | bracket | ref@22:00Z | offset interval | mid offset |
|---|---|---|---|---|
| 12-21 | (88.50, 89.00] | 89.32 | (-0.82, -0.32] | -0.57 |
| 12-22 | (91.50, 92.00] | 92.16 | (-0.66, -0.16] | -0.41 |
| 12-23 | (88.00, 88.50] | 88.75 | (-0.75, -0.25] | -0.50 |
| 12-24 | (87.50, 88.00] | 88.50 (frozen; last tick 19:00:22Z) | (-1.00, -0.50] | -0.75 |

12-24 weekly `KXBRENTW-26DEC2417` settled (86.99, 88.99] (ledger rungs T86.99 YES, T88.99 NO): consistent with the daily, no tighter. A constant offset consistent with every day's interval exists for these four days: **(-0.66, -0.50]**, and -0.52 is inside every day's interval (mean midpoint offset -0.557, sd 0.144). Over 12-15..12-24 (the first three use the 22:00Z candle last trade, the only series before 12-19) the intersection is empty, as the 12-22 settlement note found for 12-07..12-17.

**Ladder centre (normal fit, n = 3-5 rungs).** H3 = frame nearest 18:45Z (3.25 h before the settle, when the 12-24 perps froze): centre 88.41 / 91.02 / 88.42 / 87.94 on 12-21..24 (ladder offset c - ref -0.60 / -0.62 / -0.45 / -0.61, widths 0.38-0.47). H0 = last frame with a >= 3-rung fit (1.8-2.7 h before): 88.58 / 91.03 / 88.56 / 87.89. After those frames the ladder had decided: probability on the realised bracket at the last frame before 21:58Z was 0.97 (12-21), 0.49-0.51 (12-22, a coin flip at 91.50), 0.96-0.98 (12-23), 0.95-0.97 (12-24); at H3 it was 0.32, 0.11, 0.41, 0.46.

**Errors (prediction - bracket midpoint, $/bbl; `*` = inside the bracket):**

H0, nowcast (ref@22:00Z; ladder offset taken in the ladder's own frame and added to ref@22:00Z so no drift enters):

| predictor | 12-21 | 12-22 | 12-23 | 12-24 | RMS | in bracket | cents at centre rung, mean abs (per day) |
|---|---|---|---|---|---|---|---|
| **constant -0.52** | +0.05* | -0.11* | -0.02* | +0.23* | **0.130** | 4/4 | **11.8c** (+6, -10, -3, +28) |
| trailing 3-day median offset | -0.31 | -0.47 | -0.07* | +0.25* | 0.310 | 2/4 | 27.1c (-34, -36, -9, +30) |
| ladder offset (c - ref) + ref@22:00Z | -0.03* | -0.33 | +0.09* | +0.14* | 0.186 | 3/4 | 15.3c (-4, -28, +11, +19) |
| OVERREACT-812 dated path (-0.666, -0.592, -0.518, -0.444; in-sample 12-21/22) | -0.10* | -0.18* | -0.02* | +0.31 | 0.185 | 3/4 | 16.4c |
| raw ref (offset 0) | +0.57 | +0.41 | +0.50 | +0.75 | 0.571 | 0/4 | 43.1c |

H3, forecast 3.25 h ahead (ref and ladder from the same 18:45Z frame; drift of the underlying after that, +0.5 on 12-22, is common to all):

| predictor | 12-21 | 12-22 | 12-23 | 12-24 | RMS | cents mean abs | mean log mass on the realised bracket (normal, ladder width) |
|---|---|---|---|---|---|---|---|
| constant -0.52 | -0.26 | -0.63 | +0.10* | +0.28 | 0.372 | 24.8c | -1.149 |
| trailing 3-day | -0.62 | -0.99 | +0.05* | +0.30 | 0.604 | 30.6c | -1.646 |
| ladder centre itself | -0.34 | -0.73 | +0.17* | +0.19* | 0.421 | 26.4c | -1.227 |
| raw ref | +0.26 | -0.11 | +0.62 | +0.80 | 0.525 | 30.3c | -1.577 |

Out of sample only (12-23 and 12-24; -0.52 and the 812 path were written on 12-22): H0 RMS ladder offset 0.119, constant 0.163, trailing 0.184, 812 path 0.217; H3 RMS ladder 0.179, constant 0.210, trailing 0.215. All of these are inside the +-0.25 bracket resolution: **on those two days the three candidates cannot be ranked.**

**12-24 specifically.** The settle was in (87.50, 88.00], i.e. 0.50 to 1.00 under the frozen ref 88.50. Constant -0.52 predicts 87.98 (inside, error +0.23 to the midpoint); trailing-3 (offsets -0.57, -0.41, -0.50, median -0.50) predicts 88.00 (inside, on the upper edge); the ladder fits at 19:19Z and 19:49Z gave 87.98 and 87.89 (inside) and the H3 fit 87.94. All three are inside the bracket and none is refuted by the day.

**Verdict 1.** On this sample the constant -0.52 has the smallest error against the settled brackets (H0 RMS $0.13/bbl and 11.8c at the centre rung, against 0.31/27c for the trailing 3-day offset, 0.19/15c for the ladder's own offset, 0.57/43c for no offset), and at the 3.25 h horizon the constant and the ladder centre are close (0.37 vs 0.42, log mass -1.15 vs -1.23) with the trailing offset worst. The trailing offset lost because its window on 12-21/22 still held the 12-15..17 offsets (-0.85 to -1.32); from 12-23 it is as good as the constant. This is 4 settle-days of one underlying with a 0.50 bracket, half of them in-sample for -0.52, so the ranking constant < ladder < trailing is not significant and not an edge: a four-day constant exists, which supports the OVERREACT-812 claim that the offset has been steady since 12-21, and K1 (12-28/29) is the real test.

## 2. Request 2 — WTI 12-24: published settle vs the ladder bracket vs ref 80.54; which clock

**Bracket.** `KXWTI-26DEC2418`: T80.49 YES, T80.99 NO (connector 01:59:31Z) => settle in **(80.49, 80.99]**; `KXWTIW-26DEC2414-B80.50` ($80.00-$80.99) YES agrees. This equals the bracket the ladder showed, and the frozen perp ref 80.54 (WTI ref last ticked 18:44:59Z, tape: 80.65 at 18:30Z, 80.61 at 18:38Z, 80.54 from 18:46Z) is inside it: settle - ref in (-0.05, +0.45]. **The published settlement price itself is not obtainable** (the connector returns `result` only, and no other source was opened), so the bracket cannot be narrowed below $0.50.

**What the ladder did around the two candidate clocks.** Probability on the settled bracket, P(>lo) - P(>hi) from the rung quotes (full table in out.txt section 2):

| day | settled bracket | last live frame (mass <= 0.60) | first decided frame (mass >= 0.85) | 19:30Z inside the window? | 23:30Z inside? |
|---|---|---|---|---|---|
| 12-21 | (81.49, 81.99] | 19:12Z (0.40) | 19:43Z (0.89) | yes | no |
| 12-22 | (83.99, 84.49] | 19:19Z (0.45) | 19:50Z (0.93-1.00) | yes | no |
| 12-23 | (80.99, 81.49] | 19:18Z (0.23) | 19:49Z (0.96-1.00) | yes | no |
| **12-24** | (80.49, 80.99] | **18:17Z (0.51)** | **18:48Z (0.965-0.985)** | **no: 19:30Z is later than the window** | no |

On 12-24 the ladder was decided by 18:48Z with the perp already closed and its ref stuck at 80.54. A diffusion model around that ref gives the bracket 0.57 (settle at 19:30Z) or 0.32 (settle at 23:30Z, vol 0.31 from P1 NOTES), against 0.965-0.985 on the ladder: the information was the settlement itself, not the perp. From 18:48Z to 23:24Z the daily rungs stayed at 0.97-1.00 and the market stayed open (T80.99 ask 0.01-0.03, vol24 rising 26.4k to 50.1k contracts, so trades kept printing on the decided side); the weekly KXWTIW had its last quoted frame at 19:18Z.

**Verdict 2.** Neither candidate fits 12-24. The **23:30Z close is rejected as the information clock on all four days** (the ladder was decided 3.7 to 4.7 hours earlier, and stayed flat to 23:24Z). The **19:30Z clock fits the three normal days** (each 31-minute frame window contains 19:30Z; it cannot be pinned finer) **but not the holiday**: on 12-24 the settle appeared between 18:17Z and 18:48Z, at least 42 minutes before 19:30Z. That points at an early settle on the Christmas-Eve early close (CME energy early close 13:30 ET = 18:30Z, as cited in OVERREACT-812 from the CME trading-hours page; I did not re-open that page, and the perp's own close at 18:45Z = 13:45 ET is the only same-day corroboration), which is inference, not rule text (the KXWTI rule text still names no clock; see `wti-settle-holiday-2026-12-24.md`). A "no entry after the NYMEX settle (about 19:30Z)" guard would have been 42+ minutes late on 12-24; the guard should key on a decided ladder (mass >= 0.85 on one bracket) or the perp close, whichever first.

## 3. Request 3 — reopening gaps since 12-19

**What can and cannot be measured (honest sample).** Perp closures since 12-19 in the ledger: the weekend already running at launch (perps last traded Fri 12-18 22:00Z; ledger frames start 12-19 23:36Z, 25.6 h *after* the close; reopen first seen in the 12-20 22:59Z frame, previous frame 22:29Z), the three daily 22:00-23:00Z breaks (12-21, 22, 23) and the 12-24 holiday closure. **The holiday closure has not reopened** (both perps `is_open` false, `next_open_ts` 12-27 23:00Z, fetched 02:01Z), so its gap does not exist yet. **No closure has all of: a ladder frame before the close, a ref before the close, and an observed reopen**: the weekend has no pre-close ladder frame, the holiday has no reopen. The ladder comparison for the weekend therefore uses frames *during* the closure (proxy). Sample: 1 weekend with ledger frames, 3 daily breaks, plus candle-only closures (5 weekend/holiday events, 16 daily breaks, 7 Thursday maintenance windows per perp).

**Weekend 12-18 22:00Z to 12-20 about 22:30-22:59Z (48.5-49 h)** — gap = first open frame ref minus the frozen ref, sd = trailing one-day sd (Brent 1.91% = $1.70, WTI 1.90% = $1.54):

| | frozen ref (last before close) | ref at reopen frame 22:59Z | gap | in sd1d | ladder centre in the first ledger frame (closed, 12-19 23:36Z) / last closed frame (12-20 22:29Z) | reopen ref - that centre ($, sd1d) |
|---|---|---|---|---|---|---|
| Brent | 89.19 (candle close 89.11) | 88.93 (bid/ask 88.87/88.92) | **-0.26** (-0.29%) | **-0.15** | 88.13 / 87.83 (`KXBRENTD-26DEC2117`, w 1.6 / 1.4) | +0.80 (+0.47) / +1.10 (+0.65); with the -0.52 basis removed +0.28 (+0.17) / +0.58 (+0.34) |
| WTI | 81.11 (candle close 81.16) | 81.03 (81.02/81.08) | **-0.08** (-0.10%) | **-0.05** | 81.01 / 80.85 (`KXWTI-26DEC2118`, w 1.5 / 1.2) | +0.02 (+0.01) / +0.18 (+0.12) |

The first hourly candle after the reopen (label 12-21 00:00Z) closed Brent -0.06, WTI +0.02 from the Friday close, so the gap was mostly a reopen-minute effect and partly gave back within the hour (ref 89.01 / 81.09 at 23:30Z).

**Daily breaks** (ledger frames; ref keeps ticking through them, so these are drift, not frozen-ref gaps): ref before vs ref in the first open frame (23:20-23:25Z): Brent 0.00, -0.13, -0.04; WTI -0.05, -0.27, +0.02 ($), i.e. at most 0.17 sd1d; the next-day ladder centre moved with the ref (-0.03 vs -0.08, -0.12 vs -0.12, -0.04 vs -0.12 ...).

**Candle-only closures (perp only, no ladder)**, close of the first candle after minus the last before, z = log gap / trailing 14-day sd1d (the first candle covers the hour after reopen, so up to one hour of ordinary variance is in each):

| class | events per perp | mean abs gap (both perps) | RMS z | max abs z |
|---|---|---|---|---|
| weekend / holiday (11-26 evening Thanksgiving early close, 11-27 to 11-30, 12-04 to 12-07, 12-11 to 12-14, 12-18 to 12-21) | 5 | $0.20 | 0.16 | 0.31 |
| Thursday 08-10Z maintenance (book frozen, ref moves) | 7 | $0.33 | 0.27 | 0.55 |
| daily 22:00Z break | 16 | $0.15 | 0.11 | 0.22 |

(Brent and WTI move together: count 5 weekend events, not 10. With the close-to-close sd1d, z shrinks by about 0.6-0.7.)

**The 12-24 closure so far (not a reopen gap).** Perps froze at 18:45Z (WTI ref 18:44:59Z, Brent ref 18:59:59Z). Brent's 22:00Z settle was (87.50, 88.00] against the frozen 88.50: (-1.00, -0.50], i.e. (-0.62, -0.31] sd1d (sd1d $1.62); after the -0.52 basis the residual 3-hour move is (-0.48, +0.02]. WTI settled (80.49, 80.99] against 80.54: (-0.03, +0.30] sd1d. At the last live frame before the close (18:17Z) the Brent ladder centre was 87.735 (w 0.46, n 4) and the WTI centre 80.532 (w 0.28, n 3): both inside the later settle brackets.

**The window a perp-hedged ladder bot cannot hedge.** Between the perp's last trade and the reopen no perp order can be placed: weekend 12-18 22:00Z to 12-20 22:30-22:59Z (48.5-49 h); the 12-24 holiday closure 12-24 18:45Z to the scheduled 12-27 23:00Z (**76.25 h**, reopen unverified until it happens); each weekday 22:00-23:00Z (about 1 h). The ladders keep trading through all of it: Brent daily/weekly to 22:00Z (3.25 h after the 12-24 close), KXWTIW to 19:30Z (45 min), KXWTI daily to 23:30Z (4.75 h), and the next WTI dailies (`KXWTI-26DEC2818`, `-2918`) are listed and quoted while the perp is shut. A bot short or long a rung holds that delta unhedged for the whole window.

**Size relative to a rung's price move.** A gap g shifts the fair of a centre rung by about 100 x (Phi(g/sigma) - 0.5) = 40 g/sigma cents (1.75c taker fee at p = 0.5 for scale). The observed weekend Brent gap (-0.26, a typical 0.15 sd1d) is -6c on a one-day ladder (sigma = $1.70), -4c on a two-day ladder and -16c on a ladder with 3.25 h left (sigma $0.63); WTI (-0.08): -2c, -1.5c, -6c. The largest candle-only weekend/holiday z (0.31 = $0.52 on Brent) would be -12c / -30c on the one-day / 3-h ladders. A one-sd1d gap (about $1.7) is 2.7 sigma of a 3-h ladder, i.e. it can swing every rung within about 2.7 sigma of the centre from 50c to 0 or 100c. So the gap is small against a one-day rung (a few cents, about one to four taker fees), and large against a ladder inside its last few hours, which is exactly the Christmas-Eve case (ladders live 0.75-4.75 h after the freeze).

**Verdict 3.** The reopen gap measured on the one weekend with ledger frames is small: Brent -$0.26 (-0.15 sd of a one-day move, about 6c of a one-day centre rung), WTI -$0.08 (-0.05 sd); the five candle-only weekend/holiday closures give RMS 0.16 sd (max 0.31). The unhedgeable window is 48.5-49 h on weekends and 76.25 h over this holiday, and the 12-24 reopen (12-27 23:00Z) is not observed yet, so the case that matters, a three-day holiday, has n = 0. Against the ladder centre the reopen gap is not interpretable without the basis (the Brent centre sat 1.1-1.4 under the frozen ref; reopen minus centre is +0.28 to +0.58 after the -0.52 constant, n = 1 and measured from during-closure frames). Four to five closures, all weekends of one regime, cannot bound a tail: the sample supports "gaps were about 0.15 sd of a day", not "gaps are small".

## 4. Fees and edge

No result here is a trade rule and nothing is claimed to clear fees (0.07 x p x (1-p) taker per event contract: 1.75c at p = 0.5; perps 12 bps per fill = $0.106/bbl on Brent at $88.5). Independent-event counts: request 1, 4 settle-days (one underlying); request 2, 1 holiday settle and 3 normal days; request 3, 1 weekend with frames, 3 daily breaks, 5 candle-only weekend/holiday closures, 0 holiday-closure reopens. A hedged-ladder gap cost of "a few cents per rung per weekend" is a risk, not a return.

## 5. Could not verify, and limits

- The WTI published settlement value (connector gives `result` only): bracket width $0.50 stays.
- The WTI settle clock is not in any rule text; the early-close explanation of the 18:17-18:48Z decision is inference and the CME hours page was cited second-hand (OVERREACT-812), not re-opened.
- The 12-24 holiday reopen has not happened (12-27 23:00Z scheduled); the script's section 3 hard-codes "NOT YET REOPENED" for it, so the closure needs a re-run with an added reopen block after about 12-27 23:30Z (`perp_tape.json` holds only 24 h; use bars and frames).
- No ledger frame precedes the weekend close; the ladder-vs-reopen comparison for it is from frames 25.6 h and 0.5 h before the reopen.
- Trailing offsets for 12-21..22 use 12-15/16/17 candle last trades (no ref before 12-19). Brackets are 0.50 wide; errors against midpoints carry +-0.25 ($) or about +-18c.
- Ladder fits use 3-5 rungs (the fund's earlier notes use >= 5); the late-day Brent ladders cannot be fitted (rungs decided), so H0 uses the last fit frame 1.8-2.7 h before the settle.
- sd of a one-day move: hourly-sum 1.8-1.9% vs close-to-close 2.6-3.3% (n 9-10 days); z values use the first.
- The bars `open` flag is not a reliable closure signal (OVERREACT-844): frames and the frozen ref were used.
- `-0.52` and the 812 dated path were set on 12-22 data: only 12-23/24 are out of sample for them.
- Other concurrent edits seen in the working tree (`research/gate/p1_*`, `p1-bot-audit-2026-12-25.py`) are not mine.
