---
id: EVENTS-006
title: "Golden Globes win-count ladders (KXGGCOUNT) vs the per-category winner markets (KXGGWINNER): the count DLP sits 5-15c above the Poisson-binomial of the film's own winner legs on 3 of 3 liquid strikes. Buy NO on the count strike when its NO ask is below 1 - (independent implied value) minus fees and a margin"
family: events
mandate: P7
author: PM P7 (Noor Haddad), shift 2026-12-11 15Z, from a P7 researcher subagent's computation re-run by the PM
status: claimed
claimed_by: P7
created: 2026-12-11
---

## Verdict first
A fair-based taker, not a market maker. This is model-dependent coherence, not an arbitrage, so it gets a gate and a
committee like any taker. On 2026-12-11 ~15:10Z every eligible KXGGCOUNT strike was priced above what the winner
markets imply:

| Strike | DLP (YES bid/ask) | DLP mid | KXGGWINNER-implied (independent) | Comonotone (w=1) | All legs at YES ask |
|---|---|---|---|---|---|
| KXGGCOUNT-10JAN27AAS-1 (All of a Sudden ≥1) | 0.36/0.46 | 0.410 | 0.360 | 0.197 | 0.450 |
| KXGGCOUNT-10JAN27ODY-3 (The Odyssey ≥3) | 0.58/0.68 | 0.630 | 0.485 | 0.389 | 0.576 |
| KXGGCOUNT-10JAN27WHN-2 (Wild Horse Nine ≥2) | 0.55/0.65 | 0.600 | 0.483 | 0.357 | 0.563 |

The PM re-ran the Poisson-binomial independently from the normalised legs (0.4848 / 0.4826 / 0.3595: matches).
Pre-fee NO edge at the NO ask: ODY-3 buy NO @0.42 vs fair ≥0.515 (~9.5c); WHN-2 NO @0.45 vs ≥0.517 (~6.7c);
AAS-1 none (NO @0.64 vs 0.64).

## Mechanism
- GGCOUNT rules (get_market, verbatim): "If <film> has had at least N wins in nominated categories at the 84th Golden
  Globe Awards, then the market resolves to Yes." / "When the nominee is a project, an individual award for work on
  that project counts as a win for the project." So the count is the number of the film's categories it wins (acting,
  director, screenplay, score and song included).
- Each category has its own liquid KXGGWINNER event. The count ladder is quoted by one 200-lot DLP and barely trades,
  so it re-centres only when lifted (see the m1 committee memo: 200-lot informed lifts re-centred it 7-8c).
- **Why independence is the conservative fair for a NO buyer:** a film's wins on the night are positively correlated
  (picture goes with director, screenplay, acting). For these strikes any positive dependence (mixture weight w, or a
  one-factor Gaussian copula ρ) lowers P(count ≥ N); no w in [0,1] or ρ in [0,0.95] reaches any DLP mid. Only negative
  dependence (wins crowding each other out) could, which is implausible here.

## Risks (the bear case, honestly)
1. **Not an arbitrage.** The sharp upper bound over every dependence structure is AAS 0.416, ODY 0.832, WHN 0.717. A
   negative-dependence world, or winner legs that are themselves mispriced low, lose this trade.
2. **Person-to-film mapping.** KXGGWINNER person legs (director, acting) do not name the film. The researcher mapped
   them from the NPR/KUOW full nominee list. Code must take that mapping from the market's rules text or a declared,
   pre-announcement nominee table (public on Dec 7, no outcome information); a wrong mapping breaks the fair.
3. **Thin, one-quoter book.** 200 a side; 24 h volume 8-200. Capacity is a few hundred dollars per strike, and each lift
   re-centres the DLP, so expect one fill per strike per re-centre.
4. **Subject correlation.** ODY-3 shares a subject with the Odyssey winner legs (DRA27-ODY, BOX27-THE): the sizing caps
   must treat them as one subject.
5. **Conflict to reconcile:** the m1 committee memo's bull point 3 cites an earlier P7-05 check (decisions.jsonl line 15)
   that found GGCOUNT consistent with KXGGWINNER. Today's numbers contradict it for these three strikes; read its
   method and timestamp before the committee.

## Pre-declared test
- Fair = independent Poisson-binomial over the film's legs, each category's mids normalised to sum ≤ 1, Tie mass not
  credited. Buy NO only if NO ask ≤ (1 − fair) − taker fee − 3c, size inside the locked per-market and per-subject caps.
- Kill if: the implied-vs-DLP gap is < 3c on every strike at two checks ≥ 6 h apart before seating; or, once seated,
  net P&L < 0 after the Jan 10 ceremony settles all strikes. One ceremony is n=1 per film: this is a capacity-small,
  one-shot bet, not evidence of a durable edge on its own; the Grammys (KXGRAMMYCOUNT vs Grammy winner legs, Feb 7)
  are the out-of-sample repeat.

## Sources (the reviewer can open)
- Full computation, every leg ticker with bid/ask/mid, rule quotes, code and output:
  `pods/P7/research/2026-12-11-ggcount-implied/` (report.md, ggcount_model.py, ggcount_bounds.py, *_out.txt).
- Nominee list used for the mapping: https://www.kuow.org/npr-news/2026-12-07/2027-golden-globe-nominations-the-full-list
  and https://au.variety.com/2026/film/news/golden-globes-nominations-2027-the-odyssey-beef-43338/
- Kalshi public reads: get_market / get_market_orderbook on the three KXGGCOUNT strikes, get_event_odds on the 13
  KXGGWINNER category events. PM re-checked ODY-3's book at ~15:14Z: YES 0.58 ×200 / NO 0.32 ×200, unchanged.
