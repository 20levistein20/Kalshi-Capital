"""Blind check of the implied calendar spread of three daily ladders vs their perps (research, read-only).
Frames, rung filter and probit fit are copied from p8-session-basis-log-2026-12-24.py.
Model: perp ref = (1-w) F1 + w F2, w = clip((t+30d - E1)/(E2 - E1), 0, 1), E1/E2 at 00:00:00 UTC.
Usage: python3 -I research/notes/p8-roll-blindcheck-2026-12-24.py
"""
import datetime as dt, glob, gzip, json, math, os, re, statistics as st, warnings
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)
MID_LO, MID_HI, MAX_SPREAD, MIN_RUNGS = 0.03, 0.97, 0.05, 5
U = lambda y, m, d: dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp()
# series: perp, E1, E2, which leg the ladder sits on
SER = {"KXBRENTD": ("KXBRENTFUTURE", U(2026, 12, 30), U(2027, 1, 29), 2),
       "KXNATGASD": ("KXHHGASFUTURE", U(2026, 12, 29), U(2027, 1, 27), 2),
       "KXWTI": ("KXWTIFUTURE", U(2027, 1, 20), U(2027, 2, 22), 1)}
START, END = U(2026, 12, 21), U(2026, 12, 25)

def rungs(ms, ev):
    out = []
    for m in ms:
        if m["event"] != ev or not m.get("strike") or m["strike"]["type"] != "greater": continue
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or yb <= 0 or ya <= 0 or ya < yb: continue
        mid = (yb + ya) / 2
        if MID_LO - 1e-9 <= mid <= MID_HI + 1e-9 and ya - yb <= MAX_SPREAD + 1e-9:
            out.append((float(m["strike"]["floor"]), mid))
    return sorted(out)

def fit(rs):
    K = np.array([r[0] for r in rs]); y = np.array([r[1] for r in rs])
    span = max(K.max() - K.min(), 1e-9); best = None
    for cc in (0.5 * (K.max() + K.min()), K.min(), K.max()):
        for ww in (0.15, 0.5, 1.5):
            try:
                r = least_squares(lambda p: norm.cdf((p[0] - K) / math.exp(p[1])) - y, [cc, math.log(ww * span)],
                                  bounds=([K.min() - 5 * span, math.log(span * 1e-3)], [K.max() + 5 * span, math.log(span * 20)]),
                                  x_scale=[span, 1.0])
            except Exception: continue
            if best is None or r.cost < best.cost - 1e-15: best = r
    return float(best.x[0]), math.exp(best.x[1]), math.sqrt(2 * best.cost / len(K)) * 100

def evdate(ev):
    return ev.split("-")[1][:7]

RULES = json.load(open(D("meta", "rules.json")))
def month(ev):
    for k, v in RULES.items():
        if k.startswith(ev + "-"):
            m = re.search(r"\(([A-Za-z]+ \d{4}) contract\)", str(v)); return m.group(1) if m else "?"
    return "n/a"

rows, dropped, events = [], {s: 0 for s in SER}, {}
for fn in sorted(glob.glob(D("snaps", "*", "*.json.gz"))):
    d = json.load(gzip.open(fn)); ts = float(d["ts"])
    if not START <= ts < END: continue
    tag = dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%y%b%d").upper()
    perps = {p["ticker"]: p for p in d["perps"].values()}
    for s, (pt, e1, e2, leg) in SER.items():
        p = perps.get(pt)
        if not p or not p.get("open"): continue
        for ev in sorted({m["event"] for m in d["markets"] if m["series"] == s and evdate(m["event"]) == tag}):
            rs = rungs(d["markets"], ev)
            if len(rs) < MIN_RUNGS: continue
            c = fit(rs)[0]
            b = c - p["ref"] / p["cs"]
            w = min(max((ts + 30 * 86400 - e1) / (e2 - e1), 0.0), 1.0)
            if s == "KXWTI" and w <= 0.02:
                dropped[s] += 1; continue
            S = b / w if leg == 1 else -b / (1 - w)
            day = dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d")
            events.setdefault((s, day), set()).add(ev)
            rows.append((s, day, ts, b, w, S))

print("series     day    n  med_basis    med_w  med_impl_S  sd_impl_S  event(s) [rules month]")
for s in SER:
    for day in ("12-21", "12-22", "12-23", "12-24"):
        R = [r for r in rows if r[0] == s and r[1] == day]
        if not R:
            print(f"{s:10s} {day}  0          -        -           -          -"); continue
        evs = ", ".join(f"{e.split(':')[-1]} [{month(e)}]" for e in sorted(events[(s, day)]))
        print(f"{s:10s} {day} {len(R):2d} {st.median(r[3] for r in R):+10.4f} {st.median(r[4] for r in R):8.4f} "
              f"{st.median(r[5] for r in R):+11.4f} {st.pstdev([r[5] for r in R]):10.4f}  {evs}")
print(f"\nsd = population sd. KXWTI frames dropped for w <= 0.02: {dropped['KXWTI']}")
