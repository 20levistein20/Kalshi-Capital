---
id: MACRO-001
title: Fed cross-series identity - KXFED upper-bound ladder vs KXFEDDECISION (and KXFEDCOMBO) for the same meeting
family: macro
mandate: P5
author: senior researcher (P5/P6 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
For one FOMC meeting, three Kalshi series price the same number, the upper bound of the
target range after the meeting. They are the KXFED-<mtg> "above X%" ladder, the mutually
exclusive KXFEDDECISION-<mtg> buckets (cut >25, cut 25, hold, hike 25, hike >25) and the
KXFEDCOMBO-<mtg> rate x dissent buckets. With the current range known (3.75-4.00% after the
Oct 28 2026 meeting), each ladder strike is an exact sum of decision buckets:
- KXFED-26DEC-T4.25 = H26 (hike >25bp)
- KXFED-26DEC-T4.00 = H25 + H26
- KXFED-26DEC-T3.75 = H0 + H25 + H26 = 1 - C25 - C26
- KXFED-26DEC-T3.50 = 1 - C26
- For each rate bucket r, the sum of the KXFEDCOMBO-26DEC-r-* dissent buckets = KXFEDDECISION r

When one book reprices on news and the other lags, a hedged basket that pays exactly $1 in
every outcome can be bought for less than $1 net of fees. This is internal arithmetic only
and does not need a view on the Fed.

## Mechanism (why the edge exists and who is on the other side)
Liquidity in the two series is segmented. In the 2026-12-01 snapshot, open interest was
about 7.87M on KXFEDDECISION-26DEC-H0 and 6.20M on H26, against 226k on KXFED-26DEC-T4.25 and
203k on T4.00. Retail flow ("will the Fed hike?") goes to the decision market. The ladder is
quoted by fewer makers, who re-quote more slowly after a data print, a Fed speaker or a
headline. The counterparty is the stale resting quote on the slower book, usually the ladder.
Its owner is a liquidity provider who has not yet updated. This is a latency and segmentation
edge and depends on an event happening, so most days there is nothing to trade.

## Markets and data
- Kalshi series / market types: KXFED-<YYMON>-T<x.xx> (ladder, mutually_exclusive=false,
  collateral DIRECNET); KXFEDDECISION-<YYMON>-{C26,C25,H0,H25,H26} (mutually_exclusive=true,
  MECNET); KXFEDCOMBO-<YYMON>-<rate>-<dissent> (e.g. KXFEDCOMBO-26DEC-25H-T0). Seen on
  2026-12-01: KXFED-26DEC-T4.25 4/5c, T4.00 98/99c; KXFEDDECISION-26DEC-H26 5/6c, H25 93/94c,
  H0 1/2c, C25 and C26 with 1c asks and no bids. All identities held within one tick.
- Data: top-of-book and top-5 depth for every market in both events; rules text (to check that
  the ladder's "upper bound published ... following the meeting" and the decision market's "does a
  Hike of X" read the same); current target range from the last FOMC statement
  (federalreserve.gov press release, keyless HTML), which is the anchor for the mapping. Optional:
  NY Fed EFFR (keyless JSON) as a sanity check that no intermeeting move has happened.
- Clock: fast (2 min). Violations come from repricing lags after news. Most are gone well
  inside 30 minutes.

## Expected edge net of fees and spread, and capacity
Per the Kalshi fee schedule (effective 2026-07-07), KXFED and KXFEDDECISION both have maker
multiplier 1 and taker multiplier 1, so both legs pay fees. The engine's `fee` field must
confirm this per series at runtime.

Two-leg example, T4.25 against H26. Buy YES T4.25 at ask a and buy NO H26 at (1 - b), where b is
the H26 YES bid. Exactly one of {T4.25 YES, H26 NO} pays $1 unless the identity breaks. Gross =
b - a per contract.
- Taker fees for C=100 at a=0.05: ceil(0.07*100*0.05*0.95)=ceil(0.3325)=$0.34. NO leg at
  0.94: ceil(0.07*100*0.94*0.06)=ceil(0.3948)=$0.40. Total $0.74, or 0.74c/contract.
- A 1c violation (b - a = 0.01) nets +0.26c/contract. A 2c violation nets +1.26c.
- At mid-range prices fees are much larger. For two legs near 0.5, C=100: 2 x
  ceil(0.07*100*0.25) = 2 x $1.75, or 3.5c/contract, so the violation must be >= 4c.
- Rule: trade only if (b - a) >= ceil-to-cent(fee_leg1 + fee_leg2)/C + 1c of safety.
- If one leg can rest as a maker (0.0175 rate) and the other is taken, the threshold drops
  roughly 25%. Only the taken leg is certain to fill, so legging risk has to be limited to
  one fast tick.
- Three-leg version (T4.00 against H25 + H26) pays three fees. It needs about 1.5x the threshold.

Capacity is set by the risk caps, not by the books. Worst case per market is <= 0.5% of $10,000,
which is $50. The NO leg at 94c risks 94c/contract if the identity breaks, so it is capped at
about 53 contracts, and the subject cap ($150) allows about 3 such pairs. At 1-2c net that is
roughly $0.15-$1.00 per opportunity. Frequency is unknown: the snapshot showed no violation.
This is a low-capacity, high-certainty sleeve. Its value is that it is close to riskless and
checks the engine's subject-level worst-case aggregation across two series. If the engine
recognises the pair as one subject, the hedged worst case is about -fees and the cap stops
binding. That mapping (KXFED-<mtg> and KXFEDDECISION-<mtg> are one subject) must be declared.

## Kill condition (pre-declared)
- Kill immediately if any settled pair pays anything other than exactly $1/contract. That
  would mean the identity mapping is wrong.
- Kill if fewer than 8 qualifying violations (>= threshold, with fillable size >= 10 contracts at
  the quoted level) are seen across the Dec 9 2026 and Jan 2027 meetings combined. The capacity
  is not there.
- Kill if realised net P&L after 20 executed pairs is below +0.5c/contract.

## Risks and failure modes
- Identity break. An intermeeting move before Dec 9 counts for KXFED ("upper bound published
  following the meeting") but not for KXFEDDECISION ("does a Hike ... on December 09"). A
  cancelled meeting resolves KXFEDDECISION to "maintains". Mitigation: recompute the mapping
  from the latest official range at every tick, and stop trading if EFFR moves out of the
  current range.
- Legging risk. On the fast clock the second leg can move before it fills. Take only legs
  whose displayed size covers the full quantity. Never leave a one-legged position open for
  more than one fast tick; flatten instead.
- Fee rounding. The schedule describes rounding to a "centicent" while the brief uses whole
  cents. The cent version is the conservative one used above.
- Lesson KA-014 does not apply. This is not a directional macro bet and never adds on adverse
  moves. A pair is entered once at a locked edge.
- Overlap: STRUCTARB-002 (P8) covers generic ladder-vs-bucket mappings. MACRO-001 is the Fed-specific case with the current-range anchor, so coordinate subject caps.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?) - taker fee is round-up of M x 0.07 x C x P x (1-P), maker is M x 0.0175 x ...; KXFED and KXFEDDECISION are both on the maker-fee list; effective 2026-07-07.
- [FOMC statement, Oct 28 2026](https://federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm) - target range held at 3-3/4 to 4%, vote 10-2, two dissents favoured a 25bp hike. This sets the ladder-to-bucket mapping.
- Kalshi public API via MCP get_event_odds, KXFED-26DEC and KXFEDDECISION-26DEC, fetched 2026-12-01 22:30Z - quotes and OI above; KXFED closes 18:55Z Dec 9, KXFEDDECISION 18:59Z; rules text quoted in the ladder mapping.
- [Diercks, Katz, Wright - Kalshi and the Rise of Macro Markets (FEDS 2026-010, PDF)](https://www.federalreserve.gov/econres/feds/files/2026010pap.pdf) - on FOMC day Kalshi's Fed-rate median and mode had zero MAE against 0.010 for fed funds futures. The level is efficient, which is why this idea trades only cross-book inconsistency and not the level.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; KXFED and KXFEDDECISION both have maker multiplier 1; effective 2026-07-07. Found.
- https://federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm — opened; range 3-3/4 to 4%, vote 10–2, Cook and Hammack favoured a 25bp hike. Found; the ladder-to-bucket mapping is correct for an upper bound of 4.00%.
- Kalshi KXFEDDECISION-26DEC (public get_event_odds 22:56Z) — H26 5/6, H25 93/94, H0 1/2, C25/C26 1c ask no bid; OI H0 7.88M, H26 6.20M; close 18:59Z; cancelled meeting → maintains. KXFED-26DEC-T4.25 4/5, OI 225.8k, close 18:55Z, ask size 28. All match.
- https://www.federalreserve.gov/econres/feds/files/2026010pap.pdf — opened; FOMC-day MAE 0.000 (Kalshi median/mode) vs 0.010 (futures). Found.
- fee arithmetic: correct for taker legs (0.34 + 0.40 = 0.74c; 3.5c near 0.50). Correction: replacing one of two equal taker legs with a maker leg cuts the hurdle by ~35–40%, not ~25% (e.g. 1.75 + 0.44 = 2.19c vs 3.50c). The idea's figure is conservative.
