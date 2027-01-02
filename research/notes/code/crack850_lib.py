#!/usr/bin/env python3
"""CRACK-850 shared reader (read-only; default hold-out-excluded readers only; never holdout=only/all).

One record per (series, event) for the two AAA daily ladders at the NEWEST frame 0.5-1.5 h before the close (the
window `scripts/cell.py` and HO-FUND-005 use), from the hourly history candles (`panel.history_frames`, closing bid/ask
of the hour, size 0) and the recorded 30-minute frames (`panel.frames`, displayed size).  Each record carries:
  rows     every two-sided `greater` rung (strike, yb, ya, ybs, pay)
  C        the ladder's 50% crossing from the rung mids (linear interpolation, spreads <= 10c), dollars
  sig      implied sd from the 20% and 80% crossings / (2*0.8416), dollars
  band     the rungs the HO-FUND-005 cell takes (YES mid 10-25c, spread <= 5c): NO at the ask, net of the taker fee
  print    the settlement print (panel.prints), z = (print - C) / sig
  wprev    the wholesale perp (RBOB for gas, DIESEL for diesel) close of the last hourly candle that ENDS at least one
           hour before the entry quote, wlist the close of the last candle ending by the ladder's listing time
Every perp number is older than the quote it is paired with (the perp-clock rule of roles/_COMMON.md).
"""
import bisect
import math
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
from _common import DATA  # noqa: E402
import cell  # noqa: E402
from engine import panel  # noqa: E402

SERIES = ("KXAAAGASD", "KXDIESELD")
PERP = {"KXAAAGASD": "KXRBOBFUTURE", "KXDIESELD": "KXDIESELFUTURE"}
WINDOW = (0.5, 1.5)
BAND = (10.0, 25.0)
MAX_SPREAD = 5.0


def crossing(pts, level):
    """strike where the monotone-ised P(above) crosses `level`; pts = [(strike, p)] by strike. None when outside."""
    pts = sorted(pts)
    ps = []
    run = 1.0
    for _, p in pts:
        run = min(run, p)
        ps.append(run)
    for i in range(len(pts) - 1):
        p0, p1 = ps[i], ps[i + 1]
        if p0 >= level >= p1 and p0 > p1:
            k0, k1 = pts[i][0], pts[i + 1][0]
            return k0 + (k1 - k0) * (p0 - level) / (p0 - p1)
    return None


def ladder_stats(rows):
    pts = [(r["strike"], (r["yb"] + r["ya"]) / 2.0) for r in rows if r["ya"] - r["yb"] <= 0.10 + 1e-9]
    if len(pts) < 4:
        return None, None
    c = crossing(pts, 0.5)
    k20, k80 = crossing(pts, 0.8), crossing(pts, 0.2)
    sig = (k80 - k20) / (2 * 0.8416) if (k20 is not None and k80 is not None and k80 > k20) else None
    return c, sig


def collect_events(data=DATA):
    results = cell.binary(panel.outcomes(data))
    # strike per market id from the frames themselves
    prints = panel.prints(data)
    out = {}
    for src, frames in (("hist", panel.history_frames(data)), ("rec", panel.frames(data))):
        fr_rows = {}
        for fr in frames:
            if not fr.get("ok", True) or fr.get("ts") is None:
                continue
            ts = fr["ts"]
            per = {}
            for m in fr.get("markets") or []:
                if m.get("series") not in SERIES or (m.get("strike") or {}).get("type") != "greater":
                    continue
                close = m.get("close")
                yb, ya = m.get("yb"), m.get("ya")
                if not close or close <= ts or yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                    continue
                pay = results.get(m["id"])
                if pay is None:
                    continue
                f = m.get("fee") or []
                per.setdefault((m["series"], m["event"], close, m.get("open")), []).append(
                    {"id": m["id"], "strike": (m["strike"] or {}).get("floor"), "yb": yb, "ya": ya, "pay": pay,
                     "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0, "ybs": m.get("ybs") or 0.0})
            for (s, ev, close, opn), rows in per.items():
                h = (close - ts) / 3600.0
                if WINDOW[0] <= h <= WINDOW[1]:
                    cur = out.get((s, ev))
                    if cur is None or ts > cur["ts"]:
                        out[(s, ev)] = {"series": s, "event": ev, "ts": ts, "close": close, "open": opn, "h": h,
                                        "src": src, "rows": rows}
    for (s, ev), rec in out.items():
        rec["C"], rec["sig"] = ladder_stats(rec["rows"])
        pv = prints.get(ev)
        rec["print"] = pv["v"] if pv else None
        band = []
        for r in rec["rows"]:
            sp = round((r["ya"] - r["yb"]) * 100, 6)
            mid = (r["ya"] + r["yb"]) * 50.0
            if sp <= MAX_SPREAD + 1e-9 and BAND[0] - 1e-9 <= mid < BAND[1] - 1e-9:
                net, size, px = cell.score(r, "no")
                band.append({"strike": r["strike"], "mid": mid, "net": net, "size": size, "hit": r["pay"]})
        rec["band"] = band
        rec["day"] = cell.day_of(rec["close"])
    return out


def perp_closes(data=DATA):
    pc = panel.perp_candles(data)
    res = {}
    for t, rows in pc.items():
        rows = sorted(rows, key=lambda r: r[0])
        res[t] = ([r[0] for r in rows], [r[4] for r in rows])
    return res


def perp_at(pcl, ticker, ts_max):
    """close of the last candle whose END is <= ts_max, with its end time; (None, None) when none."""
    ends, closes = pcl.get(ticker, ([], []))
    i = bisect.bisect_right(ends, ts_max) - 1
    if i < 0:
        return None, None
    return closes[i], ends[i]


def tstat(v):
    n = len(v)
    if n < 3:
        return None
    sd = statistics.stdev(v)
    return statistics.fmean(v) / (sd / math.sqrt(n)) if sd > 0 else None
