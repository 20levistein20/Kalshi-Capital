# P4 ladder makers: the "pair leak" is adverse selection, and what half-width pays (2026-12-09, PM shift 12Z)

Author: Tobias Achterberg (PM P4), with one Opus researcher. Inputs: `data/fills/2026-12-09.jsonl` (13 live P4 fills),
`data/snaps/2026-12-0{2,9}`, `data/episodes/2026-12-0{1,2,9}`, Dec 2 results from the public Kalshi `get_market` tool
(`settle_dec02.json`). Script: `half_sim.py` (run: `python3 pods/P4/research/half_sim.py pods/P4/research/settle_dec02.json`),
full output: `2026-12-09-half-sim-output.txt`. Every number below comes from those scripts or the PM's check of the live fills.

## 1. The W50 "pair leak" is not a leak (m2 withdrawn)
P4-07 bought LAX B76.5 N13@0.54 at yes-fair 0.4484 (+1.2c edge), then Y16@0.49 at yes-fair 0.5055 (+1.55c edge).
The 13 locked pairs cost 1.03, so -$0.39. Split at the later fair: the N leg is worth 0.4945 against the 0.54 paid, -$0.59.
The Y leg is +$0.20. A pair that costs more than 1.00 needs the fair to move more than 2c between the two fills, so it
measures adverse selection on the first leg. The pre-registered m2 ("opposite bid only if px + held avg <= 1 - min_edge")
would have given up the +$0.20 and kept the naked N leg. That is a sunk-cost rule, and it is withdrawn.

## 2. Live markout, decomposed (to the 12:19Z ladder-normalised mid)
| Bot | contracts | edge at fill | fair drift after fill | markout |
|---|---|---|---|---|
| P4-07 (m1) | 132 | +2.48c/ct (+$3.28) | -1.51c/ct (-$1.99) | +0.97c/ct (+$1.29) |
| P4-02 | 32 | +1.83c/ct (+$0.59) | -2.63c/ct (-$0.84) | -0.79c/ct (-$0.25) |
At the next snapshot (about 30 min), both bots together marked -1.45c/ct (-$2.38). The fair runs through our fills, then partly reverts.

## 3. Simulated half-width (m1 rules at each 30-min snapshot, no look-ahead in the quote)
The drift at the next snapshot is -2.3 to -3.7c at every half. Widening does not reduce it. Widening only buys more edge at fill.
| Fill source | half 0.01 markout +1 snap | half 0.02 markout +1 snap | half 0.03 |
|---|---|---|---|
| Dec 9 tape/touch | -0.56c (217 ct) | -0.13c (154 ct) | -0.05c (97 ct) |
| Dec 9 proxy/engine | -0.82c (495 ct, -$4.08) | -0.29c (403 ct, -$1.16) | -0.18c (281 ct) |
| Dec 2 proxy/touch | -0.62c (204 ct) | -0.22c (199 ct) | -0.21c (150 ct) |
Half 0.02 beat 0.01 on every fill model, on both days and at every horizon. The gain is about +$0.7 to +$3 per day. At 0.03,
contracts fall by 40-55% and the dollar result is mixed. Confidence is low: there are 6-30 fills a day over 2 days, a per-fill sd of about 3c,
and |t| <= 2.3. The Dec 2 settled markout rests on 7 binary outcomes and is noise.
Not modelled: the NWS sanity veto, pull/fade holds, inventory skew, subject caps, true queue position, and 30-min granularity.
The tape covers 9 of about 14 quotable buckets.

## 4. Decision for W51 (Monday evolution)
The candidate is ONE change in P4-07's EVOLVE-BLOCK: `half` 0.01 -> 0.02. Seat it if Dec 9 settlement (~Dec 10 07Z) does not show
P4-07's settled markout clearly positive at 0.01. Falsified if, after 500+ live contracts at 0.02, the 60-min markout against the normalised
fair is below -0.25c/ct (the bot's own kill rule), or it is not at least 0.3c/ct better than the 0.01 parent run side by side.
