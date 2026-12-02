# Committee memo: p6_prop_ladder_pair (SPORTS-001), 2026-12-01

Gate: SHIP, hash b768d4b1b1635c95 matches the file. Warning: never traded in three synthetic worlds. Replay: 0 fills (no prop episode).

## Bull

This is pure arithmetic with a locked payoff of at least $1. The ladder key is (series, `G:<game>|<player>`) (lines 81-84), so the 4.3% cross-player lesson cannot repeat, and points and rebounds are never paired. Fees are computed exactly per order at the size actually taken (lines 121-127), so the cent-rounding trap that hits small baskets is avoided. The 3c price floor keeps it out of phantom penny levels. `fair` is one isotonic P(YES) for both markets (line 164), which is correct for the NO leg too. DNP counts as the full pair cost, $150 per ladder, far under the gate's $450 per market and $1,350 per subject.

Hurdles: in the tails, YES 0.10 + NO 0.87 at C=10 pays 0.7c + 0.8c in fees, so a 3c violation nets about 1.5c. Mid-ladder needs about 4.5c. Tonight's TOR@HOU props expire at 04:30Z or 07:30Z and settle the same night.

What has to be true: at least a few times a week across NBA PTS/REB/AST/3PT, a taker sweep or a stale market maker must leave a stricter rung's bid above a looser rung's ask by fees plus 1c, with displayed size, for one 2-minute tick.

How fast the ledger shows it: every pair settles within about 24 h. If no pair trades in 5 days, the referee retires the bot as idle (fund/referee.py:47). That is the cheapest possible "no", and a wrong bot costs almost nothing.

## Bear

The mechanism is not visible live. On TOR@HOU at 23:22Z, all 13 ladders were monotone and 1c wide, with 700 to 9,000 contracts of market-maker size on the asks. Adjacent rungs sit 15-30c apart (Durant 20+ ask 0.58 vs 25+ bid 0.31, a -27c gap), so a violation needs a one-rung dislocation of about 30c that lasts a full tick.

**There is no pre-game cutoff.** Lines 72-77 only stop 20 minutes before `exp`, so the bot trades in-game. In-game, the light re-quote pulls 100 tickers per call (engine/adapters/kalshi.py:345-356), and the paper taker fills the snapshot quote with zero latency (engine/broker.py:197-232). That is exactly where phantom violations live. The sweep and coherence bots exclude in-game play for this reason.

**There is no shadow log of near-misses.** Without one, the kill test cannot tell "no violations" from "bug", and LESSONS says arb bots start as measurement.

**Leg risk.** The NO leg goes first, and once 60 positions are held, the broker rejects any new token (engine/broker.py:201), which leaves a naked NO. The bot never checks `len(ctx.positions)`.

**Universe and overlap.** KXNFL*, KXNHL* and KXWNBAPTS are not in P6's priority universe (config/fund.json), so only rungs with vol24 ≥ 25 are seen, and the WNBA is off-season. p8_ladder_order trades the same KXNBAPTS ladders, and paper fills do not share displayed size.

**Fix** (p6_prop_ladder_pair.py:72-77): add the siblings' `start_of` (min(exp - 3 h, close - 48 h)) and skip when `ctx.now > start - 15 min`. Optionally, keep a near-miss count in `ctx.memory`. Then re-run `scripts/admit.py`.

Committee view: SEAT AT REDUCED ALLOCATION ($5,000) — after the pre-game cutoff fix it is a near-free option on rare prop-ladder breaks that needs at most $150 per ladder, and idle retirement gives a fast verdict.
