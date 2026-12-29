# P4 diesel/RBOB perp drop -> AAA retail print (kill-only)

## PRE-REGISTRATION (written before any drop was counted)
- **Drop**: hourly perp close <= 0.98 x close 24 h earlier (that candle must exist; no stale reference over gaps). Mirror: >= +2%. Trigger T = end of the first such candle.
- **Independent episode**: triggers chained by gaps <= 72 h = one episode.
- **Print clock**: AAA's average for date D is assumed posted ~08:00Z on D (from PASSTHROUGH-430/432, not re-verified). Baseline print B = latest date posted before T; targets B+1, B+2, B+3. The last candle known before print D ends at or before D 08:00Z; none later is used (asserted in code).
- **Change** = 100 x (P(B+k) - P(B)) cents. Benchmarks: zero drift; k x mean of the last five daily changes up to B. t = mean/(sd/sqrt n), one observation per episode.
- **Kill rule**: < 5 episodes = cannot be run, stop, no print change computed.
- A = diesel perp vs KXDIESELD; B (separate) = RBOB perp vs KXAAAGASD.

## RESULT: cannot be run (kill rule fired in both sections)
Script and `.out.txt` alongside (`python3 -I` from repo root). Usable span 12-11 16Z..12-29 01Z, 17.4 days.

| | hourly triggers | independent episodes | greedy |
|---|---|---|---|
| A diesel drop | 45 | **3** (12-11, 12-15, 12-23) | 3 |
| A diesel rise | 44 | 2 | 2 |
| B RBOB drop | 20 | **3** (same days) | 3 |
| B RBOB rise | 27 | 2 | 2 |

3 < 5: no print change was computed. **n_eff = 3 drops (2 rises)**, not 45 (hourly triggers repeat one move); A and B share days and crude moves. Unrunnable, not evidence of no pass-through.

## Caveats
- The desk's 12-28/29 drop is NOT in the sample: the candle file ends 12-29 01Z, where the 24 h move is +0.76% (diesel), +0.46% (RBOB). It becomes the 4th episode once later candles are filed; its 12-30/31/01-01 prints are a forward observation, not a test.
- Ladder meaning: none. No print change was measured, so nothing is said about whether the AAA ladders under-react to wholesale.

## Minimum sample (script arithmetic, 0.173 drop episodes/day)
- Run: 5 independent drops with a +3d print: 2 more, about **2027-01-12**.
- Verdict: 20 independent drops (my convention), about **2027-04-09**. The unconditional sd of a 3-day print change is 7.9c diesel, 4.8c gas, so 20 episodes detect only a mean of about 4.9c / 3.0c at 80% power: a sub-1c ladder under-reaction is undetectable. Pooling drops with sign-flipped rises (not pre-registered) reaches 20 about 2027-02-22.
