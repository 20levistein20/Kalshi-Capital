# P4 state-level AAA series: catalogue and state-minus-national relative value (2026-12-21)

Author: Quant P4 subagent. Paper only, read-only. Connector tools used: `get_event_odds`, `search_markets` (public). Nothing placed, nothing under `data/` touched.
Scripts (reproducible from the repo, snaps only): `research/notes/code/p4_state_rv_snaps.py`, `research/notes/code/p4_state_rv_eia_spread.py`.

## Verdict: NO EDGE. No idea file and no strategy written.

1. The state ladders that share a settlement date with a national ladder (TX and NJ at Dec 31) are re-anchored to AAA's own state print: the ladder-implied state-minus-national spread matched AAA's published spread to 0.4c (TX) and 1.0c (NJ) on the one live frame I could price.
2. Liquidity is 0.4% of the national book (TX Dec 31 vol24 50 vs national 11,313; spreads 6-61c vs 1c), so every mispricing the model shows is smaller than half-spread plus fee, or sits in 1-3 contracts.
3. The state-minus-national spread has no identity behind it and moves 5.9c/week (s.d., EIA TX vs US, 40 weeks), more than any dislocation found.
4. The recorder keeps one TX rung per frame, so the "stable over recorded frames" test cannot be run for TX at all, and the 15c NJ "crossing" in the snaps is an interpolation artifact (below).

## 1. Which state series exist (connector 2026-12-21T02:30:34-02:30:55Z; snaps 53 frames 2026-12-19 23:36Z to 2026-12-21 02:20Z)

Fee on all of them: `fee = ['k', 1.0, 0]`, i.e. taker `ceil(0.07*C*P*(1-P))` and **maker fee-free** (engine/fees.py: maker charged only where `fee[2]=1`, which is KXAAAGASM only). Settlement source AAA state page (`gasprices.aaa.com/?state=XX`) for terminals and daily-change; the MAX/MIN state events list `gasprices.aaa.com/` as source.

| Series (event) | Rule text (connector `rules_primary`, shortened) | Strikes | Close / expiry | Liquidity (02:30Z) |
|---|---|---|---|---|
| KXAAAGASMTX-26DEC31 (TX, "Texas gas prices this month") | avg regular for Texas strictly greater than $X on Dec 31, 2026 according to AAA | 18 rungs 2.50-3.35, step 0.05 | close 12-31T04:59Z, exp 12-31T15:00Z (same as national KXAAAGASM) | vol24 50 (one rung), OI 4,012, 8 two-sided rungs, spreads 6,7,9,9,10,10,16,61c |
| KXAAAGASEOYNJ-26DEC31 (NJ year-end) | avg regular for New Jersey strictly greater than $X on Dec 31, 2026 | 19 rungs 3.20-3.60 and 3.70-5.00, step 0.10 | close 12-31T04:59Z, exp 12-31T15:00Z | vol24 1.1, OI 17,166, 5 two-sided rungs, spreads 6-10c; far rungs are 10c asks with no bid |
| KXAAAGASMAXTX / MINTX-26DEC31 | state avg strictly greater / lower than $X "by Dec 31, 2026 according to AAA" | MAX 10 rungs 4.20-6.00 step 0.20; MIN 6 rungs 1.80-2.30 | close 12-31T14:55Z, exp 2027-01-01T15:15Z | MAX: 0 two-sided, asks 2c, OI 32,253, vol24 0. MIN: 1 two-sided (bid .01/ask .03), vol24 43.7, OI 98,933 |
| KXAAAGASMAXCA/MINCA/MAXNY/MINNY/MAXFL/MINFL (seen in snaps / search; rules not opened) | same family | e.g. MAXCA 6.60-7.80, MINNY 2.50-2.80 | close 12-31T14:55Z (snaps) | ask-only quotes 1-4c, vol24 9-516 in the last frame |
| KXAAAGASCD<ST>-26DEC21 (45 states recorded: all except DC VT WA WV WI WY) | "change in avg regular price for the state from previous day to Dec 21 is >=0.5 and <1.5 cents" etc. | 5 exclusive, exhaustive buckets: LD <=-1.5, SD (-1.5,-0.5], MC (-0.5,0.5), SI [0.5,1.5), LI >=1.5 cents | feed `close` shows 12-28T15:00Z (placeholder; LESSONS: never use), exp 12-21T15:00Z, strike_date 12-21T04:59Z | last frame: 221 markets, vol24 sum 7,721, OI sum 6,502, 121 two-sided, median spread 17c (p25 4, p75 20); best state UT vol24 782; largest market OI 379 |

Recorder coverage: `series_prefixes_by_pod` P4 = KXAAAGASM, KXAAAGASMAX, KXAAAGASMIN, KXAAAGASEOY, KXAAAGASCD, so these are recorded, **but only when vol24 > 0** (LESSONS), and `universe.series_by_pod.P4` lists none of them (the charter lists "state series"; the config does not). I did not check whether `series_by_pod` membership changes what a bot sees in `ctx.markets` (engine/fetch.py line 40 uses it for event flags; not read further).

