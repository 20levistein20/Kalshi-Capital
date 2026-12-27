#!/usr/bin/env python3
"""P1 Crude: the dated gates of pods/P1/desk/gate-calendar-2026-12-26.md as ONE read-only command.

    python3 -I pods/P1/desk/gates.py            # status of every gate: NOT YET, or the pre-registered readout
    python3 -I pods/P1/desk/gates.py --asof TS  # pretend it is unix TS (dry run on a past analogue)

Pre-registered (this file, written 2026-12-27 ~09:45Z before any gate had fired; nothing here is tuned later):
  G1 reopen gap   gap_bp = 1e4*(open of the first perp candle after the 12-24 close / close of the last candle before - 1)
                  for the WTI and Brent perps, printed beside the five earlier weekend gaps (same definition). n = 1.
  G2 close scoring  for a settled ladder event and each horizon h in (24, 8, 4) h: last recorded frame at >= h before the
                  close; V1 ladder = mid of rungs with spread <= 0.10, monotone (running max from the high strike);
                  median, sigma_IQR = (q3-q1)/1.349; u = F(print) by linear interpolation on that ladder; |print-median|/sigma.
                  Events: KXBRENTD-26DEC2817 (12-28 22:00Z), KXWTI-26DEC2818 (12-28 23:30Z), KXBRENTD-26DEC3117 + KXBRENTMON-26DEC3117
                  (12-31 22:00Z), KXWTIDIRY-26DEC31H1430 (12-31 19:30Z). One event is n = 1: no claim, no seat.
  G3 Brent roll   mean (Brent perp ref - Brent daily ladder median) on frames in the last 24 h before 12-30 22:00Z vs the five
                  days before it: the -0.52 constant-roll offset either survives or it does not. Descriptive only.
  The seat bar in gate-calendar-2026-12-26.md is unchanged by anything this prints.
"""
import json, sys, time
sys.path.insert(0, ".")
import numpy as np
from engine import panel

D = "data"
NOW = time.time()
if "--asof" in sys.argv:
    NOW = float(sys.argv[sys.argv.index("--asof") + 1])
HOUR = 3600.0
LAST_CLOSE = 1798138800.0 - 0   # 12-24 19:00Z = end of the last candle before the holiday closure (checked in G1)


def day(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def ladder(frame, pref):
    rows = []
    for x in frame["markets"]:
        if x["id"].startswith("K:" + pref + "-") and x.get("yb") is not None and x.get("ya") is not None \
                and (x.get("strike") or {}).get("type") == "greater" and x["ya"] - x["yb"] <= 0.10:
            rows.append((x["strike"]["floor"], (x["yb"] + x["ya"]) / 2, x["close"]))
    rows.sort()
    if len(rows) < 4:
        return None
    K = np.array([r[0] for r in rows]); P = np.array([r[1] for r in rows])
    P = np.maximum.accumulate(P[::-1])[::-1]
    return K, P, rows[0][2]


def q(K, P, p):
    return float(np.interp(-p, -P, K)) if P.min() <= p <= P.max() else float("nan")


def cdf(K, P, v):          # F(v) = 1 - P(>v)
    if v <= K[0]:
        return float("nan")
    if v >= K[-1]:
        return float("nan")
    return 1.0 - float(np.interp(v, K, P))


def g1():
    print("== G1 reopen gap (WTI / Brent perps) ==")
    c = panel.perp_candles(D)
    for t in ("KXWTIFUTURE", "KXBRENTFUTURE"):
        rows = [r for r in c.get(t, []) if r[0] <= NOW]
        gaps = []
        for a, b in zip(rows, rows[1:]):
            if b[0] - a[0] >= 24 * HOUR:           # a break of >= 24 h between hourly candle ends
                gaps.append((b[0] - a[0], 1e4 * (b[1] / a[4] - 1), a[0], b[0]))
        if not gaps:
            print(f"  {t}: no break found"); continue
        last = gaps[-1]
        post = last[3] > LAST_CLOSE
        print(f"  {t}: {len(gaps)} breaks >=24h; last break {day(last[2])} -> {day(last[3])} ({last[0]/HOUR:.0f} h) gap {last[1]:+.1f} bp"
              f"{'  <- THE HOLIDAY REOPEN' if post else '  (not yet the holiday reopen: perps still closed)'}")
        print("    earlier weekend gaps bp: " + " ".join(f"{g[1]:+.0f}" for g in gaps[:-1][-6:]))


def g2():
    print("== G2 close scoring (V1 ladder at >=24/8/4 h before the close; n = 1 per event) ==")
    pr = panel.prints(D)
    events = [("KXBRENTD-26DEC2817", "KXBRENTD-26DEC28"), ("KXWTI-26DEC2818", "KXWTI-26DEC28"),
              ("KXBRENTD-26DEC3117", "KXBRENTD-26DEC31"), ("KXBRENTMON-26DEC3117", "KXBRENTMON-26DEC31"),
              ("KXWTIDIRY-26DEC31H1430", "KXWTIDIRY-26DEC31")]
    if "--events" in sys.argv:       # dry run on settled events: --events KXBRENTD-26DEC2417,KXWTI-26DEC2418
        events = [(e, None) for e in sys.argv[sys.argv.index("--events") + 1].split(",")]
    frames_cache = {}
    for ev, _pref in events:
        rec = pr.get("K:" + ev)
        if rec is None:
            print(f"  {ev}: NOT YET (no settlement print on file)"); continue
        v, close = rec["v"], rec["close"]
        if close > NOW:
            print(f"  {ev}: NOT YET"); continue
        if ev not in frames_cache:
            frames_cache[ev] = list(panel.frames(D, start=close - 3 * 86400, end=close))
        fs = frames_cache[ev]
        print(f"  {ev}: print {v}  close {day(close)} {time.strftime('%H:%MZ', time.gmtime(close))}")
        for h in (24, 8, 4):
            cand = [(f, ladder(f, ev)) for f in fs if f["ts"] <= close - h * HOUR]
            cand = [(f, L) for f, L in cand if L is not None]
            if not cand:
                print(f"    h>={h}: no frame with a V1 ladder"); continue
            f, (K, P, _) = cand[-1]
            med, q1, q3 = q(K, P, 0.5), q(K, P, 0.75), q(K, P, 0.25)
            sg = (q3 - q1) / 1.349
            print(f"    h>={h} (frame {(close - f['ts'])/HOUR:.1f} h before): median {med:.2f} sigma_IQR {sg:.3f}  "
                  f"u {cdf(K, P, v):.3f}  |print-median|/sigma {abs(v - med) / sg:.2f}")


def g3():
    print("== G3 Brent roll (12-30 22:00Z) ==")
    if NOW < 1798754400.0 + 3600:   # 12-31 22:00Z settle (+1 h): the day the roll has finished
        print("  NOT YET (read after the 12-31 22:00Z settle)")
    else:
        print("  READ: compare ref - ladder median over the 24 h before 12-30 22:00Z with the five days before, using frames() and "
              "ladder(); the offset constant -0.52 either holds or does not. Descriptive only.")


if __name__ == "__main__":
    print(f"P1 gates, as of {time.strftime('%Y-%m-%d %H:%MZ', time.gmtime(NOW))}")
    g1(); g2(); g3()
