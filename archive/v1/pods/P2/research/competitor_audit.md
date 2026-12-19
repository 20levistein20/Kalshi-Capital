# P2 competitor audit vs LESSONS ## P6-08 ("a maker that may quote only books nobody else is making")

P2 researcher, 2026-12-10, read-only. Script: `pods/P2/research/competitor_audit.py` (stdlib; gates and params imported
from the shipped strategy files + `fund/roster.json` overrides). Every number below is printed by:

    python3 pods/P2/research/competitor_audit.py <bare clone of the data branch>      # -v lists every ended episode

Data: 446 ledger commits 12-09 01:42Z -> 12-10 17:04Z (39.4 h; commit gap median 6.0 min, max 7.8), 78 engine snaps
(median gap 30.6 min), 74 P2 fills, recorder tape for 78 P2-universe markets.

## Method (short; full text in the script docstring)
- **Episode** = maximal run of consecutive commits with >= 1 resting order of the bot on that market. Duration on the
  commit grid (+- one ~6-min step at each end). Orders that lived < 1 commit are invisible.
- **End reason**, at the first commit without an order, in this order: bot hold in `mem` -> the strategy's own time
  window -> own fill since the last quoted commit -> band from the bot's own `mem` (P2-04 `emean`, P2-05/06 `mids`,
  exact at 6 min) -> P2-03/04/05 "picked, no order" in `mem` -> first snap after the last quoted commit (<= 35 min):
  spread < min_spread ("narrowed"), band, one-sided, P2-03 rank > max_strikes, else "unknown: eligible at snap".
- **Narrowed ends**: the snap book vs the bot's last quotes and fair (from its orders); then the recorder tape in the
  first 60 min out, and the bot's own price rule applied to the narrowed book with min_spread removed (counterfactual
  "quote at the touch"), with a 30-min snap markout.
- **Where takers trade**: snap pairs <= 45 min apart, universe market at the first snap, dv = vol change, split by
  whether the book was eligible at the first snap.

## 1. Episodes and how they ended

| bot | min_spread | markets | episodes | median min (p25/p75) | single-commit | narrowed | other ends |
|---|---|---|---|---|---|---|---|
| P2-03 mention | 0.03 | 37 | 97 | 39 (12/107) | 18 (19%) | 25 | rank cut 22, unknown 20, window 14, hold 7, band 5, filled 3, caps 1 |
| P2-04 TSA | 0.02 | 3 | 4 | 231 (103/403) | 0 | 1 | filled 1, window 1, hold 1 |
| P2-05 wx ladder | 0.02 | 15 | 52 | **8 (6/14)** | **25 (48%)** | **25** | unknown 12, hold 7, band 5, filled 2, window 1 |
| P2-06 shoulder NO | none (joins touch) | 11 | 12 | 23 (13/39) | 1 (8%) | n/a | hold 5, YES ask < 13c 3, unknown 3, window 1 |

No episode was open at data end; 10/2/1/1 were already open at data start. P2-04 parity check: its one in-band, unheld,
in-window end had a half-cent `mem` mid (odd spread), consistent with the 1c book the snap shows.

## 2. Narrowed ends: the first competing quote vs the bot's edge

| bot | n | snap exact / lagged (median lag) | new spread | new touch inside bot quote: both / bid / ask / neither | side that moved: bid / ask / both / book moved | bot edge fair-bid / ask-fair | new touch fair-yb / ya-fair |
|---|---|---|---|---|---|---|---|
| P2-03 | 25 | 4 / 21 (16 min) | 1c x11, 2c x14 | 11 / 13 / 1 / 0 | 2 / 17 / 1 / 5 | 1.50 / 1.50c | 0.50 / 1.00c |
| P2-04 | 1 | 0 / 1 (12 min) | 1c x1 | 0 / 0 / 1 / 0 | 0 / 1 / 0 / 0 | 1.00 / 1.00c | 1.00 / 0.00c |
| P2-05 | 25 | 8 / 17 (10 min) | 1c x25 | 10 / 5 / 9 / 1 | 9 / 13 / 0 / 3 | 2.27 / 2.21c | 1.28 / -0.28c |

P2-03's bid is mid - 2.5c by design (NO skew), so "inside its bid" is true of any 3c book; its ask (~ the mid) is the
side that matters, and there the new ask came in on 17 of 25.

Tape in the first 60 min after the bot left (recorder sample) and the counterfactual "keep quoting at the touch":

| bot | market-h | prints recorded in | contracts | inside bot's last quotes | at/through its last level | reach own rule at narrowed book | their edge vs fair | 30-min markout |
|---|---|---|---|---|---|---|---|---|
| P2-03 | 21.3 | 2/25 | 115 | 115 | 0 | 97 (1 episode) | +0.00c | +3.31c |
| P2-04 | 1.0 | 1/1 | 23 | 0 | 23 | 0 | - | - |
| P2-05 | 15.4 | 17/25 | 1592 | 686 | 906 | **1087** (86 prints, 12 episodes; ask side 810, bid 277; top episode 43%) | +2.50c | **-3.81c** |

