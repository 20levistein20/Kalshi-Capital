# P8: are the KXAAAGASD / KXDIESELD day-ahead ladders too narrow? Prior art, a model-conditional wing/core table, and a test design (2026-12-24, after the 15:13Z frame)

Desk P8, Sonnet research agent. Paper only; no `data/`, engine, fund, config, scripts or tests touched; no Kalshi account tool called.
Script `p8-aaa-diesel-d-width-prior-art-2026-12-24.py` (stdlib, `python3 -I -W ignore`), output `.out.txt` beside it; run twice, byte-identical.
Tags: **[measured]** = computed here from a file; **[asserted]** = a rule, an assumption or a number quoted from a document.
**No claim of edge anywhere in this note.** Section 2 is a table conditional on a model I do not believe yet.

## 0. The observation, re-read from its own output (`p8-aaa-diesel-d-forward-2026-12-24.out.txt`, reproduces from the repo root)

| | gas (n=4: 12-21..12-24) | diesel (n=3: 12-22..12-24; 12-21 has no fit) |
|---|---|---|
| z = (centre - print)/fitted sd | -1.13, -3.32, +0.69, +0.88 [measured] | -2.96, +0.61, -0.23 [measured] |
| z^2 | 1.28, 11.02, 0.48, 0.77; mean **3.39** [measured] | 8.76, 0.37, 0.05; mean **3.06** [measured] |
| mean z^2 without 12-22 | **0.84** [measured] | **0.21** [measured] |
| rms centre error / trend-naive / previous print | 1.07c / 1.30c / **0.61c** [measured] | 0.68c / 1.84c / 1.26c [measured] |
| chi-square p, H0 E[z^2]=1.5 (Gaussian z) | 0.060 (n=4 df) [measured] | 0.106 (3 df) [measured] |

- Gas and diesel of 12-22 are one cluster (the first up-day after eleven down days). Date-level z^2 (twins averaged) = 12-21 1.28, 12-22 9.89, 12-23 0.42, 12-24 0.41; mean over 4 dates **3.00**, median 0.85, **0.70 without 12-22** [measured]. The one date added since OVERREACT-838's 3-date table (12-24) came in calibrated (z^2 0.77 gas, 0.05 diesel), so the update *lowers* the date-level mean from 3.96 to 3.00 [measured] (838 averages every fitted frame at 12-20 h, this script uses the earliest one, hence 12-21..12-23 differ slightly).
- A perfectly calibrated ladder still shows mean z^2 about **1.10-1.11** here, because the print is a 0.5c bracket (sd 0.144c) against fitted sds of 0.30-0.75c [measured arithmetic]. The null floor is 1.1, not 1.0.
- The "centre beats the naive trend" statement depends on the benchmark: on the 12-22 turn day the centre missed as badly as the trend (gas -2.02 vs -2.04c) [measured], and the *previous print* beat the gas centre (rms 0.61c vs 1.07c, n=4) while the diesel centre beat it (0.68c vs 1.26c, n=3) [measured]. n is 3-4; nothing here ranks forecasters.
- Independent recomputation by another agent (`p8-aaa-diesel-d-blind-2026-12-24.out.txt`, untracked, not mine) reproduces the gas z^2 mean 3.391 and diesel 3.063 although its frames differ on diesel 12-23/12-24 (centres 500.58/498.49 vs 500.68/498.64) [measured, read not re-run].

## 1. Prior art: known, rejected or new?

**Verdict: the z^2 > 1 observation is already KNOWN. It is OVERREACT-838 (open, INCONCLUSIVE, pre-registered) with one more date added; the identical gas 12-22 (333.23c vs 335.25c, sd 0.61c) and diesel 12-22 (sd 0.37c) rows are in it.** What is not already on file: the 12-24 datum, the previous-print benchmark, the per-rung k-table below, and a fresh-dates-only test design. A wing-buy or core-sell trade on these ladders has been touched only indirectly (rows 2, 5, 9) and never rejected on width grounds.

