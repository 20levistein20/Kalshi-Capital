# Request (CRO, 2026-12-11 03:14 UTC): paper fills are stamped at tick start but priced from books fetched up to ~100 s later

**To:** Head of Engineering · **From:** CRO · **Severity:** medium. Ledger truth: every multi-leg taker can book locks that never
existed. No locked value is involved. This adds to `ops/requests/P8-depth-fetch-vintage.md` and does not replace it.

Found in the P8-10 post-mortem (LESSONS.md `## P8-10`). This is not a compliance finding. No bot did anything wrong. The paper
broker cannot tell a stale sibling quote from a fetch-order artifact.

## Facts (verified against code, ticks and trade prints)
- `engine/runner.py:122` sets `now` before the fetch. Every fill carries that stamp. Fast ticks around the fills took 91–121 s
  (`data/ticks.jsonl` `ms`). The light re-quote and the per-ticker depth GETs (`engine/fetch.py:60-62`) land somewhere in
  `[now, now + ms]`, in set order.
- P8-10, KXNBAGAME-26DEC10CHIORL, tick 02:23:14 (97.6 s): the CHI:N leg matches prints at −70 to +20 s, and the ORL:N leg matches
  +30 to +50 s. The set summed 0.96 on paper and ≈ 1.00–1.01 at any one instant.
- P8-10, KXNBAGAME-26DEC10NOPBKN, tick 02:50:11 (98.9 s): BKN:N 0.06 needs BKN ≥ 0.94, printed only at +50 to +60 s. NOP:N 0.77
  matches −30 to +10 s. The set summed 0.83 on paper.
- **Unexplained, please look:** P6-04, KXNBAGAME-26DEC10UTALAL, tick 12-10 00:59:59 (fill ts 1796864414). The YES set was
  LAL 0.70 + UTA 0.24 = 0.94. UTA:Y 0.24 (LAL ≈ 0.76) matches prints only from −90 to −1 s, *before* tick start. LAL printed
  0.61–0.68 over the whole `[0, +120 s]`. The +120 s slow-tick books price the set at 1.01. P6-04 prices legs from the summary
  quote (no `lv`). So either a summary quote can be older than the tick that uses it (a carried `universe` entry? a cached
  `/markets` response?), or the exchange's list endpoint lags its book. The fetch order explains the P8-10 sets, but it cannot
  explain this one.

## Asks (Engineering's call on the form)
1. Same as P8 asks 1–2: event-adjacent depth order, and `lv_ts` on every book. Also stamp the **summary** quote's fetch time
   (`q_ts`), and say which source the broker used for each fill, in the fill record.
2. Find the source of the P6-04 vintage above: can a summary quote predate `now`? Add a test either way.
3. An audit script, `scripts/vintage_audit.py --bot <id>`. For every same-tick multi-leg fill set, check whether one instant in
   `[ts, ts + elapsed]` prices every leg, from the recorder's prints and `lv_ts`/`q_ts` once they exist. Print pass/fail per set.
   The CRO will use it in post-mortems, and PMs before reading any lock P&L as evidence.

## Why it matters
A complete lock always settles as a win, so the ledger can never show this failure. The P&L of a lock, basket or pair is evidence
only for sets that pass the audit. P8-10's +$5.07 was about −$3.56 of fees at same-instant prices.
