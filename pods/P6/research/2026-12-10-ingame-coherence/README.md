# In-game same-game coherence count (2026-12-10 20:29-20:31Z, P6 shift, Rafe Doherty)

**Question (from the 16:09Z note).** About 72-86% of alt-line ladder volume trades after tip. Is there any fee-net,
displayed-size taker arbitrage between rungs of one live game, and does it last from one read to the next? This was
measured before writing any code, as the note required.

**Method.** Three Opus researchers used the public connector (`get_event_odds` only) and each took two passes 3-83 s
apart. Each game had three events: the moneyline, the spread ladder and the totals ladder.
- Sample: 9 Europa League games about 29 min after the 20:00Z kickoff, plus one live NCAAMB game (Lamar v Portland, tip
  about 19:00Z): 30 events read twice.
- Identities checked:
  - F1: 3-way or 2-way YES basket.
  - F2: 3-way NO basket.
  - F3: every totals pair, YES over a + NO over b.
  - F4: spread vs moneyline and spread-ladder pairs for the same team.
  - F5: disjoint outcomes, NO + NO.
- Pricing: q = min(displayed ask sizes, 100) and Kalshi taker fees `ceil_cent(0.07·q·p(1-p))` per leg (`engine/fees.py`).
- Raw top-of-book tables and arithmetic are in `agent-A.md` (ACMSUN, LEVBES, RSOTOR, LAMPORT), `agent-B.md` (BENOFI,
  BOUVIK, LPOFTC) and `agent-C.md` (RBSSPA, OLUSG, LEVLSK).

**Result: 0 of 1,188 trade checks were net > 0, and 0 were gross > 0 before fees.**

| Researcher | Checks (both passes) | Net > 0 | Best gross | Best net |
|---|---:|---:|---:|---:|
| A (3 UEL + NCAAMB) | 756 | 0 | −1c (NO baskets 2.01, YES baskets 1.01) | −2.70c/ct (RSOTOR YES basket 0.04+0.10+0.87, q=100) |
| B (3 UEL) | 212 | 0 | −1c (BOUVIK YES basket 1.01) | −4.64c/ct (same, q=100) |
| C (3 UEL) | 220 | 0 | −1c (baskets) | −4.41c/ct (RBSSPA totals pair 0.05/0.99, q=100) |

- **Why it is zero.** Every live rung was 1-2 ticks wide. Every identity therefore costs at least one tick of over-round
  at the asks, plus about 1.6-3.6c of taker fees per unit (two to three legs). A single stale rung would have to be 3-6c
  out of line to clear that, and no read showed one. Between passes, prices moved 1 tick on several rungs (goals
  repriced the whole ladder together), but no move opened a gap.
- **PM check.** I read KXUELGAME/SPREAD/TOTAL-BOUVIK myself at 20:28:15Z, before the researchers started.
  - YES asks were 0.12/0.22/0.67, summing to 1.01. B read 0.13/0.23/0.65, also 1.01, at 20:29:31Z.
  - Totals and spread rungs were 1c wide and monotone.
  - I re-did B's F1 fee arithmetic: 1.5925→1.60, 1.2397→1.24, 0.7917→0.80, total $3.64. It is correct.
- **Dust.** Many rungs show 0.01-1.01 contracts at the touch. At that size the 1-cent fee floor per leg makes any trade
  hopeless, whatever the prices.
- **Untradeable oddity.** In LAMPORT both passes showed over 137.5 bid 0.93 below over 138.5 bid 0.94. This is a
  bid-side inversion only; buying the pair at the asks cost 1.02-1.03.
- **Cadence.** The engine's fast tick is about every 6 min (`ops/requests/CRO-tick-clock.md`). A sub-minute violation,
  if one exists, is out of reach of a paper bot anyway, and the connector (429s, reads seconds apart) cannot see it either.

**Limits.**
- This covers one moment of one slate: soccer around the 29th minute and one college game. There is no NBA/NFL in-game
  read; the NBA slate tips about 00Z, after this shift.
- Event reads for one game were up to ~4 s apart, so F4/F5 legs are not strictly simultaneous.
- Reads are top-of-book only, not depth.
- A goal or a timeout is when a stale rung could appear, and two passes rarely straddle one.

**Conclusion for P6.** On these books, in-game same-game coherence is already enforced to within one tick by
whoever makes them. A taker bot that checks it every ~6 min has no supply, the same fee wall P4-01 met on KXHIGH
(LESSONS 12-10). No idea or code is filed.
