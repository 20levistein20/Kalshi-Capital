# P7: copper ladder settlement basis measured from settled outcomes (2026-12-22, research, read-only)

Author: quant, desk P7. A measurement; it claims no trading edge, seats nothing, and edits nothing outside `research/notes/`.
Reproduce: `python3 -I research/notes/code/p7_copper_settle_basis.py` (stdlib only, deterministic, two runs byte-identical; output saved in `research/notes/code/p7_copper_settle_basis.out.txt`). Every number below is printed there unless it is tagged "cited".
Inputs: ledger `data/meta/settled.json`, `data/meta/perp_tape.json`, `perp_bars.json`, `data/cache/perp_candles.json`, `data/snaps/*` (synced 12-22 17:46Z), plus six connector `get_market` results that are NOT in the ledger, kept in `research/notes/code/p7_copper_settle_inputs.json` and flagged EXTERNAL.

## Question
The copper ladders (KXCOPPERD, KXCOPPERW) fit a centre about 0.5 c/lb below the perp ref (LADDERFAIR-714: D median -0.50 c, 83 of 86 fits negative; W -0.55 c). That is fitted from the market's own rung prices, so it cannot separate a market mispricing from a settlement basis (Pyth against perp index). Here the basis is read from SETTLED rung results only.

## Method
For one event the settled rungs give the highest YES strike `k_y` and the lowest NO strike `k_n`. Rule text (verbatim in the inputs file, fetched from the connector today for T5.48 and T5.50 of 12-21): "close price of the 1-minute candlestick for copper ... is above K USD/Lbs" and "The settlement value is rounded to the nearest 2 decimal places". So YES <=> round(S,2) > K, strict. Working in integer cents: the rounded value is in (k_y, k_n], and the UNROUNDED settle is in **[k_y + 0.5 c, k_n + 0.5 c)**. The naive bracket (k_y, k_n] is 0.5 c too low and is printed only for comparison. The bracket function has a brute-force self-test over S on a 0.1 c grid for both strict "above" and non-strict "at least" (the latter moves both edges by 1 c; not used for copper, whose rungs are all "above"). Basis = S - perp level at the close, level = last tape row with ts <= close (the ref the strategies price from) and, separately, the hourly candle close (label = end of the hour; this is the perp TRADE price).

## Result per event

| event (close) | highest YES / lowest NO | unrounded settle S | perp level at close | basis interval S - level, c/lb | as bp of price | source of results |
|---|---|---|---|---|---|---|
| KXCOPPERD-26DEC2117 (12-21 22:00Z) | 5.48 / 5.50 | [5.485, 5.505) | tape ref 5.4986 (row ts 22:00:00) | **[-1.36, +0.64)** | [-24.7, +11.6) | ledger: T5.42-T5.48 YES; the NO rung T5.50 is EXTERNAL |
| same | same | same | candle close 5.5002 | [-1.52, +0.48) | [-27.6, +8.7) | same |
| KXCOPPERD-26DEC1717 (12-17 22:00Z) | 5.48 / 5.50 | [5.485, 5.505) | candle close 5.4875 only (no tape/bars/frames before 12-19) | [-0.25, +1.75) | [-4.6, +31.9) | EXTERNAL only |
| KXCOPPERD-26DEC1617 (12-16 22:00Z) | 5.32 / 5.34 | [5.325, 5.345) | candle close 5.3378 only | [-1.28, +0.72) | [-24.0, +13.5) | EXTERNAL only |

Timestamp alignment, D21: the tape rows run every 2 minutes (21:56:00, 21:58:00, 22:00:00, 22:02:00 ...); `ts` is the engine's fetch time. The ref over 21:52 to 22:02 spans 5.4980 to 5.5005, and reads 5.4986 from 22:00 to 22:10 and in the 22:17 and 22:49 frames (flat after the 22:00Z CME halt). So the level uncertainty from timing is about +-0.1 c and is small against the 2 c bracket. The hourly candle is labelled 22:00 (the hour 21:00-22:00) and sits 0.16 c above the tape ref on D21; over the 7 hours where both exist it is +0.14 c on average (rms 0.21 c, max 0.27 c, one trading day).

