# 2026-12-13 08Z: half-game / first-TD subset screen (P6, Rafe Doherty)

**Question.** One same-game identity family that P6 had not yet measured: a first-half or first-scorer event
implies the full-game event, keyed by one game and one player or team. So P(SUB) <= P(SUP), and
YES SUP + NO SUB pays >= $1 in every state. The lock is open when the SUB yes bid is above the SUP yes ask,
net of the taker fee on both legs.

**Pairs** (`p6_halfgame_subset_screen.py`, read-only, about 3 s over all snaps; sub k >= sup k):
1HTOTAL => TOTAL, 1HTEAMTOTAL => TEAMTOTAL (same team), KXNFL1HTD => KXNFLTD (same player),
KXNFLFIRSTTD => KXNFLTD-1 (same player). No NBA/NCAA/NHL half-game series appeared alongside a full-game twin
in the recorded universe; every pair found is NFL.

**Result, 130 snaps (12-09 01:36Z to 12-13 08:00Z): 0 of 7,755 pairs gross > 0, so 0 net.**

| pair | pairs | one-sided | gross>0 | best gross |
|---|---|---|---|---|
| NFL 1HTD => TD | 421 | 75 | 0 | -2c |
| NFL FIRSTTD => TD-1 | 928 | 0 | 0 | -5c |
| NFL 1HTEAMTOTAL => TEAMTOTAL | 433 | 130 | 0 | -5c |
| NFL 1HTOTAL => TOTAL | 5,973 | 2,330 | 0 | -28c |

**Harness check.** I planted a SUB yes bid 6c above its SUP ask (SF McCaffrey 1H TD 1+ vs anytime TD 1+, 12-13
06:30Z snap). The screen flagged it: gross +6c, net +2.9c.

**Decision.** No idea filed, no bot. This closes the half-game / first-scorer subset family alongside the
other same-game P6 identities: ladder, ML vs spread, basket, disjoint, PROT vs STD and win margin. The closest
pair is 1HTD vs TD at -2c, one tick plus a tick of spread, and 1H rungs often have no yes bid. Rules texts
were not opened, because no pair came close enough to need them.
