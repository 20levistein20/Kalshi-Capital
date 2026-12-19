# NBA in-game prop-ladder coherence: agent C (TORMIL, CLEMIA, plus OKCPHX around tip)

2026-12-11, 01:50-02:04Z, P6 research. This used the public connector only (`get_event_odds`, `get_market`,
`get_market_orderbook`). No orders were placed and nothing under `data/` was touched.

## Question and identity
For one player and one stat, with thresholds a < b, the identity is YES(a+) >= YES(b+). The trade buys YES a+ at its
displayed ask and NO b+ at 1 - YES-bid(b+), with size equal to the YES-bid size of b+. It pays at least $1, and $2 when
the final stat lands in [a, b). Pricing works as follows:
- q = min(both displayed ask sizes, 100).
- Taker fee per leg is `ceil_cent(0.07·q·p·(1-p))`, as in `engine/fees.py`.
- net = q·(1 - askYES_a - askNO_b) - fees, and gross = 1 - ask sum.

I checked every pair a < b inside each (game, stat, player) ladder and never paired across players or stats. A pair is
"priceable" only when YES a+ has an ask and b+ has a YES bid with positive size.

## Events read (fetched_at, UTC)
| Event | Pass 1 | Pass 1r (extra) | Pass 2 | Players | Rungs (p1/p2) | Pages |
|---|---|---|---|---:|---:|---|
| KXNBAPTS-26DEC10TORMIL | 01:50:51.20 | - | 01:53:14.45 | 13 | 47/47 | complete (more_available false) |
| KXNBAREB-26DEC10TORMIL | 01:50:59.56 | 01:52:05.90 | 01:53:14.47 | 12 | 50/50 | **page 1 only** (more_available true) |
| KXNBAAST-26DEC10TORMIL | 01:50:59.57 | - | 01:53:14.44 | 12 | 44/44 | complete |
| KXNBA3PT-26DEC10TORMIL | 01:50:59.61 | 01:52:26.96 | 01:53:14.46 | 10 | 50/50 | **page 1 only** |
| KXNBAPTS-26DEC10CLEMIA | 01:50:59.59 | - | 01:53:14.48 | 14 | 49/49 | complete |
| KXNBAREB-26DEC10CLEMIA | 01:51:21.66 (+p2 01:51:37.80) | - | 01:53:14.45 | 13 | 53/50 | p1: both pages (53 rungs); p2: page 1 only |
| KXNBAAST-26DEC10CLEMIA | 01:51:21.64 | - | 01:53:14.49 | 10 | 36/36 | complete |
| KXNBA3PT-26DEC10CLEMIA | 01:51:21.58 | - | 01:53:14.51 | 11 | 50/50 | **page 1 only** |
| KXNBAPTS-26DEC10OKCPHX | 01:51:21.65 | - | 01:53:14.51 | 15 | 50/50 | **page 1 only**; extra reads at 02:03:43.95 and 02:03:52.88 |

- **Pass gap.** Pass 2 started about 1 min 37 s to 2 min 23 s after pass 1, depending on the event.
- **Pagination.** Follow-up `cursor` calls failed with "pagination cursor is invalid, expired, or belongs to different
  credentials or filters" 5 times out of 6, on REB/3PT TORMIL (three tries), 3PT CLEMIA and PTS OKCPHX. Only REB CLEMIA
  page 2 (3 Donovan Mitchell rungs) came back. So the three "page 1 only" live events are missing their tail rungs.
  Rungs beyond page 1 were not checked. This makes some ladders partial, for example Jaime Jaquez Jr. REB with 2 rungs.
  Pairs inside the rungs that were read are still valid checks.
- **OKCPHX was not demonstrably live.** Its expected expiration is 05:00Z, which suggests tip about 02:00Z. The OKC
  moneyline (`KXNBAGAME-26DEC10OKCPHX-OKC`) stood at 0.59/0.60 at 01:51:57, 02:03:43 and 02:03:52. Only 5 of 50 prop rungs
  moved between pass 1 and pass 2, against 208 of 376 live TORMIL/CLEMIA rungs. Between 01:53 and 02:03, 30 of 50 moved,
  all by 1-3c. It is reported separately and kept out of the live counts.

