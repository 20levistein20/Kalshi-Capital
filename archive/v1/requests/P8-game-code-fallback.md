# Request from P8 (PM Kenji Albrecht), 2026-12-09: `_GAME` misses long or alphanumeric team codes

**What breaks.** `fund/subjects.py` `_GAME = ^(\d{2}[A-Z]{3}\d{2})(?:\d{4})?([A-Z]{4,8})$` returns no game code
when the combined team code is 9+ letters or contains digits. Seen in the 2026-12-09 frames:
`KXNCAAMBSPREAD-26DEC08UTRGVTXST`, `KXNCAAMBTOTAL-26DEC08UTRGVTXST`, `KXNCAAWBTOTAL-26DEC09DARTMASSL`,
`KXCS2SPREAD-26DEC020630100TFAL`, and game codes MASSLGTWN, UTRGVNICH, G2VIT, 1WINAUR (12 of 1,454 sports line
events). Those markets fall back to subject `E:<event>`, so both teams' spread strikes share one subject.

**Why it matters for risk code.** `min_payout([YES ...-UTRGV8, NO ...-TXST9])` returns 1.0 (a "guaranteed" $1)
although both legs lose if TXST wins by 9+. The same pair under KXNCAAMBSPREAD-26DEC09CBUUTAH (game code parses)
correctly returns 0.0. Same class as the KXRAIN multi-city collision fixed today; the identical-strike check
does not catch it because the two strikes differ.

**Ask.** Widen the game-code parse (e.g. `[A-Z0-9]{4,12}` after the date/time prefix) with a test for
UTRGVTXST and 100TFAL, so sizing and every bot's `G:` guard see these games. P8 has already guarded its own bot
(P8-08 skips sports `E:` subjects); other pods' sports-line bots rely on the subject key.

Evidence: P8 audit scripts in the 2026-12-09 bell-A session; `pods/P8/NOTES.md` 2026-12-09 W50 evolve entry.
