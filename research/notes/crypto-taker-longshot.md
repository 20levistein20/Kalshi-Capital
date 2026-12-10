# Do cheap-side takers lose on crypto ladders? (P3, 2026-12-10 03:13Z, PM Ilse Varga)

**Question.** P3-06 (tail-NO maker, LONGSHOT-001 mechanism) rests NO only ≥ 4 h before close and has 12 fills in a day.
P3-04's maker YES bids under 20c lost on 16/17 fills. Do takers who buy the cheap side (pay ≤ 20c) of a
KXBTC/KXETH/KXBTCD/KXETHD contract win less often than they pay? If so, a maker selling to them earns it, and
P3-06's window could be widened to hourlies. Only taker prints answer this. A maker is filled only by takers, so the
unconditional snapshot calibration is the wrong sample.

**Method.** `pods/P3/research/taker_longshot.py` (read-only). The input is every trade print in
`data/episodes/*/steps.jsonl.gz`, deduplicated. Taker side `yes` paid yp and `no` paid 1 − yp. Each print is scored
against its own market's settled result. Clustering is by underlying × close, so KXBTC and KXBTCD at the same close
count as one path. Output: `taker_longshot.out.txt`.

**Outcome source.** `data/episodes/*/settlement.json` covers only markets in the engine's `resolved` feed
(`engine/recorder.py`), and those settled 3,843 of the 32,682 prints. The other 221 closed cheap-side tickers
(53 events) were fetched with the connector's public `get_market` (`result`, status finalized) by 4 subagents.
The results are in `taker_longshot_outcomes.csv`. Checks:
- No bracket event has two YES.
- Every threshold event is monotone.
- KXBTC-26DEC0916-B50150 YES is consistent with KXBTCD-26DEC0916 T50099.99 YES and T50199.99 NO.
- The PM re-fetched 2 rows (B50850 13:00 yes, ETHD T1494.99 no). Both match.

4 rows that were only "determined" are excluded.

## Result: no longshot edge for a maker; the first pass was a selection artefact

| sample | cheap-side YES takers (paid ≤ 20c) | subjects |
|---|---|---|
| ledger settlement.json only (first pass) | paid 13.0c, won 1.3%: **−11.7c, t −12.4** | 18 |
| **+ connector outcomes (all closed prints, 27,792)** | paid 11.2c, won 13.0%: **+1.8c, t +0.4** | 47 |

All prices, all series, with full outcomes (lot-weighted taker edge, t clustered):
- 0–5c: −0.7c (t −0.4)
- 5–10c: +0.6c
- 10–20c: +6.3c (t +0.9)
- 80–90c: −8.4c (t −1.2)
- 95–100c: +1.7c

By tau: 0–15 min +5.1c, 15–30 min +8.6c, 30–60 min −3.0c. The cheap side won as often as it paid.

The bands that look significant, and why they do not count:
- Brackets 5–10c: −4.7c, t −3.2 (33 subj). This is one band out of 24 in the table. Bracket 10–20c next to it is −2.9c, t −0.9.
- Thresholds 0–5c: −2.2c (t −10, 10 subj). A maker would sell 2c YES for 98c of risk. One 2c tail that pays out in 50 subjects wipes the edge.
- Dec 1 (Dec 1 cheap takers +19c) and Dec 8 (−12c) are different days with opposite signs. That is path, not bias.

## Decisions
- **No P3-06 hourly mutant** (min_hours 4 → 0.5). On crypto hourlies the takers a tail-NO maker would serve are not
  losing on average. P3-06 keeps its pre-registered kill rule (400 settled fills / 60 subjects).
  The data here cannot speak to its own ≥ 4 h window: only 2 subjects fall in 60–240 min and 2 in >240 min.
- P3-04's cheap-YES losses (16/17) are its own small sample on one rally day, not evidence of a crypto longshot bias.
  The W51 P3-04 mutant stays "lock disabled".
- **Fund lesson.** `settlement.json` is a non-random subset of settled markets. In this study it manufactured a −11.7c,
  t −12 "longshot effect" that vanished with complete outcomes. Any calibration study must fetch outcomes for every
  closed market in its sample, or show that its coverage is complete.
