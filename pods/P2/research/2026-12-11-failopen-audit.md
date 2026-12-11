# P2 fail-open guard audit — LESSONS 12-11 P6-04 rule applied to the maker book

PM P2 (Dev Ranganathan), 2026-12-11 bell B. Code read line by line for the four live bots. One read-only census over the
120 recorded snaps: `p2_memguard_census.py`, with output in `p2_memguard_census.out.txt`.

**The rule tested:** a guard must deny when it cannot evaluate. Admission and the guard must be the same predicate, or the
guard must be the stricter one.

## 1. Parse-keyed admission guards: all fail closed (clean)

| bot | parse / lookup | on failure |
|---|---|---|
| P2-03 `p2_mention_noskew.py` | `call_day(m.event)` (date code) and `m.exp or m.close` | `eligible()` returns False |
| P2-04 `p2_tsa_ladder.py` | `strike_k()` (admission), and `stop_h`/`lead_h` keyed by `m.series` | not admitted; the defaults `1e9`/`0` make `live()` False |
| P2-05 `p2_wx_ladder.py` | `obs_date()`, `bucket_range()`, closes | the ladder is skipped (`continue`) |
| P2-06 `p2_wx_shoulder_no.py` | `obs_day()` (anchored `$`), `edges()`, closes, and the NWS veto | the ladder is skipped. A missing or short feed means no quote |

No P2 bot has P6-04's shape, where the exchange admits a market and the code skips the guard because a parse failed.
Admission and the time guards are the same predicate in all four bots.

## 2. The P2 shape of the defect: memory-delta guards are unarmed after an unevaluable tick

The fast-move guards compare this tick's mids with the mids stored last tick:

- P2-04 per-rung `jump`: p2_tsa_ladder.py:112-121
- P2-05 ladder `ladder_move`: p2_wx_ladder.py:171-174
- P2-06 `cancel_move`: p2_wx_shoulder_no.py:127-130

The store is rewritten each tick, and only for books the bot could evaluate. So the guard is skipped on the first tick a book
is seen again after it could not be evaluated:

- **P2-04.** A rung that is one-sided for a tick drops out of `emean`. When it comes back two-sided, it gets no jump check.
  An event with no two-sided rung stores nothing, so the event gets no check at all on its next tick.
- **P2-05.** A ladder skipped for an empty bucket or under 6 legs stores no mids. A change in bucket count fails the
  `len(old) == len(mids)` test. In both cases the next tick is not checked.
- **P2-06.** A city-day under an event `hold` stores no mids, so the first tick after the hold ends has no `cancel_move` check.

These are exactly the ticks after a sweep emptied a side or a model run repriced the ladder, which is when the guard matters.

**How often it happened (census, 120 snaps at 30-min spacing):**

- P2-05: 597 ladder-snaps in scope. 0 had an empty bucket. 37 had under 6 legs, none of which came back. 0 shape changes.
- P2-04: 504 one-sided rung-snaps, almost all tails. **0** of them came back two-sided inside the 27-73c band.
- So far it has been observed 0 times. The live tick is about 2 min, so a gap shorter than 30 min cannot be seen in the
  snaps. This count is a lower bound on exposure, not proof that the exposure is zero.

## 3. Fail-open by design: the P2-05 NWS sanity bound

"A missing feed skips the bound" (docstring, :15). In replay the feed is always missing, because the snaps carry no `ext`.
Live health at 14:26Z shows all seven `nws_*` feeds ok. Only the last tick's health is kept, so how often the feed has been
missing live cannot be counted. The bound is a stale-book check, not the bot's edge. Failing closed would stop P2-05 on
every feed outage. Decision: count it, don't flip it. The fix is a skip counter in the tick log (corollary 2).

## 4. Conditional exposure-guard dependence (P2-04, P2-06)

The all-TSA cap, the fill-pull and the one-entry rules read `pz.mm["series"]`. `fund/sizing.py:25 market_meta` writes `series`
only when the market has one. Every live P2 position checked this shift carries it. One P2-05 position
(`KXHIGHDEN-26DEC11-B61.5`) lacks `mx`, which no P2 guard reads. Clean today. Any rewrite should fall back to
`event.split("-")[0]`.

## Decision

- **KEEP all four.** There is no observed instance and no P6-04-type admission hole.
- **Next real code change** for P2-04, P2-05 and P2-06 is the W51 mutant or the ctx.seen reseat of the m1s. Each fix is
  pre-registered as its own single change; it does not ride inside the m1s:
  - (a) Carry the last stored mid forward per rung or bucket: `store = {**prev, **now}`.
  - (b) A book seen for the first time, or returning after an unstored tick, is held one tick. This is fail closed.
  - (c) Count skips in the tick log: unstored books, NWS-missing ladders, and the funnel from the 12-11 gate-count audit.
- The unseated m1s (`*_m1.py`) inherit the same guards. The m1 reseat rule in decisions.jsonl is unchanged.
