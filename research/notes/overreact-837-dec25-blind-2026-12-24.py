"""Blind re-implementation: centre/sd of KXAAAGASD / KXDIESELD 26DEC25 ladders. Run: python3 -I <this file>."""
import glob
import gzip
import json
import os
from datetime import datetime, timezone
from statistics import NormalDist

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SERIES = ("KXAAAGASD", "KXDIESELD")
SUFFIX = "26DEC25"


def load_frames():
    """(series, event) -> list of (ts, [markets]), sorted by ts."""
    events = {}
    for path in glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz")):
        with gzip.open(path, "rt") as f:
            snap = json.load(f)
        here = {}
        for m in snap["markets"]:
            if m.get("series") in SERIES and str(m.get("event", "")).endswith(SUFFIX):
                here.setdefault((m["series"], m["event"]), []).append(m)
        for key, ms in here.items():
            events.setdefault(key, []).append((snap["ts"], ms))
    for frames in events.values():
        frames.sort(key=lambda fr: fr[0])
    return events


def fit(frames, max_spread):
    """First frame (>= 9h before close) with >= 3 usable rungs -> OLS of strike on z."""
    for ts, ms in frames:
        quoted = [m for m in ms if m.get("yb") is not None and m.get("ya") is not None]
        if not quoted:
            continue
        if min(m["close"] for m in quoted) - ts < 9 * 3600:
            break
        pts = []
        for m in quoted:
            mid = (m["yb"] + m["ya"]) / 2
            if 0.04 < mid < 0.96 and m["ya"] - m["yb"] <= max_spread:
                pts.append((NormalDist().inv_cdf(1 - mid), m["strike"]["floor"]))
        if len(pts) < 3:
            continue
        n = len(pts)
        mx = sum(x for x, _ in pts) / n
        my = sum(y for _, y in pts) / n
        sxx = sum((x - mx) ** 2 for x, _ in pts)
        if sxx == 0:
            continue
        b = sum((x - mx) * (y - my) for x, y in pts) / sxx
        a = my - b * mx
        close = min(m["close"] for m in quoted)
        return ts, (close - ts) / 3600, a * 100, b * 100, n
    return None


def main():
    events = load_frames()
    with open(os.path.join(ROOT, "data", "meta", "settled.json")) as f:
        settled = json.load(f)
    for label, max_spread in (("strict", 0.04), ("tolerant", 0.04 + 1e-9)):
        print(f"== {label} (spread <= {'0.04' if label == 'strict' else '0.04 + 1e-9'}) ==")
        for series, event in sorted(events):
            r = fit(events[(series, event)], max_spread)
            if r is None:
                print(f"{series} {event}: NO FIT")
                continue
            ts, lead, centre, sd, n = r
            hhmm = datetime.fromtimestamp(ts, timezone.utc).strftime("%H:%M")
            print(f"{series} {event}: frame {hhmm} UTC, lead {lead:.1f} h, "
                  f"centre {centre:.2f}c, sd {sd:.2f}c, rungs {n}")
    print("== settled.json keys per event ==")
    for series, event in sorted(events):
        prefix = "K:" + event + "-"
        print(f"{series} {event}: {sum(k.startswith(prefix) for k in settled)}")


if __name__ == "__main__":
    main()
