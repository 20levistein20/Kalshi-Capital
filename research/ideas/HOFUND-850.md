---
id: HOFUND-850
title: Metals overnight longshot premium, NO on 2-10c rungs of copper, silver and gold 9 h before the close: the one FUND look worth asking (draft HO-FUND-006)
family: hofund
desk: P6, P7, P8
mandate: P6, P7, P8
author: researcher subagent for the Head of Research (bandit arm hofund), 2027-01-02
status: rejected
claimed_by: null
created: 2027-01-02
---

## Hypothesis
Of the five candidates named for a FUND look, none of those five is worth one (two are already answered by looks that were
made, one is a dead regime, one is untradable, one cannot be read). The look worth spending is a sixth cell the lead
table's own rows pointed at: on the three metals dailies (KXCOPPERD, KXSILVERD, KXGOLDD) pooled by close day, a rung whose YES
mid is 2-10c at the last hourly quote about 9 h before the close is overpriced. Buying NO there (about 96.8c), held to
settlement, returned **+2.40c a contract, t 7.76, 7 losing of 67 close days, worst day -8.6c, halves +2.20c / +2.58c**
(`research/notes/hofund850-f-metals-no-2-10-9h.md`, `cell.py --tried 860`). `holdout.py power` on the draft reads **CAN PASS**
(about 75 hold-out close days with a bet; t about 8.2 at the in-sample mean, 100 in 100; at half the mean t about 4.1, 86 in 100).
The full draft registration is `research/notes/hofund850-draft-registration-HO-FUND-006.json` (NOT filed in
`research/holdout/prereg/`, not committed, no look spent; the Head of Research decides).

## Mechanism (why the edge exists and who is on the other side)
Measured (`research/notes/code/hofund850_f_detail.out.txt`, in sample, 1,023 rungs): the NO buyer sells to the YES bid, which
averages 3.16c (ask 5.53c, mid 4.35c), on rungs that settled YES 10 times in 1,023 (0.98%). The YES bidder pays 3.16c for a
one-in-a-hundred event; the break-even YES rate after the 0.21c fee is about 3.0% of rungs, three times what happened, and the
95% upper bound of 10 in 1,023 is 1.65% of rungs (binomial, clustering ignored: 8 of 67 days had a hit), still under it. The 10 hits fell on 8 distinct days (silver 09-22: three rungs of one jump),
so the losses are real and clustered, not absent.
What makes it a claim and not a scan artefact: (1) **metals only**: the same cell on KXWTI, KXBRENTD and KXAAAGASD is -2.34c,
-0.24c, -0.93c (their wings are hit 3 to 7% of the time: event-driven jumps), the other six dailies on the 9-15 h cells are -0.2c to -2.1c;
(2) **one-sided**: the mirror (YES 90-98c) is -1.58c (t -1.04) at 9 h and -4.01c (t -1.96) at 15 h, so it is a wing
premium, not a ladder too wide or narrow; (3) **a plateau, not a spike**: pooled NO 2-10c is +2.40c at 9 h, +2.28c at 11 h, +1.96c
at 12 h, +2.49c at 15 h, +0.94c at 6 h, +1.06c at 18 h, +0.08c at 24 h (`research/notes/code/hofund850_b_metals.out.txt`), each metal
positive alone at 9 h and 15 h with both halves positive; (4) the recorded books agree on 8 days (22 events, +3.95c a day, 0 losing days,
displayed size median 525).
Who is on the other side and why they keep paying: **not measured.** The bid the taker hits is a resting quote of median 525 contracts, so
the counterparty is a standing bidder on the wings of metals ladders while the futures trade a thin overnight session (9 h before a 21:00-22:00Z
close is 12-13Z); the working hypothesis is a liquidity provider or a longshot bidder who prices a wing at a floor of 2-4c whatever
the underlying vol. That floor is the width premium of the wings: it vanishes when the rung is near the close (6 h and under) or far
(18 h and over), where the quote is either re-priced or wide. I could not test who the bidder is (no per-order identity on the ledger);
`markout.py --series KXGOLDD,KXSILVERD,KXCOPPERD --split ttc` is the tool that would say whether the bid is hit by informed flow.

## Markets and data
- Series: KXCOPPERD (P7), KXSILVERD (P6, P8), KXGOLDD (P6, P8); rungs with YES mid 2-10c, spread at most 5c, the newest frame 8.5-9.5 h before the close.
- Data: Kalshi hourly candle history for quotes and results (`engine.panel`, in sample 2026-08-22 to 2026-12-19), the engine's recorded books
  for displayed size (since 12-19). No external feed is needed: the edge is a quote against a settlement, not a model of gold.
- Clock: slow (30 min) is enough: the window is an hour wide and the quote sits for hours.

