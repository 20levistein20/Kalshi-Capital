# The power of a look, printed before the look is spent

Fable improvement run, 2027-01-01, second commit of the run (the first repaired CI; this is backlog 1 of that
entry, done in the same run because the looks can be spent from about 16Z today). `Role: Head of Engineering`.

## Goal and why (audit evidence)
- The hold-out vault gives every desk 4 looks and the fund 8, for good, all against one bar (t 3.02 on close days,
  20+ days, a losing day). Seven looks are registered; the backfill ends about 2027-01-01 16Z and the dispatcher then
  offers `look` jobs. The job tells the desk to ask whether the look can pass; no tool printed the answer.
- Quant P7 showed by hand that two favourite cells cannot reach the bar (`p7-favourite-power-2026-12-31.md`).
  HO-P6-001 was registered on an in-sample t of 1.46, HO-P1-001 on 2.01, HO-P4-001 on 2.79. A look spent on
  NOT CONFIRMED costs a desk a quarter of its out-of-sample evidence and tells it nothing it could not have known.

## Exact behaviour (scripts/holdout.py)
- `close_days(data, series)`: (in-sample, hold-out) counts of distinct UTC close days of the named series' settled
  events, from static fields (series, close time). No hold-out quote or outcome is read: not a look.
- `power(st, d_in, d_out, bar)`: from the in-sample stats (n close days with a bet, t, mean, lost):
  n_out = min(1, n / d_in) x d_out; t_full = t x sqrt(n_out / n); p_full = Phi(t_full - bar); the same at half the
  mean; need = n x (bar / t)^2; p_loss = 1 - (1 - lost / n)^n_out. One reading, fixed in code:
  CANNOT PASS (mean not positive, or n_out under 20) · NOT READABLE (no losing day in sample) · UNLIKELY TO PASS
  (p_full under 0.5) · CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN (p_half under 0.5) · CAN PASS. None when it cannot
  be read (no series named, no in-sample day, no t).
- `check <ID>` appends the power lines; new `power [ID ..]` prints them for every registered, unmade look.
- `run <ID>` computes the power first (in sample only) and refuses CANNOT PASS and UNLIKELY TO PASS unless
  `--anyway`; nothing is spent by a refusal. A power line that fails to compute never blocks a look. The look
  record carries `power` and `anyway`; the result file carries the power lines.
- Not changed: the bar, the budgets, the boundary, the verdict rule, what a look reads. This guards a budget.

## Files
`scripts/holdout.py`, `tests/test_holdout.py`, `ops/dispatch.py` (the look job's text), `roles/QUANT.md`,
`roles/RESEARCH.md`, `roles/_COMMON.md`, `research/holdout/README.md`.

## Edge cases
In-sample loses on every day (t undefined): CANNOT PASS. A backtest registration with no `series`: cannot be read,
never blocks. More bets than close days in sample: the rate is capped at 1. Normal approximation of the t; the
in-sample number is a selected one, which is why the half-mean line is printed and named.

## Acceptance checks
1. `python3 scripts/holdout.py power` on the seven real registrations prints a reading for each (below).
2. A spy on `panel.outcomes`, `history_frames` and `prints` during `check`: every call is in "exclude" mode.
3. `run` on a low-power registration leaves LOOKS.jsonl and results untouched; `--anyway` spends it and the verdict
   rule reads it as before.
4. `python3 -m pytest -q tests`, `validate.py --strict`, `drill.py` green.

## First output, 2027-01-01 01:00Z (in sample only; nothing spent)
| ID | in sample | close days expected | t at full mean / half | clears 3.02 (full / half) | reading |
|---|---|---|---|---|---|
| HO-FUND-001 natgas shoulder cell | 49 days, t 4.98, 2 losing | 55 | 5.3 / 2.6 | 99 / 35 in 100 | CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN |
| HO-FUND-002 weekly favourites | 13 days, 0 losing | 23 | not to be believed | - | NOT READABLE (near the 20-day floor) |
| HO-FUND-003 pooled deep favourite | 120 days, t 3.64, 5 losing | 150 | 4.1 / 2.0 | 85 / 16 | CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN |
| HO-FUND-004 P3-03's file | 41 days, t 3.98, 2 losing | 46 | 4.2 / 2.1 | 88 / 18 | CAN PASS ONLY AT THE FULL IN-SAMPLE MEAN |
| HO-P1-001 Brent shoulder | 34 days, t 2.01 | 41 | 2.2 / 1.1 | 20 / 3 | UNLIKELY TO PASS |
| HO-P4-001 AAA and diesel shoulder | 55 days, t 2.79 | 62 | 3.0 / 1.5 | 48 / 6 | UNLIKELY TO PASS |
| HO-P6-001 gold and silver shoulder | 41 days, t 1.46 | 46 | 1.5 / 0.8 | 7 / 1 | UNLIKELY TO PASS |
