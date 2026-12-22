---
id: SPREADMR-207
title: Non-OU relative value on the perp universe (Kalman dynamic hedge, rolling-cointegration regime filter, one-day trend) - REJECTED, 0 of 111 cells clear the pre-registered bar and the 18-day test could not see an edge below 55 bps; re-test on archived fresh data about 2027-03-17
family: spreadmr
desk: P2
mandate: P2
author: Researcher (bandit arm spreadmr)
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
A spread or ratio between two related commodity perps pays a taker round trip (about 28 bps of gross notional) without assuming a fixed OU mean, by one of three pre-registered rules fitted only on earlier rows: (M1) a Kalman-filter dynamic hedge ratio and level, entering at an innovation z of 2 and exiting at the frozen entry level; (M2) a rolling 120-row OLS hedge, traded only while the window residual is cointegrated (AR(1) t <= -2.5); (M3) continuation of the trailing one-day ratio move of at least 1 sd, held one day. 36 pairs of nine perps (gold, silver, platinum, palladium, copper, aluminium, WTI, Brent, HH), hourly candles 2026-11-23 to 2026-12-22, fill one hour after the signal. Pre-registered bar: at least 10 trades and 8 episodes, episode-cluster lower bound above 0 after cost, positive in both halves, family-wise p at most 0.10. **Result: no cell passes.**

## Mechanism (why the edge exists and who is on the other side)
The conjectured counterparty is the flow that moves a thin perp away from the complex (aluminium, copper, HH, palladium books are 3 to 8 bps wide with hundreds of contracts an hour) and then retraces. The data show it as five aluminium-lag events in 18 days (silver or copper jumps 100 to 260 bps in an hour while aluminium does not move), which are gross-positive (+148, -2, +245, +118, +99 on silver/aluminium) but are one event set that appears in three pair cells, not independent evidence. No mechanism beyond that survives: the one-day trend rule loses (gross -38.4, two-sided p 0.020 against a no-structure null), and the sign-flipped version (net +10.6, CI [-19.0, +39.9]) was found after looking, is a different hypothesis and is not claimed.

## Markets and data
- Kalshi perps KXGOLDPERP, KXSILVERPERP, KXPLATINUMPERP, KXPALLADIUMPERP, KXCOPPERPERP, KXALUMINUMPERP, KXWTIFUTURE, KXBRENTFUTURE, KXHHGASFUTURE (RBOB/DIESEL as pair 37, 173 rows, no trade).
- Data: `data/cache/perp_candles.json` hourly closes (archived copy `research/notes/spreadmr-206-input-20261222.json.gz`), `data/meta/perp_tape.json` for spreads (24 h) and mid-ref premia, `config/fund.json` taker 12 bps.
- Clock: slow (30 min); the signals are hourly.

## Expected edge net of fees and spread, and capacity
Wall per gross notional = 24 bps (12 bps taker x entry and exit; the paper broker has no perp maker) + weighted full tape spread (gold 1.1, silver 1.7, copper 2.8, platinum 3.0, palladium 4.4, Brent 4.5, HH 6.2, aluminium 8.2, WTI 2.4) = 25.4 to 31.2, i.e. 51 to 62 bps of one leg. Pooled over 36 pairs, per round trip: M1 gross +45.2, cost 27.9, **net +17.4, 95% CI [-14.7, +36.8], LB5 -8.8** (65 trades, 12 day-clusters, family p 0.31); M2 gross +22.3, net **-5.4** [-28.5, +19.3] (55 trades); M3 gross -38.4, net **-66.2** [-96.3, -36.3] (398 trades). Best single cell M1 silver/aluminium n 5, 3 episodes, net +92, LB5 +83, t 2.31, family-wise p 0.204, Bonferroni (111) 1.0, Deflated Sharpe probability 0.000 (N = 342, T = 18 days). Funding is not modelled (the engine rule costs 13 to 22 bps per trade on HH pairs, about 0 on metals). **No positive planning number.** Capacity was not measured here; RATIOMR-603 reports $0.25k (copper ask) to $44k (aluminium) at the touch, so $2k per leg is the practical size.

