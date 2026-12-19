# Committee memo: p2_newlist_inside (NEWLIST-001, New-listing inside quoter)

Gate: SHIP, hash 7b5bb93351b4b2f0 (matches), clock fast. Smoke 37/85/73 fills, P&L -37.73 / -75.97 / +1.73, with averaging-down rejects on U:BTC and U:ETH. Replay: 0 fills. Churn: fast +344.86 vs slow -15.93.

## Bull
NEWLIST-001 is in P2's charter. Fixed-width, presence-paid LP templates are real: the CFTC filing describes uptime-paid DLP quoting, and KXSTOPGAPLEN and KXNUMSHUTDOWNS were 10c wide at 200 lots on every strike. A sibling-interpolated fair placed 1-3c inside such a template should earn spread, and TimeSeek finds markets weakest early in their life. The maker leg will not extrapolate (line 103) and will not interpolate across a 20c cliff (line 107). If the scope were limited to genuinely new strikes in LP-template series, about 60 maker fills at a markout of +1c or more would show up within 30 days.

## Bear
1. The taker "arb" repeats the -4.3% lesson. ladder() (lines 74-89) groups strikes by event and direction only, never by player or team. A props event holds every player, and a spread event holds both teams. arb() (lines 111-134, called at lines 169-170) therefore pairs different entities and treats unrelated strikes as a monotone violation.
   - I ran one tick on the 23:08Z live snapshot, marking markets opened within the last 24h as `new` (the adapter does this live: engine/adapters/kalshi.py:113). It sent 392 taker orders, all cross-entity. Examples: KXNBAAST ...UTAKGEORGE3-10 YES paired with ...UTAJNURKIC30-10 NO, and KXNBASPREAD ATL11 YES paired with MIA12 NO.
   - Those games were already in play. Each leg is its own subject, so nothing is hedged. This is the exact LESSONS.md item: "The monotone arb that paired different players' strikes lost 4.3%."
2. The scope does not match the mechanism. `m.new` (any market opened within 24h) together with `vol<=0` (line 160) covers every hourly crypto strike, every next-day weather ladder and every new game, not LP templates. Nothing limits it to a series or excludes `und` (P3's crypto domain). Nothing stops quoting once a game starts: the only check is end <= 14 days (lines 166-167). The smoke losses came from U:BTC and U:ETH.
3. Lines 180-181 rank by widest spread first, which picks the deadest books.
4. It duplicates p8_newlist_maker (same idea) and p8_ladder_order (the identity taker). Taking is not "post-only quotes". Both bots would fill paper orders from the same prints.

The fix is not small. It needs entity-level grouping by parsing the ticker entity (sdk exports only subject_key, and subject_key merges both teams' spreads), a series whitelist, removal of the arb, and a new gate run.

Committee view: DO NOT SEAT — the identity arb pairs different players and teams (lines 74-89 and 111-134), repeating the -4.3% monotone-arb lesson; verified at 392 unhedged taker legs on one live tick.
