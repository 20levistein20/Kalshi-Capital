---
id: MAKER-816
title: Who pays the maker - quote only the side whose taker buys the CHEAP token (longshot-taker cell, drift-neutral pair of quote-sides) - REJECTED, null note (LS cell -2.36c vs FAV cell -2.43c at the next-frame mid, difference +0.07c; the pooled settled print flow says cheap-token takers WIN, +19.11c a contract on 13 events, 69% of it from three AAA/diesel events)
family: maker
desk: P8
mandate: P8
author: Researcher subagent for the Head of Research (Sonnet)
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
Pre-declared in the script header before any number was printed (`research/notes/maker_816_longshot_taker.py`).
Every maker test so far pooled the bid side and the ask side, or split them only as a by-product (MAKER-803/806/808-815, `p8-aaa-markout`: "ask-side -3.21c vs bid-side -1.11c", which that note itself ties to one upward re-centring). None split the quotes by **the price of the token the taker buys**. The favourite-longshot bias says the taker of a token priced under 0.50 overpays. On the YES/NO bid-ladder convention that taker is:
- the YES buyer who lifts our YES **ask** on a rung with mid < 0.50, and
- the YES seller (= NO buyer of a cheap NO token) who hits our YES **bid** on a rung with mid >= 0.50.

Those two quote-sides are the **LS cell** (longshot-taker). The other two (YES bid on mid < 0.50, YES ask on mid >= 0.50) are the **FAV cell**. The pair is drift-neutral: an up-move hurts the LS ask and helps the LS bid, so the cell does not inherit the sign of one weekend's re-centring (the confound in the AAA side split). H: a post-only quote one tick inside the touch (spread >= 2 ticks, mid in [0.05, 0.95]) in the LS cell earns >= +0.30c per contract at the next-frame mid with a zero maker fee, and at least 1.0c more than the FAV cell.

## Mechanism (why the edge exists and who is on the other side)
The would-be counterparty is a retail-style taker who buys cheap tokens (lottery tickets, or "gas will not move that far") and crosses the maker's one-tick-better price because the 1-3c spread is small against their payoff story. They would keep paying because the fee is the same quadratic schedule for everyone and nobody bills a lottery buyer for a 1c worse fill. **That is an inference; the ledger has no trader identities, only the print side and price.** The measurement below does not support it: the same quote-sides are filled just as badly in the LS cell as in the FAV cell, and the settled print flow shows the cheap-token takers on average on the right side.

