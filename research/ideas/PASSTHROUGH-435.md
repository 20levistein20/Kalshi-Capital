---
id: PASSTHROUGH-435
title: Is the "no loser yet" wing premium on the AAA daily fuel ladders (KXDIESELD diesel NO on 0-10c rungs, +2.07c, 11 events) a repeatable longshot-NO premium? One pre-registered cell (KXAAAGASD+KXDIESELD, NO on YES-mid 0-10c rungs, last quote 0.5-1.5 h before the close) with a hold-out before 2026-08-22 and a forward kill; the favourite-YES mirror is a measured null
family: passthrough
desk: P4
mandate: P4
author: researcher subagent for the Head of Research (bandit arm passthrough)
status: open
claimed_by: null
created: 2026-12-30
---

## Correction to the brief (read first)
KXDIESELD is **not a wholesale diesel ladder**. It is the *daily AAA national-average retail diesel* ladder: the engine tags it `und: AAADSL`
(`data/snaps`/panel record), the title is "Will Diesel Price on December 20, 2026 be above $5.060?", rungs are 0.5c apart ("strictly
greater" in the AAA series text; `data/meta/rules.json`: "If the Diesel Price on December 25, 2026 is above $4.965, then the market resolves
to Yes"; the sibling year-end/max/min series say "AAA national average price for diesel"). Kalshi's own record of the 12-31 event read
through the public connector today (`get_market KXDIESELD-26DEC31-T4.900`): `close_time` 2026-12-31T04:59:00Z (= 23:59 ET on the 30th),
`expected_expiration_time` 2027-01-07T08:30:00Z (the backstop; the result is filed 1.8-14.4 h, median 7.6 h, after the close:
`research/notes/code/passthrough-435-inventory.out.txt`), the rule text names no source (the AAA reading is the engine's and the sibling series'
statement: **not verified from a Kalshi terms page**, see Sources). So the market closes the evening BEFORE the date it is named for
(23:59 ET, 03:59Z in summer, 04:59Z in winter; KXDIESELD's Aug-Oct closes were 05:59Z for 76 of 139 history events) and settles on the AAA number
published the next morning; "0-2 h before the close" is 22:00-24:00 ET on the day before. There is no perp and no wholesale input in this cell: it
is a pure calibration cell of a ladder about a number that moves by under a cent a day.

## Hypothesis
One claim, one cell (all of it fixed before the hold-out was run, below): **on the AAA daily ladders (KXAAAGASD, KXDIESELD pooled by close day), a taker who
buys NO on every two-sided rung whose YES mid is under 10c (spread at most 5c) at the last quote 0.5-1.5 h before the close, and holds to the AAA
print, earns about +2c a contract after the taker fee, because such a rung loses (the print lands above the strike) far less often than the 1-9c YES bid
implies.** The 6-24 h and 2-6 h cells and the favourite-YES mirror that the calibration table lists next to it are NOT claims of this idea: they are
measured below and do not replicate.

## Mechanism (why the edge exists and who is on the other side)
Counterparty: the **resting YES bid** at 1-9c on a strike above the ladder's centre in the last hour; the taker sells it the right to the print for
1-9c when that right wins about 0.5% of the time (1 of 180 events, below). Who rests there is **not identified**; I can name the two candidates and what
each predicts, and the data cannot yet separate them:
1. *Ladder-wide width left in the quotes:* ladder makers quote the evening ladder with a width set earlier in the day. At the 0.5-1.5 h frame the
   ladder's implied sd (from its own 16/84% crossings) has median 0.43c while the print's miss against the ladder centre is rms 0.40c, and
   sd(z) of z = (print - centre) / ladder sd is 0.60 (97 of 233 events where both crossings exist: a selected, wide-ladder subset; `passthrough-435-tests.looked.out.txt`
   section 2). A width error pays on BOTH wings, so the YES-favourite mirror must pay too. It does not (3 losing events against 5.27 expected, P 0.22): see
   the drift check below, which shows the sample fell on 71% (diesel) / 66% (gas) of days, which hurts YES on low strikes and not NO on high strikes.
2. *A longshot-NO premium:* lottery-style YES bids on the first rungs above the centre in the hour with least time left. It predicts a one-sided cell with
   NO paid on both up and down days: measured NO 0-10 on days the print rose: +2.22c, 47 events, 0 losers; fell: +2.50c, 129 events, 0 losers; the one
   loser was a flat day (`passthrough-435-drift.out.txt`). It predicts nothing about YES 90-100, which is what is seen.
The markout tool's flow table for these two series (5 days only, "TOO FEW DAYS: count nothing", `scripts/markout.py --series KXDIESELD,KXAAAGASD --by und
--split band`, run today) shows takers who PRINT on rungs under 15c losing 1.0c (diesel) and 2.2c (gasoline) a contract to the settlement and the
incumbent resting at the touch winning +0.7c / +1.8c: consistent with a maker earning the wing, not with a retail lottery buyer; it is 5 days and the
tool counts nothing. So the honest mechanism line is: the payer is the quote at the YES bid, a maker or a stale order; we do not know which; and **the
NO taker here is a taker into a wing a maker also earns**, which is why the hold-out, not the story, decides.

## Markets and data
- Series KXDIESELD and KXAAAGASD (strike type `greater`, 0.5c grid, fee multiplier 1). Close 23:59 ET the evening before the date named.
- Samples (`panel.frames`, `panel.history_frames`, `panel.outcomes`, `panel.prints`), by the event's close:
  - **discovery** (recorded, real displayed size): closes 2026-12-20 to 12-30, 11 close days (the 11 events of the brief). Used to name the cell.
  - **looked** (Kalshi hourly candles, closing quote of the hour, size 0): closes 2026-08-22 to 12-19, 120 close days. Other desks have already looked at
    these months (PASSTHROUGH-420, -431, `p4-favourite-depth-2026-12-26`, `p4-shoulder-*`): it is a replication that they read, not a hold-out.
  - **hold-out** (same candles, closes BEFORE 2026-08-22): untouched by anyone until the pre-registration below. KXAAAGASD has settled markets from 2026-03-26
    (149 events before 08-22); KXDIESELD from 2026-08-03 (19 events), so **diesel has at most 19 hold-out days and the hold-out is mostly gasoline**. Candles are filed
    newest first and the file's first candle day is 2026-08-05 today (`status.py`: candle days 137; `health.json` `todo` 24,479): the hold-out grows daily.
  - **forward** (recorded, real size): closes from 2026-12-31 00:00Z on.
- Clock: slow (30 min). The entry frame is the newest frame 0.5-1.5 h before the close (history: always the candle ending 0.98 h before; recorded: median 0.85 h).
- Code (all read-only, `python3 -I`, outputs next to them in `research/notes/code/`): `passthrough-435-inventory.py`, `passthrough-435-study.py`, `passthrough-435-tests.py`,
  `passthrough-435-drift.py`, `passthrough-435-sizes.py`.

## PRE-REGISTERED BEFORE THE HOLD-OUT WAS RUN (2026-12-31 00:35Z, before `--sample holdout` was ever executed; the scripts refuse it without this line)
- **Cell:** series KXAAAGASD and KXDIESELD pooled by close day (per series reported, not claimed); a two-sided `greater` rung with spread <= 5c and YES mid
  in [0c, 10c); **side: buy NO at 1 - YES bid as a taker, hold to the AAA print**; entry: the newest frame whose time to the close is inside 0.5-1.5 h;
  net of `ceil(0.07 * 100 * P * (1 - P)) / 100` per contract on a 100 lot; one observation per rung, nested rungs of one event are one bet (event mean), events of one
  UTC close day are one day.
- **Tried cells (the honest count):** the calibration table's m = 232 at the time of the lead; about 170 AAA price/side/horizon cells in `p4-aaa-shoulder-mechanism-2026-12-26.md`;
  16 in `p4-favourite-depth-2026-12-26.md`; and my own 72 printed cells x 2 samples (4 windows, 6 bands, pool and two series) plus 18 exact-test cells. So the looked-sample
  P below is NOT corrected for them and cannot be quoted as evidence; the hold-out is a single cell, `--tried 1`.
- **Not pre-registered (reported, not claimed):** the mirror (YES on YES mid 90-100c), the 0-5c and 5-10c sub-bands, every other window.
- **Hold-out decision rule (applied by the Head of Research to `--sample holdout` output):** let E = hold-out events with a rung in the cell, L = events in which a
  rung's YES paid (the NO lost), P = exact one-sided Poisson-binomial P(L or fewer | each event loses at its own break-even rate q_e = 1 - prod(1 - ((1 - ask) - fee))),
  taken from `passthrough-435-tests.py`.
  - CONFIRM (idea becomes a seat candidate for P4, still sized as a short-tail bet) only if E >= 100, P <= 0.05, net per close day >= +1.0c AND both halves positive. At E = 100 the
    break-even expectation is about 3.6 losers; P <= 0.05 needs L <= 1.
  - KILL (status killed) if E >= 60 and net per close day <= 0, OR L >= 4 within the first 100 events (P under the looked-sample rate 0.56% is about 0.003; under break-even about 0.5).
  - Otherwise `open (unproven)`; re-run after each fill step. Evaluate at the earlier of E = 120 or 2027-02-15; if by then E < 60 the hold-out is silent and only the forward rule applies.
- **Forward decision rule (recorded books, closes from 2026-12-31 00:00Z):** at the first 60 forward events (about 40 close days, near 2027-02-10): KILL if L >= 3 or net per
  close day <= 0; CONFIRM only together with a confirmed hold-out. (P(L >= 3 in 60 | 0.56%) is about 0.005; | 3.6% about 0.35.)
- First close day used and the window's growth are printed by every run (`FIRST CLOSE DAY USED`).

## What was measured (cents a contract, net of the taker fee, held to the print; every command and output in `research/notes/code/`)
**1. The brief's cells reproduce, and they are the absence of a loser.** Recorded, window 0.5-1.5 h (`passthrough-435-study.recorded.out.txt`): KXDIESELD NO on YES mid 0-10c: 11 close days, 15
rungs, +2.07c, t 7.49, 0 losers (the calibration table's +2.07c). Pooled with gasoline: 11 days, 17 events, +2.33c, 0 losers. The break-even loser expectation is 0.57 events:
**P(no loser | EV = 0) = 0.56** (`passthrough-435-tests.recorded.out.txt`). Eleven days cannot tell this cell from a fair price. The table's t of 6.8 is the standard error of a
zero-variance cell. Its YES 90-100 mirror: 10 days, 0 losers, +1.91c, P 0.71 under break-even. Horizon: at 1.5-3 h the pooled NO 0-10 is -2.34c (one -99c day on gasoline); at 3-6 h
+2.14c; 6-24 h -7.46c (two losers).

**2. On the 120 looked days the NO cell is positive, thinly and on one loser** (`passthrough-435-study.looked.out.txt`, `passthrough-435-tests.looked.out.txt`; first close day 2026-08-22):
- Pool NO 0-10 at 0.5-1.5 h: 115 close days, 180 events, 274 rungs, **+1.64c a day, t 1.89**, halves +2.41c / +0.89c, 1 losing day (**worst day -96.3c**: KXDIESELD-26DEC18, a rung at 4.5c mid on a day the print did
  not move), 1 losing rung against 7.1 expected at the ask. Break-even loss rate 2.45% a rung (6.55 expected losing events). **P(L <= 1) = 0.0094 before correcting for the tried cells.**
  Per series: gasoline +2.59c, 94 days, 0 losers (P 0.030); diesel +1.14c, t 0.98, 86 days, 1 loser (P 0.17). The NO 0-5c band alone is +0.55c, t 0.59 (P 0.18); NO 5-10c is +5.62c, 0 losers in 59 events (P 0.028).
- One loss erases the cell: 96.3c is 59 average days (1.64c).
- Horizon: the cell decays away from the close: pooled NO 0-10 at 1.5-3 h +0.86c (3 losers vs 7.3 expected), 3-6 h +0.20c (5 vs 9.1), 6-24 h +0.11c (7 rungs lost vs 9.4): the brief's "2-6 h" and "6-24 h" cells do not
  replicate; whatever is there lives in the last hour and, as in LADDERFAIR-718 and PASSTHROUGH-431, that is the claim every desk already measured (PASSTHROUGH-431 is the 3-10c part of this band).
- **The mirror does not replicate**: YES 90-100 at 0.5-1.5 h: 104 days, 159 events, +1.51c, t 2.58, **3 losing days** (08-28, 09-22 gasoline; 10-22 diesel), 3 losers vs 5.27 expected, P 0.22; YES 90-95c alone 2 of 39 events lost (-3.03c / +6.04c in the halves). The 6-24 h YES 90-100: -0.12c, 6 losing days.
  So this is not a symmetric width error that the whole ladder prices; the one-sided NO cell is the only candidate, and it is the one a falling market (diesel -0.74c a day, 71% down days; gas -0.43c, 66%) flatters least: NO paid on up days too (+2.22c, 47 events, 0 losers).
- Ladder width (all rungs, entry frame; 97 of 233 events have a computable centre and sd): sd(z) 0.60 pooled, 0.57 diesel, 0.61 gasoline; by month 0.60 (Aug), 0.70 (Sep), 0.44 (Oct), 0.37 (Nov, 13 diesel events): ladders too wide by 1.4-2.7x in the measurable events and getting
  more so as the window ages. By month (`passthrough-435-months.out.txt`) NO 0-10 pays +1.86c (Aug, 10 days), +2.53c (Sep), +2.67c (Oct), +2.86c (Nov) with no loser, then **-3.54c in December (18 days, the one -96c loss)**:
  the loss came in the newest month, the same pattern as LADDERFAIR-718's Dec +0.19c. One event is not a regime change, and it is what the hold-out will answer.

**3. Size on the recorded books** (`passthrough-435-sizes.out.txt`, `panel.frames(fine=True)`, cell.py `entry_times`): the YES bid a NO taker hits shows a median of 3,000 contracts at 60-120 min before the close (p10 1,000) for the pool NO 0-10 cell, 9 close days at 60 min, 22 rungs, +2.71c a day, 0 losing days. History sizes are 0, so this
is the only size evidence; the engine's paper fill is half the displayed size, the loss cap (0.5% of $100,000 = $500 = about 520 contracts at 96c) binds long before the book does.

## Hold-out, first run (2026-12-31 00:40Z, after the pre-registration above; `passthrough-435-study.holdout.out.txt`, `passthrough-435-tests.holdout.out.txt`)
**FIRST CLOSE DAY USED 2026-08-06, last 2026-08-21: 16 close days (14 with the cell), 30 events, because the candle fill has reached only 2026-08-05 (`todo` 24,479). The window moves: 18 events against the 60 the rule needs.**
- Primary cell, pool NO 0-10 (`--tried 1`): 14 close days, 18 events, 24 rungs, **-0.46c a day, t -0.14, 1 losing day (KXAAAGASD-26AUG12, NO on a 5-10c rung, -93.5c), first half -3.89c / second half +2.96c**; losers 1 vs 0.72 expected at break-even, P(L <= 1) = 0.84.
  Diesel alone 7 days +3.43c, 0 losers (P 0.72); gasoline 11 days -6.08c, 1 loser (P 0.94). By the pre-registered rule: E = 18 < 60, so the hold-out is **silent (not a kill, not a confirmation)**; the L >= 4 trigger is 3 away.
- Reported, not claimed: NO 0-5c +1.78c (11 days, 0 losers), NO 5-10c -2.03c (6 days, the one loser); mirror YES 90-100 +3.42c, 15 days, 0 losers (P 0.30).
- Ladder width in the same weeks: sd(z) 0.89 (19 events; diesel 1.06, gasoline 0.78) against 0.60 in Aug-Dec: in August the ladders were not too wide, so the "ladder is wider than the print" statement of the looked months is not seen here.
- Pooling the looked sample and this hold-out (not a pre-registered number, for orientation only): 2 losing events in 198 (1 in 180 and 1 in 18) against 7.3 expected at break-even; both losers are a rung 1-10c above the centre whose strike the print crossed (2026-08-12 gasoline, 2026-12-18 diesel).
- What to re-run, and when: after every `todo` step: `python3 -I research/notes/code/passthrough-435-study.py --sample holdout --windows 0.5-1.5 --bands "NO 0-10,YES 90-100"`; the rule decides at E = 60 (kill/continue) and E = 100 (confirm).

## Expected edge net of fees and spread, and capacity
Arithmetic: NO ask 0.968 (YES bid 3.2c, the pool's mean): fee `ceil(0.07 * 100 * 0.968 * 0.032) / 100` = $0.22 a 100 lot = 0.22c; a win pays 3.2c, a loss costs 96.8c; EV per contract = (1 - ask) - q - fee, so break-even q* = 3.2c - 0.22c = 2.98% (the looked
sample's per-rung break-even is 2.45% because many bids are 1-2c). Observed q = 1/274 rungs = 0.36%, so EV about +2.4c gross of the loss; the cell mean +1.64c a day is lower because the one loss is in it. At the 95% upper bound for 1 loser in 180 events (about 2.6%) EV is still positive at the
mean ask, at the lower edge of the interval it is -0.3c: the claim is "positive but of the order of fee", not large.
Capacity: about 1.0-1.5 rungs a close day in the cell (274 rungs / 120 days looked), 1,000-4,000 displayed. At the 0.5% market cap (about 520 contracts) that is about $12 a day at +2.3c; one -96c loss is -$500, i.e. 40 average days. **This is capacity of dust and a short-tail bet; it matters as a calibration statement, not as a seat, unless the hold-out says it is real, and even then it is a Rookie-sized slot.**

## Kill condition (pre-declared, repeated from the pre-registration)
Hold-out: kill if E >= 60 and net per day <= 0, or L >= 4 in the first 100 events; confirm only if E >= 100, P <= 0.05, net >= +1.0c a day, both halves positive. Evaluate at the earlier of E = 120 or 2027-02-15.
Forward (recorded, closes from 2026-12-31): at 60 events (about 2027-02-10) kill if L >= 3 or net per day <= 0.
Reproduce: `python3 -I research/notes/code/passthrough-435-study.py --sample holdout --windows 0.5-1.5 --bands "NO 0-10,YES 90-100"` and
`python3 -I research/notes/code/passthrough-435-tests.py --sample holdout` (forward: `--sample recorded`, read only closes after 2026-12-30).

## Risks and failure modes
- **The sample is one regime**: a falling market (66-71% down days) and 120 days; the cell loses its premium if the weeks are up-trending in the ladder's direction, and the hold-out (spring and summer) is a different one, which is the point of it.
- **A cell that has paid for 120 days can lose on one day**: -96c against +1.6c a day. LESSONS: P7-01 (no loss yet is not evidence), P6-03/P1-02 (stated edge against the ladder's own fit), the "n = few closes" family. The calibration table already flags this cell as "unproven" for exactly that reason.
- **Strict-greater / flat-print tie** (PASSTHROUGH-408): the only loser was on a flat day.
- **Candle sizes and quotes**: the history quote is the hour's closing bid/ask, size 0; a taker fill at that bid is assumed. The recorded books say 1,000-4,000 shown; nothing says the bid is still there after a 2-minute tick.
- Overlaps PASSTHROUGH-420 (10-25c), -431 (3-10c, rejected) and LADDERFAIR-718 (a 32-cell grid whose one survivor is "NO at 90-99c one hour out", +1.9c, 4 losers in 640 rungs, Dec +0.19c, forward scorer from 2026-12-26): this is the same family measured on the two AAA series with a hold-out, not an independent finding. Count it with them.
- The brief's wording ("wholesale diesel", "closes 0-2 h") is wrong in two ways (retail AAA, evening before the date); the cell is unaffected.

## Sources (each opened by the author; the reviewer opens them again)
- `data/meta/rules.json` (repo, read-only): "If the Diesel Price on December 25, 2026 is above $4.965, then the market resolves to Yes." (KXDIESELD); "If average regular gas prices for United States are strictly greater than $3.3350 on Dec 25, 2026 according to AAA ..." (KXAAAGASD); sibling KXDIESELYE/MAXY/MINY: "AAA national average price for diesel".
- Kalshi public connector `get_market KXDIESELD-26DEC31-T4.900` (fetched 2026-12-31T00:28Z): close 2026-12-31T04:59:00Z, expected expiration 2027-01-07T08:30:00Z, rule "If the Diesel Price on December 31, 2026 is above $4.900, then the market resolves to Yes", yes ask 2c with no bid, 3,383 contracts at the ask.
- Kalshi public connector `search_markets` (same time): the sibling year-end/month-end diesel events and their close times.
- Repo notes opened: `research/notes/p4-favourite-depth-2026-12-26.md` (16 favourite cells, 3 losing close days of 103, depth 1,000-4,000 at 95-99c), `p4-shoulder-regime-2026-12-26.md` (the 10-25c cell by month), `fuel-centre-and-weekly-favourites-2026-12-30.md`, `research/ideas/PASSTHROUGH-420.md`, `-431.md`, `LADDERFAIR-718.md`, `research/calibration/latest.md` and `.json`.
- NOT opened: Kalshi's contract-terms PDF (`kalshi-public-docs.s3.amazonaws.com/contract_terms/AAAGAS.pdf`) and `kalshi.com/markets/kxdieselmon`: WebFetch returned PROVENANCE_REQUIRED (the permission request was not answered) and was not retried. The AAA source of the diesel rung's print is therefore the engine's `und` tag and the sibling series' rule text, not a terms page.

## Review (source check, 2026-12-31, Head of Research)
VERIFIED WITH CORRECTIONS. `data/meta/rules.json` opened by me (rule texts present). The AAA identity of KXDIESELD rests on the engine's `und` tag and sibling rule text, not on a Kalshi terms page (WebFetch returned PROVENANCE_REQUIRED, not retried): treat it as probable, not confirmed. Correction to my own brief: KXDIESELD is the AAA retail diesel daily, not wholesale. Evidence status: the recorded +2.33c is a zero-variance artefact (11 days, no loser); the looked-history +1.64c a day (t 1.89, one loser at -96c) sits on hundreds of tried cells and is not evidence; the hold-out is silent (18 events of 60 needed). Dust capacity (about $12 a day at the cap). Stays `open` ONLY as a pre-registered forward count; no seat, no quant shift to be spent before the hold-out reaches its rule.
