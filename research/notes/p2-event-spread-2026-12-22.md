# P2 event-conditioned spread study: reopen gaps, one-leg glitches, time-of-day structure (2026-12-22)

Desk P2 quant research. Read-only on the repo: nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` or another desk was touched; no orders; no Kalshi account tool and no Kalshi tool of any kind was called; the shell had no network; nothing was committed. Every number below is printed by `research/notes/p2_event_spread.py`; raw output is `research/notes/p2_event_spread.out.txt` (run `python3 -W ignore research/notes/p2_event_spread.py`; it is deterministic, the output was re-run and compared byte for byte). Rules, thresholds and variants were written in the script's docstring before any outcome was computed; the post-hoc additions are listed in its CHANGE LOG and flagged where they print (section 6).

## 0. Verdicts

| Test | Verdict | Why, in one line |
|---|---|---|
| **(a) Reopen gap, Brent-WTI, tradeable at the first hourly close** | **NO EDGE** | 18 independent reopens (15 daily-break nights + 3 weekends, 19 with the glitch night). Fading the gap after the first hour: gross -2 to +14 bps, net **-44 to -60 bps** at every horizon 1/2/4/8 h and every variant; the largest signal ex-glitch is 45 bps, below the 58 bps cost, so no trade could clear it. The gap does revert (beta -0.69, se 0.26, at 4 h) but on a signal about 5x too small. |
| (a') Sub-hour reopen **prints** (up to 177 bps off, back inside the hour) | **UNPROVEN, probably untradeable** | The candle open on 2 of 15 nights is 1.35-1.48 $/bbl off and reverts inside the hour (beta -0.96), but on the one night with a tape (12-21) the book was already normal at the first tick, 86 s after the 23:00 reopen; the extreme print lasted less than the 2-min tape interval. Not measurable with this data. |
| (a'') Weekend, Thursday halt, product cracks and diesel-RBOB gaps | **UNPROVEN** | n = 3 weekends (Brent-WTI), 4 Thursday halts, 2 weekends and 6 break nights for the cracks, 2 weekends for diesel-RBOB. All net negative except single Thursday-halt crack cases (n = 1 each), which are not evidence. |
| **(b) One-leg glitch fade** | **UNPROVEN (0 tradeable episodes)** | The pre-declared rule (K = 4, 6, 8) never fires in any of the four spreads after its 72-step warm-up. The one genuine one-leg glitch (Brent, 2026-11-24 22:00Z label, -1,023 bps close to close) is not capturable by a taker: the next candle is after the 22:00-23:00Z break, the market was closed at the spike close. Any mean-reverting fade at a lower threshold (post-hoc list, n = 13) lost net: -48 bps mean, 2 of 13 positive. |
| (b') Reopen-candle wicks in Brent | **A real regularity, no tradeable measurement** | 3 of 25 Brent reopen candles carry a >= 4-sigma wick against 1 of 447 other candles (Fisher p = 0.0005); WTI 1 of 25 vs 0 of 449 (p = 0.053). Size 386-594 bps. Whether any of it could be hit with a taker order cannot be seen at hourly resolution. |
| **(c) Time-of-day / day-of-week structure, time-conditioned band** | **NO EDGE as a trade; no robust concentration** | Variance concentration is real only through two Tuesday steps (12-01, 12-08): max-hour permutation p = 0.022 on mean abs step, but p = 0.29 on the chi-like statistic and p = 0.41 on the robust median version. EIA Wednesday 16:00 is quieter than normal (n = 4). Fading an hour-scaled overshoot: n = 6 / 5 / 2 episodes at K = 2.5 / 3 / 4, net -34 / -32 / -15 bps. Hourly steps have lag-1 autocorrelation -0.25 (n = 420), which means a one-bar fade breaks even only on a step of $2.02/bbl; the largest step in 30 days is $0.77. |

**No test shows a positive net result with 8 or more independent episodes, so `research/ideas/SPREADMR-206.md` was not written.** Nothing here supports a P2 bot. Most results are "unproven" because the sample is about 25 trading nights; where the verdict is NO EDGE it is because the signal is smaller than the cost, not because of a significance test.

## 1. Data and what the candles actually look like

- `data/cache/perp_candles.json`: hourly rows `[ts, o, h, l, c, v]`, `ts` = END of the period (label T covers T-1h to T). Brent 472 candles and WTI 474 from Mon 11-23 00:00Z to Tue 12-22 00:00Z; RBOB and diesel 173 each from Thu 12-10 16:00Z (joint with WTI: 167). Underlying = close / cs: Brent and WTI x100, RBOB and diesel x42 (cs 1, $/gal).
- **Closure structure, as measured** (25 joint Brent-WTI gaps): 16 daily crude breaks (Mon-Thu, last label 22:00, next label 00:00; no candle is ever labelled 23:00 for the crude legs), 3 clean weekends (Fri 22:00 to Mon 00:00: reopens 12-07, 12-14, 12-21), 2 Thanksgiving early closes (11-26 20:00, 11-27 20:00), and **4 Thursday gaps (last label 08:00, next label 11:00) on 4 of 4 Thursdays in both crude legs, and in both product legs on the one Thursday they cover (12-17)**. That is a weekly halt of about 08:00-10:00Z that I found in no file (`docs/PERPS_SPEC.md` mentions only the weekend and "a daily break"); its cause is unverified. WTI printed a thin 08:00-09:00 candle on 12-10 and 12-17 where Brent did not (12-17: O = H = L = C, volume 1,331).
- **Products trade through the crude break**: RBOB and diesel have 6 candles labelled 23:00 (the 22-23Z hour); the crude legs have none. So crack "gaps" mix a real product move with a frozen crude leg.
- **Reopen timing of the two crude legs.** 30-min bars (only 102 of them, Sat 12-19 23:30Z to Tue 12-22 02:00Z, so two reopens): on the weekend Brent, WTI, RBOB and diesel are all first flagged open in the same 30-min slot (labelled Sun 22:30Z; a bar's value is the last tick in its slot, so I cannot place the reopen inside 22:30-23:00); after the Mon night break Brent and WTI are both first open in slot 23:00Z. On the 2-min tape (12-21 night) both crude books go from wide to tight at the same tick, 23:01:26Z. **No stagger seen, at 2-min and 30-min resolution, on two nights.**
- **Quoted spreads** (open 30-min bars, bps of mid): Brent median 5.6 (p90 6.8), WTI 2.5 (3.7), RBOB 6.1 (9.7), diesel 7.8 (17.6). A Brent-WTI position crosses 8.1 bps of spread per round trip against the 10 bps assumed, so the cost below is slightly conservative for Brent-WTI and about right for the products (diesel-RBOB 13.9 bps combined).
- **Cost**: taker only, 12 bps per fill. Two legs x (2 fills x 12 bps + one full quoted spread S): **S = 5 bps gives 58 bps of one leg's notional (= $0.518/bbl at the mean Brent price of 89.3)**; S = 15 bps gives 78 bps ($0.696). Positions are dollar-neutral; P&L is the return difference of the two legs in bps of one leg's notional. Funding is ignored (holds <= 8 h).

## 2. (a) Reopen gaps

Definitions (pre-declared): pre = close of the last candle before the closure (C0); first post candle open O1 (the reopen print) and close C1; gap = C0 to O1; **signal G = C0 to C1 (known at C1, hence tradeable)**; rule FADE: if |G| >= theta enter at C1 against G, exit at the candle close H hours later, H in {1, 2, 4, 8} (a reporting grid). Variants theta in {0, 25, 50} bps. Each night or weekend is one independent episode; the 8-hour windows do not overlap.

### 2.1 Brent-WTI, event list (daily crude break and weekend; bps of return difference)

15 daily nights excluding the glitch night (the 16th, Tue 11-24, is the glitch night; the Mon 12-21 night has no forward candles yet):

| pre-break close | level gap $/bbl (O1-C0) | gap bps | first hour bps (O1 to C1) | G bps | f1 | f2 | f4 | f8 |
|---|---|---|---|---|---|---|---|---|
| Mon 11-23 | -0.35 | -42.7 | -2.5 | -45.2 | +3.4 | +3.7 | +5.3 | +54.6 |
| Wed 11-25 | 0.00 | 0.0 | -29.1 | -29.1 | +4.2 | +42.3 | +74.2 | +72.7 |
| Mon 11-30 | -0.12 | -13.6 | +24.7 | +11.1 | -5.9 | -4.4 | +2.1 | +34.7 |
| Tue 12-01 | +0.01 | +1.2 | +23.0 | +24.1 | +14.5 | -5.5 | -18.4 | -36.2 |
| Wed 12-02 | -0.04 | -4.6 | +7.0 | +2.4 | -2.3 | -16.4 | -19.9 | -40.0 |
| Thu 12-03 | -0.04 | -4.9 | +7.4 | +2.6 | -9.3 | -6.1 | +1.6 | -3.6 |
| Mon 12-07 | **-1.35** | **-167.3** | **+192.0** | +27.6 | +5.4 | +5.0 | -32.4 | +15.0 |
| Tue 12-08 | +0.14 | +15.4 | -3.4 | +12.0 | +18.8 | +12.8 | +1.3 | -18.2 |
| Wed 12-09 | -0.10 | -11.0 | +19.1 | +8.1 | -2.7 | +8.2 | +4.8 | -22.9 |
| Thu 12-10 | +0.03 | +3.4 | +40.5 | +43.9 | -9.0 | -32.0 | -13.4 | -21.9 |
| Mon 12-14 | -0.08 | -9.4 | +0.4 | -9.0 | +6.6 | -2.3 | -15.0 | -33.7 |
| Tue 12-15 | -0.64 | -88.2 | +87.3 | +0.8 | +8.6 | -9.4 | -1.0 | -1.8 |
| Wed 12-16 | +0.14 | +17.5 | -31.3 | -13.7 | +2.9 | +20.7 | +37.3 | +2.9 |
| Thu 12-17 | -0.44 | -49.6 | +38.4 | -11.3 | -4.4 | -1.4 | +5.2 | +3.6 |
| Mon 12-21 | **-1.48** | **-177.4** | **+151.7** | -24.4 | n/a | n/a | n/a | n/a |

(The Tue 11-24 glitch night: gap +581.8, first hour +471.1, G +1,079.9; the pre-break close is the bad Brent print.)

Reading: **the reopen print can be far off (two nights 1.35 and 1.48 $/bbl, 167 and 177 bps, i.e. three times the cost), and it reverts inside the first hour (first-hour move on gap, beta -0.96, se 0.08, corr -0.93, n = 15)**. By the first hourly close the leftover signal G has median |G| 12 bps and maximum 45 bps ex-glitch, never above the 58 bps cost.

### 2.2 Brent-WTI fade results (gross = mid-to-mid at hourly closes, net = gross - 58 bps)

n is the number of independent episodes with a forward candle. 95% CI is a bootstrap of the episode mean.

| set | theta | H = 1 h | H = 2 h | H = 4 h | H = 8 h |
|---|---|---|---|---|---|
| pooled daily + weekend, **all events (pre-declared)**, n = 18 | 0 | -1.6 / **-59.6** | +3.8 / **-54.2** | +4.7 / **-53.3** [-66.7, -40.1] | +5.1 / **-52.9** |
| same, theta 25 (n = 5) | 25 | -0.4 / -58.4 | +13.4 / -44.6 | +10.5 / -47.5 | +15.9 / -42.1 |
| same, theta 50 (n = 1) | 50 | -13.1 / -71.1 | -6.0 / -64.0 | -73.0 / -131.0 | -54.7 / -112.7 |
| pooled, **ex-glitch**, n = 17 | 0 | -0.9 / -58.9 | +4.4 / -53.6 | +9.3 / **-48.7** [-58.1, -37.2] | +8.6 / -49.4 |
| daily only, ex-glitch, n = 14 | 0 | -0.4 / -58.4 | +7.9 / -50.1 | +13.0 / **-45.0** [-55.7, -32.8] | +13.9 / -44.1 |
| daily only, ex-glitch, theta 25 (n = 4) | 25 | +2.8 / -55.2 | +18.3 / -39.7 | +31.3 / **-26.7** [-48.6, +1.0] | +33.5 / -24.5 [-55.6, +5.6] |
| daily ex-glitch, theta 50 | 50 | no events | | | |
| weekend only, n = 3 | 0 | -3.2 / -61.2 | -12.2 / -70.2 | -8.2 / -66.2 | -16.2 / -74.2 |
| Thursday halt, n = 4 | 0 | -0.3 / -58.3 | -7.5 / -65.5 | -10.1 / -68.1 | -19.2 / -77.2 |

Cells are gross / net in bps. At S = 15 (cost 78 bps) the pre-declared daily H = 4 h net is -70.7 (n = 15 with a forward window); weekend -86.2; Thursday halt -88.1.

**Does a reopen gap revert, continue or do nothing?** Regression of the forward move on G (through the origin; -1 = full reversion, +1 = continuation):

| set | h = 1 | h = 2 | h = 4 | h = 8 |
|---|---|---|---|---|
| all daily events (includes the glitch night, one point of G = 1,080) | +0.01 (0.01) | +0.00 (0.02) | +0.06 (0.02) | +0.05 (0.03) |
| daily ex-glitch, n = 14 | -0.02 (0.10) | **-0.43 (0.17)** | **-0.69 (0.26)** | **-0.86 (0.33)** |
| weekend, n = 3 | +0.60 (0.36) | +1.49 (0.43) | +1.18 (0.39) | +2.16 (0.27) |
| Thursday halt, n = 4 | -0.26 (0.29) | +0.29 (0.34) | -0.03 (0.45) | -0.14 (1.10) |

(beta, standard error). One glitch point flips the all-events regression from "reverts" to "continues": with it the answer is "nothing", without it a 4-8 h partial reversion shows up for small G. Weekend n = 3 is noise. The reversion is real-looking but small: 0.69 x a typical 18 bps gap is about 12 bps against a 58 bps cost; it would need a 85 bps gap and none was seen ex-glitch.

### 2.3 Is the reopen print tradeable? The one night with a tape (2026-12-21, `A1` in the output)

- WTI: prior close 81.61; reopen candle O 82.72, H 82.74, **L 80.43**, C 81.80, volume 3.88M. Tape ticks (bid/ask): 22:59:26 81.60/83.00 (a stale wide book), **23:01:26 81.60/81.66**, 23:03:26 81.52/81.57 ... The candle's open and extremes (+1.4% and -1.4% against the prior close) appear in no tape quote.
- Brent: prior close 89.35; candle O 88.98, **H 90.30**, L 88.97, C 89.34. The candle high equals the stale resting ask in the closed book (90.30 at 22:59:26), then the tape is tight at 23:01:26 (89.25/89.29).
- So on this night the dislocated print happened in the first 86 seconds and left no tradeable quote on a 2-min tape. My reading, not verified, is that opening orders matched against the stale placeholder book. A bot on the engine's 2-min or 30-min clock cannot take it, and a taker that could would be hitting a book that is wide by construction. I treat the "ceiling" rows in the output (entering at O1: gross -9 to -18 bps with sd 130-139 bps) as non-tradeable diagnostics.

### 2.4 Product legs (candles only from 12-10, so n is tiny)

Diesel-RBOB: 2 weekends, 1 Thursday halt: net -65 to -78 bps at theta 0 (weekends), single Thursday case -52 to -133. Diesel crack (diesel - WTI): 6 daily nights (5 with forwards) net -56 to -76 bps; 2 weekends -38 to -57. RBOB crack: 6 nights net -32 to -53, 2 weekends -51 to -75. The only positive nets are the **single** Thursday-halt cases (diesel crack +10 and +72 at 4 and 8 h; RBOB crack +16, +85, +66 at 2, 4, 8 h), each n = 1 and not independent evidence. Crude reopen gap against the product move in the break hour (n = 6, descriptive): correlations +0.28 to +0.68 for three of four pairs and -0.57 for WTI vs diesel; nothing usable, and the crude leg cannot be traded before it reopens anyway.

## 3. (b) Glitch spikes and the one-leg fade

**Detector** (pre-declared): hourly close-to-close return on candles exactly 1 h apart; sigma = 1.4826 x MAD of the leg's returns (Brent 34.8 bps, WTI 37.9, RBOB 36.4, diesel 44.5); spike if |r| >= K sigma and the next 1-2 bars net-reverse at least half.

| leg | K = 4 (bars; reversed next bar / within 2 / only across a closure / not reversed) | K = 6 | K = 8 |
|---|---|---|---|
| Brent | 4 (2 / 1 / 1 / 0) | 1 | 1 |
| WTI | 5 (0 / 3 / 0 / 2) | 0 | 0 |
| RBOB | 1 (1 / 0 / 0 / 0) | 0 | 0 |
| diesel | 1 (0 / 0 / 0 / 1) | 0 | 0 |

- **One-leg spikes in 30 days: exactly one**, Brent Tue 11-24 22:00Z label, -1,023 bps close to close (candle O 89.25, H 89.38, L 80.09, C 80.09, volume 417k vs 98k an hour earlier; WTI +26 bps on the hour). Net next move +1,073 bps, **but only across the closure**: the next candle is Wed 11-25 00:00Z and its own open is still wrong (O 84.75, L 80.00, C 88.68). The spike bar closes at the break, so no order could have been entered at its close.
- The other K = 4 hits are **market-wide moves, not glitches**: Mon 11-23 16:00Z (Brent -154, WTI -201), Tue 11-24 16:00Z (-197, -221), Fri 12-11 15:00Z (Brent -178, WTI -220, RBOB -168, diesel -208). All four legs moved, the spreads barely did, and the common-mode reversals do not belong to a spread rule.
- **Intra-candle wicks**: at K = 4 Brent has 4 wick candles, WTI 1, RBOB 0, diesel 0. Of these, **3 of 4 Brent and the one WTI wick are reopen candles** (label 00:00): Brent Wed 11-25 (594 bps, O to C +464, vol 207k), Fri 11-27 (386, -53, 46k; post-Thanksgiving reopen), Mon 12-07 (477, -10, 387k; weekend reopen); WTI Tue 12-22 (170, -111, 3.9M; the 12-21 night above). Brent: 3 of 25 reopen candles vs 1 of 447 other candles, Fisher one-sided p = 0.0005; WTI 1 of 25 vs 0 of 449, p = 0.053; RBOB and diesel have only 3 reopen candles each (0 wicks). With four legs tested, Bonferroni leaves Brent at p = 0.002. Median volume of reopen candles is 4.0x (Brent) and 2.7x (WTI) a normal candle. Caveat: a wick is the extreme print in an hour; the candle cannot say whether it lasted a second or 30 minutes, nor whether a taker could hit it (section 2.3 suggests seconds).

**Rule** (pre-declared): at close t, d_t = Brent return - WTI return (or the pair's legs); sigma_d = 1.4826 x MAD of the previous <= 168 steps (>= 72 needed); trigger if |d_t| >= K sigma_d and one leg moved while the other moved <= 35% as much; fade for one bar, charge 58 bps; K in {4, 6, 8}; untradeable if no candle exists at t + 1 h.

| pair | eligible steps | triggers at K = 4 / 6 / 8 | max abs d / sigma_d (no one-leg filter) |
|---|---|---|---|
| Brent-WTI | 374 | **0 / 0 / 0** | 3.5 (Tue 12-01 09:00: Brent -74, WTI +11 bps) |
| diesel-RBOB | 97 | 0 / 0 / 0 | 3.2 |
| diesel crack | 85 | 0 / 0 / 0 | 2.9 |
| RBOB crack | 85 | 0 / 0 / 0 | 5.0 (Mon 12-21 14:00, not one-leg) |

The 11-24 glitch falls inside the 72-step warm-up (fewer than 72 prior steps exist), and would have been untradeable anyway. Independent tradeable episodes: **0**. The sigma_d for Brent-WTI is about 12 bps, so K = 4 means a 50 bps relative jump: nothing in the sample gets there as a one-leg event. This is not a "no edge" finding, it is "the rule never fires, so it earns nothing and cannot be evaluated". (Diagnostic, added after seeing the zero.)

**Post-hoc diagnostic, not a test** (threshold 0.40 $/bbl chosen after looking): 15 non-glitch hourly Brent-WTI steps are at least $0.40 and cluster on only 8 UTC dates. Fading each for one bar (13 have a next candle): gross +10.3 bps, **net -47.7 bps** (t -4.6, 95% CI [-66.1, -27.1]), positive net in 2 of 13. Both positives are the Tuesday 08:00-label up-steps of 12-01 (+0.59, then -0.77: gross +85, net +27) and 12-08 (+0.56, then -0.60: gross +69, net +11). Without them: n = 9, gross -0.4, net -58.4, 0 positive. In those two cases the 08:00 move is **not** a single-leg print (12-01: WTI -53 bps, Brent +16; 12-08: Brent +133, WTI +77) so they are not glitches in the sense of test (b). Two episodes found by looking: a lead to watch, not evidence.

## 4. (c) Hour-of-day and day-of-week structure (Brent-WTI hourly steps)

445 usable hourly steps (the glitch step dropped): sd $0.172, MAD-sigma $0.133. Labels are end-of-hour; 23:00 does not exist, the 09:00 and 10:00 labels exist on only 17 of 21 days (the Thursday halt).

| label hour (UTC) | n | mean step $ | t | sd $ | mean abs step $ | share of sum of squares (uniform 4.5%) |
|---|---|---|---|---|---|---|
| 01 | 21 | +0.041 | +1.86 | 0.101 | 0.080 | 1.8% |
| 04 | 21 | +0.081 | **+2.81** | 0.132 | 0.113 | 3.7% |
| 06 | 21 | +0.029 | +0.70 | 0.191 | 0.151 | 5.6% |
| 08 | 21 | +0.018 | +0.38 | 0.218 | 0.142 | 7.3% |
| **09** | 17 | -0.066 | -0.92 | **0.295** | **0.211** | **11.1%** |
| 12 | 21 | +0.036 | +0.86 | 0.189 | 0.146 | 5.6% |
| 15 | 21 | +0.004 | +0.10 | 0.182 | 0.148 | 5.1% |
| **16** | 21 | -0.015 | -0.31 | 0.216 | 0.158 | 7.1% |
| 19 | 21 | +0.054 | +1.69 | 0.146 | 0.119 | 3.7% |
| 22 | 18 | +0.014 | +0.43 | 0.142 | 0.097 | 2.6% |

(Full 22-row table in the output.) Top 3 hours by sum of squares: 09, 08, 16 hold 25.5% of the variance against 13.6% under uniformity.

- **Concentration is not robust.** Within-date permutation (5,000 shuffles, seed 20261222): max-hour ratio of mean abs step 1.65, **p = 0.022**; chi-like statistic 19.9, p = 0.29. After seeing that the 09:00 label drives the first one I added a robust version (max over hours of median abs step / overall median): 1.78, **p = 0.41**. Without the four steps at least 0.5 $/bbl at labels 08:00 and 09:00 (Tuesdays 12-01 and 12-08) the 09:00 mean abs step falls from 0.211 to 0.147 against 0.127 overall. So the concentration is two Tuesdays, not a recurring hour.
- **Drift by hour:** only 04:00 has |t| > 2 (+2.81); with 22 hours about 1.1 would by chance, and a Bonferroni threshold is about 3.0. Nothing.
- **EIA Wednesday (15:30Z falls in the 16:00 label), n = 4 (11-25, 12-02, 12-09, 12-16):** the 16:00 step was -0.010, -0.010, +0.040, -0.090 $/bbl; rank among that day's steps 22, 20, 15, 9 (mean 16.5 against a uniform 11.5, i.e. quieter than other hours); mean abs 0.037 vs 0.117 typical. On other weekdays the 16:00 label is busy (mean abs 0.186, n = 17), so the US-session hour is volatile but the EIA print is not the cause in this spread. n = 4: unproven.
- **Day of week** (change between consecutive 22:00 closes, glitch close dropped, n = 3-4 per weekday): Mon -0.223 (spans the weekend), Tue -0.083, Wed -0.012, Thu +0.243, Fri -0.170 $/bbl. n < 5: no test. Hourly sd by weekday: Mon 0.171, Tue 0.218, Wed 0.162, Thu 0.160, Fri 0.141 (MAD-sigma 0.148, 0.119, 0.163, 0.141, 0.111; the Tuesday excess is the two reversal pairs).
- **Scaling:** the sd of 22:00-to-22:00 changes is $0.321 (n = 16 days) against sqrt(21) x 0.172 = $0.789 from the hourly sd, a variance ratio of about 0.17. Together with the hourly lag-1 autocorrelation (**-0.253, n = 420 adjacent pairs, 2/sqrt(n) = 0.098; -0.224 without the Tuesday pairs**) the spread bounces around within the day. That is real structure, but it is small in level: a daily move of 0.32 $/bbl is 36 bps, below the 58 bps cost.
- **Rule C** (hour-scaled walk-forward band; sigma_h from prior same-hour steps, >= 10 needed, so the first trade is 12-07): fade a step of at least K sigma_h for one bar. K = 2.5: 6 episodes, gross +23.8, net **-34.2** (95% CI [-53.3, -10.6]), 1 of 6 positive; K = 3: 5 episodes, net **-31.9**; K = 4: 2 episodes, net -15.2 [-41.3, +10.9]. The only positive net is 12-08 08:00 (+10.9). The slope of the next step on this step is -0.257, so a one-bar fade needs a step of 58 bps / 0.257 = **$2.02/bbl** to break even; the largest step in 30 days is $0.77. Six of 445 steps exceed the bare cost of $0.52/bbl.

**Is a time-conditioned band natural?** Not on this evidence: hourly volatility differs by hour (MAD-sigma 0.089 at 01:00 and 08:00 against 0.21-0.22 at 06:00, 09:00-11:00 and 17:00) but the only outlier hour is driven by two days, and a band that is just wider in busy hours still needs a mean to measure against, which is what failed.

## 5. What this does for the desk

- Nothing here is a candidate bot, and nothing contradicts the desk's earlier finding that the Brent-WTI spread has no net edge for a taker after about 58 bps. The new pieces of information are: (1) reopen candle opens are not tradeable levels and **would have corrupted any model that read candle opens or the first bar after a closure**, so models should discard the reopen hour (consistent with the engine's open-book filter); (2) a possible weekly Thursday 08:00-10:00Z halt in all four perps that nothing I read in the docs mentions (unverified); (3) reopen-candle wicks in Brent are statistically unusual (p = 0.0005, n = 3) and sized 3-10x the cost, but the data cannot show a fill.
- If someone wants to settle (3): it needs sub-minute book data at 22:58-23:05Z and Sun 22:55-23:05Z (neither the 2-min tape nor the 30-min bars resolve it), which is an engine/ops request, not something research can pull. The zero-risk slice saving already proposed in CRACK-204 would add one night per weekday of the 2-min view but still cannot see the first 86 seconds.

## 6. Method details, variants, post-hoc steps, caveats

**Variants (all reported):** (a) theta in {0, 25, 50} bps on |G|, H in {1, 2, 4, 8} h; (b) K in {4, 6, 8}, hold 1 bar (the +2 bar result is printed per episode, but no episode was tradeable); (c) K in {2.5, 3, 4}. Outcome cells printed: A 122 (many are the same episodes in different pairs and horizons, not independent), B 12, C 6.

**Post-hoc additions, none changed a pre-declared rule or threshold** (also in the script's CHANGE LOG): (1) the ex-glitch re-run of (a): the first run showed max |G| = 1,080 bps and a regression slope of +0.06 from the one known print; I excluded events whose pre-gap bar is a K = 8 reversing spike and printed both; the verdict rule was written for the all-events run, which is also NO EDGE; (2) the rule-B diagnostic after the first run showed zero triggers; (3) the reopen-wick Fisher table, the robust median permutation statistic, the break-even step, the 0.40 $/bbl step list, the first-hour reversion regression, the per-event table and the 12-21 tape cross-check; (4) the day-of-week closes drop the glitch close (the first run printed Tue -2.26 and Wed +2.19 $/bbl from that single print).

**Caveats**
- 30 days and one volatility regime; about 25 trading nights; 3 weekends. The product pairs have 11 days. Independent episodes: 15-16 daily nights, 3 weekends, 4 Thursday halts, 2 holidays.
- Hourly candles are trade prints, not quotes, and carry no book spread. Signal and fill share one close, which is optimistic (live, a close is only known when the bar ends), so the net numbers here are best cases.
- The engine's 30-min bars cover only 2.1 days (102 bars) and the tape only 24 h, so the sub-hour reopen behaviour has one night of evidence (12-21) and the weekend reopen has none beyond the bar flags.
- Positions are dollar-neutral in this study; the bots size crack legs barrel-matched. For Brent-WTI the two are nearly identical, for the products the level gaps in $/bbl in the output (barrel-matched) and the bps P&L (dollar-neutral) are different measures of the same event.
- Cost S = 5 bps per leg is an assumption; measured Brent-WTI spread is 8.1 bps combined, the product legs wider (diesel p90 17.6 bps). S = 15 is printed for the main cells. Funding and size-dependent slippage are not modelled; a book that is wide at a reopen would only make the numbers worse.
- Multiple looks: the verdicts rest on the pre-declared cells; the post-hoc items (ex-glitch, 0.40 list, wick table) are labelled and should be read as leads. The Brent wick p-value is computed on three events, two of which are holiday/weekend reopens and one is the glitch night itself.
- Year-end: product perps close early Thu 12-24 and the Dec 31 index roll question for RBOB/diesel is untested here.

## 7. What I could not verify

- Whether anyone could have traded the reopen prints or wicks (needs sub-minute book or trade data; only the 12-21 night has any, at 2-min resolution).
- The cause and exact hours of the weekly Thursday halt (08:00-10:00Z inferred from missing candle labels), and whether it is exchange maintenance or a data-source gap. Not in the repo docs.
- Why Brent printed -5% at the 11-25 reopen after the -10% close print (O 84.75), i.e. whether the glitch lives in the venue's index/feed or in a thin book.
- Any result on the Sunday 23:00Z reopen of the crude legs at sub-30-minute resolution for more than the 12-20 reopen's bar flags.
- Whether the product indices roll on Dec 31 (CRACK-204 left this open).
