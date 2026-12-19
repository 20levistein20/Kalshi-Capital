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
  - ML touch sizes fell from tens of thousands to 0.01-101.84 contracts.
  - Mid-ladder totals rungs widened from 1c to 2-11c (mostly 8-9c), with sizes of 1-700. The 50c line moved from
    about 228.5 to about 224.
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
- **NYKCHA p3, low tail of the totals ladder (bid sizes 50-478 on the affected rungs):**
  - o182.5-o196.5 bids were 0.96-0.97, below o198.5-o202.5 bids of 0.99 and o204.5 at 0.98. That is 37 non-monotone bid pairs.
  - None of the lower rungs (o182.5-o196.5) had a YES ask, so the F3 trade cannot be bought.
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

```python
"""Same-game coherence checks on agent-B-raw.json. Usage: python3 checks.py agent-B-raw.json [--json out.json]
Taker at displayed asks only. YES leg: price yes_ask, size yes_ask_size. NO leg: price 1-yes_bid, size yes_bid_size.
q = min(leg sizes, 100); fee/leg = ceil_cent(0.07*q*p*(1-p)); gross = q*(payoff_min - sum px); net = gross - sum fees.
"""
import json, re, sys
from decimal import Decimal as D, ROUND_CEILING
from itertools import combinations

def ceil_cent(x):
    return (x * 100).to_integral_value(rounding=ROUND_CEILING) / 100

def fee(p, q):
    return ceil_cent(D("0.07") * q * p * (1 - p)) if q > 0 else D(0)

def dec(x):
    return None if x in (None, "") else D(str(x))

def legs_of(m):
    """Return {'Y': (px,size) or None, 'N': (px,size) or None} for an active market."""
    if m["status"] != "active" or m.get("result"):
        return {"Y": None, "N": None}
    yb, ya, ybs, yas = dec(m["yes_bid_dollars"]), dec(m["yes_ask_dollars"]), dec(m["yes_bid_size_fp"]), dec(m["yes_ask_size_fp"])
    Y = (ya, yas) if ya is not None and yas and yas > 0 else None
    N = (1 - yb, ybs) if yb is not None and ybs and ybs > 0 else None
    return {"Y": Y, "N": N}

def trade(fam, key, legs, payoff=D(1)):
    """legs: list of (label, side, (px,size)). Returns dict or None if any leg missing."""
    if any(l[2] is None for l in legs):
        return None
    q = min(min(l[2][1] for l in legs), D(100))
    pxsum = sum(l[2][0] for l in legs)
    fees = [fee(l[2][0], q) for l in legs]
    gross = q * (payoff - pxsum)
    return {"fam": fam, "key": key, "q": q, "pxsum": pxsum, "gross_per_ct": payoff - pxsum, "gross": gross,
            "fees": fees, "net": gross - sum(fees), "net_per_ct": (gross - sum(fees)) / q,
            "legs": [(l[0], l[1], l[2][0], l[2][1]) for l in legs]}

def parse_game(g):
    ml, spread, total = {}, {}, {}
    for m in g["GAME"]["markets"]:
        ml[m["ticker"].rsplit("-", 1)[1]] = m
    for m in g["SPREAD"]["markets"]:
        team = re.match(r".*-([A-Z]+)\d+$", m["ticker"]).group(1)
        s = D(re.search(r"over ([\d.]+) points", m["yes_sub_title"]).group(1))
        spread.setdefault(team, {})[s] = m
    for m in g["TOTAL"]["markets"]:
        t = D(re.search(r"Over ([\d.]+) points", m["yes_sub_title"]).group(1))
        total[t] = m
    return ml, spread, total

def run_game(g):
    ml, spread, total = parse_game(g)
    teams = sorted(ml)
    out, skipped, bidinv = [], 0, []
    def add(t):
        nonlocal skipped
        if t is None: skipped += 1
        else: out.append(t)
    L = {k: legs_of(m) for k, m in ml.items()}
    A, B = teams
    # F1 / F2
    add(trade("F1", f"YES {A}+YES {B}", [(f"ML {A}", "YES", L[A]["Y"]), (f"ML {B}", "YES", L[B]["Y"])]))
    add(trade("F2", f"NO {A}+NO {B}", [(f"ML {A}", "NO", L[A]["N"]), (f"ML {B}", "NO", L[B]["N"])]))
    # F3 totals: YES over a + NO over b, a<b
    lines = sorted(total)
    TL = {t: legs_of(total[t]) for t in lines}
    for a, b in combinations(lines, 2):
        add(trade("F3", f"YES o{a}+NO o{b}", [(f"o{a}", "YES", TL[a]["Y"]), (f"o{b}", "NO", TL[b]["N"])]))
        yb_a, yb_b = dec(total[a]["yes_bid_dollars"]), dec(total[b]["yes_bid_dollars"])
        if yb_a is not None and yb_b is not None and yb_b > yb_a:
            bidinv.append(f"TOTAL bid o{b}={yb_b} > o{a}={yb_a}")
    # F4a spread ladder per team; F4b ML team (YES ML team or NO ML opp) + NO spread(team,s)
    for team in teams:
        sp = spread.get(team, {})
        SL = {s: legs_of(sp[s]) for s in sp}
        for lo, hi in combinations(sorted(sp), 2):
            add(trade("F4a", f"YES {team}>{lo}+NO {team}>{hi}", [(f"{team}>{lo}", "YES", SL[lo]["Y"]), (f"{team}>{hi}", "NO", SL[hi]["N"])]))
            b_lo, b_hi = dec(sp[lo]["yes_bid_dollars"]), dec(sp[hi]["yes_bid_dollars"])
            if b_lo is not None and b_hi is not None and b_hi > b_lo:
                bidinv.append(f"SPREAD bid {team}>{hi}={b_hi} > {team}>{lo}={b_lo}")
        for s in sorted(sp):
            add(trade("F4b", f"YES ML {team}+NO {team}>{s}", [(f"ML {team}", "YES", L[team]["Y"]), (f"{team}>{s}", "NO", SL[s]["N"])]))
            b_ml, b_s = dec(ml[team]["yes_bid_dollars"]), dec(sp[s]["yes_bid_dollars"])
            if b_ml is not None and b_s is not None and b_s > b_ml:
                bidinv.append(f"ML-vs-SPREAD bid {team}>{s}={b_s} > ML {team}={b_ml}")
    # F5 disjoint NO+NO: (A event, B event) with A event in {ML A, A>s}, B event in {ML B, B>t}, excluding ML/ML (=F2)
    def evs(team):
        e = [(f"ML {team}", L[team])]
        sp = spread.get(team, {})
        e += [(f"{team}>{s}", legs_of(sp[s])) for s in sorted(sp)]
        return e
    for ea, la in evs(A):
        for eb, lb in evs(B):
            if ea.startswith("ML") and eb.startswith("ML"):
                continue
            add(trade("F5", f"NO {ea}+NO {eb}", [(ea, "NO", la["N"]), (eb, "NO", lb["N"])]))
    return out, skipped, bidinv

def fmt(t):
    legs = " + ".join(f"{side} {lab} @{px} (sz {sz})" for lab, side, px, sz in t["legs"])
    feestr = "+".join(str(f) for f in t["fees"])
    return (f"{t['fam']}: {legs}; sum={t['pxsum']} gross/ct={t['gross_per_ct']:+}; q={t['q']}; "
            f"gross=${t['gross']:.4f}; fees=${feestr}=${sum(t['fees'])}; net=${t['net']:.4f} ({t['net_per_ct']*100:+.2f}c/ct)")

if __name__ == "__main__":
    raw = json.load(open(sys.argv[1]))
    allres = {}
    for p, games in raw["passes"].items():
        for gname, g in sorted(games.items()):
            res, skipped, bidinv = run_game(g)
            allres[(p, gname)] = res
            print(f"\n=== {p} {gname}  fetched GAME {g['GAME']['fetched_at']} SPREAD {g['SPREAD']['fetched_at']} TOTAL {g['TOTAL']['fetched_at']}")
            fams = sorted(set(t["fam"] for t in res))
            for f in fams:
                r = [t for t in res if t["fam"] == f]
                bg = max(r, key=lambda t: (t["gross_per_ct"], t["net_per_ct"]))
                bn = max(r, key=lambda t: (t["net_per_ct"], t["q"]))
                print(f"  {f}: checks={len(r)} gross>0={sum(t['gross']>0 for t in r)} net>0={sum(t['net']>0 for t in r)} "
                      f"gross=0:{sum(t['gross_per_ct']==0 for t in r)}")
                print(f"     best gross: {fmt(bg)}")
                print(f"     best net:   {fmt(bn)}")
            print(f"  total checks={len(res)} skipped(no leg)={skipped} net>0={sum(t['net']>0 for t in res)} gross>0={sum(t['gross']>0 for t in res)}")
            print(f"  bid inversions: {bidinv if bidinv else 'none'}")
            ml, spread, total = parse_game(g)
            print("  ML: " + "; ".join(f"{k} {m['yes_bid_dollars']}/{m['yes_ask_dollars']} (sz {m['yes_bid_size_fp']}/{m['yes_ask_size_fp']})" for k, m in sorted(ml.items())))
            def near(dct, lab):
                rows = [(abs((dec(m['yes_bid_dollars']) or 0) + (dec(m['yes_ask_dollars']) or 1) - 1), k, m) for k, m in dct.items()
                        if m['yes_bid_dollars'] is not None and m['yes_ask_dollars'] is not None]
                rows.sort(key=lambda r: r[0])
                return "; ".join(f"{lab}{k} {m['yes_bid_dollars']}/{m['yes_ask_dollars']} (sz {m['yes_bid_size_fp']}/{m['yes_ask_size_fp']})" for _, k, m in sorted(rows[:3], key=lambda r: r[1]))
            print("  TOTAL near 50c: " + near(total, "o"))
            for team in sorted(spread):
                print(f"  SPREAD {team} near 50c: " + near(spread[team], f"{team}>"))
    allt = [t for r in allres.values() for t in r]
    print(f"\nALL: checks={len(allt)} net>0={sum(t['net']>0 for t in allt)} gross>0={sum(t['gross']>0 for t in allt)} "
          f"gross==0={sum(t['gross_per_ct']==0 for t in allt)}")
    bg = max(allt, key=lambda t: (t["gross_per_ct"], t["net_per_ct"])); bn = max(allt, key=lambda t: (t["net_per_ct"], t["q"]))
    print("best gross overall:", fmt(bg)); print("best net overall:", fmt(bn))
    print("\nTABLE fam x pass: checks / gross>0 / gross==0 / net>0 / best gross c/ct / best net c/ct")
    for f in ["F1", "F2", "F3", "F4a", "F4b", "F5"]:
        for p in sorted(raw["passes"]):
            r = [t for (pp, _), rr in allres.items() if pp == p for t in rr if t["fam"] == f]
            print(f"  {f} {p}: {len(r)} / {sum(t['gross']>0 for t in r)} / {sum(t['gross_per_ct']==0 for t in r)} / {sum(t['net']>0 for t in r)} / "
                  f"{max(t['gross_per_ct'] for t in r)*100:+.0f} / {max(t['net_per_ct'] for t in r)*100:+.2f}")
    # persistence: keys with gross>=0 in consecutive passes
    ps = sorted(raw["passes"])
    for p1, p2 in zip(ps, ps[1:]):
        for gname in sorted(raw["passes"][p1]):
            if gname not in raw["passes"][p2]: continue
            k1 = {t["key"] for t in allres[(p1, gname)] if t["gross_per_ct"] >= 0}
            k2 = {t["key"] for t in allres[(p2, gname)] if t["gross_per_ct"] >= 0}
            print(f"persist {gname} {p1}->{p2}: gross>=0 keys {p1}={sorted(k1)} {p2}={sorted(k2)} both={sorted(k1 & k2)}")
```

