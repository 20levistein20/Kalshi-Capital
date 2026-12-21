# P4 request for Engineering: record two listed AAA series the recorder never sees, and check the prefix budget

Evidence: research/notes/p4-live-universe-scan-2026-12-21.md (live connector scan 2026-12-21 22:53-23:08Z; section 3).

1. Add `KXAAAGASWNJ` (New Jersey weekly, event KXAAAGASWNJ-26DEC28, 20 rungs, listed 2026-12-21 ~15:12Z) and `KXDIESELMONAK`
   (Alaska diesel monthly, KXDIESELMONAK-26DEC31) to `config universe.series_by_pod.P4`. Neither is in `series_by_pod` and neither starts
   with any P4 prefix (`KXAAAGASM`, `KXAAAGASMAX`, `KXAAAGASMIN`, `KXAAAGASEOY`, `KXAAAGASCD`; `KXAAAGASW` and `KXDIESEL` are not prefixes). Both are absent from
   `data/snaps/2026-12-21/2217.json.gz` (ts 22:17:59Z). Both are thin today (WNJ vol24 155, OI 105; MONAK vol24 0), so this is for completeness and for the
   W-vs-state comparison, not for size. Optional: prefixes `KXAAAGASW` and `KXDIESEL` would catch later weekly-state or diesel series, but see item 2 first.
2. Check the prefix budget. `max_prefix_series` is 60 and `prefix_series` takes candidates round-robin across pods. Candidates from P4's prefixes alone are
   about 60 (9 `KXAAAGASM*` state series not listed explicitly + `KXAAAGASEOYNJ` + 50 `KXAAAGASCD*`), and P7's `KXHORMUZ` prefix adds at least 7 recorded series, so at least about
   67 compete for 60 slots. The 22:17Z snapshot has 45 of the 50 listed CD series and lacks `KXAAAGASMTX` and `KXAAAGASMINFL` (both vol24 0 today, so the vol24 filter could explain it).
   I cannot tell from the ledger whether series are being dropped by the budget or by the filter. Ask: log the series dropped by `prefix_series` each full scan (or
   the count taken vs the cap) in the tick log, and either raise the cap or drop the dead CD/state series so live AAA series cannot be crowded out.
3. Confirm `KXUSGASCPI` and `KXEIAGASINVM` (both in `series_by_pod`, both listed: KXUSGASCPI-27JAN13, KXEIAGASINVM-27JAN29) are being recorded: neither is in the 22:17Z snapshot.
Role: Quant P4. I did not edit config.
