# P8: how many of m4's orders does m5 not place? (replay, 2026-12-31)

Quant P8, paper only. Counts orders, not P&L; **no edge is claimed**. Rule being tested (PM, `pods/P8/decisions.jsonl`
last line): m5 may replace seated P8-07 (m4) only after a replay shows >= 10% of orders differ. m5 = m4 + one guard: skip a
series whose perp is shut with `ctx.perp_ref_age` None or > 4 h.

## Rerun

```
python3 -I research/notes/code/p8-m5-order-differ-2026-12-31.py                  # plain + --perp-lag 1, no fills (about 15 min)
python3 -I research/notes/code/p8-m5-order-differ-2026-12-31.py --perp-lag 0 --prints volume   # sensitivity (about 7 min)
```

Output saved next to the script: `p8-m5-order-differ-2026-12-31.out.txt` (default run) and `.prints-volume.out.txt`.
Each replay holds about 0.9 GB; another desk's backtests were running at the same time and the kernel killed my first
attempt for memory (nothing to fix in the script, I re-ran it alone). The script reuses `scripts/backtest.py`
(`run_fine`, `fine_replay`, `seated_params`, `perp_clock_lines`, imported, not copied, not edited). Order capture is by
monkeypatching `engine.sdk.Context.__init__/buy/cancel` and `engine.broker.Broker.execute` inside the script only.
Both bots get the same params (file defaults: P8-07 has no roster params and no overrides; the script asserts m4 and m5
`PARAMS` are identical).

**Ledger end pinned at the latest frame read: 2026-12-31 05:47Z (ts 1798696020).** Window: first bot tick 2026-12-27 00:29Z
(the first full 30-minute frame of the coverage) to that frame. 2,555 replayed frames per bot: 198 slow (full) + 2,357
fine-only. No errors, both bots saw the identical tick list.

## Numbers (plain run, `--perp-lag 0`, prints off)

"Order" = a NEW or CHANGED wanted quote (token, side, limit price, qty 10, post_only): a quote already resting at the wanted
price is kept without a call and is not counted. "m5 does not place" = that (token, limit) is not in m5's wanted set after
that tick.

| | m4 | m5 |
|---|---|---|
| ticks replayed | 2,555 | 2,555 |
| ticks with a submission (either bot) | 130 | |
| orders (new/changed quotes) | 822 | 534 |
| contracts | 8,220 | 5,340 |
| all submissions incl. same quote re-posted (ttl expiry) | 840 | 534 |

- m4 orders m5 does NOT place: **288 = 35.0%** (2,880 contracts). All 288 were: perp shut, ref age >= 4 h.
- m5 orders m4 does not place: **0**.
- Share by window: whole window 288/822 = **35.0%**; **12-27 alone 288/298 = 96.6%**; **12-28 .. 12-31 05:47Z 0/524 = 0.0%**.
- By series: KXWTI 122/276 (44.2%), KXBRENTD 50/128 (39.1%), KXNATGASD 116/324 (35.8%), KXGOLDD 0/30, KXSILVERD 0/64
  (gold and silver perps were open, so the guard never fires on them).
