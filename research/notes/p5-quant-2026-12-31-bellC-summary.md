# P5 quant, 2026-12-31 bell C (11:49Z-12:10Z): the stop_gap replay and the AAA predictions

## 1. Trader request 1 (12-31 04:10Z): P5-02 with stop_gap off / 0.25
Design: three runs only, `backtest.py strategies/p5_path/p5_touch_race.py --mode fine --series KXWTIHIT,KXGOLDHIT,KXSILVERHIT`,
live params (min_edge 0.075 from overrides.json) with `--params` on top: stop_gap 0.15 (live), 0.25, 1.0 (off).
A blind subagent ran all three (`p5-stopgap-blind-2026-12-31.md`, script and out.txt next to it). I re-ran the baseline
and the 0.25 run myself: byte-identical numbers.

| run | fills | pnl (tool line) | closed bet | verdict |
|---|---|---|---|---|
| stop_gap 0.15 | 4 | -9.78, fees 1.74 | -9.11 | LOSES on the recorded books: -9.11 over 1 close day |
| stop_gap 0.25 | 5 | -20.02, fees 1.48 | -19.35 | LOSES on the recorded books: -19.35 over 1 close day |
| stop_gap 1.0 (subagent) | 3 | -27.92, fees 1.02 | none closed | no closed bet: nothing shown (a mark, not a realised loss) |

Baseline reproduces the four live P5-02 fills inside its window to the second, lot, price and fee (silver 20 @ 0.53,
gold 5 @ 0.75, WTI 41 @ 0.71, WTI sell 41 @ 0.52). Not reproduced: the 12-24 gold NO buy and its 12-28 exit (before the
fine window; its booked edge 0.062 is under the live 0.075).

What the ledger book shows after the exit (my check, `panel.frames(fine=True)`, KXWTIHIT 76V83): bid 0.52 at 04:00Z, 0.54 at
05:33Z (best), 0.51 at 06:35Z, 0.44 at 07:06Z to 09:41Z, then 0.06 / 0.97 with 17.9k and 34.4k displayed from 10:12Z;
`vol` stays 1336.02 and `last` 0.69 throughout: no print after the entry day. The 0.06 bid is a near-empty-book quote, not
a traded price, so the variants' large losses are a mark on a thin book and not a model signal.
Read: holding the 41 lots instead of the 04:00Z stop would have been worth at most 0.54 (+$0.82 on 41 lots, before the exit
fee of 0.72 is counted against it) and 0.44 from 07:06Z; the model's own fair kept falling to 0.32 by 10:12Z, so the stop did
not sell below a value the model went on to hold. On this one event the stop_gap clause helped or was neutral. n = 1 exit,
1 bet, 1 close day, 1 market: it tells nothing about whether stop_gap costs money on average, and I changed no strategy file.
One-tick-later line: none of the fills has a recorded row within 200 s, so the result has no lower bound for quote age.
All fine runs are upper bounds on perp-priced files (106 of 255 ticks hold a perp index newer than the quotes); I ran no
`--perp-lag 1` (it would be a fourth variant).

## 2. The AAA predictions (BARRIER-510)
Both events closed 12-31 04:59Z and have no `result` yet (connector `get_market` at 11:50Z: status closed, result empty;
expected expiration 2027-01-01 05:15Z for the gasoline, 2027-01-07 for the diesel). Last prices 0.01 (MINM 3.30) and 0.99
(MINY 4.90) agree with the filed calls (NO and YES). Not scoreable until `panel.outcomes` holds them.

## 3. Trader request 2 (re-date the BARRIER-511 / 512 plans)
Accepted: the three open races close in 2027-12-31 / 2028-01-01, so "settle" means a barrier print; BARRIER-511 is scored on
stale-book episodes (needs 10, has 1 under the pre-registered rule) and prints only; BARRIER-512 on hold-out months.