Series that share a settlement date and source family with a national series:
- TX terminal and NJ year-end vs KXAAAGASM-26DEC31 (same close and expiry): a comparable ladder pair.
- CD<ST>-26DEC21 vs KXAAAGASD/W-26DEC21: same date, but a state **change** bucket vs a national **level** ladder; not the same quantity.
- State MAX/MIN vs national MAX/MIN: same expiry, different strike grids and different states' extremes; no identity.

## 2. Relative-value test

**Locks / identities inside the state books (all 53 frames).** CD buckets are exclusive and exhaustive, so five YES asks summing below 1 is a lock. Over 850 five-bucket event-frames (849 with all five asks): asks summed <1 in 2 frames (NV 0.97 at 22:29Z with 1-lot depth on four buckets; ID 0.99). Net of taker fees (3.96c and 4.76c per 100 lots against 3c and 1c gross) both are negative: -$0.96 and -$3.76 per 100 lots. Bid sums >1 in 6 frames (up to 1.04, OK) cannot be traded without holding. TX/NJ strike monotonicity in the live frame: no bid above a lower rung's ask. No lock.

**Spread stability from the recorded frames: not testable for TX, and the NJ number is an artifact.**
- TX: one rung (2.90) recorded per frame, 53/53 frames, so no 0.5 crossing exists in any frame. That rung's quote ran 0.51/0.63 for the first 17 frames, then 0.33/0.80, 0.48/0.67, 0.39/0.54, and 0.28/0.89 at 02:20Z (spread 12c to 61c) while the national crossing moved 3.3394 -> 3.3323.
- NJ: with both-sided rungs only, 30 of 53 frames have a crossing, 3.4921 in 28 of them (mean NJ-national 14.98c, s.d. 0.62c). It is interpolated across the only two recorded two-sided rungs (3.30 mid .93 and 3.70 mid .04): a 40c gap, not a quote. Requiring adjacent rungs <=10c apart gives 0 frames. Do not read 15c vs the live +8.6c as a stale ladder.
- National M crossing (7-9 two-sided rungs every frame): 3.3316-3.3433, s.d. under 1c over 28 h.

**One live frame (connector 02:30Z), both-sided rungs only, linear interpolation of mids:**

| | 0.5 crossing | AAA published level (12/20) | Implied minus AAA |
|---|---|---|---|
| National KXAAAGASM | 3.3316 (3.30 mid .655, 3.40 mid .165) | 3.3424 | -1.1c |
| TX KXAAAGASMTX | 2.9123 (2.90 mid .585 on a .28/.89 quote, 2.95 mid .24) | 2.9197 | -0.7c |
| NJ KXAAAGASEOYNJ | 3.4172 (3.40 mid .585, 3.50 mid .09) | 3.4183 | -0.1c |

Implied TX - national = -41.9c vs AAA -42.3c; NJ - national = +8.6c vs AAA +7.6c. The ladders agree with AAA's spread to under 1c; the TX crossing rests on a 61c-wide quote.

**Model vs quote (taker, 100 lots, fee `ceil(0.07*C*P*(1-P))`).** Fair for state rung K = P(national > K - s + e), national distribution from the national ladder (probit-interpolated mids), s = AAA spread as of 12/20 (-42.27c TX, +7.59c NJ), e ~ N(0, sigma), sigma in {0, 3, 6}c. Live frame: 3-4 of 18 TX rungs and 3-4 of 19 NJ rungs show positive net taker edge (the set changes with sigma): TX 3.10 sell-YES (bid .05 x100, fair .023-.037, net 0.9-2.4c), TX 3.35 sell-YES (bid .01, fair 0 only because the national tail is extrapolated; the national book floors at 1.5c), NJ 3.60/3.70 sell-YES on 0.05 and 5 contracts, NJ 3.50 buy-YES 2.23 contracts at sigma 6. Everything else is a one-sided 10c ask on a near-zero outcome with no bid to sell into.
Snaps: TX 2.90 vs the national ladder in each of 53 frames (s = -42.27c, which I only knew at the end of the window, so look-ahead-ish): net-positive buy-YES in 19/53 (sigma 0), 17/53 (0.04), 16/53 (0.07) frames; zero sell-YES frames. Edge when positive 0.6-4.2c on an ask depth of **1-2.9 contracts** (best case $0.12, typical $0.05), on a rung whose spread is 12-61c. Not tradable at any fund size.

Hurdle for comparison: half-spread of the quoted TX/NJ rungs 3-30c plus fee up to 1.75c (100 lots, p=.5) vs national rungs 0.5c half-spread.

## 3. External spread history

