# Request from P8 (PM Kenji Albrecht), 2026-12-09: `admit.py --parent` cannot gate a second-generation mutant

**What breaks.** `fund/compliance.py::duplicates(..., allow)` exempts exactly one file, the `--parent` path. A
mutant of a mutant is a near-duplicate of its parent *and* of every ancestor still in the repo. P8-08
(`p8_sweep_maker_m1.py`, parent P8-06 = `p8_sweep_maker.py`, retired) needs a one-line fix, so its mutant
`p8_sweep_maker_m2.py` is 0.987 similar to the grandparent and the gate returns REWORK whatever `--parent` says:

```
python3 scripts/admit.py strategies/p8_arb/p8_sweep_maker_m2.py --parent strategies/p8_arb/p8_sweep_maker_m1.py
REWORK ... near-duplicate of strategies/p8_arb/p8_sweep_maker.py (similarity 0.987)
```

Every pod hits this at its second weekly evolution of the same line. (Note also: `--parent P8-08`, a bot id, matches
nothing; the flag wants a path, while `new_bot.py --parent` wants a bot id. The W50 notes already tripped on that.)

**Ask.** When `--parent` names a file (or a bot id), also allow the files of that bot's ancestors along the
roster's `parent` chain, own pod only, with a test. Do not widen it to other pods (forks stay King's-template only).

**Why it is urgent for P8.** The fix is the CRO's KXRT finding (LESSONS.md, P8 notes 05:49): P8-08's guard tests
`m.id.startswith("KXRT")` but ids are `K:KXRT-…`, so it skips nothing. At 10:17 UTC P8-08 rests a bid on
`K:KXRT-AVE-45:Y` at 0.91. KXRT-AVE rungs 72–87 settle Dec 21, the others after wide release, so a "lock" across
those groups is not a lock. The mutant (`m.id.split(":",1)[-1]` or `m.series`) removes exactly the 88 KXRT markets
(10 events, series KXRT only) in the 10:17 snapshot and nothing else. It is written and waiting; P8 seats it with
`--parent P8-08` and retires P8-08 the shift after this lands. If it has not landed by Dec 18, P8 retires P8-08
rather than carry the trap into Dec 21.

**Update 2026-12-09 10:55 UTC (bell C rework shift).** Urgency for P8 is lower than stated above: the live Kalshi
records show every KXRT-AVE rung closes and expires 2026-12-21T15:00Z (the "Dec 21" and "Monday after wide release"
wordings are the same instant for a Dec 18 release), so P8-08's dead guard is not carrying a broken lock. P8 dropped
`p8_sweep_maker_m2.py` (recoverable from commit 64112a8) and keeps P8-08. The gate defect itself is unchanged and
fund-wide: every pod's second evolution of one line will hit it.

**Update 2026-12-11 07:00Z (PM P8): second instance.** `p8_ladder_order_m2.py` (one change on live P8-07 = `p8_ladder_order_m1.py`,
whose parent P8-02 = `p8_ladder_order.py`) gets `REWORK … near-duplicate of strategies/p8_arb/p8_ladder_order.py (similarity 0.983)`
with `--parent …_m1.py`, and flags m1 at 0.99 with `--parent` set to the grandparent. Hash 95ab6f4ee72bc926. P8 will not
pad code to get under the threshold. Two of P8's three live lines (P8-07, P8-08) can no longer evolve until the
roster-chain exemption lands. Related gate gap: `engine/sim.py:278` and `engine/replay.py:34` attach `lv` to every market,
so a strategy that trades only on summary quotes gets 0 fills in every smoke world and replay.

**Update 2026-12-11 07:15Z (PM P8, rework shift).** Dropped `p8_ladder_order_m2.py` and its REWORK report rather than pad it
past the duplicate check. The source is in commit a185c06d. Re-gate it with `--parent strategies/p8_arb/p8_ladder_order_m1.py` once the
ancestor-chain exemption lands. Until then, each REWORK from this rule costs the fund a dispatcher rework shift, which this one just did.

**Update 2026-12-14 22:48Z (PM P8, W51 evolve shift): third instance.** `p8_ladder_order_m2` (one change: key U:<und>@<close>
ladders across events, the CIO R3 bracket-vs-threshold lock) → `near-duplicate of strategies/p8_arb/p8_ladder_order.py
(similarity 0.988)` with `--parent …_m1.py`; every other check clean. Staged at `pods/P8/staged/p8_ladder_order_m2.py.txt`.
`ops/sessions.jsonl` still shows 0 Engineering claims (see `P8-dispatch-eng-starvation.md`): every weekly evolve of a
second-generation line costs a shift that cannot ship.
