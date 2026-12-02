# Committee memo: p8_newlist_maker (NEWLIST-001, New-listing ladder maker)

Gate: SHIP, hash 264f07be016a37ec (matches), clock fast. Smoke 170/160/178 maker fills, P&L +46.62 / -172.19 / -46.45. Averaging-down rejects 37/50/68 on U:ETH and U:SPX. Churn: fast -94.64 vs slow -70.13. One-tick probe on the 03:13Z ledger snapshot: 16 post-only quotes, all on KXINXU/KXNASDAQ100U (e.g. KXINXU-26DEC02H1000-T7394.9999, YES 0.41 / NO 0.55 around a fair of 0.43).

## Bull
Template quoting at listing is real. The CFTC DLP filing describes it, and KXSTOPGAPLEN and KXNUMSHUTDOWNS were quoted 10c wide at 200 lots on every strike.

The bot's safeguards:
- The fair is a linear interpolation between traded neighbours. It never extrapolates, never spans a gap wider than 25c, and never uses a non-monotone pair (:132-139).
- Quotes sit inside the band with the maker fee priced in (:164-168).
- Unchanged quotes are kept, so queue priority survives (:173-178).
- A market pauses after a big print or a 5c jump in fair (:145-152), and inventory is capped.
- `fair` is P(YES) on both sides.

Newly listed markets are explicitly in P8's mandate.

What would have to be true: takers in newly listed, template-quoted strikes are uninformed. Then 60 fills at +1c markout would arrive within 30 days.

## Bear
1. **The scope does not match the mechanism.** any_series=True (:52) together with `m.new or vol == 0` (:128) admits every hourly and daily crypto and index ladder, because they are all under 24 h old. In the live probe all 16 quotes were on KXINXU/KXNASDAQ100U: P3's mandate, HFT-quoted books, not LP templates. The smoke losses and the 37-68 averaging-down rejects come from U:ETH and U:SPX.
2. **It can interpolate across teams.** :118 groups by (event, subject), and both teams' KXNBASPREAD/KXNFLSPREAD strikes share the subject G:<game> (fund/subjects.py:160). A newly listed spread strike can therefore be interpolated between the other team's strikes. P2's twin was advised DO NOT SEAT for this (pods/P2/committee/p2_newlist_inside.md).
3. **No game-start cutoff.** Only the horizon applies (:22-24), so new sports strikes are quoted in-play.
4. **Interpolation error.** Linear interpolation in strike against a curved CDF, with neighbours up to 25c apart (:56), can be off by several cents. That is the same size as min_edge, 1.5c (:55).
5. **Overlap.** It overlaps p2_newlist_inside and P3's bots on KXINXU.

Committee view: DO NOT SEAT — as written it quotes P3's index ladders and can interpolate across teams; after the small fix (any_series False at :52, and trim the list at :49-51 to non-sports ladders with no underlying: KXNUMSHUTDOWNS, KXSTOPGAPLEN, KXAAAGASW, KXAAAGASM, KXFED, KXCPI, KXPAYROLLS, KXU3) the view becomes SEAT AT REDUCED ALLOCATION ($5,000).
