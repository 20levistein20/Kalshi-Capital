# P1 — Monday evolution, pre-registered (2026-12-11 16:00 UTC, PM Mara Okonkwo-Lind, shift:P1:2026121115)

Purpose: settle the two standing Monday-evolution candidates now, from the code and the evidence already on file,
so the Dec 14 evolve shift does not spend a developer and a committee on a mutant that cannot be a clean test.

## Candidate 1 — P1-02 `hi` 0.25 -> 0.35 (one-change mutant). DROPPED.
1. **It cannot be a separate test.** A one-change `hi` mutant keeps `lo` 0.06, so it quotes every 10-25c game
   P1-02 already quotes (same series, same window, same pull). Both bots join the same NO queue on the same
   `G:<game>` subject. The pod-level subject cap (`fund/sizing.py:6`, `MAX_SUBJECT_LOSS_FRAC` 1.5% in
   `fund/risk.py:34`) is shared, so the two bots compete for one budget, and on overlap games the mutant's fills
   are the parent's fills. Only the 26-35c games are new. A band-only sibling (lo 0.26, hi 0.35) changes two
   things and is not an evolution. The P1-07 m1 design rule ("the two bots never quote the same game",
   `strategies/p1_tail/p1_dog_ml_no_m1.py:4-6`) applies here too.
2. **The fair is wrong where the mutant adds games.** `fair = y * (1 - flb_m)` with `flb_m` 0.10
   (`p1_dog_ml_no_m1.py:137`, the same formula in the parent) books a 10%-of-price premium at every price. At a
   30c dog that is 3.0c of assumed edge. The evidence cited in the code (Moskowitz & Vasudevan) puts the lottery
   premium in the **biggest-underdog decile** (-22.6% vs -1.5% for favourites). A 26-35c NBA dog is a moderate
   underdog, where the slope is weakest (noted 12-11 05:05). So the mutant's edge-at-fill would be overstated
   exactly on the games it adds. That bias is built into the one change.
3. **Mandate.** A 30-35c side is not a longshot. P1's mandate is NO on overpriced longshots.
4. **Supply gain is small and untestable.** The funnel says +6 games over ~10 days. With no fair calibrated to
   that band, there is no kill condition that could fire inside 21 days.
- **Re-open only as a new idea** with its own band-specific `flb_m` evidence (26-35c outcomes or a cited
  decile table), seated with `lo` >= 0.26 so it never overlaps P1-02. Not through evolution.

## Candidate 2 — P1-07 one-change mutant. NO MUTANT on Monday unless the longcode monitor fires.
- Every in-block change except `series` (lo/hi/flb_m/haircut/min_edge/max_lead_h/pull_min/max_spread/min_qty/
  kelly/fade_move) leaves the mutant quoting the parent's games, so point 1 applies. The parent is the pod's only
  bot with a real sample (16 settled).
- `series` alternatives are exhausted. NCAAF bowls give 9 in-band games through Jan 2 (no verdict, 12-11 07:50).
  NBA/NFL is P1-02's list. NHL, MLB, soccer, tennis and MMA are excluded by the idea (tie legs, no FLB evidence).
- `_CODE` (the long-code fix) is outside the EVOLVE-BLOCK (12-11 14:20). The monitor stays: re-run
  `p1_07_longcode.py` Monday. If >= 2 quotable games were lost that week, the developer writes the fail-closed
  skip counter plus the widened code as a **retire-and-replace**, not a parallel mutant.
- **Monday evolve shift for P1, pre-registered:** (a) re-run `p1_07_longcode.py`; (b) if it does not fire, log
  "evolution: no clean one-change candidate" in decisions.jsonl and spend the shift's job elsewhere.

## Book check this shift (live public `get_market`, 15:51Z)
- P1-07 **MVSU** NO 33 @ 0.75 (filled 12:03Z, dog 25c, fair 0.225). Now YES 30/31, NO bid 69c, 7,083 contracts
  traded in 24 h, exp 21:00Z. The dog is 6c higher after our fill. The `fade_move` freeze (2c) applies, so there
  are no adds on this game. Worst case $24.75 (0.025% of pod capital). This is the fill-selection pattern measured
  12-11 12:05 (selection exists at the fill). It counts toward the CLV monitor at tip, not as an outcome.
- P1-07 **USM** NO 15 @ 0.75 (14:50Z). Now YES 23/25. Unchanged.
- **P1-05:** after the 15:00Z res gate it rests BB-QUAN 12 @ 85, BB-TARI 5 @ 88, KMX-SIER 5 @ 81 and NKE-DTC 7 @ 80
  (ledger tick 135). The 12-11 09:30 funnel projection is confirmed, plus KMX-SIER. COST CANN/CHUR/GOLD settled
  NO at 15:22Z (+$5.84), so the COST + CIEN record is 0/4 YES. The P1-05 watch rule did not fire.
