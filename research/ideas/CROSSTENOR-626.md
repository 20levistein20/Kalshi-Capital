---
id: CROSSTENOR-626
title: Same-minute hourly vs 15-minute identity on platinum and palladium - the KXPLATINUM15M / KXPALLADIUM15M "close at T >= close at T-15" market and the KXPLATINUMH / KXPALLADIUMH rungs on the SAME Pyth 1-minute close give hard two-leg locks (Lock A / Lock B) - REJECTED as measured, 1 executable cluster (+0.38c on 50 lots, about $0.19) in 1,919 pair-frames on 2 close days
family: crosstenor
desk: P6
mandate: P6
author: "Head of Research subagent (crosstenor hourly-vs-15M, 2026-12-28)"
status: rejected
claimed_by: null
created: 2026-12-28
---

## Hypothesis
Pre-declared in the docstring of `research/notes/crosstenor-626-same-minute.py` before the first result was printed. Every top-of-the-hour 15-minute block of the Pt/Pd 15M series ends on the SAME Pyth one-minute candle that settles the hourly ladder. The 15M target is the minute close 15 minutes earlier, so the 15M is a digital on the same terminal price struck at a level the hourly ladder brackets. Two parts:
1. **Hard locks (model-free).** With `k2 = round(K15, 2)` (the 15M strike floor, 3 dp for Pt/Pd) and the hourly rung rule "above K" on a 2 dp close: *Lock A* = buy 15M YES + hourly NO at any K >= k2; *Lock B* = buy 15M NO + hourly YES at any K <= k2 - 0.01. Each pays at least $1 at the close whatever the price does. It is a lock only when the two ask legs cost less than $1 minus fees.
2. **Soft relative value.** The 15M quote (1c spread, 190+ lots) should equal the hourly ladder interpolated at K15; if the hourly ladder (thin template maker, 9c spreads) is the better price, the 15M mid mis-prices in the last 15 minutes and can be traded against it.

Result: the locks do not exist at executable size (below), the bound-violation trades never fire in the primary windows, and the soft lead (hourly interpolation scoring a better Brier than the 15M mid) is exploratory with n_day <= 2. Filed REJECTED because it is a measured null, not because it is proven impossible.

## Mechanism (why the edge exists and who is on the other side)
The candidate payer is the hourly market maker: the hourly books are template-quoted (rungs at x.49 / x.99 strikes, spreads 20-60c near the close in the first frames, median 9.0c / 6 lots on the rungs bracketing K15 in the newest window-B frame), against a 15M book that is 1.0c wide with a median 190 lots. A taker who knows the identity could in principle lift the hourly side when it lags the 15M. The mechanism fails on the data: the hourly maker is slow and wide, so it does not cross the 15M book; it simply sits 4-5c either side of fair. The cost of using it (half the 9c spread) is larger than any gap the books ever showed. There is no one paying a bound-violation here; the only wide side is wide because nobody wants to take it.

## Markets and data
- Series the engine records (config/fund.json recorder sections; fine 2-minute frames from 2026-12-27 23:15Z): `KXPLATINUMH`, `KXPALLADIUMH` (hourly, "1-minute close at the top of the hour ABOVE K"), `KXPLATINUM15M`, `KXPALLADIUM15M` ("YES iff the close of the 1-minute Pyth candlestick at T is AT LEAST the close of the 1-minute Pyth candlestick at T-15min", one market per event, strike floor is the target). Both settle on the Pyth Platinum / Palladium feed. Rounding relation used: S2dp > K  <=>  S3dp >= K + 0.005; verified on settled results: 1,225 forced rung/15M pairs, **0 violations** (script S5).
- Data: `engine.panel.frames(D, fine=True)` (1,279 frames carrying a metal H/15M row), `engine.panel.outcomes(D)`, `engine.fees.kalshi_fee`. `panel.history_markets` holds no platinum/palladium/H/15M series, so there is no history for any of these (checked: 28,208 settled markets, 8 commodity families, none of them these series). **The sample is only what the recorder has.**
- Not recorded but live on Kalshi (public connector reads, below): `KXGOLDH`, `KXSILVERH`, `KXWTIH` and `KXGOLD15M`, `KXSILVER15M`, `KXWTI15M`. Gold 15M is far the most liquid of the family (open interest 57k, volume 137k, 1c spread, 1,250-1,650 lots). These cannot be measured from the ledger.
- Scripts and outputs (re-run from repo root, `python3 -I research/notes/crosstenor-626-same-minute.py`; byte-identical twice, `cmp` checked after the last edit): `research/notes/crosstenor-626-same-minute.py`, `.out.txt`; `scripts/cell.py` call in `research/notes/crosstenor-626-cell-H-longshot-no.md`; connector pulls `research/notes/crosstenor-626-live-KXGOLDH-26DEC2820.json`, `...-0048Z.json`, `crosstenor-626-live-KXWTIH-26DEC2820.json`.
- Clock: fast (2 min). The edge, if any, lives in the last 1-15 minutes before an hourly close; a 30-minute frame cannot see it.

