# P3-06 / P3-07: resting tail bids are never re-vetoed by the model. PM Ilse Varga, 2026-12-15 bell C

Scripts (read-only, `data/` untouched): `pods/P3/research/fill_dist_p306.py` (output `fill_dist_p306.out.txt`),
`pods/P3/research/resting_veto_p306.py` (output `resting_veto_p306.out.txt`, joins fills to `failopen_p3.out.txt` T1).

## Mechanism (from the code)
`candidates()` posts a BTC/ETH tail NO bid only if the bucket centre is ≥ `min_sd` (1.0) model sd from spot and the
model does not price the YES above our fair. `manage()` then cancels a resting bid for only two reasons: near close
(`min_hours`), or the Kalshi price fading (YES ask or a YES print ≥ post + 3c). **It never re-runs the model.** If spot
walks toward the bucket, the order keeps resting as long as Kalshi's YES ask has not moved 3c, and the fill comes
exactly then: a taker buys YES on a bucket that has just become likely. This is the P4-09 lesson in our own book:
a price band is not a risk control. Same code in P3-06 and P3-07 (`manage()` is inside the EVOLVE-BLOCK).

## Measurement (point-in-time spot/DVOL from ledger `cache/ext.json` commits, latest fetch ≤ fill; no look-ahead)
Distance of each crypto tail NO buy from spot at the fill, in the bot's sd with sig = max(0.20, DVOL/100). Realised
vol is not rebuilt, so this sig is ≤ the bot's: distances are upper bounds and the < 1 sd count is a **lower bound**.

| distance at fill | fills | settled | NO lost |
|---|---|---|---|
| < 1.0 sd | **8 of 19** | 4 | 0 |
| 1.0–1.5 sd | 5 | 5 | 1 |
| ≥ 1.5 sd | 6 | 6 | 0 |

(One T-strike fill has no bracket centre; 20 buys in all.)

- The 4 open legs are all under the line now: P3-07 B43875 (0.90 sd, 0.49 sd), and **P3-06 + P3-07 B44125, 50 + 50
  at 96c, 0.48 sd at 04:32Z (spot $44,786, close 12-15 22:00Z)**. By the bot's own model the YES there is worth about
  7–8.5c against 4c paid: about −3 to −4.5c per contract at fill, on 100 contracts of one subject.
- The snapshot join (independent check, failopen T1 "admitted only without a model") agrees: 3 of the 5 crypto buys
  with a 30-min snapshot ≤ 32 min before the fill were in markets the model would veto at that snapshot.
- Outcomes do not show the damage yet: the 4 settled < 1 sd fills all won (12-09, during a rally *through* the
  ladder). n is tiny; outcomes are noise at this size. The model-at-fill edge is the measurable quantity.

## What it means
Part of P3-06's booked "edge@fill" (+0.89c) is measured against `fair = ya × (1 − m)`, a Kalshi-price fair, not
against the model at fill. The model only gated the *post*. The fills that come after spot moves are the
adversely selected ones, and the bot's ledger cannot see it.

## Decision (pods/P3/decisions.jsonl)
Kept both bots (no code-level cause to retire; outcomes are not negative; a fix is one EVOLVE-BLOCK change).
Pre-registered **W52 mutant m2 of P3-06**: `manage()` cancels a resting BTC/ETH bid whose bucket now fails the post
veto (|c − spot| < min_sd × sd, or model YES > fair), or whose model is unavailable (fail closed, as m1). Nothing else
changes. Seat with `--parent P3-06` at W52 if `admit.py` SHIPs and a planted test shows (a) the identical post set and
(b) the planted 0.48-sd resting bid cancelled. Allocation: do not raise P3-06 on 12-16 while this hole is open.
Re-run `fill_dist_p306.py` each shift; if ≥ 10 settled fills sit < 1.0 sd and NO lost ≥ 2, retire P3-06/P3-07 early
rather than wait for W52.
