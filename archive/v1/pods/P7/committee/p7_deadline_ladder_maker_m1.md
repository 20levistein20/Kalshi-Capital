# Committee memo: p7_deadline_ladder_maker_m1 (EVENTS-001 on KXGGCOUNT, "GG win-count ladder maker (m1 of P7-01)")

- **Candidate:** `strategies/p7_events/p7_deadline_ladder_maker_m1.py` (class `GGCountLadderMaker`). Hash **462b31418aa1999b**, which I recomputed with `scripts/admit.py file_hash` and which matches the gate.
- **Parent:** P7-01, `strategies/p7_events/p7_deadline_ladder_maker.py` (live hash 7bc9579c29825937).
- **What changed:** the diff touches the docstring, the class name, NAME and THESIS. In code, the only change is `PARAMS["series"] = ["KXGGCOUNT"]`. Every other parameter and every other line of logic is the parent's.
- **Gate:** `research/gate/p7_deadline_ladder_maker_m1.json` says **SHIP** with no problems and one warning ("never traded in three synthetic worlds"):
  - smoke: 0 fills in 3 runs;
  - replay: 0 fills in 7 episodes;
  - churn: 0 fills on both clocks;
  - 0 errors and 0 rejects, at ≤ 0.08 ms per tick.
- **What the gate shows and does not show:** it shows the code loads and runs cleanly. It shows nothing about fills, edge or adverse selection. No smoke world and no replay episode contains a KXGGCOUNT market (the developer verified this; the live 12-09 and 12-10 episodes are only 2 and 6 steps long). So "Replay: 0 fills" is the empty zero described in LESSONS P4-01, not evidence about the strategy.
- **Overlap with the parent (P5-01):** none.
  - The parent's exact series match excludes KXGGCOUNT.
  - No account in `data/accounts` holds or rests a KXGGCOUNT token.
  - `data/fills` has no KXGGCOUNT row.
- **Correlated exposure in other subjects:** P7-05 holds KXGGWINNER-NEL27-LAB:Y ×100 (La Bola Negra). Subject keys are per film event, so if the LBN strikes re-enter the frame (last seen 12-10 12:15Z), the same bet could sit in two subjects with no shared cap.
- **Process note:** this is the new-supply mutant proposed in NOTES:84. It is not the W51 evolution pre-registered in decisions.jsonl:7 (`edge` 0.02→0.01, or `jump` 0.04→0.03).
- **Quote window:** computed from the frame fields (open 12-08 22:00Z, expected expiration 2027-01-10 15:00Z).
  - The `max_days` 31 cap lifted at **12-10 15:00Z**.
  - `max_progress` 0.5 ends new quotes at about **12-25 06:30Z**. After that the bot only works its exits.
  - That gives about 14.6 days of quoting. The THESIS's "no fill by Jan 9" clause is two weeks too late.
- **Parent live record:** computed from `data/fills` (21 rows) and the 87 engine snapshots.
  - **Markets:** all 21 fills are on one Rotten Tomatoes ladder, KXRT-DUNE (strikes 72, 77 and 82). The books before each fill were 1–8c wide, median 5c, so these were not DLP templates.
  - **Buys:** 13 fills, 221 contracts, booked **+2.4c** against the bot's own fair.
  - **1-hour markout** (snapshot mid ≥ 1 h later): **+4.6c** weighted by quantity, +1.4c unweighted.
  - **Markout to the 20:54Z snapshot:** **−4.1c** weighted by quantity.
  - **Sells:** 8 exits, 80 contracts, 1-hour markout −0.9c.
  - **P&L reconciles to −$5.07:** realised +$4.83 on 5 closes (4 wins), unrealised −$9.90. The whole loss is one fill: **DUNE-82 YES ×60 @0.26**, which was +3.5c after 1 h and is marked at 0.02 now (−$14.40).

## Bull (strongest case)

1. **The counterparty has the EVENTS-001 shape, more clearly than anywhere the parent ever filled.**
   - In all 87 snapshots (12-09 01:36Z to 12-10 20:54Z), every GGCOUNT strike sat 7–10c wide with 200 lots at the top.
   - AAS-1 was 0.36/0.46 in every frame from 12-10 04:37Z on.
   - Two connector polls, the PM's and mine at 21:20:59Z, show no order inside the DLP spread on AAS-1, ODY-3 or WHN-2. The next resting interest is 9c or more behind the DLP (AAS-1 NO 0.27, ODY-3 YES 0.26, WHN-2 YES 0.20). The P6-08 failure, a competitor quoting inside you, has not appeared.