### Full output of `python3 checks.py agent-B-raw.json`

```text

=== p1 INDWAS  fetched GAME 2026-12-11T01:50:51.753069368Z SPREAD 2026-12-11T01:50:57.813491456Z TOTAL 2026-12-11T01:50:57.766894647Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML IND @0.5300 (sz 0.43) + YES ML WAS @0.4800 (sz 2488.23); sum=1.0100 gross/ct=-0.0100; q=0.43; gross=$-0.0043; fees=$0.01+0.01=$0.02; net=$-0.0243 (-5.65c/ct)
     best net:   F1: YES ML IND @0.5300 (sz 0.43) + YES ML WAS @0.4800 (sz 2488.23); sum=1.0100 gross/ct=-0.0100; q=0.43; gross=$-0.0043; fees=$0.01+0.01=$0.02; net=$-0.0243 (-5.65c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML IND @0.4800 (sz 202.36) + NO ML WAS @0.5300 (sz 252.17); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
     best net:   F2: NO ML IND @0.4800 (sz 202.36) + NO ML WAS @0.5300 (sz 252.17); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
  F3: checks=351 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o251.5 @0.0200 (sz 43.00) + NO o253.5 @0.9900 (sz 220.90); sum=1.0100 gross/ct=-0.0100; q=43.00; gross=$-0.4300; fees=$0.06+0.03=$0.09; net=$-0.5200 (-1.21c/ct)
     best net:   F3: YES o251.5 @0.0200 (sz 43.00) + NO o253.5 @0.9900 (sz 220.90); sum=1.0100 gross/ct=-0.0100; q=43.00; gross=$-0.4300; fees=$0.06+0.03=$0.09; net=$-0.5200 (-1.21c/ct)
  F4a: checks=123 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES WAS>15.5 @0.0200 (sz 3777.43) + NO WAS>17.5 @0.9900 (sz 0.01); sum=1.0100 gross/ct=-0.0100; q=0.01; gross=$-0.0001; fees=$0.01+0.01=$0.02; net=$-0.0201 (-201.00c/ct)
     best net:   F4a: YES WAS>13.5 @0.0300 (sz 776.17) + NO WAS>15.5 @0.9900 (sz 784.00); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.21+0.07=$0.28; net=$-2.2800 (-2.28c/ct)
  F4b: checks=23 gross>0=1 net>0=0 gross=0:0
     best gross: F4b: YES ML IND @0.5300 (sz 0.43) + NO IND>1.5 @0.4600 (sz 277.12); sum=0.9900 gross/ct=+0.0100; q=0.43; gross=$0.0043; fees=$0.01+0.01=$0.02; net=$-0.0157 (-3.65c/ct)
     best net:   F4b: YES ML IND @0.5300 (sz 0.43) + NO IND>1.5 @0.4600 (sz 277.12); sum=0.9900 gross/ct=+0.0100; q=0.43; gross=$0.0043; fees=$0.01+0.01=$0.02; net=$-0.0157 (-3.65c/ct)
  F5: checks=153 gross>0=1 net>0=0 gross=0:0
     best gross: F5: NO IND>1.5 @0.4600 (sz 277.12) + NO ML WAS @0.5300 (sz 252.17); sum=0.9900 gross/ct=+0.0100; q=100; gross=$1.0000; fees=$1.74+1.75=$3.49; net=$-2.4900 (-2.49c/ct)
     best net:   F5: NO IND>1.5 @0.4600 (sz 277.12) + NO ML WAS @0.5300 (sz 252.17); sum=0.9900 gross/ct=+0.0100; q=100; gross=$1.0000; fees=$1.74+1.75=$3.49; net=$-2.4900 (-2.49c/ct)
  total checks=652 skipped(no leg)=350 net>0=0 gross>0=2
  bid inversions: ['ML-vs-SPREAD bid IND>1.5=0.5400 > ML IND=0.5200']
  ML: IND 0.5200/0.5300 (sz 202.36/0.43); WAS 0.4700/0.4800 (sz 252.17/2488.23)
  TOTAL near 50c: o215.5 0.5600/0.5700 (sz 3107.00/4.00); o217.5 0.4900/0.5000 (sz 3144.00/196.09); o219.5 0.4100/0.4200 (sz 3207.00/195.45)
  SPREAD IND near 50c: IND>1.5 0.5400/0.5500 (sz 277.12/3856.01); IND>2.5 0.4800/0.4900 (sz 985.90/117.00); IND>3.5 0.4400/0.4500 (sz 271.23/827.01)
  SPREAD WAS near 50c: WAS>1.5 0.3900/0.4000 (sz 0.01/4902.40); WAS>2.5 0.3300/0.3400 (sz 784.01/280.52); WAS>3.5 0.3000/0.3100 (sz 0.01/2076.44)

=== p1 NOPBKN  fetched GAME 2026-12-11T01:50:57.792653035Z SPREAD 2026-12-11T01:51:02.522867009Z TOTAL 2026-12-11T01:51:02.791857715Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML BKN @0.4800 (sz 272640.08) + YES ML NOP @0.5300 (sz 328082.65); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
     best net:   F1: YES ML BKN @0.4800 (sz 272640.08) + YES ML NOP @0.5300 (sz 328082.65); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML BKN @0.5300 (sz 196296.28) + NO ML NOP @0.4800 (sz 141827.79); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
     best net:   F2: NO ML BKN @0.5300 (sz 196296.28) + NO ML NOP @0.4800 (sz 141827.79); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
  F3: checks=325 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o248.5 @0.0200 (sz 4196.00) + NO o250.5 @0.9900 (sz 1611.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F3: YES o248.5 @0.0200 (sz 4196.00) + NO o250.5 @0.9900 (sz 1611.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4a: checks=182 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES BKN>19.5 @0.0300 (sz 1495.16) + NO BKN>21.5 @0.9900 (sz 5147.45); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.21+0.07=$0.28; net=$-2.2800 (-2.28c/ct)
     best net:   F4a: YES BKN>19.5 @0.0300 (sz 1495.16) + NO BKN>21.5 @0.9900 (sz 5147.45); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.21+0.07=$0.28; net=$-2.2800 (-2.28c/ct)
  F4b: checks=28 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML BKN @0.4800 (sz 272640.08) + NO BKN>1.5 @0.5500 (sz 44595.03); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.75+1.74=$3.49; net=$-6.4900 (-6.49c/ct)
     best net:   F4b: YES ML BKN @0.4800 (sz 272640.08) + NO BKN>1.5 @0.5500 (sz 44595.03); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.75+1.74=$3.49; net=$-6.4900 (-6.49c/ct)
  F5: checks=224 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO BKN>1.5 @0.5500 (sz 44595.03) + NO ML NOP @0.4800 (sz 141827.79); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.74+1.75=$3.49; net=$-6.4900 (-6.49c/ct)
     best net:   F5: NO BKN>1.5 @0.5500 (sz 44595.03) + NO ML NOP @0.4800 (sz 141827.79); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.74+1.75=$3.49; net=$-6.4900 (-6.49c/ct)
  total checks=761 skipped(no leg)=241 net>0=0 gross>0=0
  bid inversions: none
  ML: BKN 0.4700/0.4800 (sz 196296.28/272640.08); NOP 0.5200/0.5300 (sz 141827.79/328082.65)
  TOTAL near 50c: o214.5 0.5500/0.5600 (sz 1512.57/66343.92); o216.5 0.4800/0.4900 (sz 5540.35/65149.09); o218.5 0.4200/0.4300 (sz 813.69/14084.93)
  SPREAD BKN near 50c: BKN>1.5 0.4500/0.4600 (sz 44595.03/15805.21); BKN>2.5 0.4100/0.4200 (sz 3875.00/22766.28); BKN>3.5 0.3700/0.3800 (sz 3937.00/4731.66)
  SPREAD NOP near 50c: NOP>1.5 0.4800/0.4900 (sz 12796.72/5023.06); NOP>2.5 0.4500/0.4600 (sz 2238.00/29741.38); NOP>3.5 0.4100/0.4200 (sz 3617.00/20839.09)

=== p1 NYKCHA  fetched GAME 2026-12-11T01:50:57.798787266Z SPREAD 2026-12-11T01:50:57.784670787Z TOTAL 2026-12-11T01:50:57.796601569Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML CHA @0.6400 (sz 86496.16) + YES ML NYK @0.3700 (sz 339843.34); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.64=$3.26; net=$-4.2600 (-4.26c/ct)
     best net:   F1: YES ML CHA @0.6400 (sz 86496.16) + YES ML NYK @0.3700 (sz 339843.34); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.64=$3.26; net=$-4.2600 (-4.26c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML CHA @0.3700 (sz 142198.13) + NO ML NYK @0.6400 (sz 37322.30); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.64+1.62=$3.26; net=$-4.2600 (-4.26c/ct)
     best net:   F2: NO ML CHA @0.3700 (sz 142198.13) + NO ML NYK @0.6400 (sz 37322.30); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.64+1.62=$3.26; net=$-4.2600 (-4.26c/ct)
  F3: checks=105 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o206.5 @0.9900 (sz 2207.90) + NO o208.5 @0.0300 (sz 2783.20); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.07+0.21=$0.28; net=$-2.2800 (-2.28c/ct)
     best net:   F3: YES o206.5 @0.9900 (sz 2207.90) + NO o208.5 @0.0300 (sz 2783.20); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.07+0.21=$0.28; net=$-2.2800 (-2.28c/ct)
  F4a: checks=157 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES NYK>15.5 @0.0200 (sz 4308.19) + NO NYK>17.5 @0.9900 (sz 761.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F4a: YES NYK>15.5 @0.0200 (sz 4308.19) + NO NYK>17.5 @0.9900 (sz 761.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4b: checks=26 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML CHA @0.6400 (sz 86496.16) + NO CHA>1.5 @0.4000 (sz 5952.37); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.68=$3.30; net=$-7.3000 (-7.30c/ct)
     best net:   F4b: YES ML CHA @0.6400 (sz 86496.16) + NO CHA>1.5 @0.4000 (sz 5952.37); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.68=$3.30; net=$-7.3000 (-7.30c/ct)
  F5: checks=194 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO CHA>1.5 @0.4000 (sz 5952.37) + NO ML NYK @0.6400 (sz 37322.30); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.68+1.62=$3.30; net=$-7.3000 (-7.30c/ct)
     best net:   F5: NO CHA>1.5 @0.4000 (sz 5952.37) + NO ML NYK @0.6400 (sz 37322.30); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.68+1.62=$3.30; net=$-7.3000 (-7.30c/ct)
  total checks=484 skipped(no leg)=518 net>0=0 gross>0=0
  bid inversions: none
  ML: CHA 0.6300/0.6400 (sz 142198.13/86496.16); NYK 0.3600/0.3700 (sz 37322.30/339843.34)
  TOTAL near 50c: o226.5 0.5700/0.5800 (sz 1276.70/43531.39); o228.5 0.4900/0.5000 (sz 1949.00/51502.38); o230.5 0.4100/0.4200 (sz 1379.11/3838.89)
  SPREAD CHA near 50c: CHA>1.5 0.6000/0.6100 (sz 5952.37/5303.00); CHA>2.5 0.5500/0.5600 (sz 5995.74/835.30); CHA>4.5 0.4600/0.4700 (sz 53866.62/769.99)
  SPREAD NYK near 50c: NYK>1.5 0.3200/0.3300 (sz 7294.00/2607.26); NYK>2.5 0.2800/0.2900 (sz 9309.00/2645.51); NYK>3.5 0.2400/0.2500 (sz 2551.00/2395.38)

=== p1 PORDAL  fetched GAME 2026-12-11T01:51:02.64474788Z SPREAD 2026-12-11T01:51:02.656012688Z TOTAL 2026-12-11T01:51:03.030411158Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML DAL @0.6500 (sz 154581.95) + YES ML POR @0.3600 (sz 74513.36); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.6+1.62=$3.22; net=$-4.2200 (-4.22c/ct)
     best net:   F1: YES ML DAL @0.6500 (sz 154581.95) + YES ML POR @0.3600 (sz 74513.36); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.6+1.62=$3.22; net=$-4.2200 (-4.22c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML DAL @0.3600 (sz 51038.39) + NO ML POR @0.6500 (sz 73541.06); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.6=$3.22; net=$-4.2200 (-4.22c/ct)
     best net:   F2: NO ML DAL @0.3600 (sz 51038.39) + NO ML POR @0.6500 (sz 73541.06); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.6=$3.22; net=$-4.2200 (-4.22c/ct)
  F3: checks=300 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o208.5 @0.9900 (sz 3500.00) + NO o210.5 @0.0200 (sz 1253.90); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.07+0.14=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F3: YES o208.5 @0.9900 (sz 3500.00) + NO o210.5 @0.0200 (sz 1253.90); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.07+0.14=$0.21; net=$-1.2100 (-1.21c/ct)
  F4a: checks=227 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES POR>20.5 @0.0200 (sz 1024.00) + NO POR>22.5 @0.9900 (sz 774.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F4a: YES POR>20.5 @0.0200 (sz 1024.00) + NO POR>22.5 @0.9900 (sz 774.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4b: checks=31 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML POR @0.3600 (sz 74513.36) + NO POR>1.5 @0.6800 (sz 3269.24); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
     best net:   F4b: YES ML POR @0.3600 (sz 74513.36) + NO POR>1.5 @0.6800 (sz 3269.24); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
  F5: checks=269 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO ML DAL @0.3600 (sz 51038.39) + NO POR>1.5 @0.6800 (sz 3269.24); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
     best net:   F5: NO ML DAL @0.3600 (sz 51038.39) + NO POR>1.5 @0.6800 (sz 3269.24); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
  total checks=829 skipped(no leg)=202 net>0=0 gross>0=0
  bid inversions: none
  ML: DAL 0.6400/0.6500 (sz 51038.39/154581.95); POR 0.3500/0.3600 (sz 73541.06/74513.36)
  TOTAL near 50c: o238.5 0.5500/0.5600 (sz 3236.20/39277.37); o240.5 0.5000/0.5100 (sz 1469.55/9065.84); o242.5 0.4500/0.4600 (sz 684.87/38360.39)
  SPREAD DAL near 50c: DAL>3.5 0.5400/0.5500 (sz 6665.69/50148.75); DAL>4.5 0.5100/0.5200 (sz 3288.67/53707.01); DAL>5.5 0.4700/0.4800 (sz 6910.24/38492.00)
  SPREAD POR near 50c: POR>1.5 0.3200/0.3300 (sz 3269.24/2000.00); POR>2.5 0.3000/0.3100 (sz 918.99/7790.47); POR>3.5 0.2700/0.2800 (sz 3969.72/3875.98)

=== p2 INDWAS  fetched GAME 2026-12-11T01:51:34.512675877Z SPREAD 2026-12-11T01:51:29.933921288Z TOTAL 2026-12-11T01:51:29.927056744Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML IND @0.6000 (sz 41177.73) + YES ML WAS @0.4100 (sz 24265.38); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.68+1.7=$3.38; net=$-4.3800 (-4.38c/ct)
     best net:   F1: YES ML IND @0.6000 (sz 41177.73) + YES ML WAS @0.4100 (sz 24265.38); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.68+1.7=$3.38; net=$-4.3800 (-4.38c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML IND @0.4100 (sz 16685.99) + NO ML WAS @0.6000 (sz 27237.22); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.7+1.68=$3.38; net=$-4.3800 (-4.38c/ct)
     best net:   F2: NO ML IND @0.4100 (sz 16685.99) + NO ML WAS @0.6000 (sz 27237.22); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.7+1.68=$3.38; net=$-4.3800 (-4.38c/ct)
  F3: checks=351 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o251.5 @0.0200 (sz 3543.00) + NO o253.5 @0.9900 (sz 220.90); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F3: YES o251.5 @0.0200 (sz 3543.00) + NO o253.5 @0.9900 (sz 220.90); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4a: checks=128 gross>0=0 net>0=0 gross=0:1
     best gross: F4a: YES WAS>15.5 @0.0100 (sz 994.00) + NO WAS>17.5 @0.9900 (sz 0.01); sum=1.0000 gross/ct=+0.0000; q=0.01; gross=$0.0000; fees=$0.01+0.01=$0.02; net=$-0.0200 (-200.00c/ct)
     best net:   F4a: YES WAS>11.5 @0.0400 (sz 1184.00) + NO WAS>13.5 @0.9900 (sz 3296.47); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$0.27+0.07=$0.34; net=$-3.3400 (-3.34c/ct)
  F4b: checks=23 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML IND @0.6000 (sz 41177.73) + NO IND>1.5 @0.4300 (sz 0.01); sum=1.0300 gross/ct=-0.0300; q=0.01; gross=$-0.0003; fees=$0.01+0.01=$0.02; net=$-0.0203 (-203.00c/ct)
     best net:   F4b: YES ML WAS @0.4100 (sz 24265.38) + NO WAS>1.5 @0.6500 (sz 1331.59); sum=1.0600 gross/ct=-0.0600; q=100; gross=$-6.0000; fees=$1.7+1.6=$3.3; net=$-9.3000 (-9.30c/ct)
  F5: checks=149 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO IND>1.5 @0.4300 (sz 0.01) + NO ML WAS @0.6000 (sz 27237.22); sum=1.0300 gross/ct=-0.0300; q=0.01; gross=$-0.0003; fees=$0.01+0.01=$0.02; net=$-0.0203 (-203.00c/ct)
     best net:   F5: NO ML IND @0.4100 (sz 16685.99) + NO WAS>1.5 @0.6500 (sz 1331.59); sum=1.0600 gross/ct=-0.0600; q=100; gross=$-6.0000; fees=$1.7+1.6=$3.3; net=$-9.3000 (-9.30c/ct)
  total checks=653 skipped(no leg)=349 net>0=0 gross>0=0
  bid inversions: none
  ML: IND 0.5900/0.6000 (sz 16685.99/41177.73); WAS 0.4000/0.4100 (sz 27237.22/24265.38)
  TOTAL near 50c: o215.5 0.5500/0.5600 (sz 1531.69/504.00); o217.5 0.4700/0.4900 (sz 1429.28/1294.00); o219.5 0.3900/0.4100 (sz 1534.77/1480.19)
  SPREAD IND near 50c: IND>1.5 0.5700/0.5800 (sz 0.01/1721.05); IND>2.5 0.5100/0.5200 (sz 526.51/652.17); IND>3.5 0.4700/0.4800 (sz 75.00/1496.88)
  SPREAD WAS near 50c: WAS>1.5 0.3500/0.3600 (sz 1331.59/2289.01); WAS>2.5 0.3000/0.3100 (sz 1076.49/0.01); WAS>3.5 0.2600/0.2700 (sz 4199.07/0.01)

=== p2 NOPBKN  fetched GAME 2026-12-11T01:51:34.536867469Z SPREAD 2026-12-11T01:51:34.535262032Z TOTAL 2026-12-11T01:51:34.555682343Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML BKN @0.4800 (sz 272352.61) + YES ML NOP @0.5300 (sz 327451.38); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
     best net:   F1: YES ML BKN @0.4800 (sz 272352.61) + YES ML NOP @0.5300 (sz 327451.38); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML BKN @0.5300 (sz 196296.28) + NO ML NOP @0.4800 (sz 141820.79); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
     best net:   F2: NO ML BKN @0.5300 (sz 196296.28) + NO ML NOP @0.4800 (sz 141820.79); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
  F3: checks=325 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o248.5 @0.0200 (sz 4196.00) + NO o250.5 @0.9900 (sz 1611.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F3: YES o248.5 @0.0200 (sz 4196.00) + NO o250.5 @0.9900 (sz 1611.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4a: checks=182 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES BKN>19.5 @0.0300 (sz 1495.16) + NO BKN>21.5 @0.9900 (sz 5147.45); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.21+0.07=$0.28; net=$-2.2800 (-2.28c/ct)
     best net:   F4a: YES BKN>19.5 @0.0300 (sz 1495.16) + NO BKN>21.5 @0.9900 (sz 5147.45); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.21+0.07=$0.28; net=$-2.2800 (-2.28c/ct)
  F4b: checks=28 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML BKN @0.4800 (sz 272352.61) + NO BKN>1.5 @0.5500 (sz 44595.03); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.75+1.74=$3.49; net=$-6.4900 (-6.49c/ct)
     best net:   F4b: YES ML BKN @0.4800 (sz 272352.61) + NO BKN>1.5 @0.5500 (sz 44595.03); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.75+1.74=$3.49; net=$-6.4900 (-6.49c/ct)
  F5: checks=224 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO BKN>1.5 @0.5500 (sz 44595.03) + NO ML NOP @0.4800 (sz 141820.79); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.74+1.75=$3.49; net=$-6.4900 (-6.49c/ct)
     best net:   F5: NO BKN>1.5 @0.5500 (sz 44595.03) + NO ML NOP @0.4800 (sz 141820.79); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.74+1.75=$3.49; net=$-6.4900 (-6.49c/ct)
  total checks=761 skipped(no leg)=241 net>0=0 gross>0=0
  bid inversions: none
  ML: BKN 0.4700/0.4800 (sz 196296.28/272352.61); NOP 0.5200/0.5300 (sz 141820.79/327451.38)
  TOTAL near 50c: o214.5 0.5500/0.5600 (sz 1512.57/66343.92); o216.5 0.4800/0.4900 (sz 5540.35/65149.09); o218.5 0.4200/0.4300 (sz 813.69/14484.93)
  SPREAD BKN near 50c: BKN>1.5 0.4500/0.4600 (sz 44595.03/15900.45); BKN>2.5 0.4100/0.4200 (sz 3875.00/22861.56); BKN>3.5 0.3700/0.3800 (sz 3937.00/4531.66)
  SPREAD NOP near 50c: NOP>1.5 0.4800/0.4900 (sz 12796.72/5023.06); NOP>2.5 0.4500/0.4600 (sz 2238.00/29741.38); NOP>3.5 0.4100/0.4200 (sz 3617.00/20839.09)

=== p2 NYKCHA  fetched GAME 2026-12-11T01:51:29.947189772Z SPREAD 2026-12-11T01:51:29.925071317Z TOTAL 2026-12-11T01:51:29.937226739Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML CHA @0.6400 (sz 85403.19) + YES ML NYK @0.3700 (sz 344843.74); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.64=$3.26; net=$-4.2600 (-4.26c/ct)
     best net:   F1: YES ML CHA @0.6400 (sz 85403.19) + YES ML NYK @0.3700 (sz 344843.74); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.64=$3.26; net=$-4.2600 (-4.26c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML CHA @0.3700 (sz 142110.67) + NO ML NYK @0.6400 (sz 39501.35); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.64+1.62=$3.26; net=$-4.2600 (-4.26c/ct)
     best net:   F2: NO ML CHA @0.3700 (sz 142110.67) + NO ML NYK @0.6400 (sz 39501.35); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.64+1.62=$3.26; net=$-4.2600 (-4.26c/ct)
  F3: checks=120 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o206.5 @0.9900 (sz 5207.90) + NO o208.5 @0.0300 (sz 2767.46); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.07+0.21=$0.28; net=$-2.2800 (-2.28c/ct)
     best net:   F3: YES o206.5 @0.9900 (sz 5207.90) + NO o208.5 @0.0300 (sz 2767.46); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.07+0.21=$0.28; net=$-2.2800 (-2.28c/ct)
  F4a: checks=157 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES NYK>15.5 @0.0200 (sz 4261.40) + NO NYK>17.5 @0.9900 (sz 761.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F4a: YES NYK>15.5 @0.0200 (sz 4261.40) + NO NYK>17.5 @0.9900 (sz 761.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4b: checks=26 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML CHA @0.6400 (sz 85403.19) + NO CHA>1.5 @0.4000 (sz 5832.37); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.68=$3.30; net=$-7.3000 (-7.30c/ct)
     best net:   F4b: YES ML CHA @0.6400 (sz 85403.19) + NO CHA>1.5 @0.4000 (sz 5832.37); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.68=$3.30; net=$-7.3000 (-7.30c/ct)
  F5: checks=194 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO CHA>1.5 @0.4000 (sz 5832.37) + NO ML NYK @0.6400 (sz 39501.35); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.68+1.62=$3.30; net=$-7.3000 (-7.30c/ct)
     best net:   F5: NO CHA>1.5 @0.4000 (sz 5832.37) + NO ML NYK @0.6400 (sz 39501.35); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.68+1.62=$3.30; net=$-7.3000 (-7.30c/ct)
  total checks=499 skipped(no leg)=532 net>0=0 gross>0=0
  bid inversions: none
  ML: CHA 0.6300/0.6400 (sz 142110.67/85403.19); NYK 0.3600/0.3700 (sz 39501.35/344843.74)
  TOTAL near 50c: o226.5 0.5600/0.5700 (sz 3044.69/42883.45); o228.5 0.4900/0.5000 (sz 1228.00/55273.38); o236.5 0.0100/0.9900 (sz 3001.00/3003.00)
  SPREAD CHA near 50c: CHA>1.5 0.6000/0.6100 (sz 5832.37/4693.00); CHA>2.5 0.5500/0.5600 (sz 7555.74/1295.30); CHA>4.5 0.4600/0.4700 (sz 53866.62/769.99)
  SPREAD NYK near 50c: NYK>1.5 0.3200/0.3300 (sz 2810.00/2468.26); NYK>2.5 0.2800/0.2900 (sz 9309.00/2445.51); NYK>3.5 0.2400/0.2500 (sz 2551.00/2150.01)

=== p2 PORDAL  fetched GAME 2026-12-11T01:51:39.135450562Z SPREAD 2026-12-11T01:51:38.92004445Z TOTAL 2026-12-11T01:51:39.001625842Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML DAL @0.6500 (sz 203807.02) + YES ML POR @0.3600 (sz 72255.31); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.6+1.62=$3.22; net=$-4.2200 (-4.22c/ct)
     best net:   F1: YES ML DAL @0.6500 (sz 203807.02) + YES ML POR @0.3600 (sz 72255.31); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.6+1.62=$3.22; net=$-4.2200 (-4.22c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML DAL @0.3600 (sz 50997.55) + NO ML POR @0.6500 (sz 73684.61); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.6=$3.22; net=$-4.2200 (-4.22c/ct)
     best net:   F2: NO ML DAL @0.3600 (sz 50997.55) + NO ML POR @0.6500 (sz 73684.61); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.6=$3.22; net=$-4.2200 (-4.22c/ct)
  F3: checks=300 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o208.5 @0.9900 (sz 3500.00) + NO o210.5 @0.0200 (sz 1253.90); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.07+0.14=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F3: YES o208.5 @0.9900 (sz 3500.00) + NO o210.5 @0.0200 (sz 1253.90); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.07+0.14=$0.21; net=$-1.2100 (-1.21c/ct)
  F4a: checks=227 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES POR>20.5 @0.0200 (sz 1024.00) + NO POR>22.5 @0.9900 (sz 774.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F4a: YES POR>20.5 @0.0200 (sz 1024.00) + NO POR>22.5 @0.9900 (sz 774.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4b: checks=31 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML POR @0.3600 (sz 72255.31) + NO POR>1.5 @0.6800 (sz 3269.24); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
     best net:   F4b: YES ML POR @0.3600 (sz 72255.31) + NO POR>1.5 @0.6800 (sz 3269.24); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
  F5: checks=269 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO ML DAL @0.3600 (sz 50997.55) + NO POR>1.5 @0.6800 (sz 3269.24); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
     best net:   F5: NO ML DAL @0.3600 (sz 50997.55) + NO POR>1.5 @0.6800 (sz 3269.24); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
  total checks=829 skipped(no leg)=202 net>0=0 gross>0=0
  bid inversions: none
  ML: DAL 0.6400/0.6500 (sz 50997.55/203807.02); POR 0.3500/0.3600 (sz 73684.61/72255.31)
  TOTAL near 50c: o238.5 0.5500/0.5600 (sz 3236.20/39477.37); o240.5 0.5000/0.5100 (sz 1669.55/9065.84); o242.5 0.4500/0.4600 (sz 884.87/38360.39)
  SPREAD DAL near 50c: DAL>3.5 0.5400/0.5500 (sz 6785.69/50146.75); DAL>4.5 0.5100/0.5200 (sz 3288.67/53707.01); DAL>5.5 0.4700/0.4800 (sz 6910.24/38407.62)
  SPREAD POR near 50c: POR>1.5 0.3200/0.3300 (sz 3269.24/2000.00); POR>2.5 0.3000/0.3100 (sz 918.99/7990.47); POR>3.5 0.2700/0.2800 (sz 3969.72/3875.98)

=== p3 INDWAS  fetched GAME 2026-12-11T01:53:10.488398677Z SPREAD 2026-12-11T01:53:10.4569448Z TOTAL 2026-12-11T01:53:10.57536288Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML IND @0.6200 (sz 195508.75) + YES ML WAS @0.3900 (sz 267082.33); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.65+1.67=$3.32; net=$-4.3200 (-4.32c/ct)
     best net:   F1: YES ML IND @0.6200 (sz 195508.75) + YES ML WAS @0.3900 (sz 267082.33); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.65+1.67=$3.32; net=$-4.3200 (-4.32c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML IND @0.3900 (sz 120812.49) + NO ML WAS @0.6200 (sz 112090.42); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.67+1.65=$3.32; net=$-4.3200 (-4.32c/ct)
     best net:   F2: NO ML IND @0.3900 (sz 120812.49) + NO ML WAS @0.6200 (sz 112090.42); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.67+1.65=$3.32; net=$-4.3200 (-4.32c/ct)
  F3: checks=351 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o251.5 @0.0200 (sz 4514.02) + NO o253.5 @0.9900 (sz 220.90); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F3: YES o251.5 @0.0200 (sz 4514.02) + NO o253.5 @0.9900 (sz 220.90); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4a: checks=119 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES WAS>11.5 @0.0300 (sz 1320.00) + NO WAS>13.5 @0.9900 (sz 6521.65); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.21+0.07=$0.28; net=$-2.2800 (-2.28c/ct)
     best net:   F4a: YES WAS>11.5 @0.0300 (sz 1320.00) + NO WAS>13.5 @0.9900 (sz 6521.65); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.21+0.07=$0.28; net=$-2.2800 (-2.28c/ct)
  F4b: checks=22 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML IND @0.6200 (sz 195508.75) + NO IND>1.5 @0.4100 (sz 650.01); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.65+1.7=$3.35; net=$-6.3500 (-6.35c/ct)
     best net:   F4b: YES ML IND @0.6200 (sz 195508.75) + NO IND>1.5 @0.4100 (sz 650.01); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.65+1.7=$3.35; net=$-6.3500 (-6.35c/ct)
  F5: checks=134 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO IND>1.5 @0.4100 (sz 650.01) + NO ML WAS @0.6200 (sz 112090.42); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.7+1.65=$3.35; net=$-6.3500 (-6.35c/ct)
     best net:   F5: NO IND>1.5 @0.4100 (sz 650.01) + NO ML WAS @0.6200 (sz 112090.42); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.7+1.65=$3.35; net=$-6.3500 (-6.35c/ct)
  total checks=628 skipped(no leg)=374 net>0=0 gross>0=0
  bid inversions: none
  ML: IND 0.6100/0.6200 (sz 120812.49/195508.75); WAS 0.3800/0.3900 (sz 112090.42/267082.33)
  TOTAL near 50c: o215.5 0.5400/0.5500 (sz 9445.39/2682.00); o217.5 0.4700/0.4800 (sz 2421.00/18682.72); o219.5 0.3900/0.4000 (sz 2460.00/2725.02)
  SPREAD IND near 50c: IND>2.5 0.5300/0.5400 (sz 3655.01/12893.12); IND>3.5 0.4800/0.4900 (sz 3466.01/13054.97); IND>4.5 0.4400/0.4500 (sz 500.01/16884.19)
  SPREAD WAS near 50c: WAS>1.5 0.3300/0.3400 (sz 2281.94/2002.89); WAS>2.5 0.2800/0.2900 (sz 6719.57/857.37); WAS>3.5 0.2400/0.2500 (sz 6605.47/1356.08)

=== p3 NOPBKN  fetched GAME 2026-12-11T01:53:15.521178978Z SPREAD 2026-12-11T01:53:15.499319896Z TOTAL 2026-12-11T01:53:15.542995225Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML BKN @0.4800 (sz 272600.66) + YES ML NOP @0.5300 (sz 334310.55); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
     best net:   F1: YES ML BKN @0.4800 (sz 272600.66) + YES ML NOP @0.5300 (sz 334310.55); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML BKN @0.5300 (sz 196257.64) + NO ML NOP @0.4800 (sz 141820.79); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
     best net:   F2: NO ML BKN @0.5300 (sz 196257.64) + NO ML NOP @0.4800 (sz 141820.79); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.75+1.75=$3.50; net=$-4.5000 (-4.50c/ct)
  F3: checks=325 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o248.5 @0.0200 (sz 4196.00) + NO o250.5 @0.9900 (sz 1611.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F3: YES o248.5 @0.0200 (sz 4196.00) + NO o250.5 @0.9900 (sz 1611.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4a: checks=182 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES BKN>19.5 @0.0300 (sz 1495.16) + NO BKN>21.5 @0.9900 (sz 5147.45); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.21+0.07=$0.28; net=$-2.2800 (-2.28c/ct)
     best net:   F4a: YES BKN>19.5 @0.0300 (sz 1495.16) + NO BKN>21.5 @0.9900 (sz 5147.45); sum=1.0200 gross/ct=-0.0200; q=100; gross=$-2.0000; fees=$0.21+0.07=$0.28; net=$-2.2800 (-2.28c/ct)
  F4b: checks=28 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML BKN @0.4800 (sz 272600.66) + NO BKN>1.5 @0.5500 (sz 44517.03); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.75+1.74=$3.49; net=$-6.4900 (-6.49c/ct)
     best net:   F4b: YES ML BKN @0.4800 (sz 272600.66) + NO BKN>1.5 @0.5500 (sz 44517.03); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.75+1.74=$3.49; net=$-6.4900 (-6.49c/ct)
  F5: checks=224 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO BKN>1.5 @0.5500 (sz 44517.03) + NO ML NOP @0.4800 (sz 141820.79); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.74+1.75=$3.49; net=$-6.4900 (-6.49c/ct)
     best net:   F5: NO BKN>1.5 @0.5500 (sz 44517.03) + NO ML NOP @0.4800 (sz 141820.79); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$1.74+1.75=$3.49; net=$-6.4900 (-6.49c/ct)
  total checks=761 skipped(no leg)=241 net>0=0 gross>0=0
  bid inversions: none
  ML: BKN 0.4700/0.4800 (sz 196257.64/272600.66); NOP 0.5200/0.5300 (sz 141820.79/334310.55)
  TOTAL near 50c: o214.5 0.5500/0.5600 (sz 1491.18/62343.92); o216.5 0.4800/0.4900 (sz 5540.35/61149.09); o218.5 0.4200/0.4300 (sz 813.69/14484.93)
  SPREAD BKN near 50c: BKN>1.5 0.4500/0.4600 (sz 44517.03/15853.57); BKN>2.5 0.4100/0.4200 (sz 3875.00/22861.56); BKN>3.5 0.3700/0.3800 (sz 3937.00/4731.66)
  SPREAD NOP near 50c: NOP>1.5 0.4800/0.4900 (sz 13203.70/5013.27); NOP>2.5 0.4500/0.4600 (sz 2238.00/29741.38); NOP>3.5 0.4100/0.4200 (sz 3617.00/20839.09)

=== p3 NYKCHA  fetched GAME 2026-12-11T01:53:15.570006837Z SPREAD 2026-12-11T01:53:15.529978191Z TOTAL 2026-12-11T01:53:15.544590439Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML CHA @0.7000 (sz 29.67) + YES ML NYK @0.3100 (sz 0.01); sum=1.0100 gross/ct=-0.0100; q=0.01; gross=$-0.0001; fees=$0.01+0.01=$0.02; net=$-0.0201 (-201.00c/ct)
     best net:   F1: YES ML CHA @0.7000 (sz 29.67) + YES ML NYK @0.3100 (sz 0.01); sum=1.0100 gross/ct=-0.0100; q=0.01; gross=$-0.0001; fees=$0.01+0.01=$0.02; net=$-0.0201 (-201.00c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML CHA @0.3100 (sz 0.72) + NO ML NYK @0.7000 (sz 101.84); sum=1.0100 gross/ct=-0.0100; q=0.72; gross=$-0.0072; fees=$0.02+0.02=$0.04; net=$-0.0472 (-6.56c/ct)
     best net:   F2: NO ML CHA @0.3100 (sz 0.72) + NO ML NYK @0.7000 (sz 101.84); sum=1.0100 gross/ct=-0.0100; q=0.72; gross=$-0.0072; fees=$0.02+0.02=$0.04; net=$-0.0472 (-6.56c/ct)
  F3: checks=136 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o204.5 @0.9900 (sz 240.00) + NO o206.5 @0.0400 (sz 523.00); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$0.07+0.27=$0.34; net=$-3.3400 (-3.34c/ct)
     best net:   F3: YES o204.5 @0.9900 (sz 240.00) + NO o206.5 @0.0400 (sz 523.00); sum=1.0300 gross/ct=-0.0300; q=100; gross=$-3.0000; fees=$0.07+0.27=$0.34; net=$-3.3400 (-3.34c/ct)
  F4a: checks=144 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES NYK>13.5 @0.0300 (sz 0.01) + NO NYK>15.5 @0.9900 (sz 10.00); sum=1.0200 gross/ct=-0.0200; q=0.01; gross=$-0.0002; fees=$0.01+0.01=$0.02; net=$-0.0202 (-202.00c/ct)
     best net:   F4a: YES NYK>13.5 @0.0300 (sz 0.01) + NO NYK>15.5 @0.9900 (sz 10.00); sum=1.0200 gross/ct=-0.0200; q=0.01; gross=$-0.0002; fees=$0.01+0.01=$0.02; net=$-0.0202 (-202.00c/ct)
  F4b: checks=25 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML CHA @0.7000 (sz 29.67) + NO CHA>1.5 @0.3300 (sz 0.01); sum=1.0300 gross/ct=-0.0300; q=0.01; gross=$-0.0003; fees=$0.01+0.01=$0.02; net=$-0.0203 (-203.00c/ct)
     best net:   F4b: YES ML CHA @0.7000 (sz 29.67) + NO CHA>1.5 @0.3300 (sz 0.01); sum=1.0300 gross/ct=-0.0300; q=0.01; gross=$-0.0003; fees=$0.01+0.01=$0.02; net=$-0.0203 (-203.00c/ct)
  F5: checks=181 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO ML CHA @0.3100 (sz 0.72) + NO NYK>1.5 @0.7200 (sz 1.00); sum=1.0300 gross/ct=-0.0300; q=0.72; gross=$-0.0216; fees=$0.02+0.02=$0.04; net=$-0.0616 (-8.56c/ct)
     best net:   F5: NO ML CHA @0.3100 (sz 0.72) + NO NYK>1.5 @0.7200 (sz 1.00); sum=1.0300 gross/ct=-0.0300; q=0.72; gross=$-0.0216; fees=$0.02+0.02=$0.04; net=$-0.0616 (-8.56c/ct)
  total checks=488 skipped(no leg)=543 net>0=0 gross>0=0
  bid inversions: ['TOTAL bid o198.5=0.9900 > o182.5=0.9700', 'TOTAL bid o200.5=0.9900 > o182.5=0.9700', 'TOTAL bid o202.5=0.9900 > o182.5=0.9700', 'TOTAL bid o204.5=0.9800 > o182.5=0.9700', 'TOTAL bid o198.5=0.9900 > o184.5=0.9700', 'TOTAL bid o200.5=0.9900 > o184.5=0.9700', 'TOTAL bid o202.5=0.9900 > o184.5=0.9700', 'TOTAL bid o204.5=0.9800 > o184.5=0.9700', 'TOTAL bid o188.5=0.9700 > o186.5=0.9600', 'TOTAL bid o190.5=0.9700 > o186.5=0.9600', 'TOTAL bid o192.5=0.9700 > o186.5=0.9600', 'TOTAL bid o194.5=0.9700 > o186.5=0.9600', 'TOTAL bid o196.5=0.9700 > o186.5=0.9600', 'TOTAL bid o198.5=0.9900 > o186.5=0.9600', 'TOTAL bid o200.5=0.9900 > o186.5=0.9600', 'TOTAL bid o202.5=0.9900 > o186.5=0.9600', 'TOTAL bid o204.5=0.9800 > o186.5=0.9600', 'TOTAL bid o198.5=0.9900 > o188.5=0.9700', 'TOTAL bid o200.5=0.9900 > o188.5=0.9700', 'TOTAL bid o202.5=0.9900 > o188.5=0.9700', 'TOTAL bid o204.5=0.9800 > o188.5=0.9700', 'TOTAL bid o198.5=0.9900 > o190.5=0.9700', 'TOTAL bid o200.5=0.9900 > o190.5=0.9700', 'TOTAL bid o202.5=0.9900 > o190.5=0.9700', 'TOTAL bid o204.5=0.9800 > o190.5=0.9700', 'TOTAL bid o198.5=0.9900 > o192.5=0.9700', 'TOTAL bid o200.5=0.9900 > o192.5=0.9700', 'TOTAL bid o202.5=0.9900 > o192.5=0.9700', 'TOTAL bid o204.5=0.9800 > o192.5=0.9700', 'TOTAL bid o198.5=0.9900 > o194.5=0.9700', 'TOTAL bid o200.5=0.9900 > o194.5=0.9700', 'TOTAL bid o202.5=0.9900 > o194.5=0.9700', 'TOTAL bid o204.5=0.9800 > o194.5=0.9700', 'TOTAL bid o198.5=0.9900 > o196.5=0.9700', 'TOTAL bid o200.5=0.9900 > o196.5=0.9700', 'TOTAL bid o202.5=0.9900 > o196.5=0.9700', 'TOTAL bid o204.5=0.9800 > o196.5=0.9700']
  ML: CHA 0.6900/0.7000 (sz 0.72/29.67); NYK 0.3000/0.3100 (sz 101.84/0.01)
  TOTAL near 50c: o222.5 0.5200/0.6100 (sz 14.00/1.00); o224.5 0.4400/0.5300 (sz 43.00/41.00); o226.5 0.3500/0.4400 (sz 658.00/4.00)
  SPREAD CHA near 50c: CHA>2.5 0.6200/0.6300 (sz 0.01/224.01); CHA>4.5 0.5400/0.5500 (sz 0.01/184.00); CHA>6.5 0.4600/0.4700 (sz 0.01/156.00)
  SPREAD NYK near 50c: NYK>1.5 0.2800/0.2900 (sz 1.00/0.01); NYK>2.5 0.2400/0.2500 (sz 1.00/0.01); NYK>3.5 0.1800/0.2000 (sz 1.01/0.01)

=== p3 PORDAL  fetched GAME 2026-12-11T01:53:10.454939699Z SPREAD 2026-12-11T01:53:10.457838963Z TOTAL 2026-12-11T01:53:10.492780721Z
  F1: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F1: YES ML DAL @0.6500 (sz 153912.85) + YES ML POR @0.3600 (sz 47989.57); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.6+1.62=$3.22; net=$-4.2200 (-4.22c/ct)
     best net:   F1: YES ML DAL @0.6500 (sz 153912.85) + YES ML POR @0.3600 (sz 47989.57); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.6+1.62=$3.22; net=$-4.2200 (-4.22c/ct)
  F2: checks=1 gross>0=0 net>0=0 gross=0:0
     best gross: F2: NO ML DAL @0.3600 (sz 36773.88) + NO ML POR @0.6500 (sz 67168.78); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.6=$3.22; net=$-4.2200 (-4.22c/ct)
     best net:   F2: NO ML DAL @0.3600 (sz 36773.88) + NO ML POR @0.6500 (sz 67168.78); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$1.62+1.6=$3.22; net=$-4.2200 (-4.22c/ct)
  F3: checks=300 gross>0=0 net>0=0 gross=0:0
     best gross: F3: YES o208.5 @0.9900 (sz 3500.00) + NO o210.5 @0.0200 (sz 1071.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.07+0.14=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F3: YES o208.5 @0.9900 (sz 3500.00) + NO o210.5 @0.0200 (sz 1071.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.07+0.14=$0.21; net=$-1.2100 (-1.21c/ct)
  F4a: checks=227 gross>0=0 net>0=0 gross=0:0
     best gross: F4a: YES POR>20.5 @0.0200 (sz 1024.00) + NO POR>22.5 @0.9900 (sz 774.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
     best net:   F4a: YES POR>20.5 @0.0200 (sz 1024.00) + NO POR>22.5 @0.9900 (sz 774.00); sum=1.0100 gross/ct=-0.0100; q=100; gross=$-1.0000; fees=$0.14+0.07=$0.21; net=$-1.2100 (-1.21c/ct)
  F4b: checks=31 gross>0=0 net>0=0 gross=0:0
     best gross: F4b: YES ML POR @0.3600 (sz 47989.57) + NO POR>1.5 @0.6800 (sz 2514.01); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
     best net:   F4b: YES ML POR @0.3600 (sz 47989.57) + NO POR>1.5 @0.6800 (sz 2514.01); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
  F5: checks=269 gross>0=0 net>0=0 gross=0:0
     best gross: F5: NO ML DAL @0.3600 (sz 36773.88) + NO POR>1.5 @0.6800 (sz 2514.01); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
     best net:   F5: NO ML DAL @0.3600 (sz 36773.88) + NO POR>1.5 @0.6800 (sz 2514.01); sum=1.0400 gross/ct=-0.0400; q=100; gross=$-4.0000; fees=$1.62+1.53=$3.15; net=$-7.1500 (-7.15c/ct)
  total checks=829 skipped(no leg)=202 net>0=0 gross>0=0
  bid inversions: none
  ML: DAL 0.6400/0.6500 (sz 36773.88/153912.85); POR 0.3500/0.3600 (sz 67168.78/47989.57)
  TOTAL near 50c: o238.5 0.5500/0.5600 (sz 2320.21/30896.87); o240.5 0.5000/0.5100 (sz 2091.00/7067.80); o242.5 0.4400/0.4600 (sz 37381.00/35287.83)
  SPREAD DAL near 50c: DAL>3.5 0.5400/0.5500 (sz 8592.00/39368.01); DAL>4.5 0.5100/0.5200 (sz 6822.00/38707.01); DAL>5.5 0.4700/0.4800 (sz 9042.66/38092.00)
  SPREAD POR near 50c: POR>1.5 0.3200/0.3300 (sz 2514.01/2000.00); POR>2.5 0.3000/0.3100 (sz 500.01/4660.00); POR>3.5 0.2700/0.2800 (sz 3500.01/1775.00)

ALL: checks=8174 net>0=0 gross>0=2 gross==0=1
best gross overall: F5: NO IND>1.5 @0.4600 (sz 277.12) + NO ML WAS @0.5300 (sz 252.17); sum=0.9900 gross/ct=+0.0100; q=100; gross=$1.0000; fees=$1.74+1.75=$3.49; net=$-2.4900 (-2.49c/ct)
best net overall: F3: YES o251.5 @0.0200 (sz 43.00) + NO o253.5 @0.9900 (sz 220.90); sum=1.0100 gross/ct=-0.0100; q=43.00; gross=$-0.4300; fees=$0.06+0.03=$0.09; net=$-0.5200 (-1.21c/ct)

TABLE fam x pass: checks / gross>0 / gross==0 / net>0 / best gross c/ct / best net c/ct
  F1 p1: 4 / 0 / 0 / 0 / -1 / -4.22
  F1 p2: 4 / 0 / 0 / 0 / -1 / -4.22
  F1 p3: 4 / 0 / 0 / 0 / -1 / -4.22
  F2 p1: 4 / 0 / 0 / 0 / -1 / -4.22
  F2 p2: 4 / 0 / 0 / 0 / -1 / -4.22
  F2 p3: 4 / 0 / 0 / 0 / -1 / -4.22
  F3 p1: 1081 / 0 / 0 / 0 / -1 / -1.21
  F3 p2: 1096 / 0 / 0 / 0 / -1 / -1.21
  F3 p3: 1112 / 0 / 0 / 0 / -1 / -1.21
  F4a p1: 689 / 0 / 0 / 0 / -1 / -1.21
  F4a p2: 694 / 0 / 1 / 0 / +0 / -1.21
  F4a p3: 672 / 0 / 0 / 0 / -1 / -1.21
  F4b p1: 108 / 1 / 0 / 0 / +1 / -3.65
  F4b p2: 108 / 0 / 0 / 0 / -3 / -6.49
  F4b p3: 106 / 0 / 0 / 0 / -3 / -6.35
  F5 p1: 840 / 1 / 0 / 0 / +1 / -2.49
  F5 p2: 836 / 0 / 0 / 0 / -3 / -6.49
  F5 p3: 808 / 0 / 0 / 0 / -3 / -6.35
persist INDWAS p1->p2: gross>=0 keys p1=['NO IND>1.5+NO ML WAS', 'YES ML IND+NO IND>1.5'] p2=['YES WAS>15.5+NO WAS>17.5'] both=[]
persist NOPBKN p1->p2: gross>=0 keys p1=[] p2=[] both=[]
persist NYKCHA p1->p2: gross>=0 keys p1=[] p2=[] both=[]
persist PORDAL p1->p2: gross>=0 keys p1=[] p2=[] both=[]
persist INDWAS p2->p3: gross>=0 keys p2=['YES WAS>15.5+NO WAS>17.5'] p3=[] both=[]
persist NOPBKN p2->p3: gross>=0 keys p2=[] p3=[] both=[]
persist NYKCHA p2->p3: gross>=0 keys p2=[] p3=[] both=[]
persist PORDAL p2->p3: gross>=0 keys p2=[] p3=[] both=[]
```
