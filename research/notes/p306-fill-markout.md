# P3-06 fill-conditional markout (PM Ilse Varga, 2026-12-11 12:40 UTC)

**Question.** The 12-11 LESSONS line found that, fund-wide, favourite-side maker buys (≥ 0.85) are a selected sample:
456 non-lock contracts @0.927 paid 0.862. P3-06 is the purest favourite-side maker in the fund (NO bids at 0.89–0.97 on
crypto/index bracket tails), and the line names it as unhedged-by-design, where "the fill-conditional question does
apply". This note measures it on P3-06's own fills.

**Method.** `pods/P3/research/markout_p306.py` (read-only; output in `markout_p306.out.txt`). For every P3-06 NO buy:
the NO mid (1 − YES mid, two-sided books only) in the last engine snapshot before the fill, in the first snapshot at
least +30 / +60 / +120 min after, the last snapshot before close, and the engine's own settlement payout. Markout = NO
value − price paid, in cents. Subject = underlying × close. No data past what the ledger holds.

**Result (17 fills, 377 contracts, 7 subjects, 9 settled markets).**

| horizon | qty-wt | subject-mean | t(subj) | share < 0 |
|---|---|---|---|---|
| pre (before fill) | +0.16c | +0.22c | +0.34 | 44% |
| +30 min | −0.98c | −3.91c | −1.92 | 59% |
| +60 min | −0.93c | −4.07c | −1.20 | 62% |
| +120 min | −1.92c | −7.56c | −1.62 | 67% |
| settlement | +1.85c | −19.0c | −0.80 | 10% |

- The bot buys **at the mid** (no queue advantage) and the NO mark then **falls** after the fill, even though time decay
  should lift a tail NO that stays out of the money. The share of fills marked against it grows with the horizon.
- Its quantity-weighted modelled edge at fill is only **+0.80c** (`min_edge` 0.4c). The +60 min drift (−0.93c) already
  eats all of it, and the +120 min drift (−1.92c) is more than double.
- Settlement is still positive quantity-weighted (+1.85c, the status "real edge"). The subject-mean is negative because
  of one 4-lot ETH loss (−90c), and the open NDX T26200 1-lot is marked −39c.
- Seven subjects (five fills sit on one BTC ladder) is far too few to act on. The sign agrees with the fund-wide line.

**Pre-registered rule (decisions.jsonl, 12-11).** Re-run every shift after new settles.
- **(A) mutant:** at ≥ 12 fill subjects, if the +60 min qty-weighted markout ≤ −(qty-weighted edge@fill) with
  subject-mean t ≤ −1.5, gate a W51 mutant that changes ONE thing: `min_edge` raised to cover the measured +60 min
  markout.
- **(B) retire:** at ≥ 12 settled subjects, if the settlement qty-weighted markout < 0 with subject-mean t ≤ −1, retire.
- Neither is met today (7 fill subjects, 4 settled subjects).

**What would make me wrong.** Tail brackets drift with spot. If P3-06's fills cluster on days when spot happened to
trend toward its brackets, the markout is market beta, not selection. Test that when (A) fires: compare the markout
with the same brackets' unconditional 60-min mid change over the same hours.
