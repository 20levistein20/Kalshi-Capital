# P3-06: where in a market's life the tail-NO maker fills (2026-12-13, PM P3)

Script: `pods/P3/research/fill_tau_p306.py` (run from the repo root; output `fill_tau_p306.out.txt`). Read-only:
`data/fills` and `data/accounts/P3-06.json`; tau = close (from the ticker, EST -> UTC) minus fill time. No outcomes.

| tau at fill | events | contracts |
|---|---|---|
| 0-12 h | 14 | 284 |
| 12-24 h | 6 | 108 |
| 24-48 h | 2 | 7 |
| 48-96 h | 2 | 61 |
| > 96 h | 0 | 0 |

- 85% of filled quantity came in the last 24 h; the longest tau at any fill is 60.7 h.
- On Sunday 12-13 the only listed KXBTC/KXETH closes are 12-13 22:00Z and the Friday 12-18 22:00Z ladder. 9 of
  P3-06's 11 resting orders are on 12-18 at tau 129 h, five of them behind 6,000-8,300 contracts at 97c. They hold
  resting slots (max_resting 16) and subject budget where the bot has never been filled.
- Caveats: n = 24 fill events over 7 subjects; the 12-11 16:41Z -> 12-13 06:00Z engine gap removed the window in which
  orders placed days out would have aged into the last day. TTL expiry does not mark a market done (only fade
  cancels do), so a far order re-posts and re-joins the back of the queue rather than burning the market.
- Pre-registered (decisions.jsonl): W52 mutant `max_days` 7 -> 3 only if at >= 60 fill events the share beyond 72 h
  is still < 5% AND a candidates() replay shows max_resting binding against a <= 72 h candidate in >= 10% of snapshots.
