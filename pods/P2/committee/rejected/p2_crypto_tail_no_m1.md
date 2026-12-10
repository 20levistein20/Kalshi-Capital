# Committee memo: p2_crypto_tail_no_m1 (P2-01 mutant m1, "Crypto threshold tail maker m1")

Gate: SHIP with --parent, clock fast. The diff changes one parameter, jump_frac 0.5 -> 2.0 (:78), plus NAME and the docstring. Smoke: 16/13/11 maker fills, P&L −$21.10 / +$3.32 / +$21.26, edge at fill 1.1-1.5c (parent: 16/11/10, −$21.10 / +$2.31 / +$16.78). Replays: 0 fills on all 7, including live 12-02, 12-09 and 12-10. Risk check: worst market $24.92, worst subject $73.54, 0 rejects, correlation 0.98 with P2-01. Line numbers below are the m1 file's (parent + 3).

## Bull
- **The parent cannot run its test. This bot can.**
  - P2-01 has 0 fills and 0 orders. All 16 of its orders went out between 01:56 and 02:07Z. The guard then pulled them and kept them pulled to tick 42 (decisions.jsonl:13).
  - The Referee's idle exit (fund/referee.py:46-48) retires it around 12-14 01:56Z. If nothing replaces it, the fund's crypto test of LONGSHOT-001 dies untested.
  - At 2.0, the BTC threshold is $200 per 2 minutes while an hourly ladder is live. At today's DVOL of 72.4 (2-minute σ $67) that is 2.98σ, a 0.3% chance of a trigger per tick. The ETH threshold is $10, or 4.5σ. Quotes stay up.
- **Pre-registered, not fitted.** The PM named the mutant on 12-09 at 03:30, before any fill (NOTES), and kept it after the diag ("2.0 vs 3.0 indistinguishable"). One parameter changes.
- **The best-sourced mechanism in the pod.** BDW measure the largest favourite-longshot slope in Crypto, 0.058***, and find that buyers at 10c or less lose over 60% (LONGSHOT-001, VERIFIED). Both series are maker-free, and the fee is re-checked every tick (:227).
- **The thesis is judged at settlement, not on 30-minute marks.**
  - I reran diag_p201.py without --hist: 13 replay fills, all through prints. Their next-step mark averaged −5.69c.
  - I took the settlement results from public get_market: 12 of 13 won, mean +1.62c per contract.
  - Caveats: 12 of the 13 fills are one BTC close, so the effective sample is 1-2. The replay also uses 12-10's spot for every snapshot.
- **Small, exact caps.** A Rookie gets $2,500, so the caps are $12.50 per market, $37.50 per subject and $75 per underlying (:82, :187-200). That means fills of about 13 lots. A total loss on one close costs about $37.

## Bear
1. **The fills are adverse by construction, and m1 does not change that.**
   - 309 of 316 replay quotes join the touch. The queue ahead is 1,605 contracts at p50; at-level volume in the next 30 minutes is 0 at p50 (diag C/D).
   - So it fills only through a print: a taker who has seen BRTI move toward the strike (LESSONS P3-02, mechanism 2).
   - Next-step markout: −3.96c with history; −5.69c in my rerun, with fills at −27.5c and −12.5c.
   - m1 moves the guard, not the queue.
2. **A 2.0 guard is a circuit breaker, not a guard.**
   - min_spacings is also 2.0 (:76). Where it sets the distance (ETH dailies; ETH hourlies at 20 minutes), the move that trips the guard has already brought the nearest quotable strike to spot.
   - BTC hourly at 30 minutes: $200 against a $326 minimum distance.
   - With only dailies live: $500 on BTC (7.5σ), $80 on ETH. It never fires.
3. **Holds last 15× longer than they read** (runner.py:130). Two fills on one underlying within 7.5 h take it dark for 5 h (:84, :124-125).
4. **The last hour.** Hourlies are quoted only 20-60 minutes before the close (:155); 84 of 316 replay quotes were under 1 h out. The index replay's losers all came 32 minutes before the bell. Unproven for crypto: here the one loser (−88c) was 15 h out.
5. **No statistical power, one more trial.** At 8c the SD is about 27c per contract, so 1,500 contracts give a standard error of about 0.7c and the +0.3c threshold is not testable. DSR's N goes 58 -> 59 for a near-duplicate.
6. **Blind after a stale feed.** A stale tick drops the underlying from spot memory (:151-152, :218), so the next fresh tick is unguarded.

## What would settle it
The pre-registered rule (decisions.jsonl:13): if the m1 also fills only through adverse prints, judged at settlement, retire the line. To make it measurable, tag each fill as a through-print fill or a queue fill. Then record P&L per contract at settlement, clustered by underlying-close, and a +30-minute markout against diag_p201.py's leave-one-out probit fit.

Suggested thresholds (not pre-registered). Retire at the first of these:
- (a) At least 20 fills over at least 5 underlying-closes, at least 90% of them through prints, and clustered settlement P&L ≤ 0.
- (b) A probit markout below −1c mean over at least 20 fills.
- (c) The THESIS kill: net below −$300, or below +0.3c per contract at 1,500 contracts or 21 days.
- (d) The Referee's idle exit.