## Expected edge net of fees and spread, and capacity
Fee formula as coded in `engine/fees.py`: taker `ceil(0.07*C*P*(1-P))` per order, rounded up to the cent (the metal H/15M series carry a zero maker fee, so only a resting maker leg would be free; no maker evidence exists).

**Arithmetic of the wall.** A lock needs `ask_15M_leg + ask_hourly_leg < 1 - fees`. Per contract at 100 lots: the 15M leg at P=0.50 costs `0.07*0.5*0.5 = 1.75c`; the hourly leg at P=0.50 another 1.75c; at P=0.05 or 0.95 about 0.33c each. Spread: 15M half-spread 0.5c; hourly half-spread 4.5c (median 9.0c). Fair, no violation: net = -(0.5 + 4.5 + 1.75 + 1.75)c = about -8.5c per contract at the money, -5.8c in the tails. A trade needs a violation of at least 6-8c, in size, in a book that quotes at 1c.

**Measured (script output, ledger through ~2026-12-29 00:07Z):**
- Sample: **42 hourly closes (21 palladium + 21 platinum) on 2 UTC close days (2026-12-28, 2026-12-29)**. Platinum and palladium close at one minute, are positively correlated, and share one 15M clock: treat 42 as at most 21 independent clock-times, and n_day = 2 against a bar of 20.
- **Lock A** (15M YES + hourly NO, K >= round2(K15)): 835 pair-frames, **0 net > 0**, best -0.29c (PT, 14 lots). Gross (before fee) > 0: 1 pair, best 2.0c.
- **Lock B** (15M NO + hourly YES, K <= round2(K15) - 0.01): 1,084 pair-frames, **1 net > 0**: PD, 12-28 01:00Z close, 1.9 minutes before it, K = 935.49, 15M NO at 0.04 (YES bid 0.96) + hourly YES ask 0.95, 50 lots on both legs. Gross 1.0c; fees `ceil(0.07*50*0.04*0.96)` = $0.14 and `ceil(0.07*50*0.95*0.05)` = $0.17, i.e. 0.28c + 0.34c = 0.62c per contract; **net +0.38c x 50 = about $0.19**. Gross > 0 before fee: 2 pairs, best 3.0c. Distinct clusters with an executable net > 0: **1**.
- **Bound-violation trades** (F1 hourly YES below the 15M-implied bound, F2 hourly NO above, F3/F4 the 15M against the hourly bid/ask, thresholds w = 1c and 3c, hold to settlement): windows A (8-14 min, 22 closes) and B (4-8 min, primary, 32 closes) **0 signals in every cell, mirror side included (window B, 0 signals)**. Window C (1-4 min, 27 closes): one F1 signal at w = 1c, +4.66c on 1 observation (n_day 1, no t; displayed size median 50).
- **Soft lead, interpolation (S1, probit interpolation of hourly mids at K15, 12c spread cap):** only 4 usable closes in window B (hourly books are 20-60c wide), 1 day. g mean -0.06c, sd 2.54c; Brier 15M 0.0130 vs hourly 0.0122 (t 0.32); regression b = 1.27, se 3.53 (t 0.36). A coverage null, not evidence either way.
- **Soft lead, wide cap (S1b, exploratory, written after S1/S2 printed; 45c cap):** Brier 15M minus Brier hourly-interp (positive = the hourly is the better price): A 8-14 min n 22, 1 day, +0.0160, t 2.04; B 4-8 min n 28, 2 days, +0.0064, t 0.35; C 1-4 min n 10, 2 days, +0.0319, t 1.47. The 15M Brier is 0.18-0.22, near a coin flip, i.e. the interpolation is mostly noise around 0.5; t = 2.04 is one cell of three on one close day; not significant after multiplicity.
- **Spread wall (S4):** 15M spread median 1.0c (p90 1.0c), displayed min(bid, ask) median 190 lots; hourly bracketing rungs spread median 9.0c, displayed 6 lots (8 rungs).
- **`scripts/cell.py`** `--series KXPLATINUMH,KXPALLADIUMH --band 10-25 --side no --h 0.05-0.5 --max-spread 12 --placebo KXGOLDD --tried 30`: "not evidence yet: 0 close days, 20 needed" (history has none of these series; recorded books show 10 events on 1 close day, +8.56c/day, median displayed size 14). The hourly longshot-NO idea is therefore untested, not supported.
- **Unrecorded pair, live probe (connector, 2026-12-29 00:48:05Z, n = 1, illustration only):** KXGOLD15M-26DEC282000 target $3,603.41, YES 0.58/0.59, 1,278 / 1,250 lots. KXGOLDH-26DEC2820 rung 3603.99 YES 0.51/0.55 (50/50 lots): Lock A gross -8.0c, net -11.46c. Rung 3601.99 YES 0.78/0.83: Lock B gross -25.0c, net -27.70c. Gold hourly near-the-money spreads (00:22Z) median 3.0c (about 3.6 lots), WTI hourly 1.0c (about 6 lots): narrower than Pt/Pd, still no lock, and one frame.

