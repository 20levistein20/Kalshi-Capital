#!/usr/bin/env python3 -I
"""P7 rigs: post-print conditional fair P(final >= 480 | X) and the INVENTORY-706/707 probe rule, scored 2026-12-23.

Run:  python3 -I research/notes/code/p7_rigs_postprint_fair.py > research/notes/code/p7_rigs_postprint_fair.out.txt
Stdlib only, deterministic (no random numbers, no network, no reads of data/). MEASUREMENT ONLY: no order is placed or recommended.

INPUTS (all typed from files/pages named here; nothing invented):
 * Weekly noise samples: the SAME numbers as research/notes/inventory_weekly_census_2026-12-22.py section 9
   (2024 AOGR table weekly 'chg' column, n=51; the 15 consecutive 2026 weekly changes Aug 14..Dec 18 opened 2026-12-22).
   Method copied from that script's section 9: de-mean each sample, then P = share of (X + change + drift >= 480).
   The 12/23 change (+1) is NOT added to either noise sample (the 12/23 print is X itself, so no look-ahead into noise).
 * X = 477: Baker Hughes oil rigs, week to 2026-12-23 (boereport, oilprice, gurufocus, steelorbis, rbnenergy, fx.co, biztoc, mql5;
   see research/notes/p7-rigs-scored-2026-12-23.md).
 * Live Kalshi quotes: connector get_market / get_market_orderbook KXOILRIGS-26-480, fetched_at 2026-12-23T22:26:28Z (orderbook ~22:27Z).
 * Probe rule (INVENTORY-707 'Expected edge', verbatim logic): c = P(final>=480 | X) at weekly noise from 2026 with drift 0 and at weekly
   noise from 2024 with drift +1.17; use the LOWER c for a buy and the HIGHER c for a sell; buy YES 480 only if live ask + fee <= c - 0.05
   (sell via NO analogously: NO ask + fee <= (1 - c_high) - 0.05); at most 100 contracts, taker.
"""
import math, statistics as st

Y2024_CHG = [1,-2,-2,2,0,0,-2,6,3,-2,6,-1,-3,2,-2,5,-5,-7,-3,1,0,-1,-4,-4,-3,-6,0,-1,-1,5,0,3,-2,0,0,0,5,0,-4,-5,2,1,-2,-1,0,-1,1,-2,5,0,1,0]
# census script: Y2024[1:] -> 51 changes (the first row's +1 is dropped there); keep exactly that
Y2024_CHG = Y2024_CHG[1:]
C26 = [1,-3,-5,2,1,2,3,1,6,0,6,1,0,2,4]  # Aug 14 .. Dec 18 2026, consecutive weeks only, as in the census script (c26)

w24 = [c - st.mean(Y2024_CHG) for c in Y2024_CHG]
w26 = [c - st.mean(C26) for c in C26]
print(f"noise samples: 2024 weekly n={len(w24)} (raw mean {st.mean(Y2024_CHG):+.3f}, sd {st.pstdev(Y2024_CHG):.2f}); 2026 weekly n={len(w26)} (raw mean {st.mean(C26):+.3f}, sd {st.pstdev(C26):.2f})")

def cond_fair(X, noise, drift, K=480):
    return sum(X + c + drift >= K for c in noise) / len(noise)

def fee_per_contract(C, p):  # taker fee on the whole order, rounded up to the cent, per contract (series fee quadratic, m 1.0)
    return math.ceil(round(0.07 * C * p * (1 - p) * 100, 9)) / 100 / C

print("\nconditional fair P(final>=480 | X), one more print (12/30), weekly noise de-meaned")
print("  X    2026-noise d0   2024-noise d+1.17   | lower (buy c)  higher (sell c)")
for X in range(472, 485):
    a = cond_fair(X, w26, 0.0); b = cond_fair(X, w24, 1.17)
    print(f"  {X}   {a:.3f}           {b:.3f}               | {min(a,b):.3f}          {max(a,b):.3f}")

X = 477
a = cond_fair(X, w26, 0.0); b = cond_fair(X, w24, 1.17)
c_buy, c_sell = min(a, b), max(a, b)
print(f"\nX = {X} (12/23 print): 2026-noise drift 0 -> {a:.3f}; 2024-noise drift +1.17 -> {b:.3f}; c_buy (lower) {c_buy:.3f}; c_sell (higher) {c_sell:.3f}")
# also the two other readings for transparency (NOT part of the rule)
print(f"  for transparency, not in the rule: 2026-noise d+1.17 {cond_fair(X, w26, 1.17):.3f}; 2024-noise d0 {cond_fair(X, w24, 0.0):.3f}")

# live book KXOILRIGS-26-480 (connector get_market 2026-12-23T22:26:28Z; get_market_orderbook ~22:27Z)
yes_bid, yes_bid_sz = 0.09, 5
yes_ask, yes_ask_sz = 0.49, 4
no_ask = round(1 - yes_bid, 2)      # buying NO = hitting the YES bid
no_ask_sz = yes_bid_sz
# YES asks implied by the NO bids (best first): NO bid p -> YES ask 1-p
no_bids = [(0.51,4),(0.45,200),(0.41,4),(0.31,116),(0.30,200),(0.25,790),(0.24,11),(0.13,102),(0.12,260),(0.06,125)]
yes_asks = [(round(1-p,2), q) for p, q in no_bids]
print(f"\nlive 480 book: YES bid {yes_bid} x{yes_bid_sz} / YES ask {yes_ask} x{yes_ask_sz}; YES asks by level {yes_asks[:6]}; NO ask (= 1 - YES bid) {no_ask} x{no_ask_sz}")

print("\n== probe rule at 100 contracts (or the displayed size if smaller) ==")
for ask, sz in yes_asks[:4]:
    n = min(100, int(sz)); f = fee_per_contract(n, ask)
    lhs = ask + f; rhs = c_buy - 0.05
    print(f"  BUY YES @ {ask:.2f} (displayed size {sz}): ask + fee = {ask:.2f} + {f:.4f} = {lhs:.4f}  vs  c_buy - 0.05 = {rhs:.3f}  -> {'FIRES' if lhs <= rhs else 'does not fire'}")
n = min(100, no_ask_sz); f = fee_per_contract(n, no_ask)
lhs = no_ask + f; rhs = (1 - c_sell) - 0.05
print(f"  BUY NO  @ {no_ask:.2f} (displayed size {no_ask_sz}): NO ask + fee = {no_ask:.2f} + {f:.4f} = {lhs:.4f}  vs  (1 - c_sell) - 0.05 = {rhs:.3f}  -> {'FIRES' if lhs <= rhs else 'does not fire'}")
fires = (yes_ask + fee_per_contract(min(100, yes_ask_sz), yes_ask) <= c_buy - 0.05) or (no_ask + fee_per_contract(min(100, no_ask_sz), no_ask) <= (1 - c_sell) - 0.05)
print(f"\nRULE FIRES: {fires}")
need = yes_ask + fee_per_contract(100, yes_ask) + 0.05
print(f"for the BUY leg to fire at the touch ask {yes_ask} the lower reading would have to be >= {need:.3f} (it is {c_buy:.3f}); highest reading anywhere on the grid at X=477 is {max(a, b, cond_fair(X, w26, 1.17), cond_fair(X, w24, 0.0)):.3f}")
print(f"book mid {(yes_bid+yes_ask)/2:.2f} (spread {100*(yes_ask-yes_bid):.0f}c, last trade 0.31 is stale: volume_24h 0.00 on this rung)")
print("MEASUREMENT ONLY: no order is placed or recommended by this script.")