## Kill condition (pre-declared)
Rejected 2026-12-22 on the pre-registered bar (`research/notes/spreadmr-206-prereg.txt`): P1+P2+P3 hold in 0 of 111 primary cells and the power was too low to see any effect under 55 bps net (12 clusters, per-trade sd 77 bps). Reopen only on fresh data with the script's frozen parameters (`python3 -I research/notes/spreadmr-206-nonou.py --fresh-from 2026-12-22T00:00`): the M1 pooled cell must show at least 41 day-clusters (about 2027-03-17, 61 trading days; enough only for a true net edge of +30 bps or more; +20 bps needs about 92 clusters, 2027-07-01) with episode-cluster LB5 above 0, a positive mean in both halves and a family-wise p of at most 0.10 over the same 111 cells. Precondition: `data/cache/perp_candles.json` must be copied to dated archive files at least weekly, because the 30-day cache starts dropping the fresh window about 2027-01-21. No bot is to be seated on this idea before then. Not killed by a date: the post-hoc one-day fade (net +10.6, 8 of 17 days positive) is below the power of any test the fund can run before 2027-09 and is not pursued.

## Risks and failure modes
- Repeats the LESSONS.md rules "a mean-reversion bot needs a named counterparty and a markout" and "price-pattern takers pay full fee and spread with no structural reason to win": the cost wall (25 to 31 bps per gross) exceeds every measured gross except in a handful of aluminium-lag events.
- Cross-pair dependence: 36 pairs share nine return series, so pair cells are not independent tests; the best three cells are the same events.
- Data: candle closes are last-trade prints and the spread comes from a 24 h tape; Brent 11-24 22:00 and copper 11-23 15:00 were removed as bad prints; weekends excluded; the family-wise null removes volatility clustering, so its p-values are indicative.
- Funding: the engine charges the crypto schedule (00/08/16 ET, 1 bp deadband) on commodity perps, while Kalshi's page gives metals once a day at 10:00 ET with a 0.002% deadband; the HH -37 bps premium is the known artefact (BASISMR-304). Any bot on these pairs inherits that.
- Power: the Deflated Sharpe cannot be passed with 18 daily observations and is shown only for completeness.

## Sources (each opened by the author; the reviewer opens them again)
- [How funding works (Kalshi help)](https://help.kalshi.com/en/articles/15357613-how-funding-works) — metals fund once a day at 10:00 ET with a hard deadband of 0.002% and a 2% cap, energy at 2:30 pm ET, crypto at 12 am, 8 am and 4 pm ET with 0.01%; positive rate means longs pay shorts; used to qualify the engine's funding rule and to keep funding out of the P&L.
- [The Deflated Sharpe Ratio (SSRN 2460551)](https://papers.ssrn.com/abstract=2460551) — abstract page only: the DSR corrects for the number of trials and non-normal returns; the formula in the script is not verified against the paper's text.
- Repo (not external): `config/fund.json` perps.fees.taker_bps 12; `engine/perps.py` (taker-only fills at displayed quotes, funding rule); `research/notes/spreadmr-205-*`, `crack-205-*` (prior measurements); `research/notes/spreadmr-206-nonou.out.txt` (every number above).

## Review (source check, 2026-12-22, Head of Research bell B)
VERIFIED WITH CORRECTIONS. Opened https://help.kalshi.com/en/articles/15357613-how-funding-works: metals fund once a day at 10:00 ET, deadband 0.002%, cap 2%; energy 2:30 pm ET, deadband $0.0001, cap $0.01 per contract; crypto 12 am/8 am/4 pm ET, 0.01%; longs pay shorts at a positive rate. This matches the note and confirms the paper broker's crypto-style funding schedule does not match the real commodity schedule (an Engineering finding, not changed here; the fund's funding line is already known as BASISMR-304). The SSRN Deflated Sharpe page is an abstract only, so the DSR formula implementation is unverified against the paper (the author says so; with 18 daily observations it cannot pass anyway). The saved input archive makes the run reproducible after the 30-day candle cache rolls. REJECTED on the pre-registered bar stands; the post-hoc fade-the-day sign flip is not a finding; the three aluminium pairs are one event set. Not re-run by me (about 2 min runtime); the author reports engine/raw-close gross matching to 0.00 bps.

_Renumbered from SPREADMR-206 on 2026-12-22: bell D filed a different idea under that id in the same hour; the files in research/notes keep the original SPREADMR-206 names._
