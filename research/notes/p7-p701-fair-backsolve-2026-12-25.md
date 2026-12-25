# P7-01 (copper ladder fair): back-solve of every logged fair, leave-one-out re-price, centre offset (2026-12-25)

Desk P7 quant, open request #1 of the 12-22/12-24 books. Code: `research/notes/code/p7_p701_fair_backsolve.py`; output it printed:
`research/notes/code/p7_p701_fair_backsolve.out.txt` (deterministic, run twice, identical). Every number below is copied from that output;
nothing is from memory or from the connector. Inputs: `data/fills/*.jsonl` (P7-01), `data/snaps/*/*.json.gz` (the ladder + perp frame at each
fill ts, dt = 0.0 s on all 11), `data/meta/settled.json`, `data/accounts/P7-01.json` (reconciliation only). Read-only, no network.

**Conclusion (5 lines)**
1. The logged fair is the perp ref at vol 0.180, the floor: it reproduces to 4 dp from the frame ref on 10 of 11 fills (the 11th, D22 T5.42, is off by 0.0013 = a ref 0.5 bp lower); realised vol never entered, so the "model" is N(d2) at one fixed vol.
2. Ref-centred, after exact fees, the 11 fills carry +$92.44 at 0.18 (+5.33 c/ct), +$23.36 at 0.22, **-$30.49 at 0.26, -$52.96 at 0.28, -$107.31 at 0.34** (positive fills: 11, 6, 4, 1, 0 of 11). Break-even vols are 0.215-0.337 per fill; the bot's edge exists only below those.
3. The ladder's own other rungs imply vol 0.233-0.273 (median 0.252; 0.239-0.282, median 0.265 with the centre pinned at the ref) and a centre 4.8-14.3 bp below the ref (11 of 11 negative); the held rungs priced on that centre and vol carry **-$57.58 after fees, positive on 0 of 11** (D21 -$14.40, D22 -$22.52, W24 -$20.66).
4. The ladder-minus-ref centre offset at 0.18 vol is -5.0 to -20.4 bp (median -15.7 bp, 11 of 11 negative, about 0.25 c of fair per bp): had the fair netted only that offset, 2 of 11 fills still clear the 5c margin (6 of 11 on the bot's own low-band rule), and 0 of 4 W24 and 0 of 3 D22 fills clear it on the base fair.
5. n_eff = 3 expiries, all YES (the 11 rungs are nested, so one Bernoulli per close): the price paid already gave 0.201 to all three YES, the logged fair 0.264 (LR 1.31), and a model-free constant 0.99 gets LR 4.83; +$489.08 on $1,243.92 of cost+fees is a win-side sample of three, and it proves neither edge nor its absence.

## 1. The 11 fills (all taker YES buys at the ask; D21 = KXCOPPERD-26DEC2117, D22 = KXCOPPERD-26DEC2217, W24 = KXCOPPERW-26DEC2413)

Fee = ceil(0.07*q*p*(1-p)) per fill row: reproduces the recorded fee on 11 of 11 (total $24.34 = account). Edge column = fair - px - fee/q.
Time to close is in clock hours; no weekend closure falls inside any horizon, so trading hours are identical. `ref over K` is the perp ref minus the strike in bp.

| # | expiry | strike | q | px paid | logged fair | perp ref | ref over K (bp) | fill ts (UTC) | hours to close | fee $ | fee c/ct | logged edge (no fee) | edge after fee, c/ct |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | D21 | 5.42 | 146 | 0.81 | 0.9106 | 5.4871 | +124 | 12-20 23:30:25 | 22.49 | 1.58 | 1.08 | +10.06 | +8.98 |
| 2 | D21 | 5.44 | 163 | 0.72 | 0.8265 | 5.4871 | +87 | 12-20 23:30:25 | 22.49 | 2.31 | 1.42 | +10.65 | +9.23 |
| 3 | D21 | 5.46 | 188 | 0.62 | 0.7048 | 5.4871 | +50 | 12-20 23:30:25 | 22.49 | 3.11 | 1.65 | +8.48 | +6.83 |
| 4 | W24 | 5.35 | 138 | 0.86 | 0.9144 | 5.4871 | +256 | 12-20 23:30:25 | 91.24 | 1.17 | 0.85 | +5.44 | +4.59 |
| 5 | W24 | 5.38 | 147 | 0.80 | 0.8563 | 5.4871 | +199 | 12-20 23:30:25 | 91.24 | 1.65 | 1.12 | +5.63 | +4.51 |
| 6 | W24 | 5.41 | 163 | 0.72 | 0.7767 | 5.4871 | +143 | 12-20 23:30:25 | 91.24 | 2.31 | 1.42 | +5.67 | +4.25 |
| 7 | W24 | 5.44 | 185 | 0.63 | 0.6773 | 5.4871 | +87 | 12-20 23:30:25 | 91.24 | 3.02 | 1.63 | +4.73 | +3.10 |
| 8 | D21 | 5.48 | 85 | 0.54 | 0.6110 | 5.4940 | +26 | 12-21 00:32:02 | 21.47 | 1.48 | 1.74 | +7.10 | +5.36 |
| 9 | D22 | 5.44 | 170 | 0.69 | 0.7582 | 5.4805 | +74 | 12-21 16:08:38 | 29.86 | 2.55 | 1.50 | +6.82 | +5.32 |
| 10 | D22 | 5.46 | 197 | 0.59 | 0.6373 | 5.4805 | +38 | 12-21 16:08:38 | 29.86 | 3.34 | 1.70 | +4.73 | +3.03 |
| 11 | D22 | 5.42 | 151 | 0.78 | 0.8334 | 5.4750 | +101 | 12-21 17:10:46 | 28.82 | 1.82 | 1.21 | +5.34 | +4.13 |

Reconciliation: payout - cost - fees by expiry D21 +$175.44, D22 +$158.98, W24 +$154.66 = **+$489.08** (account `real` +489.08); all 11 rungs settled 1.0 in `data/meta/settled.json`.

## 2. Back-solve of the logged fair, and the vol the ladder implies (leave-one-out)

`vol(logged)` = vol making N(d2) at the frame ref equal the logged fair. LOO = least-squares fit (price space) of centre L and vol v to the mids of the
OTHER rungs of the same expiry in the same frame (two-sided, spread <= 5c, mid in [0.05, 0.95]), then the held rung priced at (L, v). `profile v range`
= vols of fit-grid cells within 0.005 rmse of the best (how well the vol is identified). `centre bp (v=.18)` = centre-only fit at the bot's vol.

| # | expiry | K | vol(logged) | P@0.18 - logged | other rungs | LOO vol (joint) | profile v range | rmse | LOO vol, centre = ref | centre-ref bp (joint) | centre-ref bp (v=.18) | held mid | LOO fair (L,v) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | D21 | 5.42 | 0.1800 | -0.0000 | 8 | 0.273 | 0.27-0.28 | 0.0044 | 0.272 | -8.9 | -6.4 | 0.795 | 0.7932 |
| 2 | D21 | 5.44 | 0.1800 | +0.0000 | 8 | 0.273 | 0.27-0.28 | 0.0045 | 0.272 | -8.8 | -5.0 | 0.710 | 0.7098 |
| 3 | D21 | 5.46 | 0.1800 | +0.0000 | 8 | 0.272 | 0.27-0.28 | 0.0043 | 0.272 | -8.6 | -5.1 | 0.610 | 0.6138 |
| 4 | W24 | 5.35 | 0.1800 | -0.0000 | 7 | 0.233 | 0.23-0.24 | 0.0029 | 0.241 | -14.0 | -17.0 | 0.840 | 0.8400 |
| 5 | W24 | 5.38 | 0.1800 | -0.0000 | 7 | 0.234 | 0.23-0.24 | 0.0024 | 0.241 | -14.3 | -16.3 | 0.780 | 0.7746 |
| 6 | W24 | 5.41 | 0.1800 | +0.0000 | 7 | 0.233 | 0.23-0.24 | 0.0029 | 0.239 | -14.0 | -15.7 | 0.700 | 0.7002 |
| 7 | W24 | 5.44 | 0.1800 | -0.0000 | 7 | 0.233 | 0.23-0.24 | 0.0029 | 0.240 | -14.0 | -17.0 | 0.615 | 0.6149 |
| 8 | D21 | 5.48 | 0.1800 | -0.0000 | 8 | 0.260 | 0.25-0.26 | 0.0039 | 0.265 | -14.2 | -14.1 | 0.535 | 0.5324 |
| 9 | D22 | 5.44 | 0.1800 | +0.0000 | **3** | 0.255 | 0.25-0.27 | 0.0031 | 0.282 | -11.7 | -16.6 | 0.670 | 0.6601 |
| 10 | D22 | 5.46 | 0.1801 | +0.0000 | **3** | 0.252 | 0.24-0.26 | 0.0055 | 0.277 | -11.3 | -20.4 | 0.570 | 0.5678 |
| 11 | D22 | 5.42 | 0.1809 | **+0.0013** | 4 | 0.252 | 0.25-0.26 | 0.0010 | 0.257 | -4.8 | -15.7 | 0.775 | 0.7446 |

Reading. (a) Logged fairs: floor vol 0.180 on all 11 (max deviation 0.0009); fill 11 needs a ref of 5.4747 against the frame's 5.4750 (0.5 bp), which I attribute to the
bot's tick reading the ref a moment earlier than the frame; not reproducible from the ledger. (b) The ladder implies 0.23-0.27 for these expiries, 1.3-1.5x the floor, and the
held rung's own mid, inverted at the ref, implies 0.23-0.51 (D21 T5.48 0.513). (c) The D22 fits rest on 3-4 other rungs for 2 parameters (fills 9, 10, 11): treat their vols as indicative.
(d) Rung-filter sensitivity (section 2c of the output): the wider filter F1 (mid in [0.03, 0.97]) changes only fill 8 (0.5324 to 0.5318) and adds one W24 rung; requiring
>= 5 contracts on both displayed sides leaves 3+ other rungs only for W24 (unchanged), because most D21/D22 best bids are 1-7 lot quotes (best-bid sizes of 1.0 at the D21 rungs 5.44-5.50 at fill 1), so
D21/D22 centre and vol are quote-based, not size-robust.

## 3. Edge after the exact fee, c per contract (fair - px - fee/q; positive = beats px plus fee)

`LOO vol@ref` = ref-centred at the vol the other rungs imply with the centre pinned to ref; `LOO (L,v)` = the held rung priced on the fitted centre and vol of the other rungs;
`LOO (c, .18)` = fitted centre only at 0.18 (the bot's model with only the offset netted; not self-consistent, since the ladder implies a higher vol).

| # | expiry | K | px | fee c/ct | bot 0.18 | 0.22 | 0.26 | 0.28 | 0.34 | LOO vol@ref | LOO (L,v) | LOO (c, .18) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | D21 | 5.42 | 0.81 | 1.08 | +8.98 | +4.31 | +0.23 | -1.57 | -6.11 | -0.88 | -2.76 | +7.78 |
| 2 | D21 | 5.44 | 0.72 | 1.42 | +9.23 | +4.45 | +0.73 | -0.83 | -4.56 | -0.21 | -2.44 | +7.81 |
| 3 | D21 | 5.46 | 0.62 | 1.65 | +6.83 | +3.30 | +0.75 | -0.28 | -2.68 | +0.09 | -2.27 | +4.87 |
| 4 | W24 | 5.35 | 0.86 | 0.85 | +4.59 | -0.07 | -4.20 | -6.03 | -10.68 | -2.30 | -2.85 | +3.04 |
| 5 | W24 | 5.38 | 0.80 | 1.12 | +4.51 | -0.43 | -4.40 | -6.09 | -10.21 | -2.62 | -3.66 | +2.40 |
| 6 | W24 | 5.41 | 0.72 | 1.42 | +4.25 | -0.21 | -3.57 | -4.95 | -8.23 | -1.93 | -3.39 | +1.61 |
| 7 | W24 | 5.44 | 0.63 | 1.63 | +3.10 | -0.10 | -2.40 | -3.32 | -5.49 | -1.31 | -3.15 | -0.30 |
| 8 | D21 | 5.48 | 0.54 | 1.74 | +5.36 | +3.31 | +1.86 | +1.29 | -0.05 | +1.72 | -2.50 | -0.83 |
| 9 | D22 | 5.44 | 0.69 | 1.50 | +5.32 | +1.10 | -2.02 | -3.29 | -6.30 | -3.41 | -4.49 | +0.13 |
| 10 | D22 | 5.46 | 0.59 | 1.70 | +3.03 | +0.54 | -1.24 | -1.95 | -3.60 | -1.86 | -3.91 | -4.47 |
| 11 | D22 | 5.42 | 0.78 | 1.21 | +4.13 | -0.57 | -4.36 | -5.95 | -9.78 | -4.12 | -4.75 | +0.19 |

Per expiry and total, dollars after exact fees (sum of q*(fair - px) - fee), with c per contract and the count of positive fills:

| expiry | lots | bot 0.18 | 0.22 | 0.26 | 0.28 | 0.34 | LOO vol@ref | LOO (L,v) | LOO (c, .18) |
|---|---|---|---|---|---|---|---|---|---|
| D21 | 582 | +45.54 (+7.83 c; 4/4) | +22.56 (+3.88; 4/4) | +4.51 (+0.77; 4/4) | -3.06 (-0.53; 1/4) | -21.42 (-3.68; 0/4) | +0.00 (+0.00; 2/4) | -14.40 (-2.47; 0/4) | +32.54 (+5.59; 3/4) |
| D22 | 518 | +21.27 (+4.11; 3/3) | +2.07 (+0.40; 2/3) | -12.47 (-2.41; 0/3) | -18.42 (-3.56; 0/3) | -32.57 (-6.29; 0/3) | -15.69 (-3.03; 0/3) | -22.52 (-4.35; 0/3) | -8.30 (-1.60; 2/3) |
| W24 | 633 | +25.63 (+4.05; 4/4) | -1.26 (-0.20; 0/4) | -22.53 (-3.56; 0/4) | -31.49 (-4.97; 0/4) | -53.32 (-8.42; 0/4) | -12.59 (-1.99; 0/4) | -20.66 (-3.26; 0/4) | +9.81 (+1.55; 3/4) |
| **TOTAL** | 1,733 | **+92.44** (+5.33; 11/11) | +23.36 (+1.35; 6/11) | -30.49 (-1.76; 4/11) | -52.96 (-3.06; 1/11) | -107.31 (-6.19; 0/11) | -28.28 (-1.63; 2/11) | **-57.58** (-3.32; 0/11) | +34.04 (+1.96; 8/11) |

Break-even vol (ref-centred, edge after fee = 0) per fill: D21 0.262 / 0.269 / 0.274 / 0.337 (K 5.42/5.44/5.46/5.48), W24 0.219 / 0.216 / 0.218 / 0.219 (5.35/5.38/5.41/5.44),
D22 0.233 / 0.231 / 0.215 (5.44/5.46/5.42). The ladder-implied vols (0.23-0.27 joint) sit at or above every W24 and D22 break-even and above or at the D21 ones except T5.48 (0.337 vs 0.26).
Because these are in-the-money YES buys, a higher vol LOWERS the fair: the bot's edge is partly the 0.18 floor sitting under the market's vol.
Sign summary: the edge is positive on all 11 only at 0.18; at 0.28 it is positive on 1 of 11; at the ladder's own vol and centre it is negative on 11 of 11 (lot-weighted -3.32 c/ct against fees of 0.85-1.74 c/ct).

## 4. Centre offset and the 5c margin

Counterfactual: the bot's fair with only the centre moved, `P(L_c, K, t, 0.18)`, L_c = ladder centre fitted to the other rungs at v = 0.18 (`centre only`), or the joint LOO centre with the bot's 0.18 vol (`joint centre`).
Margin test = fair - px - fee/q >= 0.05 with the exact fee; `lo-band` = the bot's own decision fair (vol x 0.85) with its 100-lot fee average, i.e. what the bot actually tested.
The bot's rule at the fill (ref-centred, lo-band) passes on all 11 fills (+5.40 to +13.19 c), which reproduces its decision.

| # | expiry | K | centre-ref bp (v=.18) | centre-ref bp (joint) | bot rule at fill (lo-band, ref centre) | netted centre-only, base fair | netted centre-only, lo-band | netted joint centre, base | netted joint centre, lo-band |
|---|---|---|---|---|---|---|---|---|---|
| 1 | D21 | 5.42 | -6.4 | -8.9 | PASS +12.25 | PASS +7.78 | PASS +11.24 | PASS +7.30 | PASS +10.82 |
| 2 | D21 | 5.44 | -5.0 | -8.8 | PASS +13.19 | PASS +7.81 | PASS +11.76 | PASS +6.64 | PASS +10.57 |
| 3 | D21 | 5.46 | -5.1 | -8.6 | PASS +10.07 | FAIL +4.87 | PASS +7.88 | FAIL +3.49 | PASS +6.32 |
| 4 | W24 | 5.35 | -17.0 | -14.0 | PASS +7.81 | FAIL +3.04 | PASS +6.51 | FAIL +3.33 | PASS +6.76 |
| 5 | W24 | 5.38 | -16.3 | -14.3 | PASS +8.40 | FAIL +2.40 | PASS +6.38 | FAIL +2.67 | PASS +6.64 |
| 6 | W24 | 5.41 | -15.7 | -14.0 | PASS +8.13 | FAIL +1.61 | PASS +5.32 | FAIL +1.91 | PASS +5.65 |
| 7 | W24 | 5.44 | -17.0 | -14.0 | PASS +6.05 | FAIL -0.30 | FAIL +2.19 | FAIL +0.31 | FAIL +2.88 |
| 8 | D21 | 5.48 | -14.1 | -14.2 | PASS +7.31 | FAIL -0.83 | FAIL +0.09 | FAIL -0.88 | FAIL +0.04 |
| 9 | D22 | 5.44 | -16.6 | -11.7 | PASS +9.06 | FAIL +0.13 | FAIL +3.40 | FAIL +1.73 | PASS +5.16 |
| 10 | D22 | 5.46 | -20.4 | -11.3 | PASS +5.40 | FAIL -4.47 | FAIL -3.32 | FAIL -1.06 | FAIL +0.65 |
| 11 | D22 | 5.42 | -15.7 | -4.8 | PASS +8.20 | FAIL +0.19 | FAIL +4.10 | FAIL +3.09 | PASS +7.04 |

Counts: base fair still >= 5c on 2 of 11 (both D21, K 5.42/5.44) with either centre; the bot's lo-band rule on 6 of 11 (centre-only) or 8 of 11 (joint centre). By expiry (centre-only, v=.18): D21 mean offset -7.7 bp,
base margin on 2 of 4, mean edge +4.91 c; D22 -17.6 bp, 0 of 3, -1.38 c; W24 -16.5 bp, 0 of 4, +1.69 c. One bp of centre is worth about 0.25 c of fair at these fills, so -15 bp is about 3.7 c of the 5c margin. The offset is negative on 11 of 11
fills, which matches the LESSONS Batch 8 helper range (-6 to -15 bp); this note re-measures it at -5.0 to -20.4 bp (v=.18) and -4.8 to -14.3 bp (joint). The nearest-the-money rungs (K 5.46-5.48 on D21/D22, ref over K 26-50 bp) are the ones whose margin does not survive netting.
Caveat: the netted fair keeps the 0.18 vol; at the vol the ladder implies (0.23-0.27) none of the 11 clears fee (section 3, `LOO (L,v)`), so "6 of 11 on the lo-band rule" is the most favourable reading, not the central one.

## 5. n_eff and what the result does and does not prove

| expiry | rungs held | binding strike (highest held) | px paid on it | logged fair | LOO fair | its mid | cost incl. fees $ | net realised $ |
|---|---|---|---|---|---|---|---|---|
| D21 | 4 (5.42-5.48) | 5.48 | 0.54 | 0.6110 | 0.5324 | 0.535 | 406.56 | +175.44 |
| D22 | 3 (5.42-5.46) | 5.46 | 0.59 | 0.6373 | 0.5678 | 0.570 | 359.02 | +158.98 |
| W24 | 4 (5.35-5.44) | 5.44 | 0.63 | 0.6773 | 0.6149 | 0.615 | 478.34 | +154.66 |

| source for P(all 3 expiries YES) | probability (product over the 3 binding rungs) | likelihood ratio vs price paid |
|---|---|---|
| price paid (ask) | 0.2007 | 1.00 |
| quoted mid of the binding rung | 0.1875 | 0.93 |
| logged fair (ref-centred, 0.18) | 0.2637 | 1.31 |
| LOO fair (L,v) of the other rungs | 0.1859 | 0.93 |
| model-free constant 0.99 | 0.9703 | 4.83 |

Brier on the 11 YES outcomes (lower is better): price paid 0.0962, logged fair 0.0615 (matches the account's own triples), fair at 0.22 / 0.26 / 0.28 / 0.34 = 0.0794 / 0.0954 / 0.1027 / 0.1217, LOO (L,v) 0.1070, the model-free `price + 0.05` 0.0692, a constant 0.90 0.0100.

What the evidence supports: n_eff = 3. Every held rung on an expiry wins iff the close is above the highest held strike, so the 11 fills are three Bernoulli outcomes (D21 and D22 are consecutive closes of one perp and W24 spans both, so they are not fully independent either).
All three were YES with the perp 26-256 bp above the held strikes at fill. A fair that leans high beats any price on that sample whatever its skill: a constant "price + 0.05" beats the price on Brier (0.0692 vs 0.0962) and a constant 0.90 scores 0.0100, better than the logged fair (0.0615).
The Brier edge of the logged fair over the price paid is therefore not evidence of calibration. The price already gave 0.201 to this outcome; the likelihood ratio of the bot's fair over the price (1.31) is below 2 on three observations, and the ladder-implied (LOO) fair has LR 0.93.
The +$489.08 realised pays out the YES side of a position whose downside was never sampled: losing any one expiry at or below its lowest held strike costs its whole cost and fees (D21 -$406.56, D22 -$359.02, W24 -$478.34) against realised +$175.44 / +$158.98 / +$154.66, and if any single expiry had lost every rung with the other two as realised, total P&L would have been D21 -$92.92, D22 -$28.92 or W24 -$143.92 instead of +$489.08 (script line `Total P&L if exactly ONE expiry had lost`).

What it does prove (arithmetic, not inference): the logged fair is the floor-vol, ref-centred N(d2) (10 of 11 exact, 1 within 0.0013); at the ladder's own vol and centre the same 11 fills are -$57.58 after fees (0 of 11 positive), and at any fixed vol of 0.26 or above the ref-centred fair loses (-$30.49 at 0.26, -$52.96 at 0.28, -$107.31 at 0.34).
What it does not prove: that the bot's edge is negative in expectation (three YES closes cannot show a loss or a gain; the ladder's vol is itself a market quote, and the 0.18 floor could be the better forecast of the realised close, which is untested here with n_eff 3), that the ladder centre offset is stable (11 of 11 negative but only three expiries and two days), or that a repaired bot (LOO centre and vol) has edge; at the ladder's own numbers its edge is negative after fee here, so no repaired variant is supported by this data.
Retire P7-01 as already planned. The 12-24 desk book sets >= 8 expiries for the horizon-conditional vol test; this sample (3, all YES) is below that and has no NO outcome.

## Not reproduced / limits

- The bot's own tick context (the ref it read, the 336-bar realised vol, `q.open`) is not in the ledger. The ref is the snapshot ref at the fill ts; fill 11 (D22 T5.42) implies a ref 0.5 bp lower than the frame's, not explained by the data. `perp_tape.json` begins 12-24 03:27Z, so the 12-20/12-21 refs have no second source.
- Quote sizes: the D21/D22 mids come mostly from best bids of 1-7 contracts; with a size filter the D21/D22 LOO fits do not exist (fewer than 3 rungs), so only the W24 numbers are size-robust. D22 fills 9-10 rest on 3 other rungs for 2 fitted parameters (profile vol range 0.24-0.27).
- Neighbour rungs the fund did not hold are not in the ledger (no settle bracket), so no test of where the closes landed relative to the ladder centre was run; no connector read was used.
- Vol and centre are fitted to mids (bid-ask average) in price space; a different loss or mid definition moves the LOO vols by a few vol points (the filter sensitivity is in section 2c of the output), not the sign of the edges at 0.26 and above.
