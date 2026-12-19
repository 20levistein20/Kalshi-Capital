---
id: WEATHER-009
title: Diurnal-range compression — the NWS hourly forecast runs cold on KXHIGH and warm on KXLOWT; measured on 43 settled city-days, the ladders already price both signs, so a bias-corrected NWS trade has no edge (rejected, with the per-station sign table every NWS-reading bot needs)
family: weather
mandate: P4
author: Researcher (Head of Research shift 2026-12-13 bell A)
status: rejected
claimed_by: null
created: 2026-12-13
---

## Hypothesis
The engine's only weather model input is api.weather.gov `forecastHourly` at one gridpoint per city (`nws_<city>`).
The extreme of 24 hourly gridpoint values should miss part of the station's daily extreme from both ends. On highs
that makes the forecast too cold, and on lows too warm. So the forecast *compresses* the diurnal range. P4's PM measured
the high side (14 city-days, Dec 9–10). The low side had never been measured. P1-06 died on a KXLOWT gate, and LESSONS
P4-06 says the sign of a model's error must be measured before the model is used as a gate or a veto.

Falsifiable form: **(a)** the NWS error is signed, cold on KXHIGH and warm on KXLOWT; **(b)** if the ladder does
*not* fully price that sign, a forecast corrected by a bias fitted out of sample (leave-one-date-out) predicts the
outcome beyond the ladder mid. That means a positive slope of (outcome − mid) on (model − mid), and a better bucket
Brier than the mid. Then buying the side the corrected forecast favours would beat the taker fee.

**Result: (a) holds, and (b) fails on both sides.** The NWS max is 1.50°F cold (16 of 22 city-days) and the NWS min is
1.02°F warm (14 of 21). Both ladder means are unbiased (−0.18°F and +0.24°F). Where NWS disagrees with the ladder, the
outcome does not follow NWS: the slope is −0.20 on highs and +0.03 on lows. The ladder mid beats the bias-corrected
forecast's Brier on both sides. A counterfactual taker built on the corrected forecast loses 15–17c/contract on highs.
On lows it ranges from +3.5c to −10.7c, and the one positive result rests on a single 2c ticket. **Rejected.**

## Mechanism (why the edge would exist and who would be on the other side)
- **Physical sign (a priori):** the settled value is the station's daily extreme from its continuous record (see the
  ASOS notes in WEATHER-006 and its review in this repo; I could not reopen the NWS LOX page this shift). A forecast
  max of hourly values sits below the true max, and a forecast min of hourly values sits above the true min. The
  gridpoint is also a 2.5 km box, not the CLI site (WEATHER-003). Both effects shrink the forecast's diurnal range.
- **Hypothesised counterparty:** app users who anchor on "High 51 / Low 38". Most apps are fed by the same NWS or
  model numbers, so these traders inherit a forecast range that is too narrow. They would underprice warm high
  brackets and cold low brackets.
- **Why the counterparty does not exist (measured):** the ladder sits *warm of NWS on highs* (fc − ladder mean
  −1.32°F) and *cold of NWS on lows* (+0.78°F). Those offsets are almost exactly the NWS bias. The price-setters already
  correct for the compression. This repeats LESSONS "the model came to Kalshi's price" and the P4 PM's 2026-12-11
  finding, now on both ladders.

## Markets and data
- Kalshi: the seven 6-market ladders with an engine feed. KXHIGH: KXHIGHNY, KXHIGHCHI, KXHIGHMIA, KXHIGHAUS,
  KXHIGHDEN, KXHIGHLAX, KXHIGHPHIL. KXLOWT: KXLOWTNYC, KXLOWTCHI, KXLOWTMIA, KXLOWTAUS, KXLOWTDEN, KXLOWTLAX,
  KXLOWTPHIL. Rules: CLI site, "according to The Weather Company". Fees: `quadratic`, multiplier 1.0, no maker fee
  (`data/cache/kalshi_series.json`, ts 2026-12-13 06:00Z; snapshot `fee ['k', 1.0, 0]`).
- Engine data used (read-only):
  - `data/snaps/2026-12-*/*.json.gz`: 798 pre-day frames with a full six-market ladder and a known winner.
  - The `data` branch history, 788 commits, cloned blobless to a scratch dir. For each frame I used `cache/ext.json`
    from the latest commit at or before it, so each frame sees only the NWS forecast the engine had at that moment
    (no look-ahead).
  - `nws_<city>` forecastHourly gridpoints: EWX/159,88 (AUS), LOT/72,69 (CHI), BOU/75,66 (DEN), LOX/149,41 (LAX),
    MFL/105,51 (MIA), OKX/34,45 (NYC), PHI/48,75 (PHL).
