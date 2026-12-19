# Committee memo: p8_mx_overround_maker_m1 (m1 of P8-04, ME overround NO maker)

**One line:** m1 closes the parent's live-event hole: live Test matches and temperature observation days. Every fill it would have blocked was a live-match or eve-of-observation fill. The quoting time it gives up has produced no fills so far. Two parse gaps remain, and both fail safe or sit outside today's pool. **SEAT, REPLACING P8-04**, and queue the m2 below.

Gate: SHIP, hash 03107933e22cdebf. It matches `scripts/admit.py::file_hash` on the file today, and the parent hashes to b09b5a358a63f030, P8-04's roster hash (`fund/roster.json`). Smoke: 47/48/43 maker fills, P&L −7.15/−13.55/−27.05, fees $0. Churn fast −9.25, slow −4.90. Replay: 1 fill in 7 episodes (`research/gate/p8_mx_overround_maker_m1.json`). The risk_check figures (worst market $59.75/$500, corr 0.98 with P8-04) come from the brief; I did not reproduce them.

Scripts in my scratchpad replay `events()` for both files on every `data/snaps/*/*.json.gz` (55 snaps, 12-09 01:36 to 12-10 05:07), using `data/meta/rules.json` for `ctx.rules`.

## Bull
- **It fixes a real, recurring leak, not a one-off.**
  - The parent's only clock is `exp − 30 h` (parent :100).
  - KXHIGH/KXLOWT events expire at 20:00 UTC the day after the observation day. KXLOWTNYC-26DEC10 has exp 12-11 20:00 (0507 snap), so P8-04 may quote until 12-10 14:00 UTC, nine hours into the observation day. The parent memo's claim that the guard keeps it "out of observation days" is false.
  - Test matches expire 120 h after the start.
  - **All 17 of P8-04's KXWTESTMATCH fills came after the 08:00 UTC start.** The first was 12-09 23:05 UTC (RSA:N ×25 @0.89, `data/fills/2026-12-09.jsonl`), not 23:59 as the brief says. The last was 12-10 05:01.
- **The fills it would have blocked were the ones it should block.** Applying m1's rule to all 35 P8-04 fills blocks 19: the 17 live Test-match fills and 2 KXLOWTNYC-26DEC10 T40 NO fills placed 6–13 h before the observation day. That position is 42 @0.478, marked 0.39 (`data/accounts/P8-04.json`). The 16 Game Awards fills and the KUCONN Dec-12 fill pass unchanged.
- **The parse is sound on real tickers.**
  - The rules regex hits 9 markets, all KXTESTMATCH/KXWTESTMATCH, and agrees with their codes (0300 equals "3:00 AM EST").
  - Every captured HHMM I sampled (about 80 series: esports, cricket, international basketball, 15-minute crypto) is a valid ET wall time.
  - The 30 h buffer absorbs a local-versus-ET date offset of up to 30 h.
- **The parent's exp rule is kept.** m1 can only quote less than the parent, never more.

## Bear
- **The 00:00 ET bare date discards pre-game supply and protects nothing for US daily games.** For those games exp is about start + 3 h, so the parent already stops at about start − 27 h.
  - Lost time is exp − 00:00 ET: NBA 18–25.5 h, NFL 16–23 h, NHL 16–25 h, NCAAWB 14–25 h (0507 snap). The brief's ~16 h is too low.
  - As a share of the parent's quoting window (snaps, by series median): KXNCAAMBGAME −32%, KXNCAAWBGAME −28%, KXNBAGAME −26%, soccer score/1H markets −81 to −86%. **KXNBA1H, KXNCAAMB1H, KXNCAAWB1H and KXNBA1Q lose 100%.**
  - The top-4 events differ in **37 of 55 snaps**. The 05:07 snap the brief checked is one of the 18 that match. On 12-09, m1 swaps Dec-10 NCAAWB1H events for more KXGAMEAWARDS categories, which piles more of the book into a single reveal. Those 1H quotes drew zero P8-04 fills.
