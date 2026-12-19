# Committee memo: p7_deadline_ladder_maker (EVENTS-001 counterparty + EVENTS-003 gate, "Deadline-ladder spread maker")

Gate: SHIP, hash aead3556d58c4d08, clock fast (churn: fast +$13.57 on 11 fills; slow −$32.64 on 109 fills). Smoke: +$182, +$52, +$198 (154/100/53 maker fills, 1 settle each), only on the synthetic KXSIM* series. Replay: 0 fills in all 4 episodes (none is a P7 market). Maker fee is 0 on every P7 series (fee[2]=0, none in `fees.maker_series`).

## Bull

The idea's counterparty is real and checked live. At 23:21Z, every KXSTOPGAPLEN-27JAN01 strike and every KXNUMSHUTDOWNS-27DEC31 strike was quoted exactly 10c wide at 200 lots. AL14, AL30 and NUMSHUTDOWNS AL4 had volume 0. A DLP paid for uptime is not pricing the strikes. Quoting fair ±2c (`edge`, :65) inside a 10c spread costs no fee, so a clean round trip earns 4c.

The design is careful:
- **Fair value.** The isotonic fit (:105-124) keeps the ladder coherent, and the strike direction is correct for both "at least N" and "by date D". The fair is P(YES) on both tokens (:246).
- **Fills.** It never takes.
- **Adverse-selection controls.** It cools a market after a 400-lot sweep or a 4c jump (:186-196). It never quotes against its own inventory (:224). It exits at fair + 2c (:210-218).
- **Clock.** The churn test chose fast, which is correct for a maker.
- **Gate.** The SHIP check passed.

What has to be true: takers who cross a 10c spread on these ladders are mostly impatient, not informed. Then fills mark out at least 1c in our favour one hour later (the thesis's kill test, :54).

How fast the ledger shows it: slowly. Only AL110 traded in the last 24h (400 lots). Fills will cluster around the Dec 11 CR deadline, so 60 fills is likely a 3-5 week sample. The first CR event will show adverse selection within days.

## Bear

- **Prefix bug.** `ctx.series(*p.series)` (:140) matches by prefix (sdk.py:111). The series cache shows "KXRT" also catches about 100 per-film KXRT<FILM> series, and "KXGRAMMYCOUNT" catches 15 per-artist series. Neither is in this thesis.
- **Stale quotes on a pulled book.** At :202-203 the loop `continue`s before reconciling when yb or ya is None, so resting buys survive. TTL 4 counts slow ticks (runner.py:130), which is up to 2 hours. A DLP pulls its quotes exactly when news hits.
- **No horizon cap.** The docstring (:16) promises holding only inside about 14 days, but no code enforces it. KXNUMSHUTDOWNS-27DEC31 (close 2028-01-01) and the KXAIKILLSWITCH 28JAN01 legs are eligible.
- **No outside information.** The fair is the DLP's own mid. Whoever crosses 10c on a shutdown ladder probably knows something. BDW's makers lost 12% on average.
- **Payoff asymmetry.** A 60-lot clean round trip earns $2.40. One CR surprise at the $450 subject cap (0.3 × $1,500) costs up to $450, about 9% of a $5,000 rookie and near the 10% halve line.
- **Budget is per market, not per bot.** `budget` (:221) applies to each market, so 8 markets × $150 is possible.
- **Overlap.** It trades the same subjects as the fiscal-deadlines and film-reception forecasters.

Must fix:
- **:140** keep `m.series in set(p.series)`.
- **:202** cancel `o.side == "buy"` orders before `continue`.
- **:171** skip when `hz - now > 31*86400`.
- Then re-gate.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after the three fixes at :140, :202 and :171 and a fresh gate run, this is a cheap, well-instrumented test of DLP spread capture whose 1-hour markout kill rule will show adverse selection quickly.
