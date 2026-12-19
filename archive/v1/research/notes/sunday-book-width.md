# Does the crypto hourly book price the weekend? (P3, 2026-12-13 21Z, PM Ilse Varga)

**Question.** Crypto realised vol drops at weekends. If Kalshi's BTC/ETH hourly threshold book kept its weekday
width on a Sunday, the far rungs (the side P3-06's mechanism sells) would be overpriced and realised z would
have sd well below 1; if the book over-tightens, the tails are cheap. Sunday 12-13 is the first weekend day the
engine recorded (06:00Z onward; nothing from 12-11 16:41Z to 12-13 06:00Z).

**Script:** `pods/P3/research/sunday_width.py` (PM wrote and ran; `sunday_width.out.txt`). Probit fit of each
KXBTCD/KXETHD ladder at the latest snapshot 20–45 min before close (the same fit as `tail_calibration.py`); book
vol = sigma/sqrt(tau). **Outcomes: every Sunday close 07Z–20Z (26DEC1302–1315, BTC and ETH) was fetched with the
connector's public `get_market`** (91 calls by 2 subagents, all `finalized`, every event monotone; the PM
re-fetched KXBTCD-26DEC1303-T48599.99 yes and KXETHD-26DEC1309-T1479.99 yes, both match), so coverage is complete
(`sunday_outcomes.csv`, adjacent yes/no rung pair per close). Weekday reference: 12-08..12-11 closes from
`settled.json`. The $100/$5 grid is ~0.75 sigma wide on Sunday, so z is taken at the interval midpoint and the
grid variance w²/12 is subtracted from mean z².

## Result: the book halves its width on Sunday, and the halved width is right

| 20–45 min before close | closes (hours) | book vol median | mean z² net of grid (hour-clustered SE) | \|z\|>1 |
|---|---|---|---|---|
| weekday 12-08..12-11 | 14 (10) | BTC 65%, ETH 65% | 0.85 (0.27) | 4 / 4.4 Gaussian |
| **Sunday 12-13** | 14 (13) | **BTC 38%**, ETH 48% | **0.91 (0.24)** | 4 / 4.4 Gaussian |

- The Sunday book is ~0.6× the weekday width, and realised z is calibrated (no |z| > 2 in either set).
  A weekend maker selling far rungs, or a taker buying them, has nothing to stand on at 30 min.
- Cross-check from the settlement chain: 13 Sunday hourly returns give realised 48% (BTC) / 50% (ETH) annualised
  vs book 37%: ratio 0.78 / 0.74. The SE of a 13-return vol is ~20%, so this is inside 1.2 SE. If anything the book
  is slightly narrow, the opposite of the hypothesis.
- ETH: only 1 Sunday ETH close fits (4–5 rung ladders, ≥ 3 two-sided rungs in 3–97c rarely); the ETH row is the
  settlement chain only.
- 45–90 min: 2 Sunday fits (the :00 snapshots usually catch the next hour's ladder before it is quoted). Nothing.

## What it means for P3-06
P3-06's model sigma is max(DVOL, realised, 20%). DVOL is 30-day implied and does not drop on weekends (BTC 66%,
ETH 72% at 20:45Z), so on a Sunday P3-06's model is ~1.7× wider than the book. That only makes its veto stricter
(a wider model puts fewer buckets ≥ 1 sd away and raises fair), which fits `p306-fill-tau.md` (weekend orders
rest far out and rarely fill). Fail-safe direction: no change.

## Decision (decisions.jsonl, P3)
No weekend idea, no Bazaar entry. Pre-registered re-run after the 12-19/20 weekend (all weekend closes fetched,
target ≥ 40 weekend closes): write a CRYPTOVOL idea only if weekend mean z² (net of grid) is < 0.6 or > 1.6
with the hour-clustered 2-SE band excluding 1.0. Otherwise the weekend-width lane is closed for good.
