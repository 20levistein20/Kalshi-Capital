# P2 tick-clock hold audit: duty cycle, hold attribution, re-arm rate (2026-12-10 11:30 UTC, PM, shift:P2:2026121011)

This applies the ## P2-01 LESSON: "after 24 h live, print the duty cycle; a guard must not re-arm on the noise it waits out".
Method: 376 data-branch ledger commits (2026-12-09 02:01Z to 2026-12-10 11:07Z, about 6 min apart) in a scratch bare clone. For each
commit: `health.json` tick, each bot's resting `orders` and its tick-counted hold dicts in `mem`. Tools: `pods/P4/research/duty.py P2`
(duty runs) and `research/hold_audit.py` (attribution and re-arms). Both were PM-run and reproduce.

| Bot | Duty (≥1 resting) | Steps with an active hold | OFF and held (upper bound) | Arms per fast step | Re-arms while active |
|---|---|---|---|---|---|
| P2-03 mention NO-skew | 78% | 100% | 22% | 34% (fade 85, pulled 43) | 70 |
| P2-04 TSA ladder | 48% | 89% | 52% | 4.8% (hold 18) | 7 |
| P2-05 city-day ladder | 30% | 99% | 69% | 9.3% (fade 29, pull 6) | 13 |
| P2-06 shoulder NO | 23% | 90% | 69% | 8.0% (hold 30) | 9 |

"OFF and held" means 0 resting orders while some hold is active. It is an upper bound, not a cause. Holds are per market or event, and
the weather and mention bots are also off outside their windows (P2-05 and P2-06 are pre-cutoff only, and P2-03 runs on the call
calendar). No bot is at 0. This is not the P2-01 failure. The P2-01 failure was one guard re-arming on every step and blocking the
whole universe for 31 h.

## What the re-arms are
- **P2-03 pulled:COST-REV, re-armed 21x, t34 to t88 (held about 27 h).** `flow_guard` keeps the last 20 taker sides per strike and
  re-pulls on every slow tick while the window is ≥70% one-sided. In 16 of the 21 re-arms the window had no new print (stale). But the
  window did keep moving, and it moved YES-heavy (`yyyyyyyyyyyyyyyyyyyy` by t50). For a NO-skew maker that is the toxic side, so the
  guard reached the right answer for a weak reason. Mechanism defect (noted, no action): a stale window re-arms without fresh
  information. Fades (5 ticks after a print through our quote) make up 85 of 128 arms, and these are event-driven.
- **P2-04 E|KXTSAW-26DEC13, re-armed 5x, t18 to t91 (still held at t78).** The event-level hold comes from `fill_pull` (fills inside a
  tick-counted `fill_window`) and the 4c rung `jump`. Its rate is 4.8% per fast step, just under the LESSON's ~5% switch line, but this
  event has been blocked for most of 2 days. It is the bot's longest-dated weekly ladder, the one it most exists to quote. This is the
  closest P2 case to the LESSON.
- **P2-05 and P2-06** re-arms are short fades or holds on markets where we already hold a position (P2-06 holds after a fill by
  design). Each re-arm is 1 to 4x per key. They do not look like a switch.

## Decision
All four KEPT. Code has not ruled, nothing settled since 09:25, and no allocation moves. Pre-registered for the W51 Monday evolution
(Dec 14), measured by rerunning `hold_audit.py` over Dec 10 12Z to Dec 14 00Z:
1. **P2-04**: if duty < 40% AND OFF-and-held > 40%, write mutant m1 with exactly one change: a hold is armed only when its key is not
   already active (no re-arm while held). The durations stay as they are. They match the gate's wall time, and the defect is the
   re-arming, not the length. Gate with `--parent P2-04`, then print the arm rate per fast step before seating.
2. **P2-03**: no mutant unless a pulled strike is held more than 24 h with fewer than 3 new prints in that time. The REV case had real
   one-sided flow.
3. P2-05 and P2-06: no clock change. The ladder_touch_audit rule (re-read at 300 contracts) still governs P2-05.
