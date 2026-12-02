# Committee memo: p4_tail_no_maker (LONGSHOT-001 on KXHIGH, "P4 tail NO maker (day-ahead)")

Gate: SHIP, hash b6a3e82ee6bd3b88 (matches), clock fast. Smoke: 6-8 maker fills per world, +$1.75 to +$13.08. That P&L comes from a planted favourite-longshot bias: the sim makes longshots rich. Replay: 0 fills.

## Bull
The mechanism and counterparty are LONGSHOT-001's, which the review verified:
- Buyers at 10c or less lose over 60%.
- The Climate & Weather FLB slope is 0.031***.
- KXHIGH charges no maker fee.

We fill only when a taker lifts the YES ask. Safeguards:
- Quotes are pulled at LST midnight (:164).
- Prints through our level fade the whole ladder for 20 minutes (:166-171).
- NWS is used only as a veto (:128-134).
- Resting bids count against the caps (:103-119).
- Everything settles the next day.

The live flow exists: KXHIGHNY-26DEC02-T48 trades at 2/3c (24h volume 1,055), B52.5 at 4/5c (1,593), KXHIGHCHI-26DEC02-T53 at 7/8c (852), and B57.5 at 4/5c.

Planning edge: y·m = 6c × 0.25 = 1.5c, minus a 0.5c adverse-selection haircut, ≈ +1c per contract on 94c at risk.

What must be true: overpricing m among *our* fills is at least ~0.16.

How fast the ledger shows it: fills start in week 1. The pre-declared z-test needs ~400 fills over 60 city-days, so 21 days shows only gross failure.

## Bear
- **The veto rarely lets a quote through.** At σ_NWS = 3F (:92) against a ladder σ of ~1.1-1.5F:
  - CHI Dec-2 T53 (≤52, ask 8c) needs Φ((52.5−fc)/3) ≤ 7c, so fc ≥ 56.9F, while the ladder centre is ≈55 (B55.5 at 61/63);
  - B57.5 needs fc ≲ 52.
  
  Quotes appear only on the far side of a 2F+ NWS-vs-market disagreement. That makes them sparse, and concentrated on the most uncertain days.
- **Forecast-max bias.** fc_max takes the maximum of hourly values (:45-58), which reads ~1F under the CLI max. P1 already fixed the same bias (p1_wx_tail_no.py:158). Fix: at :173 use `fc = fc + 1.0` after the None check.
- **No regional cluster cap.** LONGSHOT-001 asks for 2× the subject cap per region; NY and PHL get hit by the same front.
- **Duplicate across pods.** LONGSHOT-001 is P1's idea, and p1_wx_tail_no (P1 committee: SEAT) quotes the same tails, same side, same queue. The paper broker fills each bot against the same prints (engine/broker.py:322-367), so capacity is double-counted and the fund doubles a correlated tail bet.
- **Queue position.** Improving one tick (:136-138) puts us first in line; the fade (:168) acts only after an informed sweep has already filled us.
- **Inert parameter.** `qty` 50 never binds: cap_m is $25 as a Rookie (≈27 contracts).

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — sound maker mechanism with capped losses, after the +1F fix at :173 and only if P1 does not seat p1_wx_tail_no; the fund should run one tail-NO book on these ladders, not two.
