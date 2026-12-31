# P7 — Was the 2026-12-31 copper move real or a data artefact?

Desk P7 (industrials and fundamentals). Paper-money ledger only; public data under `data/` read, nothing written there; hold-out never opened; no Kalshi account tools used. Every number below comes from a script in `research/notes/code/` (each `p7_copper_*.py` has its `.out.txt`). Data synced 2026-12-31 22:47Z (`bash scripts/sync_data.sh`).

## Verdict

**Real move, same minutes across the metals complex (copper +14.3%, silver +3.2%, platinum +3.0%, aluminium +2.4%, palladium +1.9%, gold +0.9% in log terms over 02:29→03:29Z), crude/products/gas flat; the perp's whole book and Kalshi's own ladders moved with it. Not an index artefact. Public explanation: a US refined-copper tariff announcement, per one source (Trading Economics) that I could not corroborate with a primary document or time-stamp. The explanation is "reported, unverified"; the move itself is verified in the ledger.**

The 6.02 settlement print is the 22:00Z level after the move had retraced 7.2% from its high; it does not confirm the 03:00Z level. The brief's "+15.3%" is the simple return 5.5295→6.3782; the log return is 14.3%.

## (a) When, and one print or many (`p7_copper_a_tape.py`, `p7_copper_a_prints.py`, `p7_copper_f_daymax.py`)

- Not a single print. A ramp of ~2,000 prints. The 2-minute tape (`[ts,bid,ask,last,ref]`) shows ref at 5.5385 on the 02:43:19 tick, 5.6535 at 02:45:19, 5.8155 at 02:47:19, 6.156 at 02:58:16, 6.3355 at 03:12:16, 6.3782 at 03:29:10 and a day high of 6.488 at 04:32:55 (+17.3% vs 5.5295 at 02:27:19); last print high 6.4934 at 04:12Z.
- Start: first print above the prior range at ~02:42:10 (5.5322); the first real volume is the **02:44 minute** (223 prints, 9,591 contracts, 5.5759→5.6038); the single largest 1-minute step is 02:57→02:58 (+2.03%), the largest tape step 03:10→03:12 (+3.0%). The largest single print-to-print step is 2.37% (02:55:46 6.09 → 02:55:47 6.2359, 910 contracts), so there was a gap through the book once, inside a run of continuous prints.
- Volume (recorded prints, `panel.perp_prints`): 02:30–03:30Z 9,235 prints, 3,423,229 contracts, $21.2M notional; the hour before: 297 prints, 2,272 contracts, $12.5k. That hour is 56% of the day's 6.12M contracts. A pre-burst: the 02:39 minute printed 46 prints / 11,625 contracts (93% buys) at 5.5146–5.5237, four minutes before the move (the tape ticks 02:35:19 and 02:39:19 carry 1,271 and 5,300 contracts).
- Recorder limits: prints are recorded every ~5 min and the GET is paged; `_truncated` is empty, so I found no truncation, but a minute with no prints (02:41, 02:37–02:38) means nothing recorded, not nothing traded.

## (b) Did the perp's own book move together? (`p7_copper_b_book.py`)

Yes. Bid, ask, last and ref moved on the same ticks.

| 2-min tape | mid−ref (bp) mean / sd / max abs | last−ref (bp) sd / max abs | spread (bp) median / max | ref unchanged vs previous tick |
|---|---|---|---|---|
| before 00:00–02:40 | −0.38 / 1.05 / 3.1 | 4.55 / 16.5 | 2.54 / 5.4 | 6 of 82 |
| during 02:40–03:35 | 0.06 / 10.98 / 46.1 | 12.36 / 47.2 | 2.93 / 10.1 | 0 of 28 |
| after 03:35–05:00 | 0.25 / 3.60 / 9.8 | 4.64 / 12.5 | 4.85 / 7.7 | 0 of 44 |

- Lead/lag of 2-min log changes during the move: corr(Δref, Δmid) 0.990, corr(Δref, Δlast) 0.989; at ±1 tick 0.078 / 0.042. No lag between ref and trade price: ref did not move while the trade price stood still, and vice versa. First tick ≥ +1%, +2%, +5%, +10% vs 02:27: ref, mid and last are the same tick in all four (02:45:19, 02:45:19, 02:47:19, 02:58:16).
- ref_ts equals the tick time to <0.5 s on each of the 9 frames printed (no stale ref); on the tape ref changed on every tick during the move.
- The 30-min frames also carry `mark`: mark−ref was +1 bp at 02:27:19, **−176 bp at 02:58:16** (mark 6.0477, ref 6.156), −19 bp at 03:29:10, −16 bp at 04:00:01, +0.5 bp at 04:30:54. The mark is smoothed and lagged during the move; it is not the source of the jump.