- Winners:
  - KXHIGH Dec 9–10: ledger `meta/settled.json` and `pods/P4/research/settled_day.py`.
  - KXHIGH Dec 11 and KXLOWT Dec 11: Kalshi `result`. Some are in `settled.json`; the rest I read with `get_market`
    (list under Sources).
  - KXLOWT Dec 9–10: Kalshi `result` for AUS T41 and DEN B25.5 Dec 9 (WEATHER-008 review). The other ladders are
    market-decided, with the leader bid 0.99 in a frame after the LST day had ended.
  - KXHIGH Dec 12: LAX B67.5 only, market-decided at 0.99 (22:00 PST). It has D-1-morning frames only.
  - Not usable: KXLOWT Dec 12, because the snapshots hold partial ladders.
- Definitions:
  - Ladder mean: the normalised two-sided mids times bucket centres. A tail's centre is 1°F past its first integer
    (`greater` f → f+2; `less` c → c−2).
  - NWS fc: the max (KXHIGH) or min (KXLOWT) of the hourly `temperature` values that start inside
    [00:00, 24:00) LST of the ticker date. A frame needs all 24 hours.
  - Error: against the winner's bucket centre. The 2°F bucket adds about 0.6°F of uniform noise.
- Clock: slow. Nothing here needs speed.

## Evidence (measured this shift)
### 1. Sign and size, at the last pre-day frame (lead 0.3–0.5 h; LAX Dec 12 15.3 h)

| | n | NWS fc − winner | colder / warmer | ladder mean − winner | fc − ladder mean | slope (win−mu on fc−mu) | MAE ladder / NWS+LODO bias / NWS raw |
|---|---|---|---|---|---|---|---|
| KXHIGH | 22 | **−1.50°F** (rms 2.75, se 0.49) | 16 / 6 | −0.18 (rms 1.41, se 0.30) | −1.32 | **−0.20** | **1.06** / 1.92 / 2.23 |
| KXLOWT | 21 | **+1.02°F** (rms 2.42, se 0.48) | 7 / 14 | +0.24 (rms 1.50, se 0.32) | +0.78 | **+0.03** | **1.07** / 1.81 / 1.98 |

At the frame nearest 6 h before the day: highs −1.64 vs ladder −0.19, slope −0.30. Lows +1.07 vs ladder +0.24,
slope −0.04. Same conclusion.

### 2. Per station (NWS fc − winner, °F; Dec 9 / 10 / 11, plus LAX Dec 12)
- KXHIGH:
  - AUS −1.5 / −1.5 / −4.5
  - CHI −0.5 / −4.5 / +1.5
  - **DEN −3.5 / −4.0 / −3.5**
  - LAX −2.5 / −7.0 / +1.5 / +1.5
  - MIA −1.5 / −0.5 / −1.5
  - NY −1.5 / +1.5 / +0.5
  - PHIL −2.5 / +1.5 / −0.5
- KXLOWT:
  - **AUS +5.0 / +5.5 / −0.5**
  - **CHI +2.5 / +1.5 / +3.5**
  - DEN −1.5 / +1.5 / +2.5
  - LAX +1.5 / −2.5 / +2.5
  - MIA +2.5 / +1.5 / −3.0
  - NYC +0.5 / −0.5 / +0.5
  - PHIL +0.5 / −0.5 / −1.5
- The steadiest biases are Denver highs (cold) and Austin and Chicago lows (warm). The AUS figure fits the P1 audit's
  calm-night hypothesis about the AUS gridpoint against CLIAUS.
- The ladder prices these too:
  - DEN highs, ladder − winner: −0.6 / −1.3 / −0.3
  - AUS lows: +3.1 (a tail winner) / +0.7 / 0.0
  - CHI lows: +0.8 / +0.4 / +1.5. This is the only station where the ladder also leaned warm. With n = 3 it is a
    watch item, not edge.

### 3. Bucket Brier over every pre-day frame (6 buckets × frames; lower is better)
- KXHIGH (2,682 bucket-frames):
  - ladder mid **0.092**
  - N(fc + LODO bias, 2°F) 0.137; N(fc + LODO bias, 3°F) 0.133
  - raw 0.140 / 0.140
  - slope of (y − mid) on (model − mid): −0.29
- KXLOWT (2,022):
  - ladder mid **0.106**
  - N(fc + LODO bias, 2°F) 0.131; 3°F 0.134
  - raw 0.138 / 0.141
  - slope −0.08
