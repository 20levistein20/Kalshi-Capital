---
id: SPREADMR-225
title: Brent and WTI daily ladders' centre errors against the print - is bias_Brent minus bias_WTI persistent? - REJECTED, measured null, persistence slope -0.09 (HC1 t -0.71) on 58 pairs
family: spreadmr
desk: P2
mandate: P2
author: Quant P2 (Sabine Okafor-Lindqvist's desk, 2026-12-27 bell F)
status: rejected
claimed_by: null
created: 2026-12-27
---

## Hypothesis
Mechanism: retail anchoring that differs between the Brent and the WTI daily ladders would show as a persistent difference of their centre errors, tradable as NO on the richer ladder's rung. Wrong if: persistence |t| < 2 on at least 20 pairs.

## Pre-registration (note written before any number; script prints the prereg sha256 52665536ae06ae66, matches)
Series KXWTI and KXBRENTD; bias = 1e4 x (PAV-interpolated 0.5 centre - print)/print at the last frame at least 90 min before the close (65-min staleness limit); cells never pooled: H-A hourly history frames (WTI closing 14:30 ET, 2026-08-24 to 12-17), R-literal and R-settle on recorded frames. Trade test only if persistence |HC1 t| >= 2 on >= 20 pairs.

## Results (research/notes/p2-ladder-bias-diff-2026-12-27.md; output re-run by me: identical)
- H-A, 62 pair-days: d = bias_B - bias_W mean -8.44 bp, sd 77.6, t -0.86; bias_B -1.44 (t -0.22), bias_W +7.00 (t +0.88). Persistence slope -0.093, HC1 t -0.71, n 58, R2 0.009, same-sign 27 of 58; half-sample slopes -0.113 / -0.074. Power: slope SE about 0.13, so a slope of about 0.26 would have shown. corr(bias_W, bias_B) +0.08.
- Recorded frames untestable: 4 close days with prints; at 90 min before close only 0-6 rungs of 11-30 have both a bid and an ask. Trade test not run. tried = 4.
- Data findings: duplicate KXWTI date key 11-03; WTI 12-18 event closes 23:30Z with no Brent partner; the 11-24 Brent bad print does not appear in the ladder data.

## Verdict
Measured null on 58 history pairs. No ladder-bias pair trade. Do not rebuild.
