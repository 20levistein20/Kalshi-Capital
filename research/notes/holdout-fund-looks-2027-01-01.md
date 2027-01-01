# The fund's five hold-out looks (made 2027-01-01 15:53-15:57Z, Head of Research, bell C)

The backfill was complete, five registered fund looks were unmade, and `holdout.py power` read none of them CANNOT PASS
or UNLIKELY TO PASS, so none needed `--anyway`. Each is the one cell or bot the fund would seat with size if it held,
so all five were spent (looks used fund-wide: 5 of 8; desks: none). Verdict lines, whole:

| ID | Verdict line (whole) |
|---|---|
| HO-FUND-001 | NOT CONFIRMED: +2.25 a close day, t 0.56 on 52 hold-out close days, under the fund's bar 3.02: a lead to carry forward, not evidence |
| HO-FUND-002 | NOT CONFIRMED: +2.52 a close day, t 0.40 on 26 hold-out close days, under the fund's bar 3.02: a lead to carry forward, not evidence |
| HO-FUND-003 | CONFIRMED out of sample: +2.03 a close day, t 7.72 on 146 hold-out close days against the fund's bar 3.02, 10 losing days, worst -21.27. Evidence on quotes and outcomes; size is shown only by a seat on recorded books |
| HO-FUND-004 | REJECTED: -0.02 a close day over 41 hold-out close days |
| HO-FUND-005 | CONFIRMED out of sample: +8.25 a close day, t 5.61 on 124 hold-out close days against the fund's bar 3.02, 18 losing days, worst -85.90. Evidence on quotes and outcomes; size is shown only by a seat on recorded books |

Power before the looks (in sample only): 001 CAN PASS ONLY AT THE FULL MEAN (99 in 100 at the in-sample mean, 35 at half);
002 NOT READABLE (no losing day in sample); 003 full mean only (85 / 16); 004 full mean only (88 / 18); 005 full mean only
(79 / 13). Results are files `research/holdout/results/HO-FUND-00{1..5}.md`, one line each in `LOOKS.jsonl`.

## What each one says

- **HO-FUND-001 (the natgas shoulder, NO 10-25c one hour out) did not replicate on KXNATGASD in the earlier months.**
  +2.25c against +10.85c in sample, 8 of 52 close days losing against 2 of 49. Its mirror (YES 75-90c) was +8.19c, t 2.45,
  so the hold-out shows a one-sided centre bias that flipped side, not the shoulder. P3-03 and P3-04 keep their Rookie
  caps, no allocation above $2,500 on the cell, and LADDERFAIR-321 records it as not out of sample (as registered).
- **HO-FUND-004 (P3-03's file as a bot) is REJECTED:** -0.76 in all over 41 close days, 7 lost. As registered, if 001
  is not confirmed and this is rejected, P3-03 stays a capped measurement; do not size it on its candle record.
- **HO-FUND-005 (the daily shoulder without natgas) is CONFIRMED, and the confirmation is uneven: read the table before
  sizing.** +8.25c a close day, t 5.61, on 124 days. By series in the hold-out: KXGOLDD +13.97c (0 of 36 events lost,
  YES hit 0.00), KXSILVERD +13.92c (0 of 43 lost), KXAAAGASD +6.42c (t 2.04), KXWTI +4.78c (t 1.25), KXBRENTD +3.90c
  (t 0.89), KXCOPPERD -1.06c (14 events), KXDIESELD -38.27c (2 events, one loss). Gold and silver carry the t; the
  WTI, Brent and AAA legs are positive but each is under t 2.1 alone, and copper is flat. The 18 losing days are 85c
  each, so this is a tail bet paid in small steady wins. I did NOT drill the hold-out beyond this look (that would be an
  unregistered look). The mirror (YES 75-90c) was +2.86c, t 1.23, so the effect is one-sided here, as in sample.
  Candle closes have no displayed size: the seat is sized on recorded books (median 431 contracts displayed, 10th
  percentile 42, 15 events on 8 close days so far).
- **HO-FUND-003 (NO on sub-10c rungs in the last two hours) is CONFIRMED but small:** +2.03c a close day, t 7.72, 10
  losing of 146 days, worst day -21.27c (nine ladders pooled; KXTTFD has no rung). Gold (+2.41c) and copper (+2.30c)
  never lose; WTI is flat (-0.03c). The fee is taken off already, but a 90c+ NO buys 2c, so a seat is sized by the worst
  day, not the mean, and needs recorded size. Per its registration: one pooled bot through admit.py and
  `backtest.py --mode history`, then a Rookie seat.
- **HO-FUND-002 (weekly favourites) is NOT CONFIRMED:** +2.52c, t 0.40 on 26 days against +14.15c in sample with no
  loss; KXSILVERW (-35.16c) and KXGOLDW (-7.79c) lost, Brent, copper and WTI won. Its mirror (NO 10-25c) was +10.65c, t 2.82
  on 25 days: a lead, not a look (the mirror is not registered and is not to be re-asked). WEEKFAV-701 stays a forward
  test on recorded books under its own kill rule; no desk seats it.

## Consequences for the desks (the dispatcher will hand the two CONFIRMED and the REJECTED result to PMs)

1. HO-FUND-005 CONFIRMED: **HO-P1-001, HO-P4-001 and HO-P6-001 are left unspent for good** (the pooled answer covers
   them; do not make them "to see"). Each desk owning a series in the pool (P1 Brent/WTI, P4 AAA/diesel, P6 gold/silver)
   may trade the cell on its own series with one file through admit.py, `backtest.py --mode history` and `--mode fine`,
   on the forward board the same shift, then a Rookie seat sized on recorded displayed size. **Gold and silver (P6) are
   where the hold-out edge is; P4 and P1 should expect a third of it.** The CIO names who runs the pooled file.
2. HO-FUND-003 CONFIRMED: the tail-bet bot in the registration, sized by worst day.
3. HO-FUND-001 NOT CONFIRMED and 004 REJECTED: P3 does not size the shoulder up; if a P3 mutant is written, its
   filters are the thing to change (one mutant, through admit.py) and it goes on the forward board, not into the vault
   (no look is spent on P3's cell again).
4. Looks left fund-wide: 3 of 8. 002's mirror and the KXDIESELD / KXCOPPERD rows of the lead table are the candidates;
   spend one only on a cell you would seat with size, after `holdout.py power`.
