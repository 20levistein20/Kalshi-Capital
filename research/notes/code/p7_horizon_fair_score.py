#!/usr/bin/env python3
"""LADDERFAIR-717 Test A scorer: does the horizon-matched perp vol (at the ladder's own centre) score copper rung settlements
better than the ladder's own leave-one-out vol?  Implements the PRE-REGISTRATION in research/ideas/LADDERFAIR-717.md.

READ-ONLY.  Imports the bot's own functions (strategies/p7_industrial/p7_copper_horizon_fair.py: rungs, table, loo_fit, horizon_vol,
perp_ref, maintenance, trading_hours), so the test scores exactly what the bot computes.  Reads data/snaps/*/*.json.gz,
data/meta/{settled,perp_bars,perp_tape}.json and the public-get_market result files named below.  Writes nothing; prints markdown.

  python3 -I research/notes/code/p7_horizon_fair_score.py            # FRESH closes only (close after 2026-12-27T23:00Z): the registered test
  python3 -I research/notes/code/p7_horizon_fair_score.py --dev      # the development settles (close before it): descriptive, may never confirm

Protocol (as registered): frames = ledger snapshots (30 min) with the copper perp passing the bot's own perp_ref() test (open, ref age,
basis, last bar not stale), not in Thu 07:55Z-10:10Z, trading hours to close in [1.5, 12].  Scored rungs: both sides quoted with size >= 1,
spread <= 10c, mid 0.03-0.97, with a leave-one-out fit under the bot's own rules (>= 4 other rungs, interpolation only).
FIT = P(YES) at the leave-one-out centre and vol.  HZN = P(YES) at the same centre and the bot's vol_used (horizon vol clamped to the fitted vol
+-vol_bound).  Probabilities clipped to [0.01, 0.99].  Per settle (every event closing at one instant, pooled): mean over its rung-frames of
logloss(HZN) - logloss(FIT); a settle needs >= 10 rung-frames.  KILL / CONFIRM / UNDECIDED rules are printed at the end.
Bars: a frame at ts sees bars whose slot has ended (slot + 1800 <= ts) plus the current slot rebuilt from the snapshot quote, never the ledger's
slot value (which holds the slot's LAST tick, up to 29 min after ts).
"""
import glob
import gzip
import importlib.util
import json
import math
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.model import Obj                                           # noqa: E402
from engine.perptape import PerpHistory                                # noqa: E402
from engine.sdk import Context                                         # noqa: E402

BOT = ROOT / "strategies/p7_industrial/p7_copper_horizon_fair.py"
FRESH_AFTER = datetime(2026, 12, 27, 23, 0, tzinfo=timezone.utc).timestamp()
PERP = "KXCOPPERPERP"
RESULT_FILES = ["p7_copper_settle_inputs.json", "p7_ladder_vol_horizon_inputs.json", "p7_horizon_fair_fresh_inputs.json"]
H_LO, H_HI, MIN_FRAMES = 1.5, 12.0, 10


