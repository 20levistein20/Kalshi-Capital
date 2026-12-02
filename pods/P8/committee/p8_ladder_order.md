# Committee memo: p8_ladder_order (STRUCTARB-002, Monotone ladder ordering)

Gate: SHIP, hash b74e15a1901d69ce (matches), clock fast. Smoke 12/24/24 taker fills, P&L +20.68 / +16.74 / +11.77. Replay: 0 fills.

I probed one tick in a sandbox on the 03:13Z ledger snapshot. The bot logged 4 "order" pairs on KXNBASPREAD-26DEC01TORHOU with "net 58-70c". Each pair buys YES TOR2/TOR3/TOR5/TOR7 against NO HOU2/HOU3/HOU5/HOU7. In the probe the NO legs did not fill, only because the trimmed snapshot carries no NO-side sizes. Live, both legs would fill.

## Bull
The design is sound where the variable is genuinely one number:
- Three pairwise identities (inside, disjoint, cover), with open/closed ends read from strike fields (:29-59).
- Both legs go in the same tick, sized to 50% of displayed size and the risk share.
- Fees are computed at the actual size (:130), and legs under 3c are ignored.
- A trimmed pair is evened out on the next tick (:185-197).
- Each leg's fair is an identity-consistent P(YES).
- Per-player prop subjects (G:code|player) are correct.

For true one-variable ladders (KXFED, KXCPI, KXNUMSHUTDOWNS, KXSTOPGAPLEN, KXHIGH, game totals), a filled pair pays at least 1 in every outcome.

What would have to be true: sweeps leave stale neighbouring quotes, and at least 5 of them clear 1c net in 21 days. Pairs would then settle at +0.5c or better within 14 days.

## Bear
1. **It pairs opposite teams (must-fix).** :108 groups markets by (event, ctx.subject(m)). subject_key returns G:<game> for both teams' spread strikes, because a team code of 4 letters or fewer that sits inside the game code is dropped (fund/subjects.py:160). "HOU wins by over 1.5" and "TOR wins by over 1.5" both read as (1.5, ∞), so inside() (:41-45) calls them nested. The bot then buys YES TOR plus NO HOU, and if Houston covers, both legs lose. The probe above confirms it.

   The gate cannot stop this. fund/subjects.py:206-217 puts same-series numeric legs on one number line, so the pair looks hedged and is sized in full. This repeats the −4.3% lesson, and KXNFLSPREAD has the same flaw.
2. **It trades live games.** horizon_ok uses exp (:24-26), and the TOR-HOU game was live at the time of the probe.
3. **Paper re-take.** The owner check (:118-125) allows the same pair key again on every tick, and the paper broker never depletes displayed size.
4. **Scope.** any_series=True (:78) spreads it over P3 (KXBTCD/KXINXU), P5 macro and P6 sports. It duplicates p3_monotone_arb's within-event pairs.
5. **Naked legs.** A no-averaging-down reject on the second leg (fund/sizing.py:83-95) leaves the first leg naked until the next tick.

Committee view: DO NOT SEAT — it treats opposite teams' spread strikes as one monotone ladder (the −4.3% lesson), verified on a live tick; after the small fix (at :108 skip any ladder whose subject starts with "G:" and has no "|", or set any_series False and drop the sports series at :75-78) plus a held-pair skip at :125, the view becomes SEAT AT REDUCED ALLOCATION ($5,000).