## Counts
| Scope | Pair checks | Priceable | gross > 0 | gross = 0 | net > 0 |
|---|---:|---:|---:|---:|---:|
| Live pass 1 (TORMIL+CLEMIA) | 604 | 464 | 0 | 0 | 0 |
| Live pass 1r (REB+3PT TORMIL re-read) | 184 | 149 | 0 | 0 | 0 |
| Live pass 2 | 598 | 444 | 0 | 0 | 0 |
| **Live pass 1 + 2** | **1,202** | **908** | **0** | **0** | **0** |
| OKCPHX PTS (4 reads × 64 pairs) | 256 | 252 | 0 | 0 | 0 |

- **Unpriceable pairs (294 live).** In almost all of these the lower rung has no YES ask, because it was reached or is
  about to be reached (see below). A few have zero size on the b+ YES bid.
- **Gross distribution of live priceable pairs.** The median is -36c (-27c for adjacent rungs). Only 4 checks were at -1c,
  5 at -2c and 8 at -3c. 472 of the 908 were adjacent pairs.

## Best case
Every best case is a tail pair at 2-3c / 98-99c. That is the one-tick over-round at the penny boundary, not a stale rung.

- **Best gross: -1c, 4 checks, all 3PT TORMIL 4+/5+.**
  - Best net per contract: **Jaime Jaquez Jr. 3PT, pass 2 (01:53:14Z).**
    - Legs: YES `KXNBA3PT-26DEC10TORMIL-MILJJAQUEZ24-4` at 0.02 (ask size 345.78) and NO
      `KXNBA3PT-26DEC10TORMIL-MILJJAQUEZ24-5` at 0.99 (YES bid 0.01, size 399.93). q = 100.
    - Gross: 1 - 0.02 - 0.99 = -0.01, so -$1.00 on 100.
    - Fees: 0.07·100·0.02·0.98 = 0.1372, rounded up to $0.14. Then 0.07·100·0.99·0.01 = 0.0693, rounded up to $0.07.
    - **Net = -1.00 - 0.14 - 0.07 = -$1.21 (-1.21c/ct).**
  - Scottie Barnes 3PT 4+/5+, pass 1:
    - YES at 0.02 ×356.95 and NO at 0.99 ×92, so q = 92.
    - Fees: 0.1262 → 0.13 and 0.0638 → 0.07.
    - Net = -0.92 - 0.20 = **-$1.12 (-1.22c/ct)**.
  - **The same pair was at -1c again in pass 2**: YES 0.03 ×2248.08, NO 0.98 ×74, q = 74. Fees: 0.1507 → 0.16 and
    0.1015 → 0.11. Net -$1.01 (-1.36c/ct).
  - RJ Barrett 3PT 4+/5+, pass 1:
    - YES 0.02 ×100 and NO 0.99 ×60, so q = 60.
    - Fees: 0.0823 → 0.09 and 0.0416 → 0.05.
    - Net -$0.74 (-1.23c/ct).
- **Best mid-ladder (non-penny) case: Davion Mitchell PTS 20+/25+ (CLEMIA, pass 1), gross -2c.**
  - Legs: YES 0.03 ×3183.06 and NO 0.99 ×2299.64, q = 100.
  - Fees: 0.2037 → 0.21 and 0.0693 → 0.07.
  - Net -$2.28. This is still a 1c/2c tail.
- **OKCPHX.**
  - Best gross was -13c (Oso Ighodaro PTS 10+/15+, 02:03Z: YES 0.15 ×945.14, NO 0.98 ×20, q = 20, net -$2.81). At pass 1
    and pass 2 it was -14c (Devin Booker 30+/35+).
  - Ladder rungs there are 5 pts apart and 1-3c wide, so pairs carry a lot of real probability mass between rungs.
- These best pairs would also fail P6-06's own filter (`min_px` 0.03: no legs priced 2c or 99c).

## Dust
- Of the 755 live rungs (p1 + p2), 72 had YES ask size < 5 and 66 had YES bid size < 5. The YES bid size is the NO-ask
  size of a b-leg.
