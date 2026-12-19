# Committee memo: p5_infl_tail_premium (MACRO-003, "Inflation upper-tail premium")

Gate: SHIP, hash 24ccb051535a0a92, clock slow. Smoke: 1-2 maker fills per world, -$0.26 to +$1.15, none settled, edge at fill of 1.8-2.8c (synthetic only). Replay: 0 fills, and no episode is a CPI market. Live check, 2026-12-01 23:22Z: every Nov 2026 ladder closes 13:25-13:29Z Dec 10.

## Bull

- **The premium is plausible.** Upper inflation tails at 3-15c carry two supporting findings:
  - a borderline risk-premium finding (Diercks/Katz/Wright, bootstrap p of 0.03-0.04);
  - BDW's longshot loss.
- **It is maker-only.**
- **The KA-014 guards are all present:**
  - the gate is a veto (p5_infl_tail_premium.py:102);
  - a subject freezes on a 3c adverse move or a failed gate and is never added to (:89-92, :153-163);
  - the bid is never raised above the average already paid (:107-109);
  - the subject is capped (:80).
- **`fair` is P(YES)** (:110).
- **The series list is exact.** It covers the four CPI ladders (:38), which are one subject, R:CPI.
- **What would have to be true:** 3-15c upper tails settle at about 25% below their price.
- **How fast the ledger shows it:** about 120 contracts across 4 or more subjects, which means months of releases.

## Bear

- **It trades nothing today.** I recomputed the centre on the live ladders:
  - headline MoM centre -0.10. T0.0 at 5/6 misses the 0.15pp gate by 0.004pp, and T0.1 is under 3c.
  - core MoM centre 0.24. T0.3 at 9/10 misses (0.11 < 0.15).
  - core YoY centre 2.91. T3.0 at 4/5 misses (0.14 < 0.20).
- **The idle rule therefore retires it on about Dec 6.** The Dec-CPI ladders enter `max_days` 14 (:44) only around Dec 30.
- **Cutting the window to 14 days removes the horizon the evidence is about.** Diercks found the bias at about 28 days, and TimeSeek says markets are sharpest near resolution.
- **It is adversely selected by construction.** "1c above mid" floors to 1c behind the touch whenever the spread is 1c (:105). For example, a strike at 5/6 gets a NO bid of 93c against the best NO bid of 94c. It fills only when YES trades through the ask, that is, on an up-move. The freeze then stops it after the loss.
- **The self-caps leak (bug).** `cost_m`/`cost_s` count positions only (:74-77). A kept resting order (:114-116) is not counted when the next tick sizes another strike (:117-119). Resting NO bids can therefore grow past the bot's $75 cap, up to the pod's shared $1,500 R:CPI room, which starves cpi_combo and ladder_band_maker.
- **Reduced allocation is impossible.** At $5,000 the Rookie market cap is $12.50, so the quantity is 13, which is below `min_qty` 25 (:50). Every order would be blocked.
- **It overlaps P1's p1_macro_tail_no** on KXCPI/KXCPIYOY.

**Fixes:**
1. Count resting buys in `cost_m`/`cost_s` after :77, as ladder_band_maker does at :97-100, and subtract cancelled orders before re-posting.
2. At :105 join the touch: `px = round(1.0 - m.ya, 2)`.

Committee view: SEAT — at the standard $10,000 (any reduced allocation blocks every order through `min_qty`) and only after the two fixes (:74-77 count resting orders; :105 join the touch), expecting it to be retired idle about Dec 6, because no live strike passes its gate.
