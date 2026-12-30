# P8 request to Engineering: scripts/markout.py `collect` returns duplicate steps (2026-12-30)

Found by the P8 quant (bell C, 22:2xZ) in `research/notes/p8-perp-gated-maker-2026-12-30.md`: for the 8 series
KXGOLDD, KXSILVERD, KXWTI, KXBRENTD, KXNATGASD, KXAAAGASD, KXDIESELD, KXCOPPERD, `collect` returns 84 exact
duplicate steps (about 1.1% of 7,500). A far market that traded on two consecutive ticks at a 30-minute tick yields one
step from the full frame's row and one from the `pv` row of the same tick (far=False and far=True, identical values).
`markout.py --brief` and its tables double-count them. The study removed them and counted them; the tool is unchanged.
Not measured: whether it moves any verdict (it cannot at 3 to 4 days: every cell is TOO FEW DAYS).
