# Committee: p2_wx_ladder_m2 (single-change mutant of P2-05, MAKER-002), 2026-12-13 ~21:40 UTC

Change: `PARAMS["nws_gap"]` 0.25 -> 1.01, which switches off the NWS sanity bound. Nothing else changes in the EVOLVE-BLOCK; `diff` shows only the docstring, NAME and that one param. Similarity to the parent is 1.000 and to the unseated m1 is 0.986.
Gate: **REWORK** `2e4f407fa1b5a7ba`. The one problem is "near-duplicate of strategies/p2_maker/p2_wx_ladder_m1.py (similarity 0.986)". Smoke runs 1/7/2 fills, pnl -0.2/-3.4/-7.8, are identical to the parent's and m1's gate runs, so the synthetic world never exercises the bound. Replay fills were 0 in all 7 episodes.

## Bull case (strongest honest case to seat)
- **The bound is a defect, not a guard.** The docstring calls it a stale-book check, yet it skips 34% of eligible sightings (119/352, all 7 cities). In P2-05's own AUS/DEN/LAX scope it skips 74/195 (38%): 26 structural and 48 model-driven, 46 of the 48 WARM.
  - The structural part is arithmetic: a 2F bucket can carry at most 0.261 under Normal(sd 3), so every favourite above 0.511 is dropped.
  - The model-driven part is the LESSONS P4-06 gate exactly. NWS highs run 1.50F cold, while the ladder is unbiased (-0.18F). The disagreement slope is -0.20, and the ladder's Brier is 0.092 against 0.133 for the bias-corrected NWS (WEATHER-009).
- **The skipped buckets were the right ones.**
  - Skipped WARM buckets DEN-09 B47.5, LAX-09 B76.5 and DEN-10 T55 all settled YES.
  - Of the 5 settled in-scope favourites (fair > 0.511), 4 won.
  - NWS content was up to 12 h old (P4-09).
- **m2 makes the bot match its "model-free fair" thesis.** If P2-05 dies on its 12-23 clock with the bound on, MAKER-002 and the bound cannot be told apart.
- **The closest live evidence is not bad in scope.** P4-07 uses the same fair and band, and its sanity_pp of 0.45 means no structural skip. On AUS/DEN/LAX favourites it filled 100 contracts at **+9.0c/ct** at settlement (+$9.05; 9 fills, 3 markets).
- **The change is operationally safe.**
  - With no bound, at most 6 buckets were eligible on any of 156 snaps. That is at most 12 orders, against limits of 25 per tick and 30 resting.
  - max_buckets 8 never binds here.
  - At rookie $2,500 the per-market cap is $12.50.
- **A replacement can be judged within the bot:** each fill is tagged offline "bound would have skipped/passed" from the archived nws frame.

## Bear case (strongest honest case against)
- **It does not touch the binding problem.**
  - P2-05's h60 markout is **-2.02c on 117 ct** against +2.44c edge at fill, about 8x worse than its own -0.25c falsifier.
  - Its realised edge is -7.3c against +2.6c at fill.
  - Its clock fires 2026-12-23. m2 changes which buckets the bot quotes, not how toxic the fills are.
- **Favourites are where makers get run over.** Fund-wide, P4-07's fills on fair > 0.511 buckets lost **-$26.04, -10.7c/ct** (243 ct, 6 markets).
  - The flow was 2:1 onto the losing side: 166 ct of NO at -35.9c/ct, against 77 ct of YES at +43.6c.
  - That is essentially all of P4-07's settlement loss. Its non-favourite fills netted -$0.67.
  - The in-scope +9.0c rests on 3 markets and about 2 dates.
  - P2-05's two worst fills were also NO on buckets that went on to win: DEN-11 B61.5 at -$6.30 and DEN-12 B36.5 at -$4.88.
  - At the moment all three Dec 14 ladders sit in pull, with favourites at 0.55, 0.63 and 0.63. Those are the buckets m2 would start quoting.
- **Supply is unmeasured, and m2's increment is contested.**
  - The gate is blind to the change.
  - P4-07 already quotes AUS/DEN/LAX favourites, and the CIO city-split request is still open. Prints go to the older order, so m2's new fills are thinned and selected.
- **The process drifted from what was pre-registered.**
  - The W50 plan was gap 0.40, and only if ≥15 settled AUS/DEN/LAX city-days showed the high ≥ +2.0F over NWS. Only 12 in-scope city-days have settled.
  - The PM's kill ("≤ the parent's edge") compares against a frozen -7.3c, which is a bar a bad m2 clears.
  - The gate is not SHIP.

## Recommendation
**(a) Seat m2 as a REPLACEMENT of P2-05. Do not seat it alongside, and only seat it once the gate says SHIP.**
- **Why not alongside.** Alongside would split prints with the parent, and with P4-07 as well, and would break the pod's replacements-only rule.
- **How to get to SHIP.** The REWORK is procedural: the unseated sibling m1 is 0.986 similar. The P1 lineage request in ops/requests would not fix a sibling. The PM has two options: remove or archive m1, as was done with P2-03's m1, and fold m1's window and memory-guard changes into a later m3 on m2; or file the sibling case with ENG. If m2 is not SHIP by the end of W51, the decision is (c).
- **Conditions:**
  - Same roster params: series AUS/DEN/LAX.
  - The THESIS clock is **not** reset. On 2026-12-23 02:00Z, run the -0.25c/ct h60 test (`wx_fill_selection.py`) on m2's own fills if it has ≥150 ct, otherwise on P2-05 and m2 combined. Fail, and m2 retires and the line ends.
  - Before reading any tally, check each m2 fill for a P4-07 order resting at the same level.