## Expected edge net of fees and spread, and capacity
Arithmetic (`research/notes/code/hofund850_f_detail.out.txt`, `hofund850_rank.out.txt`): NO price 96.84c; fee `ceil(0.07*C*P*(1-P))` on 100
lots = $0.21 = 0.21c a contract (on 1 lot the cent rounding makes it 1.0c, on 10 lots 0.20c, on 50 lots 0.18c: trade 10+ lots, the
fee floor is not the problem). Win = 3.16c - 0.21c = +2.95c; loss = -97.05c; at 0.98% hits the expectation is
0.9902 x 2.95 - 0.0098 x 97.05 = +1.97c against the measured +2.40c (the difference is rung-to-rung price variation and nesting).
Capacity: the paper engine fills half of a displayed 525 = 262 contracts a rung (cheaper than the $500 per-market
worst-case cap of FUND.md section 5, $500 / 0.968 = 516), 5.2 nested rungs an event, about 2.9 events a close day: 262 x 5.2 x 2.40c = $33 an event,
about $96 a close day at the full in-sample mean, about half at half of it (`hofund850_rank.py`: an index to rank the candidates, not a forecast).
The worst case is the tail: a metals jump takes several rungs of one metal at once (silver 09-22 took three): size by the event's
sum of rungs (about $1,300 an event at that size, under the $1,500 per-subject cap), not by one rung.

## Kill condition (pre-declared)
- Vault: the draft's own kill (NOT CONFIRMED or REJECTED closes the plateau; 11, 12 and 15 h are not registered afterwards).
- If CONFIRMED and a gated file goes on the forward board: kill if, after 20 recorded close days with a bet, the mean is under +1.0c a
  contract (under half the in-sample mean) or any single close day loses more than 30c a contract (a tail the in-sample 67 days never showed), or the median
  displayed size at the quote falls under 100 contracts on those days.
- Structural: kill if on books recorded after 2027-01-02 fewer than 12 of 20 close days offer a rung at YES mid 2-10c with spread at most 5c
  at the 9 h frame on the three ladders (the KXDIESELD lesson: its 2 h cell existed on 40 of 75 days, then on 0 of 35, `research/notes/p8-dieseld-shoulder-vanished-2027-01-01.md`).

## Risks and failure modes
- **It is a short-volatility position** (LESSONS.md P1-01: "a quiet day favours wing sellers without validating" the vol). The
  in-sample months (Aug-Dec 2026) may be a calm metals regime; the hold-out months (Mar-Aug 2026) are the test of exactly that, and the worst day in sample (-8.6c) says nothing
  about a gap of several rungs. CONFIRMED would be evidence on 75 more days, not a licence to size by the mean.
