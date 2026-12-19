# P3 fail-open guard audit (LESSONS P6-04 rule) — PM Ilse Varga, 2026-12-11 bell C

Rule applied: "a safety guard must deny when it cannot evaluate ... take a market your parser rejects but your
admission accepts, and assert it cannot trade." Every guard in the three live P3 bots was read for the shape
`if evaluable: check` with no `else: deny`, then the two that have it were run with planted conditions on their own
seated code. Script: `pods/P3/research/failopen_p3.py` (out.txt saved). Feed history: `git log -- health.json` on the
data branch (401 versions, 12-10 03:43Z → 12-11 14:47Z), read only.

## Findings

| Bot | Guard | Shape | Verdict |
|---|---|---|---|
| P3-06 | spot/vol model: 1-sd distance and `fair = max(y(1-m), pm)` (`p3_tail_maker.py:198-206`) | runs only `if mdl is not None`; a BTC/ETH bucket with no model trades on the ladder-tail check alone | **FAIL-OPEN** (by design only for index ladders, which have no feed) |
| P3-06 | fade on YES repricing/prints (`:153-158`) | runs only `elif y0 is not None`, y0 from `memory["post"]` | **FAIL-OPEN on memory loss** (P2's memory-delta shape) |
| P3-06 | withdraw 4 h before close (`:151`) | `m is None or close is None or …` → cancel | fails closed |
| P3-06 | risk caps, `bad_subj` | limits `or 0.0` → no room; `ps.mk is None` → not flagged as adverse | closed / minor |
| P3-05 | spot age (`spot_of`, `:35`) | missing `ts` → treated as now | fail-open, but the engine always sets `ts`; dead path |
| P3-05 | live gate (shadow 4 d, ≥ 10 events, ≥ 50% persist) | memory loss resets `t0` → back to shadow | fails closed |
| P3-03 | window `min_minutes`, price band, sizes | applied to every admitted market, no parse in front | clean |
| P3-03 | subject grouping | `und` missing → falls back to `ctx.subject(m)`, the fund's own key | clean |
| P3-03 | `even_out` of a trimmed set | needs `memory["pairs"]`; lost memory leaves unequal legs held | skips a risk-*reducing* step; no new risk |
| all feed readers | `now - ts > max_age` | `engine/adapters/ext.py:59` sets `ts = now` on a FAILED fetch and keeps old data | **FAIL-OPEN in the engine** → `ops/requests/P3-ext-ts-on-error.md` |

## Measured

- **T1, P3-06 model hole, 94 snaps / 48 h.** BTC/ETH candidates from `candidates()` with a proxy model (spot = the
  KXBTCD/KXETHD 50% crossing, sigma = max(20%, DVOL now)) vs with `models = {}`: **568 vs 1,132 candidate-snaps; 564
  exist only through the hole**, mostly 1.1–2.3 sd buckets the model prices above `y(1-m)`. The proxy is close but not
  the bot's model: at 14:40Z, Coinbase spot (45,883) admits 4 BTC buckets, no model admits 5 (the extra is B44250).
  Read it as "about half of the BTC/ETH book is the model's to veto", not as an exact count.
- **Has the hole ever opened?** No. 0 of 401 recorded ticks show a Coinbase or Deribit failure, and because of the
  engine behaviour above, a failure after the first success would leave `mdl` present (stale) rather than None. The
  `mdl is None` path needs a cold cache, a payload without `price`, or `price <= 0`.
- **T2, fade guard (planted).** A resting NO bid posted at YES 0.06 with the YES ask now 0.11: cancelled with `post`
  intact; **left resting with `post = {}`**. All 4 resting orders at 14:47Z have their y0 in memory (armed; the script's LIVE line checks this every run).
- **T3.** Cache `ts` vs payload time: Coinbase `time` and Deribit `usOut` are +63–66 s after `ts` (fetch inside the
  tick), so a bot can cross-check freshness from the payload once Engineering decides how `ts` should behave.

## Decision

Keep all three bots. No P3 hole has ever been open on this ledger, and replacing P3-06 now (18 fills, the only P3 bot
with a record) costs its track record for a path that needs a cold-cache feed failure. P3-06's W51 evolution
(Mon 12-14) gets a pre-registered single-change fix mutant: `if mdl is None and und in FEEDS: skip` with the skip
count in `ctx.log` (corollary 2). The fade-guard memory hole goes into the same evolution only as a second, separate
mutant if a memory reset is ever observed (`post` missing a resting token in `accounts/P3-06.json`), since one mutant
changes one thing. Every new P3 bot must pass the planted test: no feed → no BTC/ETH order; no memory → cancel.