| # | file | what was measured | n | verdict |
|---|---|---|---|---|
| 1 | `research/ideas/OVERREACT-838.md`, `research/notes/p8-838-early-lead-width.out.txt` | z^2 of the AAA/diesel D centre at 12-20 h lead: per-event mean 4.48 on 5 events; **date-level 3.96, 90% bootstrap [0.70, 7.21]** (12-21..12-23: 1.35, 10.14, 0.38); at 8-12 h 0.72 (3 events), 4-8 h 0.37 (1); "outside" bracket (NO@K1 + YES@K2) paid 3 of 3 dates vs break-even hit rate 0.495, mid-implied 0.427, 95% lower bound 0.368; ask size on the near legs 0.5-25 contracts; wall 0.067 per $1 pair; break-even width x1.13-1.49 | 3 dates [measured by that note] | **INCONCLUSIVE, status open as measurement only.** K1 at the 15th scored date or 2027-01-20 (kill if mean < 1.3 or 90% LB < 1.0; supported if mean >= 2.0 and LB >= 1.3), K2 capacity (both legs >= 25 contracts), no seat before 20 scored dates. pods/P8/NOTES.md (bell A 12-24, line 266) repeats it. Dropping 12-22 gives 0.87 |
| 2 | `research/ideas/CROSSTENOR-624.md` | same finding seen through calibration: daily retail longshot taker (buy at an ask of 0.03-0.10, 8-16 h before close) **+10.54c** (6 prints, [-1.04, +22.47]); favourite taker **-14.98c** ([-30.67, -1.06]) | 6 prints, 4 dates | Rejected as a tenor claim; Head of Research says the retail result "is OVERREACT-838 ... not new". K3 on 2027-01-23 at 30 settle dates |
| 3 | `research/ideas/OVERREACT-826.md` (+ NOTES line 209) | not width: bias of the **closing** centre (04:57Z) vs the print; y-c = -0.01, +0.28, -0.19, +0.14c (n=4), gamma_hat 0.098, 1 trigger; the closing ladder is 0.2-0.4c wide and was right to 0.3c | 4 events | open, no verdict before n=14 (2027-01-05), hard stop 2027-01-19. Relevant fact: the ladder is honest at the close; the surplus z^2 sits 12-16 h earlier |
| 4 | `research/ideas/OVERREACT-828.md` | W/M ladders re-centring after the print; not the D width | 4 mornings | open/leaning kill, hard stop 2027-01-19 |
| 5 | `research/ideas/MAKER-806.md`, `research/notes/p8-aaa-ladder-outcomes-2026-12-21.md` | AAA/diesel D+W mid bias by class; tails: 35 of 37 rungs priced <= 0.10 settled NO; rungs with a 2c ask and no bid above 1c: **2 of 19 settled YES (Wilson 95% 2.9-31.4%)**, both on one subject-day; 16 class cells exceed 2 SE, **0 confirmed** | 4 subject-days | **REJECTED** (no defensible outcome edge). Not a width test; its wing evidence is one date (gas 3.340) |
| 6 | `research/ideas/MAKER-811.md` | tape-wide taker P&L vs outcomes on AAA/diesel D+W: takers +4.33c, maker positive on 4 of 10 | 655,804 contracts, 10 subject-days ("coin flips") | gated probe on other books; AAA not its venue |
| 7 | `research/ideas/MAKER-813.md` | state AAA daily-change books, maker proxy -7.08c/contract | 132 state-days, ~4 dates | REJECTED; different books |
| 8 | `research/ideas/CROSSTENOR-616.md` | **weekly** AAA ladder sd 1.63c at 4.3 d = 0.44x the history's 4-day sd 3.7c ("the weekly may be too narrow") vs month-end; sign depends on drift | 1 expiry | open, K1 12-28; weekly tenor, not D |
| 9 | `research/ideas/OVERREACT-813.md` | far-wing NO on 3-10c rungs: **AAA excluded** ("no perp"); perp-linked forward: 8 contracts, -8.19c | 7 subject-days | open, kill line 2027-01-15; not AAA |
| 10 | `research/ideas/LADDERFAIR-108.md`, `-109.md` | **opposite direction, perp-linked ladders only**: ladder-day z sd 0.61 ex natgas at 4 h (n 14), sigma_imp/realised pooled 1.10 | 14-17 ladder-days | open; says nothing on AAA; shows widths can read too WIDE near close |
| 11 | `LADDERFAIR-107`, `OVERREACT-837` (the WTI file), `CROSSTENOR-607`, `-612` | settlement-offset table (Brent/natgas); WTI post-settle tape; Hormuz lock; path-vs-terminal locks (0 of 8,867) | - | no AAA D width content (612 only notes D closes 04:59Z, before the print) |
| 12 | `LESSONS.md`, `STRATEGY_GUIDE.md` | no entry on AAA D width; generic rules that apply: "model usually came to the market", one ladder = one subject, booked edge several times usual = stale input | - | - |

