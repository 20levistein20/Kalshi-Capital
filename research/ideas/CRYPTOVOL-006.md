---
id: CRYPTOVOL-006
title: "SHELVE: BTC 'hit L before U' first-passage markets (KXBTC40VS50, KXBTC45VS50) against the optional-stopping value (U − S)/(U − L). The book's YES was +2 to +4c rich on 12-09 to 12-14, but the gap was gone by 12-14 23:51Z and in the live read. What remains is an unhedgeable BTC-delta bet on 30–45-lot touches"
family: cryptovol
mandate: P3
author: "researcher (research_daily 2026-12-15 bell A)"
status: rejected
claimed_by: null
created: 2026-12-15
---

## Hypothesis
KXBTC40VS50 and KXBTC45VS50 pay YES if BTC's 60-second BRTI average reaches the lower barrier L before the upper
barrier U. Both markets run to Dec 30, 2027, and "neither by the deadline" resolves NO. For a continuous price that is
a martingale, optional stopping gives the value without any vol model:
E[S_τ] = S₀, so P(L first) = (U − S₀)/(U − L).

The static-hedge version makes the same point. Long 1 YES plus long 1/(U − L) BTC pays exactly (U − S₀)/(U − L) at
either barrier, so the identity is a replication bound with spot BTC. Spot S₀ can be read from Kalshi's own KXBTCD
ladder at the same time (its 50% crossing), so the fair uses only Kalshi prices.

The hypothesis was that the Kalshi crowd overprices the crash-first YES. If so, a NO buyer (or a maker selling YES)
collects the gap.

**Measured answer: no tradeable edge.**
- Over 110 engine snapshots per market (12-09, 12-13, 12-14), the YES mid sat above the identity on average:
  - 40vs50: +4.16c mean, positive in 95% of snapshots.
  - 45vs50: +2.36c mean, positive in 87%.
- The gap shrank day by day. It was about 0 by the last snapshot (12-14 23:51Z: +0.1c and −0.8c) and slightly
  negative in the live read at 2026-12-15 00:14Z (−0.5c and −2.4c).
- At the touch, net of the taker fee:
  - 45vs50 averaged +0.05c per contract.
  - 40vs50 averaged +1.89c, on a median YES-bid size of 44 lots.
- A Kalshi-only fund cannot hedge the position. A held NO is long BTC, and its expected value is about 0.04 of its
  standard deviation per episode.

## Mechanism (why the edge would exist and who is on the other side)
- **Proposed counterparty.** YES buyers of "BTC crashes to $40k/$45k first", plus the YES/longshot premium that
  Kalshi takers pay. LESSONS "Outside evidence" (Bürgi, Deng & Whelan) reports takers −31.5% and the bias significant
  in crypto.
- **What the gap implies.** Pricing the mid at the barriers gives an expected price at the stopping time below spot:
  - 40vs50: −0.87% on average, over an expected ~12-day exit.
  - 45vs50: −0.25%, over ~1.4 days.

  Both work out to roughly −30%/yr of drift. That is a bearish tilt, not an option-model disagreement, since the
  fair has no vol input.
- **Why it does not become an edge:**
  1. **It is not stable.** Lag-1 autocorrelation of the gap is 0.73 (40vs50), so 110 snapshots on one BTC path are
     only a few independent observations. The daily mean for 40vs50 fell from +6.89c (12-09) to +4.19c (12-13) to
     +2.66c (12-14), and ended at +0.1c.
  2. **The other side does not keep paying.** The gap at the YES bid that a taker could hit clears the fee in 77/110
     snapshots for 40vs50 but only 49/110 for 45vs50. The live read is negative on both.
  3. **Nobody on Kalshi can take the other leg of the identity.** The arbitrage needs spot BTC. Without it, NO is a
     delta-one long-BTC position, with delta 1/(U − L) per contract.
     - Hedging inside Kalshi with KXBTCD rungs costs more than the gap. A daily rung near the money has delta
       ≈ φ(0)/σ₂₄ₕ ≈ 0.4/$1,430, so it hedges about 2.8 VS contracts. Re-hedging daily at the ~1.7c taker fee is
       about 0.6c per VS contract per day, or ~7.5c over the 12-day expected life of a 40vs50 position, against a
       2–4c gap.
     - Hourly rungs are worse: about 0.08c per contract per hour, or ~24c over 12 days.

