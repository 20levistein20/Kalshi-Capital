# P2: leader-conditioned maker on real energy-perp prints (2026-12-30, Quant P2, bell C)

**Verdict: measured null (SPREADMR-227 rejected), no bot, nothing seated.** Prereg (written before any conditional number): `p2-leader-conditioned-maker-2026-12-30.prereg.txt`. Script/output: `code/p2_leader_conditioned_maker_2026_12_30.py` / `.out.txt`.

## What was asked
SPREADMR-226 (12-29) measured a maker at the touch on any print: gross +6 bp, round trip -3.8 bp. This asks whether quoting only where the related perp has just moved (5-minute gap >= 5 bp, beta 1: WTI<-Brent, Brent<-WTI, RBOB<-WTI, diesel<-WTI) gives the maker a positive net markout, with a misaligned mirror cell as the control.

## Data (state it on any reuse)
110,400 prints (diesel 64,639, RBOB 17,405, WTI 15,164, Brent 13,192) from the 12-27 23:00Z reopen to 12-30 10:36Z: 4 UTC days, 60 hour clusters, first and last day partial, so even a PASS would be a lead. Quotes from the 2-minute tape; 300 s staleness rule; maker fee 5 bp each way and an exit at the mid (optimistic); no queue position, so all numbers are upper bounds. Drops: 251 stale pre-quote, 185 no signal rows, 47 / 277 / 1,856 no exit row at 5 / 15 / 60 min.

## Result (bp; primary = 4 pairs pooled, aligned, h = 15 min, round trip = markout - 10)
- Aligned: n 23,536, mean **-6.33**, SE 2.53, lo80 **-9.57**, halves -4.33 / -8.32, **1 of 4 pairs positive** (Brent<-WTI +1.87, SE 11.4; WTI<-Brent -2.1; RBOB<-WTI -8.7; diesel<-WTI -6.7; diesel is 73% of the cell).
- Misaligned mirror: n 18,731, mean -5.99. Aligned minus misaligned **-0.34** (SE about 4.0-4.4): the signal has the wrong sign and no size. Neutral (|gap| < 5 bp): -4.69.
- Gross markout: aligned +3.67, misaligned +4.01, neutral +5.32. All 36 context cells are in the output file (Bonferroni count 12 for pair x h); the isolated positive cells (Brent<-WTI misaligned at 5 and 60 min, SE 9-12) are misaligned or noise.
- PASS conditions: lo80 > 0 FAIL, >= 8 clusters pass, both halves positive FAIL, >= 3 of 4 pairs FAIL, aligned beats misaligned by 2 SE FAIL.

## What it closes and does not
Closes: at a 5-minute horizon on the 2-minute tape, no energy-perp maker gets paid for quoting with the related perp's move. Does not test: a lead of seconds (needs print-level leader timestamps), queue position, or days beyond 12-30. The earlier energy-perp maker line (SPREADMR-226) and this one share data, so they are not independent evidence. Re-run unchanged at 8 UTC days (about 2027-01-05); it would need about +10 bp more gross to pass.

## Replication and audit
A blind subagent coded the prereg from the two prereg files only (not my script, output or the 12-29 numbers) and matched the primary cell exactly (n 23,536, mean -6.33, SE 2.53, lo80 -9.57, halves -4.33 / -8.32, 1 of 4, misaligned -5.99, difference -0.34) and the context cells to 0.01 bp. Its audit points: the SE under the alternative reading (SE of the unweighted mean of cluster means) gives lo80 -8.59, same verdict; its treatment of crossed quotes differs from mine (it drops 150 RBOB prints whose signal rows were crossed, my script removes crossed rows from the tape first and looks back to the next valid row) and the primary cell still matched at the printed precision; "aligned" for RBOB and diesel against WTI mixes the follower's own noise into the gap (design weakness, same pattern in the mirror). Looks counted: this one spec, no parameter search.
