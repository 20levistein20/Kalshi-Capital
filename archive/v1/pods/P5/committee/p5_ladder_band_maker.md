# Committee memo: p5_ladder_band_maker (NEWLIST-001 on P5 ladders, "Macro ladder band maker")

Gate: SHIP, hash 03cd574203bae65c, clock fast. Smoke: 4 maker fills in one world, -$6.52; 0 fills elsewhere. Replay: 0 fills, and no episode is a macro market. Live check, 2026-12-01 23:21-23:24Z: KXFED-26DEC, KXCPI-26NOV, KXAAAGASM-26DEC31 and KXAAAGASMINM-26DEC31.

## Bull

- **A structural spread capture.** A thin rung between two tight siblings is fair-valued by probit interpolation (p5_ladder_band_maker.py:175-176). The bot stands aside when the rung's own quotes disagree (:177) and stays inside the siblings' no-arbitrage band (:180-185).
- **It quotes 1.5c each side only where that improves the rung** (:186-193). The maker fee is included in the edge test.
- **It leaves tails to the tail sellers.** Fair must lie between 10c and 90c (:48-49, :177).
- **It cancels on risk events:** a 2c sibling move (:84), a print through its level with a 1h cool-down (:81-83, :198-207), and 6 hours before close (:160).
- **Resting orders are counted in its caps** (:97-100). This is the only P5 maker that does so.
- **`fair` is P(YES)** on both sides (:120, :132).
- **Series are matched exactly** (:69).
- **A live case exists.** KXAAAGASM-26DEC31-3.50 is at 48/52 between 3.40 (67/69) and 3.60 (30/31). Fair is 0.492, so the bot would rest a NO bid of 0.49 (a YES ask of 0.51) for a net of 1.4c after the maker fee.
- **What would have to be true:** strike-specific takers lift that width at least 20 times in 30 days, with a markout of 1c or better.
- **How fast the ledger shows it:** within weeks, if it can stay alive.

## Bear

- **Must-fix bug: a rung goes dark after a fill.** Once a rung's orders fill, `quotes[mid]` survives. Line 85 tests expiry only over existing orders, so the mid is skipped forever (:105) until the fair moves 2c. Inventory is never offered back, which defeats the unwind logic (:113-116, :126-128).
  - **Fix:** at :85, `expiring = not orders.get(mid) or any(...)`.
- **Nothing is eligible today.**
  - KXFED's mid rungs are tight or one-sided.
  - KXCPI's rungs are all 1c wide.
  - The gas monthly ladders close Dec 31, outside `max_days` 14 (:42), until Dec 17.
  - With no orders and no fills, the bot is retired idle about Dec 6.
  - Raising `max_days` to 31 would keep the 3.50 quote alive, but its inventory would then settle in 30 days, outside the 14-day hold.
- **Adverse selection:** gas takers move right after the daily AAA print. The siblings re-price on the same print, so takers can hit the bot's stale level first. The `swept` check acts only after the fact.
- **The fair is fragile.** Probit interpolation across a 20c strike gap can be off by about 1c, which is comparable to the 1.5c edge.
- **Overlap:**
  - R:FOMC room is shared with fed_identity, and R:CPI room with cpi_combo and infl_tail_premium.
  - P8's newlist_maker runs the same idea on KXFED/KXCPI/KXAAAGASM, though only on new rungs.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after the one-line fix at :85; the PM must also choose between max_days 14 (likely idle retirement about Dec 6) and a longer window that breaks the 14-day hold.
