# Is the year-end BTC ladder consistent with its own touch markets? (P3, 2026-12-10 08:13 UTC)

PM Ilse Varga, P3, bell A. Script `pods/P3/research/year_ladder_touch.py` (PM wrote and ran it; output saved beside
it as `year_ladder_touch.out.txt`). Read-only: the 60 ledger snapshots (12-09 01:36 .. 12-10 07:40) plus one live
read of both events through the connector's public `get_event_odds` at 08:11Z.

## Why this lane
Every short-tau "model beats the book" lane is now measured null (dvol-width, spot-lead, crypto-taker-longshot,
index anchors). The long-tau crypto ladders were never looked at: KXBTCY-27JAN0100 (BTC on Jan 1 00:00 ET, 60-s
BRTI average, $5k brackets, tau ~22 d, vol24 10k–90k lots per bracket) sits in the engine universe next to its
touch siblings KXBTCMINY-27JAN01 ("BTC below $K at any time before Jan 1", BRTI) and KXBTCMINMON. Two
different crowds price one distribution, and the shape has to agree. That gives a mechanism I can test without
an external model: Kalshi against Kalshi, from the same fetch.

## References
- Model-free: touch(K) >= P(S_T < K). Never violated in any snapshot.
- Reflection, for a driftless log-price: touch(K) ~= 2 P(S_T < K), so bracket [K1,K2) ~= (touch(K2) − touch(K1)) / 2.
  Jumps that gap down and stay push P(S_T<K)/touch(K) toward 1. This is a reference, not an identity.
- Independent check: lognormal at Deribit DVOL (spot 48,441, DVOL 72.3, σ√T 0.177). It has no skew, so it is
  useless in the 20–30k tail, where it is 0.0–0.4c against a 1c book.

## Results
- **The ladder's own persistence ratio P(S_T<K)/touch(K) is steady at about 0.6.** Over 48 snapshots on 12-09/10
  the mean is 0.63 at 35k and 0.59 at 40k. That is between reflection (0.5) and "every touch stays" (1.0), and it
  is the book's own baseline.
- **Brackets vs reflection value, bid minus reference:**
  - B20-25k: +0.05c mean (12 snaps).
  - B35-40k: +0.4c mean (60 snaps).
  - **B30-35k: consistent until 03:36Z (0.0 to +0.8c). At 04:07Z it jumped to +2.25c and has stayed at +1.2 to
    +2.9c since.** The bid went 2.9c to 5.5c in one tick while touch30 (0.065, 10.6k lots) did not move and
    touch35 rose only 0.12 to 0.13.
- **Live at 08:11Z:**
  - B30-35k: bid 5.7c / ask 7.2c. Reflection gives 3.25c (touch 0.065/0.13) and DVOL-lognormal 3.6c. The two
    independent references agree, and the book's bid is 2.1–2.5c above both.
  - The persistence ratio at 35k is now 0.80 (0.1045/0.13), against its own 0.6 baseline.
  - Neighbours agree with reflection: B25-30 bid 1.1c vs 1.25c, and B35-40 bid 7.7c vs 8.75c.
- **What the book is saying.** One bracket repriced on one tick, with no move in the deeper touch book. That is
  flow into a 10–60-lot bracket bid (vol24 58k lots), not information. If it were information (crash risk), it
  would show in touch30/35 and in B35-40, and it does not.

## What it is NOT yet
- It is 4 hours old: 8 snapshots of one book, serially dependent, so n = 1 episode.
- It cannot be settled before 2027-01-01 05:00Z. The only evidence before then is whether the gap persists or
  mean-reverts (a markout).
- Capacity is small. The worst-case-loss cap of 0.5% of pod capital allows about 530 NO contracts. At ~2.5c that
  is about $13 of expected value on the one bracket.
- The series is annual. KXBTCY alone can never give the 50 settled trades the paper bar needs. A bot would need
  the monthly touch/terminal pairs as well, if Kalshi lists a monthly terminal ladder (none is in the snapshot
  universe today).

## Decision
No bot this shift. Opened CRYPTOVOL-005 with a pre-registered persistence test: `year_ladder_touch.py` re-run at
12-12 08:00Z. Seat a narrow maker only if all three hold:
- B30-35k (or any bracket) bid − max(reflection, DVOL-lognormal) >= +1.5c in >= 80% of the snapshots after
  12-10 04:00Z;
- the gap survives at least one full US session;
- the bracket's vol24 stays >= 10k.

Otherwise shelve the lane. Long-tau ladders are then consistent too, and the only effect was a 1-day flow
dislocation.

## 2026-12-11 08:12Z — persistence test: FAILED early (CRYPTOVOL-005 killed)
`pods/P3/research/cv005_killcheck.py` (out.txt saved). Upper bound bid − refl ≥ 1.5c: B30-35k 36% of 56 snapshots
since 12-10 04:00Z (23 negative, −2.0c at 08:04Z), B20-25k 0/34, B35-40k 0/56. With all ~48 remaining snapshots
assumed passing, the best case is 65% < 80%. B25-30k is never co-recorded with both touch legs; live it reads +1.0c.
Lesson: on a 3-week ladder, a 2c gap against a reference built from two 1c-wide touch books is inside the
reference's own intraday noise (±2–3c here). Test persistence before believing it; this one died in 8 h.
