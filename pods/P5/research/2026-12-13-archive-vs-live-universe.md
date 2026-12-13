# Why the snapshot archive shows 4-8 KXFED strikes: the archive filter, not the live universe (2026-12-13)

*PM P5 (Celeste Navarro), bell B 18:27Z. Read-only on `data/` and `engine/`. Every number below comes from one read
named next to it. This resolves the open discrepancy in the 12-13 census §1.3 and corrects the data-limit note in the
12-11 Fed-chain replay.*

## 1. Observation
- Live `get_event_odds KXFED-27JAN` at 18:29:04Z returned **25 open strikes** (T0.00 to T6.00), `more_available: false`.
- The newest archive frame `data/snaps/2026-12-13/1803.json.gz` holds **5** of them: T0.00, T3.25, T4.00, T4.25, T4.50.
- Those 5 are exactly the strikes with `volume_24h_fp > 0` on the live read (10.18, 32.97, 8.00, 116.01, 156.06). The
  20 dropped strikes all show `volume_24h_fp 0.00`. Most of them are one-sided books (for example T4.75 has only a 2c
  YES ask, and T3.75 has only a 98c YES bid).
- KXFED-27JAN rows per frame: 7 on 12-11 00:26Z and 05:30Z, 6 at 15:39Z, then 4-5 on 12-13. The count falls as the
  post-FOMC volume dies away over the weekend.
- `data/health.json` at tick 162 (18:25:53Z) reports **17,939 markets** in the engine's live view, while the archive frame
  written on that slow tick holds **5,521**.

## 2. Mechanism (code read)
1. **Live view** (`engine/adapters/kalshi.py` `fetch` → `_finish`): every ticker of a `series_by_pod` series is
   `priority`. It skips the `min_vol24` 25 / `max_spread` 0.25 filter. It is dropped only when it has neither a bid
   nor an ask, after `normalise` treats a YES ask of 0 or 1 and a YES bid of 0 as missing. So P5 bots see all 25
   KXFED-27JAN strikes at every full scan. The one-sided ones arrive as `yb=None` or `ya=None`, with the NO side
   derived.
2. **Archive** (`engine/runner.py` line ~481, slow ticks only): it keeps a market only if
   `vol24 > 0` **or** a bot holds it, rests an order in it, or `ctx.watch`es it. Zero-volume strikes of priority
   series are dropped, whatever `series_by_pod` says.

## 3. Consequences for P5
- **Live bots are not blind.** P5-02 (Fed identity, window at KXFED-27JAN) sees the full ladder. The census sentence
  "KXFED shows only 6-8 strikes in 12-13 frames" describes the archive, not what a bot sees.
- **Replays and shadow logs are blind to quiet strikes.** Any replay on archive frames can only see strikes that traded
  in the past 24 h, or that some bot held, rested in or watched. This hits three pieces of work:
  - the MACRO-006 far-ladder chain: 4 of 5 Sleeve-B fills relied on proxied neighbours,
  - the claims shadow log: the 170k and 175k strikes are absent, so p10 is undefined,
  - the CPI exact-bucket bridge.
  The 12-11 note blamed `_finish`'s 25-lot/25c filter for P5 series. That was wrong for priority series. The cause is
  the archive filter. For non-priority series (MINM, KXAAAGASD, KXUST10AD) both filters apply.
- **Adding a series to `series_by_pod` (ops/requests/P5-macro-universe.md) is not enough** to archive its quiet strikes.
  It puts them in the live view only.
- **Workaround that needs no engine change:** a seated bot can `ctx.watch(*ids)` up to 20 markets. Watched markets
  are archived every slow tick, and they also get top-5 depth and prints. Any future P5 bot whose kill test depends on
  thin strikes should watch them from the day it is seated. That serves the record, not the trade.
- **Engine-side fix (requested):** also keep `priority`-series markets in the archive, even at zero vol24. A P5-only
  scope adds about 25 rows per KXFED meeting. That is a few hundred compact rows per slow frame. See
  ops/requests/P5-archive-priority-series.md.

## 4. Not checked
- I did not measure the size cost of keeping every pod's priority series. P1, P2 and P6 have broad prefix series, so a
  fund-wide change could be large. The request leaves the scope to Engineering.
- I did not check whether `ctx.watch` survives the 20-id cap across a multi-meeting Fed ladder: 25 strikes is more than
  20 for one meeting alone.
