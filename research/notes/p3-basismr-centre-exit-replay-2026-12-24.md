# P3: HH basis z-trade, centre x exit replay (2026-12-24, trader requests 1 and 2)

Script: `p3-basismr-centre-exit-replay-2026-12-24.py` (run with `python3 -I`, output `.out.txt`, re-run byte-identical). Inputs are frozen in `.input.json.gz` (tape, bars, slow ticks, P3-02 fills), so the result does not move when `data/` moves on. Paper only; no account tools; nothing under `data/`, `strategies/` or `engine/` changed.

## Verdict
**No rule clears cost, and every rule is unreadable.** Each of the five pre-registered rules made 2 trades, so 2 independent episodes against the 10 needed. All ten trades are net of 2 x 12 bps fees, the crossed spread and engine funding, and every rule's total is negative (-35 to -75 bps per trade). Both episodes fall in the second half of the sample and the first half has none, so there is no out-of-sample check.

No change to the centre or the exit is supported. C1 is identical to V0 (the 12-23 17:00Z release changed no entry or exit). C2 and E1 did worse on these two episodes, which is not evidence that they are worse in general. Nothing here justifies seating a variant.

## Pre-registered rules
Written in the script header before the first run.
- **V0:** 96-open-bar mean centre, exit at z_out 0.4.
- **C1:** the same, without bars in the 3 h after the 12-23 17:00Z release.
- **C2:** EWMA centre, 6 h half-life.
- **E1 exit:** leave when |b - c| < 12 bps + half spread + funding due within 30 min.
- **Entry, all rules:** |z| >= 2.2 and the m1 gate (fees + spread + 36 h of engine funding in the paying direction + 20 bps).
- **Choices I fixed where the request was silent:** only the centre changes (sd is V0's for all); |b - c| in E1 is unsigned (it never caused a hold past the centre, `overshoot_holds=0`).

## Coverage
- Tape 12-19 23:36Z to 12-24 13:35Z, 3,402 rows. 2,372 are valid, giving **80.8 open hours** and 164 open 30-min bars.
- Rows dropped: closed 710, CME break 94, weekend 16, spread above 24.9 bps 64, frozen repeats 146.
- The decision clock is the ledger's slow ticks: 155 valid ones.
- The first 24 open bars are reached at 12-21 10:31Z.
- One release is inside the data.

## Results at z_in 2.2 (bps per trade of $2,500; funding positive = paid)

| rule | trades / episodes | gross | fees | spread | engine funding | real-rule funding | net (engine) | net $ (engine) | net (real) | net $ (real) |
|---|---|---|---|---|---|---|---|---|---|---|
| V0 | 2 / 2 | +13.9 | 24.0 | 6.2 | +18.5 | +30.3 | -34.8 | -17.42 | -46.6 | -23.32 |
| C1 + z_out | 2 / 2 | +13.9 | 24.0 | 6.2 | +18.5 | +30.3 | -34.8 | -17.42 | -46.6 | -23.32 |
| C2 + z_out | 2 / 2 | +0.7 | 24.0 | 5.4 | +18.5 | +30.3 | -47.3 | -23.64 | -59.1 | -29.53 |
| C1 + E1 | 2 / 2 | -27.2 | 24.0 | 5.4 | 0.0 | +30.3 | -56.6 | -28.29 | -86.9 | -43.46 |
| C2 + E1 | 2 / 2 | -45.8 | 24.0 | 5.4 | 0.0 | +30.3 | -75.2 | -37.61 | -105.6 | -52.78 |

- **Halves** (split 12-22 17:46Z): first half 0 trades for every rule; second half equals the table.
- **Sensitivity, z_in 1.5:** identical results for all five. The cost gate blocks the extra signals (19 of 21 for V0 and C1, 7 of 9 for C2), so the gate binds, not z_in.
- **Real-rule funding** is BASISMR-303's definition (19:30Z, touch premium). It is higher here only because of the one short that crossed 19:30Z.

## Reconciliation with P3-02
- **The seated class run unchanged reproduces the ledger exactly.** With engine bars (frozen weekend bars included) and parameters as they stood in time, 6 of 6 fills match in time, side and price, with no extras.
- **With z_in 2.2 / margin 20 for the whole sample,** 6 of 6 still match, but the first entry comes 31 minutes later (12:03Z at 0.3189 instead of 11:32Z at 0.3197).
- **This study's V0 matches 4 of 6 (trips 2 and 3) and misses trip 1.** At 12-21 11:32 V0 sees z +2.86 and a 41 bps deviation, but the m1 gate needs 124 bps (70 of it funding), so it does not enter.
- **Funding check:** the script's engine funding on the real positions is +6.98 and +7.47 against +6.97 and +7.44 on the ledger. It uses `ref`, because the tape has no settlement mark.
- **Actual record:** 3 trips, net -24.56, -11.50 and -5.42.

## Does a z >= 2.2 deviation survive to the next 30-min bar?
**Yes, most of it does on this sample. The 11-minute half-life does not hold up.**

| events (2-min tape) | n (bursts) | mean deviation | left vs the mean at entry | left vs the re-computed mean |
|---|---|---|---|---|
| trailing-3 h z, abs >= 2.2 | 12 (10) | 17 bps | 99% (median 112%) | 81% |
| trailing-3 h z, abs >= 1.5 | 44 (19) | 16 bps | 114% | 92% |
| bot's own z (V0), abs >= 2.2 | 5 (3) | 48 bps | 93% | 91% |

- **All 141 bar closes:** the next-bar slope is +1.09 (fixed mean) and +0.84 (re-computed mean). An 11-minute half-life predicts 0.15.
- **Half-life under this cleaning** (diagnostic added after the first run): 50 min on the whole tape and 27 min on BASISMR-303's own window. 303 printed a 2-min AR(1) of 0.886 there, against 0.951 here. The cleaning differs; I have not proved that is the whole cause.
- **What it means:** a deviation seen at a bar close is usually still there 30 minutes later, so the 30-min clock is not arriving after the reversion. A typical 3 h-detrended 2.2-sigma move (17 bps) is also well under the 30 bps round trip.

## Limits
- About 3.4 days of open market, one price regime.
- Touch fills at full size.
- No HDD size tilt (size fixed at $2,500).
- The spread cap uses the whole-sample median.
- The open flag is that of the row's own 30-min slot.
- **To read any rule at 10 episodes:** at 2 episodes in about 3.4 open days, roughly 17 open days are needed, so mid to late January. The rate is itself very uncertain.
