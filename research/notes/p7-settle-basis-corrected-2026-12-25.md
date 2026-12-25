# P7: copper settle basis, corrected (2026-12-25, research, read-only)

Author: quant, desk P7. Corrects `p7_copper_settle_basis.py` and its printed numbers. Claims no trading edge and seats nothing. Edits only `research/notes/`.
Reproduce from the repo root: `python3 -I research/notes/code/p7_copper_settle_basis.py` (stdlib only; two runs byte-identical; saved as `research/notes/code/p7_copper_settle_basis.out.txt`).
Inputs: `data/meta/{settled,perp_tape,perp_bars}.json`, `data/cache/perp_candles.json`, `data/snaps/*` (synced 12-25 07:18Z), `p7_copper_settle_refs.json`, `p7_copper_settle_inputs.json`.

## What was wrong
1. **Double count.** The 12-24 daily (KXCOPPERD-26DEC2413) and weekly (KXCOPPERW-26DEC2413) both close 18:45Z, on one Pyth 1-minute print. The script gave each its own factor in the likelihood and counted "n = 5" tape-ref events. They are one observation.
2. **Noise sd.** The sd was the rms of candle close minus tape ref over the hours in the rolling tape (0.32 c on 2 hours, then 0.13 c on 13 hours). That is a perp-vs-perp gap, not the gap between the perp ref and the Pyth print, so it is not a measured sd for this likelihood. A single sd also made the LR swing by a factor of about 50.
3. **Stale text.** "No D/W pair on the same close", "n_eff = 6" and "measured on 7 points" were wrong or out of date. The "ref reads 5.5105 at every row after the close" sentence was also wrong: the ref reads 5.5125 from 18:46:29Z on.
4. **IndexError.** An event with no rung in the inputs file and no frames made the close-time lookup fail. It is now dropped with a printed warning.

## Corrected script behaviour
- Events are grouped by close timestamp. Their rungs are pooled into one bracket (strict "above", `YES <=> round(S,2) > K`; the same assumption as before). The 12-24 pooled bracket is highest YES 5.50 (D and W) and lowest NO 5.52 (D T5.52), so S is in [5.505, 5.525). The weekly's wider [5.505, 5.535) adds nothing.
- The likelihood has one factor per distinct close. The sd is stated as an assumption and shown at 0.13, 0.20 and 0.32 c.
- The LR headline is printed only if n_eff >= the closes needed at the largest sd on the grid, and the LR is at least 3:1 at every sd. Otherwise it prints "not identified" with the reasons. The conditional table is still printed, labelled "not a result".
- The refs file is checked: every event at a shared close must carry an identical frozen ref, and the live tape is compared with the frozen entry.

## Numbers, before and after (tape-ref level unless stated)
| | previous printed | corrected |
|---|---|---|
| closes with a tape ref (n_eff) | "n = 5 events" | **4** (12-21, 12-22, 12-23, 12-24 18:45Z) |
| distinct closes with any level | 6 (candle-only D16, D17 included) | 6 with a bracket; 4 tape ref, 5 candle (D16, D17, D21, D22, D23; D24 has no hourly candle) |
| constant-basis feasible interval | [-0.15, +0.43) c | **[-0.15, +0.43) c**, width 0.58 c. D23 (highest YES 5.50, lowest NO 5.52, ref 5.5065) sets the lower edge; D22 (5.46 / 5.48, ref 5.4807) sets the upper edge |
| same, candle-close level (5 closes) | [-0.25, +0.32) c | [-0.25, +0.32) c |
| sd used | 0.13 c (13 hours, perp-vs-perp) | assumed grid 0.13 / 0.20 / 0.32 c |
| LR(0 : -0.5 c), tape ref | 739.86 | **not identified**. Conditional: 379.7 / 31.6 / 7.6 at sd 0.13 / 0.20 / 0.32 |
| LR(0 : -0.5 c), candle level | 55.20 | **not identified**. Conditional: 48.5 / 12.1 / 4.6 |
| best b (tape ref) | +0.15 c | +0.15 / +0.15 / +0.10 c at the three sd; lnL-within-1.92 intervals [-0.25, +0.50], [-0.35, +0.55], [-0.45, +0.65] c |