## (c) Other perps (`p7_copper_c_crosssection.py`, `p7_copper_c2_timing.py`)

1-hour log return, tape ref 02:29→03:29Z (σ = std of 1-hour candle-close log returns, 2026-12-17..12-31 02:00):

| perp | log ret % | z | | perp | log ret % | z |
|---|---|---|---|---|---|---|
| copper | **14.34** | 53.8 | | gold | 0.95 | 4.9 |
| silver | 3.22 | 8.8 | | Brent | 0.40 | 1.1 |
| platinum | 2.96 | 7.3 | | WTI | 0.37 | 1.0 |
| aluminium | 2.38 | 6.6 | | RBOB | 0.26 | 0.7 |
| palladium | 1.93 | 4.2 | | diesel | −0.34 | −0.8 |
| | | | | HH gas | −0.04 | −0.1 |

- Not copper-only. All five other metals moved the same way in the same window; the energy perps did not. TTF is not on the tape, frames or prints (hourly candles stop at 01:00Z): no return.
- Timing (1-min print VWAP, first minute ≥0.5% from the 02:00–02:30 VWAP): copper 02:44, aluminium 02:44, silver 02:44, gold 02:46, palladium 02:42, platinum 02:37 (thin); Brent 03:29, WTI 02:59, the rest never. 2-min tape returns 02:41→02:49: copper +5.28%, aluminium +2.01%, platinum +1.84%, silver +1.76%, palladium +1.21%, gold +0.51%, energy ~0. Correlation of 2-min ref returns with copper over 02:40–03:35 (n=27): palladium 0.75, platinum 0.71, silver 0.69, gold 0.66, aluminium 0.55 (crude 0.4–0.55 and HH 0.46 are noise-level at n=27).
- Contracts 02:30–03:30 vs the 30 minutes 02:00–02:30 (the script loads prints from 02:00, so the comparison window is half an hour): gold 14.3M vs 2.0M, silver 6.3M vs 0.7M, aluminium 28k vs 7k, palladium 1.6M vs 0.35M, platinum 1.2M vs 0.27M; copper 3.4M vs 394.
- Caution: the other metals' moves are 3–7x smaller than copper's, so copper-specific news is on top of a metals-wide impulse.

## (d) Kalshi's own source against the perp (`p7_copper_d_settle.py`)

Rules text (`meta/rules.json`): resolution is "the close price of the 1-minute candlestick for copper … at 5:00 PM EST" (the touch markets cite "Pyth - Copper"). Filed prints (`meta/settle_values.json`): KXCOPPERD, KXCOPPERW, KXCOPPERMON of 12-31 = **6.02** each (n 60/40/40). Perp ref at that close: 6.0242 (66 s before 22:00Z) and 6.0230 (54 s after). The 11 copper prints on file vs perp ref before the close: mean −0.5 bp, sd 4.6, max abs 8.0 bp (prints are on a 0.01 grid ≈ ±9 bp at 5.5). Rung results on 12-31 match 6.02 exactly (0 inconsistent of 60/40/40; lowest NO strike 6.02 for D and W, 6.05 for MON). So Kalshi's source and the perp agreed at 22:00Z. That says the two series are the same price in the afternoon, not that they agreed at 03:00Z; the independent check of the jump itself is (e). The touch markets (KXCOPPERHIGHM/LOWM) were not yet settled.

## (e) When the ladders repriced (`p7_copper_e_rungs.py`, `p7_copper_e2_stepvol.py`)

2-minute fine frames carry a volume-step row for every rung that traded since the previous tick. Quotes of a tick are fetched up to 30–70 s after the tick's `ts`; the perp is fetched first, so a rung quote can see a perp ~1 minute newer than the printed ref (resolution limit).

