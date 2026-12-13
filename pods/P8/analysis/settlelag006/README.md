# SETTLELAG-006 measurement kit (P8, read-only)

- `pregame_2026-12-13_A.json`, `_B.json`: pre-game baseline for all 28 teams on the Dec 13–14 slate (Kalshi public
  reads 12:50–12:55Z by two P8 researcher subagents; spot-checked by the PM: SF-16 book and BUF-16 guard re-read at 12:55Z
  and matched). W-L proven by both guard strikes for 27 teams; WAS touch only (guards not read).
- `plan_2026-12-13.txt`: `python3 evaluate.py plan pregame_*.json`. For each team, the strike each outcome decides and the
  pre-game depth inside the gate. These are UPPER BOUNDS: pre-game prices are real odds, not stale quotes.
- `evaluate.py score post_*.json`: applies the idea's pre-declared rule (read 1 ≥ T_close+10 min, read 2 ≥ 2 min later,
  ≥ 20 lots at ≤ 0.98 paid on both reads, simulated net ≥ $2 at 50% fill and the $500 cap) and prints the running tally
  against the kill rule. Schema in the docstring. A post file records EVERY decided strike read, qualifying or not.

## Post-game protocol (whoever lands in a window)
1. `get_market` the team's KXNFLGAME market: `status`, `result`, `close_time` (= T_close). Only finalized yes/no counts.
2. Decided strike: result yes → `KXNFLWINS-27<T>-<k_lo>` (lock: buy YES, levels = 1 − NO bids);
   result no or tie → `-<k_hi>` (kill: buy NO, levels = 1 − YES bids). k_lo/k_hi are in the pregame files.
3. Re-read the two guards (k_lo−1 yes, k_hi+1 no) once; then `get_market_orderbook` on the decided strike at ≥ T_close+10 min
   and again ≥ 2 min later. Record `fetched_at` from a `get_market` taken alongside (the book tool has no timestamp).
4. Later: fill `strike_close_time` and `strike_result` (hard stop if it contradicts).

Expected game ends (inferred from expected_expiration = kickoff + 3 h): 10 early games ~21:00–21:20Z Dec 13;
LAC@LV ~00:05Z, LAR@SF and NYG@SEA ~00:25Z, KC@CIN ~00:25Z Dec 14; BUF@GB ~04:20Z Dec 14; PIT@JAC ~04:15Z Dec 15.
Decided strikes have closed in an HH:59:2x–HH:00:4x batch, so a strike decided at 21:10Z should stay active until ~21:59Z.