Opened by me:
- AAA, `gasprices.aaa.com/?state=TX` (WebFetch, header "Price as of 12/20/26", national $3.3424) and `gasprices.aaa.com/?state=NJ` (stored copy retrieved 2026-12-20 10:34Z, same header), regular: TX 2.9197 / 2.9310 / 2.9534 / 3.1587 / 2.4837; NJ 3.4183 / 3.4248 / 3.5168 / 3.8532 / 2.8813 (current / yesterday / week / month / year ago). National comparators 3.3424 / 3.3491 / 3.4228 / 3.6898 / 2.8662 are from CROSSTENOR-403's reading of the AAA page (same date); I could not open `?state=US` (permission request not answered) so those four are not independently re-read.
- AAA state table, `gasprices.aaa.com/todays-state-averages` (stored copy retrieved 2026-12-21 00:35Z): TX 2.9197, NJ 3.4183, CA 5.1504, FL 3.2765, NY 3.6249 (current only).
- EIA weekly retail regular, all formulations: table `eia.gov/dnav/pet/pet_pri_gnd_a_epmr_pte_dpgal_w.htm` (release 12/15/2026; weeks 11/09-12/14) and histories `.../hist/LeafHandler.ashx?n=PET&s=EMM_EPMR_PTE_STX_DPG&f=W` (stored copy 2026-10-15, to 10/12) and `...EMM_EPMR_PTE_NUS_DPG&f=W` (stored copy 2026-10-26, to 10/19). One WebFetch summary returned TX 09/07 as 1.618 and a second as 3.618; I used 3.618 and did not verify it. GasBuddy not opened.

AAA state minus national (cents), from the page numbers above:

| | today | yesterday | week ago | month ago | year ago |
|---|---|---|---|---|---|
| TX - national | -42.27 | -41.81 | -46.94 | -53.11 | -38.25 |
| NJ - national | +7.59 | +7.57 | +9.40 | +16.34 | +1.51 |

One-day change of spread: TX -0.46c, NJ +0.02c (n=1 each day, so this is a single observation, not a distribution). Over a week TX +4.7c, NJ -1.8c; over a month TX +10.8c, NJ -8.8c, because states move with a beta different from 1 (month: TX -23.9c vs national -34.7c; NJ -43.5c).

EIA weekly TX - US (cents), 41 weeks 01/05-10/12 (contiguous), computed in `p4_state_rv_eia_spread.py`: mean -48.1, s.d. 7.9, range -62.4 to -31.7; week-to-week change s.d. 5.86 (mean abs 4.74, max 14.4); two-week change s.d. 6.45; AR(1) coefficient of the level 0.74; autocorrelation of weekly changes -0.39; TX weekly change beta on US 0.96, corr 0.90, residual s.d. 5.8c; walk-forward 1-week RMSE 6.4c using last value vs 9.0c using the expanding mean (n=30). Six later weeks (11/09-12/14, not contiguous with the above): -58.7, -58.9, -60.9, -49.8, -51.6, -50.7 (an 11.1c jump on 11/30). The EIA spread (-50.7 on 12/14) differs from AAA's (-42 on 12/20): different surveys, so levels are not interchangeable.
Persistence: the spread is sticky day to day on the single AAA observation (0.0-0.5c), but over the 10 days to Dec 31 its uncertainty is about 6-7c (EIA, TX), which is larger than any ladder dislocation found.

## 4. Mechanism and why there is no edge

- Who sets the state ladders: the same few resting quoters re-anchor to the AAA state page (implied spread within 1c of AAA's); nobody is anchored to the national number.
- The only structural slack is wide spreads and 10c resting asks on dead rungs, which are sell-side offers with no bid to sell into; capturing the 1c bids is a longshot sale on a tail whose probability I cannot estimate better than the national book's 1.5c floor.
- A relative-value bot on this basis needs a tradable rung with depth and a spread under about 2c; the nearest is TX 3.05/3.10 (5c, 50-100 lots) and NJ 3.40 (7c, 150 lots).
- Untested maker idea (not claimed): fee-free post-only YES bids at 0.93-0.95 on TX rungs 2.50-2.75 (fair ~0.99 by the national ladder, resting bids at .90, no asks). The recorder holds none of those rungs and shows no prints there (vol24 0), so neither a fill rate nor adverse selection can be measured; it would also trip the 5-day idle rule.

## What I could not verify
- Any time series of a state ladder crossing (recorder drops vol24=0 rungs); only the single 02:30Z frame.
- A daily distribution of AAA state-minus-national changes (one day of AAA history; EIA is weekly and a different survey).
- AAA `?state=US` and `state-gas-price-averages` pages (permission not granted); national yesterday/week/month/year figures are second-hand from CROSSTENOR-403.
- Whether state MAX/MIN rules include the Dec 31 posting; the CD placeholder `close` and its handling by the engine; whether `series_by_pod` omission of state series matters.
- Resolution of any state market (nothing has settled); whether the TX/NJ quoters' 02:30Z consistency persists on other days.