(The `overreact-837-*.py/.out.txt` files in `research/notes/` are OVERREACT-838's scripts; the idea was renumbered after an id collision.)

## 2. Economics on the open 12-25 ladders: model-conditional, NOT a measurement of edge

Frame `data/snaps/2026-12-24/1513.json.gz` (15:13Z; newest on disk when run) [measured]. Close 12-25 04:59Z, so lead 13.8 h [measured].
Fee: ceil-to-the-cent of 0.07*C*P*(1-P) per order (the brief's "dollars" read as cents, as `engine/fees.py` and the repo notes do: 100 lots at 0.50 = $1.75; checked identical to `engine.fees` on 24 points) [measured]. Held to settlement; model P(YES) = 1 - Phi((strike - centre)/(k*sd)), centre unchanged, YES iff print > strike.

**Fits.** Diesel, the rule as specified: 3 rungs (4.965, 4.975, 4.980), **centre 497.10c, sd 0.507c**, OLS residual rms 0.19c (4.975 and 4.980 mids are 0.105 and 0.095: the sd is weakly identified) [measured]. **Gas: the specified rule cannot fit** (1 qualifying rung, 3.350: 3.345 is 0.70/0.77 = 7c wide on 3 and 2 contracts, 3.355 mid is exactly 0.04) [measured]. I used a fallback declared before any EV was computed (mid in (0.02,0.98), spread <= 0.08, >= 3 rungs; used only where the specified fit fails): 3 rungs (3.345, 3.350, 3.355), **centre 334.75c, sd 0.419c** [measured]. Diesel with the fallback differs by 0.03c in centre and 0.01c in sd (section 2 of `.out.txt`). Every number for gas below inherits that substitution, and the far rungs (3.340 and below) lie outside the fitted span.

**Sign pattern (both ladders, [measured arithmetic given the fit]).** Raising k does not make "wings gain, core lose". Per rung the two legs are mirror images: the **underdog leg** (buy the outcome with model probability < 0.5: YES above the centre, NO below it) gains as k rises and the **favourite leg** loses the same amount. The gain is hump-shaped in distance from the centre:

| band by model P at k=1.0 | underdog legs, mean change k 1.0 -> 1.8 | mean EV at k=1.0 -> 1.8 |
|---|---|---|
| extreme (< 2% from 0 or 1; the far wings) | gas +1.7c, diesel +3.3c | gas -1.79 -> -0.13c; diesel -1.87 -> +1.40c (no gain after the 0.07-0.21c fee on 2c rungs, the 1-2c spread eats the rest) |
| shoulder (2-35%; about 0.4-2 sd from the centre) | gas +10.9c, diesel +12.6c | gas -0.98 -> +9.92c; diesel +0.01 -> +12.57c |
| core (35-65%; only diesel 4.970) | +3.6c | +0.27 -> +3.83c (spread 8c, fee 1.7c) |

Legs with EV > 0: gas 1 / 5 / 6 of 15 and diesel 4 / 5 / 7 of 16 at k = 1.0 / 1.4 / 1.8 [measured]. The core is where the spreads are widest (diesel 4.970 is 0.60/0.68), so a "core sell" is expensive at k=1.0 (-11.5c on the YES leg) but that is the spread, not k.

**Best rung.** By EV per contract the winners are not tradable at size: gas **3.340 NO at 0.02** (EV +1.58 / +7.99 / +13.95c at k = 1.0 / 1.4 / 1.8; displayed 2,330) and diesel **4.975 YES at 0.12** (+8.93 / +16.05 / +20.43c; **displayed size 10**) [measured]. Caution on the gas 3.340 figure: its +1.58c at k=1.0 is fit extrapolation (the probit says P(YES)=0.963, the quote says >= 0.98), not edge; if the ladder is right (P = rung mid) that leg is -0.64c [measured]. Best by dollars after the displayed-size limit: gas **3.355 YES at 0.05** (4,043 displayed; EV -1.73 / +4.61 / +10.55c) and diesel **4.965 NO at 0.13** (4,069 displayed; -2.09 / +5.97 / +11.63c) [measured].

**Cap trade** (0.5% of $100,000 = $500 worst-case loss per market, FUND.md section 5 [asserted]; a long's worst loss is its cost + fee):

| leg | cap-sized contracts | displayed size | model P&L at k=1.8 | at k=1.4 | at k=1.0 (model) | fee paid | if the ladder is right (P = mid) |
|---|---|---|---|---|---|---|---|
| gas 3.340 NO @0.02 | 23,395 (cost $467.90 + fee $32.10) | 2,330 | cap-sized +$3,263; **depth-limited (2,329) +$325** | +$1,870 / +$186 | +$371 / +$37 (fit artifact) | $32.10 / $3.20 | -$150 / -$15 |
| gas 3.355 YES @0.05 | 9,376 (fee $31.18) | 4,043 | cap-sized +$990; **depth-limited (4,043) +$427** | +$433 / +$187 | -$162 / **-$70** | $31.18 / $13.45 | -$126 / -$54 |
| diesel 4.975 YES @0.12 | 3,924 (fee $29.01) | **10** | cap-sized +$802; **depth-limited (10) +$2** | +$630 / +$2 | +$350 / +$0.9 (fit artifact) | $29.01 / $0.08 | -$88 / -$0.22 |
| diesel 4.965 NO @0.13 | 3,625 (fee $28.70) | 4,069 | **+$422** (cap binds) | +$217 | **-$76** | $28.70 | -$83 |

[all cells model-conditional; the 12-25 ladder is one subject, so these legs share the per-subject limit min(1.5% = $1,500, ...) and cannot be summed at the per-market cap [asserted, FUND.md section 5].]
- **If k = 1.8 were true:** about **$0.3-0.4k per market** at what the book displays (gas $325-$427, diesel $422 on one leg, $2 on the other), $0.8-3.3k only at the nominal cap, which is 2x to 390x the displayed size and not fillable at one price [measured arithmetic].
- **If k = 1.0 (the fitted ladder is right):** the fee alone is **$28.70-$32.10 at the cap** ($3-$13 at depth) and the true expected loss including the half-spread is **-$83 to -$150 at the cap** ($0.2-$83 at depth) [measured arithmetic]. The "+$350-$371" a k=1.0 model shows on two legs is fit residual, not a gain.
- A model-conditional table: it says what the legs pay *if* k is 1.8, which is exactly the thing not measured. The break-even width multiple is on file in OVERREACT-838 (x1.13-1.49).

## 3. What would test it

**Design (proposal; it reuses OVERREACT-838's rule rather than a second competing one).**
- Unit = one calendar date; primary series = KXAAAGASD (one z per date); diesel is reported beside it and never pooled (12-22 shows twins are one cluster) [asserted].
- Statistic z = (fitted centre - print bracket mid)/fitted sd at OVERREACT-838's decision frame (first frame >= 12 h before the 04:59Z close with a strict >= 3-rung fit: mid .04-.96, spread <= .04, sd floor 0.15c); prints from `settled.json` brackets (target only). Dates with no fitted frame are excluded and counted, never replaced.
- Confirmatory dates: 12-29 .. 2027-01-20, **23 dates**; 12-25..12-28 (4, holiday week) reported separately as 838 already specifies; 12-21..12-24 are *excluded* because they generated the hypothesis [asserted].
- Test, run once on 01-21 (no optional stopping): H0 E[z^2] <= 1.5; T = sum z^2 / 1.5 against chi-square(n), reject at p < 0.05, and also report 838's date bootstrap. The chi-square rule is the parametric companion, 838's K1 stays the binding kill/support rule.
- Release: a rejection supports "width understated at 12-16 h lead by about sqrt(1.5) or more", releases no seat on its own: K2 (>= 25 contracts at the ask on both legs, 3-25 seen) and the break-even width x1.13-1.49 must also hold [asserted from OVERREACT-838].
- Already fixed before its print (12-25, holiday-tagged): first strict fits at lead >= 12 h: gas 334.53c, sd 0.873c (13:11Z frame, lead 15.8 h, 3 rungs); diesel 497.40c, sd 0.687c (13:41Z frame, 15.3 h, 3 rungs); score z when the 12-25 prints post (about 10-15Z 12-25) [measured]. NOTES line 375 separately registered the 13:11Z gas centre vs print.

**Sample size** (one-sided p < 0.05, H0 E[z^2] = 1.5, Gaussian z so T ~ chi-square) [measured]:

| true E[z^2] | n for 80% power | n for 90% power | power at n = 23 | power at n = 15 |
|---|---|---|---|---|
| 2.0 | 146 | 206 | 0.28 | 0.23 |
| 2.5 | 46 | 66 | 0.57 | 0.45 |
| 3.0 | 25 | 36 | 0.78 | 0.64 |
| **3.4 (observed gas mean)** | **18** | 26 | 0.88 | 0.75 |
| 4.0 | 13 | 18 | 0.95 | 0.86 |

- The critical mean z^2 needed to reject 1.5 is 3.56 at n=4, 2.75 at n=10, 2.50 at n=15, 2.29 at n=23, 2.23 at n=27 [measured]. The observed gas n=4 mean 3.39 is p = 0.060 (diesel p = 0.106), not significant, and 0.84 / 0.21 without the one turn day.
- The 3.4 is a winner's-curse estimate (the hypothesis was written after 12-22), plus about 0.1 of print noise; plan on 2.0-2.5, where the test is **under-powered** (28-57% at n = 23; 46-146 dates needed): the likely outcome by 01-21 is "unresolved", not a kill (consistent with OVERREACT-838's own simulation).
- Heavy tails: with Student-t5 z (seeded Monte Carlo, 20,000 runs) the chi-square rule rejects a true 1.5 in 10.9% of runs at n = 23 (nominal 5%) and detects a true 3.4 in 74%; the parametric test is therefore slightly anti-conservative here and the date bootstrap should decide [measured].
- **Dated events left before 2027-01-21: 27 per series** (12-25 .. 01-20; 28 if the 01-21 event is scored that afternoon), of which **23 are confirmatory non-holiday dates** (12-29..01-20) [measured arithmetic; assumes a ladder lists every calendar day, as 12-25 already does, [asserted]]. A strict >= 3-rung fit existed for gas on 4 of 4 and diesel on 3 of 4 settled events, so expect about 17-23 gas z's [asserted extrapolation]. 838's K1 arms on its 15th scored date, 2027-01-08, counting 12-21..12-24 as dates 1-4 [measured arithmetic].

## What would change this note
A significant date-bootstrap at n >= 15 non-holiday dates with the 12-22 turn day not the only contributor; or a 12-16 h book with >= 25 contracts at the ask on near-centre rungs. Neither exists today. No bot, no seat, no desk claim; PM and CRO need do nothing.

## Sources (all in-repo, read only; nothing external opened)
`research/ideas/{OVERREACT-813,826,828,837,838,MAKER-806,811,813,CROSSTENOR-607,612,616,624,LADDERFAIR-107,108,109}.md`; `research/notes/{p8-838-early-lead-width,overreact-837-d-width,overreact-837-breakeven,overreact-837-aaa-d-priced,p8-aaa-diesel-d-forward-2026-12-24,p8-aaa-ladder-outcomes-2026-12-21}.*`; `pods/P8/NOTES.md` lines 209, 266, 375; `LESSONS.md`; `STRATEGY_GUIDE.md`; `FUND.md` section 1 and 5; `engine/fees.py`; `data/snaps/2026-12-24/1513.json.gz` and the 219 frames for the fit-availability count.
