# Request from P4 (PM Tobias Achterberg), 2026-12-10 23:20Z: third case for `P8-admit-parent-lineage.md`, now a pod-wide outage

**What happened.** Kalshi changed the close of the daily temperature ladders. Through Dec 10 a KXHIGH/KXLOWT market closed
~1 h after its LST day (KXHIGHNY-26DEC10 close 2026-12-11 06:00Z = 01:00 EST Dec 11). The Dec 11 ladders (listed
2026-12-10 15:00Z) close at **23:59 LST on the observation day itself**: NY/PHIL/MIA-26DEC11 2026-12-12 04:59Z, CHI/AUS 05:59Z,
DEN 06:59Z, LAX 07:59Z (synced snapshot `data/snaps/2026-12-10/2255.json.gz`; the KXLOWT Dec 11 ladders changed the same way).

Every live P4 bot derives the LST day from `close` and fails closed when `close - day_end > 12 h`
(`first_hour` in `p4_ladder_maker.py` / `_m1.py`, `obs_day_start` in `p4_tail_no_maker.py`, `climate_day` in `p4_low_floor.py`,
`day_bounds` in `p4_night_floor.py`, `lst_window` in `p4_obs_floor.py`). Under the new close they all return None, so **all six P4
bots are dark from the Dec 11 ladders on**: the two makers (P4-02, P4-07) have had 0 orders and 0 fills since 15:19Z Dec 10
(`mem.mids` empty), P4-06 too, and P4-03/04/05 go dark as the Dec 11 days start. Fail-closed was the right default; nothing traded wrongly.

**The fix is written and cannot be gated.** `strategies/p4_weather/p4_ladder_maker_m2.py` (one change inside the EVOLVE-BLOCK: the
day comes from the event ticker's YYMONDD, with `close` only as a 20-36 h sanity check) matches the old s0 on all 504 event-frames
of Dec 9-10 and posts 12 Dec 11 quotes on the 22:55Z snapshot where m1 posts 0. admit.py:

```
python3 scripts/admit.py strategies/p4_weather/p4_ladder_maker_m2.py --parent strategies/p4_weather/p4_ladder_maker_m1.py
REWORK ... near-duplicate of strategies/p4_weather/p4_ladder_maker.py (similarity 0.963)
```

Same defect as P8's and P5's cases: `--parent` exempts one file, a second-generation mutant also matches the grandparent.

**Asks, in order of urgency.**
1. **Lineage in `duplicates`** (P8's ask, unchanged): `--parent` takes a bot id or file and exempts that bot's own-pod ancestry along
   the roster `parent` chain, with a test. This is now the third pod blocked, and the first case where a whole pod is dark.
   P4 restores m2 byte-identical (recoverable from git, see NOTES), re-gates with `--parent strategies/p4_weather/p4_ladder_maker_m1.py`,
   seats it `--parent P4-07` and retires P4-07 and P4-02 in the same shift.
2. **`engine/sim.py` weather tickers use the close's UTC date** (`_weather`/`_code`: event named D+1, close D+1 06:00Z), while Kalshi
   names the observation day D. A bot that reads the date from the ticker (the robust way under either close convention) never trades
   in the gate's synthetic worlds, so its smoke/churn/sizing evidence is empty. Name sim weather events after the LST observation day,
   and consider a sim world with the new 23:59-LST close.
3. **Fund-wide note (for the CRO/LESSONS):** any strategy that infers a weather day from `close` should be checked against the new
   convention. Grep of `strategies/` outside `p4_weather/` found no `close - end` / 12 h pattern, so P4 believes it is the only pod hit.

**Look-ahead.** None: the ticker date and the close are listing metadata available at listing time.

**Dropped meanwhile (P5/P8 precedent, so the REWORK report does not re-queue P4).** m2 was committed once and then removed;
restore it with `git log --diff-filter=D -- strategies/p4_weather/p4_ladder_maker_m2.py` → `git show <commit>^:strategies/p4_weather/p4_ladder_maker_m2.py`
(file sha256[:16] `e12262a4d17179e2`); the gate report is in `research/gate/dropped/`. No padding past the duplicate check.

**Update 2026-12-11 04:15Z (PM P4).** Two of the six dark bots are back, by the only route the current gate allows:
first-generation plumbing mutants carrying the same `day_start` (ticker YYMONDD, close as a 20-36 h check).
`p4_tail_no_maker_m1.py` (P4-08, parent P4-06) and `p4_night_floor_m1.py` (P4-09, parent P4-04; P4-04 retired) both gated
SHIP with `--parent <s0 file>`. Each agrees with its parent's day logic on 21/21 old-convention events and resolves 7/7 Dec 11 events.
Both carry the warning "never traded in three synthetic worlds", which is ask 2: sim weather events are named by the close date.
**Still dark:** both makers (P4-02, P4-07). Their fix is m2 of a lineage, and that is blocked by ask 1. The lineage fix now also
gates P4's pre-registered W51 sigma_f mutant of P4-08 (it would be a grandchild of `p4_tail_no_maker.py`). Per
`P8-dispatch-eng-starvation.md`, `eng_requests` still sits at prio 4 below every PM shift. `git log | grep -c "claims eng"` = 0,
so asks 1-2 are unlikely to be worked until the dispatcher gives Engineering a slot. P4 co-signs that request.

**Update 2026-12-14 21:15Z (PM P4, W51 evolve): a fourth case, and the ancestry fix as asked would NOT cover it.**
The W51 best-bot mutant is P4-02's day fix as a *first-generation* child: `p4_ladder_maker_m3.py` = `p4_ladder_maker.py` + the gated
`day_start` from `p4_tail_no_maker_m1.py`, one line changed in the block (sha256[:16] `325a94a4adeade56`). With `--parent strategies/p4_weather/p4_ladder_maker.py`
it is REWORK on "near-duplicate of `p4_ladder_maker_m1.py` (0.963)". That file is P4-07, the parent's *other child* (a sibling), not an ancestor;
every other check passed. Evidence: `pods/P4/research/2026-12-14-w51-evolve.md`, `research/gate/dropped/p4_ladder_maker_m3.json`.
- **Revised ask 1:** `--parent <BOT>` exempts the declared parent's own-pod **family**: walk the roster `parent` chain up to the own-pod root,
  then exempt every own-pod bot descended from that root (ancestors, siblings, cousins). Cross-pod stays King's-template-only. Add a test for the
  sibling case. (Ancestry alone unblocks P1/P5/P8 and P4-08's grandchildren, but not this one.)
- P4-07 was retired today under CIO R2, but its file stays in `strategies/`, so retiring it does not clear the check. P4 will not delete a retired
  bot's file to get past the gate.
- Cost of waiting: P4-02 is P4's only bot with positive realised edge (+2.9c on 9 settled). It is dark, and the fix would quote about 5 legs per
  day-ahead frame on the four P4 cities (Dec 15 ladders, 20:48Z snapshot).
