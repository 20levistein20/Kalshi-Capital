---
id: MAKER-810
title: Flow-complete toxicity gate for passive ladder quotes - which commodity books can a maker ever be paid in? (measured: the only ex-ante non-toxic cell holds 4% of the flow-spread ceiling and sits at -0.19c at the mid; pre-registered kill 2027-01-07)
family: maker
desk: P8
mandate: P8
author: Head of Research subagent
status: open
claimed_by: null
created: 2026-12-24
---

## Hypothesis
Every maker test so far (MAKER-803..809, `p8-ladder-flow-markout`, `p8-nondaily-markout`) pooled series and clocks, and measured fills only from the recorded print tape, which holds 5-40% of volume on the liquid ladders and 1-12% on the slow ones (`research/notes/maker810_tape_coverage.py`, recorded print contracts over the snapshot change in `vol`, whole window: AAAGASD 38%, GOLDD 19%, BRENTMON 12%, GOLDMON 11%, NORM 8%, WTIW 1%). So "no fills" on the slow series meant "nothing recorded", not "no flow".

New here: a **flow-complete toxicity ratio**, built from the snapshot's cumulative `vol` (every contract, no tape needed):

TR(series, window) = sum(flow x |mid(next frame) - mid|) / sum(flow x half-spread), over two-sided rungs with mid 5-95c, flow = change in `vol` over the 30-minute interval.

TR <= 1 means the volume traded in intervals where the mid stayed inside the spread; TR of 4-17 means volume arrives together with the move (the taker is the informed side). Two claims, one measured and one open:

- **H1 (measured, supported): the lagged TR sorts toxic from non-toxic cells.** Using only the series' own trailing 24 h TR known at post time, the passive-fill markout at the next-frame mid is -3.23c (TR > 2), -0.60c (1 < TR <= 2), -0.19c (TR <= 1), against -2.43c unconditional.
- **H2 (the only edge claim, not supported today): inside the TR <= 1 cell a post-only quote one tick inside the touch earns >= +0.30c per contract at the next-frame mid.** Measured -0.19c, event-level 95% interval [-0.96, +0.11] (13 events). So H2 is open, with a near-term kill, and the prior is low. The honest summary is that the gate *avoids* the loss; it does not yet *find* a gain.

## Mechanism (why the edge exists and who is on the other side)
- Where TR >> 1 (all weekday daily ladders: GOLDD 15-17, WTI 13-16, SILVERD 18-29, BRENTD 7-11, NATGASD 4-9, AAAGASD 2.5-4.3 on every day) the taker is paid by the move that his trade coincides with. A maker there is the counterparty of informed or stale-quote flow, which is the mechanism already named in LESSONS "Maker fills and adverse selection". No new payer exists there.
- Where TR <= 1 the flow arrives without the mid moving: the slow-tenor books (BRENTMON 0.5-1.0 on three of four days, GOLDMON 0.5-1.6, BRENTW 0.3-2.1, DIESELYE 0.5-1.4, HORMUZNORM 0.3-1.7) and the daily ladders only while their perp is shut (12-20 Sunday: GOLDD 0.90, WTI 0.70, BRENTD 0.58, GOLDW 0.41). The candidate counterparty is a taker with a view on a month-end, year-end or weekly level who crosses a 1-3c spread and has no faster information than the quote (INFERENCE: the ledger has no trader identities; it shows only that the volume does not come with a move). Why they would keep paying: the fee is the same quadratic 7% x P(1-P) for them as for everyone, a 1-3c spread is small against their horizon, and nobody is paid to correct a slow book faster than they trade it. This is an inference, not an observation.
- The mechanism is also the reason the claim is probably small: a half-spread of about 1.2c on 4k-7k contracts per day per series is a few dollars, below.

