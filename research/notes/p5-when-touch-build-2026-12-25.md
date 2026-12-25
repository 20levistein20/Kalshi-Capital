# P5 when-touch build, 2026-12-25 (developer subagent for quant P5)

Deliverable: `strategies/p5_path/p5_when_touch.py` (class `WhenTouch`, POD P5, CADENCE slow); idea `research/ideas/BARRIER-509.md` (status gated).
Verdict: **SHIP** on the first full gate run, file hash `c98f859a48caebe6` (sha256 `c98f859a48caebe6a1f8c7c6a1ed9091ecb75cfacd3d6229f5c7fc19aafbb4ea`, written to `research/gate/p5_when_touch.json`). No edge is claimed; the replay found none.

## 1. What was fixed in the 'when' branch of p5_touch_race.py
1. Parse: the barrier is segment 2 of the id split on ':' and '-' (K, series, barrier, window, deadline). Checked on every KXWHEN id in the ledger (6 distinct in data/snaps, 21 in data/meta/rules.json): 21 of 21 parse (barriers 90 WTI, 4000 gold, 50 silver; window token 14DEC261700 = 2026-12-14 22:00Z, equal to the market's `open`). The event ticker must give the same barrier and window; 'P' is a decimal point; five malformed ids (no barrier, `T90`, a negative, another series, empty) return None.
2. Vol: hourly candle closes (`perp_hist(pk, 'mid', 'hourly', n=336, und=True, open_only=True)`, then `realized_vol_bars(..., 3600)`); at least 100 points over at least 5 days or the perp is skipped (`short_history`); shrunk toward the prior (weight 0.3, 0.15 inside 3 months); no multiplier and no floor (below 0.08 the rung is refused, not clamped). The guide's 30-min `perp_realized_vol` is logged for comparison only: its bars start at the relaunch and read gold 0.16-0.18 against hourly 0.25 and a ladder 0.246.
3. Lesson design: the same underlying's terminal ladder is fitted in the frame (probit of the mids linear in ln K) and its vol joins the band as a fourth point; a model vol under 0.75x the ladder's refuses the rung; the hourly vol, the 30-min vol, the ladder vol and the vol used are logged every tick (`ctx.log`), and the vol used and the ladder vol ride in each order tag. lo and hi are min and max over the evaluated points. On the seeded traces the minimum was the 0.8x vol on 866 of 866 rung-frames (154 default + 385 V1 + 327 V3) and the maximum the 1.2x vol or the ladder's.
4. Stand-asides: perp closed, `perp_ref_age` over 1800 s, perp mid 1.5% from its index, short history, B <= S, inside the 1% band, the perp's own hourly high since the window start within 1% of B, under 5 days left, spread over 12c, depth under 5 lots, ask outside 3-97c.
5. Sizing and caps: size_usd 25 (band 0-30), at most 0.9 of market_loss and 0.9 of subject_loss less the subject's holdings, at most half the displayed depth, max_open 3, max_per_und 1. `ctx.subject` of a KXWHEN market falls through to `E:<event>` (fund/subjects.py: no strike type), so all deadlines of one barrier are one subject; different barriers on one underlying are separate subjects, which is why the per-underlying cap exists.
6. Exits: sell when fair < bid - 0.03 or fair < average price - 0.15; a closed perp is not judged; a held rung whose barrier the perp printed is valued at 0.9.

## 2. Commands and outputs (all from /home/claude/kalshi-capital)
### Gate
`python3 scripts/admit.py strategies/p5_path/p5_when_touch.py`
~~~
SHIP: strategies/p5_path/p5_when_touch.py  (clock: slow)
  warning: never traded in three synthetic worlds; confirm the entry conditions occur live
  smoke: fills 0 (maker 0), settles 0, pnl 0.0, fees 0, edge@fill 0.0, 0.08 ms/tick
  smoke: fills 0 (maker 0), settles 0, pnl 0.0, fees 0, edge@fill 0.0, 0.08 ms/tick
  smoke: fills 0 (maker 0), settles 0, pnl 0.0, fees 0, edge@fill 0.0, 0.07 ms/tick
  replay KXBTCD-26JAN2017: 129 steps, fills 0 (maker 0), pnl 0.0
  replay KXHIGHNY-26JAN20: 171 steps, fills 0 (maker 0), pnl 0.0
  replay KXNCAAF-26: 23 steps, fills 0 (maker 0), pnl 0.0
  replay KXNFLGAME-26JAN11BUFJAC: 406 steps, fills 0 (maker 0), pnl 0.0
  replay live-2026-12-23: 6 steps, fills 0 (maker 0), pnl 0.0
  replay live-2026-12-24: 6 steps, fills 0 (maker 0), pnl 0.0
  replay live-2026-12-25: 2 steps, fills 0 (maker 0), pnl 0.0
~~~
An earlier `--quick` run said REWORK for two lines that used the private names `_NUM` and `_WIN`; I renamed them (`NUM_RE`, `WIN_RE`); the next `--quick` and the one full run both said SHIP. The full run was run once. The file was not edited after the full run (sha256 above).

### Official backtester
`python3 scripts/backtest.py strategies/p5_path/p5_when_touch.py`
~~~
When-touch hourly vol, ladder-checked (P5)  params={}
  sim#0: 480 steps, pnl 0.0 (0.0), dd 0.0, sharpe None, fills 0 (perp 0), fees 0, edge@fill 0.0, errors 0
      out-of-sample half: pnl 0.0, sharpe None, fills 0
  sim#1: 480 steps, pnl 0.0 (0.0), dd 0.0, sharpe None, fills 0 (perp 0), fees 0, edge@fill 0.0, errors 0
      out-of-sample half: pnl 0.0, sharpe None, fills 0
  snaps: 244 steps, pnl 0.0 (0.0), dd 0.0, sharpe None, fills 0 (perp 0), fees 0, edge@fill 0.0, errors 0
      out-of-sample half: pnl 0.0, sharpe None, fills 0
  candles: 715 steps, pnl 0.0 (0.0), dd 0.0, sharpe None, fills 0 (perp 0), fees 0, edge@fill 0.0, errors 0
      out-of-sample half: pnl 0.0, sharpe None, fills 0
  (sim P&L is plumbing only; judge on snaps/candles out-of-sample)
~~~
Three variants (`--mode snaps`; declared before any result was seen; all recorded):
~~~
When-touch hourly vol, ladder-checked (P5)  params={'need_ladder': 0}
  snaps: 244 steps, pnl 0.0 (0.0), dd 0.0, sharpe None, fills 0 (perp 0), fees 0, edge@fill 0.0, errors 0
      out-of-sample half: pnl 0.0, sharpe None, fills 0
  (sim P&L is plumbing only; judge on snaps/candles out-of-sample)
When-touch hourly vol, ladder-checked (P5)  params={'min_edge': 0.04}
  snaps: 244 steps, pnl 0.0 (0.0), dd 0.0, sharpe None, fills 0 (perp 0), fees 0, edge@fill 0.0, errors 0
      out-of-sample half: pnl 0.0, sharpe None, fills 0
  (sim P&L is plumbing only; judge on snaps/candles out-of-sample)
When-touch hourly vol, ladder-checked (P5)  params={'need_ladder': 0, 'min_edge': 0.04, 'vol_unc': 0.1}
  snaps: 244 steps, pnl 0.0 (0.0), dd 0.0, sharpe None, fills 0 (perp 0), fees 0, edge@fill 0.0, errors 0
      out-of-sample half: pnl 0.0, sharpe None, fills 0
  (sim P&L is plumbing only; judge on snaps/candles out-of-sample)
~~~
All zero fills, and uninformative. scripts/backtest.py builds its sandbox `data/` empty, so `data/cache/perp_candles.json` is absent and the hourly history is only what the replay stitched itself (one point an hour from 12-19). The bot therefore refused 202 frame-underlyings with `short_history` and priced nothing (counters from `python3 replay.py ... --noseed`: frames 207, perp_closed 52, rungs 522, short_history 202, priced 0). scripts/ is not mine to edit; the substitute is the seeded replay below. research/backtests/p5_when_touch.json holds the last backtest.py run (default params, all modes). The `-5000` baseline artefact of BARRIER-502 does not appear: pnl is 0.0.

### Seeded replay (the measurement)
`python3 replay.py strategies/p5_path/p5_when_touch.py --days 4.9 --params '{"trace":1}' --dump s49_default.json` and the same with each variant's params. The script is reproduced in section 4. It is the real engine (`run_tick`, the broker, fees) over the ledger's 244 frames with `data/cache/perp_candles.json` and `data/meta/rules.json` copied into the sandbox; `PerpHistory` cuts every candle at ts <= the frame time, so a frame sees nothing later, and `ctx.settled` is never read. `--days 4.9` because the 5-day idle rule retires the sandbox bot at 12-25 00:26Z in a 30-day run (244 frames, same default counters: priced 154, orders 0) and would drop the last silver frames. The `trace` param (default 0) records per-rung rows in `ctx.memory` for the replay only.

| run | params | frames / with KXWHEN | rung-frames | priced | orders | best net edge after fee and band (Y / N) |
|---|---|---|---|---|---|---|
| default | none | 230 / 195 | 489 | 154 | 0 | -7.0c / -2.4c |
| V1 | need_ladder 0 | 230 / 195 | 489 | 385 | 0 | +1.1c / -2.4c |
| V2 | min_edge 0.04 | 230 / 195 | 489 | 154 | 0 | -7.0c / -2.4c |
| V3 | need_ladder 0, min_edge 0.04, vol_unc 0.1 | 230 / 195 | 489 | 327 | 1 | +5.9c / +1.4c |

Stand-aside counts (default, rung-frames unless noted): no ladder 231, wide or one-sided book 24, perp closed 38 frame-underlyings, ref stale 2 (silver, the 12-25 frames), short history 0, under_ladder 0, hit_seen 0, band 0, parse 0. Errors 0, rejects 0 in every run. The default's best-side net edge: median -9.0c, minimum -15.9c; 0 rung-frames at or above 0c.

Priced rows by rung (V1, all 385; central P less market mid; band width = max - min of P): WTI Jan 126 rows (T 8-11 d, S 80.2-84.8 against B 90, mean -0.5c, width 11.5c, best Y +1.1c); WTI Feb 115 (T 40-42 d, mean -0.5c, width 18.1c); WTI Mar 52 (T 69-70 d, mean -3.5c); WTI Apr 45 (T 99-100 d, mean -3.7c); gold Apr 47 (S 3575-3628 against B 4000, T 99-100 d, mean -10.1c, width 18.3c, best N -2.4c). Model vol WTI 0.309-0.340 (hourly 0.31 shrunk toward 0.35), gold 0.223-0.227 (hourly 0.248 shrunk toward 0.17). Ladder vol on 154 rows (WTI 107 of 338, gold 47 of 47): model / ladder 0.77-1.08, median 0.90; hourly / ladder median 0.95.

The only order (V3): 12-22 13:08Z, `K:KXWHENWTIHIT-90-14DEC261700-01JAN270000` YES, 55 lots at 0.12 (limit = ask), fee $0.41, logged fair 0.2331, logged edge at fill +0.1131 (fair - price, before fee), band 0.1865-0.277 so tested net edge +0.0591, no ladder in that frame, WTI index 84.81 after a 3-point rise in six hours. Bid afterwards: 0.09 at +1 h, 0.01 at +1 day (the rung stopped listing at 12-24 09:06Z). Marked at the bid: -$1.65 at +1 h and -$6.05 at +1 day before the fee. Nothing settled: every P&L here is a mark at the bid, none is a result.

### Plumbing harness (not evidence)
`python3 inject.py strategies/p5_path/p5_when_touch.py` (section 4): the WTI Feb rung's quotes overwritten in frames 100-130 (YES 0.62/0.66, so the NO side clears) and 130-170 (YES 0.10/0.14, so the held NO is far above its fair).
~~~
fills 3 rej 0 last_reject None last_error None
12-22 06:29Z buy 63 @0.38 fee 1.04 fair 0.3275 edge 0.2925 tag "wt N e0.194 v0.32 l0.31"
12-23 09:37Z sell 63 @0.86 fee 0.54 tag "wt exit fair 0.66 bid 0.86"
12-23 10:07Z buy 150 @0.14 fee 1.27 fair 0.3351 edge 0.1951 tag "wt Y e0.085 v0.32 l0.34"
fn: frames 209, perp_closed 52, rungs 524, priced 146, orders 2, exits 1, perp_ref_stale 2
~~~
It shows the NO buy, the sizing, the taker fills, the exit and a re-entry run through the engine with 0 rejects and 0 errors. Its prices mean nothing.

## 3. Defects and limits I could not fix
1. scripts/backtest.py (not editable by me): its sandbox has no candle cache, so a bot that refuses short history prices nothing in `snaps` mode. An Engineering request is warranted: seed `data/cache/perp_candles.json` and `data/meta/rules.json` into `_sandbox`. Until then use the seeded replay.
2. Ladder coverage: terminal ladders (daily, weekly, month-end, year-end) with at least 4 usable rungs exist in the frame for 32% of WTI rung-frames (107 of 338), so the default stands aside on the rest. Their horizon (1.5 to 10 days) is far from the touch deadlines (up to 100 days): the ladder point is a sanity bound, not the right vol.
3. Sample: 6 distinct rungs in the ledger; silver in two frames only (both stale-ref); gold in 47 frames. Only the last 5 frames carry `ref_ts`, so `perp_ref_age` is None earlier and the ref-age guard is untested before 12-25; the mid-versus-index guard stands in.
4. The Pyth versus perp-index basis is unmeasured; the hit guard uses the perp's own hourly highs (the last stitched points are 30-min snapshots, a bound).
5. Idle rule: at the default the bot placed no order in the replay, so it could be retired by the 5-day idle rule; that is a PM decision, not a bug.
6. Nothing has settled.

## 4. Scripts used (kept outside the repo; reproduced here)
### replay.py
~~~python
#!/usr/bin/env python3
"""Seeded snaps replay of one strategy through the real engine (same machinery as scripts/backtest.py snaps mode),
but with data/cache/perp_candles.json and data/meta/rules.json copied into the sandbox so ctx.perp_hist(...,'hourly')
sees the 30-day candle history (PerpHistory cuts every row at ts <= frame time). Reads nothing after a frame."""
import sys, json, gzip, shutil, pathlib, argparse
ROOT = pathlib.Path("/home/claude/kalshi-capital")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import backtest as B
from engine.runner import run_tick
ap = argparse.ArgumentParser(); ap.add_argument("path"); ap.add_argument("--params", default=None)
ap.add_argument("--noseed", action="store_true"); ap.add_argument("--days", type=float, default=30)
ap.add_argument("--dump", default=None)
a = ap.parse_args()
modname, cls = B._load(a.path)
params = json.loads(a.params) if a.params else None
snaps = B.ledger_snaps(ROOT / "data", a.days)
tmp = B._sandbox(modname, cls.POD, params)
if not a.noseed:
    (tmp / "data" / "cache").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "data/cache/perp_candles.json", tmp / "data/cache/perp_candles.json")
    (tmp / "data" / "meta").mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "data/meta/rules.json", tmp / "data/meta/rules.json")
