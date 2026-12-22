# P5-03 mutant M3 (running-extreme window) vs M1: replay on the recorded frames

Author: quant, desk P5, 2026-12-22. Paper only; read-only on `data/`; no edit to engine/fund/config/scripts/tests/data/other desks; no Kalshi account tool used (no Kalshi tool used at all).
Files: `strategies/p5_path/p5_reflect_extremum_m3.py` (the mutant), `research/backtests/p5-evolve-m3-replay-2026-12-22.py` (replay through `engine.runner.run_tick`),
`...-replay-2026-12-22.out.json.gz` (raw log), `...-analysis.py` and `...-analysis.out.md` (every table below, unabridged), `research/backtests/p5-m3-window-start-check.py` (unit-style check), `ops/requests/P5-hourly-hilo.md`, `research/ideas/BARRIER-505.md`.
Re-run: `PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-evolve-m3-replay-2026-12-22.py && PYTHONDONTWRITEBYTECODE=1 python3 research/backtests/p5-evolve-m3-replay-2026-12-22-analysis.py` and `python3 research/backtests/p5-m3-window-start-check.py` (exit 0 = all 36 checks pass).

## 0. Result in nine lines

1. One logical change vs M1: the running-extreme window. Window start parsed from `ctx.rules(m.id)` (12 monthly series, 95 markets in `data/meta/rules.json`, all give the UTC day 2026-12-09); per-day extremes memory seeded from `ctx.perp_hist(pk, "mid", "hourly", n=720, und=True)`; a monthly market whose rules text is empty or unparseable is not priced. The diff is in section 1.
2. Frames: 98 (12-19 23:36Z to 12-22 01:23Z). Replays use the real `run_tick`, bars and candles cut to the frame time, asserted per frame.
3. **Acceptance, 12-21 23:20Z frame, no position, empty memory (isolated replay): M3 buys 0 on Brent HIGHM T90, gold HIGHM T3850 and gold LOWM T3600; total M3 orders in that frame 0** (M1 on the same frame, default parameters: 1 order, Brent HIGHM T90 YES 53 @ 0.74; the desk trader's replay at size_usd 20 reported 26 @ 0.74: same market, side and price). All three rungs are `ambiguous` (stood aside) in M3. Sequential replay (positions and memory carried): 0 orders in that frame as well.
4. What the window actually changes on those three rungs: only Brent T90. M1 already gives no buy on gold T3850 (YES edge -0.168) or gold T3600 (YES edge -0.057), so for those two the zero is the price, not the stand-aside. Gold LOWM T3600 is ambiguous by 0.2 points: window extreme 3614.2 against the buffer line 3614.4.
5. Per-frame counts (monthly rungs, isolated, summed over 98 frames, 1,023 rung-frames): hit 29, ambiguous 136, clear 475, perp closed or no vol (not evaluated) 383, unparseable 0. M1 on the same rungs: hit 0, ambiguous 0, clear 640, not evaluated 383. Per-frame table in section 4.
6. **M3 is not order-free over all 98 frames: 10 orders in the isolated replay (1 in the sequential replay), all one market, NATGAS HIGHM T3.7 YES, in `hit` mode, 12-20 22:59Z to 12-21 03:53Z, best net edge 0.843 at ask 0.12-0.14** (model fair 0.985 because the HH perp's hourly closes reached 3.798; the market's YES bid was 0.03-0.05). The sequential run filled 50 of 269 at 0.14, marked 0.03 at the end (about -$5.50 at the bid plus $0.43 fee). That is the "naive B1 fix" hazard the M1 note (section 5) predicted: a perp-vs-Pyth gap read as a certain hit. No edge is measured; this is an unmeasured settlement-basis bet.
7. Best net edge over all 98 frames, model-mode rungs only (the rungs priced by the reflection model, not `hit`): M3 -0.023 (12-21 02:20Z, Brent HIGHM T92 YES); M1 +0.119 (12-21 21:47Z, Brent HIGHM T90 YES, the rung M3 stands aside from).
8. Stock gate: SHIP (second invocation; see section 8). Stock backtester: 0 fills in sim, snaps, candles for default and both variants: it cannot exercise this bot (snaps mode writes no candle cache, so the hourly vol is None; candles mode has no event markets). The replay in this note is the only evidence. No P&L, no hit-rate, no edge is claimed: nothing has settled.
9. A one-parameter variant (`hit_buf` 0.03) gives 0 orders in all 98 frames but turns 419 of the 640 evaluated monthly rung-frames into stand-asides, up from 136 (section 6), so it is not an answer, only a measurement of how much the NATGAS hit depends on the buffer.

## 1. The diff (M1 -> M3) and why it is one change

`diff -u strategies/p5_path/p5_reflect_extremum_m1.py strategies/p5_path/p5_reflect_extremum_m3.py` (60 changed lines of 256; the rest is byte-identical):

```diff
--- strategies/p5_path/p5_reflect_extremum_m1.py	2026-12-21 17:27:39.341648671 -0500
+++ strategies/p5_path/p5_reflect_extremum_m3.py	2026-12-21 20:30:41.454245132 -0500
@@ -1,4 +1,4 @@
-"""M1 of P5-01: identical to p5_reflect_extremum except the vol estimator (14-day hourly closes, min 100).
+"""M3 of P5-03: identical to M1 except the running-extreme window (start parsed from the rules text, memory seeded from hourly closes).
 
 Running max / min markets priced by the reflection principle on the matching perp's level and vol.
 
@@ -9,12 +9,13 @@
 Entries are only clear gaps after fees; far-barrier YES longshots are the usual overpriced side.
 """
 import math
+import re
 
 from engine.sdk import Strategy, realized_vol, norm_cdf, YEAR_S
 
 
-class ReflectExtremumM1(Strategy):
-    NAME = "Reflection running max/min, hourly vol"
+class ReflectExtremumM3(Strategy):
+    NAME = "Reflection max/min, rules window"
     POD = "P5"
     CADENCE = "slow"
     THESIS = ("Path markets (monthly high/low, yearly max/min) are bought by retail as lottery tickets on far "
@@ -25,7 +26,7 @@
               "is negative.")
     PARAMS = {"vol_mult": 1.15, "vol_floor": 0.12, "vol_unc": 0.2, "min_edge": 0.05, "size_usd": 40.0,
               "yes_cap": 0.6, "max_spread": 0.15, "hit_buf": 0.004, "p_hit": 0.97, "take_gap": 0.01,
-              "stop_gap": 0.15, "max_open": 4, "n_bars": 336, "n_hourly": 336, "min_bars": 100}
+              "stop_gap": 0.15, "max_open": 4, "n_bars": 336, "n_hourly": 336, "min_bars": 100, "n_seed": 720}
     BANDS = {"min_edge": [0.03, 0.12], "size_usd": [0.0, 80.0], "vol_mult": [1.0, 1.4]}
 
     # EVOLVE-BLOCK-START
@@ -68,10 +69,43 @@
         d = doy - (153 * mp + 2) // 5 + 1
         return int(ts // 86400) - (d - 1)
 
-    def track(self, ctx, pk, bars):
-        """Per-day [hi, lo] of the perp's underlying (index) from bars and live ticks, kept in memory."""
+    MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10,
+              "nov": 11, "dec": 12}
+
+    @staticmethod
+    def day_number(y, mo, d):
+        """Days since 1970-01-01 of the civil date (proleptic Gregorian)."""
+        y -= 1 if mo <= 2 else 0
+        era = y // 400
+        yoe = y - era * 400
+        doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d - 1
+        return era * 146097 + yoe * 365 + yoe // 4 - yoe // 100 + doy - 719468
+
+    @classmethod
+    def window_start_day(cls, text):
+        """UTC day number holding the instant of 'after H:MM AM/PM ET on Mon D, YYYY' in a rules text, else None.
+        US Eastern: UTC-4 from the second Sunday of March to the first Sunday of November, else UTC-5."""
+        mt = re.search(r"after\s+(\d{1,2})(?::(\d{2}))?\s*([AaPp])\.?[Mm]\.?\s+ET\s+on\s+([A-Za-z]{3})[A-Za-z]*\.?\s+(\d{1,2}),?\s+(\d{4})",
+                       text or "")
+        if mt is None:
+            return None
+        hh, mi, ap, mon, dd, yy = int(mt.group(1)), int(mt.group(2) or 0), mt.group(3).lower(), mt.group(4).lower(), int(mt.group(5)), int(mt.group(6))
+        mo = cls.MONTHS.get(mon)
+        if mo is None or not (1 <= hh <= 12) or mi > 59 or not (1 <= dd <= 31):
+            return None
+        local = cls.day_number(yy, mo, dd)
+        mar1 = cls.day_number(yy, 3, 1)
+        nov1 = cls.day_number(yy, 11, 1)
+        dst_on = mar1 + (7 - (mar1 + 4) % 7) % 7 + 7
+        dst_off = nov1 + (7 - (nov1 + 4) % 7) % 7
+        off = 4 if dst_on <= local < dst_off else 5
+        h24 = hh % 12 + (12 if ap == "p" else 0)
+        return (local * 86400 + h24 * 3600 + mi * 60 + off * 3600) // 86400
+
+    def track(self, ctx, pk, bars, seed=()):
+        """Per-day [hi, lo] of the perp's underlying (index) from hourly closes, bars and live ticks, kept in memory."""
         days = ctx.memory.setdefault("days_" + pk, {})
-        for ts, v in bars:
+        for ts, v in list(seed) + list(bars):
             k = str(int(ts // 86400))
             e = days.get(k)
             if e is None:
@@ -113,8 +147,13 @@
             return None
         monthly = m.series.endswith("M")
         d_close = int((m.close - 1) // 86400)
-        ws = self.month_start_day(m.close - 1) if monthly else d_close - 400
-        wide = self.extreme(days, ws - 1, kind)
+        # M3 (the one change): the window opens at the time the market's own rules text gives ('after 5:20 PM ET on
+        # <day>'), not at the first day of the close month; an unparseable monthly market is not priced
+        ws = self.window_start_day(ctx.rules(m.id)) if monthly else d_close - 400
+        if ws is None or (monthly and not d_close - 45 <= ws <= d_close):
+            return None
+        # the first (partial) UTC day of the window is ambiguous: stand aside from it on, call a hit only after it
+        wide = self.extreme(days, ws, kind)
         strict = self.extreme(days, ws + 1, kind)
         vol = max(bars_vol * p.vol_mult, p.vol_floor)
         # already touched with a buffer for the Pyth / ICE vs perp-index basis: near-certain YES
@@ -152,7 +191,8 @@
             # start at the relaunch and read a quiet weekend as 3-6% against 26-47% realised over 14 days
             hourly = ctx.perp_hist(pk, "mid", "hourly", n=p.n_hourly, und=True)
             vol = realized_vol(hourly) if len(hourly) >= p.min_bars else None
-            days, px = self.track(ctx, pk, bars)
+            seed = ctx.perp_hist(pk, "mid", "hourly", n=p.n_seed, und=True)
+            days, px = self.track(ctx, pk, bars, seed)
             if vol:
                 cache[pk] = (days, px, vol)
         # plumbing diagnostic in worlds without path markets: reflection vs terminal on the daily ladder
```

Reading of the hunks (all of them are the "window" change):

| hunk | what | why it belongs to the window change |
|---|---|---|
| docstring line 1, class name, `NAME` | rename M1 -> M3 | bookkeeping |
| `import re` | stdlib regex | parses the rules text (`re` is on the compliance whitelist) |
| `PARAMS` `n_seed: 720` | the one new key | hourly history length used to seed the extremes memory (the vol line keeps `n_hourly` 336) |
| `MONTHS`, `day_number`, `window_start_day` | pure functions: 'after H:MM AM/PM ET on Mon D, YYYY' -> UTC day number (US Eastern DST rule included) | the window start |
| `track(..., seed=())` | `for ts, v in list(seed) + list(bars)` | seeds the per-day extremes from hourly closes plus the engine's bars; the rest of `track` is unchanged |
| `model()` window lines | `ws` from the rules text (monthly) or all stored days (yearly, unchanged `d_close - 400`); `None` when unparseable or when the parsed start is not within 45 days before the close; `wide = extreme(days, ws, ...)` instead of `ws - 1` | `month_start_day(close-1)` returned the first day of the month of the close time, i.e. 2027-01-01 (bug B1); the stand-aside uses days >= ws and the strict `hit` check uses days >= ws + 1 (unchanged line), as the brief specifies |
| `on_tick` | `seed = ctx.perp_hist(pk, "mid", "hourly", n=p.n_seed, und=True)` and pass it to `track` | the seed |

Unchanged: vol estimator and `vol_mult` 1.15 (M1's hourly vol line), `vol_floor`, `vol_unc`, `reflect`, entries, edges, sizing, exits, `month_start_day` (now unused, kept so the file stays a one-change mutant of M1), THESIS (with 'Wrong if'), BANDS. No dated ticker in the file (the policy scan passes).

## 2. Method and the no-look-ahead rule

* Real engine: `engine.runner.run_tick(now=frame ts, snapshot=frame)` in a throwaway sandbox (`scripts/backtest._sandbox`, pod P5, $10,000 request seated at the Rookie half = $5,000). Real `Context`, broker, fees, `fill_fraction` 0.5. `scripts/backtest.py --mode snaps` was not used for the replay: it builds no candle cache, so the hourly vol would be None.
* Before each frame the sandbox is rewritten: `perp_bars.json` rows with slot < the frame's 30-minute slot; `perp_candles.json` rows with `ts + 3600 <= frame ts` (closed candles only, asserted); `snap["resolved"]` only for settlements public at the frame time; `data/meta/rules.json` copied in (static text of each listed market). Inside each tick the harness asserts every bar ts, and every hourly point ts used for the seed, is <= the frame ts. No assertion fired in 98 frames x 8 runs.
* Two modes per variant. **seq**: one sandbox over all frames, positions and memory carried as live. **iso**: a fresh sandbox per frame, no position and empty strategy memory, history cut to that frame: the acceptance mode ("no position held", the memory effect removed).
* Classification per frame uses the strategy's own `model()` after `on_tick` has updated the memory: `hit` = model returned mode `hit`; `ambiguous` = `model()` None with a parsed window (the window extreme is within `hit_buf` of the barrier); `clear` = priced by the reflection model; `unparseable` = rules text empty or unparseable; `not evaluated` = the rung's perp is closed or has no vol, so `on_tick` prices nothing; `other none` = barrier/close missing.
* "Best net edge" = the largest, over not-held, two-sided rungs with spread <= 0.15, of YES edge (`lo` minus cost incl. fee, price window 0.03-0.97) and NO edge (1 - `hi` minus cost, NO price window 0.03-0.97, `yes_cap` 0.6, model mode only), i.e. the number the entry rule compares with `min_edge` (0.05; the seated bot runs 0.08). All MAP series (monthly and yearly) are included.
* Reconstruction carried over from the M1 replay: recorded frames drop `nbs/nas`, so a NO ask is given the size of the YES bid (in memory only). Without it NO buys cannot fill (ops/requests/P5-snaps-no-side-sizes.md). M3 made no NO order, so this does not affect any number here.
* Harness check: the same harness on M1, isolated, at 12-21 23:20Z gives the order the desk trader reported (Brent HIGHM T90 YES, 53 @ 0.74 at the default `size_usd` 40, about twice the 26 @ 0.74 the trader reported at `size_usd` 20: same market, side and price; I did not run M1 at size 20). Sequential M1 buys 1 order at 12-21 04:54Z.

## 3. Acceptance: the 12-21 23:20Z frame, isolated (no position, empty memory)

| rung | variant | class | wide extreme (window day >= start) | strict extreme (day >= start+1) | barrier | P(YES) lo-hi | yes bid/ask | YES edge | NO edge | orders on it |
|---|---|---|---|---|---|---|---|---|---|---|
| Brent HIGHM T90 | m1 | clear | - | - | 90 | 0.865-0.909 | 0.65/0.74 | 0.112 | -1.000 | 1 |
| Brent HIGHM T90 | m3 | ambiguous | 90.510 | 90.010 | 90 | - | 0.65/0.74 | - | - | 0 |
| gold HIGHM T3850 | m1 | clear | - | - | 3850 | 0.116-0.290 | 0.17/0.27 | -0.168 | -0.130 | 0 |
| gold HIGHM T3850 | m3 | ambiguous | 3851.500 | 3824.700 | 3850 | - | 0.17/0.27 | - | - | 0 |
| gold LOWM T3600 | m1 | clear | - | - | 3600 | 0.840-0.894 | 0.80/0.89 | -0.057 | -1.000 | 0 |
| gold LOWM T3600 | m3 | ambiguous | 3614.200 | 3614.200 | 3600 | - | 0.80/0.89 | - | - | 0 |

* m1 iso: orders in the acceptance frame = 1
* m1 seq: orders in the acceptance frame = 0
* m3 iso: orders in the acceptance frame = 0
* m3 seq: orders in the acceptance frame = 0
* m3_live iso: orders in the acceptance frame = 0
* m3_live seq: orders in the acceptance frame = 0
* m3_buf3 iso: orders in the acceptance frame = 0
* m3_buf3 seq: orders in the acceptance frame = 0

Reading: `wide` is the extreme of the per-day memory over days >= 12-09 (the first, partial UTC day included), `strict` over days >= 12-10. The first partial UTC day holds pre-window closes (gold's 12-09 21:00 candle closed 3851.5 at 22:00Z, before the 22:20Z open), which is why `wide` can sit beyond the barrier while `strict` does not. Brent: strict 90.01 is inside the buffer (90 x 1.004 = 90.36), wide 90.51 beyond the barrier: ambiguous. Gold HIGHM T3850: wide 3851.5 is above the stand-aside line 3834.6 (3850 x 0.996), so the rung stands aside; strict 3824.7 alone (0.66% below the barrier) would not: here the stand-aside is driven by the partial first day, whose 3851.5 close was printed before the window opened. Gold LOWM T3600: wide = strict = 3614.2 against the 3614.4 buffer line (3600 x 1.004): ambiguous by 0.2 points. Nothing in the memory is from the future: the seed is closes of candles with ts + 3600 <= the frame time, plus the engine's bars and the frame's own tick.

## 4. Funnel and the per-frame counts

| variant | mode | orders | frames with an order | frames with best net edge >= 0.05 | frames with best net edge >= 0.08 | max best net edge (frame, rung) | max best net edge, model-mode rungs only | errors |
|---|---|---|---|---|---|---|---|---|
| m1 | seq | 1 | 1 | 1 | 1 | 0.091 (12-21 04:54, BRENT HIGHM T90 Y) | 0.091 (12-21 04:54, BRENT HIGHM T90 Y) | 0 |
| m1 | iso | 23 | 23 | 23 | 18 | 0.119 (12-21 21:47, BRENT HIGHM T90 Y) | 0.119 (12-21 21:47, BRENT HIGHM T90 Y) | 0 |
| m3 | seq | 1 | 1 | 1 | 1 | 0.822 (12-20 22:59, NATGAS HIGHM T3.7 Y) | -0.023 (12-21 02:20, BRENT HIGHM T92 Y) | 0 |
| m3 | iso | 10 | 10 | 10 | 10 | 0.843 (12-21 00:32, NATGAS HIGHM T3.7 Y) | -0.023 (12-21 02:20, BRENT HIGHM T92 Y) | 0 |
| m3_buf3 | seq | 0 | 0 | 0 | 0 | -0.032 (12-21 00:32, WTI MIN T57 Y) | -0.032 (12-21 00:32, WTI MIN T57 Y) | 0 |
| m3_buf3 | iso | 0 | 0 | 0 | 0 | -0.032 (12-21 00:32, WTI MIN T57 Y) | -0.032 (12-21 00:32, WTI MIN T57 Y) | 0 |

Seq vs iso: the sequential M3 holds NATGAS HIGHM T3.7 after the first order and so does not re-buy; the isolated run re-buys it at every frame in which it is quoted (10 frames, 12-20 22:59Z to 12-21 03:53Z), because there is no position. `m3_live` is `--params '{"min_edge": 0.08, "size_usd": 20}'` (the seated P5-03 settings); `m3_buf3` is `--params '{"hit_buf": 0.03}'`.

Per frame (isolated; 98 frames; 'monthly rungs' = every monthly-series market in the frame; the last row sums):

| # | frame (UTC) | monthly rungs | hit | ambiguous | clear | unparseable | not evaluated | other none | M3 iso orders | M3 seq orders | M1 iso orders | M3 best net edge (rung, side) | M3 best, model-mode only | M1 best net edge (rung, side) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | 12-19 23:36 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.076 (GOLD LOWM T3600 Y) | -0.076 (GOLD LOWM T3600 Y) | -0.076 (GOLD LOWM T3600 Y) |
| 1 | 12-20 00:06 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 2 | 12-20 00:37 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 3 | 12-20 01:07 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.079 (GOLD LOWM T3600 Y) | -0.079 (GOLD LOWM T3600 Y) | -0.079 (GOLD LOWM T3600 Y) |
| 4 | 12-20 01:38 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 5 | 12-20 02:08 | 9 | 0 | 1 | 1 | 0 | 7 | 0 | 0 | 0 | 0 | -0.079 (GOLD LOWM T3600 Y) | -0.079 (GOLD LOWM T3600 Y) | -0.079 (GOLD LOWM T3600 Y) |
| 6 | 12-20 02:39 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 7 | 12-20 03:09 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 8 | 12-20 03:39 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.072 (GOLD LOWM T3600 Y) | -0.072 (GOLD LOWM T3600 Y) | -0.072 (GOLD LOWM T3600 Y) |
| 9 | 12-20 04:09 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) |
| 10 | 12-20 04:40 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.069 (GOLD LOWM T3600 Y) | -0.069 (GOLD LOWM T3600 Y) | -0.069 (GOLD LOWM T3600 Y) |
| 11 | 12-20 05:10 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.070 (GOLD LOWM T3600 Y) | -0.070 (GOLD LOWM T3600 Y) | -0.070 (GOLD LOWM T3600 Y) |
| 12 | 12-20 05:41 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) |
| 13 | 12-20 06:11 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) |
| 14 | 12-20 06:43 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.072 (GOLD LOWM T3600 Y) | -0.072 (GOLD LOWM T3600 Y) | -0.072 (GOLD LOWM T3600 Y) |
| 15 | 12-20 07:13 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) | -0.073 (GOLD LOWM T3600 Y) |
| 16 | 12-20 07:45 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 17 | 12-20 08:15 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 18 | 12-20 08:46 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 19 | 12-20 09:16 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 20 | 12-20 09:47 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 21 | 12-20 10:17 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 22 | 12-20 10:48 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 23 | 12-20 11:18 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 24 | 12-20 11:48 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) | -0.077 (GOLD LOWM T3600 Y) |
| 25 | 12-20 12:19 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 26 | 12-20 12:49 | 11 | 0 | 1 | 2 | 0 | 8 | 0 | 0 | 0 | 0 | -0.076 (GOLD LOWM T3600 Y) | -0.076 (GOLD LOWM T3600 Y) | -0.076 (GOLD LOWM T3600 Y) |
| 27 | 12-20 13:19 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) | -0.078 (GOLD LOWM T3600 Y) |
| 28 | 12-20 13:49 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 29 | 12-20 14:20 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 30 | 12-20 14:50 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 31 | 12-20 15:21 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.083 (GOLD LOWM T3600 Y) | -0.083 (GOLD LOWM T3600 Y) | -0.083 (GOLD LOWM T3600 Y) |
| 32 | 12-20 15:52 | 12 | 0 | 1 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) | -0.081 (GOLD LOWM T3600 Y) |
| 33 | 12-20 16:23 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) |
| 34 | 12-20 16:53 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) |
| 35 | 12-20 17:23 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) | -0.084 (GOLD LOWM T3600 Y) |
| 36 | 12-20 17:55 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) |
| 37 | 12-20 18:25 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) |
| 38 | 12-20 18:56 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.089 (GOLD LOWM T3600 Y) | -0.089 (GOLD LOWM T3600 Y) | -0.089 (GOLD LOWM T3600 Y) |
| 39 | 12-20 19:26 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.093 (GOLD LOWM T3600 Y) | -0.093 (GOLD LOWM T3600 Y) | -0.093 (GOLD LOWM T3600 Y) |
| 40 | 12-20 19:56 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.094 (GOLD LOWM T3600 Y) | -0.094 (GOLD LOWM T3600 Y) | -0.094 (GOLD LOWM T3600 Y) |
| 41 | 12-20 20:26 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.089 (GOLD LOWM T3600 Y) | -0.089 (GOLD LOWM T3600 Y) | -0.089 (GOLD LOWM T3600 Y) |
| 42 | 12-20 20:57 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.092 (GOLD LOWM T3600 Y) | -0.092 (GOLD LOWM T3600 Y) | -0.092 (GOLD LOWM T3600 Y) |
| 43 | 12-20 21:28 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) | -0.086 (GOLD LOWM T3600 Y) |
| 44 | 12-20 21:58 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.091 (GOLD LOWM T3600 Y) | -0.091 (GOLD LOWM T3600 Y) | -0.091 (GOLD LOWM T3600 Y) |
| 45 | 12-20 22:29 | 10 | 0 | 1 | 2 | 0 | 7 | 0 | 0 | 0 | 0 | -0.093 (GOLD LOWM T3600 Y) | -0.093 (GOLD LOWM T3600 Y) | -0.093 (GOLD LOWM T3600 Y) |
| 46 | 12-20 22:59 | 10 | 1 | 2 | 7 | 0 | 0 | 0 | 1 | 1 | 0 | 0.822 (NATGAS HIGHM T3.7 Y) | -0.049 (BRENT HIGHM T92 Y) | -0.049 (BRENT HIGHM T92 Y) |
| 47 | 12-20 23:30 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.040 (SILVER LOWM T41 Y) | -0.040 (SILVER LOWM T41 Y) |
| 48 | 12-21 00:01 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.037 (BRENT HIGHM T94 Y) | -0.037 (BRENT HIGHM T94 Y) |
| 49 | 12-21 00:32 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.843 (NATGAS HIGHM T3.7 Y) | -0.032 (WTI MIN T57 Y) | -0.032 (WTI MIN T57 Y) |
| 50 | 12-21 01:03 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.032 (WTI MIN T57 Y) | -0.032 (WTI MIN T57 Y) |
| 51 | 12-21 01:50 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.023 (BRENT HIGHM T92 Y) | -0.023 (BRENT HIGHM T92 Y) |
| 52 | 12-21 02:20 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.023 (BRENT HIGHM T92 Y) | -0.023 (BRENT HIGHM T92 Y) |
| 53 | 12-21 02:51 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.040 (BRENT HIGHM T92 Y) | -0.040 (BRENT HIGHM T92 Y) |
| 54 | 12-21 03:22 | 8 | 1 | 2 | 5 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.074 (WTI HIGHM T98 Y) | -0.056 (NATGAS HIGHM T3.7 Y) |
| 55 | 12-21 03:53 | 7 | 1 | 1 | 5 | 0 | 0 | 0 | 1 | 0 | 0 | 0.832 (NATGAS HIGHM T3.7 Y) | -0.064 (WTI HIGHM T88 Y) | -0.059 (NATGAS HIGHM T3.7 Y) |
| 56 | 12-21 04:24 | 4 | 0 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | -0.055 (BRENT HIGHM T92 Y) | -0.055 (BRENT HIGHM T92 Y) | -0.055 (BRENT HIGHM T92 Y) |
| 57 | 12-21 04:54 | 5 | 0 | 1 | 4 | 0 | 0 | 0 | 0 | 0 | 1 | -0.043 (BRENT HIGHM T92 Y) | -0.043 (BRENT HIGHM T92 Y) | 0.091 (BRENT HIGHM T90 Y) |
| 58 | 12-21 05:24 | 7 | 0 | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 1 | -0.045 (BRENT HIGHM T92 Y) | -0.045 (BRENT HIGHM T92 Y) | 0.098 (BRENT HIGHM T90 Y) |
| 59 | 12-21 05:55 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 1 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.053 (BRENT HIGHM T90 Y) |
| 60 | 12-21 06:25 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.017 (BRENT HIGHM T90 Y) |
| 61 | 12-21 06:57 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | -0.006 (BRENT HIGHM T90 Y) |
| 62 | 12-21 07:26 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.141 (GOLD HIGHM T3900 N) | -0.141 (GOLD HIGHM T3900 N) | -0.011 (BRENT HIGHM T90 Y) |
| 63 | 12-21 07:57 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.138 (GOLD HIGHM T3900 N) | -0.138 (GOLD HIGHM T3900 N) | -0.020 (BRENT HIGHM T90 Y) |
| 64 | 12-21 08:28 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.136 (GOLD HIGHM T3900 N) | -0.136 (GOLD HIGHM T3900 N) | -0.046 (BRENT HIGHM T90 Y) |
| 65 | 12-21 08:59 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.143 (GOLD HIGHM T3900 N) | -0.143 (GOLD HIGHM T3900 N) | -0.066 (BRENT HIGHM T90 Y) |
| 66 | 12-21 09:30 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.139 (GOLD HIGHM T3900 N) | -0.139 (GOLD HIGHM T3900 N) | -0.019 (BRENT HIGHM T90 Y) |
| 67 | 12-21 10:00 | 6 | 0 | 1 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | -0.131 (GOLD HIGHM T3900 N) | -0.131 (GOLD HIGHM T3900 N) | -0.028 (BRENT HIGHM T90 Y) |
| 68 | 12-21 10:31 | 7 | 0 | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | -0.121 (GOLD HIGHM T3900 N) | -0.121 (GOLD HIGHM T3900 N) | -0.007 (BRENT HIGHM T90 Y) |
| 69 | 12-21 11:02 | 7 | 0 | 1 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | -0.053 (WTI HIGHM T98 Y) | -0.053 (WTI HIGHM T98 Y) | 0.045 (BRENT HIGHM T90 Y) |
| 70 | 12-21 11:32 | 8 | 0 | 1 | 7 | 0 | 0 | 0 | 0 | 0 | 1 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.052 (BRENT HIGHM T90 Y) |
| 71 | 12-21 12:03 | 8 | 0 | 1 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.039 (BRENT HIGHM T90 Y) |
| 72 | 12-21 12:34 | 8 | 0 | 1 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.049 (BRENT HIGHM T90 Y) |
| 73 | 12-21 13:05 | 8 | 0 | 1 | 7 | 0 | 0 | 0 | 0 | 0 | 1 | -0.064 (WTI HIGHM T98 Y) | -0.064 (WTI HIGHM T98 Y) | 0.084 (BRENT HIGHM T90 Y) |
| 74 | 12-21 13:35 | 9 | 0 | 1 | 8 | 0 | 0 | 0 | 0 | 0 | 1 | -0.056 (WTI HIGHM T88 Y) | -0.056 (WTI HIGHM T88 Y) | 0.092 (BRENT HIGHM T90 Y) |
| 75 | 12-21 14:05 | 9 | 0 | 1 | 8 | 0 | 0 | 0 | 0 | 0 | 1 | -0.032 (GOLD LOWM T3600 Y) | -0.032 (GOLD LOWM T3600 Y) | 0.099 (BRENT HIGHM T90 Y) |
| 76 | 12-21 14:36 | 9 | 0 | 1 | 8 | 0 | 0 | 0 | 0 | 0 | 1 | -0.045 (GOLD LOWM T3600 Y) | -0.045 (GOLD LOWM T3600 Y) | 0.107 (BRENT HIGHM T90 Y) |
| 77 | 12-21 15:07 | 10 | 0 | 2 | 8 | 0 | 0 | 0 | 0 | 0 | 1 | -0.036 (GOLD LOWM T3600 Y) | -0.036 (GOLD LOWM T3600 Y) | 0.114 (BRENT HIGHM T90 Y) |
| 78 | 12-21 15:37 | 11 | 0 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | -0.033 (GOLD LOWM T3600 Y) | -0.033 (GOLD LOWM T3600 Y) | 0.094 (BRENT HIGHM T90 Y) |
| 79 | 12-21 16:08 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | -0.055 (BRENT LOWM T80 N) | -0.055 (BRENT LOWM T80 N) | 0.052 (BRENT HIGHM T90 Y) |
| 80 | 12-21 16:39 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | -0.050 (BRENT LOWM T80 N) | -0.050 (BRENT LOWM T80 N) | 0.020 (BRENT HIGHM T90 Y) |
| 81 | 12-21 17:10 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | -0.036 (GOLD LOWM T3600 Y) | -0.036 (GOLD LOWM T3600 Y) | 0.005 (BRENT HIGHM T90 Y) |
| 82 | 12-21 17:40 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | -0.054 (GOLD LOWM T3600 Y) | -0.054 (GOLD LOWM T3600 Y) | 0.031 (BRENT HIGHM T90 Y) |
| 83 | 12-21 18:11 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | -0.026 (GOLD LOWM T3600 Y) | -0.026 (GOLD LOWM T3600 Y) | 0.047 (BRENT HIGHM T90 Y) |
| 84 | 12-21 18:42 | 12 | 1 | 2 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | -0.047 (BRENT LOWM T80 N) | -0.047 (BRENT LOWM T80 N) | 0.076 (BRENT HIGHM T90 Y) |
| 85 | 12-21 19:12 | 14 | 1 | 2 | 11 | 0 | 0 | 0 | 0 | 0 | 1 | -0.045 (GOLD LOWM T3600 Y) | -0.045 (GOLD LOWM T3600 Y) | 0.073 (BRENT HIGHM T90 Y) |
| 86 | 12-21 19:43 | 14 | 1 | 2 | 11 | 0 | 0 | 0 | 0 | 0 | 1 | -0.033 (GOLD LOWM T3600 Y) | -0.033 (GOLD LOWM T3600 Y) | 0.082 (BRENT HIGHM T90 Y) |
| 87 | 12-21 20:14 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.039 (BRENT LOWM T80 N) | -0.039 (BRENT LOWM T80 N) | 0.098 (BRENT HIGHM T90 Y) |
| 88 | 12-21 20:44 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.037 (BRENT LOWM T80 N) | -0.037 (BRENT LOWM T80 N) | 0.086 (BRENT HIGHM T90 Y) |
| 89 | 12-21 21:16 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.034 (BRENT LOWM T80 N) | -0.034 (BRENT LOWM T80 N) | 0.108 (BRENT HIGHM T90 Y) |
| 90 | 12-21 21:47 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.029 (BRENT LOWM T80 N) | -0.029 (BRENT LOWM T80 N) | 0.119 (BRENT HIGHM T90 Y) |
| 91 | 12-21 22:17 | 14 | 1 | 2 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.124 (GOLD HIGHM T3900 N) | -0.124 (GOLD HIGHM T3900 N) | -0.041 (GOLD LOWM T3600 Y) |
| 92 | 12-21 22:49 | 14 | 1 | 2 | 2 | 0 | 9 | 0 | 0 | 0 | 0 | -0.116 (GOLD HIGHM T3900 N) | -0.116 (GOLD HIGHM T3900 N) | -0.049 (GOLD LOWM T3600 Y) |
| 93 | 12-21 23:20 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.035 (BRENT LOWM T80 N) | -0.035 (BRENT LOWM T80 N) | 0.112 (BRENT HIGHM T90 Y) |
| 94 | 12-21 23:50 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.034 (BRENT LOWM T80 N) | -0.034 (BRENT LOWM T80 N) | 0.092 (BRENT HIGHM T90 Y) |
| 95 | 12-22 00:21 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.043 (BRENT LOWM T80 N) | -0.043 (BRENT LOWM T80 N) | 0.101 (BRENT HIGHM T90 Y) |
| 96 | 12-22 00:52 | 13 | 1 | 3 | 9 | 0 | 0 | 0 | 0 | 0 | 1 | -0.042 (BRENT LOWM T80 N) | -0.042 (BRENT LOWM T80 N) | 0.101 (BRENT HIGHM T90 Y) |
| 97 | 12-22 01:23 | 14 | 1 | 3 | 10 | 0 | 0 | 0 | 0 | 0 | 1 | -0.044 (BRENT LOWM T80 N) | -0.044 (BRENT LOWM T80 N) | 0.090 (BRENT HIGHM T90 Y) |
| sum | | 1023 | 29 | 136 | 475 | 0 | 383 | 0 | 10 | 1 | 23 | | | |

