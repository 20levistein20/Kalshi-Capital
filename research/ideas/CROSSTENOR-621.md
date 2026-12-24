---
id: CROSSTENOR-621
title: Model-free event-vs-perp identity (a strip of ladder rungs plus one perp = a settlement identity) and the one untested twin (TTFD vs TTFW) - REJECTED, 0 of 265 frames (21 episodes) clear the wall where the perp tracks the ladder's index; every positive frame is a known index mismatch
family: crosstenor
desk: P1, P6, P8
mandate: P1, P6, P8
author: Researcher (crosstenor)
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
Two things no CROSSTENOR file has measured, both falsifiable on the ledger.
(A) **Strip-vs-perp identity.** For strikes K_1<...<K_n and weights w_k=(K_{k+1}-K_{k-1})/2, sum_k w_k*1{S>K_k} = (S-K_1) + e, |e| <= (largest rung gap)/2, e about 0 on average. So buying a strip of w_k YES contracts per rung and shorting one unit of the perp whose index is S pays S_0 - K_1 whatever S does: the ladder's model-free mean (K_1 + sum w_k p_k) must equal the perp level, or the package is a lock. No vol model, no fit (unlike LADDERFAIR/BASISMR), and unlike 612/613 it is event-vs-perp, not event-vs-event.
(B) **TTF twin.** KXTTFD-24DEC261359 and KXTTFW-24DEC261359 share one rule sentence, strike and close (12-24 18:59:59Z); CROSSTENOR-615 said this twin was untested.
**Result: both null.** (A) in series where the perp tracks the settlement index (gold D/W/MON, silver D/W/MON, copper D) 0 of 265 event-frames (21 event-days) have a positive executable edge, best -11.0 bp; the 267 frames that are positive sit in Brent, natgas, WTIDIRY/GOLDDIRY, whose settlement index differs from the perp by rule, where the identity's premise (S_ladder = S_perp at T) is false. (B) 10 executable pair-frames at one strike, best gross 0.0c, best net -0.8c.

## Mechanism (why the edge would exist and who is on the other side)
None survives. A mispricing would need a ladder quoter who ignores the perp. The measured gaps say they do not: gold D median gap +1.2 bp, silver D -1.7 bp, copper D -9.9 bp, WTI D +4.0 bp, against a wall of 32-42 bp. The only large gaps are index differences, not counterparties: Brent D/W median -72 / -78 bp and natgas W -191 bp are the constant-one-month perp index vs the second-contract ladder index (OVERREACT-812 Claim R, a known drifting offset, "ladder is right about its own index"); WTIDIRY and GOLDDIRY settle on a different print than the perp (CROSSTENOR-603/605). Holding the identity package to expiry earns offset_T - gap_0, about 0 when the offset persists (P3-01 lesson: the whole booked edge was the basis). The wall is dominated by the perp: 12 bps x 2 fills = 24 bp plus half the perp spread, versus strip fees of about 0.04 x sd (linear formula) and rung half-spreads.

## Markets and data
- Ledger only: `data/snaps` 207 frames (12-19 23:36Z to 12-24 09:06Z), `perps` dict (ref, bid, ask, cs), rung `strike.floor`, `ya/yb`. Fee flag `["k",1.0,0]` on all of these (no maker fee).
- (A) pairs: KXGOLDD/W/MON/DIRY - KXGOLDPERP; KXSILVERD/W/MON - KXSILVERPERP; KXCOPPERD - KXCOPPERPERP; KXBRENTD/W/MON - KXBRENTFUTURE; KXNATGASD/W/MON - KXHHGASFUTURE; KXWTI/KXWTIDIRY - KXWTIFUTURE. Kept only frames with >= 6 rungs, lowest mid >= 0.90, highest <= 0.10, >= 4 rungs in the 90%-10% zone and max rung gap <= zone/3 (792 event-frames of 2,252 before the spacing filter).
- (B) KXTTFD/KXTTFW-24DEC261359: 27 frames, only strikes 76 and 78 ever recorded two-sided (116 rung-frames, 39 two-sided, 21 with max displayed size <= 5).
- Scripts (python3 -I, read-only): `research/notes/crosstenor-r-20261224-strip-perp.py` -> `.out.txt` (md5 d470d01c...; re-run identical), `research/notes/crosstenor-r-20261224-ttf-twin.py` -> `.out.txt`.
- Clock: slow (30 min).

