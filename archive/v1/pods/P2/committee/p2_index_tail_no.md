# Committee memo: p2_index_tail_no (LONGSHOT-001 mechanism, "Index threshold tail maker")

Gate: SHIP, hash df7979f627a031b0 (matches), clock fast. Smoke, replay and churn: 0 fills; warning "never traded". On the 23:08Z book the bot posts nothing, but that snapshot is outside cash hours.

## Bull
- **Same mechanism as the crypto bot, on maker-free series.** KXINXU and KXNASDAQ100U are `quadratic`. BDW's Financials slope is 0.032***.
- **No outside model.** There is no index feed, so the level comes from the ladder's own tight rungs (:59-71). The log-linear neighbour veto keeps a quote off any tail that its neighbours say is not rich (:74-86, :207-209). The "model moves to Kalshi" lesson does not bite.
- **Careful guards.**
  - Cash hours only, with correct ET and DST (:37-47, :142-143).
  - A 15-minute stop before each hourly close.
  - Pulls on a level jump and on a move toward a strike (:166-170, :201-202).
  - An exact worst case per subject and per index (:217-241).
  - `fair` is P(YES) (:215).
- **Settles the same day.**

What would have to be true: during regular trading hours the near-money rungs tighten to 4c or less, and traded tail rungs to 2c or less, with takers lifting the tails. How fast: if so, fills and settlements show within days.

## Bear
1. **The flow it sells to is not there.**
   - Live KXINXU-26DEC02H1600 at 04:19Z: 13 strikes have a YES ask of 3-12c, and 11 of them have lifetime volume 0 (T7459 traded 40, T7519 traded 1).
   - Near-money spreads are 4-12c.
   - Line :185 needs vol > 0 and a spread of 2c or less, and :63 needs two rungs at 4c or less straddling 0.5. No rung qualifies.
   - CRYPTOVOL-004 (VERIFIED) found 30-50c near-money spreads and zero 24h volume. The fund's 23:08Z snapshot has 0 of 3,290 index rungs at 4c or less.
2. **The idle rule.** If the books never tighten, it posts nothing and is retired after 5 days. The gate never saw it trade.
3. **Adverse selection with no feed.** On a thin ladder the takers watch index futures (CRYPTOVOL-004 risks). The "level" is the same thin ladder being picked off, and unlike the crypto bot there is no outside price to guard with.
4. **No holiday calendar** (:142-143). Dec 24 (13:00 ET close) and Dec 25 count as sessions.
5. **Overlap.** It shares the underlying with P3's KXINX/KXNASDAQ100 mandate.

Both reads were off-hours; regular-hours books are unverified.

Committee view: DO NOT SEAT — the taker flow the mechanism needs is absent (lifetime volume 0 on 11 of 13 tail strikes, no rung meets :63 or :185); reconsider only if one cash-hours read (around 15:00Z) shows at least two anchor rungs at 4c or less and three traded tail rungs at 2c or less.
