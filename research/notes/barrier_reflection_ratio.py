#!/usr/bin/env python3
"""Descriptive only: ratio of a path market's mid to the same-date terminal ladder's implied P (reflection signal ~ 2x).
No outcomes are used; this does NOT test the signal, it shows where the market sits relative to 2x.
Terminal P(>K) = linear interpolation of two-sided mids between the two rungs bracketing K (both spread <= 10c), per frame.
Usage: python3 research/notes/barrier_reflection_ratio.py"""
import glob, gzip, json, os, statistics, re, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PAIRS = [  # (path series, terminal event prefix/series list, label)
    ("KXAAAGASMAXM", ["KXAAAGASM"], "AAA Dec max vs Dec31 ladder"),
    ("KXAAAGASMINM", ["KXAAAGASM"], "AAA Dec min vs Dec31 ladder"),
    ("KXGOLDHIGHM", ["KXGOLDMON"], "gold HIGHM vs MON"), ("KXGOLDLOWM", ["KXGOLDMON"], "gold LOWM vs MON"),
    ("KXBRENTHIGHM", ["KXBRENTMON"], "Brent HIGHM vs MON"), ("KXNATGASHIGHM", ["KXNATGASMON"], "natgas HIGHM vs MON"),
    ("KXCOPPERLOWM", ["KXCOPPERMON"], "copper LOWM vs MON"), ("KXDIESELMINY", ["KXDIESELYE"], "diesel MINY vs YE"),
    ("KXDIESELMAXY", ["KXDIESELYE"], "diesel MAXY vs YE"),
]
def mid(m):
    return None if m.get("yb") is None or m.get("ya") is None else (m["yb"] + m["ya"]) / 2, (None if m.get("yb") is None or m.get("ya") is None else m["ya"] - m["yb"])
out = {}
for fp in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    d = json.load(gzip.open(fp))
    for ps, ts, label in PAIRS:
        term = []
        for m in d["markets"]:
            if m["series"] in ts and m.get("strike") and m["strike"]["type"] == "greater":
                md, sp = mid(m)
                if md is not None and sp <= 0.10 and m.get("yb") > 0:
                    term.append((m["strike"]["floor"], md))
        term.sort()
        for m in d["markets"]:
            if m["series"] != ps or not m.get("strike"):
                continue
            md, sp = mid(m)
            if md is None or sp > 0.15:
                continue
            lo_side = m["strike"]["type"] == "less"
            K = m["strike"]["cap"] if lo_side else m["strike"]["floor"]
            br = [(k, p) for k, p in term]
            below = [x for x in br if x[0] <= K]; above = [x for x in br if x[0] >= K]
            if not below or not above:
                continue
            (k0, p0), (k1, p1) = below[-1], above[0]
            pt = p0 if k1 == k0 else p0 + (p1 - p0) * (K - k0) / (k1 - k0)
            pt = (1 - pt) if lo_side else pt
            if pt < 0.01 or pt > 0.6:   # skip tails that are one tick, and in-the-money rungs where touch ~ 1
                continue
            out.setdefault(label, []).append((md / pt, md, pt, K))
print("%-34s %6s %8s %8s %8s   (path mid / terminal-implied P; reflection ~2.0, discrete daily monitoring < 2)" % ("pair", "n", "median", "p25", "p75"))
for label, v in out.items():
    r = sorted(x[0] for x in v)
    q = lambda f: r[min(len(r) - 1, int(f * len(r)))]
    print("%-34s %6d %8.2f %8.2f %8.2f   distinct strikes %d" % (label, len(r), statistics.median(r), q(.25), q(.75), len({x[3] for x in v})))
