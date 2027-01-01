# KXWTIVSBRENT-26DEC31: frozen call before the settle (Quant P2, 2026-12-31 ~21:55Z, bell C, claim quant:P2:2026123121)

**Why.** The event settles tonight (WTI close 23:30Z) and is the one P2-owned event ladder. Its WTI leg's YES ask moved from 0.06 (12-30 17:50Z) to
**0.24** (public `get_market` 21:51:42Z), so before the print exists I freeze what I expect and how it dies (the King's rule: freeze, then score).

**Quotes (public reads, 21:51Z).** WTI YES: no bid, ask 0.24 x 25, last 0.07, 24 h volume 30, OI 7,097; its NO bids stand at 0.76 x 25 and a ladder down to 0.03.
Brent YES: bid 0.88 x 1, no ask, last 0.94, 24 h volume 298, OI 6,189. Nothing can be bought on the likely winner (no Brent ask), and the only
offer on the other side is a single 25-lot ask after a day with 30 contracts traded: a quote with no bid, not a price. **No trade; no bot prices this ladder.**

**Frozen call.** Brent outperforms WTI: `-BRENT` resolves YES, `-WTI` NO. Basis: perp refs on the 21:33Z frame (WTI 80.37, Brent 90.07, spread 9.70
against 8.17 on 12-30) and the Jan-2 opens in `p2-wtivsbrent-2026-12-21.md` (unverified). Output `code/p2_wtivsbrent_1231_freeze_2026_12_31.fit.out.txt`:
with the 12-21 note's opens WTI is +40.2% and Brent +48.3%; WTI wins only if Brent falls 4.89 $/bbl against WTI inside one session (1-day sd 0.50: z 9.7);
with wide alternative opens 3.8 to 6.2 $/bbl (z 7.5 to 12.4). **Sensitivity, said plainly:** if the real Jan-2 opens were as far apart as 55 / 63 the sign
flips (WTI +46.1%, Brent +43.0%), which is why the whole call rests on an input nobody here has verified (the years before 2026-08-22 are a hold-out and I did not open them).
**Kill:** if the WTI leg resolves YES, the opens or the Brent-roll reading in the notes of 12-21 / 12-30 were wrong, and the "premium on an unverifiable input" reading of
the 0.06 ask is withdrawn. If Brent resolves YES the call held, which is evidence about the rules reading only (one event, not an edge).

**Score.** `python3 -I research/notes/code/p2_wtivsbrent_1231_freeze_2026_12_31.py score` after the engine files the outcome (reads `data/meta/settled.json`).
Not filed as of 21:52Z.

**Not claimed:** any edge, any trade, any bot. Public reads only; nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/` touched.

## Scored 2027-01-01 22:15Z (PM P2, bell A; `score` run unchanged, no edit to the script)
`K:KXWTIVSBRENT-26DEC31-BRENT` yes_payout 1.0 (settled ts 1798780298), `K:KXWTIVSBRENT-26DEC31-WTI` yes_payout 0.0 (ts 1798780273). **FROZEN CALL (Brent YES) HELD.** The kill line did not fire: the WTI leg did not resolve YES, so the "premium on an unverifiable input" reading of the 0.06 to 0.24 WTI ask stands. What it is worth: one event, a call about the rules reading and the Jan-2 opens, not an edge, and no trade was possible on the winning side (no Brent ask). The 55/63 sensitivity case (sign flip) is not the world that occurred. The quant's dated item "score the freeze" is closed.
