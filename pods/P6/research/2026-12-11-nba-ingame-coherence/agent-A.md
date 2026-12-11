# NBA in-game coherence check, 2026-12-11 01:50-01:53Z (agent B)

Pod P6 (Sports structure). This is a measurement only, on paper money. I used only the public read tool `get_event_odds`
(limit 50). No orders, no account tools. Method copied from `../2026-12-10-ingame-coherence/README.md`.

Games: INDWAS (Indiana v Washington), NYKCHA (New York v Charlotte), NOPBKN (New Orleans v Brooklyn), PORDAL (Portland
v Dallas), all Dec 10 slate, all live. Each game has 3 events: `KXNBAGAME-26DEC10<G>` (2 markets),
`KXNBASPREAD-26DEC10<G>` (33 markets), `KXNBATOTAL-26DEC10<G>` (29-30 markets). Every read returned
`more_available=false`, so no cursor was needed. Every market was `status=active` with an empty `result` on every pass.
No game finished, so none was dropped.

## Headline

| | Pass 1 + Pass 2 (as asked) | Including extra Pass 3 |
|---|---:|---:|
| Trade checks (all legs displayed) | **5,468** | 8,174 |
| Net > 0 (fee-net, displayed size) | **0** | 0 |
| Gross > 0 (before fees) | **2** (both INDWAS pass 1, and both legs of the same skewed read, see below) | 2 |
| Gross = 0 | 1 (dust: 0.01 contract) | 1 |
| Best gross | **+1c/ct**: INDWAS p1, NO IND>1.5 @0.46 + NO ML WAS @0.53 | same |
| Best net | **-1.21c/ct**: tail-rung pairs at 0.02 + 0.99 (e.g. NOPBKN F3, q=100) | same |
| Persisted across passes | **Nothing.** The only gross>=0 keys in any pass were gone on the next read | same |

**Answer: no fee-net, displayed-size taker arbitrage existed in any of the 4 live NBA games on any pass.** The NBA
count is 0 of 5,468 net>0 for passes 1-2, and 0 of 8,174 with pass 3 included. This matches the soccer result of 0 of 1,188.

**The one gross>0 case is most likely a read-timing artifact, not a real violation.**
- In INDWAS pass 1, the moneyline was read at 01:50:51.75Z. The spread ladder was read 6.06 s later, at 01:50:57.81Z.
- At that moment the moneyline was moving fast. IND's YES ask went 0.53 → 0.60 by 01:51:34Z and 0.62 by 01:53:10Z.
- The spread read showed IND>1.5 bid 0.54, above the older ML IND bid of 0.52 (a bid-side inversion across events).
- This produced the only positive gross on any pass: F5, NO(IND by >1.5) @0.46 sz 277.12 + NO(WAS wins) @0.53
  sz 252.17. The ask sum was 0.99 and q=100, so gross = +$1.00.
- Fees were 0.07·100·0.46·0.54 = 1.7388 → $1.74 and 0.07·100·0.53·0.47 = 1.7437 → $1.75, so $3.49 in total.
  **Net = -$2.49 (-2.49c/ct).**
- The same pair under F4b (YES ML IND @0.53 + NO IND>1.5 @0.46) is also +1c gross. The ML IND ask showed only
  **0.43 contracts**, so q=0.43. The fees were $0.01+$0.01 against a gross of $0.0043, giving a net of -$0.0157.
- On the next read 32-43 s later, both pairs were back to -3c gross.

## Fetch times and gaps

The pass 2 gap came out at **32-43 s, not the minute or more the brief expected**. I read the events back to back, and
pass 2 started as soon as pass 1 had been saved. So I added **pass 3, which is 91-106 s after pass 2**. All three
passes are in the counts. The "as asked" column above is passes 1-2 only.

| game | event | pass 1 (Z) | pass 2 (Z) | pass 3 (Z) | p1→p2 s | p2→p3 s |
|---|---|---|---|---|---:|---:|
| INDWAS | GAME | 01:50:51.753 | 01:51:34.512 | 01:53:10.488 | 42.8 | 96.0 |
| INDWAS | SPREAD | 01:50:57.813 | 01:51:29.933 | 01:53:10.456 | 32.1 | 100.5 |
| INDWAS | TOTAL | 01:50:57.766 | 01:51:29.927 | 01:53:10.575 | 32.2 | 100.6 |
| NYKCHA | GAME | 01:50:57.798 | 01:51:29.947 | 01:53:15.570 | 32.1 | 105.6 |
| NYKCHA | SPREAD | 01:50:57.784 | 01:51:29.925 | 01:53:15.529 | 32.1 | 105.6 |
| NYKCHA | TOTAL | 01:50:57.796 | 01:51:29.937 | 01:53:15.544 | 32.1 | 105.6 |
| NOPBKN | GAME | 01:50:57.792 | 01:51:34.536 | 01:53:15.521 | 36.7 | 101.0 |
| NOPBKN | SPREAD | 01:51:02.522 | 01:51:34.535 | 01:53:15.499 | 32.0 | 101.0 |
| NOPBKN | TOTAL | 01:51:02.791 | 01:51:34.555 | 01:53:15.542 | 31.8 | 101.0 |
| PORDAL | GAME | 01:51:02.644 | 01:51:39.135 | 01:53:10.454 | 36.5 | 91.3 |
| PORDAL | SPREAD | 01:51:02.656 | 01:51:38.920 | 01:53:10.457 | 36.3 | 91.5 |
| PORDAL | TOTAL | 01:51:03.030 | 01:51:39.001 | 01:53:10.492 | 36.0 | 91.5 |

Full fetched_at values (ns) are in `agent-B-raw.json`.
- **Skew between a game's three events within one pass:** INDWAS 6.06 s (p1) / 4.59 s (p2) / 0.12 s (p3). NOPBKN 5.0 s (p1) and 0.02-0.04 s after that.
  NYKCHA ≤0.04 s. PORDAL ≤0.39 s.
- **Why INDWAS skewed:** in p2 the INDWAS GAME call got **HTTP 429** on the first try. I retried it about 5 s later.

## Moneyline (yes_bid / yes_ask, sizes bid/ask)

