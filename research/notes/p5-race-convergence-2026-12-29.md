# Do touch-race quotes catch up with the log-martingale fair? (P5 quant, bell C, 2026-12-29 ~21:00Z)

Answers the desk trader's 12-29 17:49Z requests 1 and 2 (convergence test; the silver 40V45 gap as a named case).
Design written before any number (header of the script). Script: `research/notes/code/p5_race_convergence_2026_12_29.py`;
output `p5-race-convergence-2026-12-29.out.txt` (as registered) and `...-staleproxy.out.txt` (sensitivity, not pre-registered).
**Replicated blind**: a Sonnet subagent implemented the same written design from scratch without seeing my code or any P5 note;
every beta, mean residual and episode matches mine to the third decimal (bootstrap ends differ by <= 0.015: different RNG stream).

## Design
Two rungs only: KXGOLDHIT 3500V3850 (460 kept frames, 12-20 to 12-29) and KXSILVERHIT 40V45 (226 kept, 12-20 to 12-29; 84 dropped
for a stale perp ref, 152 not yet listed). F = ln(U/S)/ln(U/L), S = the PREVIOUS frame's perp ref/cs (perp-clock rule); M = YES mid, two-sided,
spread <= 0.15; R = M - F. Beta of dM on dF through the origin over non-overlapping h-hour windows, 90% day-clustered bootstrap.
This is the bot's driftless martingale without its vol bracket / deadline factor (about 1 for a 2027 close), so F is the trader's number, not `model()`.

## Result
| h | gold beta [90%] (n) | silver beta [90%] (n) | pooled (n) |
|---|---|---|---|
| 2 | +0.40 [0.25, 0.54] (118) | +0.81 [0.58, 0.95] (59) | +0.70 (177) |
| 6 | +0.61 [0.47, 0.78] (39) | +0.89 [0.50, 1.12] (21) | +0.85 (60) |
| 24 | +0.85 [0.41, 1.15] (9) | +1.08 [0.75, 1.20] (6) | +1.05 [0.73, 1.19] (15) |

1. **The "beta about one third" is true of gold at a 2-hour horizon only, and it is delay, not a different view.** Beta rises with the horizon and is
   about 1 at 24 h (pooled +1.05; gold 9 windows, silver 6). The quotes follow the martingale; they follow it late. The sticky-quote fair the trader
   asked about (pricing the market's own delta) is NOT supported: at 24 h the market's delta equals the martingale's.
2. **The silver 40V45 case closed.** The book sat at 0.52/0.53 (volume 279.66, unchanged) from the 15:37Z fill to the 19:13Z frame while spot fell
   $42.10 to $41.20 (F 0.565 to 0.749; R to -0.229). At 19:44Z an 80-contract trade (vol 359.66) re-priced it to 0.73/0.80, and 0.71/0.77 at 20:45Z:
   R -0.03 (mid 0.74 against F 0.765). P5-02's 20 YES at 0.53 are marked at the bid 0.71 (+18c a lot before the round trip's fees). One episode, one correlated metals bet.
3. **Gold mean residual** is +1.7c over all frames but +4.7 to +6.2c a day on 12-24 to 12-27 and -3.6c on 12-29: the market sat richer than
   the martingale for four days, then crossed. Not explained here (the gold ref is flat in three 4-frame runs; the sensitivity run drops them: beta unchanged).
4. **Big residuals (|R| >= 0.10):** 3 episodes, all on two rungs: gold 12-24 08:05Z R0 +0.130, then +0.045 at 6 h (66% closed), +0.040 at 24 h, +0.060 at 72 h
   (the residual shrank and stayed positive: a partial close, not a full one); gold 12-29 18:42Z R0 -0.101 (F 0.846, mid 0.745) and silver 12-29 16:07Z R0 -0.108, whose 24 h and 72 h values do not exist yet (silver
   closed within ~3.5 h, see 2; gold not re-checked). No closure statistic is possible on n = 1 forward-observable episode.

## What this does and does not say
- It says the driftless martingale is a fair price for these quotes at 6 h and longer, and the entries the bot makes at a 10c gap after a stale stretch are
  not against a market with a different view; the market re-prices in one step after a trade. That is a LEAD for a stale-book taker (buy the side the
  martingale favours when the book has not moved for hours and the perp has), size at the displayed 25 to 40 lots: about $5 to $8 of edge per episode. It is n_eff 2 to 3 episodes.
- It does not say the lead pays after the fee and the cost of waiting, that the 12-29 silver re-price was driven by the perp (the 80-lot trade is one print; the book also
  had 5 days of 3 to 4c quotes), or that the gold +5c four-day drift was an error rather than a vol the martingale lacks. Nothing settles before 2027: this measures quote catch-up, not outcomes.
- Caveats: ~10 days; windows overlap at 2 h and 6 h, so the intervals are rough; silver's beta comes from a few large moves (sum dF^2 0.30 at 2 h against gold's 0.11);
  the silver ref was frozen 12-19 23:36Z to 12-20 22:29Z (no `ref_ts` before 12-25 01:58Z, so the 3 h rule cannot drop it) and 12-24 18:48Z to 12-27 22:32Z; the sensitivity
  run drops them (silver 2 h beta +0.92, pooled +0.76, 24 h +1.08), which moves silver toward 1, not away. 236 of 459 gold frames repeat the previous quote.
- Not tested: WTIHIT (3 days only, 77 frames, settled), the new 31DEC27 rungs (OI 0 or 25 frames), any rung with a barrier inside 5% of spot.

## For the trader and PM
No change to P5-02's fair or `min_edge`. Do not rewrite the model to a sticky-quote fair. If the desk wants a 2nd seat, the testable claim is a stale-book
taker: pre-register "no quote change for >= 3 h while |dF| >= 0.08 since the last quote change, buy toward F", count episodes (not frames), and score it on at
least 10 independent episodes before any seat; today there are 2 (gold 12-24, silver 12-29). Recording continues; re-run this script as frames accrue.
