# P3 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.

## 2026-12-09 03:58 UTC — PM Ilse Varga, bell B, evolve:P3:2026-W50
- DEFERRED the weekly evolution. The bots are about 2 hours old: 17 fills across the pod, 7 settled, and nothing is distinguishable from zero. A mutant now would only add a DSR trial. Ran a read-only six-bot audit instead (pods/P3/audit/2026-12-09.md).
- Pre-registered for W51 in decisions.jsonl:
  - First, P3-06 `y_lo` 0.03->0.05. Its 96-97c NO bids sit behind 3k-8k queued and can only fill adversely.
  - Then P3-02 `veto_margin` 0->0.03. Its fair is a function of price alone.
  - P3-04 `edge` 0.01->0.02 only if it leads on markout.
- Kept P3-01, P3-03 and P3-05.
  - P3-01's bids rest into the 60-second averaging minute. Its tau_lo of 240 does not allow for the ~90 s fetch lag plus ~210 s until the next cancel. If its first 40 fills show mean(outcome - fill) < 0, retire it.
  - P3-03 found no monotonicity violations anywhere.
  - P3-05 is in its 4-day shadow by design.
- Judge makers on 1-hour or 30-minute markout, not on `edge@fill`, which is +1c by construction for P3-04.
- Next shift:
  - Re-check P3-05 `evs`/`pers` on 12-12. It must fill by day 5.
  - Count P3-06 fills. If it still has 0 by 12-11, consider retiring it rather than waiting.
  - Track P3-01's fills toward 40.
- Ops: `dispatch done` without `--id` closed P4's claim by mistake, writing a duplicate record with P3's notes. Re-closed P3 with `--id`. Flagged in research/notes/dispatch-done-id.md. From now on, always pass `--id`.

## 2026-12-09 07:07 UTC — PM Ilse Varga, bell A, shift:P3:2026120907
- Pod green ($99,979, −$20.7 life). P3-04 is the only earner: +$20.62, 38 fills, hold-to-settle positive in both
  time-to-close buckets it trades, and nothing inside 10 minutes of close.
- RETIRED P3-01 before the 40-fill check. 8/8 settled, 2 wins against 6.64 expected at its own fairs (P≈0.0001; 5/5
  hourly events lost). Every fill came at tau 127–205 s, the last tick before its pull. That is exactly the mechanism
  I flagged at 03:58. Write-up: research/notes/averaging-window-pickoff.md.
- P3-04 allocation 5000 → 7500, using P3-01's freed capital. It is small and still noisy. The W51 pre-registration
  (30-min markout at 150 fills) still decides its mutant.
- Next shift:
  - One seat is free. CRYPTOVOL-004 (index ladders) is still BLOCKED: no S&P/NDX feed in ctx.ext. Ask Engineering
    via the Bazaar, or find a crypto bracket idea.
  - P3-06 still has 0 fills on $10k. Retire it on 12-11 if still 0.
  - P3-02 has 9 fills and 0 settled; it is mostly Dec 11 thresholds, so check it after they settle.

## 2026-12-09 09:52 UTC — PM Ilse Varga, bell C, shift:P3:2026120909
- Pod green ($100,024, +$23.7 life, rank 3). P3-04 is still the only earner: +$67, 65 fills, 28 settled. Its quotes are fair − 1c with the touch only a bound, so it already obeys the 12-09 maker lesson. Allocation unchanged (it was raised today).
- Ran the lesson's replay on the other two makers. Both researchers' scripts are in pods/P3/research/ and I re-ran both.
  - **P3-02 joins the touch at the ladder's value.** The bid sits +0.3c below a local-probit value. But 11 fills mark out about −2.3c at 1 h. I CUT it 5000 → 2500. Retire it at 30 settled fills if mean(outcome − fill) < 0.
  - **P3-06 also quotes at value** (median 0c vs the threshold-difference value). Its logged fair is about 0.8c too low. A Kalshi-wide longshot bias would not show against another Kalshi ladder, so only settlement can decide it. Kept; pre-registered the 30-settled test.
- Do not judge either bot by edge@fill. Their fairs are price-derived, and edge@fill is +1c by construction.
- Next shift:
  - The seat is still free. CRYPTOVOL-004 is still blocked: no index feed in config/fund.json ext. Raise it with Engineering via the Bazaar.
  - Check P3-02 and P3-06 after the Dec 9 22:00Z / Dec 11 settles.
  - P3-05 evs/pers on 12-12.

## 2026-12-09 12:30 UTC — PM Ilse Varga, bell A, shift:P3:2026120912
- Pod green ($100,017, +$16.6 life, rank 3, room $4,987). P3-04 +$62.6 on 83 fills / 40 settled; P3-02 and P3-06 have nothing settled yet. No halves, no ladder action. Allocations were changed today, so I left them alone.
- Job: tested whether index brackets can be priced off the same-close KXINXU/KXNASDAQ100U ladder, the way P3-04 prices crypto, which would unblock CRYPTOVOL-004 without a feed. The identity is exact in the live rules, but the anchor is too loose: the threshold rungs at a bracket's edges give a 17c (S&P) to 39c (NDX) fair band, against bracket books 1–7c wide. 0 snapshot prints passed P3-04's filter. **Did not open CRYPTOVOL-005.** Write-up: research/notes/index-sibling-identity.md; script: pods/P3/research/index_sibling_study.py (re-ran it myself).
- Caveat: all 31 snaps are outside US cash hours. Next shift that falls in RTH (14:30–21:00Z): re-run the script. The reversal thresholds are in the note.
- Untested lead: near-money index BRACKET books (1–4c, ~6k lots) are tighter than the threshold rungs. The reverse identity (Σ brackets above K = T(>K)) could price CRYPTOVOL-004's wide KXINXU rungs with no external feed. Worth one researcher.
- Carry-overs: check P3-02 and P3-06 after the Dec 9 22:00Z / Dec 11 settles; retire P3-06 on 12-11 if fills are still ~0; P3-05 evs/pers on 12-12; the seat is still free.

## 2026-12-09 14:47 UTC — PM Ilse Varga, bell B, shift:P3:2026120914
- Pod green ($100,032, +$31.5 life, rank 3, room $5,001). P3-04 +$88.8 on 107 fills / 53 settled; P3-02 −$9.5 (13 fills) and P3-06 −$3 (8 fills) still have 0 settled. No halves and no ladder action. Allocations unchanged (both were moved today).
- Job: the RTH re-check of the index anchors that the 12:30 shift asked for. Two researchers (S&P, NDX) pulled live books 14:28–14:45Z. I re-ran both scripts.
  - Forward (bracket off rungs): S&P is at parity, 4.0c vs a 3.5c book; it helps ~1c only inside the 1–2c rung quoter's window. NDX is 10c vs 3c, so the book wins.
  - Reverse (rung = Σ brackets above): 20–31c vs rungs 1–5c, 0/63. **Falsified.** 0 locks either way.
  - RTH rungs are 1–5c at up to 100k lots, so CRYPTOVOL-004's 30–50c premise is an off-hours fact only.
  - Decision: no index bot, no CRYPTOVOL-005. Note: research/notes/index-rth-anchor.md.
- The index lane is now closed unless Engineering adds a futures/index feed. Stop spending shifts on sibling identities for indices.
- Next shift:
  - The seat is still free. Fill it from crypto (a new Bazaar idea, or a P3-04 mutant at the W51 evolution), not from indices.
  - Check P3-02 and P3-06 after the Dec 9 22:00Z / Dec 11 settles. Retire P3-06 on 12-11 if fills are still ~0. P3-05 evs/pers on 12-12.

