# P7 copper settle basis: the 12-24 18:45Z close added (Quant P7 helper, 2026-12-25)

No edge claimed, nothing seated. The basis question is whether the Pyth settle of the copper D/W ladders differs from the KXCOPPERPERP `ref` at the close. This note adds one close to that test.

## What was added

- `research/notes/code/p7_copper_settle_inputs.json`: 25 rungs, one public `get_market` call each (status finalized, close_time 2026-12-24T18:45:00Z, connector fetched_at 04:51:01Z-04:51:12Z). `not_found` is unchanged (still only the two old 404s). No rung of these two events failed.
  - KXCOPPERD-26DEC2413, 14 rungs: YES at T5.30, 5.34, 5.36, 5.38, 5.40, 5.42, 5.44, 5.46, 5.48, 5.50; NO at T5.52, 5.54, 5.56, 5.58.
  - KXCOPPERW-26DEC2413, 11 rungs: YES at T4.54, 4.75, 5.32, 5.35, 5.38, 5.41, 5.44, 5.47, 5.50; NO at T5.53, 5.56.
  - The rung list came from the strikes the two events show in `data/snaps` (discovery only). Every result is the connector's `result` field. `search_markets` and `get_event_odds` do not list finalized events (0 hits, HTTP 429), so a rung outside the snapshot strike list could not be discovered. None is claimed.
  - The weekly T5.35/5.38/5.41/5.44 results also sit in `data/meta/settled.json` (all YES). The script printed no disagreement warning.
- `research/notes/code/p7_copper_settle_basis.out.txt`: regenerated with `python3 -I research/notes/code/p7_copper_settle_basis.py > ...out.txt`, the command in the script docstring. Exit 0.
- The script is unchanged. The crash was only the missing rungs: the weekly was in the ledger, so `close_of` had no close time for it.
- Caveat: the inputs file has one file-level `fetched_at`. The regenerated section 1 therefore labels every EXTERNAL row, old ones included, "connector get_market 2026-12-25T04:51:12Z". The old rows were not re-fetched; their fetch times are in `_provenance`.

## Brackets for 12-24 (strict "above", S = unrounded Pyth close)

| event | highest YES | lowest NO | R | S | tape ref 5.5105, basis interval |
|---|---|---|---|---|---|
| D KXCOPPERD-26DEC2413 | 5.50 | 5.52 | 5.51 | [5.505, 5.525) | [-0.55, +1.45) c |
| W KXCOPPERW-26DEC2413 | 5.50 | 5.53 | 5.51-5.53 | [5.505, 5.535) | [-0.55, +2.45) c |

D and W settle the same 1-minute candle. The weekly bracket contains the daily one, so the pair is one observation with the daily bracket.

## Numbers beside the previous ones (tape-ref level)

| | previous (committed out.txt) | script as now printed | corrected: D24 counted once |
|---|---|---|---|
| closes with a tape ref | 3 (D21, D22, D23) | "5 events" | **4** (D21-D24) |
| intersection of constant-basis intervals | [-0.15, +0.43) c | [-0.15, +0.43) c | [-0.15, +0.43) c |
| noise sd e (candle-vs-tape rms, section 3b) | 0.32 c (n = 2 hours) | 0.13 c (n = 13 hours) | 0.13 c |
| best b | +0.10 c | +0.15 c | +0.15 c |
| LR interval | [-0.55, +0.65] c | [-0.25, +0.50] c | [-0.25, +0.50] c |
| LR(0 : -0.5 c) | 4.45 | 739.86 | see below |
| P(brackets given b = 0) | not recorded here | 0.882 | not computed |

D24 does not move the intersection. Its interval [-0.55, +1.45) contains the old one. Its midpoint is +0.45 c.

## Two things the printed 739.86 hides

1. **e changed, not just the data.** The rolling tape now holds a full day, so section 3b's rms fell from 0.32 c to about 0.126 c. Most of the LR jump from 4.45 to 739.86 comes from that. I re-ran the script's own likelihood in the scratchpad (`/tmp/claude-0/-home-claude-kalshi-capital/2fafa04a-1e26-551b-b709-ecff88c9c0ae/scratchpad/lr.py`; it is not committed and not repo code). It uses the intervals above, the same 0.05 c grid and the same ±1.92 rule. Numbers are LR(0 : -0.5 c); the "script-printed" row is the script's pair-counting rule, which I could only match with the e solved from its 739.86 (about 0.126 c) rather than a rounded 0.13:

   | e (c) | D21-D23 (old set) | D21-D24, D24 once | script-printed (D24 and W24 both counted) |
   |---|---|---|---|
   | 0.32 | 4.44 | 7.57 | 12.89 |
   | 0.50 | 2.04 | 3.26 | 5.23 |
   | 1.00 | 1.28 | 1.64 | 2.23 |
   | about 0.126 | 316 | 484 | 739.86 (script's own) |

   At the old e = 0.32, adding D24 once moves LR from 4.44 to 7.57. At e = 1.0 it moves from 1.28 to 1.64. The result depends heavily on e, which is a one-day autocorrelated estimate of candle-vs-tape noise. It is not a measured gap between the perp ref and the Pyth 1-minute close, so I would not quote 484 or 740.
2. **The script double-counts the pair.** Its section 5 says events at one close are ONE observation. The likelihood product and the "n = 5" tape-ref count still treat KXCOPPERD-26DEC2413 and KXCOPPERW-26DEC2413 as two. The printed n_eff = 6 (distinct closes, candle-only D16 and D17 included) and the sentence "There is no D/W pair on the same close here" are now stale. Corrected tape-ref n_eff is 4, not 5. I did not edit the script, because the crash was fully explained by the missing rungs. The fix is to merge events that share a close, with intersected brackets, before section 4.

## Did the conclusion move?

- **Intersection:** no change. The constant basis consistent with all four tape-ref closes is still [-0.15, +0.43) c. H0 (basis 0) is inside all four intervals; margin to the nearest edge on D24 is +0.55 c.
- **-0.5 c:** it is outside only D23's interval on the tape ref (margin -0.35 c). On D24 it is inside, with margin +0.05 c. Only the width of the combined constraint moves it.
- **Power:** the script's own formula needs about 6 independent closes with a tape ref to separate 0 from -0.5 c at about 2 standard errors. We have 4. The formula also uses the new small e, which flatters it.
- **Verdict:** still "leaning zero, not established". D24 adds one more consistent close (4 of 4 contain 0). It is not a separate pair, and it does not narrow the interval. The weekly's 3 c bracket adds no information beyond the daily's.

## Not reproduced / open

- The 739.86 depends on an e that is re-derived from a tape that rolls (about 24 h). The previous 4.45 cannot be reproduced from the current tape, only from the scratch run at e = 0.32.
- The refs file has a frozen entry only for KXCOPPERD-26DEC2413. When the tape rolls (about 12-25 18:44Z), KXCOPPERW-26DEC2413 will fall back to "no tape ref" and be dropped. That is harmless for n_eff once the pair is merged, but not if the script keeps counting both. I did not edit the refs file.
