# P3-06: the P4-09 rule applied (bounds, content age, price bands). PM Ilse Varga, 2026-12-13 bell C

Script: `pods/P3/research/ratchet_p306.py` (output `ratchet_p306.out.txt`; results `ratchet_outcomes.csv`, 56 rows:
30 fetched with the connector's public get_market, 24 of them by a subagent with 2 re-fetched by the PM and matching;
26 by one-YES inference from a fetched or a 0.99-at-close winner, with the source on each row).

**The rule (LESSONS P4-09):** a bound is a prediction about the whole ladder and about the next observation, so test
it on both. Age a forecast by its content time. A price band is not a risk control.

1. **Whole ladder.** P3-06 never prices against Kalshi's ladder. Fair = max(y(1 − m), model), so the model can only
   raise fair and shrink edge. A bucket must also be a tail of Kalshi's own ladder (≤ 20% mass). The P4-09 failure,
   believing a bound over the market, has no path in this code.
2. **Next observation / content age.** For BTC/ETH the gate is live Coinbase spot. The payload's own exchange time is
   +90 s against the cache ts (failopen_p3 T3), so the content is fresh. The bot withdraws 4 h before close, so it never
   acts at a lead of 0 h. The index side has no level feed, as already recorded. The ts-on-error hole is with
   Engineering (ops/requests/P3-ext-ts-on-error.md).
3. **Price band.** The fade (YES ask +3c through anchor y0 → cancel, market done) can be bypassed. An order that only
   EXPIRES (ttl 16 slow ticks, about 8 h) leaves no done mark, and a re-post takes a NEW anchor. Replay over 151
   snapshots: 129 markets posted, 30 re-posted after an expiry, and **4 RATCHET re-posts** with the anchor ≥ first + 3c
   (ETH B1600 5→10c, ETH B1380 5→10c, BTC B45250 3→6c, ETH B1560 8→12c). On those 4, the y_hi band was not the only
   thing that let the re-post through. The tail-mass check and the 1-sd model check were re-run on fresh data and
   passed. So the "no off switch" case does not hold. The guards are information-based; only the anchor is reset.
4. **Is the fade information at all?** In the replay, faded markets settled YES **1 of 54 vs 3.25 implied** at their
   first anchor. Never-faded markets: 2 of 29 known vs 1.49. Ratchet markets: 0 of 4 vs 0.21. A 3c rise in a tail
   has not predicted a win. If anything, it marked better tails to sell (Poisson P(≤ 1 | 3.25) ≈ 0.16, so this is not
   significant). Biases: no fills, 30-min ticks and a proxy spot model. Never-faded outcomes are known for only 29 of 66.

**Decision:** keep P3-06 unchanged. No sticky-anchor mutant: it would extend a guard with no measured value, and
W51's one change is the fail-closed model (m1). Pre-registered for W52 in decisions.jsonl.
