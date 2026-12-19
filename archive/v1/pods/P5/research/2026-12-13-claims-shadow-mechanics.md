# Claims shadow log: commands, retention deadline, mechanics test and live preview

P5 researcher (Opus), for PM Celeste Navarro, 2026-12-13 ~15:10-15:20Z. Paper research only. No orders. `data/` was read, not
written. Script: `pods/P5/research/claims_shadow_log.py` (stdlib + read-only imports of `engine/fees.py` and `claims_holiday.py`).
Tests: `python3 -m pytest -q pods/P5/research/test_claims_shadow_log.py` (13 pass). It implements §6 of
`2026-12-11-claims-holiday-weeks.md` with the §1 ladder method (`claims_holiday.ladder_stats` / `p_ge`, unchanged).

## The two commands (run `bash scripts/sync_data.sh` first)

**1. Any time after Wed 2026-12-16 13:30Z** (T-24h record; no print yet):

```
python3 pods/P5/research/claims_shadow_log.py --event KXJOBLESSCLAIMS-26DEC17 --week 2 --fair "N(177.3,7.3)" --last-print 193 --t24 2026-12-16T13:30:00Z --out pods/P5/research/2026-12-16-claims-shadow-26DEC17-t24.md
```

**2. After the Thu 2026-12-17 13:30Z print** (rebuilds T-24h and T-1h from the archive, scores the print, updates the tally):

```
python3 pods/P5/research/claims_shadow_log.py --event KXJOBLESSCLAIMS-26DEC17 --week 2 --fair "N(177.3,7.3)" --last-print 193 --t24 2026-12-16T13:30:00Z --t1 2026-12-17T12:30:00Z --print <SA advance, thousands, e.g. 178> --tally pods/P5/research/claims_shadow_tally.json --out pods/P5/research/2026-12-17-claims-shadow-26DEC17.md
```

- If a shift happens to be live at T-24h or T-1h, save a `get_event_odds` read in the format of
  `claims_live_26DEC17_20261213T151206Z.json` and add `--t24-live FILE` / `--t1-live FILE`. A live read is used if fetched
  within 60 min before to 15 min after the target; it has the quiet strikes the archive drops (see below). Otherwise the
  archive is used.
