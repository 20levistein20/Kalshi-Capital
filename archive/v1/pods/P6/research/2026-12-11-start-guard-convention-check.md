# P6 start-guard convention check (2026-12-11 06:10Z, PM Rafe Doherty)

**Why.** LESSONS 12-11 (P4-04): Kalshi moved the `close` of the weather ladders, and every P4 bot that derived its day from
`close` went dark silently. The rule says to grep every live bot for the old assumption on the same day. LESSONS 12-11 (P8-10)
adds that a multi-leg taker must never fire after the event starts. All four live P6 bots (P6-02/03/04/06) are multi-leg
takers whose only in-play protection is `start_of()`: `est = min(exp - typical_length, close - 48 h)` (the `close` term applies
when `close - exp >= 1 d`), and they trade only while `now < est - 15 min`. That guard reads two schedule fields.

**Which way it fails.** If `close` and `exp` move *earlier*, the guard fails closed (the bot stops early, which is safe). If
*both* move later, `est` lands after tip and the bot **fails open into in-play books**, where the P8-10 post-mortem showed a
paper lock is manufactured by fetch vintage. That direction is the one that matters.

**Measured** (`p6_start_guard_check.py`, run on synced snapshots 12-09 01:36Z, 12-10 09:42Z and 12-11 06:00Z):
- Every game series in P6 scope (NBA/NFL/NHL/NCAAF/NCAAMB/NCAAWB/EPL/UCL/LaLiga/SerieA/Bundesliga, GAME and prop/line
  events): `close - exp` = **45.0 h** at p0/p50/p100 on all three dates. Only non-game series stray: KXNBAFRANCHISECOST,
  one KXNCAAF futures market, some 44 h soccer side markets. No change through 06:00Z today.
- So `close - 48 h = exp - 3 h` for every game, and `est` falls 5 to 27.5 h after 00:00Z of the ticker date. That is a US evening
  slate, or the morning/afternoon for soccer. 0 events fall outside [−12 h, +36 h].
- Rules anchor (connector, 06:10Z): KXNBAGAME-26DEC11SASBOS and KXNCAAMBGAME-26DEC11DENUTSA. `rules_secondary` says the market
  stays open while a postponed game "begins within 48 hours of its originally scheduled start time". So `close − 48 h` is the
  scheduled start **by the rules text**, not by habit: SASBOS 12-12 01:00Z (20:00 ET), DENUTSA 12-11 17:00Z.
- Gate pass-through (not blind): pre-game, in-window game events per snapshot = 346 (12-10 00:01Z), 349 (15:19Z),
  328 (12-11 06:00Z). P6-04's zero-order state is a quiet market, not a dark gate.

**Verdict.** No outage and no fail-open today. The guard rests on a rules-stated 48 h window, which is better footing than the
weather `close` habit. It is still a field the venue can move. **Watch item for every P6 shift:** re-run the script on the
newest snapshot. `close - exp` drifting from 45 h, or any game `est` outside [−12 h, +36 h] of its ticker date, means the
guard may fail open, so retire the affected multi-leg takers that shift. Do not wait for a fix. I did not write a
ticker-date sanity mutant: `start_of` is outside every EVOLVE-BLOCK, three of the four bots idle-retire about Dec 15, and P6-04's
lock P&L cannot count as evidence until `lv_ts` exists (CRO-fill-vintage-audit).