| game | pass | team A | team B | YES ask sum | NO ask sum |
|---|---|---|---|---:|---:|
| INDWAS | 1 | IND 0.52/0.53 (202.36/**0.43**) | WAS 0.47/0.48 (252.17/2488.23) | 1.01 | 1.01 |
| INDWAS | 2 | IND 0.59/0.60 (16685.99/41177.73) | WAS 0.40/0.41 (27237.22/24265.38) | 1.01 | 1.01 |
| INDWAS | 3 | IND 0.61/0.62 (120812.49/195508.75) | WAS 0.38/0.39 (112090.42/267082.33) | 1.01 | 1.01 |
| NYKCHA | 1 | NYK 0.36/0.37 (37322.30/339843.34) | CHA 0.63/0.64 (142198.13/86496.16) | 1.01 | 1.01 |
| NYKCHA | 2 | NYK 0.36/0.37 (39501.35/344843.74) | CHA 0.63/0.64 (142110.67/85403.19) | 1.01 | 1.01 |
| NYKCHA | 3 | NYK 0.30/0.31 (101.84/**0.01**) | CHA 0.69/0.70 (**0.72**/29.67) | 1.01 | 1.01 |
| NOPBKN | 1 | NOP 0.52/0.53 (141827.79/328082.65) | BKN 0.47/0.48 (196296.28/272640.08) | 1.01 | 1.01 |
| NOPBKN | 2 | NOP 0.52/0.53 (141820.79/327451.38) | BKN 0.47/0.48 (196296.28/272352.61) | 1.01 | 1.01 |
| NOPBKN | 3 | NOP 0.52/0.53 (141820.79/334310.55) | BKN 0.47/0.48 (196257.64/272600.66) | 1.01 | 1.01 |
| PORDAL | 1 | POR 0.35/0.36 (73541.06/74513.36) | DAL 0.64/0.65 (51038.39/154581.95) | 1.01 | 1.01 |
| PORDAL | 2 | POR 0.35/0.36 (73684.61/72255.31) | DAL 0.64/0.65 (50997.55/203807.02) | 1.01 | 1.01 |
| PORDAL | 3 | POR 0.35/0.36 (67168.78/47989.57) | DAL 0.64/0.65 (36773.88/153912.85) | 1.01 | 1.01 |

Every moneyline was exactly 1 tick wide on every read: YES ask sum 1.01, NO ask sum 1.01. The F1/F2 net at q=100
ranged from -4.22c/ct to -4.50c/ct. For example, PORDAL F1 0.36+0.65 has fees 0.07·100·0.36·0.64 = 1.6128 → 1.62 and
0.07·100·0.65·0.35 = 1.5925 → 1.60, so net = -1.00 - 3.22 = -$4.22.

## Rungs near 50c (yes_bid/yes_ask, sizes bid/ask)

| game | pass | totals | spread team 1 | spread team 2 |
|---|---|---|---|---|
| INDWAS | 1 | o215.5 .56/.57 (3107/4); o217.5 .49/.50 (3144/196.09); o219.5 .41/.42 | IND>1.5 .54/.55; IND>2.5 .48/.49; IND>3.5 .44/.45 | WAS>1.5 .39/.40 (bid sz 0.01); WAS>2.5 .33/.34 |
| INDWAS | 2 | o215.5 .55/.56; o217.5 .47/.49; o219.5 .39/.41 | IND>1.5 .57/.58 (bid sz 0.01); IND>2.5 .51/.52; IND>3.5 .47/.48 | WAS>1.5 .35/.36; WAS>2.5 .30/.31 (ask sz 0.01) |
| INDWAS | 3 | o215.5 .54/.55; o217.5 .47/.48; o219.5 .39/.40 | IND>2.5 .53/.54; IND>3.5 .48/.49; IND>4.5 .44/.45 | WAS>1.5 .33/.34; WAS>2.5 .28/.29 |
| NYKCHA | 1 | o226.5 .57/.58; o228.5 .49/.50; o230.5 .41/.42 | CHA>2.5 .55/.56; CHA>4.5 .46/.47 | NYK>1.5 .32/.33; NYK>2.5 .28/.29 |
| NYKCHA | 2 | o226.5 .56/.57; o228.5 .49/.50 (new o236.5 rung 0.01/0.99 placeholder) | CHA>2.5 .55/.56; CHA>4.5 .46/.47 | NYK>1.5 .32/.33; NYK>2.5 .28/.29 |
| NYKCHA | 3 | **book pulled**: o224.5 .44/.53 (43/41); o222.5 .52/.61 (14/1); o226.5 .35/.44 (658/4) | CHA>4.5 .54/.55 (bid 0.01); CHA>6.5 .46/.47 (bid 0.01) | NYK>1.5 .28/.29 (1.00/0.01) |
| NOPBKN | 1-3 | o214.5 .55/.56; o216.5 .48/.49; o218.5 .42/.43 (identical all 3 passes) | NOP>1.5 .48/.49; NOP>2.5 .45/.46 | BKN>1.5 .45/.46; BKN>2.5 .41/.42 |
| PORDAL | 1-2 | o238.5 .55/.56; o240.5 .50/.51; o242.5 .45/.46 | DAL>3.5 .54/.55; DAL>4.5 .51/.52; DAL>5.5 .47/.48 | POR>1.5 .32/.33; POR>2.5 .30/.31 |
| PORDAL | 3 | o238.5 .55/.56; o240.5 .50/.51; o242.5 .44/.46 | same as p1-2 | same |

Exact sizes are in the full output below and in the raw JSON.
- **NYKCHA pass 3 caught a repricing event.**
  - NYK ML went from .36/.37 to .30/.31.
  - The touch sizes collapsed to 0.01-0.72 contracts.
  - Totals rungs widened from 1c to 6-9c, and the 50c line moved from about 228.5 to about 223.5.
  - This is exactly the moment when a stale rung could appear. Instead the makers widened or pulled. The best gross in
    that game got *worse* (-1c → -3c), and no identity crossed zero.
- **NOPBKN's top of book was byte-identical across all three passes** (2 min 18 s). This is consistent with a stoppage
  (halftime or similar). I did not verify game state.

## Counts by identity

Checks are counted only when every leg has a displayed price and a size above 0. YES leg = `yes_ask` at
`yes_ask_size`. NO leg = 1 - `yes_bid` at `yes_bid_size`. "Skipped" = pairs with a missing leg, mostly tail rungs
at 0.99 bid with no ask, or no bid.

