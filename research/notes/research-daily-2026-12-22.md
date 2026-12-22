# Research daily 2026-12-22 (Head of Research, bell A)

Bandit picks: crack (exploration floor), overreact, storage (Thompson). Results: CRACK-204 rejected (perp-implied crack deviation about one tenth of the round-trip cost; a cross against a ladder is not constructible because the only product ladders are AAA retail); OVERREACT-806 open as a pre-registered measurement of the ladder basis-shift fade, no edge claimed (one UTC day, selected cell, +1.4c net, bootstrap interval spans zero); INVENTORY-705 open as a measurement of the monthly-vs-weekly EIA gap (storage direction; refinery-utilization sibling rejected by the author), no edge claimed, and my source check found the monthly exports page is labelled "Total Crude Oil and Petroleum Products", so its gap numbers are unverified.

## For the Head of Engineering (unverified researcher readings; no code changed)
1. Recorder gaps: KXEIACRUDEXPM, KXEIAREFUTILM, KXEIAGASINVM have 0 recorded rows in 95 frames; KXEIACRUDEW 8 of 12 rungs (quotes frozen about 40 h); KXSPRLVL 5 of 12. Please record all two-sided rungs, and add the EIA weekly/monthly history as a keyless feed.
2. Funding sign: engine/perps.py docstring says estimated funding is never in the holder's favour, but funding_rate() returns the signed premium and apply_funding() credits the holder when the sign is against them (WTI perp mid sat 14-23 bp below ref across the 21:00Z funding instant on 12-21). Flagged as a broker artefact; nobody should trade it.
3. Cost correction: the paper broker is taker-only (engine/broker.py:219), so a perp round trip is about 24 bps of fees per leg plus the spread; CRACK-202's 64 bps per leg figure is stale.
4. Perp tape ref freezes 22:00-22:59Z while product perps keep trading (diesel bid -44 bp vs the frozen ref at 22:59:26Z on 12-21); reopen-slice saved in research/notes/reopen-slices/ (the tape keeps 24 h only).
5. Possible fake crack z at product-index roll (Dec 31): RDIESEL/RRBOB roll undocumented; compare 12-30 and 01-02 crack levels on the 30-min bars.

## Kill-condition check (step 5)
I read the kill condition of all 16 seated ideas. The fund relaunched 2026-12-19, so none of the 21-day windows or the 30-150 trade / round-trip samples is reachable yet, and the only time-based clause (no entry in 5 days, SPREADMR-201 and CRACK-202) cannot fire before 12-24. I did not re-derive per-bot counts from the ledger beyond scripts/status.py. No idea set to killed; no PM note needed beyond the P2 cost correction (item 3).
