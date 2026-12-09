---
id: SPORTS-002
title: Same-game coherence across moneyline, spread ladder and the moneyline pair, keyed by game code
family: sports
mandate: P6
author: senior researcher (P5/P6 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
Kalshi lists each game as separate events that share a game code (e.g. 26DEC01TORHOU):
KXNBAGAME (moneyline, 2 mutually exclusive outcomes), KXNBASPREAD ("A wins by over k.5", one
ladder per team) and KXNBATOTAL ("over t.5"). For sports without ties, several identities must
hold across these events:
1. P(A by > k.5) <= P(A wins) for every k >= 1, and the ladder is non-increasing in k.
2. P(A by > k.5) + P(B by > j.5) <= 1 for all k, j (disjoint events), and
   P(A wins) + P(B by > j.5) <= 1.
3. YES(A) + YES(B) = 1 on the moneyline (NBA/NHL/MLB). For sports with ties, = 1 - P(tie).
4. Totals ladder non-increasing in t.

When quotes break one of these by more than the fees on the legs, a basket with a locked
payoff of at least $1 can be bought for less.

## Mechanism (why the edge exists and who is on the other side)
Moneyline is where the flow goes: KXNBAGAME-26DEC01TORHOU had about 87k contracts of volume on
HOU and resting asks of 300k+. Spread rungs are thin: TOR9 lifetime volume 5.69, TOR11 0, and 2-3c
spreads. When the moneyline reprices on lineup news, alt-line quotes lag, or the reverse. The
counterparty is the stale quote on the slower event. This is arithmetic only, with no view on who wins.

Snapshot 2026-12-01 22:39Z, TOR @ HOU: ML TOR 32/33, HOU 67/68. The bid sum 0.99 and ask sum
1.01 are coherent. TOR by >1.5 (KXNBASPREAD-26DEC01TORHOU-TOR2) 30/32 against ML TOR bid 32, so
identity 1 sits exactly at the boundary with no profit. HOU by >7.5 (HOU8) 45/46, and HOU8 bid 45 + TOR
ML bid 32 = 77 <= 100. TOR ladder TOR2 30/32, TOR3 27/28, TOR5 22/24, TOR7 17/20, TOR9 13/16,
TOR11 11/12, TOR13 6/9: monotone.

## Markets and data
- Kalshi series (NBA): KXNBAGAME-<YYMONDD><AWAY><HOME>-<TEAM>, KXNBASPREAD-<code>-<TEAM><k>
  (strike "wins by over k-0.5"), KXNBATOTAL-<code>-<t> ("over t-0.5"). The subject key is the
  game code. Other sports follow the same pattern (KXNFLGAME etc.). The tie rule must be read
  from the rules text before identity 3 is used.
- Data: top-of-book and top-5 depth for all markets sharing the game code; rules text (tie
  handling, postponement: if a game does not start within 48h, "all markets resolve to a fair
  price"); fee field.
- Timing caveat: `close` for all of these was 2026-12-04T01:30Z, about 2 days after the game,
  while expected expiration was 2026-12-02T04:30Z. Do not use `close` for in-game or pre-game
  timing.
- Clock: fast (2 min), pre-game only. In-game books move faster than a 2-minute tick and are out
  of scope.

## Expected edge net of fees and spread, and capacity
Fees: KXNBAGAME, KXNBASPREAD and KXNBATOTAL are not on the maker-fee list, so taker pays 0.07 and
maker 0. Several other sports' game series (KXNFLGAME, KXNCAAFGAME, KXMLBGAME, KXWNBAGAME,
KXUCLGAME, KXATPMATCH, KXWTAMATCH) are on the maker-fee list, so read the per-series fee field.

Identity 1 trade: buy YES ML A at ask a and buy NO spread A k at 1 - b, where b is the spread YES
bid. Payoff: A wins by > k gives 1 + 0 = 1. A wins by less gives 1 + 1 = 2. A loses gives 0 + 1 = 1.
Locked >= $1, gross edge b - a.

Fee hurdle: the ML near 0.32 and NO near 0.70, C=100, cost ceil(0.07*100*0.32*0.68) = ceil(1.5232) =
$1.53 plus ceil(0.07*100*0.70*0.30) = ceil(1.47) = $1.47, which is 3.0c/contract. So b - a must be >= 4c
on whole ticks. At the snapshot, b - a = 30 - 33 = -3c, so no trade.

Identity 2 trade (disjoint): buy NO on both. Cost (1 - bA) + (1 - bB), payoff >= 1, edge = bA + bB - 1.
Two legs near 0.5 need >= 4c.

Identity 3 (no-tie sports): if askA + askB <= 1 - fees, buy both. At 0.33 + 0.68, fees are about
1.55 + 1.53, so about 3.1c, so the asks must sum to <= 0.96. The observed sum was 1.01.

Capacity: the basket pays >= $1 with near certainty, so the risk is postponement (fair-price
settlement). Per market worst case <= $50 means about 50-70 contracts per leg, and per game
subject $150 means about 150 contracts. Expect a few qualifying violations per week across all
sports at most, each a few dollars. Frequency is unmeasured (none seen in the snapshot). Worth
running because it is near-riskless and scales with the number of games listed.

## Kill condition (pre-declared)
- Kill immediately if a settled basket (excluding fair-price postponement settlements) pays less
  than $1/contract.
- Kill if fewer than 15 executed baskets by 2027-01-31 across all sports, or if net P&L after 30
  baskets is below +0.75c/contract.
- Kill identity 3 for any sport whose rules show a tie, draw or void outcome not listed in the
  same mutually exclusive event.

## Risks and failure modes
- Ties: NFL regular-season games can tie, and soccer has a draw. Identity 3 changes to
  "= 1 - P(tie)", which breaks the lock for buy-both-YES. Use identity 3 only on sports whose rules
  rule out ties, or where the draw is a listed outcome in the same mutually exclusive event.
- Push-free strikes: Kalshi strikes are half-points ("over 8.5"), so there are no pushes. If a
  whole-number strike appears, recompute the identity.
- Postponement and fair-price settlement (game not started within 48h): the lock can break. Count
  the basket's full cost as worst case in sizing.
- Lesson "monotone arb -4.3%": the subject key is the game code plus team. Never pair a TOR rung
  with a HOU rung under identity 1. Only identity 2 pairs teams, and it does so deliberately.
- No handicapping. If the code needs a win probability, it is outside the P6 mandate.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi public API via MCP get_event_odds KXNBAGAME-26DEC01TORHOU, KXNBASPREAD-26DEC01TORHOU and KXNBATOTAL-26DEC01TORHOU, 2026-12-01 22:39Z - quotes and volumes above; ML event mutually_exclusive=true (MECNET), spread and total events mutually_exclusive=false; rules "wins by more than 8.5 points", postponement 48h, then fair price.
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?) - maker-fee list includes KXNFLGAME, KXMLBGAME, KXWNBAGAME, KXNCAAFGAME, KXUCLGAME, KXATPMATCH and KXWTAMATCH; not KXNBAGAME, KXNBASPREAD or KXNBATOTAL.
- [Bürgi, Deng, Whelan, UCD WP25/19 (PDF)](https://www.ucd.ie/economics/t4media/WP2025_19.pdf) - no sports-specific Kalshi results (sample ends Apr 2025). There is no published sports return evidence to lean on, so only locked-payoff trades are proposed.

## Review (source check, 2026-12-01)
- verdict: VERIFIED
- Kalshi KXNBASPREAD-26DEC01TORHOU-TOR9 (public get_market) — "wins by over 8.5"; 0.14/0.16 (snapshot 0.13/0.16); volume 5.69; close 12-04 01:30Z vs expected expiration 12-02 04:30Z; 48h postponement → fair price. Match. ML and totals not re-pulled.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; KXNFLGAME, KXMLBGAME, KXWNBAGAME, KXNCAAFGAME, KXUCLGAME, KXATPMATCH, KXWTAMATCH listed; KXNBAGAME/SPREAD/TOTAL not. Found.
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. No sports category in Table 8 (sample to Apr 2025). Found.
- fee arithmetic: correct (1.53 + 1.47 = 3.0c; 1.55 + 1.53 ≈ 3.1c → asks ≤ 0.96).