- Later releases (§6 generic rule): e.g. Dec 24 `--event KXJOBLESSCLAIMS-26DEC24 --week 3 --prior-mean 3.8 --prior-sd 11.6
  --last-print <Dec 17 advance>` (sd is inflated by sqrt(1+1/9) inside the script, giving §6's 12.2), same `--tally`.
- Open point for the PM, not decided here: §6 says "last print" is the value "as revised in the release itself". If the Dec 17
  release revises 193, that revision is only known at the print. Command 2 keeps the pre-registered N(177.3, 7.3).

## Retention: the deadline

- `config/fund.json` `tick.snapshot_retention_days = 7`. `engine/store.py prune_snapshots` deletes every day directory whose
  name is earlier than `day(now - 7 d)`, on each recorded slow tick (`engine/runner.py`).
- So `data/snaps/2026-12-16/` (holds the T-24h frame: target 13:30Z, window 12:30-13:30Z) is deleted from the first tick on or
  after **2026-12-24 00:00Z**. `data/snaps/2026-12-17/` (T-1h, window 11:30-12:30Z) goes from **2026-12-25 00:00Z**.
- **Command 1 must run by 2026-12-23 23:59Z.** Command 2 must run by 2026-12-23 23:59Z for the T-24h part (by 2026-12-24 23:59Z
  for T-1h alone). `scripts/sync_data.sh` fetches the data branch at depth 1, so pruned frames are not recoverable that way.
- Days present now: 2026-12-09 (44 frames), 2026-12-10 (48), 2026-12-11 (33, last 16:41:10Z), 2026-12-13 (19, from 06:00:52Z).
  **2026-12-12 is absent**: no frame between 12-11 16:41Z and 12-13 06:00Z (engine outage). An outage over 12:30-13:30Z on
  Dec 16 or 11:30-12:30Z on Dec 17 makes that record unrecoverable: the script refuses (gap > 60 min) and says so.

## What the archive does and does not hold (checked)

- KXJOBLESSCLAIMS is in `universe.series_by_pod.P5`, so the fetcher keeps every quoted strike. But the engine **writes** a
  market to a frame only if `vol24 > 0` or a bot holds or watches it (`engine/runner.py`, "history: traded or ours"). Quiet
  strikes drop out. In the latest frame (12-13 15:01:46Z) **170k and 175k are missing**: both have vol24 = 0 live. 26DEC10's
  T-24h frame lacked 170, 180, 185 and 215.
- Effect: p10 is undefined in the 12-13 frame (the lowest strike present, 180k, has mid 0.85 < 0.90). The probit fit uses 7
  strikes instead of 9 (frame mu 190.0 / sd 9.9 vs live 189.3 / 10.6). The median is unaffected (190.3k in both). The script
  lists missing strikes and never invents them; Brier is scored only on strikes two-sided in the T-1h source.
- Fees: `engine.fees.fee` on a 100-lot with the frame's `fee` field `['k', 1.0, 0]`. Taker is ceil(0.07·C·P·(1-P)) to the cent.
  Maker is 0: KXJOBLESSCLAIMS is not in `config/fund.json fees.maker_series`.

## Mechanics test (26DEC10, W+1, Dec 10 release): NOT EVIDENCE

- Prior per §6's generic rule: last print 181 (W0, "unrevised level of 181,000" in the Dec 10 release) + history mean
  ΔW+1 +13.0, sd 20.9·sqrt(1+1/9) = 22.0. So Fair A = N(194.0, 22.0). This is not a W+2 week and the W+1 prior is wide, so
  nothing below says anything about the hypothesis.
- Print: **193k**. Source: the DOL Dec 10 release text quoted in claims file §2. Kalshi public `get_market` (fetched_at
  2026-12-13T15:12:06Z) shows -26DEC10-190000 result **yes** and -195000 result **no**. That brackets the print in
  [190, 194]; the API carries no expiration value.
- T-24h frame 12-09 13:21:02Z (gap 9.0 min; 7 strikes): median 195.5k, probit 194.9 / 9.6. T-1h frame 12-10 12:15:23Z (gap
  14.6 min; all 11 strikes): median 194.9k, p10/p90 179.7/204.3k, probit 194.3 / 11.4. These are identical to claims file §5.
- PIT: T-1h ladder 0.417, probit 0.455, Fair A 0.482. Print below the T-1h median: yes. Summed Brier over 11 strikes:
  ladder **0.510**, Fair A 1.012, A% 0.906. The wide W+1 fair loses to the market, as expected.

## Live preview (26DEC17): NOT the T-24h record

- Latest frame 12-13 15:01:46Z: median **190.3k**, probit mu **190.0k**, sd **9.9k** (7 strikes; 170/175 missing). Fair A is
  N(177.3, 7.3): the ladder sits 13.0k above it. It is unchanged from the 12.9k gap on 12-11 (median 190.2k).
- Cross-check against the live `get_event_odds` (fetched_at **2026-12-13T15:12:06.612Z**, 10.3 min after the frame). Every
  price and every volume/OI figure matches on 180-220. One size differs: **190k YES ask size: frame 5.00, live 10.00** (prices
  0.51/0.56 in both). 170k (live 0.90/0.98) and 175k (live 0.89/0.98) are not in the frame (vol24 = 0).

---

# Script output

## Claims shadow log: KXJOBLESSCLAIMS-26DEC10 -- MECHANICS TEST

> **MECHANICS TEST, NOT EVIDENCE.** A past release, run only to exercise the code path. It is not a W+2 week; its kill verdicts are meaningless and it is never written to the tally.

Run 2026-12-13 15:16:38Z (paper only, read-only on data/). Command: `python3 pods/P5/research/claims_shadow_log.py --event KXJOBLESSCLAIMS-26DEC10 --week 1 --last-print 181 --t24 2026-12-09T13:30:00Z --t1 2026-12-10T12:30:00Z --print 193 --mode mechanics --out /tmp/claude-0/-home-claude-kalshi-capital/a8bd1e22-493e-5ea0-b6b6-06df9b412bd8/scratchpad/mech.md`

- Archive: 144 frames in 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-13; 71 carry the event (2026-12-09 01:36:00Z .. 2026-12-10 13:16:32Z).
- Strikes known for the event (frames + rules.json + live reads): 170, 175, 180, 185, 190, 195, 200, 205, 210, 215, 220.
- Fair A: last print 181 + history mean ΔW+1 +13.00 = 194.00; sd 20.92 x sqrt(1+1/9) = 22.05 (claims_holiday history, n=9).
- Fair A%: last print 181 x (1 +0.0641) = 192.60; sd 19.83 (A% is defined in §4 for W+2 only; this is the same formula at W+1).

### Records

#### T-24h (target 2026-12-09 13:30:00Z)

- Frame selection: frame 2026-12-09 13:21:02Z (data/snaps/2026-12-09/1321.json.gz), gap 9.0 min before target
- Strikes in frame: 175, 190, 195, 200, 205, 210, 220; **missing from frame: 170, 180, 185, 215** (not recorded by the engine: vol24 = 0 and not held/watched; never invented)
- Ladder (§1, 7 two-sided strikes): median **195.5k**, p10 178.4k, p90 207.4k (implied sd 11.3k), probit mu **194.9k** sd **9.6k** on 5 strikes
- Fair A N(194.00, 22.05): ladder median minus Fair A mu = 1.5k; A% N(192.60, 19.83)

| K | YES bid | YES ask | bid size | ask size | vol (life) | vol24 | OI | mid | Fair A | A% | fairA-mid | YES taker | NO taker | maker YES@bid | maker NO@1-ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 170 | missing | | | | | | | | 0.867 | 0.878 | | | | | |
| 175 | 0.95 | 0.99 | 50.00 | 53.00 | 175 | 20 | 106 | 0.970 | 0.812 | 0.819 | -15.8c | -17.9c | +13.5c | -13.8c | +17.8c |
| 180 | missing | | | | | | | | 0.745 | 0.746 | | | | | |
| 185 | missing | | | | | | | | 0.667 | 0.659 | | | | | |
| 190 | 0.69 | 0.71 | 101.00 | 5.06 | 1,587 | 158 | 1,482 | 0.700 | 0.581 | 0.562 | -11.9c | -14.4c | +9.4c | -10.9c | +12.9c |
| 195 | 0.52 | 0.57 | 12.67 | 110.00 | 3,476 | 574 | 2,821 | 0.545 | 0.491 | 0.462 | -5.4c | -9.6c | +1.2c | -2.9c | +7.9c |
| 200 | 0.27 | 0.35 | 53.00 | 50.00 | 1,467 | 192 | 1,170 | 0.310 | 0.402 | 0.364 | +9.2c | +3.6c | -14.5c | +13.2c | -5.2c |
| 205 | 0.11 | 0.17 | 50.00 | 3.00 | 900 | 118 | 799 | 0.140 | 0.317 | 0.274 | +17.7c | +13.7c | -21.4c | +20.7c | -14.7c |
| 210 | 0.05 | 0.09 | 3.96 | 50.00 | 573 | 25 | 568 | 0.070 | 0.241 | 0.197 | +17.1c | +14.5c | -19.4c | +19.1c | -15.1c |
| 215 | missing | | | | | | | | 0.176 | 0.135 | | | | | |
| 220 | 0.01 | 0.03 | 50.00 | 43.00 | 424 | 24 | 410 | 0.020 | 0.124 | 0.087 | +10.4c | +9.2c | -11.4c | +11.4c | -9.4c |

Fee field in frame: ['k', 1.0, 0]; fees per contract on a 100-lot via engine.fees.fee (taker ceil(0.07*M*C*P*(1-P)) to the cent; maker 0 unless the field's maker flag is 1).

#### T-1h (target 2026-12-10 12:30:00Z)

- Frame selection: frame 2026-12-10 12:15:23Z (data/snaps/2026-12-10/1215.json.gz), gap 14.6 min before target
- Strikes in frame: 170, 175, 180, 185, 190, 195, 200, 205, 210, 215, 220; none missing
- Ladder (§1, 11 two-sided strikes): median **194.9k**, p10 179.7k, p90 204.3k (implied sd 9.6k), probit mu **194.3k** sd **11.4k** on 10 strikes
- Fair A N(194.00, 22.05): ladder median minus Fair A mu = 0.9k; A% N(192.60, 19.83)

| K | YES bid | YES ask | bid size | ask size | vol (life) | vol24 | OI | mid | Fair A | A% | fairA-mid | YES taker | NO taker | maker YES@bid | maker NO@1-ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 170 | 0.98 | 0.99 | 103.00 | 49.00 | 127 | 52 | 127 | 0.985 | 0.867 | 0.878 | -11.8c | -12.4c | +11.2c | -11.3c | +12.3c |
| 175 | 0.95 | 0.97 | 50.00 | 10.00 | 230 | 55 | 161 | 0.960 | 0.812 | 0.819 | -14.8c | -16.0c | +13.5c | -13.8c | +15.8c |
| 180 | 0.87 | 0.94 | 75.00 | 10.00 | 39 | 36 | 39 | 0.905 | 0.745 | 0.746 | -16.0c | -19.9c | +11.7c | -12.5c | +19.5c |
| 185 | 0.76 | 0.83 | 76.00 | 10.00 | 1,126 | 912 | 1,039 | 0.795 | 0.667 | 0.659 | -12.8c | -17.3c | +8.0c | -9.3c | +16.3c |
| 190 | 0.73 | 0.75 | 140.00 | 7.00 | 1,705 | 118 | 1,509 | 0.740 | 0.581 | 0.562 | -15.9c | -18.2c | +13.5c | -14.9c | +16.9c |
| 195 | 0.49 | 0.54 | 213.00 | 10.00 | 3,737 | 261 | 2,941 | 0.515 | 0.491 | 0.462 | -2.4c | -6.6c | -1.8c | +0.1c | +4.9c |
| 200 | 0.30 | 0.36 | 200.00 | 10.00 | 2,127 | 659 | 1,324 | 0.330 | 0.402 | 0.364 | +7.2c | +2.5c | -11.6c | +10.2c | -4.2c |
| 205 | 0.08 | 0.10 | 25.00 | 3.10 | 1,081 | 181 | 891 | 0.090 | 0.317 | 0.274 | +22.7c | +21.1c | -24.2c | +23.7c | -21.7c |
| 210 | 0.04 | 0.10 | 50.00 | 10.00 | 631 | 59 | 597 | 0.070 | 0.241 | 0.197 | +17.1c | +13.5c | -20.4c | +20.1c | -14.1c |
| 215 | 0.01 | 0.05 | 49.00 | 75.00 | 51 | 51 | 51 | 0.030 | 0.176 | 0.135 | +14.6c | +12.3c | -16.7c | +16.6c | -12.6c |
| 220 | 0.03 | 0.04 | 250.00 | 725.00 | 562 | 138 | 490 | 0.035 | 0.124 | 0.087 | +8.9c | +8.1c | -9.6c | +9.4c | -8.4c |

Fee field in frame: ['k', 1.0, 0]; fees per contract on a 100-lot via engine.fees.fee (taker ceil(0.07*M*C*P*(1-P)) to the cent; maker 0 unless the field's maker flag is 1).

### After the print: SA advance 193k

- PIT under Fair A N(194.00, 22.05): **0.482**; under A% N(192.60, 19.83): 0.508
- PIT under the T-1h ladder (linear S, interp 189.5-194.5): **0.417**; under the T-1h probit fit N(194.3, 11.4): 0.455
- Print below the T-1h ladder median (194.9k)? **YES**

| K | outcome (print >= K) | ladder mid | Fair A | A% | Brier ladder | Brier Fair A | Brier A% |
|---|---|---|---|---|---|---|---|
| 170 | 1 | 0.985 | 0.867 | 0.878 | 0.0002 | 0.0178 | 0.0149 |
| 175 | 1 | 0.960 | 0.812 | 0.819 | 0.0016 | 0.0354 | 0.0326 |
| 180 | 1 | 0.905 | 0.745 | 0.746 | 0.0090 | 0.0652 | 0.0647 |
| 185 | 1 | 0.795 | 0.667 | 0.659 | 0.0420 | 0.1111 | 0.1166 |
| 190 | 1 | 0.740 | 0.581 | 0.562 | 0.0676 | 0.1757 | 0.1918 |
| 195 | 0 | 0.515 | 0.491 | 0.462 | 0.2652 | 0.2410 | 0.2132 |
| 200 | 0 | 0.330 | 0.402 | 0.364 | 0.1089 | 0.1612 | 0.1324 |
| 205 | 0 | 0.090 | 0.317 | 0.274 | 0.0081 | 0.1005 | 0.0752 |
| 210 | 0 | 0.070 | 0.241 | 0.197 | 0.0049 | 0.0581 | 0.0388 |
| 215 | 0 | 0.030 | 0.176 | 0.135 | 0.0009 | 0.0311 | 0.0181 |
| 220 | 0 | 0.035 | 0.124 | 0.087 | 0.0012 | 0.0153 | 0.0076 |
| **sum (11 strikes)** | | | | | **0.5097** | **1.0123** | 0.9060 |

Brier is summed over the strikes two-sided in the T-1h frame only (a missing strike is scored for nobody).

### Kill conditions (§6)  -- MECHANICS TEST: verdicts meaningless, printed only to exercise the code

- W+2 directional: not applicable (this release is W+1). For the record: print 193k vs T-1h median 194.9k.
- Calendar-fair running Brier (no --tally: this release only):

| release | week | print | strikes | Brier ladder | Brier Fair A | Brier A% |
|---|---|---|---|---|---|---|
| KXJOBLESSCLAIMS-26DEC10 | 1 | 193 | 11 | 0.5097 | 1.0123 | 0.9060 |
| **total** | | | | **0.5097** | **1.0123** | |

- **Calendar fair: PENDING** (1/4 releases; so far Fair A 1.0123 vs ladder 0.5097, Fair A worse).


---

## Claims shadow log: KXJOBLESSCLAIMS-26DEC17 -- LIVE PREVIEW

> **LIVE PREVIEW, NOT THE T-24h OR T-1h RECORD.** Latest archived frame at run time; never written to the tally.

Run 2026-12-13 15:16:43Z (paper only, read-only on data/). Command: `python3 pods/P5/research/claims_shadow_log.py --event KXJOBLESSCLAIMS-26DEC17 --week 2 --fair 'N(177.3,7.3)' --last-print 193 --mode preview --crosscheck pods/P5/research/claims_live_26DEC17_20261213T151206Z.json --out /tmp/claude-0/-home-claude-kalshi-capital/a8bd1e22-493e-5ea0-b6b6-06df9b412bd8/scratchpad/prev.md`

- Archive: 144 frames in 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-13; 69 carry the event (2026-12-10 15:49:38Z .. 2026-12-13 15:01:46Z).
- Strikes known for the event (frames + rules.json + live reads): 170, 175, 180, 185, 190, 195, 200, 205, 210, 215, 220.
- Fair A: N(177.3, 7.3) as given (--fair).
- Fair A%: last print 193 x (1 -0.0656) = 180.34; sd 6.27.

### Live preview

#### Latest frame

- Frame selection: LATEST archived frame 2026-12-13 15:01:46Z (data/snaps/2026-12-13/1501.json.gz), 15.0 min before the run
- Strikes in frame: 180, 185, 190, 195, 200, 205, 210, 215, 220; **missing from frame: 170, 175** (not recorded by the engine: vol24 = 0 and not held/watched; never invented); one-sided (excluded from the ladder fit): 220
- Ladder (§1, 8 two-sided strikes): median **190.3k**, p10 -k, p90 202.2k (implied sd -k), probit mu **190.0k** sd **9.9k** on 7 strikes. NaN quantile = the target probability lies outside the strikes present.
- Fair A N(177.30, 7.30): ladder median minus Fair A mu = 13.0k; A% N(180.34, 6.27)

| K | YES bid | YES ask | bid size | ask size | vol (life) | vol24 | OI | mid | Fair A | A% | fairA-mid | YES taker | NO taker | maker YES@bid | maker NO@1-ask |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 170 | missing | | | | | | | | 0.857 | 0.958 | | | | | |
| 175 | missing | | | | | | | | 0.649 | 0.824 | | | | | |
| 180 | 0.83 | 0.87 | 3.00 | 1.00 | 235 | 0 | 206 | 0.850 | 0.382 | 0.553 | -46.8c | -49.6c | +43.9c | -44.8c | +48.8c |
| 185 | 0.70 | 0.75 | 68.00 | 1.74 | 569 | 67 | 326 | 0.725 | 0.162 | 0.253 | -56.3c | -60.1c | +52.3c | -53.8c | +58.8c |
| 190 | 0.51 | 0.56 | 97.00 | 5.00 | 321 | 65 | 288 | 0.535 | 0.047 | 0.072 | -48.8c | -53.0c | +44.5c | -46.3c | +51.3c |
| 195 | 0.29 | 0.35 | 140.00 | 356.90 | 52 | 5 | 52 | 0.320 | 0.009 | 0.012 | -31.1c | -35.7c | +26.6c | -28.1c | +34.1c |
| 200 | 0.15 | 0.18 | 4.00 | 268.00 | 111 | 1 | 107 | 0.165 | 0.001 | 0.001 | -16.4c | -18.9c | +14.0c | -14.9c | +17.9c |
| 205 | 0.03 | 0.06 | 3.00 | 0.27 | 218 | 1 | 218 | 0.045 | 0.000 | 0.000 | -4.5c | -6.4c | +2.8c | -3.0c | +6.0c |
| 210 | 0.01 | 0.06 | 100.00 | 229.28 | 3 | 1 | 3 | 0.035 | 0.000 | 0.000 | -3.5c | -6.4c | +0.9c | -1.0c | +6.0c |
| 215 | 0.01 | 0.04 | 100.00 | 3.74 | 2 | 1 | 2 | 0.025 | 0.000 | 0.000 | -2.5c | -4.3c | +0.9c | -1.0c | +4.0c |
| 220 | - | 0.04 | 0.00 | 157.35 | 2 | 1 | 2 | - | 0.000 | 0.000 | - | -4.3c | - | - | +4.0c |

Fee field in frame: ['k', 1.0, 0]; fees per contract on a 100-lot via engine.fees.fee (taker ceil(0.07*M*C*P*(1-P)) to the cent; maker 0 unless the field's maker flag is 1).

### Cross-check: archived frame 2026-12-13 15:01:46Z vs live get_event_odds (fetched_at 2026-12-13T15:12:06.612125069Z)

Live data: `pods/P5/research/claims_live_26DEC17_20261213T151206Z.json` (transcribed from the public connector). Fields compared: yb, ya, ybs, yas, vol, vol24, oi.

| K | frame yb/ya | live yb/ya | frame sizes | live sizes | frame vol/vol24/OI | live vol/vol24/OI | match |
|---|---|---|---|---|---|---|---|
| 170 | missing | 0.90/0.98 | | | | | **NO** (not in frame) |
| 175 | missing | 0.89/0.98 | | | | | **NO** (not in frame) |
| 180 | 0.83/0.87 | 0.83/0.87 | 3.00/1.00 | 3.00/1.00 | 235.47/0.10/205.60 | 235.47/0.10/205.60 | yes |
| 185 | 0.70/0.75 | 0.70/0.75 | 68.00/1.74 | 68.00/1.74 | 569.31/66.63/326.13 | 569.31/66.63/326.13 | yes |
| 190 | 0.51/0.56 | 0.51/0.56 | 97.00/5.00 | 97.00/10.00 | 320.93/64.78/287.90 | 320.93/64.78/287.90 | **NO**: yas |
| 195 | 0.29/0.35 | 0.29/0.35 | 140.00/356.90 | 140.00/356.90 | 52.45/5.00/52.45 | 52.45/5.00/52.45 | yes |
| 200 | 0.15/0.18 | 0.15/0.18 | 4.00/268.00 | 4.00/268.00 | 111.15/1.00/107.15 | 111.15/1.00/107.15 | yes |
| 205 | 0.03/0.06 | 0.03/0.06 | 3.00/0.27 | 3.00/0.27 | 218.10/1.00/218.10 | 218.10/1.00/218.10 | yes |
| 210 | 0.01/0.06 | 0.01/0.06 | 100.00/229.28 | 100.00/229.28 | 2.72/0.72/2.72 | 2.72/0.72/2.72 | yes |
| 215 | 0.01/0.04 | 0.01/0.04 | 100.00/3.74 | 100.00/3.74 | 2.26/1.26/2.26 | 2.26/1.26/2.26 | yes |
| 220 | -/0.04 | -/0.04 | 0.00/157.35 | 0.00/157.35 | 1.65/0.65/1.65 | 1.65/0.65/1.65 | yes |

3 strike(s) differ or are missing on one side. The frame is 10.3 min older than the live read, so small size changes are expected; a missing strike is the vol24 filter.

Live ladder (all 10 two-sided live strikes): median 190.3k, p10 176.6k, p90 202.2k, probit mu 189.3k sd 10.6k on 9.

