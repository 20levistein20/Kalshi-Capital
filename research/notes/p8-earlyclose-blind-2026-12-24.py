#!/usr/bin/env python3
"""Blind re-implementation of the 2026-12-24 ladder fit (desk P8). Reads data/ only."""
import glob
import gzip
import json
import math
import os
from datetime import datetime, timezone
from statistics import NormalDist

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
EVENTS = [
    ("K:KXBRENTD-26DEC2417", "P:KXBRENTFUTURE", 100, "$/bbl"),
    ("K:KXNATGASD-26DEC2417", "P:KXHHGASFUTURE", 10, "$/MMBtu"),
    ("K:KXWTI-26DEC2418", "P:KXWTIFUTURE", 100, "$/bbl"),
]
CUT = datetime(2026, 12, 24, 12, 0, tzinfo=timezone.utc).timestamp()
ND = NormalDist()


def num(x):
    return None if x is None else float(x)


def hm(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%H:%M:%S")


def fit(pts):
    """OLS of K on z = Phi^-1(1 - mid): K = c + s*z. pts = [(K, mid)]."""
    z = [ND.inv_cdf(1.0 - m) for _, m in pts]
    k = [p[0] for p in pts]
    n = len(pts)
    zb, kb = math.fsum(z) / n, math.fsum(k) / n
    sxx = math.fsum((a - zb) ** 2 for a in z)
    if sxx == 0:
        return None
    s = math.fsum((a - zb) * (b - kb) for a, b in zip(z, k)) / sxx
    c = kb - s * zb
    if s <= 0:
        return c, s, None
    rms = math.sqrt(math.fsum((m - (1.0 - ND.cdf((K - c) / s))) ** 2 for K, m in pts) / n)
    return c, s, rms


def main():
    frames = []
    for path in glob.glob(os.path.join(ROOT, "data", "snaps", "2026-12-24", "*.json.gz")):
        with gzip.open(path, "rt") as fh:
            d = json.load(fh)
        if d["ts"] >= CUT:
            frames.append((d["ts"], os.path.basename(path), d))
    frames.sort(key=lambda f: (f[0], f[1]))
    print(f"frames at/after 12:00:00 UTC: {len(frames)}")
    notes = []
    for event, perp_id, mult, unit in EVENTS:
        print(f"\n## {event}  (perp {perp_id} ref x{mult} = {unit})")
        print(f"{'time_utc':8} {'n':>3} {'c':>11} {'s':>10} {'rms':>8} {'perp':>8} {'perp_open':>9} "
              f"{'close_unix':>11} {'pinned':>6}  strikes_used")
        for ts, name, d in frames:
            rungs = []
            closes = set()
            for m in d["markets"]:
                if m.get("event") != event:
                    continue
                K = float(m["id"].rsplit("-T", 1)[1])
                rungs.append((K, num(m.get("yb")), num(m.get("ya"))))
                closes.add(m.get("close"))
            rungs.sort(key=lambda r: r[0])
            if len({r[0] for r in rungs}) != len(rungs):
                notes.append(f"{hm(ts)} {event}: duplicate strikes")
            kept = []
            for K, b, a in rungs:
                if b is None or a is None:
                    continue
                if a < b - 1e-9:
                    notes.append(f"{hm(ts)} {event} T{K:g}: crossed yb={b} ya={a}")
                # round to 6 dp so that the boundary tests are exact in cents
                mid, spr = round((a + b) / 2, 6), round(a - b, 6)
                if 0.03 < mid < 0.97 and spr <= 0.05:
                    kept.append((K, mid))
            res = fit(kept) if len(kept) >= 3 else None
            pinned = not kept and any(
                lo[1] is not None and lo[1] >= 0.97 - 1e-9
                and ((hi[2] is not None and hi[2] <= 0.03 + 1e-9) or not hi[1])
                for lo, hi in zip(rungs, rungs[1:]))
            p = d.get("perps", {}).get(perp_id) or {}
            level = f"{p['ref'] * mult:.4f}" if p.get("ref") is not None else "NA"
            close = ",".join(str(int(x)) if x is not None else "NA" for x in sorted(closes, key=str)) or "NA"
            if res:
                c, s, rms = res
                cs, ss = f"{c:.5f}", f"{s:.5f}"
                rs = "NA" if rms is None else f"{rms:.5f}"
            else:
                cs = ss = rs = "-"
            used = " ".join(f"{K:g}:{m:g}" for K, m in kept)
            print(f"{hm(ts):8} {len(kept):>3} {cs:>11} {ss:>10} {rs:>8} {level:>8} {str(p.get('open')):>9} "
                  f"{close:>11} {str(pinned):>6}  {used}")
            if not rungs:
                notes.append(f"{hm(ts)} {event}: no markets in frame")
            if d.get("ok") is not True:
                notes.append(f"{hm(ts)}: frame ok={d.get('ok')}")
    print("\n## data notes")
    for n in dict.fromkeys(notes):
        print(n)
    if not notes:
        print("none (no crossed quotes, duplicate strikes, empty events or ok!=true frames)")


if __name__ == "__main__":
    main()
