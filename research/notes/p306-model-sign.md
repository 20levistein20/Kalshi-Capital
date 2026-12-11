# P3-06 model sign in its own window (PM P3 Ilse Varga, 2026-12-11 17:20Z)

**Why.** The 12-11 LESSONS rule (P1-06/P2-06/P4-08): measure the SIGN of a model's error against settlement before
using it as a veto or gate. P3-06 (`p3_tail_maker`) uses its BTC/ETH spot + max(DVOL, rv, 20%) lognormal twice:
(g) a gate, `|centre - spot| >= 1 model sd`, and (v) a veto, `fair = max(0.75 y, model P)`, which skips the bid
when model P >~ y. Against a THIN-tailed model, (v) can never fire on a tail and (g) calls near buckets "far".

**Script.** `pods/P3/research/model_sign_p306.py` (PM wrote and ran; `model_sign_p306.out.txt`). It runs the bot's
own `candidates()` with seated PARAMS on every snapshot, with and without a proxy model (spot = same-close
KXBTCD/KXETHD 50% crossing; sigma = max(20%, DVOL now: BTC 72, ETH 78). The DVOL is today's level for all
snapshots: a vol level, not an outcome). It keeps one row per market at its first candidate snapshot and scores it
with the sibling-inferred settlement.

**Result** (76 markets with known outcomes, only **4 closes**, all ≥ 4 h out):
| group | n | YES won | model ΣP | market Σmid |
|---|---|---|---|---|
| all ladder-tail candidates | 76 | 3 | 2.68 | 2.84 |
| admitted by the model | 49 | 2 | 1.19 | 1.47 |
| blocked by gate (g) | 14 | 0 | 0.66 | 0.62 |
| blocked by veto (v) | 13 | 1 | 0.82 | 0.74 |
- Realised z at the first in-window snapshot (2 closes with a tight interval): +1.44, −1.46 → **rms 1.45**. That
  points the same way as tail_calibration (sd 1.17 at 20–45 min, 1.08 at 45–90 min): **the sign is THIN**, on both
  sides (admitted upper +0.24, lower +0.57 won − model). Every number is inside 1 close-clustered SE (0.8).
- So by the rule, the veto (v) is structurally weak on the side P3-06 sells. Its protection is the ladder-tail
  check (Kalshi's own mass ≤ 20%) and the longshot thesis, not the model. (g) is the only model arm that bites,
  and it runs on a sigma that is too narrow.

**Corollary 2 (shared feed).** P2-01 (`p2_crypto_tail_no`, P2) sells the same 3–12c crypto longshots on
KXBTCD/KXETHD with the same Coinbase + DVOL lognormal veto. Same-close legs of P2-01 and P3-06 settle on one 60-s
BRTI average, so they are one bet and share this bias. P3 cannot edit P2's files; this note is the flag.

**Pre-registered (decisions.jsonl).** Re-run at ≥ 12 in-window closes with a tight interval. If rms z ≥ 1.2 then,
for W52 (one change), gate a mutant that scales the gate's sd by the measured rms (`min_sd` 1.0 → rms). If rms z
≤ 1.0, the model is not thin: no change. W51 keeps the already pre-registered fail-closed mutant (one change only).