- Contracts traded in all copper ladders per 2-min tick (rungs trading / contracts): 02:31–02:41 0–3 rungs, ≤98 contracts (a 98-contract trade in D T5.64 at 02:39:19); **02:43:19: 17 rungs, 10,533 contracts**; 02:45:19: 37 rungs, 11,726; 02:47:19: 57 rungs, 13,983; 02:56:16: 61 rungs, 24,064. Before that, 01:30–02:41 averaged ≈10 contracts a tick.
- First rung mid ≥10c away from its 02:27 baseline: the **02:45:19 tick** (MON T5.51 +33c, W T5.60 +59c, D T5.52 +46c, MON T5.57 +51c); at 02:47:19 D T5.64 +78c. The 02:43:19 tick already showed 5.66–5.90 YES rungs at 5–14c with heavy volume (e.g. D T5.70, 1,219 contracts) when the ref said 5.5385. Consistent with the quotes having been taken ~1 minute after the ts, when the perp printed 5.58–5.60.
- 30-min frames: ladder median strike (YES-mid crossing 0.5) was 5.518 (D), 5.520 (W), 5.521 (MON) at 02:27:19 and **6.373 / 6.367 / 6.367 at 03:29:10**, against ref 6.3782. At 02:58:16 the ladders were one-sided (no 0.5 cross; rungs 33/25/14 with bids). The touch (HIGHM) rungs had yes bids 0.24–0.39 at 02:58:16 and 0.18–0.87 at 03:29:10. So Kalshi's ladders re-centred on the perp's new level at every frame, including at 03:29Z: the ladder and the perp agree on the level, but both are fed by market makers watching the same price, so this is corroboration of the repricing time, not an independent source.
- Limit: a rung that nobody trades prints no row, so "first repriced" is a lower bound at the rung level; the earliest visible reaction is the 02:43:19 tick.

## (f) Public explanation (WebSearch, mode standard, 7 searches; WebFetch of 5 pages)

- Found: https://tradingeconomics.com/commodity/copper?user=zzalgiers, a page showing "Copper rose to 6.02 USD/Lbs on December 31, 2026, up 9.87% from the previous day", "Copper prices surged more than 10% to above $6 per pound, reaching their highest level since November," "after the US announced a 15% tariff on imports of refined copper starting January 1, 2027," "An additional 30% tariff is scheduled for January 2028, with copper alloys also covered". Quotes taken from a WebFetch summary of the page, the page has no retrieval date and no time of day. Its own "previous day" is 5.48 (ledger's 12-30 print is 5.51; 5.48 is the 12-22 and 12-28 print), and the page also holds an item "Copper increased to 5.62 USD/Lbs, the highest since December 2026" that does not fit 6.02, so it is a mixed snapshot.
- Context, read: https://www.federalregister.gov/documents/full_text/html/2025/08/05/2025-14893.html (Proclamation 10962): the Secretary was to report by June 30, 2026 and recommended "a phased universal import duty on refined copper of 15 percent starting on January 1, 2027" (30% from 2028 per the proclamation text, paraphrased). The White House fact sheet of June 1, 2026 (https://www.whitehouse.gov/fact-sheets/2026/06/fact-sheet-president-donald-j-trump-updates-tariffs-on-steel-aluminum-and-copper-imports/) does not mention refined copper.
- Not found: any primary document (White House, Federal Register, Commerce), wire story or press report of a refined-copper tariff announcement on 2026-12-31, or its time. Searches "copper price December 31 2026", "COMEX copper surge", "copper tariff announcement", "copper December 31 2026 record high" returned only 2025 and early-2026 items. No Comex roll or index change was found in anything I read. The Kalshi HIGHM page snapshot is dated 2026-12-14 and says nothing about 12-31.
- Not explained by any source: why aluminium, silver, platinum, palladium and gold rose with copper within the same minutes.

## What this does and does not show

- Shows: the jump is in the perp's own trades (6.1M contracts on the day, 56% in one hour), in bid/ask/last/ref together, in five other metals perps in the same minutes, and in the Kalshi ladders' prices from the 02:43:19 tick on. A data artefact (one bad index point, a stale ref, a single print) would not do that.
- Does not show: the cause. The tariff story is a single secondary page; I cannot say the announcement was made at ~02:43Z.
- The settlement print 6.02 sits 7.2% below the 04:32Z ref high and +8.95% vs 02:27Z.

## Code

`research/notes/code/`: `p7_copper_a_tape.py` (tape 01:30–04:30), `p7_copper_a_prints.py` (prints per minute), `p7_copper_b_book.py` (frames + basis + lead/lag), `p7_copper_c_crosssection.py` (1-h log returns, 11 perps + z), `p7_copper_c2_timing.py` (day path, window returns, print-minute timing), `p7_copper_d_settle.py` (settle prints vs ref, rung results), `p7_copper_e_rungs.py` and `p7_copper_e2_stepvol.py` (ladder repricing from 30-min and fine frames), `p7_copper_f_daymax.py`. Run from the repo root after `bash scripts/sync_data.sh`.
