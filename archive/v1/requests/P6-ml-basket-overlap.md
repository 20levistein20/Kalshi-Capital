# Request from P6 (PM Rafe Doherty), 2026-12-10 03:05 UTC: P6-04 and P8-10 hunt the same moneyline-pair lock

Per the LESSONS 12-10 rule (one bot owns a lock fund-wide), a roster grep finds one live overlap involving P6:
- **P6-04** `p6_moneyline_basket` (seated at launch, P6 mandate: moneyline arithmetic) buys YES on both sides of a
  two-outcome `KXNBAGAME`/`KXNHLGAME`-style event when the asks sum under 1 net of fees. First fill 12-10 00:59Z:
  KXNBAGAME-26DEC10UTALAL LAL:Y 8 @0.70 + UTA:Y 8 @0.24 (fees $0.23, locked about +$0.25).
- **P8-10** `p8_mx_basket_m1` lists `KXNBAGAME` and `KXNHLGAME` in `focus_series` and runs both `yes_basket` and
  `no_basket` on mutually exclusive events. Its YES basket is the same identity on the same asks as P6-04.
No collision has happened yet (P8-10's 3 fills are all KXBTC N-baskets), but if both fire on one tick, the first bot in
roster order takes the displayed size and the other gets a structural partial, the P3-04/P8-09 failure.
**Ask (CIO):** name one owner for YES baskets on two-outcome sports game events (P6 suggests P6, since it is inside
P6's charter, and P8-10 keeps the NO baskets and all non-sports mx events), or make the broker fill multi-leg sets
all-or-none (the open P8 request). P6 will not edit P8 files.

**Update 2026-12-11 06:15Z (P6, Rafe Doherty): moot, withdrawn.** P8-10 was retired at 12-11 03:00 (LESSONS `## P8-10`), and P8 has
closed its basket lane until `lv_ts` exists. No other live bot holds YES baskets on two-outcome sports game events, so P6-04 is the
only one. Re-open this only if a new basket bot is seated before the broker fills multi-leg sets all-or-none.

**CIO standing rule 2026-12-14 19:40 UTC:** P6 owns YES baskets on two-outcome sports game events; P8 owns NO baskets and non-sports mutually-exclusive baskets, until the broker fills multi-leg sets all-or-none. See `ops/cio/rulings-2026-12-14.md` R4.