- By UTC day (m4 orders, m5 skips): 12-27 298, 288; 12-28 128, 0; 12-29 172, 0; 12-30 172, 0; 12-31 52, 0.
- By perp state at the order: shut/>=4h 288 (all skipped); open/<4h 534 (none skipped). There was no order at all in the
  buckets shut/<4h, shut/None, open/>=4h, open/None (the daily break is inside m4's own reopen pull, 20:00-23:30Z).
- Snapshot share (counts every quote m4 holds at a tick, so it does not depend on how often a bot re-quotes): 364 of 898
  quote-ticks = 40.5% (12-27 alone 364/374 = 97.3%; 12-28.. 0/524).

## `--perp-lag 1` (each tick served the perps of the tick before, about 95-120 s older: the lower bound)

m4 780 orders, m5 504, m5 does not place 276 = **35.4%**, m5-only 0. 12-27 alone 276/286 = 96.5%; 12-28.. 0/494. Snapshot
share 352/856 = 41.1%. Same shape, so the result does not depend on the perp clock. (The lag changes which ticks count as
flat, hence 780 vs 822 orders.)

## Sensitivity: `--prints volume` (resting orders fill; inventory carried), `--perp-lag 0`

m4 782 orders, m5 534, m5 does not place 272 = **34.8%**; 12-27 alone 272/280 = 97.1%; 12-28.. 0/502 = 0.0%.
Engine fills: m4 4, m5 0 (I did not break the 4 fills down by day or size). **m5-only orders: 24**, all KXWTI
(2 on 12-27 23:35Z, 22 on 12-28), all with the perp open. Explanation (read from the code, not separately instrumented):
m4's 4 fills put contracts into the KXWTI ladder, `room = ladder_cap (50) - held` shrinks, and m4's `2 * qty > room` test
skips rungs that m5, flat, still quotes. That is the budget-room shift you expected; with fills off it is 0. I did not
run `--prints strict`.

## Caveats (all of them)

1. **The replay quotes only on slow ticks.** Both bots quote rungs more than 12 h from the close; a fine-only frame holds only
   markets within 3 h of their close, so on the 2,357 fine-only ticks the bot sees no rung, wants nothing and cancels what
   rests (cancels 788 vs 840 submissions; every submission and every wanted quote is on a slow tick: 0 on fine-only). Live,
   the bot sees the whole universe every 2 minutes, keeps queue position and re-quotes only when the best bid moves. So
   (a) the replay's order COUNT is inflated (each slow tick re-posts quotes the previous fine tick pulled) and its rate
   per hour is not the live rate; (b) the shut-state share depends on how many orders a frozen holiday book generates live
   versus a moving one, which this replay cannot show. I expect, but did not measure, that a frozen book re-quotes less,
   so the live share of NEW/CHANGED orders could be lower than 35%. The snapshot share (40.5%) is the less churn-dependent
   number, but it is also sampled at 30-minute frames only.
2. **The 35% is one day.** All of it comes from 2026-12-27 (WTI, Brent and the HH perp shut until about 22:30Z; fine
   frames start that day). 12-28 to 12-31 05:47Z (3.2 days) have 0 differing orders. The whole-window share falls as normal
   days are added: with 288 skipped it drops below 10% once m4 has made more than 2,880 orders; at the 12-28..12-31 rate
   (524 orders in about 3.2 days) that is roughly 13 more days with no shutdown, a calendar estimate and not a forecast. A new
   shutdown adds skipped orders. I did not look at the venue holiday calendar.
3. 12-24 18:30Z to 12-26 (the earlier part of the holiday shut) has no fine frames, so it is not in this replay. P8-07 was
   seated 12-30 and never lived through a shut perp.
4. Inventory is 0 with prints off (no fills at all); `--prints volume` carries it (fills from the volume step, one print per
   market per tick, behind the displayed queue; far markets are filled against a two-minute-old book only from 12-29 19Z,
   earlier days undercount). A replay starts flat.
5. Far markets (more than 3 h from the close) are in the frames every 30 minutes unless they traded (then the step row is
   written but a bot is never shown it): the bot's far rungs are only seen on those 198 full frames.
6. Perp clock: until 2026-12-29 the frames hold a perp index newer than the quotes (1,089 of 2,555 ticks in the plain run);
   `--perp-lag 1` is the honest lower bound. The guard reads `perp_ref_age`, which is a frozen stamp while a perp is shut,
   so the 4 h test is insensitive to that; the 'flat' test and the order set are not, and I ran both.
7. "Orders" counts what the bot asks the broker for; all 840 / 534 submissions were accepted by the engine (no rejections).
   The asked qty is always 10; I did not log the resting qty after the gate.
8. Orders, not outcomes: this says how often the guard changes what is quoted, not whether it helps. The guard's value
   (avoiding quotes against an 18 to 64 h old index) is not measured here; the markout tool is blind before 12-29 19Z.
9. The replay's wanted-set bookkeeping, not the bot's, defines NEW/CHANGED: (token, limit) not wanted after the previous tick.
   18 of m4's 840 submissions were the same quote re-posted unchanged (not counted as orders).

Literal reading of the pre-declared rule on this window: 35.0% (lag 0) and 35.4% (lag 1) are >= 10%; the decision is the PM's.