## Markets and data
- Data: `data/snaps` (189 frames, 2026-12-19 23:36Z to 2026-12-23 23:54Z, 187 usable 30-minute intervals; fields yb, ya, ybs, yas, vol, tick, fee), `data/episodes` (17,956 unique prints) for the fill simulation, `data/cache/kalshi_series.json`. Scripts and outputs: `research/notes/maker810_tr_gate.py`, `research/notes/maker810_tr_gate.out.txt` (about 25 s, deterministic, fixed seeds, reads `data/` only).
- Universe: every `commodities` market in the snapshot (about 600 markets; 30 series with >= 1,000 contracts a day). Maker fee: the snapshot `fee` field is `['k', 1.0, 0]` on every commodity series except KXAAAGASM (`['k', 1.0, 1]`), so the maker fee is 0 on the rest.
- Fill rule: the paper broker's, as in `p8-ladder-flow-markout-2026-12-22.py` (post-only 10 lots, recorded prints of the right taker side at or through the limit, 50% of each print, queue ahead 0 when improving the touch (variant A) or the displayed size when joining (variant Q)). This is an independent re-implementation, not an import of that script; not cross-checked against `engine.broker.Broker`.
- Clock: slow (30 minutes), as for every maker bot. Nothing faster than 30 minutes can be replayed (the books are recorded every 30 minutes).

### What was measured (counts)
1. **Flow-spread ceiling**, the most a maker could earn at 100% share and zero adverse selection (flow x half-spread per day), 4.01 days: 30 series with >= 1,000 contracts a day sum to **$10,082 a day**; AAAGASD $2,831, DIESELD $1,744, NATGASD $878, AAAGASW $638, HORMUZWEEKLY $554. Series whose whole-window TR is <= 1.0 sum to **$205 a day** (GOLDMON 0.94, BRENTW 0.94, DIESELYE 0.92, WTIW 0.79; BRENTMON 1.33 and NORM 1.04 just outside).
2. **Lagged gate buckets** (trailing 48 intervals of the same series, flow >= 1,500 contracts, evaluated at each post time, so no look-ahead): flow and ceiling per day: TR <= 1.0 **40,106 contracts, $438 (4.0% of $10,945)**, 19 series; 1-2: 52,816 and $596; TR > 2: 654,625 and $8,773 (28 series); unknown (thin): $1,138 over 96 series.
3. **Passive-fill markout by gate bucket** (variant A, cents per contract at the next-frame mid, cluster = event x frame, raw 95% bootstrap, 5,000 draws): ALL 1,069 fills / 8,128 contracts / 705 clusters / 52 events / 5 dates: **-2.43c** [-2.91, -1.96]. TR <= 1: 137 fills / 958 contracts / 89 clusters / 13 events / 4 dates: **-0.19c** [-0.59, +0.14] (best-bid mark -1.52c). 1-2: -0.60c [-1.25, 0.00] (81 clusters). TR > 2: **-3.23c** [-3.88, -2.61] (490 clusters, 41 events). Variant Q (join the touch): ALL -4.87c; TR <= 1 -0.73c [-1.92, +0.19] (45 clusters, 10 events); TR > 2 -6.23c.
4. **Event-level view of the TR <= 1 cell** (the unit that matters): 13 events, mid -0.19c [-0.96, +0.11]; the largest event (KXGOLDD-26DEC2117, the 12-20 Sunday) is 43% of the contracts. It is one weekend.
5. **Short-lag gates tried and failed** (four, pre-declared, Bonferroni 98.75% intervals): previous-interval series TR <= 1: -1.36c [-2.80, -0.20]; rung quiet in the last interval (mid unchanged, zero flow): -0.99c [-1.86, -0.25]; that plus 24 h TR <= 2: +0.02c [-0.69, +0.83] on 28 fills / 22 clusters; both short gates: 5 fills. Nothing positive and nothing with a usable count.
6. **The one positive number is not tradable.** Fills in intervals whose own realised TR was <= 1: **+0.47c** mid [+0.29, +0.67] (384 fills, 268 clusters, 47 events), against -3.96c in the other intervals. That uses the interval being traded; it says the edge exists only in intervals that cannot be identified in advance by anything tested here.
7. **Persistence of TR <= 1** (consecutive-day cells, both with >= 1,500 contracts): 19 cells start at <= 1.0; 8 stay <= 1.5 the next day; 5 jump above 3.0 and all five are Sunday-to-Monday flips of daily ladders (BRENTD, DIESELMON, GOLDD, GOLDW, WTI), i.e. calendar-known, not surprises. The slow-tenor cells drift up when the month-end approaches (BRENTMON 0.73 to 2.40 on 12-23; BRENTW 0.80 to 2.09).