| identity | p1 checks | p2 checks | p3 checks | gross>0 (p1/p2/p3) | net>0 | best gross c/ct (p1/p2/p3) | best net c/ct (p1/p2/p3) |
|---|---:|---:|---:|---|---:|---|---|
| F1 ML YES basket | 4 | 4 | 4 | 0/0/0 | 0 | -1/-1/-1 | -4.22/-4.22/-4.22 |
| F2 ML NO basket | 4 | 4 | 4 | 0/0/0 | 0 | -1/-1/-1 | -4.22/-4.22/-4.22 |
| F3 totals pairs (all a<b) | 1,081 | 1,096 | 1,112 | 0/0/0 | 0 | -1/-1/-1 | -1.21/-1.21/-1.21 |
| F4a spread-ladder pairs (same team, all s_lo<s_hi) | 689 | 694 | 672 | 0/0/0 (1 at exactly 0, dust) | 0 | -1/0/-1 | -1.21/-1.21/-1.21 |
| F4b YES ML team + NO spread(team,s) | 108 | 108 | 106 | **1**/0/0 | 0 | **+1**/-3/-3 | -3.65/-6.49/-6.35 |
| F5 disjoint NO+NO (A-event × B-event, excl. ML/ML) | 840 | 836 | 808 | **1**/0/0 | 0 | **+1**/-3/-3 | -2.49/-6.49/-6.35 |
| **total** | **2,726** | **2,742** | **2,706** | 2/0/0 | **0** | | |

Per game (total checks / gross>0 / net>0):
- INDWAS: p1 652/2/0, p2 653/0/0, p3 628/0/0.
- NYKCHA: p1 484/0/0, p2 499/0/0, p3 488/0/0.
- NOPBKN: 761/0/0 on every pass.
- PORDAL: 829/0/0 on every pass.

**How the identities were defined.**
- **F5** covers every pair of disjoint outcomes from {team A wins, A by >s} × {team B wins, B by >t}, except ML×ML,
  which is F2. Buying "NO(opponent wins) + NO(team by >s)" belongs here, not in F4b, so it is not double-counted.
- **F4b** is the strict form from the brief: YES ML(team) + NO spread(team, s).
- **F3 and F4a** check every pair, not only adjacent pairs.

**Best net is -1.21c/ct.** It comes from far-tail pairs such as YES rung @0.02 + NO rung @0.99, priced at 1.01.
- Example: NOPBKN F3, YES o248.5 @0.02 sz 4196 + NO o250.5 @0.99 sz 1611, q=100.
  - Fees: 0.07·100·0.02·0.98 = 0.1372 → $0.14, and 0.07·100·0.99·0.01 = 0.0693 → $0.07.
  - Net = -1.00 - 0.21 = **-$1.21**.
- The same -1.21c/ct shows up in INDWAS at q=43, from YES o251.5 @0.02 + NO o253.5 @0.99. The fees are $0.06 + $0.03,
  for a net of -$0.52.
- Near 50c, every identity costs at least 1 tick plus about 3.2-3.5c of fees at q=100, so the net is about -4.2 to -4.5c/ct.

## Bid-side inversions (untradeable)

- **INDWAS p1, ML vs spread: IND>1.5 bid 0.54 > ML IND bid 0.52.** The two reads were 6 s apart during a fast
  move, so this is probably skew. It is the source of the 2 gross>0 rows above. Gone in p2: IND>1.5 bid .57 < ML IND bid .59.
- **NYKCHA p3, low tail of the totals ladder (thin, about 30-500 contracts per rung):**
  - o182.5-o196.5 bids were 0.96-0.97, below o198.5-o202.5 bids of 0.99 and o204.5 at 0.98. That is 37 non-monotone bid pairs.
  - None of these rungs had a YES ask, so none of them is buyable as the lower leg of F3.
  - They appeared during the repricing described above. In p2 the same rungs all showed 0.99.
- No other bid inversion in any game or pass.

## Markets not read / caveats on reads

- **Coverage:** all 12 events were read on all 3 passes.
- **One HTTP 429**, on INDWAS GAME in pass 2. The retry succeeded.
- **The moneyline rows were transcribed by hand.** The GAME events returned inline rather than to a file, so I copied
  their fields into the raw JSON field by field (`_transcribed_inline`). The SPREAD/TOTAL rows were parsed straight
  from the saved tool output.
- **Placeholder rung:** NYKCHA added a new o236.5 total rung at 01:51:10Z with 0.01/0.99 quotes. It is included; it
  never formed a positive pair.

## Limits

- **Coverage is short.** This is one 2.5-minute window of 4 games, top of book only (no depth), through a
  rate-limited connector (one 429).
- **Reads are not simultaneous.**
  - Events for one game were up to 6 s apart in p1. Cross-event identities (F4b, F5) are therefore not strictly
    simultaneous, and the only gross>0 came from exactly that.
  - A real same-instant check would need the three events snapshotted together, or the orderbook endpoint called on
    both legs back to back.
- **Pass spacing.** Pass 1→2 was 32-43 s (under the minute the brief expected), and pass 2→3 was 91-106 s. A
  sub-30 s violation would be invisible here. It would also be invisible to a paper bot on a ~6-min tick.
- **Game state not checked.** I did not check the score or clock. The stoppage reading for NOPBKN and the run
  reading for NYKCHA p3 are inferences from prices, not facts.
- **Dust rows.** Many touches show 0.01-1 contracts. Those rows are counted, but the 1-cent fee floor per leg makes
  them hugely negative per contract. This is the same point as the soccer study.

## Reproduce

Run this on `agent-B-raw.json` (stdlib only):
`python3 checks.py agent-B-raw.json`. Save the block below as `checks.py` first. The full output of that run is
pasted after the code.

