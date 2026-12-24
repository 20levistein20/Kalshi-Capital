# Christmas Eve half-session metals ladder: scored (P8 quant, 2026-12-24 19:2xZ, bell D)

The registered test in `p8-xmas-halfday-width-2026-12-24.md` is now scored. Nothing was edited: mu, s_full and s_core are the 10:07Z values hard-coded in `p8-xmas-halfday-score-2026-12-24.py`; the brackets come from connector `get_market` `result` fields read at 19:18:46-19:18:59Z (all six status `determined`, close 18:45Z). Output: `p8-xmas-halfday-score-2026-12-24.out.txt`. Reproduce:
`python3 -I research/notes/p8-xmas-halfday-score-2026-12-24.py --bracket gold=3634,3644 silver=42.50,42.75 copper=5.50,5.52`

## Result
| | settle bracket (highest YES, lowest NO rung; rungs adjacent) | mu (registered) | z_full | z_core |
|---|---|---|---|---|
| gold | 3634 YES / 3644 NO, width 10 | 3653.07 | -0.431 | -0.556 |
| silver | 42.50 YES / 42.75 NO, width 0.25 | 42.559 | +0.121 | +0.137 |
| copper | 5.50 YES / 5.52 NO, width 0.02 | 5.5061 | +0.075 | +0.084 |

Pooled z^2: full 0.069, core 0.112. Registered rule: below 0.67 = ladder too wide. Verdict **TOO WIDE** on both fits.

## How much to trust it (the part that matters)
- **Bracket resolution.** I score the bracket midpoint; the settle is anywhere inside it. Sweeping every metal to the edge of its bracket, pooled z^2 ranges 0.077-0.535 (full fit, always under 0.67: verdict robust) and 0.128-0.815 (core fit: the extreme corner would read "consistent"). So the full-fit verdict is robust; the core-fit verdict is not guaranteed at the extremes.
- **One day, not three.** The three metals share one session, so all three landing near their centres is far likelier than for independent draws, and the textbook chi-square(3) tail (0.5% full, 1.0% core) overstates the evidence. Effective n is about 1 to 2 (the K2 note in LADDERFAIR-108 puts effective independent series per date at 2.1-3.4 on full days).
- **Same direction as the registration, not new.** The 10:07Z note had already found the core ladder width at 0.60-0.87 of realised hourly vol for gold/silver (copper 0.81-1.34): "priced quiet already". Today's terminal move being small is consistent with the ladder being too wide, but a small terminal move also happens at the right width about 1 day in 5-10.
- **Not a candle-path realised sigma.** K2 in LADDERFAIR-108 uses sigma_imp / forward realised sigma on the candle path. This is the terminal-move statistic only; I did not recompute K2's ratio for the half-day (the perp candles for 12-24 11:00-18:45Z are not in the cache until the engine writes them).

## What it decides
Nothing. It is one observation per series for LADDERFAIR-108's K2 series (premium; the half-day's wide ladder is a point in favour of sigma_imp > realised, the direction the idea needs) and it kills nothing. No trade: the half-day ladders closed at 18:45Z, and the 2-leg short-vol bracket needs the idea's own evaluation (60+ dates for a seat). The earlier "sell the wings into the early close" thesis stays dropped (wrong sign on the registration, now not contradicted by the outcome).
