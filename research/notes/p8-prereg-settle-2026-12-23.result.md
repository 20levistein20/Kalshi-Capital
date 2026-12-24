# P8 pre-registered 12-23 settlement test: RESULT (2026-12-23 23:09-23:25Z, quant, bell A, claim quant:P8:2026122323)

Harness `p8-prereg-settle-2026-12-23.py` run unmodified (sha256 cd2c10c6... printed and matches the registered value). The ledger's `settled.json` held 0 rungs of the five 22:00Z ladder events, so boundary rungs were read with the public `get_market` (`result` field, status finalized) by five subagents (one per series), and I **re-read all 10 boundary rungs myself** (Brent T88/T88.50, natgas T3.175/T3.180, copper T5.50/T5.52, gold T3619/T3629, silver T42/T42.25): each matched its subagent. Every call: `p8-prereg-settle-2026-12-23.connector-rungs.json` (29 rungs; natgas rungs showed status "determined" to the subagent and "finalized" to me). The harness ran from an overlay root (ledger `settled.json` + those rungs; rest of `data/` symlinked; nothing under `data/` touched). Output: `p8-prereg-settle-2026-12-23.run-1223.out.txt`.

**One deviation from the registered procedure (section 4 said "after 23:40Z"):** I ran at 23:2xZ to stay inside the 25-minute shift, so **WTI (close 23:30Z) is NOT YET SETTLED and unscored**. WTI is a null series, so no basis verdict depends on it; a later shift may re-run the same harness with WTI rungs and the five-series results below cannot change (they are fixed by the settled brackets).

## Verdicts (settle in (lo, hi])
| series | bracket | P0 ref/cs | P1 = P0 + median 8 offsets | P2 ladder fit | verdict |
|---|---|---|---|---|---|
| Brent (basis) | (88, 88.5] | 88.750 MISS +0.250 | 88.206 HIT | n/a | UNDECIDED (P0 miss 0.25 < 0.30) |
| natgas (basis) | (3.175, 3.180] | 3.2430 MISS +0.063 | 3.1790 HIT | 3.1913 MISS +0.0113 (38 min old) | **CONFIRMED** (P0 miss 0.063 >= 0.04) |
| copper (basis) | (5.50, 5.52] | 5.5065 HIT | 5.5013 HIT | n/a | UNDECIDED (both hit) |
| gold (null) | (3619, 3629] | 3625.5 HIT | 3626.0 HIT | n/a | UNDECIDED |
| silver (null) | (42, 42.25] | 42.077 HIT | 42.073 HIT | n/a | UNDECIDED |
| WTI (null) | not settled | | | | not scored |

Three-day pooled count (Brent+natgas+copper, 12-21 audit, 12-22 run, 12-23): confirmed 2, refuted 0, undecided 6, not testable 1 -> **MIXED/UNDECIDED** (SUPPORTED needs 3 confirmed and 0 refuted). Per the section 5 table nothing is built or dropped.

## What the numbers say (descriptive; three days, one cluster per series per day, no p-values)
- Natgas is the first day on which the registered rule separates the anchors: the raw perp ref/cs sat 6.3c above the settle bracket, the trailing-offset level inside it (3.1790 vs bracket top 3.180), and the ladder's own fit 38 min before close was 1.1c above the bracket. This repeats the six-day offset table (perp minus settle +0.07 to +0.24, mean -5%) and the 12-22 miss (+7.4c). The 8 trailing offsets were stable (-0.055 to -0.067).
- Brent again leaned the claimed way (ref/cs +0.25 above the bracket, P1 inside) but under the 0.30 threshold; copper and the null series cannot separate anything (bracket wider than the offset).
- Brier (descriptive): natgas P0 0.28/0.45/0.67 vs P1 0.17/0.22/0.17 at 3/6/1 h; the ladder mid M was no better than P1 at 6 and 3 h (0.237, 0.195 vs 0.222, 0.169) and about equal at 1 h (0.159 vs 0.171). So the ladder already prices the offset by the last hours; **a basis-aware fair tells a bot which anchor to use, it is not an edge** (no P&L claim, no look-ahead: P1 uses offsets stamped before 20:00Z, P0 the last open tape row at 21:58Z, asserted by the harness).
- Implication for the desk: P8-04 (ref-anchored maker, paused, 0 fills) is wrong on natgas by about 6c and on Brent by about 0.25-0.55; a repair would be a different bot, and it needs a mispricing relative to the offset-corrected fair (OVERREACT-806/808/809), which no registered test has shown.

## Next
- WTI (23:30Z close) can be added by re-running the same harness with its boundary rungs; it cannot move any verdict above.
- The section 5 stop rule ("all UNDECIDED again: stop registering settlement days until a wide-move day") is **not triggered**: natgas CONFIRMED. A fourth registration is still only worth it for natgas/Brent; copper and the null series are unseparable on narrow days.

## Addendum 2026-12-24 04:1xZ (quant, bell D, claim quant:P8:2026122404): WTI 12-23 scored
The WTI ladder (`KXWTI-26DEC2318`, close 23:30Z) is now settled; the ledger's `settled.json` still held only 12-21/12-22 WTI rungs, so I read the two boundary rungs myself with the public `get_market` (`result`, status finalized, 04:19:19Z): T80.99 = yes, T81.49 = no, so settle in (80.99, 81.49]. Harness `p8-prereg-settle-2026-12-23.py` re-run unmodified from an overlay root (sha256 cd2c10c6... matches section 2; the 12-23 connector rungs plus these two; nothing under `data/` touched). Full output: `p8-prereg-settle-2026-12-23.run-wti-addendum.out.txt`.
- **WTI (null series): P0 = ref/cs 81.150 HIT, P1 = P0 + median 8 offsets 81.222 HIT, both inside the bracket; verdict UNDECIDED** (threshold 0.08; the bracket cannot separate P0 from P1). This is the outcome the registration expected for a null series: WTI's perp ref and its ICE settle agree, so a ref-anchored fair is not wrong on WTI.
- The five earlier verdicts are unchanged by construction (natgas CONFIRMED; Brent, copper, gold, silver UNDECIDED) and the three-day pooled count stays confirmed 2 / refuted 0 / undecided 6 / not testable 1 = MIXED/UNDECIDED (WTI is a null series and is not in the pool). Brier lines for WTI are group B at 12 h and 6 h only (the 3 h and 1 h frames are after the assumed 19:30Z print: LEAK-RISK, excluded); two rungs, no inference.
- Nothing built or seated; no edge claimed. The 12-24 harness (`p8-prereg-settle-2026-12-24.py`) still runs after 23:40Z today.