- 65 live rungs had no YES ask at all, and 30 had no YES bid.
- 53 of the 908 live priceable checks had q < 5, and 2 had q < 1.
- The fractional sizes (0.05, 1.05, 3.08 contracts) come from the `_fp` fields.
- OKCPHX had 4 dust asks per read in passes 1-2 and 0 at 02:03Z.

**Spreads (live rungs).**
- Width 1c: 169. Width 2c: 38. Width 3-5c: 157. Width 6c: 173, a common two-sided market maker width.
- Width 7c or more: about 110, including some of 0.38-0.66.
- Wide quotes sit on low-volume role players, for example Bobby Portis PTS 10+ at 0.58/0.89 and Jaylon Tyson PTS 5+ at
  0.58/0.85.

## How reached and settled rungs appear
- **Finalized and dropped.** A reached rung is closed early and finalized, then disappears from `get_event_odds`, whose
  scope is open outcomes. Example: `KXNBAPTS-26DEC10CLEMIA-CLEJHARDEN1-10` (Harden 10+ pts) reads `status: finalized`,
  `result: yes`, `close_time 2026-12-11T01:25:23Z`, last 0.99, with no bid or ask. It is absent from the event listing.
  A guessed ticker for a missing lower rung (`KXNBAPTS-26DEC10TORMIL-TORSBARNES4-15`) returned HTTP 404. So ladders that
  start high (Barnes PTS at 20+) may have started there pre-game; I cannot tell from these reads.
- **Reached but not yet closed.** Before it closes, a rung stays `active` with no YES ask (size 0).
  - 32 such rungs in p1, and the same 32 plus one in p2. The new one is Tyler Herro AST 2+, at bid 0.85 ×1 with no ask.
    Most show YES bid 0.99 with large size and last 0.99, for example
    Harden 15+ pts bid 0.99 ×8300, and Bam Adebayo REB 6+ bid 0.99 ×6226.
  - Some show a stale lower YES bid, for example RJ Barrett REB 2+ at 0.64 ×50, last 0.99, open interest 1202.51.
  - Its orderbook (read 01:54:13Z) had YES bids from 0.13 to 0.64 and **no NO bids at all**, so no YES ask exists.
  - These rungs are unpriceable as the YES a-leg and account for most of the 294 unpriceable checks. As a b-leg their NO
    at 1 - bid (0.36 here) is near-worthless, but no lower rung of the same ladder was priceable against them.
  - These rungs did not close between passes; all 32 from p1 were still active 2 min later. The Harden 10+ example shows they
    eventually do: it closed 01:25:23Z, before my reads, with metadata updated 01:27:25.

## Bid-side inversions (untradeable, informative)
- **Live pass 1 had 5.** Three of them persisted into pass 2: Klay Thompson, Giannis and Quickley.
  - Klay Thompson 3PT 5+/6+ (CLEMIA): 5+ bid 0.17 (ask 0.42) under 6+ bid 0.19 (ask 0.20). In p2 the 5+ bid was 0.18.
    Buying the pair costs 0.42 + 0.81 = 1.23.
  - Giannis REB 12+/14+: bids 0.02 under 0.03, with asks 0.08 and 0.06 (YES 12+ ask above YES 14+ ask, but the pair still
    costs 0.08 + 0.97).
- **Three involve a reached-looking lower rung with no ask:** Scottie Barnes AST 6+ bid 0.82 vs 8+ bid 0.85, Quickley AST
  4+ 0.81 vs 6+ 0.83 (0.84 in p2), and RJ Barrett REB 2+ 0.64 vs 4+ 0.66. A stale bid sits on a rung whose YES side has
  nobody selling.
- **Pass 1r and pass 2 added 3PT tail inversions at 1c vs 2c:** RJ Barrett 3PT 4+/5+ and Ja'Kobe Walter 3PT 4+/5+.
- **OKCPHX pass 1 had one**, while pre-game: Jordan Goodwin PTS 5+ bid 0.16 (ask 0.73) under 10+ bid 0.31.
- None is tradeable at the asks.