| Pass | Game | Identity | Checks | Gross > 0 | Net > 0 | Best gross | Best net/ct (q, fees, legs) |
|---|---|---|---:|---:|---:|---:|---|
| 1 | CHIORL | F1 | 1 | 0 | 0 | -0.01 | -0.0403 (q=100.0, fees [1.5, 1.53]) [(ML CHI, YES, 0.69), (ML ORL, YES, 0.32)] |
| 1 | CHIORL | F2 | 1 | 0 | 0 | -0.01 | -0.0403 (q=100.0, fees [1.53, 1.5]) [(ML CHI, NO, 0.32), (ML ORL, NO, 0.69)] |
| 1 | CHIORL | F3 | 351 | 0 | 0 | -0.02 | -0.0228 (q=100.0, fees [0.21, 0.07]) [(TOT o243.5, YES, 0.03), (TOT o245.5, NO, 0.99)] |
| 1 | CHIORL | F4-ladder | 127 | 0 | 0 | -0.01 | -0.0121 (q=100.0, fees [0.14, 0.07]) [(ORL by>12.5, YES, 0.02), (ORL by>13.5, NO, 0.99)] |
| 1 | CHIORL | F4-vsML | 23 | 0 | 0 | -0.03 | -0.0608 (q=100.0, fees [1.5, 1.58]) [(ML CHI, YES, 0.69), (CHI by>1.5, NO, 0.34)] |
| 1 | CHIORL | F5-spread | 126 | 0 | 0 | -0.07 | -0.1000 (q=10.01, fees [0.16, 0.14]) [(CHI by>1.5, NO, 0.34), (ORL by>1.5, NO, 0.73)] |
| 1 | CHIORL | F5-vsML | 23 | 0 | 0 | -0.03 | -0.0608 (q=100.0, fees [1.58, 1.5]) [(CHI by>1.5, NO, 0.34), (ML ORL, NO, 0.69)] |
| 1 | CHIORL | F6-over | 289 | 0 | 0 | -0.06 | -0.0655 (q=100.0, fees [0.21, 0.27, 0.07]) [(CHI o124.5, YES, 0.03), (ORL o122.5, YES, 0.04), (TOT o247.5, NO, 0.99)] |
| 1 | CHIORL | F6-under | 289 | 0 | 0 | -0.17 | -0.1821 (q=100.0, fees [0.34, 0.8, 0.07]) [(CHI o98.5, NO, 0.05), (ORL o96.5, NO, 0.13), (TOT o195.5, YES, 0.99)] |
| 1 | CHIORL | TT-ladder | 240 | 0 | 0 | -0.01 | -0.0135 (q=100.0, fees [0.21, 0.14]) [(ORL o124.5, YES, 0.03), (ORL o126.5, NO, 0.98)] |
| 1 | CLEMIA | F1 | 1 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.27, 0.21]) [(ML CLE, YES, 0.04), (ML MIA, YES, 0.97)] |
| 1 | CLEMIA | F2 | 1 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.21, 0.27]) [(ML CLE, NO, 0.97), (ML MIA, NO, 0.04)] |
| 1 | CLEMIA | F3 | 325 | 0 | 0 | -0.01 | -0.0121 (q=100.0, fees [0.14, 0.07]) [(TOT o257.5, YES, 0.02), (TOT o259.5, NO, 0.99)] |
| 1 | CLEMIA | F4-ladder | 159 | 0 | 0 | -0.01 | -0.0121 (q=100.0, fees [0.14, 0.07]) [(CLE by>2.5, YES, 0.02), (CLE by>3.5, NO, 0.99)] |
| 1 | CLEMIA | F4-vsML | 22 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.21, 0.27]) [(ML MIA, YES, 0.97), (MIA by>1.5, NO, 0.04)] |
| 1 | CLEMIA | F5-spread | 72 | 0 | 0 | -0.02 | -0.0241 (q=100.0, fees [0.14, 0.27]) [(CLE by>1.5, NO, 0.98), (MIA by>1.5, NO, 0.04)] |
| 1 | CLEMIA | F5-vsML | 22 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.27, 0.21]) [(MIA by>1.5, NO, 0.04), (ML CLE, NO, 0.97)] |
| 1 | CLEMIA | F6-over | 316 | 0 | 0 | -0.13 | -0.1397 (q=100.0, fees [0.27, 0.63, 0.07]) [(CLE o119.5, YES, 0.04), (MIA o137.5, YES, 0.1), (TOT o257.5, NO, 0.99)] |
| 1 | CLEMIA | F6-under | 283 | 0 | 0 | -0.27 | -0.2918 (q=100.0, fees [1.38, 0.4, 0.4]) [(CLE o97.5, NO, 0.27), (MIA o111.5, NO, 0.06), (TOT o209.5, YES, 0.94)] |
| 1 | CLEMIA | TT-ladder | 240 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.27, 0.21]) [(CLE o119.5, YES, 0.04), (CLE o121.5, NO, 0.97)] |
| 1 | DETPHI | F1 | 1 | 0 | 0 | -0.01 | -0.0135 (q=100.0, fees [0.14, 0.21]) [(ML DET, YES, 0.98), (ML PHI, YES, 0.03)] |
| 1 | DETPHI | F2 | 1 | 0 | 0 | -0.01 | -0.0135 (q=100.0, fees [0.21, 0.14]) [(ML DET, NO, 0.03), (ML PHI, NO, 0.98)] |
| 1 | DETPHI | F3 | 190 | 0 | 0 | -0.01 | -0.0135 (q=100.0, fees [0.21, 0.14]) [(TOT o230.5, YES, 0.03), (TOT o232.5, NO, 0.98)] |
| 1 | DETPHI | F4-ladder | 111 | 0 | 0 | -0.01 | -0.0121 (q=100.0, fees [0.14, 0.07]) [(PHI by>1.5, YES, 0.02), (PHI by>2.5, NO, 0.99)] |
| 1 | DETPHI | F4-vsML | 19 | 0 | 0 | -0.02 | -0.0228 (q=100.0, fees [0.21, 0.07]) [(ML PHI, YES, 0.03), (PHI by>1.5, NO, 0.99)] |
| 1 | DETPHI | F5-spread | 60 | 0 | 0 | -0.03 | -0.0334 (q=100.0, fees [0.27, 0.07]) [(DET by>1.5, NO, 0.04), (PHI by>1.5, NO, 0.99)] |
| 1 | DETPHI | F5-vsML | 19 | 0 | 0 | -0.02 | -0.0228 (q=100.0, fees [0.07, 0.21]) [(PHI by>1.5, NO, 0.99), (ML DET, NO, 0.03)] |
| 1 | DETPHI | F6-over | 186 | 0 | 0 | -0.12 | -0.1293 (q=100.0, fees [0.52, 0.34, 0.07]) [(DET o123.5, YES, 0.08), (PHI o110.5, YES, 0.05), (TOT o234.5, NO, 0.99)] |
| 1 | DETPHI | F6-under | 230 | 0 | 0 | -0.18 | -0.1924 (q=100.0, fees [0.27, 0.07, 0.9]) [(DET o105.5, NO, 0.04), (PHI o116.5, NO, 0.99), (TOT o222.5, YES, 0.15)] |
| 1 | DETPHI | TT-ladder | 160 | 0 | 0 | -0.02 | -0.0228 (q=100.0, fees [0.21, 0.07]) [(PHI o114.5, YES, 0.03), (PHI o116.5, NO, 0.99)] |
| 2 | CHIORL | F1 | 1 | 0 | 0 | -0.02 | -0.0515 (q=100.0, fees [1.55, 1.6]) [(ML CHI, YES, 0.67), (ML ORL, YES, 0.35)] |
| 2 | CHIORL | F2 | 1 | 0 | 0 | +0.00 | -0.1053 (q=0.19, fees [0.01, 0.01]) [(ML CHI, NO, 0.34), (ML ORL, NO, 0.66)] |
| 2 | CHIORL | F3 | 378 | 0 | 0 | -0.01 | -0.0121 (q=100.0, fees [0.14, 0.07]) [(TOT o245.5, YES, 0.02), (TOT o247.5, NO, 0.99)] |
| 2 | CHIORL | F4-ladder | 127 | 0 | 0 | -0.01 | -0.0121 (q=100.0, fees [0.14, 0.07]) [(ORL by>13.5, YES, 0.02), (ORL by>14.5, NO, 0.99)] |
| 2 | CHIORL | F4-vsML | 23 | 0 | 0 | -0.03 | -0.1023 (q=100.0, fees [1.55, 1.68]) [(ML CHI, YES, 0.67), (CHI by>1.5, NO, 0.4)] |
| 2 | CHIORL | F5-spread | 126 | 0 | 0 | -0.08 | -0.3608 (q=100.0, fees [1.68, 0.4]) [(CHI by>1.5, NO, 0.4), (ORL by>8.5, NO, 0.94)] |
| 2 | CHIORL | F5-vsML | 23 | 0 | 0 | -0.02 | -0.1653 (q=0.19, fees [0.01, 0.01]) [(CHI by>1.5, NO, 0.4), (ML ORL, NO, 0.66)] |
| 2 | CHIORL | F6-over | 294 | 0 | 0 | -0.06 | -0.0656 (q=63.0, fees [0.13, 0.17, 0.05]) [(CHI o124.5, YES, 0.03), (ORL o122.5, YES, 0.04), (TOT o249.5, NO, 0.99)] |
| 2 | CHIORL | F6-under | 289 | 0 | 0 | -0.16 | -0.1716 (q=100.0, fees [0.4, 0.69, 0.07]) [(CHI o98.5, NO, 0.06), (ORL o96.5, NO, 0.11), (TOT o195.5, YES, 0.99)] |
| 2 | CHIORL | TT-ladder | 240 | 0 | 0 | -0.02 | -0.0241 (q=100.0, fees [0.27, 0.14]) [(ORL o122.5, YES, 0.04), (ORL o124.5, NO, 0.98)] |
| 2 | CLEMIA | F1 | 1 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.27, 0.21]) [(ML CLE, YES, 0.04), (ML MIA, YES, 0.97)] |
| 2 | CLEMIA | F2 | 1 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.21, 0.27]) [(ML CLE, NO, 0.97), (ML MIA, NO, 0.04)] |
| 2 | CLEMIA | F3 | 325 | 0 | 0 | -0.01 | -0.0121 (q=100.0, fees [0.14, 0.07]) [(TOT o257.5, YES, 0.02), (TOT o259.5, NO, 0.99)] |
| 2 | CLEMIA | F4-ladder | 159 | 0 | 0 | -0.01 | -0.0121 (q=100.0, fees [0.14, 0.07]) [(CLE by>2.5, YES, 0.02), (CLE by>3.5, NO, 0.99)] |
| 2 | CLEMIA | F4-vsML | 22 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.21, 0.27]) [(ML MIA, YES, 0.97), (MIA by>1.5, NO, 0.04)] |
| 2 | CLEMIA | F5-spread | 72 | 0 | 0 | -0.02 | -0.0241 (q=100.0, fees [0.14, 0.27]) [(CLE by>1.5, NO, 0.98), (MIA by>1.5, NO, 0.04)] |
| 2 | CLEMIA | F5-vsML | 22 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.27, 0.21]) [(MIA by>1.5, NO, 0.04), (ML CLE, NO, 0.97)] |
| 2 | CLEMIA | F6-over | 316 | 0 | 0 | -0.13 | -0.1397 (q=100.0, fees [0.27, 0.63, 0.07]) [(CLE o119.5, YES, 0.04), (MIA o137.5, YES, 0.1), (TOT o257.5, NO, 0.99)] |
| 2 | CLEMIA | F6-under | 283 | 0 | 0 | -0.27 | -0.2918 (q=100.0, fees [1.38, 0.4, 0.4]) [(CLE o97.5, NO, 0.27), (MIA o111.5, NO, 0.06), (TOT o209.5, YES, 0.94)] |
| 2 | CLEMIA | TT-ladder | 240 | 0 | 0 | -0.01 | -0.0148 (q=100.0, fees [0.27, 0.21]) [(CLE o119.5, YES, 0.04), (CLE o121.5, NO, 0.97)] |
| 2 | DETPHI | F1 | 1 | 0 | 0 | -0.01 | -0.0135 (q=100.0, fees [0.14, 0.21]) [(ML DET, YES, 0.98), (ML PHI, YES, 0.03)] |
| 2 | DETPHI | F2 | 1 | 0 | 0 | -0.01 | -0.0135 (q=100.0, fees [0.21, 0.14]) [(ML DET, NO, 0.03), (ML PHI, NO, 0.98)] |
| 2 | DETPHI | F3 | 190 | 0 | 0 | -0.01 | -0.0135 (q=100.0, fees [0.21, 0.14]) [(TOT o230.5, YES, 0.03), (TOT o232.5, NO, 0.98)] |
| 2 | DETPHI | F4-ladder | 111 | 0 | 0 | -0.01 | -0.0121 (q=100.0, fees [0.14, 0.07]) [(PHI by>1.5, YES, 0.02), (PHI by>2.5, NO, 0.99)] |
| 2 | DETPHI | F4-vsML | 19 | 0 | 0 | -0.02 | -0.0228 (q=100.0, fees [0.21, 0.07]) [(ML PHI, YES, 0.03), (PHI by>1.5, NO, 0.99)] |
| 2 | DETPHI | F5-spread | 60 | 0 | 0 | -0.03 | -0.0334 (q=100.0, fees [0.27, 0.07]) [(DET by>1.5, NO, 0.04), (PHI by>1.5, NO, 0.99)] |
| 2 | DETPHI | F5-vsML | 19 | 0 | 0 | -0.02 | -0.0228 (q=100.0, fees [0.07, 0.21]) [(PHI by>1.5, NO, 0.99), (ML DET, NO, 0.03)] |
| 2 | DETPHI | F6-over | 186 | 0 | 0 | -0.12 | -0.1293 (q=100.0, fees [0.52, 0.34, 0.07]) [(DET o123.5, YES, 0.08), (PHI o110.5, YES, 0.05), (TOT o234.5, NO, 0.99)] |
| 2 | DETPHI | F6-under | 230 | 0 | 0 | -0.18 | -0.1924 (q=100.0, fees [0.27, 0.07, 0.9]) [(DET o105.5, NO, 0.04), (PHI o116.5, NO, 0.99), (TOT o222.5, YES, 0.15)] |
| 2 | DETPHI | TT-ladder | 160 | 0 | 0 | -0.02 | -0.0228 (q=100.0, fees [0.21, 0.07]) [(PHI o114.5, YES, 0.03), (PHI o116.5, NO, 0.99)] |

