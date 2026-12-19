# Are Kalshi's BTC touch markets consistent with the nested touch and terminal markets? (P3, 2026-12-10 10:20 UTC)

PM Ilse Varga, P3, bell A. Script: `pods/P3/research/touch_nesting.py`. I wrote and ran it, and saved the output beside it
as `touch_nesting.out.txt`. The study is read-only. It uses all 64 ledger snapshots (12-09 01:36 to 12-10 09:42) and
one live read of the three touch events through the connector's public `get_event_odds` at 10:10Z.

## Why this lane
Every "model beats the book" lane on crypto ladders is now measured null: DVOL width, spot lead, taker longshot and
the index anchors. The one P3 lead left is CRYPTOVOL-005, a KXBTCY bracket against its own touch book. Its
generalisation needs no model at all: different Kalshi crowds price the same BTC path in four series. If any two
disagree beyond the spread, the difference is a lock. Each comparison below is made inside one snapshot, so there is
no spot, no vol and no look-ahead.

## The relations tested (all model-free, all lockable when violated)
- **N, nested horizon.** KXBTCMINY(K) ("below K before Jan 1 00:00 ET") and KXBTCMINMON(K) ("below K through Dec 31
  11:59 PM ET") resolve on the same remaining path, 1 minute apart, for strikes not yet hit. Their prices should be
  equal.
- **T, touch ≥ terminal.** A Jan 1 BTC price ≥ K means the BRTI was ≥ K in December. So MAXMON(K) ≥ the sum of the
  KXBTCY bracket YES bids wholly above K. Any subset of brackets is both a valid bound and a valid lock. The same
  holds below K for MINMON and MINY.
- **D, touch ≥ an earlier terminal.** KXBTCD (a December daily close) P(≥ K) ≤ MAXMON(K). KXBTCPRICE (below K on
  a December date) ≤ MINMON(K) and MINY(K).

## Results: the BTC touch complex is consistent
- **N.** Strikes 30k, 35k and 40k, with 16, 64 and 64 snapshots:
  - Mid differences average +0.1c, +0.4c and −0.5c.
  - The books cross by +1c to +2c at the touch in 25 of 144 snapshots.
  - Net of taker fees, the best lock is −1c to −2c in every snapshot. **Never lockable.**
  - Live at 10:10Z: 20k 2/3 vs 2/4; 25k 4/5 vs 4/6; 30k 5/7 vs 5/6; 35k 13/16 vs 12/16; 40k 31/32 vs 31/32.
- **T.** No violation in any snapshot:
  - MAXMON 65k, 67.5k and 72.5k sit +4c to +6c above the bracket bound on average (minimum slack +2.8c).
  - MINMON and MINY sit +4c to +16c above the bound below K.
  - The best net lock is −6c to −16c.
- **D.** MINMON/MINY 40k vs KXBTCPRICE-40000 (Dec 20) has slack of +15c to +27c, and there are no violations. KXBTCD
  strikes never reach MAXMON's lowest open strike (65k), so that pair never co-exists.
- ETH: the universe has only one KXETHMINY strike and one KXETHMAXMON strike, so no ETH pair exists to test.

## Two side findings
- **CRYPTOVOL-005 preview** (`year_ladder_touch.py` re-run): the B30-35k bid is still +2.2c to +2.5c over the
  reflection value from 07:10 through 09:42. The 06:39 snapshot was +1.15c, below the pre-registered +1.5c bar. The gate
  stays on 12-12 08:00Z, unchanged.
- **Rules ambiguity, not an edge.** MAXMON, MINMON and MINY rules_secondary say that at each minute "the top 20% and
  bottom 20% of the cumulative dataset are removed" before averaging. Read literally, that is a running trimmed mean
  since issuance, not a touch. Kalshi's own series slug is "bitcoin-monthly-one-touch". The market prices all three
  as touches, consistently (N above, and the reflection fit in year-ladder-touch.md). No settled strike in the
  universe can show which reading Kalshi applies. Betting on a rules reading against the whole book with no
  settlement evidence is not edge. If anyone wants this lane, the test is a past month's settled MAX/MIN strikes
  against the BRTI path.

## Decision
No bot and no idea. The cross-series touch/terminal lane on BTC is closed: crowds that price the same path agree to
within the taker fee. P3's two free seats stay empty. The only open P3 lead is still CRYPTOVOL-005 at its 12-12 gate.
