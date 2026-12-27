#!/usr/bin/env python3 -I
"""STRUCTURE ONLY (written before the prereg of p3-quiet-day-2026-12-27). Counts events that pass the quote-based
eligibility of the study. It reads NO outcome value: panel.prints is used for the KEYS only (does a settlement print
exist for the event), no result of any rung is read, and no Q, centre, sd, z or net is printed. Run from the repo root:
python3 -I research/notes/p3-quiet-day-2026-12-27.structure.py"""
import sys, collections, pathlib, time
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel
D = str(ROOT / "data")
have_print = set(panel.prints(D))          # keys only

def qs(pts, q):
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= q >= p1 and p0 > p1:
            return k0 + (k1 - k0) * (p0 - q) / (p0 - p1)
    return None

def fit(rows):
    pts = sorted((r["k"], (r["yb"] + r["ya"]) / 2) for r in rows if round((r["ya"] - r["yb"]) * 100, 6) <= 5.0 + 1e-9)
    out, lo = [], 1.0
    for k, p in pts:
        lo = min(lo, p); out.append((k, lo))
    if len(out) < 5:
        return None
    med = qs(out, .5)
    if med is None:
        return None
    a, b = qs(out, .75), qs(out, .25)
    return med, ((b - a) / 1.349 if a is not None and b is not None and b > a else None)

def collect(frames):
    ev = collections.defaultdict(list)
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]; per = collections.defaultdict(list); cl = {}
        for m in fr.get("markets") or []:
            if m.get("series") != "KXNATGASD":
                continue
            c = m.get("close")
            if not c or c <= ts:
                continue
            s = m.get("strike") or {}
            if s.get("type") != "greater":
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0 < yb < ya < 1:
                continue
            per[m["event"]].append({"k": s["floor"], "yb": yb, "ya": ya}); cl[m["event"]] = c
        for e, rows in per.items():
            ev[e].append(((cl[e] - ts) / 3600.0, ts, rows, cl[e]))
    return ev

hist = collect(panel.history_frames(D)); rec = collect(panel.frames(D))
print("KXNATGASD events with a two-sided 'greater' rung in a frame: history", len(hist), "recorded", len(rec), "in both", len(set(hist) & set(rec)))
src = dict(rec); src.update(hist)          # history wins for an event in both sources

def pick(fl, k, tol=0.3):
    c = [f for f in fl if abs(f[0] - k) <= tol]
    return min(c, key=lambda f: abs(f[0] - k)) if c else None

cnt = collections.Counter(); days = set(); cell_ev = 0; cell_days = set()
for e, fl in src.items():
    if e not in have_print:
        cnt["no settlement print (excluded)"] += 1; continue
    cnt["has a settlement print"] += 1
    f1 = [f for f in fl if 0.5 <= f[0] <= 1.5]
    if not f1:
        cnt["no frame 0.5-1.5 h before the close"] += 1; continue
    f1 = max(f1, key=lambda f: f[1]); F1 = fit(f1[2])
    if F1 is None or F1[1] is None:
        cnt["no centre or no sd at the ~1 h frame"] += 1; continue
    cnt["centre and sd at ~1 h (z1 possible)"] += 1
    fr = {k: pick(fl, k) for k in (6, 5, 4, 3, 2)}
    F2 = fit(fr[2][2]) if fr[2] else None
    if F2 is None or F2[1] is None:
        cnt["no centre or no sd at the ~2 h frame"] += 1; continue
    cs = {k: (fit(fr[k][2]) if fr[k] else None) for k in fr}
    n = sum(1 for a, b in ((6, 5), (5, 4), (4, 3), (3, 2)) if cs[a] is not None and cs[b] is not None)
    cnt[f"hourly centre changes available = {n}"] += 1
    if n < 3:
        continue
    cnt["TEST-1 SAMPLE (Q and z1 both defined)"] += 1
    d = time.strftime("%Y-%m-%d", time.gmtime(f1[3])); days.add(d)
    if any(0.10 - 1e-9 <= (r["yb"] + r["ya"]) / 2 < 0.25 - 1e-9 and round((r["ya"] - r["yb"]) * 100, 6) <= 5 + 1e-9 for r in f1[2]):
        cell_ev += 1; cell_days.add(d)
for k, v in sorted(cnt.items()):
    print(f"  {k}: {v}")
print("test-1 sample events", cnt["TEST-1 SAMPLE (Q and z1 both defined)"], "distinct close days", len(days))
print("of them with at least one P3-03 cell rung (YES mid 10-25c, spread <= 5c) at the ~1 h frame: events", cell_ev, "close days", len(cell_days))