## Persistence across passes
- No pair had gross ≥ 0 in any read, so there was no violation for persistence to apply to.
- 506 live pairs were matched between p1 and p2. The only pair at the -1c best in both passes was Scottie Barnes 3PT 4+/5+,
  with legs that moved (0.02/0.99 → 0.03/0.98).
- 208 of 376 live rungs present in both passes changed top-of-book between reads that were about 2 min apart, so the
  ladders are being re-quoted. Each move kept the ladder monotone at the asks.
- The 3 Donovan Mitchell REB rungs appear only in p1, because they are on page 2, which p2 did not get.

## Limits
- **Coverage.**
  - This is one snapshot pair about 2 min apart, in the 2nd-3rd quarter of two games (TORMIL tip about 01:00Z,
    CLEMIA about 00:30Z, inferred from expiration minus 3 h).
  - A basket or timeout that reprices ladders might open a gap for seconds, and two reads rarely straddle one.
  - Each event read is internally simultaneous (one call), but the two legs are top-of-book only, not depth.
- **Pagination.** Tail rungs beyond 50 per event were not read for REB/3PT TORMIL, 3PT CLEMIA, REB CLEMIA in p2, and PTS
  OKCPHX. This was caused by cursor failures, not choice. About 3-20 rungs per event are unseen.
- **OKCPHX.** It was not shown to be live. Its moneyline had not moved by 02:03:52Z, so it adds pre-game or tip-time
  evidence only.
- **Penny-edge cases.** The fee floor (1c per leg minimum, rounded up) dominates the 2c/99c tail. A real 1c inversion
  there would still lose money at any q.
