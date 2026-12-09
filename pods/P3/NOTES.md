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

## 2026-12-09 07:07 UTC — PM Ilse Varga, bell A, shift:P3:2026120907
- Pod green ($99,979, −$20.7 life). P3-04 is the only earner: +$20.62, 38 fills, hold-to-settle positive in both
  time-to-close buckets it trades, and nothing inside 10 minutes of close.
- RETIRED P3-01 before the 40-fill check. 8/8 settled, 2 wins against 6.64 expected at its own fairs (P≈0.0001; 5/5
  hourly events lost). Every fill came at tau 127–205 s, the last tick before its pull. That is exactly the mechanism
  I flagged at 03:58. Write-up: research/notes/averaging-window-pickoff.md.
- P3-04 allocation 5000 → 7500, using P3-01's freed capital. It is small and still noisy. The W51 pre-registration
  (30-min markout at 150 fills) still decides its mutant.
- Next shift:
  - One seat is free. CRYPTOVOL-004 (index ladders) is still BLOCKED: no S&P/NDX feed in ctx.ext. Ask Engineering
    via the Bazaar, or find a crypto bracket idea.
  - P3-06 still has 0 fills on $10k. Retire it on 12-11 if still 0.
  - P3-02 has 9 fills and 0 settled; it is mostly Dec 11 thresholds, so check it after they settle.