TRIED honestly: the script prints 6 cells; I scored more (windows A/B/C x F1-F4 x w 1c/3c = 24 rule cells, 8 mirror cells, S1, S1b x3, S3 A/B, plus the cell.py run) and use **`--tried 30`**. No result in this note survives that count; the one positive cluster is +0.38c on 50 lots.

Capacity if the lock were real: at most the hourly displayed depth (median 6 lots, one cluster of 50). At +0.38c that is $0.19 for the whole sample; an expected 20-day rate of about $2. Capacity is not the issue, the edge is.

## Kill condition (pre-declared)
Rejected now on its own measurement. **Re-open only if** `python3 -I research/notes/crosstenor-626-same-minute.py`, re-run after 2027-01-17 (>= 20 UTC close days of fine frames; weekend/holiday gaps push it later) on frames recorded after this note shows all of:
(a) at least 3 distinct (lock, close) clusters with executable net >= +1c at >= 10 lots on both legs, from at least 3 different close days, Lock A or B;
(b) or, alternatively, the S1b-style Brier lead (15M minus hourly-interp > 0) with t > 2 on >= 20 close days in window B, AND the F1-F4 bound-violation rules (w = 1c) firing in >= 5 clusters with positive mean net and the mirror side null.
If neither holds by 2027-02-01, delete. A single settled close cannot test a 1c claim; the count of clusters over days is the evidence. Nothing here should be seated before the engineering request below is done, since the best candidate (gold) is not even recorded.

## Engineering / recorder request (not made by me; I cannot edit `config/`)
Record the liquid siblings: `KXGOLDH`, `KXSILVERH`, `KXWTIH`, `KXGOLD15M`, `KXSILVER15M`, `KXWTI15M`, with fine frames at the same cadence. Watch for a symbol basis: the gold hourly names Pyth `Metal.Index.1OZGOLD/USD` (feed 3712) while the gold 15M names only "Pyth GOLD" and may be a different symbol (see CROSSTENOR-603); WTI 15M and WTIH both name PYTHOIL. Without the basis check, a gold lock could be a basis trade with an unhedged leg.