## Bid-side inversions (gross only, not tradeable)

These are like yesterday's LAMPORT note. Both appeared in both passes.

**DETPHI team total PHI.**
- Bids up the ladder:
  - Over 88.5: bid 0.53 ×50.
  - Over 90.5: bid 0.80 ×3,000.
  - Over 92.5: bid 0.82.
  - Over 94.5: bid 0.73.
  - Over 96.5: bid 0.62.
- Over 88.5 is a superset of every higher line, so its bid should be the highest. Instead the 0.53 bid sits 27-29c
  under the 90.5 and 92.5 bids.
- The 92.5 bid (0.82) is also 2c above the 90.5 bid (0.80).
- **Tradeable side.** YES o88.5 at 0.98 + NO o90.5 at 0.20 costs 1.18. Both low rungs' YES asks are 0.98 (o90.5 ask size
  only 3).
- **Reading.** This looks like a resting low bid on a near-certain rung, combined with a 98c offer wall. It is not a
  price error a taker can use. Capturing it would mean selling YES o90.5 at 0.80 and buying YES o88.5. Selling YES
  means buying NO at 0.20, and YES o88.5 costs 0.98, so the asks again sum to 1.18.

**CLEMIA team total MIA.**
- Pass 1: over 103.5 was bid 0.99 while over 101.5 was bid 0.98.
- Pass 2: over 103.5 and over 105.5 were both bid 0.99 against 0.98 on over 101.5.
- These rungs have **no YES ask** (101.5-105.5 all null ask). Miami is evidently already past them.
- It is a 1-tick bid inversion on effectively decided rungs, and untradeable.