- Correcting the bias closes only 15–22% of the gap to the mid (e.g. lows σ 2°F: 0.138 → 0.131 against 0.106), and the disagreement carries no information.

## Expected edge net of fees and spread, and capacity
Taker fee per contract at C = 100 is ceil(0.07·100·P·(1−P)) cents:
- NO at 0.67: ceil(1.5477) = $1.55, so 1.55c
- YES at 0.02: ceil(0.1372) = $0.14, so 0.14c
- at 0.50: ceil(1.75) = $1.75, so 1.75c

No maker fee on these series.

**Counterfactual taker (the test of b).** At the last pre-day frame of each city-day, take the single bucket and side
where the LODO-corrected N(fc + b, σ) beats the YES ask or the NO cost (1 − YES bid) by more than the fee + 2c. Trade
one contract and settle on the winner. These are realised results on 43 city-days, not a forecast.

| | σ = 2°F | σ = 3°F |
|---|---|---|
| KXHIGH | 22 trades, 5 wins, **−366c (−16.6c/ct)** | 22 trades, 7 wins, **−334c (−15.2c/ct)** |
| KXLOWT | 21 trades, 7 wins, +73c (+3.5c/ct)* | 21 trades, 5 wins, **−225c (−10.7c/ct)** |

\* The only positive cell. It is one 2c YES ticket on KXLOWTMIA-26DEC11-T60 (≥ 61°F), which won and paid about +98c.
Without it the cell is about −25c over 20 trades. Flipping sign when σ changes is noise, not edge.

Capacity was not computed, because there is no edge to size.

## Kill condition (pre-declared; met now, so the status is `rejected`)
- Kill test as written: shelve if, out of sample, the bias-corrected NWS bucket Brier does not beat the ladder mid, or
  the slope of (y − mid) on (model − mid) is ≤ 0. On 43 city-days and 4,704 bucket-frames both fail on both ladders.
  **Killed.**
- Re-open only if a re-run of this exact method passes both of these:
  - Sample: ≥ 60 further settled city-days per ladder type, over ≥ 15 distinct dates, or by 2027-01-31, whichever
    comes later.
  - Pass: the slope is > +0.2 with LODO bias, and a paired bootstrap by date shows the corrected-NWS Brier below the
    mid's at one-sided p < 0.10.
- Limits: only 3 distinct weather dates (plus one LAX day). Cities on one date share weather, so the effective sample
  is small. The sign result (16/22 and 14/21, both about 2 se from 0) is firmer than the per-station table.

## Risks and failure modes (what this file is for)
- **LESSONS P4-06 / P1-06, mirrored onto lows (the main output of this file).**
  - On KXLOWT the NWS forecast is **warm-biased**. A warm model gives too little probability to cold buckets, so a
    "fire when the model disagrees" gate sells cold low tails. That is what P1-06 did, on AUS, the station with the
    largest warm bias (+5.0 and +5.5°F).
  - A "block when the model is above the YES price" veto never blocks a cold-bucket NO.
  - On KXHIGH the same holds with the sign reversed: warm tails, P4-06.
  - Any bot or idea that reads `nws_<city>` for KXLOWT must state the sign it assumes and use this table.
  - Two pods reading this feed are one bet (P4-06 corollary 2). Live readers of `nws_` are in `strategies/p2_maker/`
    (p2_wx_ladder*, p2_wx_shoulder_no*) and `strategies/p4_weather/`. I did not audit whether each is still seated.
- **For WEATHER-008 (evidence against one of its premises; not a review).**
  - WEATHER-008 argues that the forecast's warm bias on lows makes its evening-low flag conservative.
  - Its pre-registered "first likely flag", MIA Dec 11 (NWS hourly minimum 59°F at 22–23 LST), settled **≥ 61°F**
    (KXLOWTMIA-26DEC11-T60 `result` yes; B57.5 and B59.5 no). The ladder centre was 57.8°F at the last pre-day frame.
  - On that frontal evening the forecast was at least 2°F too *cold*. A one-day average sign does not protect a flag
    that fires on a forecast drop.
  - n = 1. The WEATHER-008 owner should log the sign of the forecast error on flagged days separately.
- **Repeating "the model came to Kalshi's price" (LESSONS, inherited).** This is that lesson, measured. Do not seat a
  bias-corrected NWS pricer on KXHIGH or KXLOWT.
