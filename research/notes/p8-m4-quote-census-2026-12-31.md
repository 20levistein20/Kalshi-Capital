# P8-07 (m4) quote census: what four pre-declared filters would have removed (2026-12-31)

Quant P8, paper only. A census of what m4 quotes, **not P&L, no edge claim, no new bot**. Requests (6), (7), (8) of
`pods/P8/desk/2026-12-31.md` plus the R4 silver-perp gap.

Files: script `research/notes/code/p8-m4-quote-census-2026-12-31.py`, full output
`research/notes/code/p8-m4-quote-census-2026-12-31.out.txt` (162 lines; every number below is in it). Rerun
(about 6 min, 0.9 GB, one replay): `python3 -I research/notes/code/p8-m4-quote-census-2026-12-31.py`. A second run gave a
byte-identical output file.

## Setup (same as the order-differ script, m4 alone)
`scripts/backtest.py` `run_fine`/`fine_replay`, `--mode fine` equivalent, prints off (no fills), perp-lag 0, first frame
2026-12-27 00:00Z, file-default params. **Ledger end pinned at the latest frame: 2026-12-31 19:46Z (ts 1798746396)**; 2,931
frames replayed (225 full 30-minute + 2,706 fine-only), 0 errors. "Quote" = NEW or CHANGED wanted quote (token, limit), the
order-differ definition. **Check: the quotes up to its pin (05:47Z) are 822 / 8,220 contracts, 298/128/172/172/52 by day:
identical to the order-differ run.** To 19:46Z: **872 quotes = 8,720 contracts** (10 lots each; contract shares equal quote
shares), 12-27 298, 12-28 128, 12-29 172, 12-30 172, 12-31 102. All 872 were made on full 30-minute frames (0 on fine-only).

Definitions that matter: a quote is one side of one rung (a rung quoted both sides = 2 quotes). **`new` flag: the market record
carries one** (`engine/model.py`: "1 if listed in the last 24 h"; set by the fetch, kept in frames; absent = not new), plus an
`open` time. So the "first frame in which the id appears" fallback was not used. LOO neighbours: other rungs of the event with
`yb` and `ya` present and spread <= 6 ticks, nearest strike below and above (strike from the ticker), linear in strike; one side
missing = not computable (counted, kept by R2). Perp state is m4's own: shut (open flag 0) or flat (open flag 1; m4 quotes
nothing in "moving"/"unknown").

## Headline (whole window, 872 quotes / 8,720 contracts)

| rule (fixed in advance) | quotes removed | share | contracts | remain (quotes / contracts) |
|---|---|---|---|---|
| R1 spread > 10c | 16 | 1.8% | 160 | 856 / 8,560 |
| R2 abs(mid - LOO fair) > spread/4 | 210 | 24.1% | 2,100 | 662 / 6,620 |
| R3 market `new` flag = 1 (listed < 24 h) | 478 | 54.8% | 4,780 | 394 / 3,940 |
| R4 perp ref age > 4 h | 288 | 33.0% | 2,880 | 584 / 5,840 |
| **union R1 or R2 or R3 or R4** | **790** | **90.6%** | **7,900** | **82 / 820** |

R2 is computable on 760 of 872 (not computable 112 = 12.8%: no rung above 34, no rung below 66, neither 12; they stay).
R2 fires on 210 of the 760 computable (27.6%). Overlap: 380 quotes (43.6%) are removed by R3 alone, 184 (21.1%) by R4 alone,
20 by R2 alone, 4 by R1 alone; 82 by none.

**R3 as pre-declared is nearly degenerate**: ladders list about 10:00Z the day before and m4 only quotes rungs more than 12 h from
the close, so almost every quote is inside the flag's 24 h. By UTC day R3 removes 0% on 12-27 (all quotes older than 24 h),
100% on 12-29 and 12-30. It cannot tell a fresh listing from a day-old rung. Market age at the quote (descriptive): < 1 h 42
quotes (4.8%), 1-6 h 152, 6-24 h 284, >= 24 h 394. Supplementary, declared before the run and **not** one of the four: R3b =
opened within 60 minutes of the tick removes 42 (4.8%); union R1|R2|R3b|R4 removes 444 (50.9%), remaining 428 / 4,280; union
without R3, R1|R2|R4, removes 410 (47.0%), remaining 462 / 4,620.

