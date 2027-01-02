---
id: DEEPFAV-620
title: Gold and silver daily deep-favourite NO (HO-FUND-003 cell on KXGOLDD+KXSILVERD), a tail-bet probe
family: NEW:deepfav
desk: P6
mandate: P6
author: Quant P6
status: gated
claimed_by: null
created: 2027-01-02
---

## Hypothesis
In the last 2 h before the 5 PM ET print, the far 'above' rungs of the gold and silver dailies (YES mid 2-10c, spread <= 5c) still carry a longshot premium: buying NO at 90c+ and holding to the print nets more than the fee. HO-FUND-003 (nine dailies pooled) read CONFIRMED out of sample: +2.03c a close day, t 7.72, 146 close days, 10 losing.

## Mechanism
Retail takers buy cheap wings as lottery tickets; the NO side sells that premium as a short-tail seller. Honest limit: it is a tail bet (win ~2.4c, lose ~97.6c) and gold+silver alone are not proven.

## Markets and data
KXGOLDD, KXSILVERD rungs only, quotes and outcomes only. Clock: slow, one decision an event.

## Expected edge, capacity
Stake 97.6c incl. fee, break-even 2.4% lost. Evidence on these series: in sample 0 of 121 lost (1.3% 90% bound), hold-out 2 of 129 (1.6%, bound 3.7%); pool 16 of 1,074 (1.5%, used as the fair). Size card (research/size/HO-FUND-003-P6.md): PROBE ONLY, plan rate 2.8% gives -0.38c a contract. Cap $15 an event (1.2% of a $1,250 Rookie; one loss = ~20 average wins); recorded displayed size median 539, so capacity is the cap, not the book.

## Measured (file strategies/p6_metals/p6_gold_silver_deepfav_no.py; gate SHIP; no parameter variants tried)
- `--mode fine --series KXGOLDD,KXSILVERD`: 7 fills, 4 close days, 4 won 0 lost, +7.46; 106 contracts of 4,316 displayed; one tick later -0.34c a contract, net 7.82. "positive on only 4 independent close days: not evidence yet (20+ wanted)".
- `--mode history --hist-depth 250` (the default 20 assumed contracts is under the file's 40-contract depth gate and gives 0 fills; 250 is near the recorded p10 of 238): 58 bets, 42 close days, 0 lost, +43.37, mean 0.75 an event. "quotes-only evidence ... supports a capped Rookie seat on recorded books; not proof of an edge". Zero losses means the t of 14 says nothing about the tail: the hold-out's 1.6% loss rate is the number to weigh.

## Kill condition
Board: LOSING FORWARD / REJECTED FORWARD. Own: 2 of the first 10 settled events lose; net per contract not above 0 after 30; fills under 5 contracts on average after 10.

## Blind review (2027-01-02, one subagent, re-checked)
Fixed before registering: size_mult was applied twice (fund/sizing.py L108 applies it; removed), fee rounded on a 100-lot (edge re-checked on the real order's fee). Left: constant fair ignores distance to spot; P8-08's resting lots are inside the displayed size (fill_frac 0.3 leaves room); the kill rule 2-of-10 has almost no power.

## Sources
- research/holdout/results/HO-FUND-003.md (the look, CONFIRMED), research/size/HO-FUND-003-P6.md (size card), research/backtests/p6_gold_silver_deepfav_no.json (runs), pods/P6/NOTES.md (PM's READY FOR QUANT P6 line).
