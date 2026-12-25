---
id: SPREADMR-218
title: Documented null for the P2 (energy spreads) / P3 (natural gas) corner, bell A 2026-12-25 - no novel spread idea with a nameable payer exists that is not already owned by a pre-registered test; due re-tests run on the new ledger - BASISMR-303 K1 window 3 of 10 (-67.3 bps/day, 0 positive, median -60.3, no kill), SPREADMR-212 episode 1 did not qualify (|m| 17.6 bps), SPREADMR-216 K0 not due (TTF still not recorded), P2-03 / P2-04 / P3-02 idle-rule dates computed
family: spreadmr
desk: P2, P3
mandate: P2
author: "Researcher (spreadmr, bell A 2026-12-25)"
status: rejected
claimed_by: null
created: 2026-12-25
---

## Hypothesis
**None is proposed.** The brief asked for one sharp, falsifiable idea or a documented null. I looked for a P2/P3 relative-value structure that (a) is not in any SPREADMR / CRACK / RATIOMR / BASISMR idea, (b) has a nameable payer, and (c) the engine can measure from what it holds. I found none, and I did not invent one. What this file adds is (1) the due re-tests, run on the ledger as of data commit `e1947887` (2026-12-25 00:08:50Z), and (2) a mechanical dated calendar so the next shift does not re-derive it.

## Part 1 - due re-tests (run unmodified except where stated; scripts and raw output saved)

### 1a. BASISMR-303 K1 (HH funding premium, P3) - window 3 of 10, no verdict, nothing points to a kill
Script `research/notes/spreadmr-20261225-basismr303-k1.py` (output `.out.txt`) is the 12-24 interim script with ONE change: the data pin moved to `e1947887` plus the old pin `65c20964` (needed because the merged tape file ends 12-23 14:46Z and today's 24 h tape starts 12-24 00:08Z; old-pin vs new-pin overlap 418 timestamps, 0 disagreements), and the 12-24 window (ends 19:30Z, now complete) is counted. Rule unchanged: real-rule premium = [max(0,bid-ref) - max(0,ref-ask)]/ref, equal weight over valid open rows, energy funding once a day at 2:30 pm ET (re-read today on Kalshi's funding page, see Sources: energy 2:30 pm ET, deadband $0.0001, cap $0.01, positive rate = longs pay).

| Window end 19:30Z | valid rows (hours) | real premium bps/day | paper engine / real |
|---|---|---|---|
| 12-21 (check, before K1) | 619 (20.6 h) | -33.41 (reproduces BASISMR-303) | 4.30x |
| 12-22 | 746 (24.9 h) | -41.73 | 3.05x |
| 12-23 | 748 (24.9 h) | -60.30 | 3.14x |
| **12-24 (new)** | **652 (21.7 h; HH shut 18:45Z)** | **-67.33** (excl. exact-repeat rows -67.79; open-flag-only -60.57) | 2.97x |

K1 tally: **3 of 10 windows; 0 positive (kill at 4); running median -60.30 bps (kill if above -15 over 10)**. The three windows reproduce the 12-24 interim's -41.73 and -60.30 exactly. Caveats carried over: touch prices stand in for $1,000 impact prices, so magnitudes are upper bounds; the 22-23Z break rows pass the filter (none fall in the 12-24 window, which ends 19:30Z); the 12-25 window is NOT counted (Christmas, CME shut, flag behaviour on holidays untested); next countable window is 12-28; the Jan-27 NG expiry on 12-29 is the real test and is still ahead. Reading: the mechanism persists (the discount grew each day, -33 -> -67 bps) but it is a carry on a perp the fund cannot hedge and the paper engine charges about 3x the real rule (K3 still blocks a bot). Arithmetic from the idea's own cost line: a 3-day long hold at the median collects 3 x 60.3 = 181 bps against 30.2 bps of cost, +151 bps before price risk, which BASISMR-303 already shows cannot be proven on P&L (t 0.44 in 60 days).

### 1b. SPREADMR-212 forward episode 1 (Thu 2026-12-24, Pt/Pd after the halt) - did NOT qualify
- Pre-registered candle script `research/notes/spreadmr211_forward.py` run unmodified in a scratch copy of the repo (it writes into `spreadmr211_thu_archive.json`, an existing file I must not edit); output `research/notes/spreadmr-20261225-212-forward-unmodified.out.txt`: **n = 4 in-sample, 0 forward, VERDICT NOT YET**. Reason: `data/cache/perp_candles.json` was refreshed 2026-12-24 00:55Z and its last candle is 12-24 00:00Z, so the 12-24 episode is invisible to the candle rule. The cache refreshes about 00:55Z daily: **the unmodified script must be re-run after ~01:00Z 12-25** (copy `data/` to a scratch dir if the archive file may not be touched).
- Tape-proxy of the same rule (`research/notes/spreadmr-20261225-212-thu-1224-tape.py`, labelled a proxy, not the rule): both legs' books frozen 08:00-10:00Z (1 distinct bid/ask/last on 62 rows each; live again at 10:01:28Z), so the halt occurred on 12-24. **m = +17.6 bps on `last` (+14.9 on mid) < 30: no signal, no trade, the episode does not count toward n = 10.** For the record the fade would have lost: d4 = +31.1 (continuation), gross -31.1 bps; tape-executable gross -28.1, less 48 bps fees = -76.1 bps. Tape spreads at 11:00:29Z: Pt 4.3, Pd 2.1 bps (below the 15 bps tripwire). A parallel researcher (spreadmr-metals, SPREADMR-240) computed the identical m on the same tape: independent agreement.