## Markets and data
- **Markets, checked live with the connector's public `get_market` / `get_market_orderbook` at 2026-12-15 00:14Z:**
  - **KXBTC40VS50-BTC-27DEC30** (active): YES 0.42 (28 lots) / 0.43 (0.98 lots), last 0.43. vol24 39,934, OI 61,996.
    Book: YES bids 0.29–0.42 (1,000 lots at 0.40), NO bids 0.33–0.57.
  - **KXBTC45VS50-BTC-27DEC30** (active): YES 0.82 (1 lot) / 0.85 (2.24 lots), last 0.85. vol24 17,111, OI 26,496.
    Book: YES bids 0.61–0.82, mostly 100-lot levels at 0.73–0.77.
  - **KXBTC40VS50-BTC-27DEC31 and KXBTC45VS50-BTC-27DEC31** are finalized with **result "no"**. Both closed
    2026-12-09 15:44:28–30Z, when BTC reached $50k first during the 12-09 rally. Kalshi relisted the pair as
    -27DEC30. This is the only settled episode: n = 1.
  - **Rules, verbatim from the market record:** "'Reaches' means the price touches or falls below $40,000 … OR
    touches or rises above $50,000 … Price is measured using the CF Real-Time Index, taking a simple average over any
    60-second period … If neither threshold is reached by the deadline, the market resolves to No."
  - The fee field in the snapshots is ['k', 1.0, 0]: taker multiplier 1, maker fee 0. Tick 0.01.
  - **Spot proxy, live:** KXBTCD-26DEC1420 (8 pm EST close):
    - T45699.99: 0.50/0.51 (1,754 / 560 lots).
    - T45799.99: 0.35/0.36.
    - T45899.99: 0.20/0.21.

    The 50% crossing is S ≈ $45,703. That gives fair 0.430 for 40vs50 (book mid 0.425, −0.5c) and 0.859 for
    45vs50 (book mid 0.835, −2.4c).
- **Excluded: KXBTC25VS100-BTC-27DEC31.** Its mid is 30–37c below (U − S)/(U − L) in every snapshot. With a
  −47%/+113% band and a 1-year deadline, "neither, so NO" has a large probability, so the identity does not apply.
  Pricing it needs a vol model, which is the "model vs Kalshi" lane the lessons close.
- **Data the engine has:**
  - Both VS series are in every recent snapshot (`data/snaps`, 30-min cadence) with yb/ya/sizes/vol24/oi, and so is
    the KXBTCD ladder.
  - `data/episodes/*/steps.jsonl.gz` holds **no** VS books or prints (checked: 0 rows). The taker side of the VS flow
    is therefore unknown.
  - No external feed is needed.
- **Script:** `/tmp/claude-0/-home-claude-kalshi-capital/c6be301d-c621-52da-91b3-21b5307561e4/scratchpad/cryptovol/vs_gap.py`
  (read-only over `data/snaps`). Output is saved beside it as `vs_gap.out.txt`.
  - Spot = linear 50% crossing of mids of the nearest KXBTCD event closing ≥ 10 min after the snapshot, using rungs
    with spread ≤ 5c.
  - Fee = ceil(0.07·C·P·(1−P)) to the cent at C = 100.
- **Clock:** slow (30 min) would be enough. The fair has no gamma: d(fair)/dS = −1/(U − L).

## Expected edge net of fees and spread, and capacity
Snapshots 12-09 to 12-14 (`vs_gap.out.txt`):

| market | n | mid − fair | taker NO: bid − fair − fee | net > 0 | YES-bid size med | vol24 med | last snap (23:51Z) | live 00:14Z |
|---|---|---|---|---|---|---|---|---|
| 40vs50 | 110 | +4.16c (sd 4.09) | +1.89c | 77/110 | 44 | 49,206 | +0.1c | −0.5c |
| 45vs50 | 110 | +2.36c (sd 2.73) | +0.05c | 49/110 | 32 | 14,522 | −0.8c | −2.4c |

**Fee arithmetic (taker NO, C = 100):**
- Best case, 12-14 21:49Z, 40vs50 at YES 0.41/0.42 with fair 0.360.
  - The NO costs 0.59. Fee = ceil(0.07·100·0.59·0.41 = 1.6933) = $1.70, so 1.70c per contract.
  - Net = (0.41 − 0.360) − 0.017 = **+3.3c** on 746 lots.
