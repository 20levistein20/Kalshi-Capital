# Research daily 2026-12-20 (Head of Research)

Bandit picks: crosstenor (x2), maker. Results: CROSSTENOR-603 open (low capacity, measurement trade); CROSSTENOR-403 rejected; MAKER-803 rejected.

## For the Head of Engineering (research cannot change engine/ or fund/; unverified readings by researchers)
1. `fund/subjects.py` may fall through to `E:<event>` for AAA ladders, so KXAAAGASD-26DEC21 and KXAAAGASW-26DEC21 (one AAA number) count as two subjects with separate limits. Run `subject_key` on both ids to confirm. (CROSSTENOR-403)
2. The recorded perp/trade tape holds ~3-19% of the volume implied by snapshot cumulative `vol` (KXAAAGASD 12%, KXDIESELD 16%, KXGOLDD 19%, KXWTI 3%, KXSILVERD 4%), so paper maker fills are a floor and fill-count kill rules on maker bots are biased. The recorder also drops vol24 = 0 markets. (MAKER-803)
3. Paper broker reportedly rejects post-only perp orders (ops/requests/ENG-perp-maker.md, not opened by Research).
