# Committee memo: p2_altline_band (SPORTS-003, Alt-line band maker)

Gate: SHIP, hash dbfb26f40f752ea8 (matches), clock fast. Smoke 1/10/2 fills, P&L -2.70 / +9.30 / -6.30. Replay: 0 fills.

## Bull
The quotes are confined to same-game arithmetic. The band lo_k = next-higher rung's bid and hi_k = min(next-lower rung's ask, moneyline ask), so the bot never expresses a view, and the bands are per team ladder, which respects the -4.3% lesson. Alt rungs are thin and 2-4c wide (TOR9 0.14/0.16 with lifetime volume 5.7). One-sided inventory only gets the reducing quote, and an anchor move of 3c or more pulls the game. If alt-line takers are uninformed, a 2c+ round trip with 0 fees is possible. The ledger would need 150 fills, which at 0-50 fills per slate is about 1-2 weeks.

## Bear
1. It quotes after tip-off. The cutoff is exp - (GAME_HOURS + 15 min) (lines 29 and 91-94). Live Kalshi exp is scheduled start + 3h:
   - KXNBAGAME-26DEC02NYKMIL: close 12-05 01:00Z, which is start + 48h, so start is 12-03 01:00Z, and exp is 12-03 04:00Z.
   - KXNCAAMBGAME-26DEC01CLMBSJU: start 23:30Z, exp 02:30Z.
   So NBA quotes run until 15 minutes after tip and NCAAMB until 30 minutes after; NHL (2.5h) gives the same result as NBA. In-play books move faster than a 2-minute tick, so resting quotes become free options, which is the failure the idea warned about. P6's twin uses exp_after_start_h = 3.0 and close - 48h (p6_altline_band_maker.py:42-50, 75), which is the correct version.
2. The mechanism is mostly absent. On live GET /series, KXNBASPREAD, KXNBATOTAL, KXNCAAMBSPREAD, KXNCAAMBTOTAL, KXNFLSPREAD and KXNFLTOTAL are all `quadratic_with_maker_fees`, so line 139 skips them. Only KXNHLSPREAD and KXNHLTOTAL are maker-free: 6 live markets in the 23:08Z snapshot. The idea's premise that "KXNBASPREAD/KXNBATOTAL are not on the maker-fee list" is wrong live.
3. Mandate. SPORTS-003 is P6's mandate, and the docstring says "overlap with P6". It shares the game subject (G:<code>) with P6's bot and the paper broker gives both the same prints (engine/broker.py:322-367).
4. Strike lines are mixed: line 43 uses the strike floor (8.5) when present and the ticker digit (9) otherwise. That only affects ordering, but w at line 144 can be skewed when the two sources are mixed.

Small fix: at line 94, use start = m.close - 48*3600 when m.close - m.exp >= 86400 (otherwise exp - 3h), and return start - buffer_min*60. Even fixed, the bot would quote only NHL rungs that P6 already covers.

Committee view: DO NOT SEAT — it quotes into live games (cutoff bug, lines 29 and 94), its maker-free scope is about 6 NHL rungs, and the idea belongs to P6, whose p6_altline_band_maker gets the cutoff right.
