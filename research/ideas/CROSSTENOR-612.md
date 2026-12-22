---
id: CROSSTENOR-612
title: Path-vs-terminal bounds inside one expiry on every running max/min and touch series (incl. WTI MAX/MIN, NGASMAX, DIESELMINY, WHENWTIHIT) and the 12-22/23/24 same-print calendar - REJECTED, 0 of 8,867 pair-frames is a lock and the calendar holds no pair beyond CROSSTENOR-605's WTI
family: crosstenor
desk: P5, P1
mandate: P5, P1
author: "Head of Research subagent"
status: rejected
claimed_by: null
created: 2026-12-22
---

## Hypothesis
(A) Between a path market (running max/min, "touch before the deadline") and a terminal rung of the same underlying whose reading date lies inside the path window, two hard relations must hold: P(max >= K) >= P(S_T > K') for K' >= K (package YES(path) + NO(terminal) pays >= $1 in every state), and for a driftless diffusion P(max >= K) is about 2 x P(S_T > K). A quote pair that breaks the hard relation by more than fees + spread is a taker lock; one that breaks the 2x relation is a model bet. (B) On the Dec 22/23/24 calendar, a ladder still quoted after the number that decides it has printed (or after a sibling event on the same print has closed) holds resolved information on one side. **Result: neither. (A) 0 gross crossings and 0 net-positive pairs on 5,402 exact-tier and 3,465 inexact-tier pair-frames over 122 frames (74 of them weekday Mon/Tue frames); the best pair is -1.0c gross / -1.2c net. (B) the census of every event closing 12-22..12-24 finds only CROSSTENOR-605's WTI pair on one print with a longer-lived ladder; the Pyth weeklies have no Dec-24 daily beside them. Nothing to seat.** The one place that deviates from the reflection ratio (WTI touch KXWHENWTIHIT-90 vs the ICE terminal KXWTIDIRY T90, ratio 0.8-1.15 against about 2) is a thin model bet with n = 1 settlement, reported below as a near-miss, not an edge.

## Pre-declared test, pass bar, kill (written in the script docstring before the numbers were printed)
Disclosure: I had run the older `barrier_bounds_scan.py` (BARRIER-504) on the same frames and had eyeballed 36 frames of the WHENWTIHIT-90 / WTIDIRY-T90 quotes before writing my own script, so section A is a re-measurement and the WTI near-miss was seen before the bar was fixed.
- **H612-A.** Net per contract = 1 - ask(P) - (1 - bid(T)) - fee_P/C - fee_T/C, taker fee `ceil(0.07*C*p*(1-p))` to the cent per leg (engine/fees.py rule; all these series carry `fee = ["k", 1.0, 0]`), C = floor(min of the two top-of-book sizes); NO sizes are the opposite YES sizes. Min-type pairs use YES(path 'less' Kp) + YES(terminal 'greater' Kt <= Kp).
- **Pass bar:** >= 3 distinct (pair, UTC-day) clusters with net > 0 at C >= 10, each persisting >= 2 consecutive frames, on >= 2 UTC days including a weekday. **>= 8 independent clusters** needed to call anything proven. **Kill:** anything else.
- **H612-B.** Census events by (close, expected expiration) from the last frame; candidate = a pair on one print with different closes that is not WTI. **Kill:** none found.

## Mechanism (why the edge would exist and who is on the other side)
None survives. The counterparty would be a quoter of a path book who does not read the terminal book (or the reverse). The books show the opposite: the same few templated makers price all tenors to the cent, and the hard relation is respected even on the cross-source pairs (best gross -1c). The only soft deviation, WTI touch vs terminal, sits on a 7c-wide, 50-lot book; nobody is visibly paying for it and the engine cannot measure a markout on a book that trades 50 lots a day.

## Markets and data
- Frames: `data/snaps` 122 frames, 2026-12-19 23:36Z to 2026-12-22 13:40Z (UTC days: Sat 1, Sun 47, Mon 47, Tue 27). Rules text: `data/meta/rules.json`. AAA history: `research/notes/p4-aaa-history-2026-12-22/gas_prints.csv`.
- Path series scanned (exact = same feed/AAA reading, inexact = Pyth vs ICE or year-long ICE max/min): KXAAAGASMAXM/MINM/MAX/MIN, KXDIESELMINY, KXGOLDHIGHM/LOWM, KXBRENTHIGHM/LOWM, KXNATGASHIGHM/LOWM, KXCOPPERLOWM, KXSILVERLOWM (exact); KXNGASMAX, KXWTIHIGHM/LOWM, KXWTIMAX/MIN, KXWHENWTIHIT (all deadlines), gold vs KXGOLDDIRY (inexact). Terminal ladders: AAA D/W/M, diesel D/W/MON/YE, gold/Brent/natgas/copper/silver D/W/MON, KXWTI, KXWTIDIRY, KXGOLDDIRY.
- Not scanned: KXHORMUZMAX/PEAK vs KXHORMUZWEEKLY (P8's `p8-hormuz-implication` covers sum vs peak: 0 of 2,380 pairs gross-positive; argmax has no clean bound); series with vol24 = 0 are absent from snaps (KXSILVERHIGHM, KXCOPPERHIGHM, KXWHENGOLDHIT/SILVERHIT).
- Clock: slow (30 min). A lock shorter than a frame is invisible, one shorter than about 2 minutes is untradable here.
- Script/output: `research/notes/crosstenor-612-pathterm-calendar.py` / `.out.txt` (`python3 -I`, repo files only, md5 identical when run from /tmp).

## Evidence (every number is printed by the script)
**A. Hard bounds.** Exact tier: 5,402 pair-frames, gross>0 = 0, net>0 = 0 (best gross -1.0c: KXAAAGASMAXM T3.70 vs KXAAAGASM T3.90, KXDIESELMINY T4.50 vs KXDIESELYE T4.40, KXAAAGASMINM T3.10 vs M T3.10; with 1,000-13,708 lots displayed, so depth is not the issue, the price is). Inexact tier (WTI MAX/HIGHM/WHEN vs ICE ladders, NGASMAX, gold vs DIRY): 3,465 pair-frames, gross>0 = 0, best gross -1.0c (KXWHENWTIHIT-90 YES ask vs KXWTIDIRY T90 bid, 12-21 01:50Z, 2 lots; KXWTIHIGHM T102 vs DIRY T105). **Clusters with net > 0 at >= 10 lots: 0** (bar 3). Weekday coverage (Mon+Tue = 74 frames) adds no pair that the weekend-only BARRIER-504 scan missed. KXWTIMAX/MIN (OI 3.3M and 60k) cannot be compared at all: the only same-source terminal wings (KXWTIDIRY T105/T120) have no bid, so no package exists. Independent clusters: 4 UTC days, 0 hits.
**Soft check, mids.** Mid(path) < mid(terminal) - 1c, where the hard relation wants the reverse, occurs only for the WTI touch vs DIRY pair (42 of 264 two-sided pair-frames, worst -3c, UTC days 12-21: 27 frames, 12-22: 15) and for 119 of 147 KXNGASMAX vs natgas-month-end pair-frames (a 12-rung, cross-source, wide-book pair).
**WTI near-miss.** KXWHENWTIHIT-90 (Pyth WTI, deadline Jan 1) vs KXWTIDIRY T90 (ICE Dec-31 settle): median mid ratio 1.15 (12-19/20), 0.79 (12-21), 0.86 (12-22) against about 2 for gold/Brent/copper touch books (CROSSTENOR-606). Last frame 12-22 13:40Z: WHEN90 0.09/0.12 (sizes 1.5/111), DIRY T90 0.10/0.14 (10/201); YES(WHEN)+NO(DIRY) costs 0.12 + 0.90 = 1.02 for 10 lots (DIRY bid size), fees $0.08 + $0.07 = 1.5c per package. Payoff is 1 in every state except 2 when the path touches 90 and the settle ends <= 90. Under exact reflection E[payoff] = 1 + P(settle > 90) = 1.12 vs cost 1.035: **+8c per package IF touch = 2 x terminal**, floor payoff 1 (worst case -3.5c); under the market's own ratio (~1) E[payoff] = 1.00 and the package loses 3.5c. So it is a bet on the reflection ratio (BARRIER-501's trade), not a mispricing the books prove; the floor is soft because Pyth WTI vs the ICE Feb-27 settle can differ by a few tenths of a dollar (OVERREACT-812 measured the ladder-minus-perp offset at 0.00 to -0.02, but the WHEN feed was not read). Capacity 10 lots (about $0.8 of expected edge), one settlement cluster (Dec 31): unprovable.
**B. Calendar** (script section 4, last frame): groups by expected expiration. Different close on one print: KXWTI daily 23:30Z vs KXWTIW 19:30Z (CROSSTENOR-605, only open item); KXHORMUZWEEKLY/PEAK/MAX close 15:00Z and expire 21:00Z (OVERREACT-822); KXAAAGASD closes 04:59Z and expires 15:00Z (closes before the print); 45 state day-change books show a nominal close 12-30 15:00Z (OVERREACT-828 read the real close at AAA's publication; I did not re-verify; max OI 88 per state). Dec 24: gold/silver/copper weeklies 18:45Z, WTIW 19:30Z, Brent/natgas weeklies 22:00Z, **no Dec-24 daily is listed** beside them. No new pair.
**Descriptive, AAA term structure (not a lock).** Normal fits through two-sided mids: W (Dec 28) sd 3.6-4.0c, M (Dec 31, only 3 informative rungs on a 10c grid) sd 6.5-6.7c, M location 3.3725 vs W 3.3673 on 12-22, last AAA print 3.3425 (12-21). Realised December sd of the 6-day change is 2.3c and of the 9-day 2.8c, but with means of -5.3c and -8.0c against a ladder centre about +3c above the last print. That is PASSTHROUGH-405's drift question, not a cross-tenor inconsistency, and the realised sample holds about 1-2 independent windows at those horizons.

## Expected edge net of fees and spread, and capacity
Lock arithmetic at the best exact pair: ask(MAXM T3.70) + (1 - bid(M T3.90)) = 1.010 -> gross -1.0c, fees ceil(0.07*C*p*(1-p)) per leg add about 0.1-0.2c at p near 0.01-0.02 on large C -> net -1.2c per contract (best exact net). Round-trip wall for a model (non-lock) version on these books is 2-4c spread plus 1.5c fees, against deviations of at most 3c on the one thin pair. Net expected edge: negative or unmeasurable; capacity: dust (10-111 lots on the WTI near-miss, nothing elsewhere).

## Kill condition (pre-declared)
Rejected already (H612-A clusters = 0 < 3; H612-B no new pair). Re-open only if a re-run of `python3 -I research/notes/crosstenor-612-pathterm-calendar.py` on frames through at least 2027-01-08 (to cover the Dec-31 settlement, the first January HIGHM/LOWM listings and at least one more ICE roll) shows >= 3 (pair, UTC-day) clusters with net > 0 at >= 10 lots that persist >= 2 frames. For the WTI near-miss: score KXWHENWTIHIT-90-...-01JAN27 and KXWTIDIRY T90 on 2027-01-01 (n = 1; it can only veto a claim, never validate one).

## Risks and failure modes
- LESSONS "a complete lock or basket always settles as a win ... count a set as evidence only if every leg priced at one instant": none was found, so no settlement audit is needed; frames fetch the two legs 91-121 s apart.
- LESSONS "a fair that is a function of the price you pay": the reflection fair for the WTI near-miss uses the DIRY mid, a different book from the WHEN ask, but the DIRY T90 quote moved 0.08/0.09 -> 0.10/0.14 in the last frame, so the ratio is unstable.
- Running extremes already printed (since Dec 9 for HIGHM/LOWM, since Dec 14 for WHEN) are not in the ledger; a touch price above the reflection fair can be correct.
- Frame coverage: markets with vol24 = 0 are not recorded; 30-minute frames; 4 UTC days only.

## Gap list (what I could not check)
1. KXWTIMAX/MIN (OI 3.3M) cannot be tied to any bid: the ICE terminal wings above T105 have no bid, so the year-max tail (T115-T180 YES asks 0.5-1c, 5,000 lots) is untestable cross-tenor and falls to OVERREACT-813 (favourite-longshot).
2. Whether the WHEN feed equals the ICE Feb-27 settle level (basis) - the Pyth WTI series was not read.
3. The real close time of the Dec-23 state books (I only saw the nominal 12-30).
4. No web source was opened (WebFetch of the reflection-principle page returned PROVENANCE_REQUIRED, not retried).
5. Intra-frame (< 30 min) violations; and a Dec-24 daily that may be listed on Dec 23 ~10:00Z (OVERREACT-812 listing lead) - re-run the census then.

## Sources (each opened by the author; the reviewer opens them again)
- **No web page was opened**: WebFetch of https://en.wikipedia.org/wiki/Reflection_principle_(Wiener_process) (2026-12-22) returned PROVENANCE_REQUIRED and was not retried; nothing here cites it. The reflection relation used (touch about 2x terminal for a driftless diffusion) is the standard result, stated by me and by CROSSTENOR-606, not sourced here; the fee rule is `engine/fees.py`.
- Repo evidence read: `data/snaps/2026-12-19/2336.json.gz` .. `2026-12-22/1340.json.gz`, `data/meta/rules.json` (KXWHENWTIHIT, KXWTIMAX, KXAAAGASMAX rules text), `research/notes/p4-aaa-history-2026-12-22/gas_prints.csv`, `research/notes/crosstenor-611-live-KXAAAGASCDTX-26DEC23.json` (connector `get_event_odds` fetched 2026-12-22T13:39:38Z: close_time 12-30T15:00Z, expected expiration 12-23T15:00Z), CROSSTENOR-102/403/603-611, BARRIER-504, OVERREACT-811/812/828, `p8-hormuz-implication-2026-12-22.md`, pods/P1,P5,P6 NOTES, `research/notes/barrier_bounds_scan.py` (re-run: 122 frames, same null).
