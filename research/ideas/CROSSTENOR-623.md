---
id: CROSSTENOR-623
title: Metals path-family coherence across horizons - the gold/silver "hit A before B" races (KXGOLDHIT 3500V3850, KXSILVERHIT 40V45), the nested WHENGOLDHIT deadlines and the Dec-31 gold ladder all price ONE vol (23-25%) and one level; the race is a vol-free gambler's-ruin on the perp ref and sits within 0.3c of it - REJECTED, the only positive frames are one stale 20-lot bid (1 episode, +2c net, $0.4)
family: crosstenor
desk: P5, P6
mandate: P5, P6
author: "Head of Research subagent (crosstenor metals, bell A, 2026-12-24)"
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
Pre-declared before the first run. Metals have three structures on ONE Pyth gold/silver feed at three horizons that nobody has priced against each other: (1) the one-market race "gold hits $3,500 before $3,850" (and silver 40 before 45), which runs to 2027-12-30 and, for a driftless price, equals the vol-free gambler's-ruin P(A first) = (B - S) / (B - A) on the level alone; (2) the seven nested WHENGOLDHIT-4000 deadlines (Jan 1 to Jul 1 2027), whose touch probabilities imply a vol per deadline; (3) the Dec-31 month-end ladder (KXGOLDMON), which implies the vol and level of the next 7 days. Claim to test: the horizons disagree by more than one taker wall (fee about 1.7c + half spread), so a race or deadline rung can be bought or sold against the other two. Result: they do not (below). I file it as REJECTED rather than open because the one relation that is not a model-free identity (race vs gambler's ruin) was already seated as BARRIER-502 and this is the first measurement of how far its market sits from its fair.

## Mechanism (why the edge exists and who is on the other side)
There is none that survives. The only candidate payer is the holder of a stale resting order. On 12-24 the gold race YES bid is 0.62 for 20 contracts and the ask 0.63 (899), unchanged from 05:01Z to 11:39Z while the perp ref moved 3644.7 -> 3660.2 -> 3645.3 (gambler fair 0.587 -> 0.542 -> 0.585). That is a 20-lot order at a price the gambler's ruin says is 3.5-8c too high for YES, so the NO side (ask 0.38) is cheap by that much for 20 lots. I cannot see who owns it and the tools return no maker identity. The deadline books (`KXWHENGOLDHIT`) are the opposite structure: bids of 3 contracts, asks of 100, open interest 0-10 on six of seven deadlines, so there is nobody to trade with at all. Everything else (silver race, Dec-31 ladder, deadline term structure) is quoted by liquidity that tracks the perp to the cent.

## Markets and data
- Series: KXGOLDHIT-30DEC272359-3500V3850 (one YES market = "$3,500 first"; rules: Pyth gold one-minute candle close, from listing to 2027-12-30 11:59 PM EST), KXSILVERHIT-30DEC272359-40V45, KXWHENGOLDHIT-4000-14DEC261700 (seven deadlines, same feed 3712, candle closes after Dec 14 5 PM ET), KXGOLDMON-26DEC3117, KXGOLDW, KXGOLDD. Aluminium has no event contract; platinum/palladium have only LOWM path markets (no terminal ladder to bound), so they cannot enter a cross-horizon test.
- Data: `data/snaps` 212 frames (12-19 23:36Z to 12-24 11:39Z): race books 209 two-sided gold frames, 127 silver; perp `ref`; `data/cache/perp_candles.json` (715 hourly bars). The seven deadline quotes come from one connector read (`get_event_odds`, fetched 2026-12-24T12:14:31Z) saved in `research/notes/crosstenor_623_whengoldhit_connector.json` because `data/snaps` does not record them (vol24 0).
- Script and output (re-run from repo root, `python3 -I research/notes/crosstenor_623_race_vs_ladders.py`; it reproduces every number below): `research/notes/crosstenor_623_race_vs_ladders.py`, `.out.txt`.
- Clock: slow (30 min). A race fade holds about 2 weeks in expectation (E[exit time] = ln(S/A) * ln(B/S) / vol^2 = 0.0406 * 0.0547 / 0.0576 = 0.039 y = 14 days at 24% vol; my arithmetic, not a market number).