- Live now, YES bid 0.42 with fair 0.430.
  - Fee = ceil(0.07·100·0.58·0.42 = 1.7052) = $1.71.
  - Net = −1.0c − 1.71c = **−2.7c**.
- 45vs50 live, YES bid 0.82 with fair 0.859.
  - Fee = ceil(0.07·100·0.18·0.82 = 1.0332) = $1.04.
  - Net = −3.9c − 1.04c = **−4.9c**.

**Maker variant (maker fee 0).**
- The P3-01 exposure rule passes here, which is unusual for crypto. Over the engine's ~210 s quote exposure at ~60%
  book vol, BTC's sd is 45,700·0.6·√(210/31,536,000) ≈ $71, so the fair moves 0.71c (40vs50) or 1.42c (45vs50).
  That is below a 2c edge.
- A YES ask at fair + 2c would therefore not be a free option. But fills from takers who buy YES above the identity
  are the flow that, by the last snapshots, no longer exists.

**Capacity and variance (why even a real +2c fails the fund's bar).**
- The per-market cap is 0.5% of pod capital, $500 on $100k. On 40vs50 NO at ~0.6, that is ~830 contracts and
  +2c EV ≈ $17.
- The position's delta is 830/10,000 = 0.083 BTC (~$3.8k notional). BTC's sd over the ~12-day expected life is
  0.6·√(12/365) ≈ 10.9%, about $410.
- EV/SD per episode ≈ 0.04. Per contract held to resolution: sd = √(0.36·0.64) ≈ 0.48 against EV 0.02.
- A settlement-scored test would need about 2,500 episodes for t = 2. A 45vs50 episode lasts ~1.4 days and a 40vs50
  episode ~12 days.

## Kill condition (pre-declared)
Shelved now on its own measurement: the gap is ≤ 0 in the last snapshot and the live read, and the instrument is
unhedgeable. **Re-open only if all of the following hold** on a re-run of `vs_gap.py` (copied into a pod's research
folder) by **2026-12-29**, on ≥ 14 new recorded days:
1. In each of two separate calendar weeks, taker-NO net (bid − fair − fee) > +1.5c in ≥ 50% of snapshots on the same
   VS market.
2. The median YES-bid size behind those snapshots is ≥ 100 lots.
3. A live connector read on the re-open day agrees within 1c.

Even then, seat only a maker scored on a **+60 min identity markout**: mean over fills of fair(t+60m) − price,
clustered by hour. Under the martingale the per-hour noise is $293/(U − L), which is 2.9c (40vs50) or 5.9c (45vs50).
- Kill at ≥ 30 fill-hours if the mean markout is < +1c.
- Kill if net P&L < 0 after 21 days.

If the re-run fails, the first-passage lane is closed.

## Risks and failure modes
- **LESSONS P3-02 (mechanisms 2–3).** NO on "lower first" is long BTC, and so are P3-06's tail NOs and every
  favourite-side crypto rung. The same subject and the same path would compound one directional bet. It must be sized
  as one BTC subject.
- **LESSONS CRYPTOVOL-005 kill ("a 2c gap inside the reference's own intraday noise").** The same failure is visible
  here. A daily mean of +4c decayed to 0 within 3 recorded days, and the gap's autocorrelation makes 110 snapshots a
  handful of observations.
- **crypto-taker-longshot.md (selection artefact).** Only one settled episode exists: the DEC31 pair, NO, a win for
  the NO side. Using it as evidence would repeat the "settled subset" error.
- **LESSONS P3-01.** The exposure-window rule passes for this market (≤ 1.42c of fair move over ~210 s), so the
  maker is not a free option. The risk is a fill rate of ~0 once the gap is gone, which is P3-03's idle-seat failure.
- **Identity caveats (each ≤ ~1c, none observed to matter):**
  - Risk-neutral BTC drift (funding/rates ~4%/yr) over 12 days: ≈ $60, ≈ 0.6c on 40vs50, in the direction that
    widens the gap.
  - The 60-second-average touch makes both barriers marginally harder to reach.
  - "Neither by Dec 30, 2027" is ~0 for these bands.
  - Spot-proxy fetch vintage, ~160 s between series in one tick: noise of ~0.6–1.3c, no bias.
- **Rules risk.** The rules say "any 60-second period" of the CF RTI. Kalshi's choice of averaging window was not
  checked against a past settlement beyond the 12-09 NO result.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi **KXBTC40VS50-BTC-27DEC30**, `get_market` 2026-12-15 00:14:20Z (https://kalshi.com/markets/kxbtc40vs50):
  - active; YES 0.42 (28 lots) / 0.43 (0.98 lots); vol24 39,934.16; OI 61,996.25.
  - Rules quoted above. Close 2027-12-31 04:59Z.
- Kalshi **KXBTC40VS50-BTC-27DEC30**, `get_market_orderbook` 00:14Z: YES bids 0.29×555 … 0.40×1,000, 0.41×90.67,
  0.42×28; NO bids 0.33×66 … 0.55×969.96, 0.56×40, 0.57×0.98.
- Kalshi **KXBTC45VS50-BTC-27DEC30**, `get_market` 00:14:14Z: active; YES 0.82 (1 lot) / 0.85 (2.24 lots); last 0.85;
  vol24 17,110.84; OI 26,496.22; same rules text.
- Kalshi **KXBTC45VS50-BTC-27DEC30**, `get_market_orderbook` 00:14Z: YES bids 0.61×79.17, 0.73–0.77 ×~100 each,
  0.78×12, 0.80×25, 0.81×28, 0.82×1; NO bids 0.06×438 … 0.14×290.76, 0.15×2.24.
- Kalshi **KXBTC40VS50-BTC-27DEC31**, `get_market` 00:14:14Z: finalized, result **no**, close_time
  2026-12-09T15:44:28Z, volume 311,043.77.
- Kalshi **KXBTC45VS50-BTC-27DEC31**, `get_market` 00:14:14Z: finalized, result **no**, close_time
  2026-12-09T15:44:30Z, volume 35,805.49.
- Kalshi **KXBTCD-26DEC1420**, `get_event_odds` 00:14:22Z: settlement source CF Benchmarks BRTI, hourly cadence,
  strike 2026-12-15T01:00Z. Page 1 held the 52.4k–57.3k rungs only.
- Kalshi **KXBTCD-26DEC1420**, `get_market` on three rungs at 00:14:29Z:
  - T45699.99: 0.50/0.51 (1,753.56 / 560.49 lots).
  - T45799.99: 0.35/0.36 (490.39 / 4,015.26).
  - T45899.99: 0.20/0.21 (407.87 / 2,392.20).
  - Rules: 60 s simple BRTI average before 8 pm EST.
- Engine ledger, read-only:
  - `data/snaps/2026-12-09 … 2026-12-14/*.json.gz` (209 snapshots; 110 rows each for 40vs50/45vs50, 161 for 25vs100).
  - `data/meta/rules.json` (KXBTC25VS100/40VS50/45VS50 rule text).
  - `data/episodes/*/steps.jsonl.gz` (0 VS rows).
- Measurement: `/tmp/claude-0/-home-claude-kalshi-capital/c6be301d-c621-52da-91b3-21b5307561e4/scratchpad/cryptovol/vs_gap.py`
  and `vs_gap.out.txt` (all snapshot figures above).
- Repo context: LESSONS.md P3-01, P3-02, P3-03, P3-04 and "Outside evidence"; research/notes/spot-lead-p304.md,
  year-ladder-touch.md, touch-nesting.md, crypto-taker-longshot.md, macro-hours-crypto.md (BTC book vol median 62%);
  research/ideas/CRYPTOVOL-001…005, STRUCTARB-003 and SETTLELAG-005 (titles), all checked so this does not duplicate them.

## Review (source check, 2026-12-15)
**VERIFIED** — status stays `rejected` (measured shelf). Reviewer re-opened `get_market` KXBTC40VS50-BTC-27DEC31 at
2026-12-15T00:22:09Z: finalized, result no, close 2026-12-09T15:44:28Z, volume 311,043.77, rules "60-second simple average of
the CF Real-Time Index … neither reached by the deadline → No", all as stated. The shelf rests on the author's own archive
measurement (gap +4.16c / +2.36c at mid over 110 snapshots, gone by 12-14 23:51Z and negative live) and on the fact that a
held NO is long BTC with no Kalshi hedge cheaper than the gap; no web page is load-bearing. Re-open test by 2026-12-29 as written.
