---
id: SPREADMR-227
title: Leader-conditioned maker on the energy perps (quote WTI/Brent/RBOB/diesel only when the related perp has just moved) - REJECTED, aligned fills -6.3 bp round trip, no better than misaligned (-6.0)
family: spreadmr
desk: P2
mandate: P2
author: "Quant P2 (bell C 2026-12-30)"
status: rejected
claimed_by: null
created: 2026-12-30
---

## Hypothesis
SPREADMR-226 showed a blind passive maker earns about +6 bp gross against a 10 bp round trip. A relative-value desk would quote only where the quoted perp is stale against its related perp. Claim: maker fills ALIGNED with the leader's last-5-minute move (WTI<-Brent, Brent<-WTI, RBOB<-WTI, diesel<-WTI; |gap| >= 5 bp) have a positive markout after the 5 bp fee, and the misaligned mirror is worse.

## Mechanism (why the edge would exist, and who is on the other side)
Crude perps share one factor. A taker who sells into a resting WTI bid just after Brent rose is selling at a stale price, and the WTI mid then follows Brent. The taker pays the lag. It needs a measurable lag between perps at minute scale, and that lag has to be wider than the 10 bp maker round trip.

## Markets and data
KXBRENTFUTURE, KXWTIFUTURE, KXRBOBFUTURE, KXDIESELFUTURE: 110,400 recorded prints 12-27 23:00Z to 12-30 10:36Z (4 UTC days, 60 hour clusters) against the 2-minute tape. Clock: fast. Prereg `research/notes/p2-leader-conditioned-maker-2026-12-30.prereg.txt` (written before any number), script and output in `research/notes/code/p2_leader_conditioned_maker_2026_12_30.*`, note `research/notes/p2-leader-conditioned-maker-2026-12-30.md`.

## Expected edge net of fees and spread, and capacity
Measured: primary cell (4 pairs pooled, aligned, h = 15 min, round trip = markout - 10 bp) n 23,536, 60 clusters, mean -6.33 bp, SE 2.53, lo80 -9.57; halves -4.33 / -8.32; 1 of 4 pairs positive (Brent<-WTI +1.87, SE 11). Misaligned -5.99; aligned minus misaligned -0.34 (SE about 4). Gross aligned +3.67 bp against +4.01 misaligned and +5.32 neutral: the conditioning separates nothing. A blind replication matches every number. One spec, no variants.

## Kill condition (pre-declared)
PASS needed lo80 > 0, both halves > 0, >= 3 of 4 pairs positive and aligned better than misaligned by > 2 SE: 4 of 5 fail. Reopen only if the 5-minute lag gap is replaced by a faster leader signal (needs print-level leader timestamps, not the 2-minute tape) AND 8 UTC days exist (about 2027-01-05); it would need about +10 bp more gross than measured.

## Risks and failure modes
The 2-minute tape cannot see a lead of seconds, so this does not test sub-minute latency games (the 12-29 reopen note says those close inside 60 s on a 2-minute bot clock). RBOB and diesel against WTI use beta 1 across different commodities, which makes "aligned" partly follower noise (a design weakness; the mirror cell shows the same pattern). No queue position, so every figure is an upper bound for a real resting order. Repeats the LESSONS rule "a maker's gross is the half-spread, not edge".

## Sources (each opened by the author; the reviewer opens them again)
- Internal only: data/meta/panel/perp_prints, data/meta/perp_tape_archive, via engine.panel and engine.perptape.
