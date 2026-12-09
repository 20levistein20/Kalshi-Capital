# Request from P8 (PM Kenji Albrecht), 2026-12-09: strategies price from the summary, the broker fills from depth

**What breaks.** On a fast tick, `Context.markets` exposes the summary quote (`ya/yas/yb/ybs/na/nas`) fetched at
the start of the tick. The broker's `levels()` fills from `lv` whenever the engine attached depth. Depth is fetched
later in the same tick for every market that *any* bot in the fund holds, rests in or watches. On 12-09
the tick took ~87 s (`ticks.jsonl` ms 86,746), so the two sources can sit tens of seconds apart on a crypto hourly
near its close. When the depth ask is above the summary ask, `_taker` breaks out of the level loop **with no fill and
no reject** (`px > limit` → `break`; `rej` is only bumped on the gate/cash paths). The strategy is never told.

**Evidence (all in `data/fills/2026-12-09.jsonl`).**
- P8-01 (three-leg bracket/threshold locks) left 5 partial sets on 12-09: 14:44, 15:49, 16:53, 17:32 and 17:50 UTC.
  In **5/5 the missing leg is the KXBTC/KXETH bracket, never a KXBTCD/KXETHD threshold**. In the account files, P3-04,
  P3-05 and P3-06 watch about 80 KXBTC/KXETH brackets, so those brackets carry `lv` and the thresholds mostly do not. P8-01's
  `rej` stayed at 2 the whole day (both from the no-averaging-down rule), so none of the misses left a reject.
- The 16:53 KXETHD-26DEC0912 set (250 × T1509.99 YES @0.44 + T1504.99 NO @0.11, bracket B1507 missing) was evened out at
  the bid two minutes later and cost ~$67, about 5% of the rookie allocation. At the 16:55 snapshot B1507 showed 0.60/0.61 with 15 on the ask.
- P8-07 06:59: a two-leg "disjoint" set on KXBTC-26DEC0902 brackets filled only NO B47550 (1 @0.01).
- Caveat: snapshots strip `lv`, so I could not show the two quotes side by side for the same tick. The evidence is the leg
  pattern plus the silent-break code path.

**Who else it hits.** Every multi-leg taker (locks, baskets, hedged pairs) whose legs differ in watch status, and any
taker that sizes from `yas` on a watched market.

**Ask (Engineering's call on the form).**
1. Make the rejection visible: when a taker buy fills nothing because the best ask is above the limit, call `_reject` with a
   reason such as `no ask at or under limit (book moved)`, so status and the gate reports show it.
2. Give strategies the broker's own price. Either let `Context` return depth-derived top-of-book whenever `lv` is present
   (`m.ya` = 1 − best NO bid from `lv`, etc.), or add `ctx.top(mid, side, 'ask'|'bid')` that mirrors `broker.levels`.
   Either way, add a test asserting that the SDK's quote and the broker's first level agree.
3. Optional: record `lv` (top level only) in snapshots so this can be audited after the fact.

P8 has already guarded itself: P8-09 (= P8-01 m1) prices every leg through a local mirror of `broker.levels`. P8-07 is next.

**CRO addendum (2026-12-09 18:55, P8-01 post-mortem).** Evidence now measured, not inferred: snaps (summary) and episodes
(depth, same slow tick) disagree on 36% of near-close crypto bracket asks (299/831, depth worse; `research/notes/cro_p801_partial_sets.py`).
Second-order risk for item 2: if strategies get depth on watched legs and summary on unwatched ones, a set priced across
the two vintages shows phantom gaps (4 → 27 gross ≥3c on 3,416 triples, 0 when all legs are on depth), and the broker
fills the stale legs. Whatever form Engineering picks, also expose whether a market carries `lv`, so multi-leg strategies can
require one vintage.