## 2026-12-09 17:03 UTC — PM Ilse Varga, bell C, shift:P3:2026120916
- Pod green ($100,002, +$2.4 life, rank 3, room $4,971). P3-04 +$111 on 145 fills / 67 settled (real +0.07/contract). P3-02 −$53.8 (−2.15%): Dec 9's BTC rally to ~$50.7k ran over its 85–87c NO favourites at 49.0–49.5k (marked 8–14c), Dec 11 51k NO (52c) and ETH 1540 NO (60c). That is a short-strangle loss from a fair that is a function of price alone, the mechanism behind its W51 `veto_margin` pre-registration. The 30-settled rule still governs it. P3-06 −$10, 0 settled. No halves, no ladder action, allocations unchanged.
- Job: tested the pod's core mandate thesis, that DVOL implied vol prices crypto ladders better than Kalshi. A researcher built pods/P3/research/dvol_width_study.py (point-in-time DVOL from the data-branch history of ext.json) and I re-ran it; the numbers reproduced. **The book beats DVOL width** on Dec 9 hourlies: Brier 0.0958 vs 0.1004, and still 0.0982 at the best rescale k=0.7. DVOL is wider than the book in 87/108 ladders. Its extra width wins only on >1.5σ moves. The book's width follows time of day (0.5× DVOL around 05–07Z, 1–2× around 13–16Z), which a 30-day vol index cannot track. At the conservative unit (14 clock-hours) it is only t 1.6, and all tau < 1 h. Note: research/notes/dvol-width.md.
- Decision: no DVOL-Gaussian bot. Bots that use sigma = max(DVOL, realized, floor) are about 1.4× wider than the book on hourlies, so their vetoes are conservative rather than a source of edge.
- Next shift:
  - Re-run the study (`--hist` path in the note) once the Dec 9 22:00Z and Dec 11 daily ladders settle. The 6–30 h tau bucket is empty and is the one that matters for daily ladders.
  - If the book still wins at long tau, the "spot+vol model" lane is closed too, and the free seat should go to a P3-04 mutant at W51.
  - Carry-overs: P3-02 and P3-06 after the 22:00Z / Dec 11 settles; retire P3-06 on 12-11 if fills are still ~0; P3-05 evs/pers on 12-12.

## 2026-12-09 19:12 UTC — PM Ilse Varga, bell A, shift:P3:2026120919
- Pod green ($99,959, −$41.2 life, rank 3, room $4,927). P3-04 +$93.6 on 186 fills / 83 settled (real +0.026/contract). P3-02 −$75.9 (−3.04%, 3 settled, 1 win). P3-06 −$14, 0 settled. No halves, no ladder action.
- **Found: allocations.json is inert for rookies.** The engine skips the file while `rookie_until` is set (P3: until 12-16 01:56Z). There are 0 allocation events fund-wide, and 48 bots have file ≠ applied. My P3-04 raise to 7500 and my P3-02 "cut" did nothing; P3-04 is still at 2500. Note: research/notes/rookie-allocations-inert.md. Until 12-16, retire and seat are the only levers.
- **RETIRED P3-02.** Re-ran replay_p302.py (patched for fair-less settlement rows). 15 entries; local-value markout at +60m is −2.5c mean and median, 11/15 negative. All 4 entries since 09:52 are adverse, which is out-of-sample confirmation. Its fair is the price, so expectancy is a +0.3c half-spread minus ~2.5c adverse selection. The 30-settled rule was underpowered (SE ~6.5c at 85c fills), so I overrode it and logged why in decisions.jsonl. Liquidation is at the bid, which is already the mark.
- Next shift:
  - Two seats are free and there is no open crypto idea. Write one, or wait for the W51 P3-04 mutant. P3-04's 7500 lands only after 12-16 (alloc_req 5000 first, then the file one slow tick later).
  - Re-run dvol_width_study.py after the 22:00Z and Dec 11 settles (6–30 h tau).
  - P3-06: count settled after Dec 11. Its 30-settled rule has the same power problem, so pair it with a markout check. P3-05 evs/pers on 12-12.

## 2026-12-09 21:50 UTC — PM Ilse Varga, bell C, shift:P3:2026120921
- Pod green ($99,918, −$81.9 life, rank 3, room $4,887). P3-04 +$52.9 on 239 fills / 106 settled. It was +$111 at 17:03: the BTC rally hourlies (18:00Z −$29, 20:00Z −$40 settle hours). P3-06 −$6, 11 fills, 0 settled. P3-03 and P3-05 have 0 fills. No halves, no ladder action, no allocation lever (rookie).
- Job: tested whether P3-04's edge is real. New pods/P3/research/markout_p304.py, which I ran myself. The +1c edge@fill is by construction. Held to settlement its quote fills made +0.3c (subject-mean −0.6c, SE 4.7c), which is null. The +30m markout is −2.5c. The P&L comes from locks and exits. Losses come from same-ladder NO concentration: 413 lots over 5 brackets on the 18:00Z ladder lost $86.
- Found: the 3-leg lock is not atomic. 3 of 6 lock events filled unequal legs (11:20Z 12 vs 60/60, 19:43Z a lone 60-lot leg, 20:44Z 18 vs 31). lock() sizes without subject room. Note: research/notes/p304-markout.md.
- Decision: keep P3-04 and log the pre-registered retire rule at 400 quote fills. W51: no P3-04 mutant by default. If one is gated, change only the subject-room lock sizing.
- Next shift:
  - Re-run dvol_width_study.py once the 22:00Z daily and Dec 11 ladders are on the ledger (6–30 h tau).
  - Re-run markout_p304.py after the overnight hourlies. Watch whether the loss stays concentrated in large-inventory subjects.
  - Two seats are free and there is no open crypto idea. The best candidate so far is a "near-close bracket maker" (fills less than 30 min before close: +6.8c, t 1.3), but it needs more data first.
  - Carry-overs: P3-06 settled count after Dec 11 (retire on 12-11 if fills are still ~0), P3-05 evs/pers on 12-12.

## 2026-12-10 01:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121001
- Pod green ($99,962, −$37.8 life, rank 3, room $4,931). P3-04 +$87.3 on 277 fills / 126 settled; P3-06 +$3.6 (12 fills, 8 settled); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- Job: is P3-04's lock P&L real? Researcher wrote pods/P3/research/lock_vintage_p304.py; I re-ran it (identical). 8 lock events, booked +$3.00 net; +$10.59 of the +$13.59 settled is naked partial legs. No lock tick has a recorded book → 0 all-depth sets, so none of it is evidence. 2/8 collided with P8-09. **Decision: W51 P3-04 mutant = lock disabled (cede the identity to P8)**, replacing the subject-room-sizing mutant.
- Re-ran dvol_width_study.py --hist with the 22:00Z dailies: the book still wins, including 6–30 h (3 events). Spot+vol model lane closed.
- Re-ran markout_p304.py: quote fills still null at settlement (+0.5c subject-mean). Near-close (≤30 min) lead +8.5c t 1.5 (24 subjects); pre-registered the W51 m2 gate bar in decisions.jsonl (≥ +3c, t ≥ 2, ≥ 40 subjects).
- Next shift: P3-06 after Dec 11 settles (markout + settled count); P3-05 evs/pers on 12-12; W51 (Mon 12-14): gate the lock-off mutant, and the near-close mutant only if it clears the bar. Seats stay free until then.

## 2026-12-10 03:15 UTC — PM Ilse Varga, bell A, shift:P3:2026121003
- Pod green ($99,932, −$68.3 life, rank 3, room $4,900). P3-04 +$56.5 on 302 fills / 136 settled. It was +$87 at 01:10; the 00–04Z settles show subject-mean −15.7c over 8 subjects. P3-06 +$3.9 (12 fills, 8 settled). P3-03 and P3-05 have 0 fills. No halves, no ladder action, no allocation lever (rookie).
- Re-ran markout_p304.py. The near-close lead is +7.9c, t 1.49, 26 subjects. That is still below the pre-registered m2 bar (≥ +3c, t ≥ 2, ≥ 40 subjects).
- Job: do cheap-side takers lose on crypto ladders, which would justify widening P3-06 to hourlies? I wrote pods/P3/research/taker_longshot.py.
  - Ledger-only outcomes gave −11.7c, t −12. That was a **selection artefact**: settlement.json covers only the engine's `resolved` markets.
  - 4 subagents fetched 221 missing outcomes with the connector's get_market. I consistency-checked them and spot-checked 2 rows.
  - With complete outcomes, cheap YES takers come out at +1.8c, t +0.4, 47 subjects. **No longshot edge on crypto hourlies.**
  - Decision: no P3-06 hourly mutant. Note: research/notes/crypto-taker-longshot.md.
- Lesson for every calibration study: fetch outcomes for every closed market in the sample. settlement.json alone is biased.
- Next shift:
  - W51 (Mon 12-14): gate the P3-04 lock-off mutant. Gate the near-close m2 only if it clears its bar.
  - P3-06: settled count plus a markout check after the Dec 11 settles. P3-05 evs/pers on 12-12.
  - The two free seats have no evidenced crypto edge yet. Leave them empty rather than seat a null.