errs, logs, curve = [], [], []
mem_last = None
for snap in snaps:
    s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
    errs += [(snap["ts"], e["err"]) for e in s["errors"] if e.get("bot") == "BT-1"]
    ap_ = tmp / "data/accounts/BT-1.json"
    if ap_.exists():
        acct = json.load(open(ap_))
        fnn = (acct.get("mem") or {}).get("fn") or {}
        curve.append((snap["ts"], {"status": acct.get("status"), "notes": acct.get("notes"), "fn": dict(fnn)}))
fills = [f for p in sorted((tmp / "data/fills").glob("*.jsonl")) for f in map(json.loads, open(p)) if f.get("bot") == "BT-1"] if (tmp / "data/fills").exists() else []
acct = json.load(open(tmp / "data/accounts/BT-1.json"))
print("frames replayed", len(snaps), "errors", len(errs), errs[:3])
print("account keys", list(acct.keys()))
print("mem", json.dumps(acct.get("mem"), indent=None)[:1500])
print("rej", acct.get("rej"), "last_reject", acct.get("last_reject"), "last_error", acct.get("last_error"), "status", acct.get("status"))
import time
prev=None
for ts,c in curve:
    if c["status"]!=prev: print("status", time.strftime("%F %H:%MZ",time.gmtime(ts)), c["status"]); prev=c["status"]