**Other bid sums.** No disjoint pair had a bid sum above 1.

## Markets not read or not usable

- **Events.** All 12 events were read in both passes. None returned 404, none was empty and none was truncated.
- **Rungs that only half-quote.** These count in checks only on the side that has a quote.
  - CLEMIA: CLE spread rungs 5.5 through 26.5 have a YES ask of 0.01 and no bid, so no NO leg can be bought.
  - CLEMIA total: over 261.5, 263.5 and 265.5 have no bid.
  - DETPHI total: over 236.5-242.5 have no bid, and over 186.5-194.5 have no ask.
  - CHIORL total: over 249.5 had no bid in pass 1, and over 193.5 has no ask.
  - Team totals with no bid: PHI over 118.5-128.5.
  - Team totals with no ask: DET over 87.5-97.5 and 99.5-101.5, and MIA over 101.5-105.5. These are bid 0.98-0.99.
  - The same rungs were half-quoted in both passes.
- **Transcription.** The moneyline events came back inline (small output). I transcribed them into the raw file by hand
  from the tool result. Every other event is a direct parse of the saved tool-result JSON.

## Limits

- **One moment.** This is one minute of one slate: three live games. I did not read tip times or scores. MIA and DET were
  far ahead by price (ML 0.96-0.98).
  Lopsided games put most rungs in the 1-3c and 97-99c tails, where many sizes are dust. Only CHIORL had a
  near-the-money moneyline.
- **Gap between reads.**
  - The two passes are about 55 s apart.
  - A sub-minute dislocation around a made basket or a timeout would not be seen.
  - The CLEMIA and DETPHI books barely moved between passes. Rungs with a bid or ask price change, P1 → P2:
    - CLEMIA: ML 0/2, spread 0/34, total 4/29, team total 5/41. The CLEMIA spread may have been frozen (a timeout or
      break) during both reads.
    - DETPHI: ML 0/2, spread 2/36, total 0/29, team total 8/40.
    - CHIORL: ML 2/2, spread 21/33, total 24/29, team total 28/38. CHIORL was the only book really moving.
  - So the persistence test has real power only on CHIORL.
- **Legs not simultaneous.** One game's four events were read up to 0.45 s apart, so F4-vsML, F5-vsML and F6 legs come
  from slightly different instants.
- **Book depth.**
  - Data is top of book only; there is no depth.
  - q is capped at 100, and many legs are smaller. The CHIORL pass-2 books carry 0.01-size asks on several spread rungs
    and a 0.19 ORL bid.
- **F6 counting.** F6 keeps only the best valid game-total line per (x, y). A different counting rule would change the
  check count, but not the zero result: the best F6 gross was −0.06.
- **Counts are not independent.** The checks are 7,808 overlapping pairs from 24 event reads, not 7,808 independent
  opportunities. The informative statistic is that the closest call was one tick over at the asks.

## Reproduce

`python3 coherence.py agent-A-raw.json` reproduces every number above. The raw file holds the saved top-of-book rows:
`passes → pass1/pass2 → event → {fetched_at, more_available, n_markets, markets[...]}`.