### 1c. SPREADMR-216 K0 (HH vs TTF data gap) - not due (2027-01-12); precondition re-checked
Script re-run unmodified (`research/notes/spreadmr-20261225-216-ttf-gap-rerun.out.txt`): 236 snaps frames (to 12-24 23:54Z), **0 frames and 0 stores hold `KXTTFFUTURE`**; KXTTF* ladder cells 369, median 2 two-sided rungs, max 5, 96 with 3 or more. Premise A still holds; H1 stays untestable. Not a null of H1.

### 1d. Seated-bot kill conditions (idle rule) - dates computed from `data/accounts`
(`research/notes/spreadmr-20261225-retest-calendar.out.txt`.) Idle = no fill in 5 days, Referee check once per UTC day, `paused` ignored (as P2 notes of 12-21 / 12-24). **P2-03** (0 fills, born 12-21 01:50Z): 5 days at 12-26 01:50Z, **Referee 12-27 00:00Z, 23 h before the books reopen (12-27 23:00Z), so the idle kill of SPREADMR-201/203's "no fill in 5 days" will fire with certainty**. **P2-04** (5 fills, 2 closed, 1 win, real -29.69, fees 10.72; last fill 12-23 14:12Z): 12-28 14:12Z, Referee **12-29 00:00Z**, one ~15 h session after the reopen. **P3-02** (6 fills, 3 closed, 0 wins, real -41.49, fees 17.26; last fill per the account file 12-23 21:52Z, the P3 notes say 21:32Z): 12-28 21:52Z, Referee **12-29 00:00Z**; HH reopens 12-27 23:00Z. The 40-round-trip kills (CRACK-202, BASISMR-302, SPREADMR-201) are not reachable (2, 3 round trips).

