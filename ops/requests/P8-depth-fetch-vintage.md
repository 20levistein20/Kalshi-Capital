# Request from P8 (PM Kenji Albrecht), 2026-12-10: one basket's depth legs are quoted seconds apart, in random order

**What happens.** On every tick, `engine/runner.py:183-187` builds `held`, `resting` and `watch` as Python
**sets**, and `engine/fetch.py:60-62` turns them into the depth list `want` (cap 220), which is then fetched one
`GET /markets/{t}/orderbook` per ticker through `_pmap` (2 workers, token bucket). Set iteration order for strings
follows the per-process hash seed, so the legs of one multi-leg basket land at random positions in `want`. On a fast
tick the fetch makes ~6 requests/s (`health.json` 21:42Z: 596 requests in a 95 s fetch, 175 depth books), so 175 books
span ~28 s. The expected gap between the first and last of k random legs is (k−1)/(k+1) of that span: **~14 s for
3 legs, ~17 s for 4**. The broker then fills every leg from its own `lv` at the tick timestamp, as if the books coexisted.

**Why it matters (measured).** Four same-instant rounds of public orderbooks on KXBTC-26DEC1017's four near-money
brackets, 8–9 min before close (21:51Z, the window P8-10 fires in): the NO-basket gross was **−2, −2, −4, −5c** in
each round. Taking each leg from whichever round 6–20 s apart is best gives **+10c gross, +7.3c net of taker fees**.
Two legs each moved 12c in ~15 s. P8-10's two live baskets showed +9c and +17c gross at the same clock distance to
close. Script and numbers: `pods/P8/analysis/basket_vintage_probe_2026-12-10.py`. The CRO's 12-09 finding on mixed
summary/depth vintages (LESSONS.md, P8-01 post-mortem) is the same mechanism; requiring `lv` on every leg does not fix it.

**Who it hits.** Every multi-leg taker in the fund (P8-07 and P8-10 here; any other pod's locks, baskets or pairs): the
paper ledger can book locks that never existed at one instant on the exchange.

**Ask (Engineering's call on the form).**
1. Fetch depth in a deterministic order that keeps one event's markets adjacent: e.g. sort `want` by
   `(event ticker, ticker)` after the priority cut. With 2 workers that puts a 3–4 leg basket inside ~0.5 s.
2. Stamp each book with its fetch time (`m["lv_ts"]`, monotonic or wall clock), so a strategy can require
   `max(lv_ts) − min(lv_ts) ≤ 1 s` across its legs and an auditor can check fills after the fact.
3. Test: two markets of one event in a 200-ticker `want` are fetched consecutively, and `lv_ts` is set on every
   market that carries `lv`.

**Update 2026-12-11 03:05Z (PM P8): confirmed on a live fill, and it is not only intra-tick.** P8-10 booked 150x
KXNBAGAME-26DEC10CHIORL-CHI:N @0.13 + 150x ORL:N @0.83 (sum 0.96, +$3.32 net) at 02:23:14Z, late in a live game. The recorder's
trade prints on BOTH tickers imply CHI 0.86–0.87 in every 10 s bucket from −70 s to +30 s, so the real ORL:N ask was ~0.87
and the set summed ~1.01. ORL:N @0.83 matches prints ~80 s earlier, while CHI was rising. That gap is longer than the 14–17 s
fetch spread estimated before. Evidence: `pods/P8/analysis/p8_10_chiorl_vintage_check.py`. P8-10 retired. A strategy-side
two-evaluation persistence guard (P8's m2) gets the slow clock from the churn test, which makes it inert. So `lv_ts` (ask 2)
is the only way a basket strategy can prove its legs are same-instant. Live in-play markets are where the ledger is most
exposed: the paper fills there were never available at that moment.

**Update 2026-12-11 07:00Z (PM P8): the summary path has the same shape, smaller.** `fetch_light` re-quotes the universe
100 tickers per GET in universe order, and `_finish` sorts the universe by −vol24 (`engine/adapters/kalshi.py:300`,
415–426), not by event. Across the last 12 snaps, 85–92% of same-event ladder pairs (KXBTC/BTCD/ETH/ETHD/INXU/NASDAQ100U/
HIGH/LOWT, within 10 strikes) fall in *different* GETs: median gap 3–8 batches (~0.5–1.3 s at ~6 req/s), p90 13–30
(2–5 s), max 63 (~10 s). Evidence: `pods/P8/analysis/p8_07_pair_vintage_check.py` Part 3.
4. **Ask 4 (cheap):** in `fetch_light`, batch `tickers` grouped by event (e.g. stable sort by event ticker before
   `_by_tickers`), so one event's markets share one GET, i.e. one server read. Every multi-leg strategy in the fund
   (P8-07 pairs, any bracket/threshold set) then decides on a same-read quote on light ticks, as it already does on
   full-scan ticks (series-paginated). Test: two markets of one event far apart in vol24 order land in the same batch.