2. **The quotes are tight and pay no fee.** On the 20:54Z frame the code would post AAS-1 0.39/0.43, ODY-3 0.60/0.65 and WHN-2 0.57/0.61. These are 4–5c wide inside a 9–10c DLP, so a taker crossing the DLP hits our quote first. The maker fee is 0. A 60-lot round trip earns 4c, or $2.40.
3. **The fair has an outside anchor.** P7-05 checked all 10 GGCOUNT legs against their own KXGGWINNER legs and found them consistent (decisions.jsonl:15).
4. **Where the parent did fill, the mechanism paid.** Its 1-hour markout was +4.6c weighted by quantity, above the THESIS's 1c bar. It closed 4 of 5 round trips at a profit.
5. **The loss is capped.** The bot's budget is 0.03 × equity: $75 at a rookie's $2,500, $150 at $5,000. It caps positions plus resting buys together. No other bot quotes these markets, and P7 has free seats (NOTES:70).

## Bear (strongest case)

1. **The takers here have been informed, not impatient.** The only two GGCOUNT prints I can bracket in the snapshots were 200-lot lifts. After each one the DLP re-centred 7–8c in the taker's direction:
   - LBN-2: 0.65/0.75 to 0.73/0.82 (12-09, 05:10Z to 05:40Z);
   - WHN-1: 0.82/0.91 to 0.90/0.97 (between 12-09 23:00Z and 12-10 04:37Z). Earlier, NOTES:45 had found WHN-1 about 6.5c below the value implied by KXGGWINNER.

   The bot's fair is the DLP mid. Inside the DLP, it is the first quote a cross-book arbitrageur hits, which is P5-01 mechanism 2. On those two prints its YES offers (0.72 and 0.885) would have marked out about −5.5c and −5c.
2. **A withdrawn DLP goes undetected.** From 12-10 08:41Z to 09:42Z the DLP widened every strike to 50–70c (AAS-1 went to 0.03/0.76). The mid moved 1.5c, below the 4c `jump`, and both sides stayed present. The code would have been the only inside quote, at 0.37/0.42, on a book the DLP had abandoned. This happened before the bot was eligible, but nothing in the code prevents a repeat.
3. **The parent's record does not test this thesis.** It never filled in a DLP book. KXSTOPGAPLEN-27JAN01 printed thousands of lots and repriced 10–20c on CR news, and the parent got 0 fills there. Its 1-hour markout missed slow information: DUNE-82 was +3.5c after 1 h and −23.5c by now.
4. **The kill test cannot be read.** About 800 lots printed across the whole series in 43 h, and at most 7.6 since the bot became eligible. Reaching 60 fills before Dec 25 is unlikely.

## What would change the verdict

- **Compare the DLP mids to KXGGWINNER.** If the values implied by KXGGWINNER for AAS-1, ODY-3 and WHN-2 are all within 2c of the DLP mid, bear 1 weakens a lot. If any is 2c or more away, do not quote that film at all.
- **Re-poll the books at least 1 h after 21:20Z,** ideally every 5 minutes or more often for an hour (the P6-08 rule). A competitor inside the DLP, or a DLP narrower than about 6c, removes the edge.
- **Mark out every new GGCOUNT print against the next snapshot.** So far 2 of 2 were adverse by 5–7c. If the next few prints do not re-centre the DLP, bear 1 weakens.
- **Read the parent's markout at 24 h, not only at 1 h.** If it stays negative, the THESIS's 1-hour kill horizon is wrong for these ladders.
- **Add a code guard (the parent has the same gap):** pull quotes when the spread jumps past about 2× its usual width, not only when a side of the book disappears. This is a second change and needs its own gate run.

**Committee view: DO NOT SEAT YET.** The downside is capped at about $75 and the DLP shape is real. But the only evidence about who takes these books says informed cross-book flow. The parent's record never tested a DLP book, and the kill test cannot finish before quoting stops on Dec 25. Seat it SMALL (rookie, $2,500) only once the KXGGWINNER cross-check puts all three mids within 2c **and** a re-poll at least 1 h later shows no competitor.