## 3. Eligible share, persistence, where the volume trades, fill timing

| bot | snap universe eligible | eligible -> still eligible next snap | commit level: in-band unheld in-window quoted | volume when eligible / narrow (per interval) | fills (contracts, /day) | first-step fills | min since episode start p25/med/p75 | own 30-min markout |
|---|---|---|---|---|---|---|---|---|
| P2-03 | 715/1318 (54%) | 636/682 (93%) | - | 48% / 52% (5 / 7) | 53 (299, 184/day) | 2 of 52 | 52 / 191 / 544 | +0.28c (299) |
| P2-04 | 63/81 (78%) | 54/58 (93%) | 206/210 (98%) | 57% / 43% (5 / 13) | 5 (10, 6/day) | 0 of 5 | 54 / 85 / 331 | +5.85c (10) |
| P2-05 | 116/258 (45%) | 63/104 (61%) | **179/668 (27%)** | **33% / 67% (67 / 109)** | 12 (119, 73/day) | **4 of 10** | **6 / 8 / 29** | -0.53c (119) |
| P2-06 | 98/708 (14%) YES ask 13-18c | 76/89 (85%) | - | 14% / 86% (69 / 68) | 4 (35, 22/day) | 1 of 4 | 12 / 25 / 39 | -2.86c (35) |

P2-06 eligible snaps by spread: 1c 57 of 98, 2c 17, 3c+ 24: it quotes competed 1c books. Buy orders posted at a new
price level (q_ahead 0): P2-03 71%, P2-04 40%, P2-05 21%, P2-06 4% (median q_ahead 0 / 5 / 9 / 14).
Re-quoted later on the same market: P2-05 37 of 52 (out-gap median 20 min), P2-03 60 of 97 (33 min).

## 4. Verdict and pre-registered recommendations

| bot | P6-08 type? | why (numbers above) | recommendation |
|---|---|---|---|
| P2-03 | **No** | gap state is the normal state: 54% of universe snaps eligible, 93% persist; narrowed 25/97 ends; fills come late (median 191 min in, 2/52 in first step); takers trade as much in eligible books (5 vs 7/interval) | **Keep**, min_spread 0.03 unchanged. No mutant. |
| P2-04 | **No** | quotes 98% of in-band unheld in-window market-commits; 1 of 4 ends narrowed; TSA books stay wide (93%) | **Keep**, unchanged. Sample is 3 markets / 5 fills: re-run at W51 with the hold rule already pre-registered. |
| P2-05 | **Yes** (eligibility) | gapped state lasts minutes: median episode 8 min, 48% single-commit, 27% of quotable market-commits quoted, 61% snap persistence; 25/52 ends by a 1c book, new touch inside its quote in 24/25; 67% of universe volume trades in narrow books (109 vs 67/interval); fills cluster at episode start (4/10 first step, median 8 min) | **Keep min_spread 0.02; do NOT lower it or quote at the 1c touch**: the prints that would reach its own rule at the narrowed book mark out -3.81c (1087 contracts, 12 episodes). Pre-register: judge only by the thesis kill rule (60-min markout < -0.25c after 1,500 contracts or 14 days; at 73 contracts/day the 14-day clock binds). No at-touch or wider-edge mutant unless a tape replay shows a non-negative markout at the touch. |
| P2-06 | **No** (no gap filter) | joins the best NO bid; 57/98 eligible snaps were 1c books; ends are holds (5), a cheaper YES seller pushing the ask below 13c (3, by design), window (1) | **Keep**, none. Its open question is queue (median 14 ahead, 4% own level) and 4 fills, not competition. |

So P2 has one P6-08-type maker (P2-05), and for it the P6-08 remedy "size the edge to the competition" is not
supported by the data: the competitor's 1c book is where the adverse flow is, so the gap-only quoting is the safer form.

## Caveats and what could not be measured
- Resolution: commits ~6 min, snaps ~30 min. Most narrowed ends are classified from a lagged snap (P2-03 21/25, median
  16 min; P2-05 17/25, median 10 min). "unknown: eligible at snap" (P2-03 20, P2-05 12, P2-06 3) can be a sub-snap
  narrowing that re-widened, the NWS gate, caps, or rank; the script cannot tell them apart.
- Competitor identity is unknowable: "new bid/ask" = the touch improved vs the previous snap; "book moved" = both sides
  shifted (a price move, not a new maker).
- The recorder tape is a sample (a variable slice of each 30-min step); prints were recorded in only 2/25 P2-03
  narrowed windows. Volume shares use snap `vol` and are complete but coarse (30-min intervals; vol24 == 0 markets dropped).
- The counterfactual counts prints, not fills (no queue, no 0.5 print fraction): an upper bound on volume, and its
  markout is a 30-min snap mid, not settlement; 43% of it is one episode.
- NWS gates (P2-05, P2-06), caps and rank cut-offs are not replayed in the snap universe; eligible shares are upper bounds.
- 39.4 h of data; P2-04 (4 episodes, 5 fills) and P2-06 (12 episodes, 4 fills) are too small for markout conclusions.
