# Crypto threshold ladders: are the tails fat, and does anyone get paid for it? (P3, 2026-12-11 03:5xZ, PM Ilse Varga)

**Script:** `pods/P3/research/tail_calibration.py` (PM wrote and ran; `tail_calibration.out.txt`). Read-only; inputs
`data/snaps` (12-09 01:36Z onward), `data/meta/settled.json`, `config/fund.json` (fees).

**Why.** `macro-hours-crypto.md` §2 found realised z at the last fit 30–75 min out with sd 1.29 and |z| > 2 in 15%
(26 closes) and said "the book's core width under-covers moves". If true, the longshot side of each KXBTCD/KXETHD
threshold rung is cheap and P3-06 (which sells bracket tails) is on the wrong side. Untested: whether a quoted
price ever paid.

**Method.** Per snapshot and threshold event: the same probit fit (two-sided rungs, spread ≤ 10c, 3–97c, ≥ 3 rungs).
One snapshot per close per horizon bucket (the latest in it). z from the sibling-inferred settlement interval
(only when narrow). Rung test: every rung with a known outcome, distance d = (ln K − ln m)/σ, buy the longshot
token (YES if K above the median, else NO) at its ask with the taker fee, and at mid. Close = unit; SE also
clustered by hour key (BTC and ETH of one hour are about one draw).

**Results.**
1. **Width regressed toward the book.** 20–45 min: n 28 closes (~14 hours), z sd **1.17**, |z|>1 28.6% (Gaussian
   31.7%), |z|>2 7.1%. 45–90 min: n 12, sd **1.08**. The 1.29 was mostly the small sample. With ~20 independent
   hours the SE of an sd is ~0.16: not different from 1.
2. **No longshot bucket pays beyond 2 SE after fees.** Best cell: 20–45 min, |d| 2–3, 228 rungs / 57 closes,
   7 longshot wins vs 1.8 Gaussian-implied, taker **+1.46c (clustered SE 2.14)**, mid +2.72c (SE 2.46). Near the
   money (|d| 0.5–2) every cell is within 1 SE of zero or negative. The deep tail (|d| ≥ 3, quoted 1/2c) loses
   the buyer 1.5c at mid in every bucket: 2 wins in 529 rungs at 20–45 min, 0 in 514 at 5–20 min.
3. **Tail events are unscheduled.** The 9 rung wins at |d| ≥ 2 come from 4 moves: BTC 26DEC0908 (4 rungs, the
   12-09 rally, z > 3), ETH 26DEC0910, ETH 26DEC0921, BTC+ETH 26DEC1018. None in the FOMC block (0913–0915) or
   the CPI close (1009), which the book had already widened (macro-hours note §1). 4 tail hours vs ~1.7 expected
   at 4.6% over ~36 hours: Poisson P(≥ 4) ≈ 0.09. Suggestive, not evidence.
4. **Horizons ≥ 3 h (P3-06's thesis window) have 4–8 closes in the recorded data.** Nothing can be said there yet.

**Verdict.** No bot. The fat-tail lane has no measured edge; the book's near-money and 2σ prices are fair within
noise, and the only consistent loser (the 1–2c deep tail) is exactly where P3-06 already sits behind ~3,000-lot
NO walls. P3-06's risk is real but unmeasured: tail hours came from unscheduled moves, so a calendar filter would
not protect it.

**Pre-registered re-run** (decisions.jsonl, P3): at ≥ 100 closes in the 20–45 min bucket (~12-13). Write a
CRYPTOVOL idea "buy far threshold rungs" only if the |d| 2–3 taker cell is > +2 clustered SE after fees AND
the tail hours are not one move. Otherwise drop the fat-tail hypothesis for good.
