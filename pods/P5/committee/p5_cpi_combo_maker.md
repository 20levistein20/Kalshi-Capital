# Committee memo: p5_cpi_combo_maker (MACRO-002, "CPI combo Frechet maker")

Gate: SHIP, hash 7c3462975d2841b0, clock fast. Smoke and replay: 0 fills ("never traded"), and no replay episode is a CPI market. Live check, 2026-12-01 23:22Z: KXCPICOMBO-26NOV has 16 cells closing 13:25Z Dec 10, which is inside 14 days. KXCPI T0.1 is at 1/2c, so headline ≤0.1 is about 98.5%. KXCPICORE T0.1/T0.2/T0.3 are at 86/87, 46/47 and 9/10.

## Bull

- **The mechanism is model-free.** Fréchet bounds hold for any joint distribution, and the bot quotes only 3c outside them (p5_cpi_combo_maker.py:169-177, :226, :241). It never needs a view on headline-core correlation.
- **Today it would rest three YES bids:**
  - 0101B at 9c against a band of [12.0, 13.5].
  - 0102E at 35c against [38.5, 40.0], with the combo book at 29/38.
  - 0104A at 5c against [8.0, 9.5].
  - Each bid sits 3-3.5c below the lower bound, before fees. KXCPICOMBO charges no maker fee (fee schedule, per the idea's Review).
- **The parsing is strict.**
  - Cell codes are checked against a consistent grid (:118-138).
  - Anchors must be two-sided, at most 4c wide and monotone (:140-156).
  - Series are matched exactly, so KXCPICOMBO does not leak in through a prefix (:74-79).
  - `fair` is P(YES) on both sides (:236, :252).
- **Quotes are pulled before the print.** Everything is cancelled 60 minutes before the close (:89), so the bot never faces the 08:30 ET release itself.
- **Prints through a level fade the cell for an hour** (:99-101, :186-201).
- **What would have to be true:** retail combo takers sell YES through the ladder-implied price at least 15 times across the December and January releases, which is the kill rule.
- **How fast the ledger shows it:** fills and markouts settle on Dec 10.

## Bear

- **Almost no flow.** Every combo cell shows OI = lifetime volume = 1,000 (a single seeding) and 0 contracts in 24h. A YES bid 3c below a 1c-wide marginal fills only when someone sells through it, and that seller is either uninformed and very rare, or informed about core.
- **Only one headline row is quotable.** KXCPI T0.2 and above have no bid, so `ladder()` drops them (:147). Headline rows 0.2-0.4 return `None` (:162-167). No ask is ever posted today, because hi + 3c is above every combo ask (:244).
- **The idle rule:** quotes are pulled an hour before the Dec 10 close. With no fills since launch (age at least 5 days, nothing open), the first daily check after that retires the bot. The January combo enters the 14-day window (:44) only around Dec 30.
- **Shared room:** the pod-level R:CPI-26NOV subject ($1,500) is shared with infl_tail_premium and ladder_band_maker. P8's mx_overround_maker also quotes KXCPICOMBO.
- **The replay is uninformative** for a maker on thin books, as LESSONS warns.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — sound, bug-free and nearly riskless, but it will probably not reach 15 fills and is likely to be retired idle soon after Dec 10, so treat it as a cheap test of the mechanism.