## Risks and failure modes
- Repeats LESSONS "a kill test the fund cannot reach": the sample is two close days of two correlated metals; `scripts/cell.py` already says 0 of the 20 days needed.
- Repeats the stale / template quote trap (P5-03, P4-03): the hourly "ask" that looks cheap in the 20-60c-wide first frames is a template quote for a few lots, not a fill.
- Timing: the two series' quotes inside one fine frame can be seconds apart; a lock on a 1c gap could be a quote-time artefact. The one +0.38c Lock B pair is exactly that kind of 1c gap.
- Rounding and the 15M strike basis: if the 15M target is the T-15 minute close rounded in some other way than `round2`, the lock bound shifts by 1c. I assumed the rounding stated in the rules and verified it on settled results (1,225 pairs, 0 violations), which proves the direction of the bound, not the live quote's basis.
- Metals markets trade through a daily closure and a Thursday maintenance pause; frames near those gaps carry stale books.
- Platinum and palladium are correlated and share one clock: 42 closes overstate independence.

## Not measured / could not verify
- The fee formula: WebFetch of the Kalshi fee-schedule PDF, the Kalshi event page and docs.kalshi.com all returned PROVENANCE_REQUIRED (blocked) for me and I did not retry; the fee arithmetic rests on `engine/fees.py` and earlier reviewers' notes, not on a page I opened.
- No platinum/palladium/H/15M history exists in the engine; there is no pre-12-28 sample.
- Gold/silver/WTI hourly + 15M were measured at n = 1 live probe only (not recorded).
- A KXWTIH re-pull at 00:48Z returned HTTP 429; only the 00:22Z WTIH pull is saved.
- Whether the 15M and hourly markets can be filled at the displayed size at the same instant; the paper broker is the only fill model.
- Whether the gold 15M and gold hourly share a symbol (see the engineering request).

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi connector `get_market` on KXPLATINUM15M / KXPALLADIUM15M / KXGOLD15M / KXWTI15M and KXPLATINUMH / KXPALLADIUMH / KXGOLDH / KXWTIH rungs (read 2026-12-29 about 00:11-00:48Z): 15M rule "YES iff the close of the 1-minute Pyth candlestick at T is AT LEAST the close of the 1-minute Pyth candlestick at T-15min" with the strike floor as the target (3 dp Pt/Pd, 2 dp gold/WTI); hourly rule "the 1-minute close at the top of the hour is ABOVE K"; gold hourly source "Pyth ... Metal.Index.1OZGOLD/USD" (feed 3712); gold 15M source "Pyth GOLD". Saved pulls: `research/notes/crosstenor-626-live-*.json`.
- Repo ledger, read only: `data/snaps` fine frames via `engine.panel.frames(D, fine=True)`, `panel.outcomes`, `panel.history_markets`, `config/fund.json` (recorder series), `engine/fees.py`. Also `research/notes/platinum-palladium-measure-2026-12-23.md` (P6's note naming "15M vs hourly" as the one clean cross-series mechanism, untested) and `research/notes/code/p6_ladder_event_scorer.py` (meant to run after about 01-01).
- Prior work read in full so as not to rebuild a null: all 25 existing CROSSTENOR files (102, 403, 603, 604, 605, 606, 607, 608, 609, 610, 611, 612, 613, 614, 615, 616, 617, 618, 619, 620, 621, 622, 623, 624, 625); none of them covers the hourly (KX*H) or 15-minute (KX*15M) series. Also `FUND.md` section 1, `roles/_COMMON.md`, `roles/RESEARCH.md`, `research/IDEA_TEMPLATE.md`, `research/calibration/latest.md`, `LESSONS.md`, `scripts/cell.py`.
- Blocked, not relied on: Kalshi fee schedule PDF (`kalshi.com/docs/kalshi-fee-schedule.pdf`), docs.kalshi.com fee rounding page, Kalshi event page (all PROVENANCE_REQUIRED).

## Review (source check, 2026-12-29)
VERIFIED WITH CORRECTIONS (rejection upheld). Headline null (0 of 835 Lock A pair-frames net positive; 1 of 1,084 Lock B, about $0.19) matches research/notes/crosstenor-626-same-minute.out.txt; 2 close days only, so it is a coverage null, not a measured one. WebFetch of kalshi.com, docs.kalshi.com and AAA pages returned PROVENANCE_REQUIRED for the researcher and was not re-opened by me, so the fee formula rests on engine/fees.py and the contract rules on the ledger's stored copy (data/meta/rules.json), not on a live page; no claim here depends on a source I could not check, because the status is rejected on the measurement. Head of Research did not re-run the scripts.