## By UTC day (quotes removed, share of that day)

| day | quotes | R1 | R2 | R3 | R4 | union | remain |
|---|---|---|---|---|---|---|---|
| 12-27 | 298 | 0 | 106 (35.6%) | 0 | 288 (96.6%) | 290 (97.3%) | 8 |
| 12-28 | 128 | 0 | 20 (15.6%) | 42 (32.8%) | 0 | 58 (45.3%) | 70 |
| 12-29 | 172 | 2 (1.2%) | 26 (15.1%) | 172 (100%) | 0 | 172 (100%) | 0 |
| 12-30 | 172 | 0 | 40 (23.3%) | 172 (100%) | 0 | 172 (100%) | 0 |
| 12-31 (to 19:46Z) | 102 | 14 (13.7%) | 18 (17.6%) | 92 (90.2%) | 0 | 98 (96.1%) | 4 |

Without R3 (R1|R2|R4): 12-27 97.3%, 12-28 15.6%, 12-29 16.3%, 12-30 23.3%, 12-31 31.4%. R2 not computable by day: 4, 22, 32,
28, 26 (of the day's quotes). By series (union / R2): KXWTI 85.8% / 41.9%, KXBRENTD 97.0% / 33.3%, KXNATGASD 89.5% / 6.2%,
KXGOLDD 100% / 19.0%, KXSILVERD 100% / 12.5% (per series, per series x day tables in the output).

## Request 8: quotes on rungs wider than 10 cents (R1)
16 of 872 quotes (1.8%, 160 contracts), on 7 distinct rungs. By series: KXGOLDD 8 of 42 (19.0%, 80 lots; 3 rungs, max spread 96c),
KXWTI 6 of 310 (1.9%, 60 lots; 3 rungs, max 50c), KXNATGASD 2 of 324 (0.6%, 20 lots; 1 rung, max 77c), KXBRENTD 0 of 132,
KXSILVERD 0 of 64. 808 of 872 quotes (92.7%) sit on 4-cent books; the over-10c ones are 16 quotes in a spread histogram that
otherwise stops at 9c. By day: 2 on 12-29 and 14 on 12-31 (8 gold, 6 WTI). In this replay m4 quoted no 35c-spread Brent rung
(see the coverage caveat).

## R4 by series (the silver-perp gap)
Ref age > 4 h: KXBRENTD 50 of 132 (37.9%), KXNATGASD 116 of 324 (35.8%), KXWTI 122 of 310 (39.4%), **KXGOLDD 0 of 42 and KXSILVERD 0
of 64** (all 288 are 12-27, perp shut, age >= 24 h; the ages of the 288 are all in the >= 24 h bucket). Every R4 quote has the
perp open flag at 0, so in this window "whatever the open flag says" adds nothing: 0 quotes with the perp open and age > 4 h,
0 with age None. The silver (and gold) perp ref was fresh (< 5 min) on all 106 gold and silver quotes. The silver gap was
**not seen in these frames**; I did not look at silver on any day before 12-27 or in the live ledger.

## R2: three removed, three kept (picked by a rule fixed in advance: the 10th/50th/90th percentile of r = |dev|/(spread/4))
Removed: (1) 12-28 00:37Z NATGAS T2.980 NO @0.45, rung 0.52/0.56 (4c), mid 0.540, neighbours T2.975 0.560 and T2.985 0.495
(1 tick), LOO 0.528, dev +1.2c vs spread/4 = 1.0c, r 1.25. (2) 12-27 01:31Z BRENT T87.50 NO @0.27, rung 0.70/0.74, mid 0.720,
T87 0.820 and T88 0.580, LOO 0.700, dev +2.0c, r 2.00, perp shut age 54.5 h. (3) 12-28 10:52Z BRENT T86.50 NO @0.11, rung
0.86/0.90, mid 0.880, T86 0.910 and T88 0.655, LOO 0.846, dev +3.4c, r 3.37, listed 0.9 h earlier.
Kept: (1) 12-31 16:22Z WTI 27JAN04 T80.49 NO @0.44, rung 0.53/0.57, mid 0.550 = LOO 0.550, dev 0.0c. (2) 12-30 23:55Z NATGAS
T2.845 NO @0.80, rung 0.17/0.21, mid 0.190, LOO 0.187, dev +0.3c, r 0.25. (3) 12-27 19:28Z BRENT T88.50 NO @0.52, rung
0.45/0.49, mid 0.470, T88 0.640 and T89 0.315, LOO 0.478, dev -0.8c, r 0.75.
What the numbers say about the rule: on a 4-tick book spread/4 is **1.00c = one tick**, and 724 of the 760 computable quotes
are 4-tick; the median |dev| is 0.5c and the 90th percentile 2.25c, so R2 there fires on a deviation of more than 1c, which a
2-3 tick-wide neighbour mid and the curvature of the ladder produce without any staleness. Signed split of the 210 fires:
rung mid < 0.2: 32 fires, all with mid **below** LOO (mean signed dev of all computable in that bucket -0.68c); rung mid > 0.8:
20 fires, all **above** (+1.81c); mid 0.2-0.8: 158 fires, 66 above / 92 below. The tail fires are the sign a chord across a
sigmoid ladder gives. I did not test whether R2 selects losing fills; nothing here measures that.

## The live T86 NO case and a coverage caveat
**The replay does not contain the 12-31 ~09:47Z KXBRENTD T86 NO quote.** The replay reads only 30-minute full frames for quoting
(the fine-only frames carry rungs within 3 h of close; the live bot ticks every 2 minutes). On the 09:10Z and 09:41Z frames the
T86 rung reads 0.55/0.90 (35c), `new` 1, perp ref age 0.54 h and 0.82 h, and m4's own state line says Brent perp **moving** on
both (`BRE:mo`), so m4 quoted no Brent rung there (at 09:41Z, ranking T86 first of 3 eligible rungs, 3 of 8 rungs two-sided).
The live bot saw the perp as flat at 09:47Z. The only T86 quotes in the replay are at 12-30 13:07Z (YES @0.33, NO @0.65, 4c
book, R2 and R3 fire, R1 and R4 do not). So the census **does not count the live failure case**; I did not diagnose why the
replayed perp tape reads "moving" where the live tape read flat, and 12-31 10:12Z already reads 0.96/0.99 with no `new` flag.
R1 and R2 as written would both have removed the live quote (35c, mid 0.725 vs ladder about 0.97 at 10:10Z, per the desk note),
but that is from the desk note's numbers, not from this replay.

## Looks and what was not checked
Looks taken: **1** inspection of one frame's market records (field check, before any run); **4** runs of the census whose
output I read (the first printed the full table; the next two only added descriptive diagnostics: the R2 sign split, the
09:10-10:30Z coverage block, m4's rung ranking, m4's own log line; the fourth is the final file); **1** identical rerun (diff
only). The four rules, their thresholds and the example-picking rule were written in the script before the first run and
never changed. R3b and the "R1|R2|R4" union are extra lines declared in that same script before its first run.
Not checked: fills (prints off; the 4 live fills / 19 lots are not matched to flags here, so "how many of the 19 lots were on
> 10c rungs" is **not answered**; the replay quotes 160 lots on > 10c rungs and that is a different count); markout or P&L of
any removed or kept quote; whether the quotes were accepted by the engine; the 2-minute fast-tick quotes the live bot posts
between the 30-minute frames (the census is a 30-minute sampler: 872 quotes is not the live order count); perp-lag 1;
`--prints volume|strict`; other desks' series; any date before 12-27; the hold-out (never touched).