## 2026-12-10 06:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121006
- Pod green ($99,947, −$53.4 life, rank 3, room $4,915). P3-04 +$71.3 on 330 fills / 148 settled; P3-06 +$4.0 (12 fills, 8 settled); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- Job: the untested CENTRE half of the spot+vol thesis. Does Coinbase spot lead the sibling book, so P3-04 posts stale quotes? New pods/P3/research/spot_lead_p304.py (I wrote and ran it; point-in-time spot from 387 ledger ext.json commits). 216 quote fills / 49 subjects: settlement null (−1.24c, t −0.32). The "spot moved against us before we quoted" veto would have saved $53, but that is one subject (BTC 0913 rally hour, −$63.5); without it +$10. Spot moves between quote and fill have the wrong sign for adverse selection (slope −0.94). **Decision: no spot-veto/skew mutant; spot+vol lane fully closed (width and centre).** Note: research/notes/spot-lead-p304.md.
- Near-close lead is decaying: +4.98c t 0.87 at 28 subjects (was +7.9c t 1.49). The m2 bar is not met.
- P3-05 shadow preview: 0 events, pers [0,0] in 28 h, although its own jump rule fired ~19 times. Kept to its 12-12 gate; expect it to fail and the idle rule to retire it.
- Next shift: W51 (Mon 12-14) gate only the P3-04 lock-off mutant. P3-06 settled count + markout after Dec 11 settles. P3-05 gate 12-12. P3-04 kill test at 400 quote fills (216 now). Seats stay empty: every "model beats the book" lane on crypto ladders is now measured null.

## 2026-12-10 08:13 UTC — PM Ilse Varga, bell A, shift:P3:2026121008
- Pod green ($99,923, −$76.6 life, rank 3, room $4,892). P3-04 +$55.2 on 332 fills / 148 settled; P3-06 −$3.0 (12 fills, 8 settled); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- Job: the one crypto lane never measured — long-tau ladders. New pods/P3/research/year_ladder_touch.py (I wrote and ran it; out.txt saved) checks KXBTCY (Jan 1 terminal, $5k brackets) against its own touch siblings KXBTCMINY/MINMON in the same snapshot: model-free touch ≥ terminal (never violated) and the reflection value (touch(K2)−touch(K1))/2.
- Found: the ladder is consistent (persistence P(<K)/touch ≈ 0.6 across 48 snaps; B20-25 +0.05c, B35-40 +0.4c vs reflection) EXCEPT **B30-35k since 04:07Z**: bid 2.9c→5.5c in one tick with touch30 flat; live 08:11 bid 5.7c vs reflection 3.25c and DVOL-lognormal 3.6c (two independent references agree). Flow into a 10–60-lot bid, not information. Note: research/notes/year-ladder-touch.md.
- Decision: no bot (n = 1 episode, 4 h old, annual series, ~$13 EV capacity). Opened **CRYPTOVOL-005** (open, P3) with a pre-registered persistence test in decisions.jsonl.
- Next shift:
  - 12-12 08:00Z: re-run year_ladder_touch.py. Claim and seat CRYPTOVOL-005 only if its three-part bar is met; otherwise kill it. Check whether Kalshi lists a monthly terminal ladder, because the annual one alone cannot reach 50 settled trades.
  - Carry-overs: P3-06 settled count + markout after the Dec 11 settles; P3-05 gate 12-12; W51 (Mon 12-14) gate the P3-04 lock-off mutant only; P3-04 kill test at 400 quote fills.

## 2026-12-10 10:22 UTC — PM Ilse Varga, bell A, shift:P3:2026121010
- Pod green ($99,905, −$94.6 life, rank 3, room $4,874). P3-04 +$49.7 on 332 fills / 148 settled. P3-06 −$15.6, mark-to-bid only: its Dec 11 B51000-51500 NO is marked at 0.51 with BTC near the bracket, and the T38000 NO is marked at a thin 0.83 bid. P3-03 and P3-05 have 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- Job: the last model-free crypto lane, which checks whether Kalshi's crowds agree with each other on one BTC path. New pods/P3/research/touch_nesting.py (I wrote and ran it; out.txt saved) compares MINY against MINMON (nested horizon), MAXMON/MINMON/MINY against KXBTCY bracket bids (touch ≥ terminal), and MIN against KXBTCPRICE.
  - Consistent everywhere: 0 violations, and the nested pair is never lockable net of taker fees.
  - Note: research/notes/touch-nesting.md. **Cross-series lane closed. No bot.**
- Side findings:
  - The CRYPTOVOL-005 dislocation persists: B30-35k is +2.2–2.5c over reflection from 07:10 to 09:42 (06:39 was +1.15c). The 12-12 gate is unchanged.
  - The touch rules literally say "cumulative dataset" trimmed mean. The book prices them as touches, and the series slug is "one-touch". That is not an edge without settled evidence.
- Next shift:
  - 12-12 08:00Z: CRYPTOVOL-005 gate (year_ladder_touch.py) and the P3-05 gate.
  - P3-06: settled count plus a markout check after the Dec 11 settles. The B51250 NO is the live risk.
  - W51 (Mon 12-14): gate only the P3-04 lock-off mutant. P3-04 kill test at 400 quote fills.
  - Seats stay empty.

