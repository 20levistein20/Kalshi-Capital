---
id: LADDERFAIR-103
title: Month-end WTI and Brent ladders (KXWTIDIRY, KXBRENTMON) - sell the over-priced right wing against a fat-tailed perp-implied fair
family: ladderfair
desk: P1
mandate: P1
author: "quant P1 (Wendell Achebe-Ross desk), shift 2026-12-20 22:xx UTC"
status: gated
claimed_by: null
created: 2026-12-20
---

## Hypothesis
The two month-end crude terminal ladders (KXWTIDIRY: ICE WTI settle on the last trading day 14:30 ET; KXBRENTMON: Pyth
Brent 1-minute close on the last day 17:00 ET) are the desk's most liquid books (open interest 7k-17k per WTI rung) and
neither seated P1 bot touches them (P1-01 trades KXWTI/KXWTIW "greater" rungs, P1-02 trades KXBRENTD/KXBRENTW). Their
right wing may be priced above what a fat-tailed fair on the perp's level and realised vol supports.

**CORRECTION (same shift, after the measurement note `research/notes/crude-vol-term-structure-2026-12-20.md`):** the
first version of this idea quoted wing implied vols of 55% at K=85, 45-83% above, and 1-day KXWTI vols of 16-23%. Those were
computed off the perps' STALE weekend ref (both perps were closed in all 45 ledger frames, every perp field constant, spot
frozen at the Friday close), so they are not evidence. Anchored on the same-frame centre of the daily ladder the 1-day KXWTI
implied vol is 25-27% (about equal to 7d realised 24.9%, below 14d 31.0%), the month-end WTI wing is 31-42% and the Brent
wing 36-40%, i.e. only about 0-11 vol points above 14d realised; only K>=100 is far above (64-83% IV, NO ask 0.99, not
tradeable). The inverted term structure is NOT established. Measured: 2 of 348 (frame, rung) observations (stale anchor)
or 11 of 348 (ladder-centre anchor) clear +2c net on the NO side, all on one rung (WTI K=85, top-of-book depth 5-25
contracts); Brent none. Realised vol (hourly candles): WTI 35.6/31.0/24.9% (full/14d/7d), Brent 62.8/31.1/25.2% (the
Brent full window is one round-trip -10.8%/+10.2% pair; 34.1% with both trimmed). Also open: the Brent perp ref (89.19)
sits 1.3% above where the Brent ladders centre (about 88.0); cause unverified. The idea is therefore UNPROVEN until the
perps are open.

## Mechanism (why the edge exists and who is on the other side)
Counterparty: retail buyers of cheap "will oil spike" lottery tickets (the documented longshot bias on Kalshi: takers lose
about 31.5% on average, Burgi/Deng/Whelan) and headline buyers after a geopolitical week. They pay 4-8c for YES on strikes
that a diffusion with realised vol prices at 0-3c. Market makers on these books quote a floor of 1c bid / 4-5c ask on the far
rungs, so the over-pricing is largest exactly where nobody will lift the offer. The perp is an independent venue: fair is
built from its level and its realised vol, not from Kalshi's mid.
The honest risk is that the right wing is not irrational: oil has jump risk (supply shock, sanctions), so the fair MUST be a
fat-tailed mixture, not a Gaussian at realised vol; the bot only sells the part of the wing that is priced above even the
fat-tailed fair, and sizes by worst-case loss across the whole ladder.

## Markets and data
- Series: KXWTIDIRY (strike type greater, ICE settle) and KXBRENTMON (greater, Pyth close); perps KXWTIFUTURE and
  KXBRENTFUTURE (`ref / cs` = level; hourly candles for 30-day realised vol via `ctx.perp_hist(..., res='hourly')`).
- Level only from an OPEN perp with a sane spread and |mid - ref| / ref small; at the weekend close the ref is stale (the
  Brent perp mid sat 1.3% from its ref and the Brent ladders centre about $1.2 below it), so the bot does nothing then.
