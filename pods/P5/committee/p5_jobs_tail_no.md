# Committee memo: p5_jobs_tail_no (LONGSHOT-003 macro leg, "Jobs & GDP tail NO maker")

Gate: SHIP, hash 54e3f55a035a77f2, clock fast. Smoke and replay: 0 fills ("never traded"), and no episode is a jobs market. Live check, 2026-12-01 23:23Z: KXPAYROLLS-26NOV closes 13:29Z Dec 4, inside 14 days. T200000 is at 8/9c (in band), and T175000 at 17/18c is out of band.

## Bull

- **The mechanism has the strongest evidence in the pod.** BDW report an Economics favourite-longshot slope of 0.034*** (N 24,405, verified in the Review). The ladders close before the 08:30 print, so a resting NO never faces the release.
- **It joins the touch** (p5_jobs_tail_no.py:99) instead of sitting behind it.
- **It pulls quotes 10 minutes before to 30 minutes after ADP and claims** (:43, :132-149). The ET/DST arithmetic is correct.
- **It stops quoting 12 hours before close** (:93, :120-123).
- **It freezes on a 4c adverse move and never raises its bid** (:89-91, :100-101).
- **`fair` is P(YES)** (:102).
- **Series are matched exactly** (:69).
- **The fee arithmetic checks out.** On T200000 today: NO bid 0.91, maker fee 0.16c, fair 0.072, net 1.6c per contract on the planning overpricing of 20%.
- **What would have to be true:** tail YES settles below its price, z ≥ 0 over 150 fills.
- **How fast the ledger shows it:** the first fills settle Dec 4.

## Bear

- **It duplicates another pod's bot.** The idea is LONGSHOT-003, `mandate: P1`. P1's p1_macro_tail_no trades a strict superset of these series (KXPAYROLLS/KXU3/KXJOBREVISIONS/KXGDP plus CPI and Fed; p1_macro_tail_no.py:45-46) with the same band, the same 20% overpricing, the same blackouts and the same 25-lot minimum. P1's committee already advised seating it. Seating both doubles the fund's short position on strong-payrolls tails, adds no information, and splits one kill-test across two ledgers.
- **The book is one-directional.** On "greater" ladders the 4-15c strikes are all upside surprises. They are correlated with infl_tail_premium's hot-CPI tails in the same December week.
- **The edge is assumed, not shown.** The planning overpricing `over` = 0.20 (:39) is itself the edge filter (:102-104). Every in-band strike passes.
- **The self-caps leak (bug).** `spent_*` count positions only (:71-77), so resting quotes kept from earlier ticks (:106-108) are ignored by `cap_g` (:110). The engine's pod gate still binds.
- **Payoff is tiny against the loss.** The Rookie market cap is $25 (:82), so about 27 contracts at 91c. One tail hit costs about $25 against about $0.44 expected per fill. Any reduced allocation is below `min_qty` 25 (:47), so the bot never trades.
- **The idle rule:** after Dec 4 nothing is quotable until the January report enters the 14-day window (:42) on about Dec 25. The bot is retired about Dec 9.

Committee view: DO NOT SEAT — it is a parameter-for-parameter copy of P1's LONGSHOT-003 bot (p1_macro_tail_no), outside P5's own idea set; if P1 declines its bot, seat this one at $10,000 (reduced allocation blocks min_qty) after counting resting buys in spent_* at :71-77.
