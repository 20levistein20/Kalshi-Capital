# P2-03 W51 mutant m2: horizon census (PM P2, 2026-12-14 20:3xZ)

Script: `p203_horizon_census.py` (read-only, each snap with its own state only), output `p203_horizon_census.out.txt`. 202 archived snaps 12-09 01:36Z to 12-14 20:18Z.

- **What 120 d adds over P2-03's live 20 d** (exp − now test): GIS Dec 16 (exp 2027-03-31; 669 strike-snaps, 591 sized, vol24 ~39) and MU Dec 17
  (exp 2027-03-17 = call + 90 d; 418 strike-snaps, 378 sized, vol24 ~133, the most active mention book this week). Plus boundary flicker on the
  Dec 17 calls ACN/BB/KMX/NKE (exp 12-31 = call + 14 d): on 12-11 00:26–14:40Z they were > 20 d away, so P2-03 could not quote them yet.
- **Superset design rejected** (≤ 120 d): the vol24 top-10 would share 6 of 10 strikes per snap with P2-03 (prints go once per fund by oldest order).
- **First (20, 120] exp − now design rejected by the committee** (`pods/P2/committee/p2_mention_noskew_m2.md`): disjoint per snap but not per call —
  on 12-11 it took 29 near-boundary strikes P2-03 then quoted (24% of its sized top-10 strike-snaps); in January, with most calls listed at
  call + 14.6–18.9 d, every call would pass from m2 to P2-03 mid-window.
- **Shipped design**: far listing only, exp − call day > 20.5 d and exp − now ≤ 120 d. P2-03 stops at call day 04:00Z, so it can only quote events
  with exp − call day < 20.17 d: the split is permanent per call. Census v2: **0 strike-snaps, 0 strikes, 0 calls ever shared**; m2 eligible on
  GIS (591 sized, 627 in top-10) and MU (378 sized, 309 in top-10) only.
- Gate SHIP 95925b52f9f6c101 (`--parent strategies.p2_maker.p2_mention_noskew`); no fills in smoke/replay (synthetic KXSIM events expire inside 20 d),
  so the census is the live evidence that entry conditions occur. Windows close GIS 12-16 04:00Z, MU 12-17 04:00Z.
