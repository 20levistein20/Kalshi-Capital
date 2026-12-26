# IC 2026-12-26 (P6-05): seat `p6_triggered_barrier_gold` as an information seat

Seated on the 12-25 IC's flip rule, narrowed by this IC (one sonnet subagent, bull/bear, read-only, ran fund/sizing.Gate itself).
- Conditions: (1) met, connector 14:18Z KXGOLDLOWM-31DEC26-T3650 volume_fp 292.17 (line 198.41), bid 0.95x200, no ask, active, rules text unchanged (Pyth feed 3712, 1-min closes below 3650 after 12-09 5:20 PM ET). (3) met. (2) unmet until the bot runs. (4) below.
- Changes from the parent: gold only (silver/platinum/palladium feed ties are not read from a rules text), qty_cap 30 (band 25-50), margin 1.0 (band 1-3). Gate SHIP (research/gate/p6_triggered_barrier_gold.json), risk_check 0 rejects.
- Worst case: 4 strikes x 30 x 0.96 = $115.20 = 9.2% of the Rookie's $1,250 cash, under the -10% halve line ($125); 0.17% of the pod. Max gain about $4.80. Break-even needs P(wrong) < 4%; IC judgement 1-3% (inferred). Expected value about $1-2: this is a plumbing seat, not edge.
- Bear points kept in view: no HIGHM/LOWM path market has ever settled; Pyth tie to the perp is inferred; who bids 0.95 and who paid 0.05 for NO is unexplained; `cce` 1 and still active four days after the barrier crossed.
- Wrong if: any held KXGOLDLOWM/HIGHM settles NO, or is not settled YES by 2027-01-02 06:00Z, or the rule/source text changes away from Pyth gold one-minute closes. Not wrong-if: mark-to-bid drawdown, vanished bid, no fill.
- Retire at settlement, or after 5 days with no fill and nothing resting. One bet. Trader: no flatten/pause on marks; do not raise qty_cap.
- Report after 01-01: fills, fill price vs the print, settlement result.