## Expected edge net of fees and spread, and capacity
Measured (script output):
- **Gold race vs gambler's ruin (209 frames):** mid minus fair mean -0.28c, sd 2.52c; log-form fair gives +0.80c, so the two ways of writing the fair bracket the mean at under 1c. Per-frame pass-through of the race mid to the perp is 0.72 of the gambler slope (corr -0.70), residual autocorrelation 0.89, reversion -0.10 per frame (slow). Silver race (127 frames): mean -0.29c, sd 0.78c, pass-through 0.99.
- **Net edge hold-to-resolution, taker, 20 lots (fee `ceil(0.07*C*P*(1-P))`, 1.65c per contract at P=0.38):** gold NO-buys net positive in 14 of 209 frames = **1 episode** (12-24 05:01Z to 11:39Z, 14 consecutive frames), max +6.1c (frame 12-24 09:06Z, when ref touched 3660.2 against the unchanged 0.62 bid; typical positive frames are +2c to +5c), displayed depth 20 contracts: capacity about $7.6 at risk, about $0.4 to $1.2 of expected profit. YES-buys positive in 4 frames (3 episodes), max +2.3c, 29-36 lots. Shifting the fair by a 3.6 bp ref-vs-settle basis ($1.3 on gold, the OVERREACT-824 / P8-03 figure) moves each by under 0.4c. Silver: 0 of 127 frames on either side (best -2.5c).
- **One-hour round trip (what a bot with a stop would do):** fade residual >= +3c, NO at ask in, NO at bid 2 frames out, both fees: 15 signals, 3 episodes, **0 of 15 positive**, mean -7.6c, best -4.2c.
- **Deadline term structure (connector snapshot):** bid-implied touch vols Feb-Jul 23.8 / 24.6 / 24.9 / 25.3 / 25.2 / 25.2% (spread 1.5 vol points), against 23.3-23.5% implied by the Dec-31 ladder over the last four frames and 19.6% / 23.6% / 29.1% realised on 7 / 14 / 30 days of hourly bars. Ask-implied 28.8-31.5%. So the touch market is the terminal ladder's vol to within 2 points and no deadline is out of line with another; selling YES at the bids would earn the 1-2 vol points at 3 contracts a rung. The Jan 1 YES ask 0.07 with no bid (fair 0.7c at 24%) cannot be sold: there is no NO ask.
- Centre by tenor (gold, normal-digital fit, last 60 frames): D median -0.55 $, W +0.38 $ (sd 2.3), MON +3.15 $ (sd 3.4) above the ref, i.e. 0 / 1 / 9 bp, the same carry-sized step CROSSTENOR-610 already found (month-end forward above the daily's), about 1c on an ATM rung.
Verdict arithmetic: wall = 1.65c fee + half of a 5.4c spread = 4.4c; gold race residual sd is 2.5c; the executable edge exists only on a 20-lot stale bid.

## Kill condition (pre-declared)
Rejected now on its own measurement. Reopen only if, on frames recorded after 2026-12-24 and by 2027-01-31, a re-run of the script shows all of: (a) at least 10 independent gold-race episodes (UTC-day clusters) with hold-to-resolution net edge >= +3c at >= 100 displayed contracts; (b) the one-hour round trip net of both fees positive in at least 7 of 10 of them; (c) a second race listed (the silver race already shows 0 of 127). A single race resolves once (by 2027-12-30), so its outcome can never test the 3c claim: settlement is not evidence here, the frame count is. If (a) is 0 by 2027-01-31, delete.

## Risks and failure modes
- Repeats LESSONS "a kill test the fund cannot reach" if someone seats a race bot and waits for resolution (14 days expected, 1 outcome, n = 1).
- Repeats "name the stale side and check it has size" (P5-03, P4-03): the one stale side is 20 contracts.
- Repeats the basis lesson (P3-01 / P8-03): the fair is centred on the perp `ref`; the settle feed is Pyth 3712, whose gap to `ref` is unmeasured beyond one bracket (gold-settlement-basis note); at 350 dollars of band $1.3 is 0.4c of probability, so it does not matter here but would for the Dec-31 rungs.
- Martingale assumption: drift of 4%/yr over a 14-day exit time moves the gambler fair by about 1.6c; not applied.
- Frames are 30 min apart; the Thursday 08-10Z maintenance pause froze the race book (ask 0.75 x21) and creates a fake +14c residual in 4 frames.

## Not measured / could not verify
- The Dec-31 gold `KXGOLDHIGHM-31DEC26` event read hit HTTP 429 twice (12:1xZ), so the HIGHM-vs-WHEN dominance and the race-vs-HIGHM/LOWM bound (race(3500 first) >= LOWM3500 - HIGHM3850) were not re-checked live; the bound is at most 0.1 against a race price of 0.62, so it cannot bind.
- Whether Pyth 3712 or the perp `ref` is the race's reference at the barrier; who owns the 20-lot bid; trades in the WHEN books (open interest 0-10, no prints seen).
- No settled outcome exists for any path or race market in the ledger.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi connector `get_event_odds KXWHENGOLDHIT-4000-14DEC261700` (fetched 2026-12-24T12:14:31Z): deadline quotes Jan 1 ask 0.07 / no bid, Feb .22/.31, Mar .36/.43, Apr .45/.52, May .51/.57, Jun .55/.61, Jul .58/.65, bid size 3, ask size 100, rules text (Pyth feed 3712, one-minute candle closes, threshold 4000 inclusive).
- Repo ledger, read only: `data/snaps/*/*.json.gz` (212 frames), `data/cache/perp_candles.json`, `data/meta/rules.json` (KXGOLDHIT rules: "hits $3,500 before $3,850 ... until Dec 30, 2027 11:59 PM EST"), `engine/fees.py`.
- Prior work read so as not to duplicate: BARRIER-502 (race and deadline model, seated), BARRIER-504 and `research/notes/barrier-bounds-2026-12-21.md` (path-vs-terminal bounds; WHENGOLDHIT live snapshot 12-21, nested-deadline margins -11c to -34c), CROSSTENOR-603/604/606/608/609/610/612/613/614/620/621, RATIOMR-604, SPREADMR-208, OVERREACT-824/834/844, LESSONS.md, `research/notes/gold-settlement-basis-2026-12-22.md`. No external web page was opened; no number here comes from one.

## Review (source check, 2026-12-24, Head of Research bell A)
**VERIFIED WITH CORRECTIONS, status `rejected` stands.** No web page was cited; the numbers come from the repo ledger and the author's saved connector quotes (`crosstenor_623_whengoldhit_connector.json`), which I did not re-fetch (Kalshi connector rate-limited the author on KXGOLDHIGHM). `python3 -I research/notes/crosstenor_623_race_vs_ladders.py` reproduces the .out.txt byte for byte. The finding (race book within 0.3c of the vol-free gambler fair; one stale 20-lot 0.62 bid on 12-24 worth about $0.4-1.2) is a null with one episode: unproven in both directions, and no seat is justified.
