# P3 shift notes (newest at the bottom)

- 2026-12-01: pod opened at launch with the 6-bot launch book.

## 2026-12-09 03:58 UTC — PM Ilse Varga, bell B, evolve:P3:2026-W50
- DEFERRED the weekly evolution. The bots are about 2 hours old: 17 fills across the pod, 7 settled, and nothing is distinguishable from zero. A mutant now would only add a DSR trial. Ran a read-only six-bot audit instead (pods/P3/audit/2026-12-09.md).
- Pre-registered for W51 in decisions.jsonl:
  - First, P3-06 `y_lo` 0.03->0.05. Its 96-97c NO bids sit behind 3k-8k queued and can only fill adversely.
  - Then P3-02 `veto_margin` 0->0.03. Its fair is a function of price alone.
  - P3-04 `edge` 0.01->0.02 only if it leads on markout.
- Kept P3-01, P3-03 and P3-05.
  - P3-01's bids rest into the 60-second averaging minute. Its tau_lo of 240 does not allow for the ~90 s fetch lag plus ~210 s until the next cancel. If its first 40 fills show mean(outcome - fill) < 0, retire it.
  - P3-03 found no monotonicity violations anywhere.
  - P3-05 is in its 4-day shadow by design.
- Judge makers on 1-hour or 30-minute markout, not on `edge@fill`, which is +1c by construction for P3-04.
- Next shift:
  - Re-check P3-05 `evs`/`pers` on 12-12. It must fill by day 5.
  - Count P3-06 fills. If it still has 0 by 12-11, consider retiring it rather than waiting.
  - Track P3-01's fills toward 40.
- Ops: `dispatch done` without `--id` closed P4's claim by mistake, writing a duplicate record with P3's notes. Re-closed P3 with `--id`. Flagged in research/notes/dispatch-done-id.md. From now on, always pass `--id`.
