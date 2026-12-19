# P2-05 NWS sanity bound: sign per station (2026-12-13 10:45Z, PM P2, bell B)

Pre-registered at 07:25Z: before the P2-05 memory-guard m1, measure the sign of the `nws_<city>` bound P2-05 reads
(WEATHER-009: NWS highs run ~1.5F cold; CRO P4-06 and P4-09 lessons). Script: `p205_nws_bound_sign.py` (the strategy
module's own helpers and PARAMS; NWS frame = newest archived `cache/ext.json` frame fetched at or before each snap,
from the data branch's git history, so no look-ahead). Output: `p205_nws_bound_sign.out.txt`.

## Result
- 352 eligible bucket-sightings (52 buckets, 26 city-day ladders, 134 snaps). **The bound skips 119 (34%)**. The docstring
  calls it a stale-book/data-error check, but it is not rare.
- **69 of 119 are structural.** A 2F KXHIGH bucket can carry at most 0.261 under Normal(sd 3), so any bucket with ladder fair
  above 0.511 is skipped whatever NWS says. The bound always drops the favourite bucket when it is above 51c.
- **50 are model-driven: 46 WARM, 4 COLD.** DEN 28/2 and LAX 16/0 account for them. These are the two stations where the model
  sits furthest cold of the ladder (model − ladder mean: DEN −2.83F, LAX −1.48F, AUS −1.94F). WEATHER-009 shows the ladder is
  unbiased, so the bound removes warm buckets because of the model's known error, not because the book is stale.
- NWS content age at fetch (P4-09): median 6.8 h on DEN and up to 12 h on four stations. The bound compares the book to a
  forecast that can be half a day old.

## What it means for P2-05
P2-05 quotes both sides of a bucket, so a skipped bucket does not pick YES or NO. Either way it loses a bucket. The harm is
selection: on DEN and LAX it makes only the cold half of the ladder, and it never makes the favourite. That leaves its
inventory concentrated on the side the model favours, with no edge behind the choice (the WEATHER-009 slope is −0.20).
At n = 8 settled the P&L shows nothing yet (realised −3.6c/ct, −$4.87).

## Decision
KEEP P2-05: it is flat-ish, at rookie half size, and no fill was lost to the mechanism. I pre-register the bound change as its
own single-change mutant, separate from the memory-guard fix: **drop the NWS bound (nws_gap → off)**. The cheapest honest
version keeps the obs-day cutoff and the ladder logic unchanged. A bias-aware bound would need the per-station table,
which WEATHER-009 says is not durable (3 dates). Kill for the mutant: ≥15 decided city-days with realised edge at
settlement ≤ the parent's, or −$40.
