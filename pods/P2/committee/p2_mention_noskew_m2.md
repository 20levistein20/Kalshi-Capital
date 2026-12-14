# Committee memo: p2_mention_noskew_m2 (MAKER-003 m2 of P2-03, one change: settle window (0, 20] d → (20, 120] d)

**Date:** 2026-12-14 (W51 evolution, CIO ruling R5)

**Files reviewed:**
- Code: `strategies/p2_maker/p2_mention_noskew_m2.py` (diffed against `strategies/p2_maker/p2_mention_noskew.py`).
- Gate, roster and engine: `research/gate/p2_mention_noskew_m2.json`, `fund/roster.json` (P2-03, P1-05), `config/fund.json`, `FUND.md` §5, `RISK.md`, `fund/risk.py`, `fund/referee.py`, `scripts/new_bot.py`, `engine/sdk.py`.
- P2-03 history: `pods/P2/bots/P2-03.md`, `pods/P2/decisions.jsonl`, `pods/P2/NOTES.md`, `pods/P2/committee/p2_mention_noskew.md`, `pods/P2/committee/p2_mention_noskew_m1.md`.
- Ruling and research: `ops/cio/rulings-2026-12-14.md`, `ops/requests/P2-mention-reach.md`, `pods/P2/research/{gis_window_check.md, mention_reach.md, mention_reach_2026-12-10.txt}`, `LESSONS.md`.
- Census: `python3 pods/P2/research/p203_horizon_census.py` (rerun). The committee also wrote two read-only extensions that run m2's own `eligible()` on the same 202 snaps (12-09 01:36Z → 12-14 20:18Z).
- Live check: Kalshi public `get_event_odds` KXEARNINGSMENTIONMU-26DEC17 (fetched 2026-12-14 20:34Z).

**Diff:** three hunks: the docstring, line 61 (`max_settle_days: 14` → `settle_days: [20, 120]`) and line 90 (the window check). The gate is SHIP, hash 25d5cf3adfc66bd6, with 0 fills in every smoke and replay run, so it does not exercise the change. Two docstring facts are wrong:
- The census note it cites, `pods/P2/research/2026-12-14-p203-horizon-census.md`, does not exist.
- MU's expiration is 2027-03-17T23:00Z. That is call + 90 d. The "+93 d" figure counts from 12-14.

## Bull
- **The ruling asks for exactly this.** CIO R5: "seat it as the W51 mutant with `--parent P2-03`". The pod pre-registered it on 12-10 (`decisions.jsonl:31`).
- **The supply is new.** No other bot can reach it: P2-03 is capped at 20 d, and P1-05's `max_res_days` is 20.
  - In the census, m2's vol24 top-10 has 809 sized strike-snaps on calls no fund bot can quote: GIS 500 and MU 309.
  - Mean vol24 is 177.8 on MU and 49.8 on GIS.
  - Live MU books are active: BUYB vol24 851, RESE 604 (24/26c), TAIW 432.
- **It is cleanly isolated.**
  - In all 202 snaps, no strike is eligible for both bots at once.
  - No snap has both bots on the same call, because every event has a single expiration.
  - So the m1 failure (prints go once per fund, so P2-03's tally gets cannibalised) does not arise, and the ledger line stays separate.
- **In December it touches only GIS and MU.** The heads of the Dec 17–18 calls passed on 12-11.
- **The risk is small and capped.**
  - Each call is capped at subj_frac 0.015 × the $5,000 rookie equity = $75. Even if both GIS and MU lock until their fallback dates, that is ≤ $150.
  - Mention markets settled on the call before: CHWY settled 12-09 17:56Z, against an expiration of 12-23.
  - 10 strikes × 2 sides = 20 orders, inside the limits of 30 resting orders and 25 per tick.
- **Two calls answer the CIO's open question.** Do fallback-expiry events settle at the call or at the fallback date? That is a yes/no observation, not a statistical verdict.
- **Q1 reach.** MSFT/AAPL list at call + 90.9 d, STZ at + 24.9 d (`mention_reach.md`).

## Bear
- **"Never the same strike" is false over time.** The test is `exp − now`, not `exp − call`.
  - On 12-11 from 00:26Z to 14:40Z, m2 was eligible on 29 strikes: ACN 7, BB 6, KMX 8, NKE 8, all expiring 12-31, at 20.0–20.6 d.
  - P2-03 then quoted those same 29 strikes.
  - They make up 256 (24%) of m2's 1,065 sized top-10 strike-snaps. Those are not far-expiry strikes, so the ledger line would not measure far-expiry risk alone.
- **In January this split repeats on most calls.** 29 of 37 reachable calls list at call + 14.6–18.9 d (`mention_reach_2026-12-10.txt`). m2 takes each call's first ~15 h (ACI/DAL ~117 h of 148 h), then hands the strike to P2-03.
  - m2's inventory on those strikes is stranded: it no longer quotes them, so it cannot unwind them.
  - P2-03 may then bid YES against m2's NO, and the lineage carries $150 per call.
  - NKE/KMX/BB are also P1-05's calls, where P2-03 and P1-05 together already hold $268 short YES (`NOTES.md`).
- **Supply ends 12-17 04:00Z.**
  - The idle rule retires a bot after 5 days with no fills, positions or orders (`fund/referee.py:47`), likely around 12-22.
  - CALM's head opens on 12-31.
  - The kill rule needs 20 calls and 800 contracts. m2 gets 2 calls.
- **The books are thin.**
  - MU's median spread is 12c against 6c on GIS. Live MU STRA is 16/38c, BUYB 35/50c, and TAIW has a YES bid of only 0.52.
  - NO is marked at the bid, so m2 opens at a loss on paper.
  - MU's rules key on the "next" call, so a slipped call rolls the position to 2027-03-17.

**Lean: SEAT, with conditions.** Seat now for GIS/MU only, because December is clean, costs at most $150 and answers the CIO's settlement-timing question. Pre-register:
1. Retire m2 by 12-30 23:59Z, before CALM's head opens.
2. Re-key any January version to `exp − call_day > 20 d`.
3. Fix the docstring.

## PM addendum (Dev Ranganathan, 2026-12-14 20:4xZ)
Bear fact 1 accepted and fixed before seating: the floor is now on the listing (exp − call day > 20.5 d), not exp − now. Census v2 shows 0 strikes
and 0 calls ever shared with P2-03 (`pods/P2/research/2026-12-14-p203-horizon-census.md`). Docstring fixed (MU = call + 90 d; the cited note exists),
fresh gate SHIP 95925b52f9f6c101. January: m2 only sees calls listed > 20.5 d past the call, so it no longer takes the first hours of the
call + 14.6–18.9 d listings. Retire-by-12-30 not adopted as a date; replaced by the settlement-lag kill below, and the code's idle rule stands.