## 5. Every monthly rung at the acceptance frame: M1 vs M3

| rung | perp now | quote yb/ya | M1 class | M1 P(YES) | M3 class | M3 wide | M3 strict | M3 P(YES) | M3 best edge |
|---|---|---|---|---|---|---|---|---|---|
| BRENT HIGHM T90 | 89.320 | 0.65/0.74 | clear | 0.865-0.909 | ambiguous | 90.510 | 90.010 | - | - |
| BRENT LOWM T80 | 89.320 | 0.10/0.19 | clear | 0.021-0.128 | clear | 82.240 | 82.240 | 0.021-0.128 | -0.035 |
| GOLD HIGHM T3850 | 3627.700 | 0.17/0.27 | clear | 0.116-0.290 | ambiguous | 3851.500 | 3824.700 | - | - |
| GOLD HIGHM T3900 | 3627.700 | 0.08/0.18 | clear | 0.056-0.199 | clear | 3851.500 | 3824.700 | 0.056-0.199 | -0.125 |
| GOLD LOWM T3600 | 3627.700 | 0.80/0.89 | clear | 0.840-0.894 | ambiguous | 3614.200 | 3614.200 | - | - |
| GOLD LOWM T3750 | 3627.700 | 0.79/- | clear | 1.000-1.000 | hit | 3614.200 | 3614.200 | 0.970-1.000 | - |
| NATGAS LOWM T2.8 | 3.230 | 0.15/0.25 | clear | 0.090-0.267 | clear | 3.131 | 3.131 | 0.090-0.267 | -0.126 |
| WTI HIGHM T84 | 81.740 | 0.04/0.45 | clear | 0.560-0.694 | clear | 82.620 | 82.230 | 0.560-0.694 | - |
| WTI HIGHM T86 | 81.740 | 0.03/0.37 | clear | 0.283-0.468 | clear | 82.620 | 82.230 | 0.283-0.468 | - |
| WTI HIGHM T88 | 81.740 | 0.01/0.16 | clear | 0.120-0.295 | clear | 82.620 | 82.230 | 0.120-0.295 | -0.049 |
| WTI HIGHM T98 | 81.740 | 0.01/0.05 | clear | 0.000-0.011 | clear | 82.620 | 82.230 | 0.000-0.011 | -0.053 |
| WTI HIGHM T102 | 81.740 | -/0.03 | clear | 0.000-0.002 | clear | 82.620 | 82.230 | 0.000-0.002 | - |
| WTI LOWM T72 | 81.740 | -/0.07 | clear | 0.009-0.084 | clear | 75.390 | 75.390 | 0.009-0.084 | - |
| WTI LOWM T74 | 81.740 | -/0.10 | clear | 0.041-0.177 | clear | 75.390 | 75.390 | 0.041-0.177 | - |

