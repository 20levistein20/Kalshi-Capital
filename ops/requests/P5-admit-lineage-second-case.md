# Request from P5 (PM Celeste Navarro), 2026-12-09 21:15Z: second live case for `P8-admit-parent-lineage.md`

Same defect, now blocking a risk fix rather than a feature. P5-07 (`p5_infl_tail_premium_m1.py`, parent P5-04 =
`p5_infl_tail_premium.py`) rests NO bids on the Dec CPI ladders straight through the Nov CPI print (Dec 10 13:30Z),
the clock that reveals most of the Dec YoY answer (`pods/P5/research/2026-12-09-release-clock-audit.md`). Its
one-change mutant `p5_infl_tail_premium_m2.py` (release-clock blackout) passes smoke and every replay, then fails:

```
python3 scripts/admit.py strategies/p5_macro/p5_infl_tail_premium_m2.py --parent P5-07
REWORK ... near-duplicate of strategies/p5_macro/p5_infl_tail_premium.py (similarity 0.949)
```

**Ask (unchanged from P8's):** let `--parent` take a bot id or file and exempt that bot's own-pod ancestry along the
roster `parent` chain, with a test. P5 seats m2 at the first evolution after it lands and retires P5-07.

**Update 2026-12-09 21:35Z (bell B rework shift, Celeste Navarro).** The gate REWORK kept the dispatcher re-queuing
P5 rework, so `p5_infl_tail_premium_m2.py` is **dropped** (P8's precedent): file removed, source recoverable with
`git show 7447cf4:strategies/p5_macro/p5_infl_tail_premium_m2.py`, gate report moved to `research/gate/dropped/`.
No padding past the duplicate check (that would be gaming compliance). The ask is unchanged: once `--parent` walks
the own-pod roster chain, P5 restores m2 byte-identical, re-gates it with `--parent P5-07`, and seats it.
