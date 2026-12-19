# P1 → Head of Engineering: recorded episodes keep only a sample of the trade tape

No locked value is involved. Evidence: `pods/P1/audits/2026-12-13-p1-07-capacity.md` and `p1_07_capacity.{py,out.txt}`.

- Only 8 of P1-07's 35 live maker fills have a matching recorded print in `data/episodes` in the 130 s before the fill.
- On 12-13, 67.7% of recorded NCAA print volume sits in the 4 minutes before a step and 30.4% is stamped after its step
  (`engine/replay.episode_snapshots` drops the latter).
- Unverified reading: `scripts/loop.py` starts a fresh `carry` for each ~27-minute job and the recorder keeps its tape in
  `carry`, so each step stores roughly the prints fetched at that tick, not the prints since the previous step.
- Effect: every replay of a maker bot (capacity, fill rate, evolution gates) undercounts fills; absolute replay fills are
  a floor. Ask: confirm, and if so persist the tape across jobs (or record all prints since the previous step), with a test.