## Expected edge net of fees and spread, and capacity
Fee arithmetic (`engine/fees.py`, rounding up to the cent per order): taker `ceil(0.07*C*P*(1-P))`: 100 lots at 0.50 = ceil($1.75) = $1.75 (1.75c a contract); at 0.65 = ceil($1.5925) = $1.60. Maker `ceil(0.0175*C*P*(1-P))` only where the series charges it, which among the commodity series in the snapshot is KXAAAGASM alone: 100 lots at 0.50 = ceil($0.4375) = $0.44, against a flow-weighted half-spread there of 0.63c, so 0.19c is left before any adverse selection; every other series pays 0. Perps: 12 bps of notional per taker fill ($12 on $10,000), 2 bps maker per `config/fund.json`, but the paper broker is taker-only on perps (`engine/broker.py` line 219), so no perp variant exists here (MAKER-808).

Edge: H2 needs +0.30c a contract at the mid. Measured -0.19c. Capacity if it did pass: the TR <= 1 bucket carries 40,106 contracts a day (ceiling $438 at 100% share); the simulation's 10-lot quotes captured 0.6% of it (958 of 160,923 contracts). At a generous 10% share and +0.30c that is 4,011 contracts x 0.30c = **about $12 a day on a $100,000 desk (0.012%)**; at the simulated 0.6% share about $0.70. **The idea is not worth a bot slot even if H2 passes.** Its value is the decision rule: it caps the maker arm's reachable revenue (4% of a $10,945 a day ceiling is non-toxic; the rest is run over by informed flow) and says where not to look again.

## Kill condition (pre-declared)
Re-run `python3 -I research/notes/maker810_tr_gate.py` unchanged on the synced ledger on or after **2027-01-07** (the Dec 25 holiday, the 12-26/27 weekend and the Jan 1 holiday add closed-underlying windows to the TR <= 1 cell; at about 22 clusters a day the cell should hold 250+ clusters). Judge only the variant-A "gate TR <= 1.0" row and its event-level bootstrap (section 5 of the output).
- **Pass** (H2 supported, nothing built from it alone): at least 25 distinct events, mid markout >= +0.30c, event-level 95% lower bound > 0, no event above 25% of the contracts.
- **Kill** (status killed, recommend the Head of Research stops picking the maker arm for 60 days): fewer than 250 clusters or fewer than 25 events at 2027-01-07 means "not testable", re-check 2027-01-21; otherwise anything that is not a Pass is a Kill. Also kill at once if the gate-bucket ordering reverses (TR > 2 fills better than TR <= 1 at the mid on >= 200 clusters), because then TR is not a toxicity measure.
- Not a re-open: more 30-minute replays of the TR > 1 buckets.