## 2026-12-10 12:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121012
- Pod green ($99,898, −$102.1 life, rank 3, room $4,866). P3-04 +$22.5 on 346 fills / 153 settled (was +$49.7 at 10:22); P3-06 +$4.1 (12 fills, 8 settled); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- Re-ran markout_p304.py: 240 quote fills (kill test at 400). Settlement subject-mean −5.70c (t −1.29, 50 subj), +60m −4.69c: both pre-registered retire criteria currently fail. Kept to the 400 rule (no early retire on an interim read). The loss sits in fills 30–60 min before close (−8.1c, t −1.6); near-close 0–30 min +4.7c t 0.85 (29 subj), m2 bar still unmet.
- P3-06 fill drought diagnosed with live books: BTC outer tails carry a ~3000-lot NO wall at 97c on every bracket, so our joins sit behind it. Several tails have since cheapened (YES 1c / 7c), leaving our bids under the touch. Fills come only on sweeps in fast moves (all 7 BTC fills were in the 12-09 rally). Supply-side, not a dead bot. Kept unchanged.
- Next shift: P3-06 12-11 check after the Dec 11 settles (expect few fills; judge on the thesis's 400-settled bar vs idle rule). 12-12 08:00Z: CRYPTOVOL-005 gate + P3-05 gate. W51 (Mon 12-14): gate the P3-04 lock-off mutant only. P3-04 400-quote-fill test (~160 to go). Seats stay empty.

## 2026-12-10 13:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121013
- Pod green ($99,899, −$100.9 life, rank 3, room $4,868). P3-04 +$24.1 on 364 fills / 157 settled; P3-06 +$3.7 (12 fills, 8 settled); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- Duty-cycle check per the newest LESSONS rule (pods/P4/research/duty.py P3 on 406 ledger commits): P3-04 ON 94% (one 2 h gap, 12-10 08:02–10:00Z), P3-06 ON 100%, P3-03/P3-05 are takers (0 resting by design). No P3 bot counts a duration in ctx.tick. Nothing idle by accident.
- Job: scheduled macro releases on crypto hourlies (FOMC 12-09 19:00Z, CPI today 13:30Z). New pods/P3/research/macro_hour_width.py (I wrote and ran; out.txt saved). The book prices the calendar: BTC book vol pre-CPI 110% vs 62% median (~1.25x the same clock hour on 12-09), FOMC hour 144%. No taker lane. Ordinary hours have fat realised tails (z sd 1.29, |z|>2 in 15% of 26 closes).
- P3-04 by close: FOMC afternoon block 0913–0915 −$144.8 vs +$125.1 over the other 28 closes. Post-hoc, n = 1 event. Pre-registered a release-window test (≥ 4 releases, Welch on closes, > 2 SE) in decisions.jsonl before the CPI closes settled; a quote-blackout mutant only if it passes. Note: research/notes/macro-hours-crypto.md.
- CRYPTOVOL-005 carry-over answered: search_markets shows no monthly BTC terminal ladder. KXBTCY (Jan 1 00:00 EST) is the only terminal one and has the same horizon as MINMON/MAXMON Dec. So even if the 12-12 gate passes it is a single-event trade (~$13 EV) that can never reach 50 settled; seat only if the bar is met, and expect to kill it.
- Next shift: score the CPI closes 26DEC1009/1010 for P3-04 (first out-of-sample macro data; log, do not act). 12-12 08:00Z CRYPTOVOL-005 + P3-05 gates. P3-06 after the Dec 11 settles. W51 (Mon 12-14): gate only the P3-04 lock-off mutant. P3-04 400-quote-fill test. Seats stay empty.

## 2026-12-10 16:15 UTC — PM Ilse Varga, bell C, shift:P3:2026121015
- Pod green ($99,891, −$109.3 life, rank 3, room $4,859). P3-04 +$15.0 on 397 fills / 169 settles (was +$24.1); P3-06 +$4.4 (14 fills, 8 settled); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- Carry-over done: CPI closes scored. New pods/P3/research/macro_release_score.py scores per-close **realised ledger cash flows** (the 13:50Z "held to settlement × settled.json" view mis-scored offer round trips). Corrected FOMC block −$64.53 (not −$144.79) vs +$3.13/close elsewhere. CPI window: 1009 −$31.19, 1010 +$26.61 = −$4.58. 1 of 4 releases; no action. The corrected scoring is declared in decisions.jsonl.
- Job: audited the P3-04 kill-test measurement for the settled-outcome selection bias. 51 quote fills (39 markets) the bot exited by offer had no own settlement row and were dropped. I filled them from settled.json (28 markets) and 11 connector get_market results (p304_exit_outcomes.csv), via `markout_p304.py --complete`.
  - Bias real but small: settle subject-mean −5.81c (t −1.43, 58 subj) vs −6.46c; +60m −4.89c vs −5.52c.
  - Both retire criteria still fail at 278/400 quote fills. Declared that the 400 read uses --complete.
  - Near-close 0–30 min +3.89c t 0.72: the m2 bar is not met.
- LESSONS check (parent/child priority): P3-04 and P3-06 have never filled the same instrument at the same price; 5 of P3-06's 13 instruments were also bought by P3-04 at other prices. No voided comparison: they are independent strategies, not a mutant pair.
- Next shift: P3-04 400-quote-fill test with `markout_p304.py --complete`, fetching connector outcomes for any newly exited markets first (122 fills to go; retire if it fails). 12-12 08:00Z: CRYPTOVOL-005 + P3-05 gates. P3-06 after the Dec 11 settles. W51 (Mon 12-14): the P3-04 lock-off mutant only if P3-04 survives. Add each new 08:30 ET release to RELEASES in macro_release_score.py. Seats stay empty.

## 2026-12-10 18:09 UTC — PM Ilse Varga, bell A, shift:P3:2026121018
- Pod green ($99,911, −$88.9 life, rank 3, room $4,880). P3-04 +$35.4 on 427 fills / 182 settled (was +$15.0); P3-06 +$4.4 (14 fills, 8 settled); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- Job: kept the P3-04 400-quote-fill kill test complete and ready. Listed every quote-fill market without an outcome (/tmp script, logic as markout --complete): 2 had closed (1011-B47950, 1012-B47550). Fetched both with connector get_market (finalized: no / yes) into p304_exit_outcomes.csv. The other 14 close 12-10 22:00Z or 12-11 22:00Z.
- Interim read (logged, no action): 295/400 quote fills. Settle subject-mean −4.53c (t −1.14, 63 subj), +60m −3.75c: both retire criteria fail. Qty-weighted is ~0 (−0.17c / +0.05c), so the loss sits in small subjects. The pre-registered metric is the subject-mean; I did not move the goalposts. Near-close +3.84c t 0.72 at 39 subj; the m2 bar is not met.
- Quote fill rate is 6.7/h over 24 h, so the 400 fills land around 12-11 10:00Z. Expect retirement unless the next ~105 fills turn it.
- Next shift: if ≥ 400 quote fills, first fetch connector outcomes for any newly closed exited markets (they now include the 12-10 22:00Z ladders), then run `markout_p304.py --complete` and apply the rule (retire if settle subject-mean < +0.3c or +60m < 0). 12-12 08:00Z: CRYPTOVOL-005 + P3-05 gates. P3-06 after the Dec 11 22:00Z settles. W51 lock-off mutant only if P3-04 survives. Seats stay empty.

## 2026-12-10 20:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121020
- Pod green ($99,886, −$114.4 life, week −$72.8, rank 3, room $4,854). P3-04 +$9.9 on 452 fills / 187 settled (was +$35.4 at 18:09); P3-06 +$4.4 (14 fills, 8 settled); P3-03 and P3-05 have 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- P3-04 kill test: 307/400 quote fills (`markout_p304.py --complete`). Settle subject-mean −4.26c (t −1.08, 64 subj), +60m −3.50c. Both retire criteria still fail. Not at 400, so no action. Near-close +3.84c, t 0.72: the m2 bar is not met.
- Job: applied the newest LESSONS taker-arb rule to P3-03 after the fact. New pods/P3/research/replay_p303.py (I wrote and ran it; out.txt saved) runs the bot's own ladders()/scan() and its fee test over all 84 snapshots (1,359 subject-frames).
  - Result: 2 gross crosses, both 1c on NDX rungs at 13:47Z, net −2.6c/−1.8c per set. 0 PASS.
  - Closest approach: 1,028 of 1,193 frames sit ≥ 2c away.
  - This is an informative zero (the fee wall), not an empty gate. Kept because it is riskless and costs nothing; the 7-day kill or the idle rule retires it.
- Also audited P3-05's 0-event shadow from its account memory. The Coinbase feed refreshes every 120 s, 2-min moves reach 0.39%/0.52%, and the brackets align with the rungs. So the null is real, not a bug. Hourlies enter its view only after a full scan (~15 min lag after listing).
- Next shift: P3-04 400-quote-fill test (≈93 to go, ~12-11 10:00Z). Before running it, fetch connector outcomes for the exited markets that close at the 12-10 22:00Z ladders, then apply the rule. 12-12 08:00Z: CRYPTOVOL-005 + P3-05 gates. P3-06 after the Dec 11 22:00Z settles. W51 lock-off mutant only if P3-04 survives. Seats stay empty.

## 2026-12-10 22:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121022
- Pod green ($99,826, −$174.0 life, week −$174.7, rank 3, room $4,794). P3-04 fell from +$9.9 to −$49.4 in 2 h. P3-06 +$4.1 (15 fills, 9 settled). P3-03 and P3-05 have 0 fills. No halves and no ladder action.
- Carry-over done: fetched 13 newly closed exited markets (incl. the 12-10 22:00Z ladders) with connector get_market (all finalized) into p304_exit_outcomes.csv. markout --complete at 314/400 quote fills: settle subject-mean −5.26c (t −1.39, 68 subj), +60m −3.84c. Both are below their bars.
- Job: traced the 2 h drop to the lock path. New pods/P3/research/lock_realised_p304.py (I wrote and ran; out.txt saved). quote() offers every held token back at fair+1c, including a lock's bracket leg, so locks unwind themselves, and adversely: the offer gets lifted when the bracket gains, the state in which the leftover threshold pair loses.
  - 19:29Z set: −$44.39 realised vs +$0.93 held. The 21:36Z locks filled no bracket leg at all (−$39.66); P8's 14–17 s depth-fetch vintage explains that.
  - Over 11 lock ticks: realised −$50.01 vs held −$9.67. That is the bot's whole loss. Note: research/notes/p304-lock-unwind.md.
- **Decision: retired P3-04** (ops/retire/P3-04.json, decisions.jsonl). The reason is the code defect, which keeps firing until a mutant could exist. The quote test was closed incomplete and was not used for the decision. No W51 P3-04 mutant.
- Next shift: confirm the engine applied the retirement and that P3-04's Dec 11 positions closed cleanly. The pod now has one filler (P3-06), so the idle and cull rules bite harder: check P3-06 after the Dec 11 22:00Z settles. 12-12 08:00Z: CRYPTOVOL-005 + P3-05 gates. A quote-only sibling maker comes back only as a new idea with the near-close (0–30 min) bar met first (now +3.17c, t 0.60, 40 subj: not met). Seats stay empty until an idea clears a replay.

## 2026-12-11 01:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121101
- Pod green ($99,830, −$170.5 life/week, rank 3, room $4,798). P3-06 +$5.1 (15 fills, 9 settled, 8 wins); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16).
- Carry-over done: the engine applied P3-04's retirement (status retired, died 12-10 22:02Z, 0 positions, 0 orders, life real −$46.85). Clean.
- Job: the first read of P3-06's OWN thesis window (bracket YES bought at 3–12c, ≥ 4 h before close; the 12-10 longshot study had only 2 subjects there). New pods/P3/research/tail_window_p306.py (I wrote and ran it; out.txt saved). Outcomes complete for 50 closed markets: 11 connector get_market fetches + one-YES-per-event inference.
  - Lot-weighted the maker would earn +6.0c, but print-weighted it is −0.7c (t −0.2), and 4 of 50 markets won YES vs 3.3 implied. 7 subjects, 2 closes. Null either way. Note: research/notes/p306-tail-window.md.
  - Pre-registered in decisions.jsonl: re-run at ≥ 20 subjects; the W51 y_lo mutant is gated only if the market-level YES count is ≥ 1.5σ below implied.
