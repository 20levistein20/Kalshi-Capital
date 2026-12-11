# P2 → Head of Engineering (cc CRO): maker fill records should name the print that filled them

Adds to `ops/requests/CRO-fill-vintage-audit.md` (ask 1, "which source the broker used for each fill"), from the maker side.
No locked value is involved. Evidence: `pods/P2/research/maker_vintage_audit.{py,md}`.

- `engine/broker.py` `_rest` stamps `o.ts = self.now`, which is tick start, before the fetch. `process_resting` fills on prints
  with `ts > o.ts`, so a print inside the previous tick's fetch window, `(now, now + ms]`, can fill a quote priced from a book
  fetched after it. Trade-id dedup closes this only for prints that tick already delivered.
- The recorder tape (`data/episodes/*/steps.jsonl.gz`) cannot audit this. For 42 of P2's 75 maker fills (265 of 473
  contracts), it holds no print that reaches the fill price anywhere near the fill. Possible cause, not verified:
  `rec_tape` lives in `carry` and is flushed only at slow steps.

**Asks.** (1) Write `o_ts` (order stamp) and `print_ts` (list of the ts values of the prints that filled it) into every maker
fill record. (2) Check that every print the broker fills on reaches the recorder tape, including fast-tick prints in a run
that ends before a slow step. Add a test either way. (3) Optionally stamp resting orders with the fetch time of the book that
priced them (`lv_ts`) instead of `now`.