def load_bot():
    spec = importlib.util.spec_from_file_location("p7_copper_horizon_fair_under_test", BOT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return [c for c in vars(mod).values() if isinstance(c, type) and c.__name__ == "CopperHorizonFair"][0]()


class Shim:
    """The slice of Context the bot's perp-side functions use, over ledger bars cut at the frame."""

    def __init__(self, ts, snap_q, bars, tape, cs):
        slot = math.floor(ts / 1800.0) * 1800.0
        b = [r for r in bars if r[0] + 1800 <= ts]
        mid = (snap_q["bid"] + snap_q["ask"]) / 2.0 if (snap_q.get("bid") and snap_q.get("ask")) else (snap_q.get("mark") or snap_q.get("last"))
        sp = (snap_q["ask"] - snap_q["bid"]) if (snap_q.get("bid") and snap_q.get("ask")) else None
        if mid is not None:
            b.append([slot, round(mid, 6), snap_q.get("ref"), sp, int(bool(snap_q.get("open")))])
        self.now = ts
        self.cfg = {"perps": {"bar_minutes": 30}}
        self.hist = PerpHistory({}, {PERP: b}, None, now=ts, bar_s=1800.0)
        self.q = Obj(dict(snap_q, cs=cs))

    def perp(self, t):
        return self.q

    def perp_ref_age(self, t):
        ts = self.q.get("ref_ts")
        return None if ts is None else max(0.0, self.now - ts)

    def perp_hist(self, ticker, field="mid", res="tape", n=None, und=False, open_only=False):
        return self.hist.series(ticker, field, res, n, open_only=open_only)

    def perp_realized_vol(self, ticker, n=96, und=False, field="mid", gap="time", gap_bars=2.0):
        return Context.perp_realized_vol(self, ticker, n, und, field, gap, gap_bars)


def load_outcomes():
    res = {}
    for k, v in json.load(open(ROOT / "data/meta/settled.json")).items():
        if "COPPER" in k:
            res[k[2:]] = int(round(v[0]))
    for fn in RESULT_FILES:
        p = ROOT / "research/notes/code" / fn
        if p.exists():
            for r in json.load(open(p))["rungs"]:
                res[r["ticker"]] = 1 if r["result"] == "yes" else 0
    return res


def outcome(res, event, k):
    ys = [float(t.rsplit("-T", 1)[1]) for t, r in res.items() if t.startswith(event + "-T") and r == 1]
    ns = [float(t.rsplit("-T", 1)[1]) for t, r in res.items() if t.startswith(event + "-T") and r == 0]
    ymax, nmin = (max(ys) if ys else -1e9), (min(ns) if ns else 1e9)
    if k <= ymax + 1e-9:
        return 1
    if k >= nmin - 1e-9:
        return 0
    return None


def ll(p, y):
    p = min(0.99, max(0.01, p))
    return -math.log(p if y else 1.0 - p)


def main():
    dev = "--dev" in sys.argv
    bot = load_bot()
    p = bot.p
    bars = json.load(open(ROOT / "data/meta/perp_bars.json")).get(PERP, [])
    res = load_outcomes()
    rows = defaultdict(list)             # close ts -> [(dLL, bucket, event, strike)]
    nframes = 0
    for f in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        d = json.load(gzip.open(f))
        q = (d.get("perps") or {}).get("P:" + PERP)
        if not d.get("ok") or not q:
            continue
        ts = d["ts"]
        sh = Shim(ts, q, bars, None, q.get("cs") or 1.0)
        if bot.maintenance(ts):
            continue
        ref = bot.perp_ref(sh)
        if ref is None:
            continue
        events = defaultdict(list)
        for m in d["markets"]:
            if m.get("series") in bot.SERIES and m.get("close") and m["close"] > ts:
                if (m["close"] > FRESH_AFTER) != (not dev):
                    continue
                events[m["event"]].append(Obj(m))
        for ev, ms in events.items():
            close = ms[0].close
            h = bot.trading_hours(ts, close)
            if not (H_LO <= h <= H_HI):
                continue
            hv = bot.horizon_vol(sh, h)
            fit_rows = bot.rungs(ms)
            if hv is None or len(fit_rows) < p.fit_min_rungs + 1:
                continue
            t = h / (365.0 * 24.0)
            table = bot.table(fit_rows, ref, t)
            nframes += 1
            for m in ms:
                s = m.strike or {}
                if s.get("type") != "greater" or m.yb is None or m.ya is None:
                    continue
                if (m.ybs or 0) < 1 or (m.yas or 0) < 1 or m.ya - m.yb > 0.10 + 1e-9 or not (0.03 <= (m.yb + m.ya) / 2 <= 0.97):
                    continue
                k = s["floor"] + bot.ROUND
                fit = bot.loo_fit(m.id, fit_rows, ref, t, table)
                if fit is None:
                    continue
                others = sorted(r[1] for r in fit_rows if r[0] != m.id)
                if not (others[0] <= k <= others[-1]):
                    continue
                y = outcome(res, ev[2:], s["floor"])
                if y is None:
                    continue
                off, v_l, _ = fit
                v_used = min(max(hv, v_l * (1 - p.vol_bound)), v_l * (1 + p.vol_bound))
                p_fit = bot.p_yes(m, ref, off, v_l, t)
                p_hzn = bot.p_yes(m, ref, off, v_used, t)
                rows[close].append((ll(p_hzn, y) - ll(p_fit, y), h, ev, s["floor"], v_l, v_used, hv))
    print(f"# LADDERFAIR-717 Test A  ({'DEVELOPMENT sample, descriptive only' if dev else 'FRESH closes'})  frames scored {nframes}")
    per = []
    print("| settle close (UTC) | rung-frames | mean dLL (HZN - FIT) | HZN better | median v_ladder | median v_used | median raw horizon vol |")
    print("|---|---|---|---|---|---|---|")
    for c in sorted(rows):
        r = rows[c]
        if len(r) < MIN_FRAMES:
            print(f"| {datetime.fromtimestamp(c, timezone.utc):%m-%d %H:%MZ} | {len(r)} | (< {MIN_FRAMES}: does not count) | | | | |")
            continue
        md = sum(x[0] for x in r) / len(r)
        med = lambda i: sorted(x[i] for x in r)[len(r) // 2]
        per.append(md)
        print(f"| {datetime.fromtimestamp(c, timezone.utc):%m-%d %H:%MZ} | {len(r)} | {md:+.4f} | {'yes' if md < 0 else 'no'} | {med(4):.3f} | {med(5):.3f} | {med(6):.3f} |")
    n_all = len(per)
    n = n_all if dev else (10 if 10 <= n_all < 20 else min(n_all, 20))          # the registered decisions use the FIRST 10 (or 20) settles
    per = per[:n]
    if n:
        mean = sum(per) / n
        better = sum(1 for x in per if x < 0)
        print(f"\nsettles counted {n_all}; decision sample {n}; mean per-settle dLL {mean:+.4f}; HZN better in {better} of {n}")
        if dev:
            print("DEVELOPMENT sample: seen outcomes, never confirmation (the registered test needs fresh closes).")
        elif n < 10:
            print(f"UNDECIDED: only {n} of 10 fresh settles so far.")
        elif n < 20:
            if mean >= -0.005 or better <= 5:
                print("KILL (H1 dead): mean >= -0.005 or HZN better in <= 5 of 10 (first 10 settles).")
            elif mean <= -0.015 and better >= 8:
                print("CONFIRM (H1): mean <= -0.015 and HZN better in >= 8 of 10 (first 10 settles).")
            else:
                print("UNDECIDED: extend to 20 settles.")
        else:
            if mean <= -0.010 and better >= 15:
                print("CONFIRM at 20 settles.")
            else:
                print("KILL at 20 settles.")
    else:
        print("\nno settle with >= 10 rung-frames yet")


if __name__ == "__main__":
    main()