- **Misparse.** `CODE` assumes YYMONDD.
  - DDMONYY tickers parse to the wrong year. KXBTCTHRESHOLD-08DEC26 parses to 2008 and is always excluded, which fails safe. The *HOME-30NOV26 tickers parse to 2030 and are never excluded, but they are mx=0.
  - End-of-window codes parse too late. KXHORMUZMAX-26DEC13 is mx with 3 two-sided legs, and its data comes in daily from Dec 8. There is no year sanity check.
- **Gaps that remain (inherited):** undated multi-day events. KXPGATOUR-GRTI26 has 7 two-sided legs and exp 12-14 03:00, and KXGAMEAWARDS is still guarded only by `exp − 30 h` (LESSONS `## P1-01`).
- **Kill conditions remain measurable.** Fills carry `fair`, and settlement uses `result`. Two caveats:
  - Legs inside one event are not independent, so the 2-SE test must cluster by event.
  - With live and 1H flow removed, the count to 60 fills leans on Game Awards, which ends Dec 11.

## Recommendation
**SEAT m1, REPLACING P8-04** (same $5,000, no params override). Retire P8-04 once m1 is seated. Its book is already marked at the bid, and liquidating forfeits about 1.5–2.5c × ~456 contracts (about $7–11) of quoted edge. That is cheaper than letting it keep quoting live matches.

No params override can do the job, because `min_hours_left` drives both the exp guard and the start guard. Lowering it would weaken the Game Awards margin.

Queue **m2** (one change, in block), with `min_hours_start: 12` added to PARAMS:
1. Test `st - ctx.now < p.min_hours_start * 3600.0` in place of `min_hours_left` on the start line.
2. In `start_ts`, return None when `abs(st - ctx.now) > 60 * 86400`, so DDMONYY tickers fall back to the exp rule.

Gate it with a frame check that prints the events it removes and asserts that each removed at least one live market (LESSONS `## P8-06`). Have the kill test cluster by event.

## 2026-12-10 09:40 UTC — PM decision: NOT seated, file dropped (Kenji Albrecht)
The CRO's rule (an overround exists only at the touch) was tested on every snapshot in the ledger before seating.
Scripts: `pods/P8/analysis/overround_touch_scan.py`, `pods/P8/analysis/overround_maker_hedge_scan.py`
(run from the repo root after `scripts/sync_data.sh`). Frame: 63 snapshots, Dec 9–10, 31,269 event-snaps,
1,438 distinct active mx events.

| test | event-snaps | share |
|---|---|---|
| Σ mid > 1.02 (m1's trigger) | 2,351 | 7.5% |
| Σ YES bid ≥ 1 + maker fees | 315 | 1.01% |
| Σ YES bid ≥ 1 + taker fees (P8-10's lock) | 1 | 0.003% (one 2-leg ATP Challenger match, +0.03c) |
| one leg made 1c inside + the rest hedged at the bid, net of fees, > 0 | 81 | 0.26% (21 events) |
| same, edge ≥ 1c | 13 | — |
| same, edge ≥ 1c and every hedge leg's bid shows ≥ 50 contracts | **0** | — |

Reading: m1's trigger fires on 7.5% of event-snaps, and almost all of it is spread. At the touch the identity is
nearly never there, and where it is, the hedge bids are 0–1 contract dust (KXGAMEAWARDS, KXFEDDECISION far months).
There is no identity fair for a maker here; any fair m1 books is price-derived and cashable only at settlement,
which is the P8-04 bill. **STRUCTARB-001's maker side is closed.** The taker side (P8-10) stays: it fires only when
every leg carries depth, and both of its baskets so far were complete sets (3 and 4 legs, one ts each).
Source of the dropped file: commit f7536c8c. Reopen only with an independent fair (not a function of quoted prices).
