# P3 request for Engineering / CIO: decide whether KXTTFFUTURE enters `perps.tickers`

Filed by Quant P3, 2026-12-26 (bell A, shift quant:P3:2026122614). Nothing in `engine/`, `fund/` or `config/` was touched. A blind reviewer
checked the first draft against the code; this version carries its corrections.

## What is missing
Kalshi lists `KXTTFFUTURE` ("Dutch TTF Natural Gas 1M Future", underlying `Commodities.Index.TGAS1M/USD`, contract size 0.01, tick 0.0001,
active; listing date about 2026-12-16 is inferred from its image path `margin_images/2026-12-16/`, Kalshi's record has no listing field).
The engine records 11 perps and not this one: `data/meta/perp_tape.json`, `data/cache/perp_candles.json` (`err` is an empty list, so the
refresh is not failing on it) and `config/fund.json perps.tickers` all hold the same 11 (ALUMINUM, BRENT, COPPER, DIESEL, GOLD, HHGAS,
PALLADIUM, PLATINUM, RBOB, SILVER, WTI). `docs/PERPS_SPEC.md:130` says "TTF ... not in the fund's universe", so this may be a decision and not
an oversight; the repo does not say which. SPREADMR-216 (line 25) and CROSSTENOR-616 (line 57) saw the gap on 12-24 and named the config change,
but no request file existed; this is that file.

## Why P3 needs an answer
The charter names Dutch TTF next to the HH perp, and no TTF cell can be measured today: the TTF ladders are one-sided or empty at their last
frames (`research/notes/p3-second-mechanism-2026-12-26.md` section 1: TTFD 2-4 rungs and one-sided at 4 of 4 recorded closes, TTFW no bid,
`cell.py` prints "0 close days" for all four TTF series). The one frozen, never-run test (SPREADMR-216 H1, TTF Europe session predicts HH US
session, one HH leg) needs TTF perp hourly candles.

## The mechanics (read from the code by a reviewer, lines as of today)
- `perps.tickers` is the single switch. `perptape.backfill` (engine/perptape.py:250, called from runner.py:261-264 on slow ticks only, at most once
  per `candles_every_s` 86400; the cache stamp is 2026-12-26 01:25Z) loops over it; `adapters/perps.py fetch_markets` (`want = pc.get("tickers")`),
  `fetch_books` and the tape and bars writers use the same list; `fund/sizing.py max_perp` has no allow-list. **One entry therefore gives candles,
  live quotes, books, tape, bars AND tradability by every desk together.** There is no candle-only or record-only mode, and no per-ticker
  `candle_days` (one global value, 30, perptape.py:257).
- The backfill cannot reach before the listing: RBOB and DIESEL (listed about 12-10) hold 238 hourly candles against 479 for a full 30 days.
  TTF would start with about 8 calendar days, 7 weekdays (SPREADMR-216 line 25). Its own calendar (line 34): weekday #20 = 2027-01-14, #40 =
  2027-02-12. SPREADMR-216 frozen bar is n >= 40 weekday clusters, so **the first readable result is about 7 weeks after the ticker is added**, and
  its K0 says the idea is blocked if the ticker is not in `perp_candles.json` by 2027-01-12.
- Earliest candle appearance if added today: the first slow tick after 2026-12-27 01:26Z (daily refresh clock).
- A new entry needs `grp`, `und`, `idio`. NATGAS (group shock 0.25) is the natural group; it would also put TTF and HH in one stress group, tightening
  HH's room under the per-subject limits. `idio` is a guess until the candles exist (HH 0.05, RBOB 0.07; `default_idio` 0.05 applies if omitted).
  Check the `grp` fallback in `engine/perps.py:105-112` before omitting it. No locked value in `fund/risk.py` is involved.
- Funding: any energy perp is charged the legacy 0/8/16 ET schedule today (`funding_commodity.ENERGY.enabled` false); `docs/PERPS_SPEC.md` row for TTF
  (daily 2:30 PM ET, $0.01/MWh deadband, +-$1.00/MWh clamp) is an undiffed paraphrase of the filing (the doc says so). Do not size TTF carry from the
  paper ledger. Also see `ops/requests/ENG-perp-funding-rule.md`.
- Recorder load: one more perp book per slow tick; `ops/requests/P8-recorder-ladder-slots.md` shows the gate with little margin (fetch_ms about 65-70 s
  expected after the 12-26 raise). If added, read `scripts/recorder_gate.py` after the first two slow ticks.

## What the public connector shows (read 2026-12-26 14:09-14:11Z, Saturday, perp closed; a second read by the reviewer agreed)
price 0.6958, reference_price 0.6952 stamped 2026-12-24 18:59:59Z (frozen since the last session), open interest 34,440.62 contracts (notional
$23,964), schedule `is_open` false, next open 2026-12-27 23:00Z, funding cap 0.01, deadband 0.0001. Book while closed: bid 0.1000 x 0.20, ask
0.7682 x 5.46 (a weekend stub; a mid from it is meaningless, use the reference price). The 24 h volume fields are stale rolling figures. The 12-24
depth and notional numbers quoted in CROSSTENOR-616 and SPREADMR-216 ("8 bps wide, $11k-$32k at the touch") are their authors' typed reads that I did not
re-read.

## The ask
1. A decision, recorded in this file or LESSONS: add `KXTTFFUTURE` to `perps.tickers` (and know it is tradable by all desks on paper, stress-sized by the
   existing limits), or keep it out on purpose and say why. I make no claim that a desk has an edge on it; the claim is only that without it TTF cannot be
   measured and the charter's TTF half is dead.
2. If Engineering adds it, a record-only flag in `perps.tickers` entries would be the clean way (candles, tape and bars, but not offered to bots) until a
   desk files an idea with a measured edge. That is a code change and Engineering's call; this desk does not ask for it as a precondition.

## What I do with it
When candles exist: run SPREADMR-216 H1 as frozen (not re-tuned), report n first; below 40 weekday clusters the answer is "not yet", not a result.
Delete this file when the ask is answered.