- **Player names.** Names are copied from `yes_sub_title` as returned. Some rosters look unusual for the team codes (for
  example Kel'el Ware in TOR vs MIL, Bobby Portis in CLE vs MIA); I report them as given and did not verify rosters.

## Conclusion
In 1,202 live pair checks over two passes of 8 live prop events (TORMIL, CLEMIA), the results were:
- 0 checks gross > 0 and 0 checks net > 0.
- The best was -1c gross (-1.21c/ct net), always on the 2c/99c tail.

The live NBA prop ladders are monotone at the asks to within one tick, the same result as the 12-10 soccer study. Reached
rungs are handled by pulling the YES ask and then finalizing and delisting the market, so they create no tradeable
phantom. This does not support relaxing P6-06's pre-game-only rule.

## Files
- `agent-C-raw.json`: every top-of-book row (snap, game, stat, event, ticker, player, threshold, status, result,
  yes_bid/size, yes_ask/size, no_ask, last, fetched_at), plus per-read fetched_at, page and more_available.
  - Snaps: p1, p1r (extra TORMIL REB/3PT re-reads), p2, and p3/p4 (OKCPHX only, 02:03Z).
- The script below is the exact code used. It was run as
  `python3 -I analyze.py <dir of saved get_event_odds pages> agent-C-raw.json`.
- One page was returned inline and not saved by the tool: REB CLEMIA page 2 (3 rows). I transcribed its fields verbatim
  into `p1_REB_CLEMIA_page2.json`.

```python
"""P6 NBA in-game prop-ladder coherence, agent C. Reads saved get_event_odds pages, writes raw top-of-book
rows and prints counts. Usage: python3 -I analyze.py <raw_dir> <out_raw_json>"""
import glob, itertools, json, math, os, re, sys
from collections import defaultdict

RAW, OUT = sys.argv[1], sys.argv[2]
LIVE = {"TORMIL", "CLEMIA"}            # OKCPHX is reported separately (pre-game at both passes)


def f(x):
    return None if x in (None, "") else float(x)


def fee(p, q):                          # engine/fees.py kalshi_fee, taker, mult 1
    raw = 0.07 * q * p * (1 - p)
    return math.ceil(raw * 100 - 1e-9) / 100 if raw > 0 else 0.0


# ---- load: snapshot = file prefix (p1, p1r, p2); page-2 files merge into their page-1 snapshot
rows = []
fetched = {}
for path in sorted(glob.glob(os.path.join(RAW, "*.json"))):
    name = os.path.basename(path)[:-5]
    snap, stat, game = name.split("_")[:3]
    d = json.load(open(path))
    ev = d["event"]["event_ticker"]
    fetched.setdefault((snap, ev), []).append(
        {"file": name, "fetched_at": d["fetched_at"], "n": len(d["markets"]),
         "more_available": d["coverage"].get("more_available"), "page": d["coverage"].get("page")})
    for m in d["markets"]:
        player, thr = m["yes_sub_title"].rsplit(":", 1)
        rows.append({
            "snap": snap, "game": game, "stat": stat, "event": ev, "ticker": m["ticker"],
            "player": player.strip(), "thr": int(re.sub(r"\D", "", thr)),
            "status": m.get("status"), "result": m.get("result"),
            "yes_bid": f(m.get("yes_bid_dollars")), "yes_bid_size": f(m.get("yes_bid_size_fp")),
            "yes_ask": f(m.get("yes_ask_dollars")), "yes_ask_size": f(m.get("yes_ask_size_fp")),
            "no_ask": f(m.get("no_ask_dollars")), "last": f(m.get("last_price_dollars")),
            "fetched_at": m.get("fetched_at")})

json.dump({"fetched": {f"{k[0]}|{k[1]}": v for k, v in fetched.items()}, "rows": rows}, open(OUT, "w"), indent=1)

# ---- sanity: no_ask == 1 - yes_bid
bad = [r["ticker"] for r in rows if r["yes_bid"] is not None and r["no_ask"] is not None
       and abs(r["no_ask"] - (1 - r["yes_bid"])) > 1e-9]
print("no_ask != 1-yes_bid:", bad)

# ---- per-event inventory
inv = defaultdict(lambda: [set(), 0, 0, 0, 0])   # players, rungs, active, dust asks, reached(>=0.99 bid / no ask)
for r in rows:
    k = (r["snap"], r["event"])
    inv[k][0].add(r["player"]); inv[k][1] += 1
    inv[k][2] += r["status"] == "active"
    inv[k][3] += (r["yes_ask_size"] or 0) < 5
    inv[k][4] += (r["yes_bid"] or 0) >= 0.99
print("\nsnap event players rungs active dust(yes_ask_size<5) reached(yes_bid>=0.99)")
for k in sorted(inv):
    v = inv[k]; print(k[0], k[1], len(v[0]), v[1], v[2], v[3], v[4])

# ---- checks
ladders = defaultdict(list)
for r in rows:
    if r["status"] != "active":
        continue
    ladders[(r["snap"], r["game"], r["stat"], r["player"])].append(r)

checks = []
bid_inv = []
for key, rungs in ladders.items():
    rungs.sort(key=lambda r: r["thr"])
    for lo, hi in itertools.combinations(rungs, 2):
        if lo["thr"] >= hi["thr"]:
            continue
        if lo["yes_bid"] is not None and hi["yes_bid"] is not None and hi["yes_bid"] > lo["yes_bid"]:
            bid_inv.append((key, lo["thr"], hi["thr"], lo["yes_bid"], hi["yes_bid"], lo["yes_ask"], hi["yes_ask"]))
        c = {"snap": key[0], "game": key[1], "stat": key[2], "player": key[3], "a": lo["thr"], "b": hi["thr"],
             "tk_a": lo["ticker"], "tk_b": hi["ticker"]}
        if lo["yes_ask"] is None or hi["yes_bid"] is None:
            c["priceable"] = False; checks.append(c); continue
        ya, nb = lo["yes_ask"], round(1 - hi["yes_bid"], 4)
        sa, sb = lo["yes_ask_size"], hi["yes_bid_size"]
        q = min(sa, sb, 100.0)
        fa, fb = fee(ya, q), fee(nb, q)
        gross = 1 - ya - nb
        c.update(priceable=q > 0, ya=ya, nb=nb, sa=sa, sb=sb, q=q, gross=round(gross, 4),
                 fee_a=fa, fee_b=fb, net=round(q * gross - fa - fb, 4),
                 net_pc=round((q * gross - fa - fb) / q, 4) if q > 0 else None)
        checks.append(c)


def summary(sel, label):
    pr = [c for c in sel if c.get("priceable")]
    print(f"\n[{label}] pairs {len(sel)}, priceable {len(pr)}, gross>0 {sum(c['gross'] > 0 for c in pr)}, "
          f"gross==0 {sum(abs(c['gross']) < 1e-9 for c in pr)}, net>0 {sum(c['net'] > 0 for c in pr)}")
    if pr:
        bg = max(pr, key=lambda c: (c["gross"], c["net_pc"]))
        bn = max(pr, key=lambda c: c["net_pc"])
        print("  best gross:", bg)
        print("  best net/ct:", bn)
    return pr


for snap in ("p1", "p1r", "p2", "p3", "p4"):
    summary([c for c in checks if c["snap"] == snap and c["game"] in LIVE], f"{snap} live")
    summary([c for c in checks if c["snap"] == snap and c["game"] not in LIVE], f"{snap} OKCPHX")
summary([c for c in checks if c["snap"] in ("p1", "p2") and c["game"] in LIVE], "p1+p2 live")

# gross distribution (live, p1+p2)
from collections import Counter
g = Counter(round(c["gross"], 2) for c in checks if c.get("priceable") and c["snap"] in ("p1", "p2") and c["game"] in LIVE)
print("\ngross distribution live p1+p2:", sorted(g.items(), reverse=True)[:8])
# adjacent-pair gross
adj = [c for c in checks if c.get("priceable") and c["snap"] in ("p1", "p2") and c["game"] in LIVE]

print("\nbid-side inversions:")
for b in bid_inv:
    print(" ", b)

# ---- persistence: gross>=0 or net>0 in both p1 and p2 for same pair
def idx(snap):
    return {(c["tk_a"], c["tk_b"]): c for c in checks if c["snap"] == snap and c.get("priceable")}
i1, i2 = idx("p1"), idx("p2")
both = [(k, i1[k]["gross"], i2[k]["gross"]) for k in i1 if k in i2 and i1[k]["gross"] >= 0 and i2[k]["gross"] >= 0]
print("\npairs with gross>=0 in both p1 and p2:", both)
print("pairs matched p1<->p2:", len(set(i1) & set(i2)))

# ---- top-of-book changes between p1 and p2
t1 = {r["ticker"]: r for r in rows if r["snap"] == "p1"}
t2 = {r["ticker"]: r for r in rows if r["snap"] == "p2"}
chg = [(t, (t1[t]["yes_bid"], t1[t]["yes_ask"]), (t2[t]["yes_bid"], t2[t]["yes_ask"])) for t in t1 if t in t2
       and (t1[t]["yes_bid"], t1[t]["yes_ask"]) != (t2[t]["yes_bid"], t2[t]["yes_ask"])]
print(f"\nrungs in both p1,p2: {len(set(t1)&set(t2))}; quote changed: {len(chg)}")
live_chg = [c for c in chg if any(g in c[0] for g in LIVE)]
print("live changed:", len(live_chg), "| OKCPHX changed:", len(chg) - len(live_chg))
only1 = sorted(set(t1) - set(t2)); only2 = sorted(set(t2) - set(t1))
print("only in p1:", only1); print("only in p2:", only2)

# ---- spread / dust stats on live rungs (p1+p2)
lv = [r for r in rows if r["snap"] in ("p1", "p2") and r["game"] in LIVE]
sp = Counter(round(r["yes_ask"] - r["yes_bid"], 2) for r in lv if r["yes_ask"] is not None and r["yes_bid"] is not None)
print("\nlive spread distribution:", sorted(sp.items()))
print("live rungs:", len(lv), "yes_ask_size<5:", sum((r['yes_ask_size'] or 0) < 5 for r in lv),
      "yes_bid_size<5 (NO-ask dust):", sum((r['yes_bid_size'] or 0) < 5 for r in lv),
      "no yes ask:", sum(r['yes_ask'] is None for r in lv), "no yes bid:", sum(r['yes_bid'] is None for r in lv))
print("reached-looking rungs (yes_bid>=0.99 or yes_ask None):")
for r in lv:
    if (r["yes_bid"] or 0) >= 0.99 or r["yes_ask"] is None:
        print("  ", r["snap"], r["ticker"], r["yes_bid"], r["yes_bid_size"], r["yes_ask"], r["yes_ask_size"], r["last"])
```
