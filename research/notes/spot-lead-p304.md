# Does Coinbase spot lead the KXBTC/KXETH sibling book at our latency? (P3, 2026-12-10 06:10 UTC)

PM Ilse Varga, P3, bell A. Script `pods/P3/research/spot_lead_p304.py --hist <bare repo>` (PM wrote and ran it;
output saved beside it as `spot_lead_p304.out.txt`). Read-only: ledger fills, `meta/settled.json`, snapshots, and
the Coinbase/Deribit observations in every ledger commit's `cache/ext.json` (387 commits, median gap 360 s,
latest fetch ts <= the tick, so there is no look-ahead).

## Question
The DVOL study (dvol-width.md) tested only the WIDTH of a spot+vol model; spot cancelled out. The open half of the
pod's thesis is the CENTRE: when Coinbase spot moves, does the sibling KXBTCD/KXETHD book that P3-04 prices off
lag it, so that a quote posted at the next tick is stale? If yes, a one-parameter P3-04 mutant (veto the side spot
has just moved against) would remove adverse selection. P3-04's +30 m markout is about −2.5c, and its quote
fills held to settlement are null.

## Method
For each P3-04 quote BUY fill (216 fills, 4,272 lots, 49 subjects; 11 skipped for missing outcome), value the
bought token with a lognormal bracket probability, width 0.7 x DVOL (the best rescale in dvol-width.md), at three
spot readings:
- `dv_pre` = value at the quote tick − value one tick earlier. This is known when the quote is posted, so it is
  actionable.
- `dv_fill` = value at the fill tick − value at the quote tick. This is the move the taker saw.
- `y` = token outcome − fill price, from settled.json via the sibling interval method, falling back to P3-04's
  own settlement rows. Clustered by subject (underlying × close).

## Results
| cut | fills | y qty-wtd | subject-mean (se, t) | $ |
|---|---|---|---|---|
| all | 216 | +0.01c | −1.24c (3.84, −0.32), 49 subj | +0.64 |
| dv_pre ≤ −2c (spot moved against before we quoted) | 65 | −4.28c | −1.95c (5.99, −0.33) | −53.18 |
| abs(dv_pre) < 2c | 109 | +0.74c | +1.59c (4.89, +0.32) | +16.54 |
| dv_pre ≥ +2c | 42 | +4.68c | +2.26c (3.68, +0.61) | +37.28 |
| dv_fill ≤ −2c (spot moved against before the fill) | 64 | +8.87c | +3.00c (4.85, +0.62) | +109.25 |
| abs(dv_fill) < 2c | 124 | −4.73c | −5.17c (4.87, −1.06) | −114.87 |
| dv_fill ≥ +2c | 28 | +1.03c | +10.53c (5.30, +1.99) | +6.26 |

- Qty-weighted slopes: y on dv_pre is +0.23; y on dv_fill is −0.94, the wrong sign for adverse selection.
- **The dv_pre veto is one subject.** At a 2c cut it would have dropped −$53.18 over 34 subjects. Of that,
  −$63.53 is BTC 26DEC0913 alone (the Dec 9 rally hour). Without that subject the dropped fills made +$10.35.
  The dropped fills lost money in only 9 of 34 subjects.
- **The adverse +30 m markout is not explained by spot moves we can see.** Fills where spot moved against the
  token between the quote and the fill settled *better* (+8.9c), not worse. At our 6-minute tick the
  takers who hit us are not reacting to a Coinbase move that we could have seen. The spot fetch is about
  120 s older than the fill timestamp (median; p90 242 s).

## Verdict
- **No spot-veto or spot-skew mutant for P3-04.** At the engine's cadence, Coinbase spot carries no information
  that the sibling book lacks, at least none that is measurable in 49 subjects.
- With dvol-width.md, both halves of a "spot + vol model beats Kalshi" thesis are now tested on P3's ladders:
  the width loses to the book, and the centre adds nothing. P3's edge, if it has one, is microstructure
  (queue position, the identity), not a better distribution.
- Re-open only if the engine's tick gets much faster than 6 minutes, or if the dv_pre ≤ −2c cut stays negative
  with t ≤ −2 after ≥ 100 subjects (re-run this script).

## Side check: P3-05 (stale bracket pickoff) shadow
- The same spot history, run through P3-05's own jump rule (`max(0.16%, 2.5σ)` between consecutive ticks), gives
  9 BTC and 10 ETH jumps in the 28 h since its `t0`.
- Its memory shows `evs` = 0 and `pers` = [0, 0]. So in 0 of ~19 jumps did a bracket quote stay unchanged with a
  sibling fair ≥ fee + 3c. The thin-bracket set-and-forget quotes it hunts are not there at our latency.
- At this rate the 12-12 shadow gate (≥ 10 events a week) cannot pass. P3-05 will stay a non-trading seat, and
  the locked idle rule should retire it.