- **Selection**: I chose 9 h among 8 horizons x 7 pools (56 readings, plus the other candidates' cells) after the lead table's 798; tried 860. The plateau
  (9, 11, 12, 15 h) is the defence; the 12 h point, the lead table's own grid point, reads only CAN PASS ONLY AT THE FULL MEAN (66 / 10 in 100) and 15 h reads better than 9 h (t 10.03);
  choosing 9 h over 15 h is a judgement, not a rule, and is declared in the draft.
- Hourly candle closes assume the ask/bid is takeable and show no size; the recorded 8 days show size but are days, not months.
- A cheaper option exists: `holdout.py power` for gold and silver alone (P6's own look, 1 of 4 used) reads CAN PASS (100 / 62 in 100), copper alone (P7)
  CAN PASS ONLY AT THE FULL MEAN (95 / 25). The pooled FUND look has the best power (86 at half) and pays for one question across two desks; if the Head of Research
  prefers to keep the FUND look, P6's gold+silver look is the second-best use.
- Overlap with confirmed looks: none in the cell (close-day nets correlate -0.03 with HO-FUND-003's in sample), but the claim is the same family (wings of a daily
  ladder are overpriced) on a different horizon and series; a CONFIRMED here would make three FUND results of one family, which the CIO should treat as one bet when sizing.

## Candidates considered (all in sample, `cell.py --tried 798`, `holdout.py` power path; reproduce with `research/notes/code/hofund850_*.py`)
| # | candidate | t | close days | losing days | power (full mean / half) | why rejected or chosen |
|---|---|---|---|---|---|---|
| F | **KXCOPPERD+KXSILVERD+KXGOLDD NO 2-10c, 9 h** | 7.76 | 67 | 7 | CAN PASS (100 / 86) | **chosen**: different band/horizon/series from the confirmed looks, r -0.03 with HO-FUND-003, recorded books +3.95c on 8 days at size 525 |
| a | KXDIESELD NO 10-25c, 2 h | 4.08 | 40 | 1 | CANNOT PASS (about 6 hold-out days with a bet; 7 / 1 in 100) | neighbour of the confirmed HO-FUND-005: its 1 h cell (27 days, +9.16c) is in that pool and the two cells' day nets correlate 0.99 on the 20 shared days; the cell stopped existing on 11-27 (0 of the last 35 close days, 0 recorded) |
| b | KXCOPPERD NO 2-10c, 12 h | 3.93 | 45 | 2 | CAN PASS ONLY AT THE FULL MEAN (87 / 17) | real but one ladder of a metals plateau (silver +2.28c, gold only +1.25c at 12 h); recorded displayed size median 1 contract (p10 0): nothing to trade; folded into F |
| c | KXPALLADIUMH NO 0-10c, 0-2 h | 10.6 (calibration) | 4 recorded (0 in history, 0 in hold-out) | 0 | NOT READABLE (no in-sample history, no hold-out days) | 34 hourly events in the calibration (25 events on 4 close days in `cell.py`), no event lost: the loss that costs 98c against a 2.07c win needs only 2.07% of events to wipe out the mean, and 0 in 34 events cannot rule out 8.8% (rule of three); the t is the spread of wins. Fee floor: 1.0c a contract on one lot, 0.14c at 7+ lots, so the fee is not what kills it; size is (displayed 15, engine fills 7: about $0.14 a rung); the recorded 60-10 min cells are -0.4c to -2.5c a day. Cannot be registered: no history rung |
| d | DAILY (9 ladders) NO 2-10c, 1 h | 3.95 | 114 | 6 | CAN PASS ONLY AT THE FULL MEAN (92 / 20) | **the same effect as HO-FUND-003** (NO 0-10c, 0-2 h, nine dailies, CONFIRMED +2.03c, t 7.72 on 146 hold-out days): all 114 of its close days are 003's days, day nets correlate 0.98, and the 1 h cell is the 003 cell at 1 h; a look is wasted. Without KXAAAGASD: +1.72c, t 2.75 |
| d2 | ALL (36 ladders) NO 2-10c, 1 h | 4.01 | 114 | 8 | CAN PASS ONLY AT THE FULL MEAN (96 / 26) | same as d: the weeklies and monthlies added to the nine dailies are -0.75c, t -0.37 on 51 days, so the group row is the dailies' effect; without KXAAAGASD the lead table reads +1.54c t 2.84 |
| e | KXAAAGASD YES 90-98c, 3 h | 3.65 | 64 | 1 | CAN PASS ONLY AT THE FULL MEAN (80 / 14) | reserve, not now: one ladder (the other eight dailies are -2.76c to +2.26c, pooled without KXAAAGASD +0.90c t 1.29), isolated horizon (1 h +0.88c, 2 h +1.91c, 3 h +3.01c, 6 h +1.26c), 50 of its 64 days are rungs at 94-98c that never lost (+2.76c) and the one loss is the 90-94c band; t 3.65 is under the scan's own bar 3.84. Break-even YES rate about 2.8%, 0 in 50 cannot rule out 6%. Best size of all (displayed 2,040), value index $17 a day x P 0.47 = $8 against F's $89 |

Ranking by P(pass) x value (`research/notes/code/hofund850_rank.out.txt`; P = mean of the power tool's full-mean and half-mean chances, value = $ a day at the risk cap or half the displayed size): F 89, e 8, a 2.4 (regime dead, so 0), b 0.03, d and d2 0 (answered already, a look changes nothing), c unreadable.
Same effect as HO-FUND-005 (a wasted look): a (its 1 h twin is inside 005). Same effect as HO-FUND-003: d and d2.

## Sources (each opened by the author; the reviewer opens them again)
Repo files and scripts only; no external page was opened or cited.
- `research/leads/latest.md` (generated 2027-01-02 00:50Z): the rows of a, b, d, e and the DAILY / WEEKLY grids.
- `research/calibration/latest.json` (KXPALLADIUMH 0-2h 0-10c row) and `scripts/cell.py` (`research/notes/hofund850-{a..f}-*.md`, generated 2027-01-02).
- `research/holdout/results/HO-FUND-003.md`, `HO-FUND-005.md` and `holdout.py status`: what the two CONFIRMED looks registered and found (read as committed results; I opened no vault data).
- `research/notes/p8-dieseld-shoulder-vanished-2027-01-01.md` (the diesel 2 h cell switched off on 11-27), `research/notes/p4-aaa-shoulder-mechanism-2026-12-26.md` (the AAA ladder closes before its print: forecast sd 0.27c at 3 h), `LESSONS.md` P1-01 (sold wings are short vol).
- Scripts and outputs (mine): `research/notes/code/hofund850_analysis.py`, `_e_detail.py`, `_b_metals.py`, `_f_detail.py`, `_f_power.py`, `_rank.py` with their `.out.txt`; `scripts/holdout.py`'s `do_power` (the `power` path: in-sample plus a count of hold-out close days, no hold-out quote or outcome read).

## Result (2027-01-02, look HO-FUND-006)
HO-FUND-006: REJECTED: -1.53 a close day over 76 hold-out close days. The kill clause fired: the metals overnight plateau is closed for takers, the KXCOPPERD 12 h and KXSILVERD 12 h lead rows are measured nulls. See `research/notes/ho-fund-006-look-2027-01-02.md`.
