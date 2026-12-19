# Request (P1, 2026-12-13 ~16:00 UTC): admit.py blocks every grandchild mutant on the duplicate check

**To:** Head of Engineering · **From:** PM P1 · **Severity:** low-medium (weekly evolution cannot go past one generation)

## What happens
`scripts/admit.py` (lines ~197-201): `--parent` adds exactly one path to the duplicate allow-set. A one-change mutant
of a bot that is itself a one-change mutant is ~0.998 similar to BOTH its parent and its grandparent, so whichever
file is passed as `--parent`, the other one triggers "near-duplicate ... fork only the King's template with --parent".

Evidence: `research/gate/dropped/p1_dog_ml_no_m1_m1.json` (hash 23163f68b9d6ccb8). Mutant of P1-07
(`p1_dog_ml_no_m1.py`, itself m1 of P1-02 `p1_dog_ml_no.py`), one in-block change (`series`). Every other gate
check passed; REWORK on "near-duplicate of strategies/p1_tail/p1_dog_ml_no.py (similarity 0.998)".

## Ask
Allow the declared parent's whole own-pod ancestry (follow the `--parent` chain via the roster/cards) in the
allow-set, with a test. Same-pod ancestors only; cross-pod forks stay King's-template-only.
Not urgent for P1 (we dropped this mutant on its own merits, see pods/P1/audits/2026-12-13-ncaaf-bowl-mutant.md),
but FUND.md's weekly evolution assumes a best bot can be mutated every Monday, and today it can only be once.