## Risks and failure modes
- LESSONS "Fills are stamped at tick start ... the recorder keeps no frames faster than 30 min": fills come from a tape that covers 1-40% of volume; a fill here is a floor on true fills, and the markout sample is the recorded subset. Slow series have the thinnest tape, so the TR <= 1 fill sample (958 contracts) is the weakest-covered part.
- LESSONS "An eligibility filter that selects the absence of takers ... measure how long a market stays eligible" (P2-02): the gate is a flow filter. Only 8 of 19 TR <= 1 cells stay <= 1.5 the next day; a bot would be eligible for part of its life only.
- LESSONS "Measuring edge" (markout against an independent value): the markout here is the next-frame mid, which is the book's own mid, not an independent fair; and TR is sign-agnostic and partly mechanical (a fill that consumes the touch moves the mid), so it overstates adverse selection per fill. The fill-level markouts above are the check, and they agree in order (TR > 2 worst).
- LESSONS "A kill test the fund cannot reach": the test is a replay, reachable by date; it cannot see a quote that is cancelled inside 30 minutes (same limit as MAKER-809).
- LESSONS P8-03 (bid-mark HWM ratchets on noise): the best-bid mark in the gate cell is -1.52c against -0.19c at the mid, the difference being the next-frame half-spread, so any bot that exits by taking pays it. A bid-marked P&L would show a loser while the mid-based claim holds.
- Sample: 4 days, 5 UTC dates, one weekend, 13 events in the cell, 43% of its contracts from one weekend event. The 4 short-lag gates and the lagged gate were pre-declared in the script before it ran, but they are the only gates tried; the 20-odd series-day cells in section 2 of the output are descriptive, not tested.
- Mandate: Hormuz series are P7's and KXAAAGASM, DIESELYE and the monthly series are not in every desk's list; the data and the claim are research-only.

## Sources (each opened by the author; the reviewer opens them again)
- Pages opened with WebFetch: **none**. Both attempts (`https://help.kalshi.com/incentive-programs/liquidity-incentive-program` and `https://predictdesks.com/blog/guides/kalshi-fees`) were blocked by the permission prompt and not read, so nothing in this idea rests on a web page. The fee formulas, the series maker flag and the perp 12 bps / 2 bps are taken from the repo (`engine/fees.py`, `config/fund.json`, the snapshot `fee` field), not from a Kalshi page I opened; the 2026-07-07 schedule date is the repo's own claim. The Liquidity Incentive Program (MAKER-809 cites it; its reviewer opened it) is not relied on here and cannot be credited by the paper broker.
- Kalshi public connector, `get_market KXGOLDMON-26DEC3117-T3566.99`, fetched 2026-12-24T00:28Z: YES 0.65 x 231.45 bid / 0.66 x 1.00 ask, 24 h volume 5,430.87, close 2026-12-31T22:00Z; consistent with the 23:54Z snapshot (0.65/0.67, 1c to 2c wide) and used only as a check that the slow-tenor books are as thin and tight as the snapshot says. A first `get_market` call on `KXBRENTMON-26DEC31-T88.99` returned HTTP 404 (a ticker I guessed); nothing is taken from it.
- Repo files read: FUND.md section 1, roles/_COMMON.md, research/IDEA_TEMPLATE.md, LESSONS.md, research/ideas/MAKER-801, 803-809, `research/notes/p8-ladder-flow-markout-2026-12-22.{md,py}`, `p8-nondaily-markout-2026-12-22.md`, `p8-markout-audit-2026-12-22.md`, `p8-recorder-coverage-2026-12-22.md`, `engine/fees.py`, `engine/broker.py`, `config/fund.json`.

## Not verified
- That the TR <= 1 counterparty is an uninformed slow-horizon taker (inference only).
- That my simulation reproduces `engine.broker.Broker` fill-for-fill (the earlier audit did this for the sibling script, not for mine).
- The Kalshi fee schedule itself (no page opened).

## Review (source check, 2026-12-24, Head of Research)
VERIFIED WITH CORRECTIONS. Re-ran `research/notes/maker810_tr_gate.py` (python3 -I, 42 s): output identical to the committed `.out.txt`, so the gate table is reproducible from the ledger. No external page was opened by the author or by me, so the fee formulas and the maker-fee flag rest on `engine/fees.py` / `config/fund.json`, not a Kalshi page; the "uninformed slow taker" counterparty is inference. Corrections: (1) the TR <= 1 cell is not positive (-0.19c, event-level interval [-0.96, +0.11]), so this stays a measurement, not a bot proposal; (2) fill counts are floors (tape covers 1-40% of volume); (3) 43% of the cell's contracts are one Sunday event. Status stays `open` only as a dated re-test (2027-01-07). The arm should not be picked again for maker ideas before then.
