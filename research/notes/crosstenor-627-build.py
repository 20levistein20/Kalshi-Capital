#!/usr/bin/env python3
"""CROSSTENOR-627 step 1 (OUTCOME-BLIND): build the table of (event, hourly frame) ladder fits against the perp level.

Read-only on data/. No result, print or payout is read here; the test script joins them afterwards.

For every event of the perp-linked daily and weekly ladders (KXGOLDD/W, KXSILVERD/W, KXCOPPERD/W, KXBRENTD/W, KXWTI (daily),
KXNATGASD/W) and every frame (history frames = Kalshi's hourly candles: yb/ya are the CLOSING best bid/ask of that hour,
sizes 0; recorded frames = the engine's own, 30-minute, with sizes) between 0 and HMAX hours before the close:
  * ladder points = 'greater' rungs with a two-sided quote (spread <= 0.06) and mid in (0.02, 0.98); probit-linear OLS
    z = Phi^-1(mid) = a + b*K (b < 0), centre c = -a/b, sd = -1/b; >= 4 points (so a leave-one-out fit has 3).
  * perp level = hourly candle CLOSE ending at the frame's timestamp / contract size cs (history frames; the perp candle
    and the ladder candle end on the same hour); recorded frames use the perp's own `ref` in the frame (no candle needed).
    A frame with no candle for that hour has no perp quote and is dropped.
  * x = (perp - c) / sd, the perp-minus-ladder-centre gap in the ladder's own standard deviations.
Output: JSON rows, plus the rungs of the frame (K, yb, ya) so the test can score a rung with a leave-one-out fit.
"""
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "research/notes/crosstenor-627-table.json"
SERIES = {"KXGOLDD": ("KXGOLDPERP", "D"), "KXGOLDW": ("KXGOLDPERP", "W"),
          "KXSILVERD": ("KXSILVERPERP", "D"), "KXSILVERW": ("KXSILVERPERP", "W"),
          "KXCOPPERD": ("KXCOPPERPERP", "D"), "KXCOPPERW": ("KXCOPPERPERP", "W"),
          "KXBRENTD": ("KXBRENTFUTURE", "D"), "KXBRENTW": ("KXBRENTFUTURE", "W"),
          "KXWTI": ("KXWTIFUTURE", "D"),
          "KXNATGASD": ("KXHHGASFUTURE", "D"), "KXNATGASW": ("KXHHGASFUTURE", "W")}
HMAX = {"D": 30.0, "W": 100.0}
CS = {"KXGOLDPERP": 0.001, "KXSILVERPERP": 0.1, "KXCOPPERPERP": 1.0, "KXBRENTFUTURE": 0.01,
      "KXWTIFUTURE": 0.01, "KXHHGASFUTURE": 0.1}     # contract sizes read from the last recorded frame's perps dict
SQ2 = math.sqrt(2.0)


def Phi(x):
    return 0.5 * (1 + math.erf(x / SQ2))


def inv(p):
    lo, hi = -9.0, 9.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if Phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def ols(pts):
    n = len(pts)
    xm = math.fsum(x for x, _ in pts) / n
    ym = math.fsum(y for _, y in pts) / n
    sxx = math.fsum((x - xm) ** 2 for x, _ in pts)
    if sxx < 1e-12:
        return None
    b = math.fsum((x - xm) * (y - ym) for x, y in pts) / sxx
    return ym - b * xm, b


def fit_rungs(rungs):
    """rungs: [(K, yb, ya)] -> (c, sd, n) or None."""
    pts = []
    for K, yb, ya in rungs:
        if yb is None or ya is None or not 0.0 < yb < ya < 1.0 or ya - yb > 0.06 + 1e-9:
            continue
        m = (yb + ya) / 2
        if 0.02 < m < 0.98:
            pts.append((K, inv(m)))
    if len(pts) < 4:
        return None
    f = ols(pts)
    if not f or f[1] >= 0:
        return None
    a, b = f
    return -a / b, -1.0 / b, len(pts)


def main():
    cand = panel.perp_candles(DATA)
    close_at = {t: {int(r[0]): r[4] for r in rows} for t, rows in cand.items()}
    rows = []
    evmeta = {}
    seen_frames = 0

    def eat(fr, src):
        nonlocal seen_frames
        if not fr.get("ok"):
            return
        ts = float(fr["ts"])
        seen_frames += 1
        byev = {}
        for m in fr.get("markets") or []:
            s = m.get("series")
            if s not in SERIES:
                continue
            st = m.get("strike") or {}
            if st.get("type") != "greater" or st.get("floor") is None:
                continue
            close = m.get("close")
            if close is None or ts >= close:
                continue
            tenor = SERIES[s][1]
            h = (close - ts) / 3600.0
            if h > HMAX[tenor]:
                continue
            byev.setdefault(m["event"], []).append((st["floor"], m.get("yb"), m.get("ya"), m.get("ybs"), m.get("yas"), s, close, m["id"]))
        for ev, rg in byev.items():
            s, close = rg[0][5], rg[0][6]
            ptk, tenor = SERIES[s]
            fit = fit_rungs([(k, yb, ya) for k, yb, ya, _, _, _, _, _ in rg])
            if not fit:
                continue
            if src == "candles":
                px = close_at.get(ptk, {}).get(int(ts))
                if px is None:
                    continue
                perp = px / CS[ptk]
            else:
                p = (fr.get("perps") or {}).get("P:" + ptk)
                if not p or not p.get("ref") or not p.get("cs"):
                    continue
                perp = p["ref"] / p["cs"]
            c, sd, n = fit
            evmeta[ev] = (s, tenor, close)
            rows.append({"ev": ev, "s": s, "t": tenor, "src": src, "ts": ts, "h": (close - ts) / 3600.0, "c": c, "sd": sd,
                         "n": n, "perp": perp, "close": close,
                         "rungs": [[k, yb, ya, ybs, yas, mid_] for k, yb, ya, ybs, yas, _, _, mid_ in rg]})

    for fr in panel.history_frames(DATA):
        eat(fr, "candles")
    for fr in panel.frames(DATA):
        eat(fr, "recorded")
    OUT.write_text(json.dumps(rows))
    print("frames read", seen_frames, "rows", len(rows), "events", len(evmeta))
    by = {}
    for r in rows:
        by.setdefault((r["s"], r["src"]), set()).add(r["ev"])
    for k in sorted(by):
        print(k, len(by[k]), "events")


if __name__ == "__main__":
    main()