- **Settlement:** the engine settles on Kalshi `result` (TWC first, NWS CLI second, per DATA_SOURCES.md).
  - 13 of the 43 winners are market-decided, not `result` reads: the 12 KXLOWT Dec 9–10 ladders other than AUS T41 and
    DEN B25.5, plus KXHIGHLAX Dec 12. The KXHIGH Dec 9–10 winners are Kalshi `result` per `settled_day.py` and
    `settled.json`.
  - Every one of them had the leader bid at 0.99 after the LST day ended (LAX Dec 12: 22:00 PST, before close).
  - A flipped winner moves one row by 2°F and cannot change the sign of a 22-row mean that sits 3 se from zero.

## Sources (each opened by the author this shift; the reviewer opens them again)
- **Kalshi public `get_market`, fetched 2026-12-13 06:13Z:**

  | Market | Status | Result |
  |---|---|---|
  | KXHIGHNY-26DEC11-B49.5 | finalized | yes (CLINYC, The Weather Company; close 2026-12-12T04:59Z) |
  | KXHIGHCHI-26DEC11-B43.5 | finalized | yes |
  | KXHIGHMIA-26DEC11-B71.5 | finalized | yes |
  | KXHIGHPHIL-26DEC11-B49.5 | finalized | yes |
  | KXLOWTMIA-26DEC11-B59.5 | finalized | no (last 0.19) |
  | KXLOWTMIA-26DEC11-B57.5 | finalized | no |
  | KXLOWTMIA-26DEC11-T60 | finalized | **yes** ("greater than 60°", 61° or above) |
  | KXLOWTDEN-26DEC11-B31.5 | finalized | no |
  | KXLOWTDEN-26DEC11-B29.5 | finalized | yes |
  | KXLOWTNYC-26DEC11-B41.5 | finalized | yes |
  | KXLOWTLAX-26DEC11-B51.5 | finalized | yes |
  | KXLOWTPHIL-26DEC11-B41.5 | finalized | yes |
  | KXLOWTAUS-26DEC11-B30.5 | finalized | yes |
  | KXLOWTCHI-26DEC11-B27.5 | finalized | yes |

  The rules text on every one names the CLI site and says the final value is "as reported by the Weather Company".
  - One `get_event_odds` call (KXHIGHNY-26DEC11) returned HTTP 429 and was not used.
- **Repo / ledger (read-only):**
  - `data/meta/settled.json`: KXHIGH Dec 9–11 results, including AUS B71.5, DEN B61.5 and LAX B69.5 for Dec 11.
  - `data/snaps/2026-12-09, -10, -11, -13`: all ladder quotes.
  - `data/cache/ext.json` and the `data` branch history (788 commits, 2026-12-01 → 2026-12-13 06:06Z; there are no
    commits between 2026-12-11 17:08Z and 2026-12-13 06:06Z): the NWS forecast at each frame and the gridpoint URLs.
  - `data/cache/kalshi_series.json`: KXHIGH* and KXLOWT* are `quadratic`, m 1.0.
  - `pods/P4/research/2026-12-11-nws-vs-market.md` and `settled_day.py`: the PM's Dec 9–10 KXHIGH study (fc − centre
    −1.42°F, ladder +0.27°F) and the Dec 9–10 winners. My −1.50°F at n = 22 extends that study.
  - LESSONS.md P1-06, P4-04 and P4-06.
  - `research/ideas/WEATHER-001…008`, checked for overlap. None measures the sign of the NWS error on KXLOWT or tests
    a bias-corrected NWS against both ladders.
- **Scripts:** in the session scratchpad, not in the repo: `bias.py` (frame table), `an.py` (sign/MAE/slope),
  `brier.py`, `cf.py` (counterfactual taker). The method above is complete enough to rebuild them. The Head of
  Research may copy them to `pods/P4/research/` with the commit.
- **Could not open (UNVERIFIED here):** https://www.weather.gov/lox/asostemperature. WebFetch was refused because a
  permission prompt was unanswered. The physical mechanism rests on WEATHER-006 and its in-repo review, not on a page I
  opened.

## Review (source check, 2026-12-13)
**VERIFIED WITH CORRECTIONS** — `rejected` (measured shelve) stands.
- Re-read KXLOWTMIA-26DEC11-T60 (Kalshi public, 06:22Z): finalized, result yes (min > 60°F, The Weather Company). Matches the file.
- Correction: no web source was opened; the physical explanation for the bias is in-repo (WEATHER-006 review), and 13 of 43 winners are market-decided (leader bid 0.99), not Kalshi `result`. Only 3 distinct dates: the sign result (NWS highs cold, lows warm; ladder unbiased on both) is the durable part, the per-station table is not.
- Consequence: the P4-06 lesson holds with the sign flipped on KXLOWT — a model-disagreement gate on lows sells cold tails. Noted in pods/P4/NOTES.md and pods/P2/NOTES.md.
