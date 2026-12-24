"""P8 session basis log (2026-12-24, research, read-only): daily-ladder centre minus perp ref/cs, SAME frame.
Answers the 12-24 trader requests 1 (WTI) and 2 (gold), all six ladders. Reads data/snaps and data/meta/rules.json only;
writes nothing, no network. Fit rules copied from p8-basis-audit-2026-12-22.py (fixed there before results).
Usage: python3 -I research/notes/p8-session-basis-log-2026-12-24.py
"""
import datetime as dt, glob, gzip, json, math, os, re, statistics as st, sys, warnings
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)
SER = {"KXBRENTD": "KXBRENTFUTURE", "KXWTI": "KXWTIFUTURE", "KXGOLDD": "KXGOLDPERP",
       "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE"}
MID_LO, MID_HI, MAX_SPREAD, MIN_RUNGS = 0.03, 0.97, 0.05, 5
TOL = {"KXWTI": 0.40, "KXGOLDD": 5.0}  # trader pre-registration lines (desk book 2026-12-24)
Z = lambda x: dt.datetime.fromtimestamp(x, dt.timezone.utc).strftime("%m-%d %H:%M:%S")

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

def evdate(ev):  # 'K:KXWTI-26DEC2418' -> '26DEC24'
    return ev.split("-")[1][:7]

RULES = json.load(open(D("meta", "rules.json")))
def month(ev):
    for k, v in RULES.items():
        if k.startswith(ev + "-"):
            m = re.search(r"\(([A-Za-z]+ \d{4}) contract\)", str(v)); return m.group(1) if m else "?"
    return "n/a"

rows = []
for fn in sorted(glob.glob(D("snaps", "*", "*.json.gz"))):
    d = json.load(gzip.open(fn)); ts = float(d["ts"])
    tag = dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%y%b%d").upper()  # e.g. 26DEC24
    perps = {p["ticker"]: p for p in d["perps"].values()}
    for s, pt in SER.items():
        p = perps.get(pt)
        if not p or not p.get("open"): continue
        evs = sorted({m["event"] for m in d["markets"] if m["series"] == s and evdate(m["event"]) == tag})
        for ev in evs:
            rs = rungs(d["markets"], ev)
            if len(rs) < MIN_RUNGS: continue
            c, w, rms = fit(rs)
            rows.append(dict(s=s, ts=ts, fn=os.path.relpath(fn, ROOT), ev=ev, n=len(rs), c=c, w=w, rms=rms, ref=p["ref"] / p["cs"], b=c - p["ref"] / p["cs"]))

print(f"P8 session basis log: {len(rows)} same-frame fits (perp open, same-day event, >= {MIN_RUNGS} rungs)")
for s in SER:
    R = [r for r in rows if r["s"] == s]
    if not R: continue
    nd = 2 if s == "KXGOLDD" else 4
    print(f"\n== {s} (perp {SER[s]}); basis = ladder centre - ref/cs, same frame")
    by = {}
    for r in R: by.setdefault(r["ev"], []).append(r)
    for ev, E in by.items():
        b = [r["b"] for r in E]; tsr = [r["ts"] for r in E]
        extra = f" ref month {month(ev)}" if s == "KXWTI" else ""
        print(f"  {ev}{extra}: n={len(b)} frames {Z(min(tsr))}..{Z(max(tsr))}  median {st.median(b):+.{nd}f}  "
              f"min {min(b):+.{nd}f} max {max(b):+.{nd}f}  sd {st.pstdev(b):.{nd}f}  w med {st.median([r['w'] for r in E]):.{nd}f}")
        for hh in (12, 17):  # trader's fixed times: last frame <= hh:00Z within 40 min
            day = dt.datetime.fromtimestamp(E[0]["ts"], dt.timezone.utc).replace(hour=hh, minute=0, second=0, microsecond=0).timestamp()
            c = [r for r in E if day - 2400 <= r["ts"] <= day]
            if c:
                r = c[-1]; print(f"     {hh}:00Z -> {Z(r['ts'])} n={r['n']} c {r['c']:.{nd}f} ref {r['ref']:.{nd}f} basis {r['b']:+.{nd}f}")
            else:
                print(f"     {hh}:00Z -> no open-perp frame within 40 min")
    if s in TOL:
        b = [r["b"] for r in R]
        print(f"  all frames: n={len(b)} median {st.median(b):+.{nd}f}; frames with |basis| >= {TOL[s]}: {sum(abs(x) >= TOL[s] for x in b)}")
print("\nLatest frame rows:")
last = max(r["ts"] for r in rows)
for r in rows:
    if r["ts"] == last: print(f"  {r['s']:10s} {r['fn']} n={r['n']} c {r['c']:.4f} ref/cs {r['ref']:.4f} basis {r['b']:+.4f}")
