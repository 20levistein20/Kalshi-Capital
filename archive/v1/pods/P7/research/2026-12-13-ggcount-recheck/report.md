# EVENTS-006 recheck: KXGGCOUNT vs KXGGWINNER, 2026-12-13 11:10-11:19Z (44 h after check 1)
Written by a P7 researcher subagent (the harness blocked its file write; the PM saved the text unchanged). The PM re-pulled the ODY-3 book at ~11:21Z: YES bid .59x5 (.58x200), NO bid .34 -> .59/.66, matches.

**Verdict: the kill rule is NOT met.** The gap is wider than on 12-11 and is at least 3c on AAS-1, ODY-3, ODY-4 and WHN-2. The side to take is **NO**. Size is thin: a 5-lot at the touch, then the 200-lot DLP 1-4c behind it.

| Strike | YES bid / ask | NO ask × size (next level) | Implied (indep.) | Comonotone / legs@ask | NO edge after fee, touch / 200-lot |
|---|---|---|---|---|---|
| ODY-3 | .59 / .66 | .41×5 (.42×200) | .450 (12-11: .485) | .388 / .542 | **+12.2 / +11.3c** |
| WHN-2 | .56 / .62 | .44×5 (.48×200) | .438 (.483) | .354 / .499 | **+10.4 / +6.4c** |
| AAS-1 | .38 / .46 | .62×5 (.63×300) | .329 (.360) | .193 / .414 | +3.3 / +2.4c |
| ODY-4 | .30 / .39 | .70×5 (.71×200) | .164 | .290 / .233 | +12.0 / +11.2c (comonotone −1.4c) |

- **Robust:** ODY-3 and WHN-2. Every positive-dependence fair (copula ρ≤0.5, comonotone) only adds edge on these two. With all legs at the YES ask, ODY-3 still shows +3.0c (5-lot) / +2.1c (200-lot) and WHN-2 +4.3c / +0.3c.
- **Fragile:** ODY-4, ODY-5 and WHN-3. These are high strikes, where positive dependence *raises* P(≥k), so EVENTS-006's "independence is conservative" does not hold for them. AAS-1 clears 3c only for 5 contracts.
- **Not one-directional:** INV-1 and INV-2 (The Invite) price YES 7-10c *below* their legs. The Screenplay INV leg jumped from .21/.24 to .39/.45 and the ladder did not follow. POS-1 and OBS-1 are also cheap. The ladders look stale, not systematically rich.
- vol24 is 0 on all three EVENTS-006 strikes.

**What counts (get_market, verbatim):** "If The Odyssey has had at least 3 wins in nominated categories…" and "When the nominee is a project, an individual award for work on that project counts as a win for the project." Acting, director, score and song wins count. Every ladder length equals the film's category count.

**Mapping:** person and song legs name no film. They were mapped from the ABC7 full nominee list (https://abc7.com/story/2027-golden-globes-every-nominee-film-television-podcast/20127867/, stored copy dated 12-12). The KUOW list used on 12-11 was blocked this run.

**decisions.jsonl:15** (P7-05, 2026-12-09 18:19Z) recorded "ladders match their legs" with no method and no numbers. Its only figure is a single-leg sanity check (WHN-1 vs Malkovich), and today's WHN-1 (.91/.97 vs .907) agrees with it. It was a forecaster dead-zone screen, not a Poisson-binomial, so it does not contradict this check.

Files: `ggcount_recheck.py`, `ggcount_recheck_out.txt`, `legs_raw.txt`, `books_raw.txt`, and the `prior_*` copies.