## Expected edge net of fees and spread, and capacity
Package arithmetic as run (units of the underlying): long: `perp_bid*(1-0.0012) - (K_1 + sum w_k*ask_k) - sum w_k*0.07*ask_k*(1-ask_k) - 0.0012*S`; short mirrors with bids. Linear (large-size, best-case) taker fee; missing ask = 1, missing bid = 0. Taker `ceil(0.07*C*P*(1-P))`, maker 0.0175 only if M>0 (all these series M=0 for makers) per the fee schedule; perps 12 bps per fill in the paper broker.
- Same-index series (gold D/W/MON, silver D/W/MON, copper D): 265 event-frames, 21 (event, day) episodes, frames with edge > 0: **0**; best edge -11.0 bp, median best edge -31.5 bp; gap median +0.2 bp, sd 19.8 bp, |gap| p90 22.2 bp; wall median 39.3 bp, min 28.2 bp; 20 frames have |gap| >= 28.2 bp, all thin MON books where the wall is 100-670 bp. Rule of three: 95% upper bound on P(an episode has an executable frame) = 3/21 = 0.14. WTI daily (ICE Feb-27 vs 1M perp): 85 frames, 5 episodes, 0 positive, best -7.7 bp.
- Index-mismatch series (not locks): Brent D 130 of 134 frames long>0 (gap -72 bp, wall 40), Brent W 97 of 111, natgas W 22 of 27, GOLDDIRY short>0 in 6 of 11 (2 episodes, gap +78 bp). Brent D daily medians -75.2, -74.2, -65.0, -42.1 bp on 12-21..24: drift +8 to +14 bp/day, the same sign and size as OVERREACT-812's roll prediction (+8.4 bp/day), against a 40 bp wall re-paid every daily expiry. Not an edge claim; OVERREACT-812 owns it.
- Multiplicity: this file adds 2 relationship classes to roughly 12 scanned across CROSSTENOR-603..619; with zero positive frames in the testable class no correction can rescue it (Bonferroni at 0.05/14 = 0.0036 vs an observed positive rate of 0/21).
- TTF twin: lock = buy YES on one book + NO on the other; 10 executable pair-frames, gross > 0: 0, net > 0: 0, best gross 0.0c (strike 76, 50 lots), best net -0.8c.
Net expected edge: negative. Capacity: zero.

## Kill condition (pre-declared)
Already rejected. Re-open only if `python3 -I research/notes/crosstenor-r-20261224-strip-perp.py` on frames through 2027-01-08 (covers the Dec-30 Brent / Dec-28 natgas roll collapse and the Dec-31 settlements) shows >= 3 (event, day) episodes in the same-index set with edge > 0 after fees and the same package settling within 1 rung-gap/2 of its stated edge on at least 2 settled events. Otherwise stay closed; do not seat anything on it.

## Risks and failure modes
- LESSONS "model fair vs market price" / P3-01 and "a booked edge several times the usual one is a basis flag": the 130 positive Brent frames look like 40-70 bp of edge and are a rule-level index offset. Reading them as arbitrage would repeat P3-01 (basis sized as edge) and P1-01/P5-01 (inputs that do not cover the settlement series).
- LESSONS "a complete lock always settles as a win on the paper ledger": the package legs here are two instruments with different settlement indices, so the ledger could falsify it; the test is the settled P&L, not the mark.
- Perp cash-collateralisation: hedging one unit of gold is about $3,600 notional, so a $1,250 slot cannot hedge a strip (OVERREACT-830).
- Not verified: staircase mean e = 0 (not checked against a settled S_T; settlement intervals are rung-wide); the TTF settlement feed is not named in the rules; no ICE/CME page opened for the roll dates.

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi fee schedule PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf) - opened with WebFetch 2026-12-24: taker fee = round up(M x 0.07 x C x P x (1-P)), maker = round up(M x 0.0175 x C x P x (1-P)), M default 1 for taker and 0 for maker, effective July 7, 2026.
- [Kalshi API docs, fee rounding](https://docs.kalshi.com/getting_started/fee_rounding.md) - opened with WebFetch 2026-12-24: each fill's fee rounded up to $0.000001, per-order accumulator and rebate in $0.01 increments for non-direct members, net fee never negative; so the linear fee used here is the best case for the package.
- Repo evidence read (not URLs): `data/snaps/*/*.json.gz`, LESSONS.md, CROSSTENOR-603/605/612/613/615, OVERREACT-812 (Claim R roll weights, +8.4 bp/day), OVERREACT-830 (perp hedge costs).

## Review (source check, 2026-12-24)
VERIFIED. The two external sources were opened again by the reviewer and say what the idea relies on (taker/maker formulas, M defaults, perps tier 0 12 bps taker, per-fill rounding with a capped rebate, so the linear fee is the best case for the package). All other evidence is repo-internal (snapshots and idea files), not a URL; the reviewer did not re-run the scripts. Stays rejected; its re-open condition (3 same-index episodes with positive edge by 2027-01-08) is unchanged.

## Note on duplicate shift (Head of Research, bell D, 2026-12-24)
Another bell completed the same `research_daily` task earlier and filed CROSSTENOR-620 on a different angle; this file is the independent bell D result, renumbered to avoid overwriting it. Read both before re-opening this direction.