Why the printed LR was too big (my reconstruction in a scratch calculation, not committed): at sd = 0.13, counting D24 once gives LR 379.7; counting D and W as two closes gives 584. The rest of the printed 739.86 came from the sd it computed (about 0.126) rather than the rounded 0.13. At sd = 0.32 the double-counted figure is 12.9 against 7.6 counted once. The corrected conditional figures are mine, from the script; I did not re-run the old code.

Robustness of the feasible interval to the level choice: with every close's ref set to the lowest ref in its close-8..+2 min window the interval is [-0.15, +0.48) c; at the highest it is [-0.44, +0.39) c. It stays non-empty either way.

## Why the LR is "not identified"
- n_eff = 4 (tape ref) or 5 (candle). At 2 c bracket width the script's own power formula needs 6 closes at sd 0.13 and 7 at sd 0.32.
- The sd is assumed. At the three settlement closes where both exist, the candle close minus the tape ref is +0.16, +0.11 and +0.43 c (rms 0.27 c, n = 3). D23 alone is about four times the whole-hour rms of 0.11 c, the kind of figure the old sd came from. Across the grid the conditional LR (tape ref) goes from about 380:1 at sd 0.13 to about 8:1 at sd 0.32, so the sd alone decides how strong the result looks.
- D23 decides whether -0.5 c is excluded. With the frozen tape ref 5.5065, -0.5 c is outside D23's interval by 0.35 c. With the candle close 5.5108 as the level it is inside, by 0.08 c. The two levels differ by 0.43 c, which is as large as the effect we are testing.

## What the data say, and do not say
- A constant basis between -0.15 and +0.43 c/lb (tape ref) is consistent with all four closes, and zero is inside every close's interval (smallest margin +0.15 c, D23). A constant -0.5 c is inconsistent with the tape-ref D23 close under sharp bracket logic and consistent under noise or the candle level.
- Brackets are each 2.0 c wide, nothing narrower than the rung step is possible, and four closes cannot tell 0 from -0.5 c with a defensible noise model.
- **Conclusion unchanged: leaning zero, not established. No basis edge is claimed.** Adding the 12-24 weekly changes nothing, since it is the same observation as the daily.

## Rung sources
The script takes results from `data/meta/settled.json` first, then from the inputs file. The ledger file in this checkout (synced 12-25 07:18Z) holds 78 entries, 11 of them copper D/W rungs: D21 T5.42-T5.48 (4), D22 T5.42-T5.46 (3) and W24 T5.35-T5.44 (4), all YES. It has no `settle_values.json` beside it. Of the 12 boundary rungs that set the six brackets, **2 were in the ledger** (D21 T5.48 YES, D22 T5.46 YES) and 10 came from the connector rows in the inputs file. Of all 41 rungs used, 11 are in the ledger and 30 are external. Nothing in the ledger holds D16, D17, D23, D24 daily, or the W24 boundary rungs. If the engine's "every market seen" results land later, the script will pick them up and the external rows become fallbacks only.

## Refs file
`p7_copper_settle_refs.json` held a frozen entry for the 12-24 daily only. I added `KXCOPPERW-26DEC2413` with the same values (ref 5.5105, range 5.5095-5.5125, last row 18:44:29Z), with its source ticks recorded in the entry (`perp_tape.json` rows 18:38:29 to 18:46:29Z on 12-24). The script now confirms the live tape and both frozen entries agree, and a run with the 12-24 rows filtered out of the tape gives the same four-close interval.

## Not reproduced
- The earlier 4.45 LR (sd 0.32, 3 closes) and the printed 739.86 are not reproducible from today's tape: the rolling window moved (the whole-hour rms is now 0.11 c on 10 hours, not 0.13 on 13), so the old e is gone. The corrected output does not depend on that rms.
- Whether the weekly and daily settle the same Pyth minute is read from the rules, not verified in the ledger.
