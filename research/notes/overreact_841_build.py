#!/usr/bin/env python3
"""OVERREACT-841 step 1: build the event table (settle bracket per series-day) and per-event ladder fits at fixed leads.
READ-ONLY. No network. Run: python3 -I research/notes/overreact_841_build.py   -> writes research/notes/overreact_841_events.json
Outcome brackets (L,U]: YES iff settle > K. Sources (all already in the repo, all copied from public get_market `result`):
  12-21: research/notes/p8-settled-rungs-2026-12-22/settled_*.json (every rung)
  later days: every research/notes/p8-prereg-settle-*.connector-rungs.json (12-22, 12-23, and any file the P8 quant adds for 12-24 onward)
  cross-check: data/meta/settled.json (ledger) must agree with every bracket.
Leads/windows are FIXED HERE before any outcome is joined: lead 120 min (primary), 60 and 180 (sensitivity); shock window 120 min.
"""
import glob, gzip, json, math, os, re, datetime as dt
import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
N = os.path.join(R, "research/notes")
SER = {"KXBRENTD": ("22:00:00", "KXBRENTFUTURE"), "KXCOPPERD": ("22:00:00", "KXCOPPERPERP"), "KXGOLDD": ("22:00:00", "KXGOLDPERP"),
       "KXSILVERD": ("22:00:00", "KXSILVERPERP"), "KXNATGASD": ("22:00:00", "KXHHGASFUTURE"), "KXWTI": ("19:30:42", "KXWTIFUTURE")}
HOUR = {"KXWTI": "18"}  # ticker suffix hour: KXWTI-26DEC2118 ; others 17
TAG = r"(\d\d[A-Z]{3}\d\d)"
# ---------- brackets
res = {}  # (series, tag) -> {strike: 0/1}
sd = os.path.join(N, "p8-settled-rungs-2026-12-22")
for fn in glob.glob(os.path.join(sd, "settled_*.json")):
    for r in json.load(open(fn)):
        m = re.match(r"(KX[A-Z]+)-" + TAG + r"\d\d-T([\d.]+)$", r["ticker"])
        if m and m.group(1) in SER and m.group(2) == "26DEC21":
            res.setdefault((m.group(1), m.group(2)), {})[float(m.group(3))] = 1 if r["result"] == "yes" else 0
for fn in sorted(glob.glob(os.path.join(N, "p8-prereg-settle-*.connector-rungs.json"))):
    d = json.load(open(fn))
    for ev, rr in d.items():
        m = re.match(r"(KX[A-Z]+)-" + TAG + r"\d\d$", ev)
        if m and m.group(1) in SER and isinstance(rr, dict):
            for t, v in rr.items():
                res.setdefault((m.group(1), m.group(2)), {})[float(t[1:])] = int(v)
events = {}
for (s, day), o in sorted(res.items()):
    ys = [k for k, v in o.items() if v == 1]; ns = [k for k, v in o.items() if v == 0]
    if not ys or not ns: print("SKIP (no bracket)", s, day); continue
    lo, hi = max(ys), min(ns)
    assert lo < hi, (s, day, "non-monotone")
    events[f"{s}|{day}"] = dict(series=s, day=day, lo=lo, hi=hi, nrungs=len(o), outcomes={str(k): v for k, v in o.items()})
# ledger cross-check
led = json.load(open(os.path.join(R, "data/meta/settled.json")))
bad = 0; chk = 0
for k, (v, ts) in led.items():
    m = re.match(r"K:(KX[A-Z]+)-" + TAG + r"\d\d-T([\d.]+)$", k)
    if not m or m.group(1) not in SER: continue
    e = events.get(f"{m.group(1)}|{m.group(2)}")
    if not e: continue
    K = float(m.group(3)); chk += 1
    if K <= e["lo"] and v != 1.0: bad += 1; print("LEDGER DISAGREES", k, v, e["lo"], e["hi"])
    if K >= e["hi"] and v != 0.0: bad += 1; print("LEDGER DISAGREES", k, v, e["lo"], e["hi"])
print("events", len(events), "ledger rungs cross-checked", chk, "disagreements", bad)
# ---------- frames
FR = []
for p in sorted(glob.glob(os.path.join(R, "data/snaps/*/*.json.gz"))):
    f = json.load(gzip.open(p))
    if f.get("ok", True): FR.append(f)
