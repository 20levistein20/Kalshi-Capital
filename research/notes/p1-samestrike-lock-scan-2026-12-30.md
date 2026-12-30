# Same-close lock scan on recorded Brent and WTI books (Quant P1, 2026-12-30, bell C)

**Question.** The CROSSTENOR-102 arb leg (YES at one rung plus NO at another, or the same strike on two tenors, pays at least $1)
was only ever tested on Kalshi's hourly history (a loss, `p1-history-rerun-brent-2026-12-27.md`), never on the ledger's own
recorded books. Does any lock exist after the taker fee?

**Pre-registered** in the docstring of `research/notes/code/p1_samestrike_lock_scan_2026-12-30.py` before it ran: Brent
(KXBRENTD/W/MON) and WTI (KXWTI/W/DIRY) markets, active, 'greater' strikes, grouped by close instant; (a) same floor on two different
series, (b) nested rungs of one series (YES lo + NO hi). Profit = 1 - ask_yes - ask_no - fee - fee, fee = ceil-cent of 0.07 p (1-p);
a lock needs both asks and at least 1 contract displayed. Frames: all 471 recorded 30-minute frames, 2026-12-19 23:36Z to 12-30
00:20Z. One run, no variants, no band chosen after looking.

**Result (`...-lock-scan-2026-12-30.out.txt`).** 0 locks.
- Same-strike pairs seen: 1,310 (all KXBRENTMON vs KXBRENTW; there are no same-strike WTI pairs, and D never shares a strike with W or MON). Best net -1c. Gross overround (ask+ask-1) mean 2.5c, median 3.0c: the two tenors' books agree to within the spread, and the cost of crossing both is about 3c plus 2c of fee.
- Nested pairs seen: 89,655. Best net -2c (displayed size >= 1), -1c if size is ignored (one frame, YES ask size 0.01). No pair had a negative gross overround with size.
- Independent re-derivation: a subagent wrote its own scan from the pre-registration blind (did not open my script) and got the same counts: 471 frames, 1,310 same-strike candidates, 0 positive, best -1c; 89,655 nested, 0 positive, best -2c eligible.

**Reading.** On recorded 30-minute books the identity-lock leg of CROSSTENOR-102 has no trade: the sum of asks never goes under $1 after fees, in 11 days and ~90k pairs. The ladders are internally coherent to the tick; Brent MON and W price the same print the same way (12-30 00:49Z: 89.99 YES 0.09/0.11 vs 0.07/0.09, one tick of disagreement, locked by the fee).
So the P1 mandate's "cross-tenor coherence" edge is not in the identity; any cross-tenor bot has to be a model bet (a fair), and those lose or are luck on history.

**Limits.** 30-minute frames only: a lock that lives for minutes would be missed; the near-close two-minute frames (3 h before close, 4 days on file) were not scanned and are partial. Many same-strike observations are one standing quote repeated across frames (8 distinct pairs), so n for (a) is small. Size is the top of book only.
**Not claimed:** any edge. **Next:** re-run on `panel.frames(fine=True)` after the 12-31 22:00Z triple close (D, W and MON all close together) if anyone wants the last-3-hours answer; the prior is a null.