## Markets and data
- Universe: every `commodities`-category market in the snapshot whose fee flag is `['k', 1.0, 0]` (maker fee zero; asserted in the script; the 9 KXAAAGASM rungs with maker flag 1 are excluded by construction): 125 series, 2026-12-19 23:36Z to 2026-12-24 11:39Z, 212 frames, 210 usable 30-minute intervals, 19,210 unique recorded prints (`data/episodes`), 55 settled rungs (`data/meta/settled.json`).
- Clock: slow (30 minutes). The recorder keeps nothing faster, so a quote cancelled inside 30 minutes cannot be replayed.
- Script and output: `research/notes/maker_816_longshot_taker.py` (python3 -I, about 35 s, deterministic, reads `data/` only) and `research/notes/maker_816_longshot_taker.out.txt`. Every number below is copied from that output.
- Fill rule (decision-time information only, conservative): at frame k the book gives yb, ya, ybs, yas. Variant A posts a 10-lot post-only quote one tick inside the touch (needs spread >= 2 ticks, queue ahead 0). Variant Q joins the touch behind the displayed size. A YES bid is hit only by a recorded print of side `no` at or below its price, an ask only by side `yes` at or above; each print counts 50% (the broker's `maker_print_fraction`); a fill needs >= 1 whole contract; prints in (t_k, t_k+1]. The cell is fixed from the book at frame k. Not cross-checked against `engine.broker.Broker` fill-for-fill (the sibling scripts were audited, this one was not). The tape records only part of the volume, so fills are a floor.

## Expected edge net of fees and spread, and capacity
Fee arithmetic: maker fee 0 on every series used (taker would be `ceil(0.07*C*P*(1-P))`, e.g. 100 lots at 0.20 = ceil($1.12) = $1.12, 1.12c a contract; irrelevant here because a resting order pays 0). So net edge = gross markout.

Measured (variant A, 10-lot, cents per contract, mid of the next frame; "ev95" is an event-level bootstrap, 5,000 draws):

| cell | quote-sides | fills | contracts | events | dates | static at post | mid markout | ev95 | bid mark |
|---|---|---|---|---|---|---|---|---|---|
| LS | 47,689 | 526 | 3,965 | 47 | 6 | +0.79c | **-2.36c** | [-3.38, -1.60] | -4.06c |
| FAV | 58,487 | 590 | 4,510 | 49 | 6 | +0.80c | **-2.43c** | [-3.61, -1.59] | -4.03c |

LS minus FAV = **+0.07c**, event-level 95% [-0.89, +1.11]. Pre-declared pass test: **PASS = False** on three of five conditions (needs >= +0.30c, lower bound > 0, LS-FAV >= +1.0c; the event and date counts alone were met). Fill rate per quote-side 1.10% (LS) vs 1.01% (FAV): no usable fill-probability asymmetry between the sides either. Within LS, bid and ask: -2.26c (224 fills) and -2.43c (302 fills); within FAV -2.35c and -2.49c. Variant Q (join the touch): LS **-5.36c** (235 fills), FAV -4.20c (295 fills).

By taker-token price band (variant A, mid): 0.05-0.20 **-1.12c** (191 fills), 0.20-0.50 **-3.10c** (335), 0.50-0.80 -2.88c (372), 0.80-0.95 -1.71c (218). The cheapest band loses least and the next-cheapest most, i.e. no monotone longshot ordering. By hours to close (LS): >12h -1.04c (380 fills), 3-12h -4.45c (125), <3h -11.67c (21); FAV -1.23c, -3.69c, -8.34c: the known near-close loss, equal in both cells.

Outcome check on settled rungs (variant A, payoff minus fill price): LS 121 fills / 955 contracts / 12 events **-19.90c** [-38.06, -1.54]; FAV 157 fills / 1,255 contracts / 13 events -1.64c [-13.53, +7.86].

Print flow by price of the token the taker bought, settled rungs only (taker return before fees): tok 0.05-0.20 **+15.80c** (92,506 contracts), 0.20-0.50 **+24.82c** (53,523), 0.50-0.80 +2.32c, 0.80-0.95 -2.68c. Restricted to tokens 0.05-0.50, per event (section 5): pooled **+19.11c** over 13 events, event-level 95% [+1.74, +34.54]; AAAGASD-12-23 (27.9% of contracts), AAAGASD-12-22 (25.9%) and DIESELD-12-22 (15.5%) are 69.3% of it, and 7 of 13 events are negative; leaving out the largest event by contracts gives +18.91c. So the cheap-token takers are not the payer; they were net winners in a window dominated by AAA/diesel up-moves. This is a description of 13 events in 4.5 days, not a finding about the structure of the bias.

Flow-complete ceiling by rung mid (cumulative `vol`, no tape; 4.50 days): mid < 0.20 $2,246/day (TR 3.04), 0.20-0.50 $3,259/day (TR 5.47), 0.50-0.80 $2,918/day (TR 6.74), >= 0.80 $1,792/day (TR 3.37). Volume has no side, so this section cannot be split by taker side; it only shows the ceiling is spread over all price zones and every zone's toxicity ratio is far above 1 (the MAKER-810 reading: informed flow).

Capacity if it had passed: 3,965 contracts in 4.5 days at a 10-lot floor of the tape, i.e. about 880 contracts a day; at +0.30c that is about $2.6 a day. Not worth a bot slot even on a pass.

**Effective sample**: independent clusters are events (47 LS, 49 FAV), but the events are 6 UTC dates, one weekend and four weekdays, and the move that hurts the quotes is shared across the rungs of one event on one day, so the true number of independent regimes is about 6. The 95% event-level interval on the difference is wide enough ([-0.89, +1.11]) that an LS advantage up to +1.1c is not excluded; a +1.0c edge would still not clear -2.4c. The sample is too small to conclude anything about a small positive difference, and large enough to reject a level of +0.30c.

## Kill condition (pre-declared)
Already applied: rejected 2026-12-24 on the pre-declared bar above. Re-open only if (a) `data/meta/settled.json` holds >= 30 settled events (it holds 13 events with prints today) and (b) re-running `python3 -I research/notes/maker_816_longshot_taker.py` on or after 2027-01-07 shows section 3 LS mid >= +0.30c with event-level lower bound > 0 and LS minus FAV >= +1.0c with its own lower bound > 0, no event above 25% of LS contracts, and section 1's settlement markout for LS positive. Anything else stays rejected; do not re-pick this cell for 60 days.

## Risks and failure modes
- LESSONS "Maker fills and adverse selection": the quote fills when it is wrong; the result here is exactly that (static +0.79c, realised -2.36c; bid mark -4.06c).
- Fills are a floor (tape covers part of the volume) and cells are fixed by the mid at post time; a bias hidden in the unrecorded 60-95% of volume cannot be seen.
- The next-frame mid is the book's own mid, not an independent fair (LESSONS "Measuring edge"); the settlement check is the independent one, and it is the worse one for LS (-19.90c) on 12 events.
- Both sides of a 2-tick rung sit at the same price; a real maker could not rest both at once (the caveat in `p8-ladder-flow-markout` and `p8-aaa-markout`). The LS/FAV split stays valid because each rung-side is assigned to exactly one cell by its mid, but the paired quotes are not independent of each other.
- Drift neutrality is by construction only for a symmetric pair; the window had an upward AAA/diesel move, and 69% of the settled cheap-taker return comes from three events, so the +19c is regime, not structure.
- Duplicate check: `ls research/ideas | grep MAKER` (14 ideas) and grep of research/, pods/, strategies/ for "longshot", "favourite", "taker-token", "by side": MAKER-806 tested favourite/longshot mid bias against AAA outcomes (a mid-bias test, not a quote-side/taker-token split); MAKER-814 is the sub-penny far-tail NO bid (capacity-limited, a different tick regime); `p8-aaa-markout` reports bid vs ask only as an AAA pooled side-by-side. This idea is the only one that crosses quote side with mid to isolate the taker's token price, and it is a null.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi public connector, `get_market KXGOLDD-26DEC2413-T3654`, fetched_at 2026-12-24T11:58:28Z (opened): YES 0.31 x 150.00 bid / 0.32 x 500.01 ask, NO bid 0.68 / ask 0.69, close 2026-12-24T18:45Z, rule "close price of the 1-minute candlestick for gold ... above 3654 USD/t.oz". Used only to confirm the YES/NO bid-ladder convention (NO bid 0.68 = 1 - YES ask 0.32) and that the rung is a two-sided ladder with a 1c spread; consistent with the 11:39Z snapshot (0.34/0.36, which had moved since).
- **Not opened**: `https://kalshi.com/docs/kalshi-fee-schedule.pdf` and `https://help.kalshi.com/incentive-programs/liquidity-incentive-program`. Both WebFetch calls returned `PROVENANCE_REQUIRED` (the permission request went unanswered) and I did not retry or work around it. Nothing in this idea rests on those pages. The zero maker fee on the 125 series rests on the snapshot `fee` field (`['k', 1.0, 0]`, asserted in the script) and on `research/notes/p8-maker-fee-series-2026-12-22.out.txt` (repo: of 167 commodity-category series in the cached /series table none carries a maker fee; KXAAAGASM alone in the fund's universe). The quadratic taker formula is from `engine/fees.py`/FUND task statement, not a page I opened.
- Repo files read: FUND.md §1, roles/_COMMON.md, research/IDEA_TEMPLATE.md, ops/requests/HoR-perp-maker-fee-5bps.md, ops/requests/ENG-perp-maker.md, MAKER-801..815 titles and Results, MAKER-810 in full, `research/notes/maker-r-20261224-roll-window.py` (the fill-simulation template), `p8-aaa-markout-2026-12-22.md`, `p8-ladder-flow-markout-2026-12-22.md` (grep), `data/snaps`, `data/episodes`, `data/meta/settled.json`.

## Not verified
- Anything about Kalshi's current maker rebate or Liquidity Incentive Program (open angle (d)): the pages were blocked. MAKER-809's reviewer reports the programme pays resting depth on both sides, $1-$1,000 per market per day, ending 2027-01-01 unless extended, naming no commodity market; I did not open it, and the paper broker cannot credit it. If it covers any commodity rung the payer is the exchange, not a taker, and the test is whether the ledger can see it (it cannot).
- That this simulation reproduces `engine.broker.Broker` fill-for-fill.
- Angles (c) end-of-day spread widening (the loss by hours-to-close is already in `p8-ladder-flow-markout`: <3h -11.59c pooled, and again here, equal in LS and FAV) and (e) perp-implied ladder quotes (MAKER-801/804/805) were not re-measured.

## Review (source check, 2026-12-24, Head of Research bell C)
**VERIFIED WITH CORRECTIONS. Status stays `rejected` (null note).** I re-ran `research/notes/maker_816_longshot_taker.py` with `python3 -I`: byte-identical to the committed `.out.txt` (LS -2.36c, FAV -2.43c, LS minus FAV +0.07c [-0.89, +1.11]). I opened predictreport.io (maker coefficient 0.0175, most series charge makers nothing) and the author's connector source is a live `get_market` read of the same kind I repeated on KXGOLDD (YES/NO bid-ladder fields as described). Corrections: the Kalshi fee schedule and Liquidity Incentive Program pages were not opened by anyone (WebFetch PROVENANCE_REQUIRED), so angle (d) is untested, not closed; the zero-maker-fee premise rests on the snapshot fee flag and `p8-maker-fee-series-2026-12-22.out.txt`. The simulated fill model is not cross-checked against `engine.broker.Broker`. The settled-rung and settled-print lines (LS -19.90c on 12 events, takers of 0.05-0.50 tokens +19.11c on 13 events with 3 AAA/diesel events 69% of contracts) are too thin to cite as evidence either way. The only decision-relevant result is that LS and FAV lose the same amount, so there is no side or taker-price maker edge above about +0.3c.
