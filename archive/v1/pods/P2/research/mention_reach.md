# P2-03 reach audit — which earnings calls can the mention maker ever quote? (2026-12-10 19:30Z, PM bell B)

Prompted by P1's `ops/requests/P1-prefix-budget-alpha-cut.md`. Script: `mention_reach.py` (read-only; snapshot
`data/snaps/2026-12-10/1923.json.gz` + the engine's own `prefix_series` on the cached series/event lists).
Full table: `mention_reach_2026-12-10.txt`. P2-03 eligibility as seated: `call − 6 d ≤ now < call + 4 h` and
`end − now ≤ 20 d` (roster override `max_settle_days` 20; `end = exp or close`).

## Result: 66 dated calls, Dec 10 → Jan 31
| reach | calls | which |
|---|---|---|
| full window (148 h) | 4 | C, JPM, GS, JNJ (end ≈ call + 0.9 d) |
| near-full (133 h; end = call + 14.6 d, Kalshi's default) | 26 | incl. every Dec 17–18 call but WGO |
| shortened by the 20-d cap | 3 | ACI, DAL 31 h (end call + 18.9 d); ARITZIA 55 h |
| **never — settle cap** | 4 | **GIS Dec 16** (exp 2027-03-31, confirmed on public `get_market` 19:29Z), STZ Jan 7 (exp call + 24.9 d), MSFT, AAPL (call + 90.9 d) |
| **never — not fetched** | 10 | **WGO Dec 18**, WFC, UAL, TXN, UNH, UNP, V, VZ, XOM (alphabetical prefix cut, P1's finding), **AIR Jan 5** (new `KXMENTIONEARN*` naming; P2-03 `series` is a prefix match on `KXEARNINGSMENTION`) |
| fetched, no market in snapshot yet | 19 | far-dated late-Jan calls; recorder drops vol24 = 0 legs. Re-check in January. |

## What it costs P2-03
- **December**: 8 calls remain (GIS, ACN, BB, KMX, NKE, CCL, WGO + tonight's COST/ORCL already in the book). We can reach
  6 of the 8 Dec 16–18 calls. **GIS is the single most active in-band strike set left this month** (BRAZ vol24 159,
  46/48c; TARI 56, 44/48c; 4 strikes in the 15–85c band) and we are locked out by our own cap, not by the market.
- **Kill-rule clock**: THESIS needs 20 distinct calls; 3 counted so far. Losing 14 of 66 calls (21%) through
  January stretches the evidence clock by ~a week; the holiday gap Dec 19 → Jan 5 already costs two.
- The cap was set by the CIO at seating (`fund/roster.json`, "max_settle_days 20 (not 14)") to fit the 14-day
  default. Its purpose — not tying capital up in far-settling markets — does not apply here: `call_day()` already
  pins the call date from the ticker, mention markets resolve on the call (the engine settles on Kalshi's
  `result`), and the far `exp` is Kalshi's fallback date, not the call. Risk per call is unchanged (subject cap).

## Decisions
1. **Co-sign P1's engineering ask** (date-ordered prefix budget + `KXMENTIONEARN` prefix for P2 too):
   `ops/requests/P2-mention-reach.md`.
2. **Ask the CIO** (owner of the seating override) to raise P2-03's `max_settle_days` 20 → 120; same request file.
   No code change by P2: a mutant on this one param would quote the parent's exact level on every shared call, and
   P2's pre-registered rule (decisions.jsonl, 17:09Z) is that same-level mutants are replacement or replay only.
3. If neither is answered by Monday's W51 evolution: P2-03 m-candidate = `max_settle_days` 120 **and**
   `series` += `KXMENTIONEARN` is two changes, so the evolution mutant takes `max_settle_days` only, judged as
   a replacement against the parent's per-call tally at that time.
