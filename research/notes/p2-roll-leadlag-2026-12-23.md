# P2 quant 2026-12-23 (bell C): roll steps, Brent/WTI lead-lag, and one more look at KXWTIVSBRENT

**Headline: three more nulls, no bot built, one fact the PM can use.** The only thing a non-OU idea could still lean on in the 30-day cache is a roll artefact or a lead-lag; neither is there. Scripts: `research/notes/p2_roll_steps.py`, `research/notes/p2_leadlag.py` (+ `.out.txt`, deterministic, `python3 -I`, read `data/cache/perp_candles.json` only).

## 1. Contract rolls (the Dec 31 Brent roll worry): no step visible at either roll in the window
- WTI Jan-27 roll (LTD Mon 12-21, Pyth rolls after the close): Brent-WTI hourly closes 7.74 (12-21 22:00Z) -> 7.54 (12-22 00:00Z, after the 22:00Z break) -> 7.63, 7.47, 7.59: a -0.20 move inside the 0.148 $/bbl robust hourly sd x 2 hours. No step.
- Brent Jan-27 roll (LTD Mon 11-30): spread 7.76 -> 8.67 between 15:00 and 19:00Z (before the expiry, +0.9, the expiring contract moving) then flat 8.4-8.7 through 12-01 07:00Z. No step at the roll hour itself.
- Largest 1 h steps in the whole window, robust-z against a 0.148 sd: only 11-24 22:00Z (-9.34, the known bad Brent print) is beyond 6 sd; the next is -0.77 (5.2 sd, Tue 12-01 09:00Z, reversed from +0.59 the hour before). Of 14 steps >= $0.4 only 57% reverse the next hour (8 of 14, coin flip); 8 of the 14 sit in 11-24..12-08, volatility has decayed since.
- Diesel crack: largest hourly step +2.01 (12-11 09:00Z, z 4.4); RBOB crack -1.37 (12-15 11:00Z, z -7.1). Neither lines up with a roll date (both 12-11 and 12-15 are mid-month). Those two are ordinary products news/thin-book moves, so the cracks' own heavy tails, not rolls, are the hazard for a z gate.
- Use for the Dec 31 roll pre-registration (Head of Research): the two rolls we can see moved the spread <= 0.2 $/bbl, so a persistent 1.25-3.72 $/bbl step (what the pre-registration says is needed to fake z = 2) is not what past rolls looked like; expect the 12-31 roll to be a non-event for P2-03/P2-04 unless the Brent M1-M2 spread is far wider than in November (not observable from here: no Brent 2M feed in the ledger).

## 2. Brent/WTI lead-lag, hourly closes, 434 consecutive-hour pairs, bad print excluded, 2000 day-cluster bootstrap draws
| statistic | point | 95% CI |
|---|---|---|
| WTI next-hour return on (Brent - WTI) last hour, beta | +0.113 | [-0.136, +0.348] |
| Brent next-hour return on (WTI - Brent) last hour, beta | +0.152 | [-0.080, +0.397] |
| corr WTI(t+1), Brent(t) | +0.006 | [-0.114, +0.120] |
| corr Brent(t+1), WTI(t) | +0.009 | [-0.111, +0.132] |
| next-hour spread step on this-hour spread step | **-0.265** | [-0.346, -0.166] |
Neither leg leads the other (CIs straddle 0; hourly WTI sd 46 bps). The one significant number is the spread's own one-hour reversal (-0.27): a bid/ask-bounce and asynchronous-close effect. Size: after a typical 0.4 $/bbl hourly step the expected give-back is 0.27 x 0.4 = ~0.11 $/bbl (about 13 bps of a 82 $/bbl leg) against the 58 bps taker round trip for two perp legs: it is 4-5x too small, and it matches the cost wall already measured (CRACK-205, SPREADMR-206/207).

## 3. KXWTIVSBRENT (live read 23:49Z): nothing new that resolves the feed question
- Market: YES bid 0.06 / ask 0.09 (last 0.06), NO ask 0.94 / bid 0.91, open interest 5,907, 24 h volume 26 contracts; YES ladder 0.01-0.06 stacked 1,210 contracts, NO bid ladder 0.14 (120), 0.22, 0.37, 0.55 ... 0.91 (221). Perps 23:49Z: Brent 88.75, WTI 81.13: spread 7.62 (unchanged from 12-22), so the threshold maths in `p2-wtivsbrent-ratio-2026-12-22.md` stands (WTI needs the spread below ~5.1 by Dec 31).
- Pyth's own energy-feeds page (opened by WebFetch, stored copy) lists only WTI1M/2M/3M, USOILSPOT and BRENT1M/2M/3M, UKOILSPOT (front, second, third month, rolled automatically 1-3 days before month end for Brent; UKOILSPOT is a non-expiring CFD). `BRENTN6` is not on that page, and a search for it returns nothing. Two readings stay open: a month-coded contract feed (N = July, 6 = 2026) or a Kalshi-side alias for one of the documented feeds. I could not open the feed page itself (the permission request was withdrawn unattended), so nothing was inferred beyond "it is not a documented constant-maturity name".
- Still no trade: NO at 0.94 risks 0.94 to win 0.06. A fair NO of 0.985 gives +4.5c, but a +0.6 $/bbl Brent premium gives -1.5c-ish and a +1.5 premium -26c, and the weights are unknown. Decision date 12-28 unchanged; whoever has a live Pyth page open on Dec 24-28 should read BRENTN6's Jan-2-2026 value and its current value.

## What this means for the desk
- No bot, no idea file: there is no mechanism-backed signal above the 25-31 bps per-notional cost wall in any family P2 can reach with 30 days of hourly candles. I did not run a fourth OU variant on the same 3 episodes.
- Prepared for a different kind of edge: the desk's only large untested cost lever is **maker execution on perps** (ops/requests/ENG-perp-maker.md): with maker-in/taker-out 28-34 bps and maker-both-ways 9-17 bps at 5 bps spread (CRACK-205), the one-hour spread reversal above (13 bps gross per 0.4 step) is still short of 28 bps, so even maker-in does not rescue it; it would need steps of ~0.9 $/bbl+ (2 of 467 hours here, about 1 in 230).
