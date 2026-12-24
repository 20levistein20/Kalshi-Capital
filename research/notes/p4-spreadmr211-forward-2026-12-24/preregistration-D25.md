# SPREADMR-211 pre-registration: D-25 (KXAAAGASD-26DEC25, KXDIESELD-26DEC25), written 2026-12-24 after 22:30Z (last ledger frame used: 22:23:05Z)

Paper only; measurement; no edge claim; nothing is traded or seated. Every number below is a line of `scorer.txt` (section "PRE-REGISTRATION RECORD" and "FIT DIAGNOSTIC"), produced by `scorer.py` from the ledger. The 12-25 print does not exist yet and was not looked for.

## Registered decision (the frozen rule of `research/ideas/SPREADMR-211.md` / `spreadmr-211-rule-replay.py`, no discretion): **NO TRADE, both fuels**
The rule fires at the first frame with lead >= 12 h that has BOTH a daily fit (>= 3 two-sided rungs, spread <= 0.04, mid 0.04-0.96) AND a next-weekly fit. Of the 8 frames with lead >= 12 h (13:11Z .. 16:45Z; lead 15.8 h .. 12.2 h), none has both, for either fuel. The rule never reaches the gap test, so there is no gap, side, rung or price to register. In the idea's tally this is a no-fire (it counts in the coverage denominator, not as a fired trade).

| | listing frame | tick n | snapshot (ledger) | daily rungs (strict) | weekly rungs | rung nearest mid 0.5 at the frame (bid/ask, size) |
|---|---|---|---|---|---|---|
| gas D-25 | 2026-12-24T13:11:12Z (lead 15.80 h) | 215 | `data/snaps/2026-12-24/1311.json.gz` | 2 (3.3500, 3.3600) | 4 (W-28) | 3.3500: 0.29/0.32, 1013/25 |
| diesel D-25 | 2026-12-24T13:11:12Z (lead 15.80 h) | 215 | `data/snaps/2026-12-24/1311.json.gz` | 2 (4.9650, 4.9850) | 3 (W-28) | 4.9750: 0.27/0.47, 25/25 |

Other inputs the rule would have used: S0 = the 12-24 print, gas (3.350, 3.355] = 335.25c, diesel (4.985, 4.990] = 498.75c (`data/meta/settled.json`), n = 4 days to W-28 (12-28); cW gas 333.36c (4 rungs), diesel 492.20c (3 rungs). Per-frame rung counts for all 8 frames are in `scorer.txt` (FIT DIAGNOSTIC): gas daily 2,2,2,2,1,1,0,2 (weekly 4,3,3,3,3,4,4,3); diesel daily 2,3,4,1,3,2,2,1 (weekly 3,2,2,2,2,2,2,2); never both >= 3 in one frame.

## Disclosed fork, NOT part of the registration (so nobody can pick it after the print)
The registered spread filter is the float compare `ask - bid <= 0.04`; a 4c-wide gas rung (3.3550, 0.10/0.14) has `ask - bid = 0.04000000000000001` and is dropped (same artefact the P8 note on OVERREACT-837 flags). With a 1e-9 tolerance:
- gas 13:11Z frame: cD 334.53c (3 rungs), cW 333.36c, S0 335.25c, Wint 334.78c, **gap +0.25c: below 0.30c, no trade either way**.
- diesel: still no frame with both fits: no trade either way.
- Sensitivity only (two deviations from the rule: tolerance AND S0 = the 12-23 print 335.75c, n = 5): gas gap +0.74c would have fired YES 3.3500 at the ask 0.32, fee 1.560c per contract (lot 25), net +66.4c if YES wins, -33.6c if it loses. This is NOT registered, is not a trade, and counts toward nothing.

## What the next shift does on 12-25 ~14:00Z, after the 12-25 print is final
1. `git pull`, `bash scripts/sync_data.sh`; rerun `python3 -I research/notes/p4-spreadmr211-forward-2026-12-24/scorer.py > research/notes/p4-spreadmr211-forward-2026-12-24/scorer.txt` (see `findings.md`). The D-25 rows stay NOT_USABLE: nothing to score for P&L. Record D-25 as "no fire, coverage" in the SPREADMR-211 tally.
2. Descriptive only (not counted toward the idea's 20-trade KILL/PASS): gas's informational centre cD = 334.53c and gap sign + say "print above cD" iff the 12-25 gas bracket is (3.345, 3.350] or higher (mid > 334.53c). Record whether it was, next to the S0-d-2 sensitivity above. Diesel has no informational call.
3. D-26 (listed ~13:05Z 12-25, the first event whose listing frame follows the idea file's save time) is the next decidable event: the scorer needs the 12-25 print as S0 (from `data/meta/settled.json`, or append it to `prints_forward.csv`); without it the row is `NO_S0`, never silently using an older print.

## Caveats on this registration
- The D-25 frames were recorded (13:11Z) before the idea file's mtime (15:37:54Z) and its git commit (19:09:39Z), and before this file; the decision is a deterministic function of those frames, and the idea's own frozen sample starts at listings from 13:00Z. The 12-25 outcome is unknown to everyone.
- The ledger first recorded the settlement of the S0 event (12-24) at 14:10:34Z (diesel) and 14:16:34Z (gas), 59 and 65 min after the listing frame, so whether S0 was public at 13:11Z is still unverified (moot for this no-trade).
- Snapshot stamps are tick starts; quotes are fetched 91-121 s later (LESSONS, cited by the idea).
