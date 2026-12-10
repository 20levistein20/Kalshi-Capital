#!/usr/bin/env python3
"""Does the KXNBA1H / KXNBA1Q pre-tip mid track an independent fair from the KXNBAGAME line? (read-only on data/)

    python3 pods/P2/research/nba1h_fair_check.py

Fair (a priori, not fitted): a half's margin has ~half the game's mean and ~1/sqrt(2) of its sd, so
z_1H = z_game / sqrt(2); a quarter z_1Q = z_game / 2. Ties make both sides NO: assumed tie rate 3% (half), 6% (quarter).
  fair_1H = 0.97 * Phi(Phi^-1(p_game) / sqrt(2)),  fair_1Q = 0.94 * Phi(Phi^-1(p_game) / 2)
p_game = KXNBAGAME mid for the same team, only when that book is <= 2c wide. Pre-tip only: exp - t >= 4 h
(tip ~ exp - 3 h, pods/P2/NOTES.md 12-09 06:48). Prints mid - fair by the 1H book's spread.
"""
import glob
import gzip
import json
import os
import statistics as st
from statistics import NormalDist

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
N = NormalDist()


def mid(m):
    return (m["yb"] + m["ya"]) / 2 if m and m.get("yb") is not None and m.get("ya") is not None else None


def main():
    snaps = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        with gzip.open(f, "rt") as fh:
            d = json.load(fh)
        snaps.append((d["ts"], {m["id"]: m for m in d["markets"]}))
    for ser, scale, keep in (("KXNBA1H", 2 ** -0.5, 0.97), ("KXNBA1Q", 0.5, 0.94)):
        rows = []
        for t, s in snaps:
            for i, m in s.items():
                if m.get("series") != ser:
                    continue
                g = s.get(i.replace(ser, "KXNBAGAME"))
                pg, p = mid(g), mid(m)
                if pg is None or p is None or (g["ya"] - g["yb"]) > 0.02 + 1e-9:
                    continue
                if ((m.get("exp") or 0) - t) / 3600 < 4:
                    continue
                pg = min(max(pg, 0.02), 0.98)
                fair = keep * N.cdf(N.inv_cdf(pg) * scale)
                rows.append((m["ya"] - m["yb"], p - fair, m["yb"] - fair, m["ya"] - fair, m.get("event")))
        for lo, hi in ((0, 0.03), (0.03, 0.08), (0.08, 1.01)):
            R = [r for r in rows if lo <= r[0] < hi]
            if not R:
                continue
            print(f"{ser} spread {lo:.2f}-{hi:.2f}: obs {len(R)} events {len({r[4] for r in R})}  "
                  f"mid-fair mean {st.mean(r[1] for r in R):+.3f} median {st.median(r[1] for r in R):+.3f} "
                  f"MAD {st.median(abs(r[1]) for r in R):.3f}  bid<fair {sum(r[2] < 0 for r in R) / len(R):.0%} "
                  f"ask>fair {sum(r[3] > 0 for r in R) / len(R):.0%}")


if __name__ == "__main__":
    main()
