# Barrier bounds: path / touch markets vs terminal ladders on the same underlying (P5 researcher, session 2026-12-21 00:10-00:35Z)

Read-only. Nothing under `data/`, `engine/`, `fund/`, `strategies/`, `config/` touched; no account tools called; nothing committed. Public connector reads only.
Scripts (both in this folder, rerunnable, import only `engine.fees`):
- `research/notes/barrier_bounds_scan.py` — the hard-bound scan below (`python3 research/notes/barrier_bounds_scan.py`).
- `research/notes/barrier_reflection_ratio.py` — the descriptive path/terminal ratio table (section 5).

**Data:** all 49 recorded frames in `data/snaps` (2026-12-19 23:36Z to 2026-12-21 00:01Z, 30-minute cadence; Sat 23:36 to Mon 00:01, so one weekend, no weekday session). `data/episodes/2026-12-19..21` (49 steps, 160 watched markets, top of book plus 82 + 1,646 + 52 trade prints) used only to cross-check the surviving twin-lock quotes. `data/meta/settled.json` is `{}` (read 00:1xZ): nothing in the ledger has settled.

## 1. What exists, and what the recorder captures

Path / touch series configured for P5 (`config/fund.json universe.series_by_pod.P5`, 22 series) plus the P4 path series the P4 prefixes pull in. "rules" = market ids in `data/meta/rules.json` (the engine's live universe); "snaps" = distinct market ids ever recorded in `data/snaps`; frames out of 49.

| series | measure / source | window or deadlines | rules | snaps | frames | terminal ladder on the same number (recorded?) |
|---|---|---|---:|---:|---:|---|
| KXAAAGASMAXM / MINM | AAA US regular, "at any time" | Dec 1-31 2026, close 12-31 04:59Z, exp 2027-01-01 05:15Z | 12 / 11 | 5 / 7 | 49 | KXAAAGASM (Dec 31, close 04:59Z), KXAAAGASD, KXAAAGASW (Dec 20/21 readings): yes |
| KXAAAGASMAX / MIN | AAA US regular | Issuance (Mar 23) - Dec 31, close 06:25Z | 13 / 7 | 6 / 2 | 49 | same ladders: yes |
| KXDIESELMAXY / MINY | AAA diesel | 2026, close 12-31 04:59Z, exp 2027-01-07 | 13 / 8 | 3 / 6 | 49 | KXDIESELMON, KXDIESELYE (Dec 31), D, W: yes |
| KXAAAGASMAXTX / MINTX (and CA, NY, FL, MINCA) | AAA state, "by Dec 31" | 2026, close 12-31 14:55Z | 10 / 6 (CA 8/4, NY 8/5, FL 7/4) | 4 / 2 (CA 6/1, NY 3/3, FL 2/0) | 13-49 | KXAAAGASMTX (Texas Dec 31): yes; no CA/NY/FL terminal listed |
| KXGOLDHIGHM / LOWM | Pyth Gold, 1-min closes (feed 3712) | after Dec 9 17:20 ET, before Jan 1 00:00 ET | 8 / 8 | 2 / 2 | 49 | KXGOLDMON (Dec 31 5pm ET), KXGOLDD (Dec 21), KXGOLDW (Dec 24), KXGOLDEVENT: yes (KXGOLDDIRY is Pyth XAU/USD feed 346, a different symbol) |
| KXBRENTHIGHM / LOWM | Pyth Brent (3446) | same window | 8 / 8 | 3 / **0** | 49 / 0 | KXBRENTMON, D, W: yes |
| KXNATGASHIGHM / LOWM | Pyth NATGAS (3265) | same window | 8 / 8 | 2 / **0** | 49 / 0 | KXNATGASMON, D, W: yes |
| KXCOPPERHIGHM / LOWM | Pyth Copper | same window | 8 / 8 | **0** / 2 | 0 / 49 | KXCOPPERMON, D, W: yes |
| KXSILVERHIGHM / LOWM | Pyth Silver | same window | 8 / 8 | **0** / 1 | 0 / 2 | KXSILVERMON, D, W: yes |
| KXWTIHIGHM / LOWM | Pyth WTI (3063) | same window | 7 / 8 | 4 / **0** | 49 / 0 | **none on Pyth WTI**; KXWTI / KXWTIDIRY are ICE settles (another source) |
| KXWTIMAX / MIN | ICE "front-month settle prices" | Issuance - Dec 31, strikes 115-200 / 50-65 | 10 / 12 | 10 / 7 | 49 | KXWTI (Feb-27 contract), KXWTIDIRY: recorded, but strikes never overlap in the lock direction |
| KXNGASMAX / MIN | EIA Henry Hub spot | Issuance - Dec 31 | 7 / 5 | 4 / 1 | 49 / 24 | none on EIA spot |
| KXWHENWTIHIT | Pyth WTI, "at least $90", nested deadlines | after Dec 14 17:00 ET; 7 deadlines Jan 1 - Jul 1 2027 | 7 | 3 | 49 | KXWTIHIGHM strikes below 90 (same feed 3063): yes |
| KXWHENGOLDHIT / WHENSILVERHIT | Pyth Gold 3712 / Silver, nested | 7 deadlines each | 7 / 7 | **0 / 0** | 0 | KXGOLDHIGHM; not recorded |
| KXWTIHIT / KXGOLDHIT / KXSILVERHIT | first-passage race (73 before 81 / 3500 before 3850 / 40 before 45), one YES market each | to 2027-12-30 | 1 each | 1 / 1 / 1 | 49 / 49 / 38 | none (no other market on a "before" race) |
| KXPLATINUMHIGHM/LOWM, KXPALLADIUMLOWM (P6) | Pyth | monthly | 8 each | 0 | 0 | not recorded |

**Not archived at all in `data/snaps` (vol24 = 0 dropped by the recorder, per `p5-funnel-audit` and `LESSONS`):** 7 of the 22 P5 series: KXWTILOWM, KXBRENTLOWM, KXNATGASLOWM, KXSILVERHIGHM, KXCOPPERHIGHM, KXWHENGOLDHIT, KXWHENSILVERHIT = 54 market ids that exist in `rules.json`. They cannot be replayed or backtested from the ledger; whether the live ctx hands them to a bot I did not test (the funnel audit says it does). Two I pulled live: KXWHENGOLDHIT-4000 (7 deadlines, fetched 2026-12-21T00:16:45.587Z) and KXBRENTLOWM-31DEC26 (8 strikes, 00:17:57.399Z); results in section 4.

## 2. Hard-bound scan (every recorded frame)

Method (see the script docstring). Claim B implies claim A means buy YES(A) at its ask and NO(B) at `1 - yes_bid(B)`: payoff is at least $1 in every state, so profit/contract >= `yes_bid(B) - yes_ask(A) - fee_A - fee_B`. Lots = floor(min of the two top-of-book sizes); NO sizes are the opposite YES sizes (snaps carry no `nbs`/`nas`). Fee = `engine.fees.fee` (taker `ceil(0.07*C*P*(1-P))`, per leg, multiplier 1.0 on every series here per `data/cache/kalshi_series.json`: `quadratic`; only KXAAAGASM is `quadratic_with_maker_fees`). For a path-min (less-than) market A and a terminal ladder T at a strike at or below A's: {path-min < Kp} or {terminal > Kt} always holds, so buy YES(A) + YES(T), cost = ask_A + ask_T. "Exact" = same rules-text measure and feed; "inexact" = different source or symbol.

| family | exact-tier pair-frames compared | distinct pairs | gross crossing (ask_A < bid_B) | net > 0 after fees at depth | closest approach |
|---|---:|---:|---:|---:|---|
| i path-max YES + terminal NO (strike of path <= strike of terminal), AAA 208, Brent 559, gold 42, natgas 68 | 877 | 38 | **0** | **0** | -1c (AAA MAXM 3.70 ask .02 vs KXAAAGASM 3.90 yes bid .01, frame 0, 1,000 lots); Brent -22c, gold -23c, natgas -7c |
| iv path-min YES + terminal YES, terminal strike below (AAA, diesel, copper, gold, silver) | 1,220 | 32 | **0** | **0** | -2c (diesel MINY 4.50 vs YE 4.40) |
| iv same strike (tie risk), AAA + diesel | 265 | 6 | **0** | **0** | -1c |
| ii-w yearly vs Dec path windows (AAA MIN vs MINM) | 225 | 5 | **0** | **0** | -2c |
| ii-s strike monotonicity inside one path event (AAA, Texas, diesel, gold, Brent, copper) | 1,458 | 45 | **0** | **0** | 0.0c (AAA MAXM 3.55/3.60, frame 5, 13 lots, fees make it -2c) |
| ii-t strike monotonicity inside one terminal ladder (all groups; not P5's series, for context) | 25,923 | 1,088 | **1** | **0** | +2c gross: KXNATGASD T3.135/T3.140, frame 47, **1 lot**, net -2c |
| v nested deadlines inside one KXWHENWTIHIT event | 65 | 3 | **0** | **0** | -19c |
| vi KXWHENWTIHIT Jan-1 deadline vs KXWTIHIGHM strike < 90 (same feed 3063) | 18 | 2 | **0** | **0** | -24c |
| **Total, exact tier** | **29,968** | | **1** | **0** | |
| Inexact tier (HIGHM/LOWM WTI vs ICE ladders, WTIMAX/MIN, KXGOLDDIRY vs gold path) | 8,215 | | 0 | 0 | best -4c |

Reading this: no path market was offered below the terminal ladder it bounds in any of 877 comparisons; the closest was one tick (-1c: a 2c path ask against a 1c terminal bid on the AAA tail rungs). Strike overlap is the real limiter of family i: only AAA, Brent, gold and natgas have path strikes at or below a recorded terminal strike; for diesel (MAXY 6.60+ vs YE up to 6.40), copper HIGHM, silver, WTIMAX (115+ vs ladder <= 105) there is no pair in the bounding direction. Pairs are quoted by the same few resting quoters (LESSONS "adjacent rungs of one series stay ordered"), the path books being wide (Brent/gold/WTI 5-15c) only enlarges the gap.

Stale-side check (LESSONS): the only candidate sides with a displayed price on a "dead" bracket were KXBRENTLOWM T82/T84/T86/T88 (perp hourly close min 82.24 since window start, section 4), which show YES bid 0.95-0.99 and **no ask on three of four** (`ask None`, bid size 3,957-5,000): nobody sells the certainty, so there is no stale side with size.

## 3. The twin lock (AAA yearly MIN 3.20 vs December MINM 3.20)

Trade: buy KXAAAGASMINM-26DEC31-3.20 YES and buy KXAAAGASMIN-26DEC31-3.20 NO. Payoff >= $1 as long as the yearly market has not been breached before Dec 1. **Evidence the caveat is closed (n = 2):** AAA path markets close at the moment the barrier is crossed: `get_market` KXAAAGASMINM-26NOV30-3.60 (fetched 2026-12-21T00:16:28.030Z) shows `close_time` 2026-11-25T14:23:52Z, result yes, while KXAAAGASMINM-26NOV30-3.30 (00:16:16.027Z; never crossed) closed on the scheduled 2026-11-30T04:59Z, result no. A yearly market still open on Dec 20 therefore had no earlier breach; so the lock is a hard bound, not "soft". (It is not evidence for the Pyth path series: KXBRENTLOWM T84-T88 are still open and quoted 0.97-0.99 although the perp printed 82.24 below them, section 4.)

Frames with gross crossing (yearly YES bid > MINM YES ask): 17 of 49; net > 0 after fees at the lots shown: 14 frames (18-27, 30, 32, 34, 35 = 12-20 08:46Z to 17:23Z). One rung pair. Per frame:

| frame (UTC) | MINM ask x size | MIN yes bid x size | lots | net $ at depth |
|---|---|---|---:|---:|
| 12-20 08:46 | .10 x 652 | .12 x 10 | 10 | 0.05 |
| 09:16 | .10 x 782 | .12 x 3 | 3 | 0.01 |
| 09:47 | .10 x 753 | .12 x 6 | 6 | 0.03 |
| 10:17 | .09 x 1,254 | .12 x 6 | 6 | 0.09 |
| 10:48 | .09 x 1,254 | .12 x 6 | 6 | 0.09 |
| 11:18 | .08 x 5 | .12 x 6 | 5 | 0.13 |
| 11:48 | .09 x 1,454 | .12 x 6 | 6 | 0.09 |
| 12:19 | .09 x 410 | .13 x 2 | 2 | 0.04 |
| **12:49** | .09 x 410 | .12 x 31 | **31** | **0.52** |
| 13:19 | .09 x 32 | .11 x 38.23 | 32 | 0.23 |
| 14:50, 15:52, 16:53, 17:23 | .08 x 5 | .10 x 53 / 31.6 | 5 | 0.03 each |
| sum over the 14 frames (the same lots re-counted) | | | | **1.40** |

Arithmetic of the best frame (12:49, 31 lots): cost per lot 0.09 + (1 - 0.12) = 0.97, gross 3.0c = $0.93; fees `ceil(0.07*31*0.09*0.91*100)/100 = $0.18` and `ceil(0.07*31*0.88*0.12*100)/100 = $0.23`, total $0.41; **net $0.52 (1.7c/lot)**. At 1 lot each leg pays the 1c minimum (6 frames net > 0 at 1 lot, best 2c). The yearly leg is the thin one (2-53 lots), and the episodes confirm it was real and consumed: a 20-lot NO-side print at 0.12 on KXAAAGASMIN-26DEC31-3.20 at 12-20 09:12:47Z (`data/episodes/2026-12-20`), later 32.16 + 5 + 15.88 lots at 0.10 (16:51:54Z). Episode books for the 160-market watch set match the snaps frame by frame (e.g. 12-20 08:46:08 MIN yes [0.12, 10.0], MINM no [0.90, 652.0]). The lock has been closed since 12-20 17:55Z: frame 48 (12-21 00:01) MINM .05/.08 (5), MIN .07/.11; live books pulled after 00:17Z (`get_market_orderbook`, no fetched_at in that tool's result): MIN yes bid 0.07 x 33.15, NO bids to 0.90 x 95 (ask 0.10); MINM yes bid 0.05 x 61.4, NO bid 0.92 x 27 (ask 0.08): MINM ask .08 + (1 - .07) = 1.01, gross -1c.

## 4. Live reads on series the recorder does not archive (single snapshot, not a count)

- KXWHENGOLDHIT-4000-14DEC261700, fetched 2026-12-21T00:16:45.587Z, feed 3712, 7 deadlines: yes bid/ask Jan 1 .05/.14, Feb 1 .29/.39, Mar 1 .41/.50, Apr 1 .50/.58, May 1 .55/.63, Jun 1 .58/.66, Jul 1 .61/.69 (the Apr 1 market shows 0.49 last; the others last 0). Nested-deadline lock needs an earlier deadline's bid above a later deadline's ask: for adjacent deadlines the margins (earlier bid minus later ask) are Jan -.34, Feb -.21, Mar -.17, Apr -.13, May -.11, Jun -.11, so the closest approach is -11c. Not violated. Gold at the perp is ~3,676; 4,000 is +8.8%.
- KXWHENWTIHIT-90, same fetch (00:16:45.616Z), feed 3063, bid/ask Jan .04/.09, Feb .26/.36, Mar .43/.53, Apr .51/.61, May .56/.66, Jun .59/.69, Jul .62/.72: monotone; adjacent margins (earlier bid minus later ask) Jan -.32, Feb -.27, Mar -.18, Apr -.15, May -.13, Jun -.13, closest approach -13c.
- KXBRENTLOWM-31DEC26, fetched 00:17:57.399Z: T88 bid .99 x 3,957 / no ask; T86 .98 x 5,000 / none; T84 .97 x 5,000 / none; T82 .95 x 400 / .99 x 196; T80 .11 x 1 / .20 x 100; T76 .01 / .08; T72 none / .05; T68 none / .05. The perp's hourly closes since the window start have a minimum of 82.24 (`data/cache/perp_candles.json`, KXBRENTFUTURE, 12-15 17:00Z; low 81.98), so T84-T88 are crossed and priced as such; T82 sits on the wick (82.24 close, 81.98 low); T80 is not crossed and trades 0.11/0.20. The market agrees with the perp within a rung. No dead bracket with a bid.
- Same perp check for the other Pyth path markets still quoting (hourly closes since 2026-12-09 22:20Z, perp not Pyth): Brent HIGHM T90 (perp max close 90.01, YES .60/.70: on the line), gold HIGHM T3850 (max close 3,829.7, high 3,843.5: not crossed, .23/.33), silver LOWM T41 (min close 41.51, **low 40.868 < 41**, YES .41/.51 at 12-21 00:01: wick-only, priced as ~50%), natgas HIGHM T3.7 (perp close max 3.798, **2.6% above the strike**, YES .03/.13). The natgas case is the Pyth-vs-perp basis from `research/notes/natgas-ladder-basis-2026-12-20.md` (ladders sit 10-23c below the perp ref) and shows that perp-observed extremes cannot be used as "already hit" evidence on natgas.

## 5. Soft reflection signal (touch about 2x terminal): descriptive only

`barrier_reflection_ratio.py`: path-market mid divided by the same-frame terminal-implied P (linear interpolation of two-sided mids between bracketing rungs of the terminal ladder, rungs with spread <= 10c, path spread <= 15c, terminal P between 1% and 60%). Frame-strike observations are heavily autocorrelated; "distinct strikes" is the real count of cells.

| pair | n | median ratio | p25 / p75 | distinct strikes |
|---|---:|---:|---|---:|
| gold HIGHM vs MON | 32 | 2.27 | 2.09 / 2.63 | 2 |
| gold LOWM vs MON | 47 | 2.12 | 2.10 / 2.14 | 1 |
| Brent HIGHM vs MON | 72 | 1.94 | 1.85 / 2.09 | 3 |
| copper LOWM vs MON | 51 | 2.36 | 1.89 / 3.38 | 2 |
| natgas HIGHM vs MON | 30 | 0.86 | 0.76 / 0.86 | 2 (basis, see above) |
| AAA Dec max vs Dec-31 ladder | 140 | 1.00 | 0.57 / 1.67 | 4 |
| AAA Dec min vs Dec-31 ladder | 175 | 1.49 | 1.22 / 4.33 | 4 |
| diesel MINY vs YE | 146 | 1.37 | 0.83 / 1.67 | 3 |

The continuous Pyth-feed books (gold, Brent, copper) already sit at about 2x their terminal ladders (1.9-2.4), i.e. the market quotes the reflection principle itself; the AAA books, which are a daily walk, sit well below 2 (1.0-1.5) as discrete monitoring requires. The table says where quotes are, not whether they are right.

**Settled-sample test: not possible, underpowered, no edge claimed.** Needed: settled path events with the terminal ladder's price (and the path price) from before the outcome. (a) `data/meta/settled.json` = `{}`. (b) The connector returns outcomes only for markets whose exact ticker I supply: `search_markets` (query "How high will US gas prices get in Nov 2026", 00:16:10Z) lists upcoming events only, `get_event_odds` KXAAAGASMAXM-26NOV30 (00:16:03Z) returns the closed event with 0 outcomes, and eight guessed Nov MAXM strikes (3.60/3.70/3.75/3.80/3.85/3.90/3.95/4.00) all returned HTTP 404; the two I could read were KXAAAGASMINM-26NOV30-3.30 (result no, last 0.01), KXAAAGASMINM-26NOV30-3.60 (result yes, last 0.99, closed 11-25T14:23:52Z) and the terminal KXAAAGASM-26NOV30-3.60 (result no, last 0.01), each fetched 00:16:16-00:16:28Z. (c) `get_market` has no price history ("Historical quotes ... unavailable"), so nothing gives the ex-ante price. Count of settled path events with an ex-ante price I can use: **0** (outcomes seen: 3 markets, 1 event). Far below the 30 needed. The test is not run.

## 6. Things I believe are wrong or limited (labelled)

1. **Verified (data):** 7 of 22 configured P5 series, 54 market ids, have zero recorded rows in `data/snaps` (vol24 = 0); BARRIER-501/502 cannot be replayed on them, and any bot trading them has no eligibility calendar (LESSONS "before seating, write its eligibility calendar").
2. **Verified (data):** perp hourly candles are not the Pyth path-series source for natgas (perp close max 3.798 vs strike 3.7 quoted .03/.13). **Unverified (code read, not run):** `strategies/p5_path/p5_reflect_extremum.py` lines 115-124 prices an already-exceeded barrier at `p_hit` 0.97 from the perp's day extremes; once the monthly-window bug (`month_start_day(m.close-1)`) is fixed, a natgas HIGHM T3.7 / T3.8 market would be priced YES 0.97 against a 0.03/0.13 book. Test before fixing: print `days` extremes vs strike for KXNATGASHIGHM on the synced ledger.
3. **Verified (two markets):** AAA path markets finalise early at the crossing (`close_time` moves), Pyth HIGHM/LOWM do not (KXBRENTLOWM T84-T88 open at 0.97-0.99 after the perp crossed). A bot that reads `m.close` for a path market would see a different clock on the two families (LESSONS "derive from the ticker, never `close`"). n = 2 and 1; confirm with more tickers.
4. **Limits:** one weekend, no weekday frames (all 49 are Sat 23:36 - Mon 00:01Z, energy perps shut for 46); top-of-book sizes only (depth for held markets only); markets with vol24 = 0 absent, so far rungs and 7 series are missing from every count; frames are 30 minutes apart, so a lock that lives under 30 minutes is invisible and one that lives 91-121 s (LESSONS fetch lag) cannot be traded anyway; the engine's own 1c-per-leg minimum fee at 1 lot makes sub-5-lot locks worthless.
5. **Sources:** WebFetch of the Kalshi market page for KXAAAGASMAXM and of the Wikipedia reflection-principle page returned `PROVENANCE_REQUIRED` (permission not granted); I did not open any web page, so I cite none. Rules text and outcomes come from connector results with the timestamps above; the reflection principle is cited only as `STRATEGY_GUIDE.md` line 150 and is not relied on for any number.