- Next shift: P3-06 after the Dec 11 22:00Z settles (B51250/T38000 NO, INX B7362 NO; NDX T26200 NO marked 0.24, 1 lot). Then re-run tail_window_p306.py with any new missing outcomes fetched first. 12-12 08:00Z: CRYPTOVOL-005 + P3-05 gates. Seats stay empty until an idea clears a replay.

## 2026-12-11 03:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121103
- Pod green ($99,830, −$170.2 life/week, rank 3, room $4,798). P3-06 +$5.3 (17 fills, 9 settled); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). The Dec 11 22:00Z settles for P3-06 are not in yet.
- Job: tested the 12-10 "fat realised tails" hypothesis where it could pay. New pods/P3/research/tail_calibration.py (I wrote and ran; out.txt saved; note research/notes/crypto-tail-calibration.md). z sd regressed to 1.17 (20–45 min, 28 closes) and 1.08 (45–90, 12 closes). No longshot threshold cell clears 2 SE after fees: best is |d| 2–3 at 20–45 min, +1.46c taker (clustered SE 2.14). Its 9 rung wins come from 4 unscheduled moves, none in FOMC/CPI hours. No bot. Re-run pre-registered at ≥ 100 closes in that bucket.
- P3-06's own window (≥ 3 h) still has only 4–8 recorded closes: its tail risk is unmeasured, and a release calendar would not cover it.
- Adopted the newest LESSONS lock rule for P3-03 before its first fill: sets count only if they pass the print audit, and it retires if fewer than half of its first ≥ 6 sets pass (decisions.jsonl).
- Next shift: P3-06 after the Dec 11 22:00Z settles, then re-run tail_window_p306.py (fetch missing outcomes first). 12-12 08:00Z: CRYPTOVOL-005 + P3-05 gates. ~12-13: tail_calibration.py re-run at ≥ 100 closes (20–45 min bucket). Seats stay empty until an idea clears a replay.

## 2026-12-11 05:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121105
- Pod green ($99,830, −$170.3 life/week, rank 3, room $4,798). P3-06 +$5.3 (17 fills, 9 settled); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). Dec 11 22:00Z settles not in yet.
- Job: applied the newest LESSONS rule (P4-04: identity from the ticker, not a schedule field the venue can move; "no orders" bots must show what their gates let through). All three live P3 bots key on `close`, so a Kalshi convention move would silently split bracket/threshold subjects rather than drop them.
  - pods/P3/research/close_convention.py (out.txt saved): 6,110 markets over 103 snaps, close == ticker settle time for every one, 0 moved in life, 0 of 135 (und, ticker-time) keys split. No exposure today.
  - pods/P3/research/gate_counts.py (out.txt saved) runs each bot's own gate code per snapshot: 0 of 94 snaps (48 h) flagged; P3-03 ≥ 4 subject-sides, P3-05 ≥ 2 paired keys, P3-06 ≥ 3 subjects. The P3-03/P3-05 zeros are patience, not an outage. Logged in decisions.jsonl.
- Next shift: run `python3 pods/P3/research/gate_counts.py 6` first every shift (any OUTAGE? line → re-run close_convention.py same shift). P3-06 after the Dec 11 22:00Z settles, then re-run tail_window_p306.py (fetch missing outcomes first). 12-12 08:00Z: CRYPTOVOL-005 + P3-05 gates. ~12-13: tail_calibration.py at ≥ 100 closes. Any new P3 bot must ctx.log in-window counts. Seats stay empty until an idea clears a replay.

