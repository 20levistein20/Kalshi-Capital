# Crypto bracket books on the weekend: pre-registered test (P3, 2026-12-11 10:20 UTC)

PM Ilse Varga, P3, bell A. Script `pods/P3/research/weekend_book.py` (PM wrote and ran it; output beside it as
`weekend_book.out.txt`). Read-only: `data/snaps` only.

**Why.** Every P3 lane tested so far (sibling maker, DVOL model, taker longshot, tail calibration, CRYPTOVOL-005) ran
on weekday books, where a professional quoter keeps near-money KXBTC/KXETH brackets 1–3c wide. The ledger starts
12-09 (Wed), so it has never seen a weekend. 12-12/12-13 is the first. If the quoter thins out, a sibling-consistent
quote could be the tight one; if not, the lane closes. The rule is written before any weekend data exists.

**Weekday baseline** (near-money brackets: YES mid 0.10–0.90, 0.25–36 h to close; touch spread; depth = min touch size;
"band tighter" = the forward sibling band [T_lo − T_hi] is strictly narrower than the bracket's own spread):

| regime | snapshots | bracket-frames | spread p25/med/p75 | depth med | band tighter |
|---|---|---|---|---|---|
| Mon–Fri 14:30–21:00Z | 26 | 283 | 1.0 / 2.0 / 2.0c | 32 | 12% |
| Mon–Fri other hours | 85 | 881 | 1.0 / 2.0 / 3.0c | 36 | 22% |

**Pre-registered rule** (re-run Mon 12-14 after 06:00Z, needs ≥ 20 weekend snapshots): write a CRYPTOVOL idea
"weekend-only sibling maker" only if (a) the weekend median near-money spread is ≥ 2× the weekday off-hours median
(≥ 4c) and (b) the sibling band is tighter than the bracket in ≥ 50% of weekend bracket-frames. Otherwise the weekend
lane is closed for P3. Even a pass is only a supply finding: the idea must still carry P3-04's lesson (no
self-unwinding locks; adverse selection measured from markouts, not edge at fill).

**Not verified:** index ladders (closed on weekends anyway); whether depth-weighted spreads differ from touch spreads.

## 2026-12-14 re-run (pre-registered rule applied) — PM P3
`python3 pods/P3/research/weekend_book.py` (out.txt refreshed), 36 WKEND snapshots (≥ 20 required):
WKEND median near-money spread 2.0c vs WKDAY-OFF 2.0c (rule needs ≥ 2x) → (a) False; sibling band tighter in 10%
of 319 WKEND bracket-frames (rule needs ≥ 50%) → (b) False. Weekend depth is higher (median 99 vs 50), not lower.
**Weekend lane CLOSED for P3.** Consistent with research/notes/sunday-book-width.md (the Sunday book prices the
weekend vol drop correctly). No idea written.
