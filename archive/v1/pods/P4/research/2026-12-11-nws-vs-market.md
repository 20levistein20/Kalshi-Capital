# Does the NWS forecast know anything the KXHIGH ladder doesn't? (PM P4, 2026-12-11 12:55Z)

**Answer on Dec 9 and Dec 10 (14 city-days): no. The ladder mid beats the NWS-normal model at every lead and every
sigma. Where they disagree, the outcome sides with the market (slope ≤ 0). Treat this as falsifying the pre-registered
W51 sigma_f 1.5 mutant of P4-08. It also weakens every P4 thesis of the form "NWS vs ladder".**

Script: `pods/P4/research/nws_vs_market_cal.py <scratch dir> [bias_f]`. It uses the same bare clone of `data` and the same
`commits.txt` as `tailno_replay_m1.py`. It covers every 30-min snap frame before the LST day starts, on two-sided buckets only.
fc is P4-08's own `fc_max` (the max of the NWS hourly values in the LST day), read from the `cache/ext.json` of the latest
data commit at or before the frame. Winners come from `settled_day.py`. Dec 9 is Kalshi's `result`. Dec 10 is the
market-decided bucket (Kalshi `result` was still empty at 12:50Z Dec 11).

## 1. Brier per bucket-frame (lower is better)

| lead to LST midnight | frames | ladder mid | N(fc, 1.5F) | N(fc, 2F) | N(fc, 3F) | slope |
|---|---|---|---|---|---|---|
| 12-24 h | 196 | **0.131** | 0.202 | 0.198 | 0.191 | -0.08 |
| 0-12 h | 958 | **0.126** | 0.205 | 0.194 | 0.187 | -0.13 |
| all | 1,154 | **0.127** | 0.204 | 0.194 | 0.187 | -0.12 |
| all, fc + 1.5F (in-sample bias) | 1,154 | **0.127** | 0.199 | 0.185 | 0.174 | -0.14 |
| all, fc + 2.5F (in-sample bias) | 1,154 | **0.127** | 0.201 | 0.184 | 0.169 | -0.07 |

How to read the slope: it is the OLS fit, through 0, of (outcome − mid) on (N3 − mid). A positive slope would mean the
model's disagreement with the market predicts the outcome. Here it is negative or zero at every bias. With no bias
correction at sigma 3, the mid wins 11 of 14 city-days. The model wins only AUS Dec 9, CHI Dec 10 and NY Dec 10.
**Sharper is worse.** sigma 1.5 has the worst Brier of the three in every lead bucket. That is the opposite of what the
W51 mutant assumed.

## 2. Why: the NWS hourly max runs cold, and the market already knows it

Last pre-day fc_max against the winning bucket:
- B winners (n 12): fc − centre has a mean of **−1.42F** and an rms of **2.22F**, and the fc is colder in 10 of 12.
- Both tail winners were warmer still: DEN Dec 10 had fc 53 and settled > 55; LAX Dec 10 had fc 75 and settled > 80.

Market-implied mean (Σ mid·centre / Σ mid, tails centred 1F past the strike) against the winner centre, n 14:
- Last pre-day frame: mean **+0.27F**, rms **1.50F**, 8 warmer / 6 colder.
- Last frame before 08 LST: +0.19F, rms 1.50F.

So the ladder is unbiased. Its error is about 1.5F, which matches the ~1.1-1.5F sigma WEATHER-004 read off the ladders.
The mechanism behind the cold bias is physical and durable: the max of hourly gridpoint values reads under the station's
continuous daily max. P4-08 already adds +1F for this (bias_f), and that is not enough.

## 3. P4-08's longshot leg (the thesis its NWS veto guards)

Every distinct pre-day leg whose YES ask sat in 3-12c (n 23, avg ask 6.3c) resolved YES 2 times (LAX T80 and
CHI B46.5 on Dec 10), against 1.45 expected at the ask. That sample cannot see a longshot bias, and the sign is not in
its favour.

## Decisions (`decisions.jsonl`)
- **Cancel** the pre-registered W51 rule "P4-08 duty < 10% → seat a sigma_f 1.5 mutant". The evidence says a sharper
  NWS normal loses to the market by more. If P4-08 is still idle on Dec 14, the idle rule retires it. No mutant.
- Treat **no P4 idea that prices from the NWS forecast against the ladder** (D-1 or pre-dawn) as edge until it beats the
  ladder mid's Brier out of sample. This holds whatever the bias correction. Ideas that use *observations* (dead
  brackets after the max is locked in: P4-03/P4-05/P4-09) and maker spread capture are not touched by this result.
- Lower the priority of `ops/requests/P4-kxhight-feeds.md`. An NWS feed for more cities buys nothing if the NWS model has
  no edge. Those cities matter only for observation-based or maker bots.

## Limits
14 city-days, two of them, and 1,154 frames that are heavily autocorrelated within each city-day. The effective sample
is about 14. Dec 10 winners are market-decided, not yet Kalshi `result`. Re-run after each day settles
(add it to `settled_day.WINS`). The conclusion flips only if the slope turns positive and the model's Brier beats the
mid's out of sample.