```python
"""Same-game coherence checks on saved top-of-book rows (agent-A-raw.json).
Usage: python3 coherence.py agent-A-raw.json
Buys only at displayed asks: YES at yes_ask (size yes_ask_size), NO at 1-yes_bid (size yes_bid_size).
q = min(leg sizes, 100); fee/leg = ceil_cent(0.07*q*p*(1-p)) (engine/fees.py taker, M=1);
net = q*(payoff_min - sum asks) - sum fees; gross = payoff_min - sum asks (per contract).
"""
import json, math, re, sys, itertools
from collections import defaultdict

def ceil_cent(x):
    return math.ceil(x * 100.0 - 1e-9) / 100.0 if x > 0 else 0.0

def fee(p, q):
    return ceil_cent(0.07 * q * p * (1 - p))

def f(x):
    return None if x in (None, "") else float(x)

def legs_of(m):
    """return (yes_leg, no_leg) as (price,size) or None"""
    yb, ybs, ya, yas = f(m["yes_bid_dollars"]), f(m["yes_bid_size_fp"]), f(m["yes_ask_dollars"]), f(m["yes_ask_size_fp"])
    yes = (ya, yas) if ya is not None and yas and yas > 0 else None
    no = (round(1 - yb, 4), ybs) if yb is not None and ybs and ybs > 0 else None
    return yes, no

def parse_game(game, evs):
    A, B = game[:3], game[3:]
    G = {"teams": (A, B), "ML": {}, "SP": {A: {}, B: {}}, "TOT": {}, "TT": {A: {}, B: {}}, "fetched": {}, "skipped": []}
    for ev, E in evs.items():
        G["fetched"][ev] = E["fetched_at"]
        for m in E["markets"]:
            if m["status"] != "active" or (m.get("result") or ""):
                G["skipped"].append((m["ticker"], m["status"], m.get("result"))); continue
            yes, no = legs_of(m)
            rec = dict(t=m["ticker"], yes=yes, no=no, yb=f(m["yes_bid_dollars"]), ya=f(m["yes_ask_dollars"]),
                       ybs=f(m["yes_bid_size_fp"]), yas=f(m["yes_ask_size_fp"]))
            suf = m["ticker"].split("-")[-1]
            num = re.findall(r"over (\d+(?:\.\d+)?)", m["yes_sub_title"] or "", re.I)
            if ev.startswith("KXNBAGAME-"):
                G["ML"][suf] = rec
            elif ev.startswith("KXNBASPREAD-"):
                G["SP"][suf[:3]][float(num[0])] = rec
            elif ev.startswith("KXNBATOTAL-"):
                G["TOT"][float(num[0])] = rec
            elif ev.startswith("KXNBATEAMTOTAL-"):
                G["TT"][suf[:3]][float(num[0])] = rec
    return G

def evaluate(ident, legs, payoff=1.0):
    """legs: list of (label, ticker, side, (price,size))"""
    if any(l[3] is None for l in legs):
        return None
    px = [l[3][0] for l in legs]; q = min(min(l[3][1] for l in legs), 100.0)
    fees = [fee(p, q) for p in px]
    gross = payoff - sum(px)
    net = q * gross - sum(fees)
    return dict(ident=ident, legs=[(l[0], l[1], l[2], l[3][0], l[3][1]) for l in legs], q=q,
                fees=fees, gross=round(gross, 4), net=round(net, 4), net_per_ct=round(net / q, 4) if q else None)

def checks(G):
    A, B = G["teams"]; out = []; inv = []
    ML, SP, TOT, TT = G["ML"], G["SP"], G["TOT"], G["TT"]
    Y = lambda r, lab: (lab, r["t"], "YES", r["yes"])
    N = lambda r, lab: (lab, r["t"], "NO", r["no"])
    def imp(ident, sub, sup, lsub, lsup):   # sub implies sup: YES sup + NO sub
        r = evaluate(ident, [Y(sup, lsup), N(sub, lsub)])
        if r: out.append(r)
        if sub["yb"] is not None and sup["yb"] is not None and sub["yb"] > sup["yb"]:
            inv.append((ident, lsub, sub["yb"], lsup, sup["yb"], "bid(sub) > bid(sup)"))
    def disj(ident, x, y, lx, ly):          # x, y disjoint: NO x + NO y
        r = evaluate(ident, [N(x, lx), N(y, ly)])
        if r: out.append(r)
        if x["yb"] is not None and y["yb"] is not None and x["yb"] + y["yb"] > 1.0 + 1e-9:
            inv.append((ident, lx, x["yb"], ly, y["yb"], "bid sum > 1"))
    if A in ML and B in ML:
        r = evaluate("F1", [Y(ML[A], "ML " + A), Y(ML[B], "ML " + B)]); r and out.append(r)
        r = evaluate("F2", [N(ML[A], "ML " + A), N(ML[B], "ML " + B)]); r and out.append(r)
    lines = sorted(TOT)
    for a, b in itertools.combinations(lines, 2):
        imp("F3", TOT[b], TOT[a], f"TOT o{b}", f"TOT o{a}")
    for T in (A, B):
        sl = sorted(SP[T])
        for lo, hi in itertools.combinations(sl, 2):
            imp("F4-ladder", SP[T][hi], SP[T][lo], f"{T} by>{hi}", f"{T} by>{lo}")
        if T in ML:
            for s in sl:
                imp("F4-vsML", SP[T][s], ML[T], f"{T} by>{s}", f"ML {T}")
    for s in sorted(SP[A]):
        for t in sorted(SP[B]):
            disj("F5-spread", SP[A][s], SP[B][t], f"{A} by>{s}", f"{B} by>{t}")
    for T, O in ((A, B), (B, A)):
        if O in ML:
            for s in sorted(SP[T]):
                disj("F5-vsML", SP[T][s], ML[O], f"{T} by>{s}", f"ML {O}")
    for T in (A, B):
        tl = sorted(TT[T])
        for lo, hi in itertools.combinations(tl, 2):
            imp("TT-ladder", TT[T][hi], TT[T][lo], f"{T} o{hi}", f"{T} o{lo}")
    # F6: team totals vs game total, 3 legs, best c per (x,y)
    for x in sorted(TT[A]):
        for y in sorted(TT[B]):
            best = None
            for c in lines:
                if c < x + y + 1:   # A>x & B>y  =>  total >= x+y+1 > c : NO TT_A + NO TT_B + YES TOT(c)
                    r = evaluate("F6-under", [N(TT[A][x], f"{A} o{x}"), N(TT[B][y], f"{B} o{y}"), Y(TOT[c], f"TOT o{c}")])
                    if r and (best is None or r["gross"] > best["gross"] or (r["gross"] == best["gross"] and r["net"] > best["net"])): best = r
            if best: out.append(best)
            best = None
            for c in lines:
                if c >= x + y - 1:  # A<=x-.5 & B<=y-.5 => total <= x+y-1 <= c : YES TT_A + YES TT_B + NO TOT(c)
                    r = evaluate("F6-over", [Y(TT[A][x], f"{A} o{x}"), Y(TT[B][y], f"{B} o{y}"), N(TOT[c], f"TOT o{c}")])
                    if r and (best is None or r["gross"] > best["gross"] or (r["gross"] == best["gross"] and r["net"] > best["net"])): best = r
            if best: out.append(best)
    return out, inv

def near50(d):
    c = [(abs(((r["yb"] or 0) + (r["ya"] or 1)) / 2 - 0.5), k, r) for k, r in d.items() if r["yb"] is not None and r["ya"] is not None]
    return [(k, r["yb"], r["ybs"], r["ya"], r["yas"]) for _, k, r in sorted(c, key=lambda z: z[0])[:2]]

def main(path):
    raw = json.load(open(path))
    results = {}
    for pname, P in raw["passes"].items():
        games = defaultdict(dict)
        for ev, E in P.items():
            games[ev.split("-")[-1].replace("26DEC10", "")][ev] = E
        for game, evs in sorted(games.items()):
            G = parse_game(game, evs); A, B = G["teams"]
            out, inv = checks(G)
            results[(pname, game)] = out
            print(f"\n=== {pname} {game} ===")
            for ev, fa in sorted(G["fetched"].items()):
                print(f"  fetched {ev}: {fa}  ({P[ev]['n_markets']} mkts, more_available={P[ev]['more_available']})")
            for T in (A, B):
                r = G["ML"].get(T)
                if r: print(f"  ML {T}: bid {r['yb']} x{r['ybs']}  ask {r['ya']} x{r['yas']}")
            for T in (A, B):
                print(f"  spread {T} near 50c: {near50(G['SP'][T])}")
            print(f"  total near 50c: {near50(G['TOT'])}")
            for T in (A, B):
                print(f"  team total {T} near 50c: {near50(G['TT'][T])}")
            if G["skipped"]: print("  skipped:", G["skipped"])
            by = defaultdict(list)
            for r in out: by[r["ident"]].append(r)
            for ident, rs in sorted(by.items()):
                bg = max(rs, key=lambda r: (r["gross"], r["net"])); bn = max(rs, key=lambda r: r["net_per_ct"])
                print(f"  {ident:10s} n={len(rs):4d} gross>0={sum(r['gross']>1e-9 for r in rs):3d} net>0={sum(r['net']>1e-9 for r in rs):3d}"
                      f" | best gross {bg['gross']:+.2f} {[(l[0],l[2],l[3],l[4]) for l in bg['legs']]}"
                      f" | best net/ct {bn['net_per_ct']:+.4f} q={bn['q']} fees={bn['fees']} {[(l[0],l[2],l[3]) for l in bn['legs']]}")
            for i in inv: print("  BID-INVERSION", i)
    # totals + persistence
    print("\n=== TOTALS ===")
    tot = defaultdict(lambda: [0, 0, 0])
    for (p, g), out in results.items():
        for r in out:
            t = tot[(p, r["ident"])]; t[0] += 1; t[1] += r["gross"] > 1e-9; t[2] += r["net"] > 1e-9
    for k in sorted(tot): print(k, "checks,gross>0,net>0 =", tot[k])
    allr = [r for out in results.values() for r in out]
    print("ALL checks", len(allr), "gross>0", sum(r["gross"] > 1e-9 for r in allr), "net>0", sum(r["net"] > 1e-9 for r in allr),
          "gross==0", sum(abs(r["gross"]) < 1e-9 for r in allr))
    keyed = {p: {(g, r["ident"], tuple(l[1] + l[2] for l in r["legs"])): r for (pp, g), out in results.items() if pp == p for r in out} for p in raw["passes"]}
    ps = sorted(keyed)
    if len(ps) == 2:
        both = set(keyed[ps[0]]) & set(keyed[ps[1]])
        pg = [k for k in both if keyed[ps[0]][k]["gross"] > 1e-9 and keyed[ps[1]][k]["gross"] > 1e-9]
        pn = [k for k in both if keyed[ps[0]][k]["net"] > 1e-9 and keyed[ps[1]][k]["net"] > 1e-9]
        p0 = [k for k in both if keyed[ps[0]][k]["gross"] > -1e-9 and keyed[ps[1]][k]["gross"] > -1e-9]
        print("checks present in both passes", len(both), "| gross>0 both", len(pg), "| net>0 both", len(pn), "| gross>=0 both", len(p0))
    for p in ps:
        rs = [r for (pp, g), out in results.items() if pp == p for r in out]
        bg = max(rs, key=lambda r: (r["gross"], r["net"])); bn = max(rs, key=lambda r: r["net_per_ct"])
        print(p, "BEST GROSS", bg); print(p, "BEST NET", bn)
        z = [ (g, r) for (pp, g), out in results.items() if pp == p for r in out if r["gross"] > -0.005]
        for g, r in z: print(p, g, "gross>=0:", r["ident"], [(l[0], l[2], l[3], l[4]) for l in r["legs"]], "q", r["q"], "fees", r["fees"], "net", r["net"])
        hist = defaultdict(int)
        for r in rs: hist[round(r["gross"], 2) if r["gross"] > -0.05 else "<=-0.05"] += 1
        print(p, "gross histogram", dict(sorted(hist.items(), key=lambda kv: str(kv[0]))))
        lab = defaultdict(int)
        for (pp, g), out in results.items():
            if pp == p:
                for r in out:
                    if abs(r["gross"] + 0.01) < 1e-9: lab[(g, r["ident"])] += 1
        print(p, "gross == -0.01 by game/identity", dict(lab))
        bq = [r for r in rs if r["q"] >= 100]
        bn = max(bq, key=lambda r: r["net"]); print(p, "BEST NET at q=100", bn)

if __name__ == "__main__":
    main(sys.argv[1])
```
