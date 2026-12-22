# P4: what retail margin do the AAA gas ladders imply? (Quant P4, 2026-12-22, measurement, no edge claimed)

**Question.** P4-06 (`p4_gas_ladder_drift`) carries the nearest daily ladder's 0.5 crossing forward with a partial-adjustment
model toward RBOB(lag 6 d) + margin (k_up 0.05, k_down 0.022). Its edge is the gap between that centre and a later
ladder's crossing, and the notes say the sign is decided by the margin prior (0.75, weight 120) versus ~1.0 observed.
Inverting the model on every recorded frame gives the margin the *market* is using. If that is far from 0.75, the bot
is trading its prior, not a mispricing.

**Method** (`research/notes/p4-implied-margin-2026-12-22/implied_margin.py`, reproducible from `data/snaps` and
`data/cache/perp_candles.json`; frames: 50 with a listed weekly or monthly event after the anchor). Per frame: crossing of
each active D/W/M gas event from rung mids (probit-linear, adjacent rungs only), RBOB hourly candle closes known at the frame
time plus the live ref, the P4-06 carry-forward model, bisect on the margin until the model centre equals the W/M crossing.
Per-frame rows: `implied_frames.json`. No look-ahead: each frame sees only candles ended before its timestamp.

**Result.**
| frame | D anchor crossing | level margin (anchor - RBOB lag 4/6/7) | implied margin to W28 | implied to M31 |
|---|---|---|---|---|
| 12-21 16:08Z | 3.3376 | 0.89 / 0.99 / 1.05 | 0.845 | 0.905 |
| 12-21 20:14Z | 3.3490 | 0.90 / 1.01 / 1.06 | 0.928 | 0.923 |
| 12-22 00:21Z | 3.3496 | 0.90 / 1.01 / 1.06 | 0.957 | 0.937 |
| 12-22 04:57Z | 3.3524 | 0.90 / 1.01 / 1.06 | 0.934 | 0.940 |
- The ladders imply a margin of **0.85-0.96 (latest 0.93)**, stable across lags 4-7 (W28: 0.925, 0.929, 0.934, 0.949).
  Observed level margin is 0.90-1.06 depending on lag. P4-06's 0.75 sits 0.18 below the implied value.
- P4-06's model centre for W28 from the 04:57Z anchor (RBOB held at the latest ref, flagged: nothing beyond "now" is known):
  margin 0.70 -> 3.328, **0.75 -> 3.3345**, 0.80 -> 3.341, 0.90 -> 3.355, **0.93 -> 3.362 (= ladder 3.3633)**, 1.00 -> 3.381, 1.05 -> 3.394.
  Each 0.05 of margin moves the W28 centre by about 0.65c. P4-06's open book (295 NO at 0.20 on W28 >3.34, 149 NO at 0.40 on >3.36,
  about $119 at risk, marked +$20.79) wins only if AAA lands near the model centre and loses if the margin is the observed ~1.0
  (centre 3.381, above both strikes). The bot's own `margin_tol` 0.30 lets it trade because |observed 1.0 - 0.75| = 0.25.

**Verdict.** The measured gap is a *margin-prior disagreement*, not a ladder mispricing: at the margin the market implies (0.93)
the model sees no edge at all, and at the observed 1.0 it sees a negative one on the open NO book. Nothing here is edge; it is
the reason P4-06's first fills should be read as "unproven" (LESSONS rule 4). Counterparty to name before any claim: none found.
The implied margin is also the cleanest drift-free test that exists: a bot that sets margin = the level it observes on the
anchor ladder (lag-matched) can only trade the speed asymmetry (k_up vs k_down) and RBOB's move since the lag window, which is
the part the ladders may truly ignore. Not built: it would be a one-change mutant of P4-06 and the 40-min claim window
(and the gate's lineage rule, ops/requests/P4-gate-mutant-lineage.md) leave no honest way to gate it today.

**Limits.** 50 frames, 4 distinct days, one price regime (AAA 3.33-3.37, RBOB 2.47-2.50); rung mids ignore the half-spread;
RBOB beyond the frame is forward-filled, so the W28 numbers move as the lag window reaches into the future.
Kalshi's connector returns no settled-market history (get_event_odds on KXAAAGASD-26DEC15 returns 0 markets, get_market 404),
so no outside AAA print history could be assembled.

**Next (for the next quant / PM).** (1) After the D22 and D23 prints land (about 14:59Z today), compare the ladder's implied
next-day crossing with the print: first honest check of whether the daily anchor is sharp. (2) Mutant of P4-06 `margin = level
observed on the anchor event (lag-matched), shrunk 50% to 0.93`: gate it once Engineering ships the lineage fix; test it with
this script's frame table as the replay set. (3) PM: consider capping P4-06's weekly exposure until 5 prints exist.