- Settlement roll: DIRY settles on the post-roll front month; the model carries a roll-basis uncertainty term in its vol.
- Clock: slow (30 min); month-end ladders reprice slowly and fast ticks would only add fee churn.

## Model
Level S from the perp ref; sigma = max(floor, w * realised hourly-candle vol (14-30d, jump-trimmed) + (1 - w) * long-run 32%).
Fair P(S_T > K) is a three-component mixture: 70% sigma, 20% 1.5 sigma, 10% 2.2 sigma, plus a symmetric sigma term for the roll
basis. Trade the NO side of rungs at or above +0.6 sigma_T above spot only when the NO ask cost (price + taker fee) is below
the NO fair by margin, or post a NO bid inside a wide spread. Exit when the NO bid reaches fair - buffer, or when spot has
moved within 0.35 sigma_T of the strike (cut the loser, do not average down). Hedge: buy the perp against short-call delta
when it exceeds a band (closed on weekends, never hold a hedge-less book through the weekend gap above the stress limit).
Size: worst-case loss per rung and per ladder inside ctx.limits; at most 25 percent of the subject room per ladder.

## Expected edge net of fees and spread, and capacity
Illustrative only, stale-ref snapshot of 2026-12-20 (WTI; weekend, perp closed, so NOT evidence): K = 85, YES bid/ask 0.26/0.33, so NO ask 0.74. Fat-tailed fair P(YES) about
0.21-0.23 (Gaussian at 32% gives 0.19), so NO fair 0.77-0.79. Gross edge 3-5c; taker fee 0.07 x 0.74 x 0.26 = 1.35c; net
1.7-3.7c on 0.74 at risk, about 2-5% per 11-day cycle before hedging costs. At K = 90: YES 0.06/0.11, NO ask 0.94, fat fair
P(YES) about 0.04, edge about 1c less fee 0.4c. Far wings (K >= 100) are 1c of edge on 0.96-0.99 at risk: not worth the
fund's risk room, so the bot skips rungs with price > 0.93 on the NO side. Capacity: oi 8k-17k per WTI rung, 300-600 contracts
of 24h volume; at $50 per rung and $150 per ladder the book is small against 0.5%-of-capital limits ($500).

## Kill condition (pre-declared)
Retire if the month-end settles more than 1.5 sigma_T (fat-fair) above the strike on any held rung with more than 25
percent of the ladder risk on it AND the realised edge at settlement over the first three monthly cycles is below +1c per
contract, or if net P&L after fees is negative after 3 settled month-end cycles. The idle rule applies: it must hold a
position or a resting quote inside 5 days.

## Risks and failure modes
- A real supply shock makes the sold wing pay 100c: fat-tailed fair and the 0.5%-of-capital cap are the defence. Lesson
  "A booked edge several times the bot's usual one is a stale input": cap any edge above 8c as a bug and pull the quote.
- Stale reference at weekend/daily break (P1-01 had to carry a basis filter): the bot requires an open perp.
- Roll basis: DIRY settles on the post-roll front month while the perp index may still be on the expiring contract; carry
  explicit roll uncertainty and skip rungs inside 3 days of the roll if the level cannot be verified.
- "Edge" that exists only in 1-2c levels does not survive fees: min net edge 1.5c on cost under 0.93.
- No settled evidence exists yet (the first month-end settles 2026-12-31), so the first three weeks are measurement, not proof.

## Sources (each opened by the author; the reviewer opens them again)
- Ledger snapshot data/snaps/2026-12-20/2158.json.gz (ladder quotes, perp ref, open interest) and data/cache/perp_candles.json
  (473 hourly WTI candles, 446 usable Brent returns): implied vs realised vol table above.
- LESSONS.md "Model fair vs market price" and "Fees and spreads": cited rules for the fat-tail cap and the edge cap.
