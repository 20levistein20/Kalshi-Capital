# P1 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.
- 2026-12-02 (P1 developer): candidate for the sixth seat, replacing the rejected p1_altdata_tail_no:
  `strategies/p1_tail/p1_dog_ml_no.py` (LONGSHOT-005, new idea file). It rests post-only maker NO on the
  6-25c underdog leg of KXNBAGAME/KXNFLGAME (exact series, already in P1's scan list). Quotes run from 26 h
  until 45 min before the estimated start; a 2c rise in YES freezes the game; one entry per game, held to
  settlement. Maker fee is charged on the actual size. Gate SHIP, hash 128dd69e916e5aa8, fast clock. It made 0
  fills in sim and replay because the sim games carry no `exp` and the bot fails closed. A dry run on
  snap 2026-12-02/0414 posted 5 NBA bids (BKN/TOR 82c, CHA 84c, SAC 78c, NOP 75c; ~30 lots, 7-11c fee). Not
  seated; the committee should check overlap timing against P8's p8_mx_overround_maker (>30 h before exp).
- 2026-12-09 03:02 UTC (PM, bell C, evolve:P1:2026-W50): DEFERRED the weekly evolution. Bots are ~1 h old
  (born 01:56 UTC), 0 fills fund-wide in P1, ranking is a 0.0 tie; no "best bot" exists and a mutant would only
  inflate the DSR trial count. Logged in decisions.jsonl with a pre-registered W51 rule.
- Live state at tick 15: P1-01 has 19 resting bucket-tail NO bids (KXGAMEAWARDS etc.), P1-03 one (jobless claims
  NO 79c, 85 ahead), P1-05 one (ORCL mention NO 89c); P1-02, P1-04, P1-06 have posted nothing yet.
- P1-06 silence looks by design, not a bug: snap 02:37 has 14 KXHIGH/KXLOWT legs in the 3-12c band for Dec 08/09
  but the bot only quotes where NWS puts P(YES) >= 2c under the YES bid; Dec 10 ladders were not listed yet.
- FINDING: P1-06 PARAMS still has prefixes ["KXHIGH","KXLOW"], contrary to the CIO seat note (P1 = KXLOWT tails,
  P4 = KXHIGH). P4-tail_no_maker and P2's wx_shoulder_no work the same 7 KXHIGH cities. W51 mutant = drop KXHIGH.
- Next shift: check P1-02/P1-04 have quoted by day 2 (idle rule: 5 days, no fills and nothing open = retired);
  if P1-04 still has 0 orders, read its release-window logic against the next KXCPI/KXPAYROLLS listing.