## Counts and honest n
- **Settled copper D/W events with a two-sided bracket: 3**, all KXCOPPERD, on **3 distinct closes** (n_eff = 3; there is no D/W pair on one close). **In the ledger alone: 1** (D21) and it is one-sided there (four YES rungs, no NO rung settled in `data/`); the NO boundary rung comes from the public connector. No KXCOPPERW has ever settled (the first is 12-24 18:45Z); the connector 404s on KXCOPPERW-26DEC1713 and KXCOPPERD-26DEC1817, so I found no earlier W event.
- **Events with an index-type tape ref at the close: 1** (D21). The other two have only the hourly candle close, a trade price, so they are weaker evidence about the basis to the ref.
- **Informative (bracket narrower than 2 c): 0 of 3.** All three sit at the 2.0 c floor, which is the daily rung step (weekly step is 3 c, month-end 6 c). Nothing can be narrower than one step.
- Mean and range of the basis interval (candle level, 3 events): midpoints -0.28, +0.75, -0.52 c, **mean -0.02 c**; union of the intervals [-1.52, +1.75) c; each interval is 2.0 c wide, so the mean of midpoints has a sampling spread of about 0.6 c / sqrt(3) = 0.35 c (uniform-in-bracket assumption, not a fitted figure). With the tape ref (n = 1): midpoint -0.36 c, interval [-1.36, +0.64) c.
- Intersection of intervals (the constant basis values that fit every event): candle level **[-0.25, +0.48) c**; tape-ref level (n = 1) [-1.36, +0.64) c.

## Is the data consistent with -0.5 c, with zero, or undetermined?
- **Zero basis is inside every interval** (margins +0.48 to +0.72 c on the candle level, +0.64 c on the tape ref).
- **A -0.5 c basis is inside the D21 interval on both levels (margin +0.86 / +0.98 c) and D16 (+0.78 c), and just outside D17 (-0.25 c, candle level).** That one exclusion rests on a hourly trade-price close from a day when that hour's range was 1.55 c (the ref at that minute is not in the ledger), so it is soft. Illustrative likelihood ratio of zero over -0.5 c on the three candle-level events: **7.9 at noise e = 0.21 c, 1.9 at e = 0.5 c, 1.3 at e = 1.0 c** (the 0.21 c is a 7-point estimate from one quiet day; the larger e values are assumptions, not measured). On the single tape-ref event the likelihood ratio is 1.00.
- **Verdict: undetermined, leaning zero.** The data cannot reject -0.5 c on index-type evidence (n_eff 1, interval width 2.0 c against the effect of 0.5 c) and mildly prefer zero on weaker candle evidence. It cannot distinguish a basis from 0 to about +-0.6 c. They do rule out a basis of magnitude 1.5 c or more at the 12-21 close (the D21 interval ends at -1.36 c / +0.64 c).
- **The -0.5 c ladder offset is the rounding rule, not evidence of a basis.** The ladder fit uses `K` as a continuous threshold, but YES is `S >= K + 0.5 c`. With S ~ N(mu, sd), P(YES) = Phi((mu - K - 0.5 c)/sd), so the fitted centre is c = mu - 0.5 c. Zero basis therefore predicts c - ref = -0.50 c, and the cited medians (-0.50 c D, -0.55 c W; OVERREACT-831: -0.52 c, 83 frames) give an implied settlement basis mu - ref = **+0.00 c (D), -0.05 c (W)**. That is arithmetic on the cited fits (I did not re-run them) and it is not independent of the market. It does say that the LADDERFAIR-714 "centre offset" and the OVERREACT-831 rounding term are one number, not two. If the settlement basis were really -0.5 c as well, the ladder centre would sit at ref - 1.0 c, and the market is not there.

## What the rules say about the settle source
`data/meta/rules.json` (all 140 KXCOPPERD/W/PERP entries) and the connector's `rules_primary`/`rules_secondary` name NO feed and no exchange: "the close price of the 1-minute candlestick for copper on <date> at 5:00 PM EST (D) or 1:45 PM EST (W)", "rounded to the nearest 2 decimal places", the 4:59 candle "closes at 5:00:00 PM", and "if no data is published by the specified source agency for the specified time, then the most recently available published data will be used". The identification with a Pyth copper feed and with the perp's `Commodities.Index.COPPER/USD` index rests on `research/notes/commodity-universe-2026-12-19.md` (cited, "Pyth Copper feed"; same-index-name argument in OVERREACT-831). I did not verify the ladder feed id against Pyth. Two timing facts: 5 PM EST = 22:00:00Z in December (so the 12-24 weekly at 1:45 PM EST = 18:45Z); and the settle reads the candle that closes AT the instant, so the right perp quote is the one at or just before it.

