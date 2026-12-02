# Committee memo: p7_slot_devig (EVENTS-002 rules parsing + EVENTS-003 gate, "K-slot designation de-vig")

Gate: SHIP, hash c53123909383e9a5, clock slow. Smoke: **−$12.55, −$44.84, −$11.57** (9/23/23 maker fills, 0 settled) on synthetic worlds; +3.3c "edge at fill" is measured against its own de-vigged fair, so it is circular. Replay: 0 fills in all 4 episodes.

## Bull

The rule it encodes is real: a slot-limited field cannot pay more than K YES legs. Fans who buy name recognition leg by leg are a plausible counterparty.

The code is clean:
- **Matching.** It filters to the exact series (:105), so prefix matches do no harm.
- **Fair value.** It passes `fy` = P(YES) on NO buys (:192, :210).
- **Hygiene.** It requires 72h to `exp` and progress ≤ 0.6 (:157-160), stays inside the 0.10-0.85 band, and never adds 8c or more against itself (:179).
- **Holding.** It holds only what settles within 14 days and works longer positions out at fair (:134-148).
- **Sizing.** Quarter Kelly, capped per market and per subject.
- **Fees.** The maker fee is 0 on these series.
- **Coverage.** The engine now scans every KXOSCAR* series through `series_prefixes_by_pod`.
- **The power method** removes more from longshots, which is the right direction.

What has to be true: on contested legs, YES mids carry real excess beyond K, and it does not just come from bid-ask width.

How fast the ledger shows it: Oscar nominations settle Jan 21 and Globe nominations Dec 9. The 40-settled-legs kill test cannot run before late January.

## Bear

**The mechanism is mostly a spread artefact.** Live KXOSCARNOMDIR-27 at 23:21Z, 27 legs:

| Sum | Value |
|---|---|
| YES bids | 5.05 |
| Bot's `est` (mid, or ask/2 when there is no bid) | 5.37 |
| YES asks | 5.69 |

The 0.37 "overround" is roughly the summed half-spreads of illiquid longshots, about (5.69 − 5.05)/2 = 0.32.

The power fit (k = 1.089) then pushes contested legs 2.5-3c lower: McDonagh 0.495 → 0.465, Wilde 0.505 → 0.475, Hamaguchi 0.345 → 0.314.
- **Taker side:** the best taker edge is +0.6c against a 2.5c threshold, so it never takes.
- **Maker side:** the "3c edge" quote at :198 lands on the existing NO bid, for example McDonagh NO 0.50. That is 0.5c from the mid, filled by YES buyers after precursor news (DGA, Globes).

**The slot bound is wrong in places:**
- Co-directors Phil Lord and Christopher Miller are separate legs, so one nomination pays two YES.
- KXGGNOM = 6 at :42, but Cinematic & Box Office has 8 nominees (awards-season.md:29-30), which creates a false overround and NO buys on a fair field.

**Weak evidence:** BDW find no favourite-longshot bias in entertainment, and LESSONS saw no live structural arbs in awards buckets.

**Overlap:** it shares the awards-season beat's subjects (one event is one subject, pod cap $1,500) and P8's KXGAMEAWARDS and KXWORDOFTHEYEAR.

Fix (not small):
- Test the overround on the sum of YES bids (:73-79).
- Add per-event K overrides and co-director merging.
- Re-gate.

Committee view: DO NOT SEAT — the measured overround is bid-ask width rather than YES overpricing and K is mis-set for co-directors and the 8-nominee Globe category; rebuild the test on YES bids with per-event K, re-gate, and reconsider at $2,500 as a measurement bot.