if a.dump:
    with open(a.dump+".frames.jsonl","w") as fh:
        for ts,c in curve: fh.write(json.dumps({"ts":ts,**c})+"\n")
print("fills", len(fills))
for f in fills: print(json.dumps({k: f.get(k) for k in ("ts","tok","side","qty","px","fee","fair","edge","tag")}))
print("positions", json.dumps(acct.get("pos")))
if a.dump:
    json.dump({"fills": fills, "acct": acct, "errs": errs}, open(a.dump, "w"), default=str)
shutil.rmtree(tmp, ignore_errors=True)
~~~
### inject.py
~~~python
#!/usr/bin/env python3
"""Plumbing harness (NOT evidence): copy the real frames, then overwrite the quotes of the WTI rungs to force
(a) a rich YES quote so the NO side clears, then (b) a collapsed YES quote so the exit fires. Orders, sizes, fills,
exits and rejects then run through the real engine. Same sandbox as replay.py."""
import sys, json, shutil, pathlib, copy, time
ROOT = pathlib.Path("/home/claude/kalshi-capital")
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import backtest as B
from engine.runner import run_tick
path = sys.argv[1]
modname, cls = B._load(path)
snaps = B.ledger_snaps(ROOT / "data", 30)
tmp = B._sandbox(modname, cls.POD, {"trace": 1})
(tmp / "data" / "cache").mkdir(parents=True, exist_ok=True); shutil.copy(ROOT / "data/cache/perp_candles.json", tmp / "data/cache/perp_candles.json")
(tmp / "data" / "meta").mkdir(parents=True, exist_ok=True); shutil.copy(ROOT / "data/meta/rules.json", tmp / "data/meta/rules.json")
phase = {"n": 0}
for i, snap in enumerate(snaps):
    snap = copy.deepcopy(snap)
    for m in snap["markets"]:
        if m["series"] == "KXWHENWTIHIT" and "01FEB" in m["id"]:
            if 100 <= i < 130:          # YES quoted rich: 0.62/0.66 (model central ~0.34): NO ask 0.38
                m.update(yb=0.62, ya=0.66, nb=0.34, na=0.38, ybs=300.0, yas=300.0, nbs=300.0, nas=300.0)
            elif 130 <= i < 170:        # YES collapses to 0.10/0.14: held NO bid 0.86 far over fair 0.66 -> exit
                m.update(yb=0.10, ya=0.14, nb=0.86, na=0.90, ybs=300.0, yas=300.0, nbs=300.0, nas=300.0)
    s = run_tick(tmp / "root", tmp / "data", now=snap["ts"], snapshot=snap, build_site=False, record=False)
    for e in s["errors"]:
        if e.get("bot") == "BT-1": print("ERR", i, e["err"])
fills = [f for p in sorted((tmp / "data/fills").glob("*.jsonl")) for f in map(json.loads, open(p)) if f.get("bot") == "BT-1"]
acct = json.load(open(tmp / "data/accounts/BT-1.json"))
print("fills", len(fills), "rej", acct.get("rej"), "last_reject", acct.get("last_reject"), "last_error", acct.get("last_error"))
for f in fills: print(time.strftime("%m-%d %H:%MZ", time.gmtime(f["ts"])), json.dumps({k: f.get(k) for k in ("tok","side","qty","px","fee","fair","edge","tag")}))
print("fn", {k: v for k, v in acct["mem"]["fn"].items()})
print("pos", acct["pos"], "cash", acct["cash"], "real", acct.get("real"))
shutil.rmtree(tmp, ignore_errors=True)
~~~
