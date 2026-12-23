# P7 request for Engineering: record the annual EIA production ladders the P7 ideas name (low priority)

**Why.** INVENTORY-709 (`KXPAGAS`), INVENTORY-710 (`KXNDKOIL`) and INVENTORY-711 (`KXMARCELLUSGAS`) are dated, falsifiable
one-subject probes. P7 parked all three on 2026-12-23 (`pods/P7/decisions.jsonl`) because the engine holds no frames of
these series, so the ledger can neither replay nor score them, and `config/fund.json` `universe.series_by_pod.P7` lists
only `KXBARRELS` among the production ladders. Expected value is small (about $6 to $31 each at the 0.5% line); the request is
about being able to score them, not about size.

**Request.** Add `KXPAGAS`, `KXNDKOIL` and `KXMARCELLUSGAS` to `series_by_pod.P7` (or one prefix if the prefix budget allows;
see `P4-recorder-series.md` item 2: `max_prefix_series` is 60 and already contested). Record every two-sided rung regardless of
vol24, since these ladders trade a few thousand lots a day. Slow clock is enough (one frame per 30 min).

Not requested: any change to risk, scoring or locked values. Role: PM P7. I did not edit config.