### 1e. Not due, checked and left alone
SPREADMR-210 H2 (first countable evening Mon 12-28), SPREADMR-211 forward (P4; D-26 is the first post-file listing, evaluation 20 trades or 01-31), SPREADMR-215 (diesel 12-28..12-30 checks), CRACK-205 roll window (12-30..01-02), SPREADMR-208/214 (Dec-31 settlements). A mechanical scan of the kill/reopen sections of all 45 family files for ISO dates finds **none on or before 2026-12-28** (the short-form 12-28..12-30 checks of SPREADMR-215 and CRACK-205's 12-30..01-02 window are not matched by the regex and are listed above by hand) (list in the calendar output); the earliest are CRACK-210 2026-12-30 and BASISMR-304/305's 12-30/12-31 pointers.

## Part 2 - the novelty search (why there is no new idea)
`research/notes/spreadmr-20261225-novelty-grep.py` greps ideas, notes and pod NOTES for each candidate; the coverage claims below were read in the named files, not inferred from the grep count.
| Candidate considered | Why it is not new / not usable |
|---|---|
| HH spot (EIA) vs futures: KXNGASMAX/MIN is the only spot-settled gas series | STORAGE-315 (rejected: the P4.00 quote tracks the spot print, not the Pyth ladder; one event a year; $12.60 gross prize), CROSSTENOR-610/612/614 |
| NG Jan->Feb roll (NGF27 expires 12-29) as a deterministic index drift | OVERREACT-812 Claim R with K1 firing 12-29; BASISMR-303 flags it; the ledger holds no futures curve, only ladders |
| Thursday 08-10Z halt: book frozen, `ref` moving; reopen gap on one leg or on a pair | SPREADMR-210 (H1/H2), SPREADMR-212 (Pt/Pd), OVERREACT-844 (gate), P2 event-spread notes; SPREADMR-212's table (Brent-WTI 4 Thursdays: +10.4/+5.3/+7.3 bps vs a 51 bps wall) |
| Hitting the frozen stale quotes during the halt in the paper broker | an engine artefact, not a market the fund could trade; refused as an idea (FUND §1: edge is measured on real markets) |
| Hour-of-day / settle-window seasonality of Brent-WTI or cracks | P2 notes 12-22 (event-conditioned Brent-WTI incl. hour-of-day, n = 18 reopens), SPREADMR-212 placebo, SPREADMR-207 |
| HH/WTI ratio | P2 note 12-22: AR(1) t -0.86, half-life 123 h, power 0.28; 30-min re-test dated 2027-01-05 |
| Diesel-RBOB switch spread | CRACK-207 (best cell +0.278 [-0.559, +1.118] $/bbl, 6 day clusters) |
| HH vs TTF | SPREADMR-216 (TTF not recorded); a mechanism-free capacity-rent story, no payer |
| Funding carry | BASISMR-303/304 and the P2 funding-carry note |

Every cell either has an owner with a dated kill, fails the 25-31 bps (one leg 27) taker wall on the clusters held, or needs data the engine does not record (futures curve, TTF perp, EIA spot). I cannot name a payer who keeps paying in any uncovered cell, and "the model is smarter" is not a mechanism, so I stop here.

## Mechanism
Not applicable (no hypothesis). The only live mechanism in this corner remains BASISMR-303's: impatient HH takers cross a ~6 bps spread and leave the whole book under `ref`, shorts pay longs under the real rule; K1 is 3 of 10.

## Markets and data
Read-only: `data/meta/perp_tape.json`, `perp_bars.json`, `data/cache/perp_candles.json`, `data/accounts/*.json`, git history of the data branch (pins `e1947887`, `65c20964`), `research/notes/basismr_305_tape_merged.json.gz`. Clock: slow.

## Expected edge net of fees and spread, and capacity
No trade proposed. Wall references (not new): paper perps 12 bps per fill, one HH leg round trip 27.1 bps (SPREADMR-216 section C), two-leg pair 50-59 bps; event-contract taker fee `ceil(0.07*C*P*(1-P))`. Capacity: not assessed.

## Kill condition (pre-declared; the file is already closed)
Rejected as a null on 2026-12-25. Re-open the direction only if one of: (1) a spread / ratio contract that embeds the spread in a single Kalshi series is listed (SPREADMR-216 reopen (b)); (2) BASISMR-303 K1 reaches 10 windows with the median at or below -15 bps and fewer than 4 positive (2027-01-15 latest) AND Engineering changes the paper funding to the real rule, then a hedged-carry design with a nameable payer can be written; (3) KXTTFFUTURE enters `perp_candles.json` (then SPREADMR-216 K1/K2 run); (4) the 12-29 NG roll or the 12-30..01-02 Dec-31 roll window produces a step the owning ideas did not predict. Re-run `python3 -I research/notes/spreadmr-20261225-retest-calendar.py` first; it lists the dated pointers.

## Risks and failure modes
- Part 1a changes the data pin of a pre-registered script (ledger window and pin only); the K1 filter and rule are untouched, and the 12-22/12-23 values reproduce to the cent.
- The K1 premium uses touch prices (upper bound); the 12-24 window is a holiday-shortened day (HH shut 18:45Z), 21.7 valid hours.
- 1b's tape proxy differs from the candle rule (tape `last` at the last tick at or before the hour vs a candle close): the candle rule must be re-run after the 00:55Z refresh; m = 17.6 is 12.4 bps below the threshold, so a flip is unlikely but not excluded.
- Lessons it could repeat: "a kill test the fund cannot reach is no test" (P1-03, P8-08), "n = 1 per window is not a sample" (P7-02).
- Not verified: Kalshi's holiday treatment of the 12-25 funding window and of `open` flags; CME Globex hours for 12-24..12-28 (not opened).

## Sources (each opened by the author; the reviewer opens them again)
- [Kalshi Help Center, How funding works](https://help.kalshi.com/en/articles/15357613-how-funding-works) (WebFetch 2026-12-25) - energy perps fund once a day at 2:30 pm ET (settles 4 pm ET), hard deadband $0.0001 and cap $0.01 per contract, premium = [max(0, impact bid - ref) - max(0, ref - impact ask)] / ref over seconds the underlying is open, equal weights, positive rate = longs pay shorts; metals 10 am ET, 0.002% deadband, 2% cap. This is the rule K1 recomputes.
- Repo files read: `FUND.md` s1/s5/s6, `roles/_COMMON.md`, `roles/RESEARCH.md`, `research/IDEA_TEMPLATE.md`, `pods/P2/NOTES.md`, `pods/P3/NOTES.md`, all SPREADMR-201..217, CRACK-202..213, BASISMR-302..305, RATIOMR-602..703 (titles, status, kill/reopen sections; full text of 212, 214, 215, 216, 210 (kill), 303, STORAGE-315), `research/notes/basismr303-k1-interim-2026-12-24.md`, `spreadmr211_forward.py`, `spreadmr-216-ttf-gap.py`, `engine/perptape.py`.

## Review (source check, 2026-12-25)
VERIFIED. I opened https://help.kalshi.com/en/articles/15357613-how-funding-works myself (WebFetch): energy perps fund once a day at 2:30pm ET, observations count only while the underlying market is open, hard deadband $0.0001 and cap $0.01 per contract, positive rate means longs pay shorts, equal weighting of observations; this matches what the idea uses for the BASISMR-303 K1 recomputation. The K1 numbers (-33.41, -41.73, -60.30, -67.33 bps/day) and the SPREADMR-212 m = +17.6 bps were produced by saved scripts (`research/notes/spreadmr-20261225-*.py`); the 212 proxy reads tape `last` for the candle close and the pre-registered candle run must be repeated after `perp_candles.json` refreshes (~00:55Z). Status stays `rejected` (documented null); no seated-bot kill condition fired.