Rungs whose class changes M1 -> M3 in that frame: Brent HIGHM T90, gold HIGHM T3850, gold LOWM T3600 (clear -> ambiguous), gold LOWM T3750 (clear -> hit). The other ten monthly rungs price identically in M1 and M3. Several WTI HIGHM / LOWM rungs have a one-sided or wide (> 0.15) quote, so the entry rule skips them in both.

## 6. M3's orders, hit-mode rungs and what the buffer does

Every M3 order (default parameters; the `m3_live` run places the same ten orders at about half the quantity; `m3_buf3` places none):

| mode | frame | rung | side | qty | limit | fair P(YES) | tag |
|---|---|---|---|---|---|---|---|
| seq | 12-20 22:59 | NATGAS HIGHM T3.7 | Y | 269 | 0.14 | 0.985 | reflect Y edge 0.821 |
| iso | 12-20 22:59 | NATGAS HIGHM T3.7 | Y | 269 | 0.14 | 0.985 | reflect Y edge 0.821 |
| iso | 12-20 23:30 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 00:01 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 00:32 | NATGAS HIGHM T3.7 | Y | 313 | 0.12 | 0.985 | reflect Y edge 0.843 |
| iso | 12-21 01:03 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 01:50 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 02:20 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 02:51 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 03:22 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |
| iso | 12-21 03:53 | NATGAS HIGHM T3.7 | Y | 289 | 0.13 | 0.985 | reflect Y edge 0.832 |