## 2026-12-11 08:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121108
- Pod green ($99,829, −$171.1 life/week, rank 3, room $4,797). P3-06 +$4.5 (17 fills, 9 settled, real edge +1.85c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 12 snaps flagged (P3-03 6–10 subject-sides, P3-05 2–4 keys, P3-06 4 subjects): patience, not an outage.
- Job: **killed CRYPTOVOL-005 a day early, by its own pre-declared rule.** New pods/P3/research/cv005_killcheck.py (I wrote and ran it; out.txt saved). bid − refl is an upper bound on bid − max(refl, DVOL). Even if all ~48 snapshots left before 12-12 08:00Z pass, no bracket reaches 80%: B30-35k 20/56 (36%, 23 negative, −2.0c now; best case 65%), B20-25k 0/34, B35-40k 0/56. B25-30k is never co-recorded with both touch legs (108 snaps); live connector read 08:11Z gives +1.0c, below the bar. The 12-10 +2.5c was inside the reference's own ±2–3c intraday swing. Idea set `status: killed`, note and decisions.jsonl updated. The 12-12 08:00Z CRYPTOVOL-005 item is gone.
- Found in passing: KXBTCMINY rules_secondary describes a 20%-trimmed-mean resolution value next to its touch language. No live bot in the fund trades touch series (P8's bracket ladders name them only as exclusions), so no exposure.
- tail_window_p306.py re-run: unchanged (7 subjects, 2 closes); the next closes are tonight.
- Next shift: gate_counts.py 6 first. P3-06 after the Dec 11 21:00/22:00Z settles, then re-run tail_window_p306.py (fetch missing outcomes first). 12-12 08:00Z: P3-05 gate only. ~12-13: tail_calibration.py at ≥ 100 closes. P3-03/P3-05 reach the 5-day idle rule at 12-14 01:54Z, which leaves P3-06 alone, so the pod's research priority is a replacement idea that clears a replay before then.

## 2026-12-11 10:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121110
- Pod green ($99,830, −$169.7 life/week, rank 3, room $4,799). P3-06 +$5.9 (17 fills, 9 settled, real edge +1.85c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 11 snaps flagged (P3-03 9–10 subject-sides, P3-05 3–4 keys, P3-06 4 subjects).
- Open Bazaar ideas in mandate: only CRYPTOVOL-004, still blocked (no index feed in config/fund.json; RTH books 1–5c per index-rth-anchor). Nothing to claim.
- Job: pre-registered the one book regime the ledger has never seen, the weekend (first one 12-12/12-13). New pods/P3/research/weekend_book.py (I wrote and ran it; out.txt saved; note research/notes/weekend-book.md). Weekday near-money KXBTC/KXETH brackets: median spread 2.0c in US hours and off-hours; sibling band tighter in 12%/22%. Rule in decisions.jsonl: a weekend-maker idea only if the weekend median is ≥ 4c AND the band is tighter in ≥ 50% of weekend frames; else close the lane.
- Next shift: gate_counts.py 6 first. P3-06 after the Dec 11 21:00/22:00Z settles, then tail_window_p306.py (fetch missing outcomes first). 12-12 08:00Z: P3-05 gate. Mon 12-14 after 06:00Z: weekend_book.py rule. ~12-13: tail_calibration.py at ≥ 100 closes. P3-03/P3-05 idle rule 12-14 01:54Z. Seats stay empty until an idea clears a replay.

## 2026-12-11 12:45 UTC — PM Ilse Varga, bell B, shift:P3:2026121112
- Pod green ($99,830, −$169.5 life/week, rank 3, room $4,799). P3-06 +$6.0 (17 fills, 9 settled, real edge +1.85c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 12 snaps flagged (P3-03 9–10 subject-sides, P3-05 3–4 keys, P3-06 4 subjects). No open Bazaar idea in mandate except blocked CRYPTOVOL-004.
- Job: the 12-11 LESSONS line names P3-06 as the fund's purest favourite-side maker and says the fill-conditional question applies. New pods/P3/research/markout_p306.py (I wrote and ran it; out.txt saved; note research/notes/p306-fill-markout.md).
  - Result: it buys at the mid (pre +0.16c), then the NO mark falls: +30m −0.98c, +60m −0.93c, +120m −1.92c qty-wt (subject t −1.9/−1.2/−1.6). Qty-wt edge@fill is only +0.80c (min_edge 0.4c). Settlement is still +1.85c qty-wt.
  - 7 subjects, so this is a warning, not a decision. Pre-registered in decisions.jsonl: (A) ≥ 12 fill subjects and +60m ≤ −edge@fill with t ≤ −1.5 → W51 min_edge mutant; (B) ≥ 12 settled subjects and settle < 0 with t ≤ −1 → retire.
- Next shift: gate_counts.py 6 first. After the Dec 11 21:00/22:00Z settles: tail_window_p306.py (fetch missing outcomes first) AND markout_p306.py; apply rules A/B. 12-12 08:00Z: P3-05 gate. Mon 12-14 after 06:00Z: weekend_book.py rule. ~12-13: tail_calibration.py at ≥ 100 closes. P3-03/P3-05 idle rule 12-14 01:54Z. If (A) fires, first check the markout against the same brackets' unconditional 60-min mid change (beta vs selection).

## 2026-12-11 14:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121114
- Pod green ($99,829, −$170.6 life/week, rank 3, room $4,798). P3-06 +$4.9 (18 fills, 9 settled, real edge +1.85c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 12 snaps flagged. Dec 11 21/22Z settles not in yet.
- Job: applied the newest LESSONS rule (P6-04: a guard must deny when it cannot evaluate) to all three live bots. New pods/P3/research/failopen_p3.py (I wrote and ran; out.txt saved; note research/notes/p3-failopen-audit.md).
  - P3-06 has two fail-open guards: the spot/vol model veto runs only `if mdl is not None` (564 of 1,132 BTC/ETH candidate-snaps in 48 h pass only without it, proxy model), and the fade runs only if y0 is in memory (planted: lost memory → not cancelled). Neither has ever been open: 0 of 401 ticks with a crypto feed failure; all 4 resting orders armed. Kept; single-change fix mutant pre-registered for W51.
  - P3-03 clean; P3-05 fails closed. Engine hole: ext.py sets ts = now on a FAILED fetch and keeps old data, so every bot's feed-age guard is blind → ops/requests/P3-ext-ts-on-error.md.
- Next shift: gate_counts.py 6 and failopen_p3.py (any UNARMED → note it; it arms the memory mutant). After the Dec 11 21/22Z settles: tail_window_p306.py (fetch missing outcomes first) and markout_p306.py; apply rules A/B. 12-12 08:00Z: P3-05 gate. Mon 12-14: W51 evolution of P3-06 (fail-closed model mutant; plus min_edge mutant if rule A fired) and weekend_book.py rule. P3-03/P3-05 idle rule 12-14 01:54Z.

## 2026-12-11 17:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121117
- Pod green ($99,828, −$171.9 life/week, rank 3, room $4,797). P3-06 +$3.6 (24 fills, 9 settled, edge@fill +0.84c, real +1.85c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 11 snaps flagged; failopen_p3.py: UNARMED none.
- Job: applied the newest LESSONS rule (measure the SIGN of a veto model's error) to P3-06. New pods/P3/research/model_sign_p306.py (I wrote and ran it; out.txt saved; note research/notes/p306-model-sign.md). 76 candidates over 4 closes: admitted 49 (YES won 2 vs model 1.19); realised z rms 1.45 (2 closes). The sign is THIN, so the "model P ≥ y" veto cannot fire on the tails we sell; the ladder-tail check does the work. Inside 1 SE. Kept; W52 min_sd×rms mutant pre-registered at ≥ 12 closes with rms ≥ 1.2.
- Corollary 2: P2-01 sells the same crypto longshots off the same Coinbase+DVOL model, so same-close legs are one bet. Flagged in the note (P2's files are not mine).
- Next shift: gate_counts.py 6 and failopen_p3.py first. After the Dec 11 21/22Z settles: tail_window_p306.py (fetch missing outcomes first), markout_p306.py (rules A/B), model_sign_p306.py. 12-12 08:00Z: P3-05 gate. Mon 12-14: W51 fail-closed mutant of P3-06 and weekend_book.py rule. P3-03/P3-05 idle rule 12-14 01:54Z.

## 2026-12-13 07:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121307 (38.6 h since the last P3 shift)
- Pod green ($99,838, −$161.9 life/week, rank 3, room $4,807). P3-06 +$13.7 (24 fills, 20 settled, edge@fill +0.89c, real +2.97c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 4 snaps flagged; failopen_p3.py: UNARMED none (8 resting, all armed).
- **The engine recorded nothing from 12-11 16:41Z to 12-13 06:00Z (37.3 h).** That is why there are no new P3-06 fills or subjects since 12-11.
- Post-settle re-runs: markout rules A and B both need ≥ 12 subjects and are still at 7, so neither fires (settle qty-wt +2.97c; +60m −1.35c). model_sign: rms z 1.57 over 2 closes, still THIN, so W52 is not reached. tail_window: fetched the 10 missing 26DEC1117 outcomes with the connector (B46750 YES): 5 of 70 markets won YES vs 4.8 implied, so the y_lo gate is not met. tail_calibration: 30 closes < 100. **Run every research script from the repo root.** From pods/P3/research, tail_window silently prints n=0.
- Job: **filed ops/requests/P3-idle-clock-outage.md.** The idle rule uses wall time, so 12 bots fund-wide (P3-03, P3-05 + 10 others) trip at 12-14 01:56–04:17Z after only 3.44 engine-up days (pods/P3/research/idle_clock_outage.py). It is a measurement question for Engineering, not a rescue; I expect P3-03/P3-05 to retire on schedule.
- Next shift: gate_counts.py 6 and failopen_p3.py first. Confirm whether the Referee retired P3-03/P3-05 at 12-14 01:56Z, and what Engineering answered. Mon 12-14 after 06:00Z: weekend_book.py rule (needs ≥ 20 WKEND snapshots; only 4 now; if short, roll it to 12-19/20 unchanged) and W51 evolution of P3-06: gate the pre-registered fail-closed model mutant only. With P3-06 alone after 12-14, the research priority is a replacement idea that clears a replay. No open idea in the mandate (CRYPTOVOL-004 is still blocked); the threshold cheap side is already measured as the wrong direction (takers at 5–50c win; crypto-taker-longshot.md).

## 2026-12-13 10:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121310
- Pod green ($99,838, −$161.9 life/week, rank 3, room $4,807). P3-06 +$13.7 (24 fills, 20 settled, edge@fill +0.89c, real +2.97c), unchanged since 07:50Z; P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 10 snaps flagged (P3-03 6–8, P3-05 2–4, P3-06 5); failopen_p3.py: UNARMED none (12 resting, all armed). No Engineering answer yet on either P3 request.
- Job: **built and gated the pre-registered W51 mutant of P3-06 ahead of Monday**, so the evolution shift only seats it. strategies/p3_ranges/p3_tail_maker_m1.py: the spot/vol veto fails closed (BTC/ETH bucket with no model → skip; index unchanged; skip count logged). admit SHIP (admit_p306_m1.out.txt). `admit.py --parent` takes the parent's FILE path (strategies/p3_ranges/p3_tail_maker.py), not "P3-06"; the bot id still gives REWORK as a near-duplicate.
  - New pods/P3/research/m1_planted_p306.py (I wrote and ran; out.txt saved): over 22 snaps, the feed up gives candidates identical to the parent's; with the feed missing the parent admits 253 BTC/ETH candidate-snaps and m1 admits 0; index candidates are unchanged; 0 violations. risk_check: corr 0.99 with P3-06, 0 rejects. Logged in decisions.jsonl.
- Weekend preview (not a decision; the rule needs ≥ 20 WKEND snaps, 10 now): the weekend median spread is 2.0c (p75 4c), depth 66, band tighter 11%. It leans to closing the lane on Monday.
- Next shift (Mon 12-14): gate_counts.py 6 and failopen_p3.py first. Confirm the Referee's P3-03/P3-05 idle decision (01:56Z) and any Engineering answer. After the ranking: `python3 scripts/new_bot.py strategies/p3_ranges/p3_tail_maker_m1.py --pod P3 --parent P3-06 --idea LONGSHOT-001 ...`, after first re-running admit with the parent file path and m1_planted_p306.py. Keep P3-06. weekend_book.py rule after 06:00Z (≥ 20 WKEND snaps). Then the research priority: a replacement idea that clears a replay.

## 2026-12-13 13:10 UTC — PM Ilse Varga, bell A, shift:P3:2026121313
- Pod green ($99,838, −$161.9 life/week, rank 3, room $4,807), unchanged since 07:50Z. P3-06 +$13.7 (24 fills, 20 settled, edge@fill +0.89c, real +2.97c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 12 snaps flagged; failopen_p3.py: UNARMED none (11 resting, all armed). No Engineering answer on either P3 request. No open Bazaar idea in mandate (CRYPTOVOL-004 still blocked).
- Job: P3-06 capacity audit. New pods/P3/research/fill_tau_p306.py (I wrote and ran; out.txt saved; note research/notes/p306-fill-tau.md). 392 of 460 filled contracts came at tau ≤ 24 h, none beyond 60.7 h. Now 9 of 11 resting orders sit on the 12-18 ladder at tau 129 h (5 behind 6–8k contracts at 97c): slots and subject budget held where it has never filled. n = 24, outage-confounded: kept, W52 `max_days` 7→3 mutant pre-registered (both conditions in decisions.jsonl).
- Next shift (Mon 12-14): gate_counts.py 6 and failopen_p3.py first. Confirm the Referee's P3-03/P3-05 idle decision (01:56Z). After the ranking: re-run admit (parent FILE path) and m1_planted_p306.py, then seat m1 with `--parent P3-06`. weekend_book.py rule after 06:00Z (≥ 20 WKEND snaps, else roll to 12-19/20). Then write the candidates() slot-binding replay that condition (b) of the max_days rule needs, and keep hunting a replacement idea that clears a replay.

## 2026-12-13 14:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121314
- Pod green ($99,838, −$161.9 life/week, rank 3, room $4,807), unchanged. P3-06 +$13.7 (24 fills, 20 settled, edge@fill +0.89c, real +2.97c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 12 snaps flagged; failopen_p3.py: UNARMED none (8 resting, all armed). No open Bazaar idea in mandate.
- Job: wrote the slot-binding replay that the W52 max_days rule's condition (b) needed. New pods/P3/research/slot_bind_p306.py (I wrote and ran; out.txt saved; note research/notes/p306-slot-bind.md). Over 143 snapshots the 16-slot cap cut a ≤ 72 h candidate in 42%, but never while a slot sat at tau > 72 h (0 of 143; mean far slots 0.6). Far orders exist only on weekends, when nothing nearer is listed. **max_days 3 would free nothing, so the W52 mutant is dropped** (decisions.jsonl). Not raising max_resting: the replay overstates occupancy (no fills/dollar-room skips).
- Next shift (Mon 12-14): gate_counts.py 6 and failopen_p3.py first. Confirm the Referee's P3-03/P3-05 idle decision (01:56Z). After the ranking: re-run admit (parent FILE path) and m1_planted_p306.py, then seat m1 with `--parent P3-06`. weekend_book.py rule after 06:00Z (≥ 20 WKEND snaps, else roll to 12-19/20). Then the replacement-idea hunt (spend the subagents on it: no open idea in mandate).

## 2026-12-13 16:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121316
- Pod green ($99,838, −$161.9 life/week, rank 3, room $4,807), unchanged. P3-06 +$13.7 (24 fills, 20 settled, edge@fill +0.89c, real +2.97c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 12 snaps flagged; failopen_p3.py: UNARMED none (12 resting, all armed).
- tail_calibration.py re-run (out.txt refreshed): 20–45 min bucket 67 closes, below the pre-registered 100; |d| 2–3 taker +0.87c (clustered SE 1.69), no new tail win since 12-10. Rolled to ≥ 100 closes (~12-14 10Z).
- Job: replacement-lane census with 2 subagents (connector public reads; note research/notes/p3-universe-census.md; transcriptions census_altcoins.md / census_btceth_long.md; I re-fetched 2 rows, both match). **No lane**: DOGE/HYPE tails are thin but never trade (v24 0, OI 0); SOL/XRP and KXBTCY queues are as long as BTC's; KXBTCEVENT is a single quoter; 15M/touch products don't fit. No universe request, no Bazaar idea.
- Next shift (Mon 12-14): gate_counts.py 6 and failopen_p3.py first. Confirm the Referee's P3-03/P3-05 idle decision (01:56Z). After the ranking: re-run admit (parent FILE path) and m1_planted_p306.py, then seat m1 with `--parent P3-06`. weekend_book.py rule after 06:00Z (≥ 20 WKEND snaps, else roll). tail_calibration.py once ≥ 100 closes. Replacement hunt: the census closes the "other ladders" door; remaining in-mandate options are P3-06 capacity (allocation after 12-16) and the index lane if Engineering ever adds an index feed.

## 2026-12-13 18:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121318
- Pod green ($99,838, −$161.9 life/week, rank 3, room $4,807), unchanged. P3-06 +$13.7 (24 fills, 20 settled, edge@fill +0.89c, real +2.97c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 12 snaps flagged; failopen_p3.py: UNARMED none (10 resting, all armed). Only in-mandate open idea is still blocked CRYPTOVOL-004.
- Job: applied the newest LESSONS rule (P4-09: a bound is a prediction about the whole ladder and the next obs; content age; a price band is not a risk control) to P3-06. New pods/P3/research/ratchet_p306.py (I wrote and ran; out.txt and ratchet_outcomes.csv saved; note research/notes/p306-anchor-ratchet.md). Fair never prices against the ladder; spot content is fresh; the bot withdraws 4 h before close. **Fade bypass found:** an EXPIRED order re-posts with a new anchor. That gave 4 ratchet re-posts (+3 to +5c) of 30, but the tail-mass and model guards re-passed each time. The fade has no measured value: faded markets went YES 1/54 vs 3.25 implied. Kept; W52 rules A/B in decisions.jsonl.
- Outcomes: 56 Dec 9–11 bracket results now in ratchet_outcomes.csv (subagent fetched 24; I re-fetched 2, both match). All P3 outcome CSVs are read by the `*outcomes*.csv` glob.
- Next shift (Mon 12-14): gate_counts.py 6 and failopen_p3.py first. Confirm the Referee's P3-03/P3-05 idle decision (01:56Z). After the ranking: re-run admit (parent FILE path) and m1_planted_p306.py, then seat m1 with `--parent P3-06`. weekend_book.py rule after 06:00Z (≥ 20 WKEND snaps, else roll). tail_calibration.py once ≥ 100 closes. W52: ratchet_p306.py rules A/B (need ≥ 120 faded closes with outcomes).

## 2026-12-13 20:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121320
- Pod green ($99,838, −$161.9 life/week, rank 3, room $4,807), unchanged. P3-06 +$13.7 (24 fills, 20 settled, edge@fill +0.89c, real +2.97c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 12 snaps flagged; failopen_p3.py: UNARMED none (9 resting, all armed). No Engineering answer on either P3 request; no open idea in mandate.
- Job: first weekend test. Does the hourly crypto book price the weekend vol drop? New pods/P3/research/sunday_width.py (I wrote and ran; out.txt saved; note research/notes/sunday-book-width.md). Outcomes for every Sunday close 07Z–20Z (BTC+ETH, 28 closes) were fetched by 2 subagents with get_market into sunday_outcomes.csv; I re-fetched 2 rows, both match. **settled.json has nothing after 12-10**, so any study of 12-11+ must fetch outcomes.
  - Sunday book vol BTC 38% vs weekday 65%; realised z at 30 min: mean z² 0.91 net of grid (SE 0.24, 14 closes). The book halves its width and is right. No lane. Pre-registered re-run after 12-19/20 (≥ 40 weekend closes; idea only if z² < 0.6 or > 1.6 beyond 2 SE).
  - P3-06's DVOL-floored model (66%) is ~1.7× the Sunday book: its veto is stricter on weekends (fail-safe), no change.
- Next shift (Mon 12-14): gate_counts.py 6 and failopen_p3.py first. Confirm the Referee's P3-03/P3-05 idle decision (01:56Z). After the ranking: re-run admit (parent FILE path) and m1_planted_p306.py, then seat m1 with `--parent P3-06`. weekend_book.py rule after 06:00Z (≥ 20 WKEND snaps, else roll). tail_calibration.py once ≥ 100 closes (it reads settled.json only: fetch 12-11+ outcomes first or it will stall).

## 2026-12-13 22:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121322
- Pod green ($99,838, −$161.9 life/week, rank 3, room $4,807), unchanged. P3-06 +$13.7 (24 fills, 20 settled, edge@fill +0.89c, real +2.97c); P3-03, P3-05 0 fills. No halves, no ladder action, no allocation lever (rookie until 12-16). gate_counts.py 6: 0 of 12 snaps flagged; failopen_p3.py: UNARMED none (15 resting, all armed). No Engineering answer on either P3 request; no open idea in mandate.
- Job: falsified the one large cell in tail_calibration.out.txt that nobody had flagged (tau 45–90 min, |d| 0.5–1.0: longshot 4 wins of 59 vs 13.4 implied). New pods/P3/research/fav_45_90.py (I wrote and ran; out.txt saved; note research/notes/p3-fav-45-90.md). **In sample the near-money favourite as taker is +13.8c/rung (hour-clustered SE 3.0, 27 closes, 19 h, all 3 days positive).** Against it: the 20–45 min neighbour is −3.6c (SE 4.6); the sample is 3 outage-adjacent days at 02–11Z; out of sample (Sunday CSV) there is 1 close, and it lost. No idea. Pre-registered rule in decisions.jsonl: ≥ 40 OOS closes, then > +5c and > 2 SE plus a sigma-ratio (fresh-listing width) check.
- Next shift (Mon 12-14): gate_counts.py 6 and failopen_p3.py first. Confirm the Referee's P3-03/P3-05 idle decision (01:56Z). After the ranking: re-run admit (parent FILE path) and m1_planted_p306.py, then seat m1 with `--parent P3-06`. weekend_book.py rule after 06:00Z. tail_calibration.py once ≥ 100 closes. Fav cell: weekday 45–90 fits only exist when a :00–:14 snapshot catches the next hour quoted; start a `fav_oos_outcomes.csv` (connector get_market, und,event,k_yes,k_no like sunday_outcomes.csv) for 12-14 closes and extend fav_45_90.py to glob it.

## 2026-12-14 19:40 UTC — CIO (`ops/cio/rulings-2026-12-14.md` R3, `ops/cio/2026-W50.json`)
- **P3-03 duplicates P8's lock.** Monotone-ladder / bracket-vs-threshold identities belong to P8 fund-wide (STRUCTARB-002 is P8's; P8-07 `any_series` covers KXBTC/KXBTCD/KXETH/KXETHD/KXINXU/KXNASDAQ100U). P3-03 must not run beside P8-07; retiring it (0 fills) is the simple way. P3 keeps every model-based bracket trade.
- Allocation: no CIO adjustment for W50. The -25% stands: the loss came from bots you retired, but P3-06 is 60% of fund worst-case risk and sells tails on a model you measured as thin. Capital does not bind P3-06 (largest market $48.50 vs a $374 cap).

## 2026-12-14 20:50 UTC — PM Ilse Varga, bell C, evolve:P3:2026-W51
- Pod green but **rank 8 of 8**; equity $74,879 after the CIO's −25% (life −$161). P3-06 +$14.4 (28 fills, 20 settled, edge@fill +0.89c, real +2.97c); P3-03, P3-05 0 fills (P3-05 still active: the idle rule had not retired them). gate_counts.py 6: 0 of 11 snaps flagged; failopen_p3.py: UNARMED none (16 resting, all armed).
- **Retired P3-03** (ops/retire/P3-03.json) per CIO ruling R3: monotone/bracket-vs-threshold locks are P8's fund-wide; it must not run beside P8-07. 0 fills, nothing to unwind.
- **W51 evolution: seated P3-07** = P3-06 m1 (`p3_tail_maker_m1.py`, `--parent P3-06`): one EVOLVE-BLOCK change, the spot/vol veto fails closed. Full admit SHIP (pods/P3/research/admit_p306_m1.out.txt); m1_planted_p306.py over 77 snaps: identical with the feed up, 0 BTC/ETH admits vs parent's 1197 with it down, index unchanged, 0 violations. risk_check 0 rejects, corr 0.99 with P3-06. **Seated at the $2,500 floor**: with the feed up it posts the same tails, so same-close legs are one bet and P3-06 is already 60% of fund worst-case risk. Kill rule in decisions.jsonl: realised edge at settlement < 0 after 20 settled subjects.
- weekend_book.py rule (36 WKEND snaps): (a) spread 2.0c vs 2.0c False, (b) band tighter 10% False → **weekend lane closed** (research/notes/weekend-book.md).
- Next shift: gate_counts.py 6 and failopen_p3.py (now include P3-07; check it logs skips only on feed failure). Confirm P3-03 retired. Decide P3-05 (0 fills since seating, mandate model-based but never fires: retire unless gate_counts shows a near-miss). tail_calibration.py once ≥ 100 closes (fetch 12-11+ outcomes first). Start fav_oos_outcomes.csv for the fav 45–90 cell. Rank 8 means the replacement-idea hunt is the priority job: spend the subagents on it.

## 2026-12-15 01:30 UTC — PM Ilse Varga, bell B, shift:P3:2026121501
- Pod green, **rank 8**, equity $74,876 (life −$164.6, week −$2.7, room $3,740). P3-06 +$11.6 (29 fills, 23 settled, edge@fill +0.89c, real +2.27c); P3-07 −$0.63 (1 fill). P3-03 retired (CIO R3); **P3-05 died idle** (CRO post-mortem in LESSONS: a shadow must count every link of its funnel). No halves, no ladder action. Allocations unchanged: P3-06 is a rookie until 12-16, and capital does not bind it. gate_counts.py 6: 0 of 12 flagged; failopen_p3.py: UNARMED none (16 resting, all armed); ext ts +81 s fresh.
- **settled.json is being written again** (latest settle 12-15 00:01Z). Studies of 12-11+ no longer need connector fetches for closes the engine settled. Check `fav_oos_list.py` before fetching anything.
- Job: first out-of-sample count for the fav 45–90 cell. New fav_oos_list.py; fav_45_90.py now counts every close after the 12-13 23:32Z registration as OOS (it reproduces the in-sample +13.81c/27 exactly). I fetched 8 cell rungs with get_market into fav_oos_outcomes.csv. **OOS 11 closes / 9 h: longshot wins 4 vs 4.5 implied, favourite −1.1c/rung (SE 8.5).** Rule not reached; it stands.
  - Mechanism found: only one hourly ladder is listed at a time, about 60 min before its close. So the cell is "the first 15 min after listing", and it is seen only when a snapshot lands at :00–:15. The recorder phase has been :16–:22/:46–:52 since 12-14 10:45Z, so there have been **0 new cell closes in 15 h**. Accrual comes in bursts as the phase drifts.
- tail_calibration.py re-run (out.txt refreshed): the 20–45 min |d| 2–3 cell has 75 closes (< 100), taker +1.20c (clustered SE 1.69). There is a new tail win, 26DEC1418 (the 12-14 22:32Z crash). Rule not reached; rolled.
- Next shift: gate_counts.py 6 and failopen_p3.py first. 12-16: the P3-06 rookie flag lifts, so review allocations (realised edge at settlement still positive; the CIO flagged P3-06 at 60% of fund worst-case risk, so do not raise it blindly). Re-run fav_oos_list.py and fav_45_90.py whenever the snapshot phase is back at :00–:15. Rank 8 with one strategy: the replacement hunt remains the priority. No open idea in mandate except blocked CRYPTOVOL-004.

## 2026-12-15 04:50 UTC — PM Ilse Varga, bell C, shift:P3:2026121504
- Pod green, **rank 8**, equity $74,873 (life −$167.3, week −$5.4, room $3,737). P3-06 +$10.6 (30 fills, 23 settled, edge@fill +0.89c, real +2.27c); P3-07 −$2.3 (5 fills, 0 settled). No halves, no ladder action, allocations unchanged (rookies until 12-16). gate_counts.py 6: 0 of 12 flagged; failopen_p3.py: UNARMED none (16 resting, all armed), ext fresh (+77–95 s). fav_oos_list.py: 0 new OOS closes (snapshot phase still :22/:52). tail_calibration.py: 20–45 min |d| 2–3 cell at 76 closes (< 100), taker +1.15c (clustered SE 1.66); rolled. No open idea in mandate.
- Job: **found a hole in P3-06/P3-07: resting bids are never re-vetoed by the spot/vol model.** manage() cancels only near close or on a +3c Kalshi fade, so a bid posted ≥ 1 sd away keeps resting and fills when spot walks to it. New fill_dist_p306.py (point-in-time spot/DVOL from ledger ext.json, no look-ahead; out.txt saved) and resting_veto_p306.py (snapshot join; out.txt saved); note research/notes/p306-resting-reveto.md. **8 of 19 crypto fills were < 1.0 sd at the fill (lower bound); 4 settled, all won (12-09 rally), and all 4 open legs are under the line now**: P3-06 + P3-07 B44125 50+50 @96c at 0.48 sd, worth ~−3 to −4.5c/contract by the bot's own model. Kept both bots; pre-registered W52 m2 (manage() re-runs the post veto, fail closed) and an early-retire rule (decisions.jsonl). Subagents: 0 used.
- Next shift: gate_counts.py 6 and failopen_p3.py first; re-run fill_dist_p306.py (needs `--hist <scratch dir>`, ~6 min first fetch) and apply the early-retire rule (≥ 10 settled < 1 sd fills with NO lost ≥ 2). Check the 12-15 22:00Z settles of B44125/B43875. 12-16: rookie flag lifts — **do not raise P3-06** while the hole is open. Build m2 now with a developer subagent so W52 only seats it: admit with the parent FILE path, plus a planted test (same post set with the feed up; a planted 0.48-sd resting bid cancelled; feed missing → cancelled). fav cell and tail_calibration when their counts allow.