print("frames", len(FR))
MAXSP, MIDLO, MIDHI = 0.10, 0.02, 0.98
def fit(rg):
    K = np.array([r[0] for r in rg]); y = np.array([r[1] for r in rg]); span = max(K.max() - K.min(), 1e-9)
    k0 = .5 * (K.max() + K.min()); ci = None
    for a in range(len(K) - 1):
        if (y[a] - .5) * (y[a + 1] - .5) <= 0 and y[a] != y[a + 1]:
            ci = K[a] + (.5 - y[a]) * (K[a + 1] - K[a]) / (y[a + 1] - y[a]); break
    best = None
    for cc in ([ci] if ci is not None else []) + [k0, K.min(), K.max()]:
        for ww in (.15, .5, 1.5):
            try:
                r = least_squares(lambda p: norm.cdf((p[0] - K) / math.exp(p[1])) - y, [cc, math.log(ww * span)],
                                  bounds=([K.min() - 5 * span, math.log(span * 1e-3)], [K.max() + 5 * span, math.log(span * 20)]), x_scale=[span, 1.])
            except Exception: continue
            if best is None or r.cost < best.cost - 1e-15: best = r
    return float(best.x[0]), math.exp(best.x[1]), math.sqrt(2 * best.cost / len(K))
def rungs_at(f, series, day):
    out = []
    for m in f["markets"]:
        if m.get("series") != series or f"-{day}" not in m["id"]: continue
        st = m.get("strike") or {}
        if st.get("type") != "greater" or st.get("floor") is None: continue
        yb, ya = m.get("yb"), m.get("ya")
        out.append(dict(K=float(st["floor"]), yb=yb, ya=ya, id=m["id"], last=m.get("last"), ybs=m.get("ybs"), yas=m.get("yas")))
    return out
def good(rs):
    return [r for r in rs if r["yb"] is not None and r["ya"] is not None and r["yb"] > 0 and r["ya"] >= r["yb"]
            and r["ya"] - r["yb"] <= MAXSP + 1e-9 and MIDLO <= (r["yb"] + r["ya"]) / 2 <= MIDHI]
def frame_at(series, day, T, lead_min):
    """newest frame at or before T-lead with >=4 qualifying rungs (spread<=10c, mid .02-.98); returns (frame, rungs, c, w, rms)"""
    for f in reversed([f for f in FR if f["ts"] <= T - lead_min * 60]):
        g = good(rungs_at(f, series, day))
        if len(g) >= 4:
            rg = sorted((r["K"], (r["yb"] + r["ya"]) / 2) for r in g)
            c, w, rms = fit(rg)
            return f, rungs_at(f, series, day), c, w, rms
    return None
out = {}
for key, e in events.items():
    s, day = e["series"], e["day"]
    if s == "KXWTI":   # print time ASSUMED 19:30:42Z on the event date (as in the P8 notes); every other series: the market's own close time from the frames
        d0 = dt.datetime.strptime("20" + day[:2] + day[2:5].title() + day[5:], "%Y%b%d").replace(tzinfo=dt.timezone.utc)
        T = d0.timestamp() + 19 * 3600 + 30 * 60 + 42
    else:
        cl = [m["close"] for f in FR for m in f["markets"] if m.get("series") == s and f"-{day}" in m["id"] and m.get("close")]
        if not cl: print("SKIP (no frame carries the market)", key); continue
        T = float(max(set(cl), key=cl.count))
    e["T"] = T
    e["fits"] = {}
    for lead in (60, 120, 180, 240, 300, 360):
        r = frame_at(s, day, T, lead)
        if r is None: continue
        f, rs, c, w, rms = r
        p = f["perps"].get("P:" + SER[s][1], {})
        e["fits"][str(lead)] = dict(ts=f["ts"], lead_true=(T - f["ts"]) / 60, c=c, w=w, rms=rms, nq=len(good(rs)),
                                    ref=(p.get("ref") / p.get("cs")) if p.get("ref") else None,
                                    rungs=[dict(K=x["K"], yb=x["yb"], ya=x["ya"], ybs=x["ybs"], yas=x["yas"]) for x in rs])
    out[key] = e
json.dump(out, open(os.path.join(N, "overreact_841_events.json"), "w"))
for key, e in out.items():
    print(key, "bracket", (e["lo"], e["hi"]), "rungs known", e["nrungs"], "fits at leads", {k: (round(v["lead_true"]), round(v["c"], 4), round(v["w"], 4)) for k, v in e["fits"].items() if k in ("60", "120", "180", "240")})