## Bracket strictness
The ledger carries the copper rungs as `strike.type "greater"`, titles "above", and every rules text says "above K". The bracket code is strict: a settled-NO rung at K means round(S,2) <= K (a rounded settle exactly equal to K is NO), a settled-YES means round(S,2) >= K + 0.01. The self-test confirms the code reproduces the rule for every simulated S, and that an "at least K" rung (not present in copper) would move both edges by 1 c. What I cannot test from the data: whether a rung with R exactly equal to K resolves NO (no tie was observed; D21's R is 5.49 or 5.50 and the 5.50 NO rung cannot tell them apart). The strictness rests on the rules text, which says "above". Half-cent rounding ties have probability zero for a continuous index.

## What would change the conclusion
1. **More closes with a tape ref.** One event's position inside a 2 c bracket has sd about 0.6 c, so telling 0 from -0.5 c at about 2 standard errors takes n >= 6 independent closes with a tape ref. D22 (closes 12-22 22:00Z) is the next; its NO boundary rungs have to be added to `p7_copper_settle_inputs.json` from `get_market` after 22:00Z, and the script run unchanged. The 12-24 weekly has a 3 c step and is a weaker bracket. Five or six more daily closes (to about 12-31) would settle it roughly one way or the other if the effect is 0.5 c.
2. **The exact Pyth 1-minute close** at 22:00Z for a few days (Pyth Benchmarks history for the copper feed) would replace the 2 c bracket by a point. Not attempted: the feed id is unverified and it is outside the ledger-plus-connector inputs I was given.
3. **A ref series with an open flag / index-type 22:00 value for pre-12-19 closes** (not in `data/`) would turn D16 and D17 into index-type observations (n_eff 3 instead of 1).
4. A settled ladder in which a bracket straddles by less than 2 c cannot occur on the 2 c grid, so no single event can ever settle it; only repetition can.

## Recommended basis term for a basis-aware ladder fair (LADDERFAIR-714 next step 1)
- **Settlement basis term: none (0.0 c)**: centre the digital at the perp ref. The data cannot support a non-zero term (undetermined, leaning zero), and a booked -0.5 c "basis" is what P3-01 and P8-03 warn against.
- **Rounding term: yes, it is a rule, not a basis**: price "above K" as `S >= K + 0.005`, i.e. threshold `K + 0.005` for "above" rungs (symmetric `K - 0.005` for a hypothetical "at least"). Do NOT also subtract 0.5 c from the ref. Doing both double counts the half cent and prices the whole ladder 1.0 c too low. (OVERREACT-831 reaches the same threshold.)
- **Uncertainty allowance, not a bias**: the basis is unknown to about +-0.6 c (one standard error of one close; the interval width is 2 c). In the last hour this is a visible share of the sd to close (about 1.1 c at 30 min at vol 0.26, from `sd = vol sqrt(h/8760) * 5.45`, my arithmetic), so a min-edge or sd inflation of about 0.5 c added in quadrature is reasonable as risk allowance, flagged as judgement and not measured. Re-measure after the D22 and later closes before dropping or tightening it.
- Kill/verify: after n >= 6 independent tape-ref closes, replace the allowance by the measured mean and its standard error; if the intersection of intervals excludes 0, add the term then.

## Could not verify
- The Pyth settle value itself (no Pyth series in `data/`; connector gives `result` only). Hence intervals, not a point.
- That the ladder's Pyth feed is the same index as the perp's `ref`: rules text names none.
- That the candle close is a fair proxy for the index at D16 and D17 (no ref data before 12-19 23:36Z); the 0.21 c noise scale is 7 points from one day.
- The -0.50 / -0.55 / -0.52 c ladder offsets are cited, not re-fitted here.
- Tie strictness (R exactly equal to K) from data: no tie observed.
- D22 and later: not settled at the time of writing (last frame 12-22 17:46Z).