- **Pre-registered retire rule.** Tag every m2 fill B (the 0.25 bound would have skipped it, recomputed from the newest archived nws frame at or before the fill) or A. Retire at the first of:
  1. ≥80 B contracts with B's size-weighted h60 ≤ A's h60 − 1.0c, or ≤ −3.0c if A has fewer than 40 ct.
  2. ≥8 decided city-days with a B fill and B's settlement P&L ≤ −5c/ct.
  3. Realised ≤ −$40 since seating.
  4. The 12-23 thesis test fails.
- **Can it fire within ~3 weeks?** Rule 4 is dated 12-23, so yes. Rule 1 should be reachable in about 5–8 days if the parent's roughly 30 ct/day buy rate carries over to the B set. That supply estimate is unverified.
- **If nothing has fired by 2027-01-03**, the PM decides on the A/B tallies.

## Files and numbers opened (this committee, 2026-12-13)
- `diff strategies/p2_maker/p2_wx_ladder.py strategies/p2_maker/p2_wx_ladder_m2.py` shows the docstring, NAME and nws_gap 0.25 -> 1.01. I read the parent in full: band [0.20, 0.70], max_buckets 8, size 20, subj_frac 0.015, mkt_frac 0.005, ladder_move 0.08, fade 1c, and the THESIS falsifier (-0.25c after 1,500 ct or 14 days, or -$300).
- `pods/P2/research/2026-12-13-p205-nws-bound-sign.md`, `p205_nws_bound_sign.py` and `.out.txt` give the per-city skips: AUS 2W+7C, DEN 45W+2C, LAX 18W+0C. Model-driven skips were AUS 2W, DEN 28W/2C, LAX 16W. Model minus ladder was DEN -2.83F, LAX -1.48F, AUS -1.94F. Content age was up to 12.2 h. I did not re-run it, because it needs a bare clone of the data branch.
- `research/ideas/WEATHER-009.md`: -1.50F (n=22), ladder -0.18F, slope -0.20, Brier 0.092 against 0.133. The per-station table rests on 3 dates and is not durable.
- `LESSONS.md` sections P4-06 (a gate selects the model's error; same feed means one bet) and P4-09 (content age; "a bound is a prediction").
- `pods/P2/decisions.jsonl` lines 5, 7 (the W50 gap 0.40 plan and its condition), 9, 21, 27, 35 (m1 as REPLACEMENT, "one reseat, not two"), 40, 44 (the m2 kill) and 47 ("mutants seat as replacements only"). Also `pods/P2/bots/P2-05.md` and the last 60 lines of `pods/P2/NOTES.md`.
- `bash scripts/sync_data.sh`: tick 168 at 21:23Z. `python3 scripts/status.py --pod P2`: P2-05 had 15 fills, 9 settled, edge@fill +0.0258, realised -0.0731, pnl -4.94, alloc 2500, rookie until 12-16 01:56Z.
- `data/fills/*.jsonl` (P2-05 rows) with `data/meta/settled.json`:
  - All 14 buys were on buckets with fair 0.21-0.38, so none would be in m2's structural increment. 125 ct in total.
  - By station: DEN -$9.41, LAX +$7.44, AUS -$2.97.
  - `data/accounts/P2-05.json` shows pulls on all three Dec 14 ladders and the mids quoted above.
- `pods/P2/research/wx_fill_selection.out.txt`: P2-05 h60 -2.02c (117 ct); fund-wide px<0.50 gap -14.1c; px 0.50-0.75 +19.2c. Its h60 is measured against the book mid, not the normalised ladder mid.
- P4-07 fills from `data/fills` with `settled.json` (my script, inline): the favourite and in-scope splits quoted above. `strategies/p4_weather/p4_ladder_maker_m1.py`: sanity_pp 0.45, band 0.20-0.70, all 7 series. `status.py --pod P4`: P4-07 at -$26.71, real -0.0351. `ops/requests/P2-p4-07-city-overlap.md`.
- Scratch script `/tmp/claude-0/-home-claude-kalshi-capital/3b08d4a3-ae9e-583c-9311-bba7a4727464/scratchpad/m2_count.py`, no bound, over 156 snaps: 227 eligible sightings, 40 with fair > 0.511. At most 6 eligible per snap, and 0 snaps above 8. 8 distinct favourites: 4 won, 1 lost, 3 open.
- `config/fund.json` limits are 25 per tick and 30 resting. `engine/runner.py` 394 and `engine/broker.py` 271 show that cancels do not count. `scripts/admit.py` and `fund/compliance.py duplicates()` show that `--parent` allows a single file.
- Gate: scratchpad `gate_m2.txt` and `research/gate/p2_wx_ladder{,_m1,_m2}.json`.
- **Unverified:** m2's live supply, and the 5–8 day estimate for 80 B contracts. The h60 in rule 1 uses the book mid, not the thesis's normalised ladder mid.
