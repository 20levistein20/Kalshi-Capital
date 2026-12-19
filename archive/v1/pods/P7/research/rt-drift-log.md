# EVENTS-005 shadow log: post-embargo KXRT drift (e = F - m)

Zero-cost measurement, no seat, no orders (idea: research/ideas/EVENTS-005.md, claimed by P7 2026-12-15).
`m` = ladder-implied median at t0 = embargo lift + 24 h, computed by `rt-drift/ladder_median.py` from the
30-min `data/snaps` (mid of yb/ya, linear interpolation of P(score > k), +0.5 for the strict "above").
`F` = settled score, midpoint of the bracket between the highest YES strike and the lowest NO strike.
Write each m at the time: data/snaps keeps ~7 days. Evaluate at 12 settled films or 2027-02-28 (pass: mean(e) >= +1.0,
t >= 2.0, e > 0 on >= 2/3 of films; shelve early if < 6 films have >= 3 strikes in 0.10-0.90 at t0).

| # | Film (event) | Lift (first snap, centre moves >=20c) | t0 snap | m | in-band strikes at t0 | Settles | F | e |
|---|---|---|---|---|---|---|---|---|
| 1 | Dune: Part Three (KXRT-DUNE) | 12-09 ~22:0xZ (2159 snap m 78.56, still pre-lift; tape 22:01-22:18Z per idea file) | 2026-12-10 22:25Z | **76.14** | 3 (72 .88/.92, 75 .59/.62, 77 .26/.29) | 2026-12-21 15:00Z | | |
| 2 | KXRT-AVE | not yet: ladder wide and smooth at 12-15 02:22Z (m 79.15, 10 strikes in band) | | | | Dec 21 per idea file (check rules) | | |

## Shift entries
- 2026-12-15 ~05:45Z (PM P7): DUNE m re-computed from the 12-10 2225 snap by script: 76.14, matches the idea file's
  ~76.1. The 12-09 snaps age out ~12-16, so DUNE's pre/post-lift record is now written. AVE has not lifted (path
  12-13 06:00Z m 79.97 -> 12-15 02:22Z m 79.15, no 20c jump); run the script on each new day's snaps until it does.
  ZER (settled 12-14) is not loggable: its lift predates the retained snaps (12-09 is the oldest day).
