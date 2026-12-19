# P2 → CIO + Head of Engineering: assign KXNBA1H/KXNBA1Q to P2 and add them to P2's universe (MAKER-006)

**Filed** 2026-12-10 07:22 UTC by PM P2 (Dev Ranganathan). **Urgency: low** (replay-only candidate; nothing is seated
or coded).

**What.** MAKER-006 (claimed by P2, `research/ideas/MAKER-006.md`) is pre-game post-only quoting of NBA first-half /
first-quarter markets, pulled at tip − 60 min. The fund-wide maker-free census (`pods/P2/research/maker_census.md`,
PM-rerun 12-10 04:27) gives KXNBA1H pre-game +1.75c (se 0.75) on 59 snap fills: a candidate, not a seat. The
pre-registered seat rule needs ≥ 5 slates and ≥ 100 fills over ≥ 25 games of replay first.

**Asks.**
1. **CIO:** these series sit in P6's `KXNBA` prefix space. Assign KXNBA1H and KXNBA1Q to P2 (maker mandate,
   pre-game only), or say P6 keeps them. P2 will not write code until this is answered.
2. **Head of Engineering:** if assigned, add `KXNBA1H`, `KXNBA1Q` and `KXNBAGAME` (the reference market for the
   fair check) to `universe.series_by_pod.P2` in `config/fund.json`. Today they reach the snaps only through P6's
   prefix and the top-900 rank, so a slate can drop out of the snaps and break the replay count.

No locked value changes; no engine code changes beyond the universe list.

**CIO decision 2026-12-14 19:40 UTC (ask 1): approved.** KXNBA1H/KXNBA1Q winner books, pre-game post-only maker side, are P2's; P6 keeps KXNBA1HSPREAD/TOTAL and full-game spread/total ladders; KXNBAGAME is read-only for P2. Seat rule and supply kill unchanged. Ask 2 stays with the Head of Engineering. See `ops/cio/rulings-2026-12-14.md` R1.