Rungs in `hit` mode (first and last frame in which each appears; extreme = the strict, days >= 12-10, extreme of the perp's hourly closes):

| frame | rung | kind | barrier | strict extreme | beyond barrier % | yes bid/ask | P(YES) | edge (YES) |
|---|---|---|---|---|---|---|---|---|
| 12-20 22:59 | NATGAS HIGHM T3.7 (10 frames) | hi | 3.7 | 3.798 | 2.65 | 0.05/0.14 | 0.97-1.00 | 0.822 |
| 12-21 03:53 | NATGAS HIGHM T3.7 (10 frames) | hi | 3.7 | 3.798 | 2.65 | 0.03/0.13 | 0.97-1.00 | 0.832 |
| 12-21 16:08 | GOLD LOWM T3750 (19 frames) | lo | 3750 | 3618.300 | 3.51 | 0.95/- | 0.97-1.00 | - |
| 12-22 01:23 | GOLD LOWM T3750 (19 frames) | lo | 3750 | 3608.300 | 3.78 | 0.95/- | 0.97-1.00 | - |

* NATGAS HIGHM T3.7: the HH perp's hourly closes since 12-10 reached 3.798 (+2.65% beyond the barrier, outside the 0.4% buffer), so the model says 0.97-1.00; the market quotes YES 0.03-0.05 bid, 0.12-0.14 ask. Either the Pyth NATGAS feed never closed above 3.7 (the perp index and Pyth differ) or the market is mispriced by 0.85; the repo holds no Pyth series, so this is not measured. M1's note (section 5) flagged this exact outcome of fixing B1 alone.
* GOLD LOWM T3750: the perp's hourly closes sit 3.5-3.8% below the barrier for the whole strict window, the YES bid is 0.79-0.95 and there is no ask, so no order. If an ask appears at or below about 0.90 in `hit` mode, M3 buys YES.
* `hit_buf` 0.03 (variant): hit count over all monthly rung-frames 19 (from 29), ambiguous 419 (from 136), clear 202 (from 475); 0 orders in 98 frames, acceptance frame 0 orders.

| variant | hit | ambiguous | clear | unparseable | not evaluated | other none |
|---|---|---|---|---|---|---|
| m1 | 0 | 0 | 640 | 0 | 383 | 0 |
| m3 | 29 | 136 | 475 | 0 | 383 | 0 |
| m3_buf3 | 19 | 419 | 202 | 0 | 383 | 0 |

## 7. Memory coverage

| variant | frame | first day in memory | days in memory |
|---|---|---|---|
| m1 (iso) | 12-19 23:36 | 12-19 | 1 |
| m1 (iso) | 12-21 23:20 | 12-19 | 3 |
| m1 (seq) | 12-21 23:20 | 12-19 | 3 |
| m3 (iso) | 12-19 23:36 | 11-22 | 28 |
| m3 (iso) | 12-21 23:20 | 11-22 | 30 |
| m3 (seq) | 12-21 23:20 | 11-22 | 30 |

M1's memory starts on the day its bars began (12-19), M3's at the start of the hourly candle history (11-22, 28-30 days), so the window start 12-09 is inside the memory from the first frame. The seeds are closes only: the data holds no hourly high/low through `ctx` (ops/requests/P5-hourly-hilo.md; on the cache, per-day highs exceed per-day max closes by a median 0.15-0.56% and by up to 9.1% (HH gas)).

## 8. Gate, backtester, variants (everything run)

| step | command | result |
|---|---|---|
| gate 1 | `python3 scripts/admit.py strategies/p5_path/p5_reflect_extremum_m3.py --parent P5-03` | REWORK: "near-duplicate of ...m1.py (similarity 0.901)". `--parent` takes a file path, not a bot id (ops/requests/P6-gate-mutant-similarity.md); the bot id is not resolved to its module. Not a model problem. |
| gate 2 | `... --parent strategies/p5_path/p5_reflect_extremum_m1.py` (the same parent: P5-03's module) | **SHIP**. Warning: never traded in three synthetic worlds. Smoke 0.13-0.17 ms/tick, 0 fills, 0 errors; replay of 7 episodes 0 fills. `research/gate/p5_reflect_extremum_m3.json` written. |
| backtest, default | `python3 scripts/backtest.py strategies/p5_path/p5_reflect_extremum_m3.py` | sim#0, sim#1 (480 steps), snaps (98 steps), candles (716 steps): 0 fills, pnl 0.0, errors 0; out-of-sample halves 0 fills |
| variant A | `--params '{"min_edge":0.08,"size_usd":20}'` | same: 0 fills in all four modes |
| variant B | `--params '{"hit_buf":0.03}'` | same: 0 fills in all four modes |

Variants tried through the backtester: 2 (A, B). Variants tried in the replay only: `m3_live` (= A) and `m3_buf3` (= B). No other parameter set was run. The backtester's zero fills are not evidence about the bot: snaps mode writes no `perp_candles.json`, so the hourly vol (`min_bars` 100) is None and no market is priced; candles mode contains perps only, so there are no path markets to trade. The replay above is the substitute and it is not a P&L.

## 9. Unit-style check

`research/backtests/p5-m3-window-start-check.py` (exit 0, 36 checks): all 95 monthly markets of the 12 monthly series in `data/meta/rules.json` parse to the oracle day (zoneinfo America/New_York on the text's own date and time) 2026-12-09, 7-8 markets per series; the yearly series (no start date in the text) return None (22 markets); None on empty text, None, no 'ET', bad month, hour 0 or 13, minute 75, day 0, unrelated text, 'Issuance' text; a sweep of 7,672 (date, clock time) pairs over 2026-2028 including both US DST transitions matches zoneinfo; `model()` returns None for empty, garbage and out-of-range texts and a price for the real text; a first-UTC-day-only extreme stands aside, a next-day extreme beyond the buffer is a hit, inside the buffer stands aside, and a day before the window is ignored.

## 10. Not measured, and caveats

* No outcome: nothing in these markets settles before 2026-12-31 (monthly) and the yearly series later. There is no realised P&L, hit rate, or edge-at-fill vs outcome for M3. The only P&L-like number is the one sequential fill (-$5.50 at the bid plus $0.43 fee), which is a mark, not a result.
* The perp is not the settlement source. The markets settle on Pyth one-minute closes; the extremes here are perp hourly closes. Hourly closes are a subset of the one-minute closes only if the perp tracked Pyth, which is unmeasured (desk request 2). Closes understate a day's high or low (median 0.15-0.56% on the cache) while a perp wick overstates what Pyth closed on; the 0.4% buffer is a guess, not a measurement.
* 7 of 22 configured P5 series have no rows in the frames (BARRIER-504 note); 383 of 1,023 monthly rung-frames are not evaluated because the perp was closed or had no vol.
* Candle history: the harness gives each frame every closed candle; the live cache's last candle can be partial (fetched mid-hour), which the live bot would use as a close.
* ET to UTC conversion in the strategy is a hand-written US DST rule (checked against zoneinfo for 2026-2028); a rules text with a different time-zone word (not 'ET') returns None and the market is not priced.
* Vol is M1's (x1.15 on 336 hourly closes); the desk's vol-multiplier question (request 3) is untouched on purpose.
