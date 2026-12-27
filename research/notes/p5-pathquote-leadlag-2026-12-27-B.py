#!/usr/bin/env python3
"""p5-pathquote-leadlag-2026-12-27-B.py - event study: do PATH-rung quotes keep adjusting after a large perp move?

Paper only, read-only on data/ (frames, outcomes-free, candles through engine.panel; rules.json for rule text).
Design pre-registered in the task brief of 2026-12-27 (replication B, independent recipe). Nothing here was tuned after
seeing results. Deterministic: numpy default_rng seeded 20261227, fresh generator per bootstrap cell.
Run:  python3 research/notes/p5-pathquote-leadlag-2026-12-27-B.py > research/notes/p5-pathquote-leadlag-2026-12-27-B.out.txt
"""
import datetime as dt
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

SEED = 20261227
NBOOT = 4000
TRIG = 0.004
GAP_MIN, GAP_MAX = 20 * 60, 45 * 60
FRESH_S = 3 * 3600
SPREAD_MAX = 0.08
MID_LO, MID_HI = 0.05, 0.95
MIN_TO_CLOSE_S = 24 * 3600
MIN_CANDLES = 100
VOL_DAYS = 14
YEAR_S = 365.0 * 86400.0
DX_MIN = 0.01
KS = (0, 1, 2, 4)
FEE = 0.07
INDEP_S = 3 * 3600
TRIM = 0.10

PERP = {"WTI": "KXWTIFUTURE", "BRENT": "KXBRENTFUTURE", "GOLD": "KXGOLDPERP", "SILVER": "KXSILVERPERP",
        "COPPER": "KXCOPPERPERP", "NATGAS": "KXHHGASFUTURE"}
SERIES_UND = {}
for u in ("WTI", "BRENT", "GOLD", "SILVER", "COPPER", "NATGAS"):
    SERIES_UND["KX%sHIGHM" % u] = (u, "hi")
    SERIES_UND["KX%sLOWM" % u] = (u, "lo")
SERIES_UND.update({"KXWHENWTIHIT": ("WTI", "hi"), "KXWHENGOLDHIT": ("GOLD", "hi"), "KXWHENSILVERHIT": ("SILVER", "hi")})
# KXGOLDHIT / KXSILVERHIT / KXWTIHIT are "A before B" double-barrier rungs: the single-barrier reflection formula of the
# design does not price them, so they are listed and dropped (KXWTIHIT also has no rule text).
DROPPED_SERIES = ["KXGOLDHIT", "KXSILVERHIT", "KXWTIHIT"]
ALL_PATH = set(SERIES_UND) | set(DROPPED_SERIES)

TRIED = []


def tried(label):
    TRIED.append(label)


def iso(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


def ncdf(x):
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def touch_p(S, B, T, vol, kind):
    s = vol * math.sqrt(T)
    v2 = 0.5 * s * s
    if kind == "hi":
        b = math.log(B / S)
        return ncdf((-b - v2) / s) + (S / B) * ncdf((-b + v2) / s)
    a = math.log(S / B)
    return ncdf((-a + v2) / s) + (S / B) * ncdf((-a - v2) / s)


def dP_dlnS(S, B, T, vol, kind, h=1e-5):
    return (touch_p(S * math.exp(h), B, T, vol, kind) - touch_p(S * math.exp(-h), B, T, vol, kind)) / (2 * h)


# --------------------------------------------------------------------------------------------- rule text -> window, barrier
_MON = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
_ET = None


def et():
    global _ET
    if _ET is None:
        import zoneinfo
        _ET = zoneinfo.ZoneInfo("America/New_York")
    return _ET


def _hm(h, mi, ap):
    return int(h) % 12 + (12 if ap == "PM" else 0), int(mi)


def window_start(rule):
    """Seconds, or None if the rule text does not state a start I can parse (then the series is dropped)."""
    t = rule or ""
    m = re.search(r"after (\d{1,2}):(\d{2}) (AM|PM) ET on ([A-Za-z]{3})[a-z]* (\d{1,2}), (\d{4})", t)
    if m:
        h, mi = _hm(m.group(1), m.group(2), m.group(3))
        return dt.datetime(int(m.group(6)), _MON[m.group(4).lower()], int(m.group(5)), h, mi, tzinfo=et()).timestamp()
    m = re.search(r"after ([A-Za-z]{3})[a-z]* (\d{1,2}), (\d{4}) at (\d{1,2}):(\d{2}) (AM|PM) ET", t)
    if m:
        h, mi = _hm(m.group(4), m.group(5), m.group(6))
        return dt.datetime(int(m.group(3)), _MON[m.group(1).lower()], int(m.group(2)), h, mi, tzinfo=et()).timestamp()
    return None


def barrier_of(mkt, rule, kind):
    st = mkt.get("strike") or {}
    B = st.get("floor") if kind == "hi" else st.get("cap")
    if B:
        return float(B)
    m = re.search(r"at least \$([\d,]+(?:\.\d+)?)", rule or "")
    return float(m.group(1).replace(",", "")) if (m and kind == "hi") else None


# --------------------------------------------------------------------------------------------- stats helpers
def trim_mean(a, frac=TRIM):
    a = np.sort(np.asarray(a, float))
    n = len(a)
    k = int(math.floor(frac * n))
    return float(a[k:n - k].mean()) if n - 2 * k > 0 else float("nan")


def med(a):
    return float(np.median(a)) if len(a) else float("nan")


def cluster_boot(cl_vals, stat):
    """cl_vals: list (one entry per cluster) of 1-d arrays. Percentile 90% interval of stat(concatenated resample)."""
    cl = [np.asarray(c, float) for c in cl_vals if len(c)]
    C = len(cl)
    if C < 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, C, size=(NBOOT, C))
    out = np.empty(NBOOT)
    for b in range(NBOOT):
        out[b] = stat(np.concatenate([cl[j] for j in idx[b]]))
    out = out[~np.isnan(out)]
    return (float(np.percentile(out, 5)), float(np.percentile(out, 95)))


def fmt(x, d=2):
    return "nan" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%+." + str(d) + "f") % x


def cell_line(label, rows, key, cnt=True):
    """median and trimmed mean of rows[*][key] with cluster-bootstrap 90% intervals."""
    by = {}
    for r in rows:
        v = r[key]
        if v is None or (isinstance(v, float) and math.isnan(v)):
            continue
        by.setdefault(r["cluster"], []).append(v)
    allv = [v for c in by.values() for v in c]
    if not allv:
        return "%-26s n=%3d cl=%2d   (no rows)" % (label, 0, 0)
    tried("%s | %s | median" % (label, key))
    tried("%s | %s | trimmed mean" % (label, key))
    cl = list(by.values())
    lo_m, hi_m = cluster_boot(cl, med)
    lo_t, hi_t = cluster_boot(cl, trim_mean)
    return "%-26s n=%3d cl=%2d  median %s [%s,%s]  trim-mean %s [%s,%s]" % (
        label, len(allv), len(cl), fmt(med(allv)), fmt(lo_m), fmt(hi_m), fmt(trim_mean(allv)), fmt(lo_t), fmt(hi_t))


# --------------------------------------------------------------------------------------------- load
def load():
    frames = [f for f in panel.frames(ROOT / "data", start=0, end=2 ** 31)]
    allf = len(frames)
    fr = []
    for f in frames:
        fr.append({"ts": float(f["ts"]), "ok": bool(f.get("ok") is True), "perps": f["perps"],
                   "mk": {m["id"]: m for m in f["markets"] if m["series"] in ALL_PATH}})
    return fr, allf


def perp_age(fr, i, tk):
    """Age in seconds of the perp ref at frame i: from ref_ts when the frame carries it, else time since the ref last changed."""
    p = fr[i]["perps"].get("P:" + tk)
    if not p or p.get("ref") is None:
        return None
    if p.get("ref_ts"):
        return fr[i]["ts"] - p["ref_ts"]
    j = i
    while j > 0:
        q = fr[j - 1]["perps"].get("P:" + tk)
        if not q or q.get("ref") != p["ref"]:
            break
        j -= 1
    return fr[i]["ts"] - fr[j]["ts"]


def two_sided(m):
    if not m:
        return None
    yb, ya = m.get("yb"), m.get("ya")
    if yb is None or ya is None or yb > ya:
        return None
    return (yb, ya)


def main():
    out = []
    P = out.append
    fr, n_all = load()
    n = len(fr)
    ts = np.array([f["ts"] for f in fr])
    P("p5-pathquote-leadlag B - run on recorded frames (engine.panel), paper only")
    P("frames: %d total, ok true %d, span %s to %s" % (n_all, sum(f["ok"] for f in fr), iso(ts[0]), iso(ts[-1])))
    gaps = np.diff(ts) / 60.0
    P("frame gaps (min): min %.1f median %.1f max %.1f; gaps outside [20,45]: %d" % (gaps.min(), np.median(gaps), gaps.max(),
                                                                              int(((gaps < 20) | (gaps > 45)).sum())))
    rules = json.load(open(ROOT / "data" / "meta" / "rules.json"))
    candles = panel.perp_candles(ROOT / "data")
    cs = {}
    for f in fr:
        for k, v in f["perps"].items():
            if v.get("cs"):
                cs[v.get("ticker") or k[2:]] = v["cs"]
    cnp = {}
    for u, tk in PERP.items():
        a = np.array(candles[tk], float)
        c = cs[tk]
        cnp[u] = {"end": a[:, 0], "hi": a[:, 2] / c, "lo": a[:, 3] / c, "close": a[:, 4] / c}
        P("candles %-6s %-15s n=%4d  %s to %s" % (u, tk, len(a), iso(a[0, 0]), iso(a[-1, 0])))
    # path rows available
    seen = {}
    for f in fr:
        for mid, m in f["mk"].items():
            seen[mid] = m
    by_series = {}
    for mid, m in seen.items():
        by_series.setdefault(m["series"], set()).add(mid)
    P("path series seen (distinct market ids): " + ", ".join("%s %d" % (s, len(by_series[s])) for s in sorted(by_series)))
    P("two-sided path rows per frame (modelled series): first frame %d, median %d, last frame %d" % tuple(
        [sum(1 for m in fr[0]["mk"].values() if m["series"] in SERIES_UND and two_sided(m))] +
        [int(np.median([sum(1 for m in f["mk"].values() if m["series"] in SERIES_UND and two_sided(m)) for f in fr]))] +
        [sum(1 for m in fr[-1]["mk"].values() if m["series"] in SERIES_UND and two_sided(m))]))
    P("series dropped before any computation: %s (double-barrier 'A before B' rungs: the single-barrier touch formula does "
      "not price them; KXWTIHIT has no rule text either)" % ", ".join(DROPPED_SERIES))

    # per-market rule metadata
    meta = {}
    undet = set()
    for mid, m in seen.items():
        s = m["series"]
        if s not in SERIES_UND:
            continue
        u, kind = SERIES_UND[s]
        rule = rules.get(mid)
        ws = window_start(rule)
        B = barrier_of(m, rule, kind)
        if ws is None or B is None:
            undet.add(s)
            continue
        meta[mid] = {"und": u, "kind": kind, "ws": ws, "B": B, "close": float(m["close"]), "series": s}
    P("series with a determinable window start and barrier: %s; dropped for no window start: %s" % (
        ", ".join(sorted({v["series"] for v in meta.values()})), ", ".join(sorted(undet)) or "none"))
    # window-start sanity
    for s in sorted({v["series"] for v in meta.values()}):
        w = sorted({v["ws"] for v in meta.values() if v["series"] == s})
        P("  window start %-16s %s" % (s, ", ".join(iso(x) for x in w)))

    # ------------------------------------------------------------ triggers
    funnel = {u: {"gap_ok_pairs": 0, "move>=0.4%": 0, "open_both": 0, "fresh_both": 0, "ok_t-1..t+4": 0, "t+1_present": 0,
                  "has_row": 0} for u in PERP}
    trig = []
    for i in range(1, n):
        g = fr[i]["ts"] - fr[i - 1]["ts"]
        if not (GAP_MIN <= g <= GAP_MAX):
            continue
        for u, tk in PERP.items():
            pa, pb = fr[i - 1]["perps"].get("P:" + tk), fr[i]["perps"].get("P:" + tk)
            if not pa or not pb or not pa.get("ref") or not pb.get("ref"):
                continue
            fu = funnel[u]
            fu["gap_ok_pairs"] += 1
            x = math.log(pb["ref"] / pa["ref"])
            if abs(x) < TRIG:
                continue
            fu["move>=0.4%"] += 1
            if pa.get("open") != 1 or pb.get("open") != 1:
                continue
            fu["open_both"] += 1
            a0, a1 = perp_age(fr, i - 1, tk), perp_age(fr, i, tk)
            if a0 is None or a1 is None or a0 > FRESH_S or a1 > FRESH_S:
                continue
            fu["fresh_both"] += 1
            hi_i = min(n - 1, i + 4)
            if not all(fr[j]["ok"] for j in range(i - 1, hi_i + 1)):
                continue
            fu["ok_t-1..t+4"] += 1
            if i + 1 >= n or not (GAP_MIN <= fr[i + 1]["ts"] - fr[i]["ts"] <= GAP_MAX):
                continue
            fu["t+1_present"] += 1
            trig.append({"i": i, "und": u, "tk": tk, "x": x, "t": fr[i]["ts"]})
    # ------------------------------------------------------------ rows
    def last_k(i, k):
        """frame index i+k if present with every consecutive gap in [20,45] min between t-1..t+k, else None."""
        j = i + k
        if j >= n:
            return None
        for q in range(i, j):
            if not (GAP_MIN <= fr[q + 1]["ts"] - fr[q]["ts"] <= GAP_MAX):
                return None
        return j

    def mid_at(j, mid):
        if j is None:
            return None
        ts_ = two_sided(fr[j]["mk"].get(mid))
        return None if ts_ is None else 0.5 * (ts_[0] + ts_[1])

    rows = []
    drop = {"not two-sided/spread>0.08 at t": 0, "mid outside [.05,.95] at t": 0, "no t-1 or t+1 two-sided mid": 0,
            "no meta (series dropped)": 0, "<=24h to close": 0, "already decided (perp record crossed barrier)": 0,
            "<100 candles for vol": 0, "T/vol invalid": 0, "|d*x|<0.01 (kept for count, excluded from absorbed)": 0}
    for tg in trig:
        i, u, tk, x, t = tg["i"], tg["und"], tg["tk"], tg["x"], tg["t"]
        c = cnp[u]
        # trailing 14-day hourly-candle vol, calendar-time annualised, no floor
        w = (c["end"] > t - VOL_DAYS * 86400.0) & (c["end"] <= t)
        nvol = int(w.sum())
        vol = None
        if nvol >= MIN_CANDLES:
            cl_, en_ = c["close"][w], c["end"][w]
            r = np.diff(np.log(cl_))
            span = en_[-1] - en_[0]
            if span > 0:
                vol = math.sqrt(float((r ** 2).sum()) / span * YEAR_S)
        S = fr[i]["perps"]["P:" + tk]["ref"] / cs[tk]
        got = False
        for mid, mt in fr[i]["mk"].items():
            if mt["series"] not in SERIES_UND or SERIES_UND[mt["series"]][0] != u:
                continue
            if mid not in meta:
                drop["no meta (series dropped)"] += 1
                continue
            md = meta[mid]
            q = two_sided(mt)
            if q is None or q[1] - q[0] > SPREAD_MAX + 1e-12:
                drop["not two-sided/spread>0.08 at t"] += 1
                continue
            m_t = 0.5 * (q[0] + q[1])
            if not (MID_LO <= m_t <= MID_HI):
                drop["mid outside [.05,.95] at t"] += 1
                continue
            m_pre = mid_at(i - 1, mid)
            j1 = last_k(i, 1)
            m1 = mid_at(j1, mid)
            if m_pre is None or m1 is None:
                drop["no t-1 or t+1 two-sided mid"] += 1
                continue
            if md["close"] - t <= MIN_TO_CLOSE_S:
                drop["<=24h to close"] += 1
                continue
            # decided? perp hourly-candle record since window start (period overlapping the window), plus frame refs after
            # the last candle end, all with ts <= t
            B, kind, ws = md["B"], md["kind"], md["ws"]
            m_ = (c["end"] > ws) & (c["end"] <= t)
            ext = None
            if m_.any():
                ext = float(c["hi"][m_].max()) if kind == "hi" else float(c["lo"][m_].min())
                last_end = float(c["end"][m_].max())
            else:
                last_end = ws
            tailv = [fr[j]["perps"]["P:" + tk]["ref"] / cs[tk] for j in range(n)
                     if last_end < fr[j]["ts"] <= t and fr[j]["perps"].get("P:" + tk) and fr[j]["perps"]["P:" + tk].get("ref")]
            if tailv:
                e2 = max(tailv) if kind == "hi" else min(tailv)
                ext = e2 if ext is None else (max(ext, e2) if kind == "hi" else min(ext, e2))
            if ext is None or (kind == "hi" and ext >= B) or (kind == "lo" and ext <= B):
                drop["already decided (perp record crossed barrier)"] += 1
                continue
            if vol is None:
                drop["<100 candles for vol"] += 1
                continue
            T = (md["close"] - t) / YEAR_S
            if T <= 0 or vol <= 0 or S <= 0:
                drop["T/vol invalid"] += 1
                continue
            d = dP_dlnS(S, B, T, vol, kind)
            dx = d * x
            # perp record vs barrier through t+4 (sensitivity only)
            jmax = min(n - 1, i + 4)
            fut = [fr[j]["perps"]["P:" + tk]["ref"] / cs[tk] for j in range(i + 1, jmax + 1)
                   if fr[j]["perps"].get("P:" + tk) and fr[j]["perps"]["P:" + tk].get("ref")]
            crossed_later = bool(fut) and ((max(fut) >= B) if kind == "hi" else (min(fut) <= B))
            row = {"i": i, "t": t, "und": u, "series": md["series"], "id": mid, "kind": kind, "dir": "up" if x > 0 else "down",
                   "x": x, "d": d, "dx": dx, "vol": vol, "S": S, "B": B, "T_d": T * 365, "spread": q[1] - q[0], "m_t": m_t,
                   "m_pre": m_pre, "crossed_later": crossed_later, "cluster": (i, u)}
            for k in KS:
                mk = m_t if k == 0 else mid_at(last_k(i, k), mid)
                row["m%d" % k] = mk
                row["a%d" % k] = ((mk - m_pre) / dx) if (mk is not None and abs(dx) >= DX_MIN) else None
            row["m2"] = mid_at(last_k(i, 2), mid)
            row["gross2"] = (100.0 * math.copysign(1, dx) * (row["m2"] - m_t)) if row["m2"] is not None else None
            row["cost"] = 100.0 * 2.0 * (0.5 * (q[1] - q[0]) + FEE * m_t * (1 - m_t))
            row["big"] = abs(dx) >= DX_MIN
            if not row["big"]:
                drop["|d*x|<0.01 (kept for count, excluded from absorbed)"] += 1
            rows.append(row)
            got = True
        if got:
            funnel[u]["has_row"] += 1
        tg["got"] = got
    trig_used = [t for t in trig if t["got"]]
    P("\nROW FUNNEL (rung rows dropped at each step, counted in this order per trigger x rung)")
    for k, v in drop.items():
        P("  %-62s %5d" % (k, v))

    # feasibility COUNT only (no outcomes looked at): modelled rung rows two-sided at trigger frames by spread cap
    cnts = {cap: 0 for cap in (0.08, 0.15, 0.30)}
    for tg in trig:
        for mid, mt in fr[tg["i"]]["mk"].items():
            if mt["series"] in SERIES_UND and SERIES_UND[mt["series"]][0] == tg["und"]:
                q = two_sided(mt)
                if q:
                    for cap in cnts:
                        if q[1] - q[0] <= cap + 1e-12 and MID_LO <= 0.5 * (q[0] + q[1]) <= MID_HI:
                            cnts[cap] += 1
    tried("feasibility count of rows at spread caps 0.08/0.15/0.30 (counts only)")
    P("FEASIBILITY COUNT ONLY (not analysed; two-sided, mid in band, trigger x rung): spread<=0.08: %d, <=0.15: %d, <=0.30: %d" % (
        cnts[0.08], cnts[0.15], cnts[0.30]))
    P("\nTRIGGER FUNNEL (perp ref move >= 0.4% in a 20-45 min frame pair; open at t-1 and t; ref age <= 3 h at t-1 and t; "
      "ok true t-1..t+4; frame t+1 present within 45 min; has_row = at least one usable rung row)")
    P("%-7s %s" % ("und", "  ".join(["%s" % k for k in next(iter(funnel.values()))])))
    for u in PERP:
        P("%-7s %s" % (u, "  ".join("%*d" % (len(k), v) for k, v in funnel[u].items())))

    big = [r for r in rows if r["big"]]
    # independent clusters: trigger hours > 3 h apart on one underlying
    indep = 0
    indep_by = {}
    for u in PERP:
        tt = sorted({r["t"] for r in big if r["und"] == u})
        c_ = 0
        start = None
        for x_ in tt:
            if start is None or x_ - start > INDEP_S:
                c_ += 1
                start = x_
        indep_by[u] = c_
        indep += c_
    P("\nSAMPLE: triggers passing filters %d (with >=1 usable rung %d), rung rows %d (|d*x|>=0.01: %d), "
      "event clusters (trigger frame x underlying, with a big row) %d, independent clusters (trigger-hours >3 h apart per "
      "underlying, greedy from first) %d" % (len(trig), len(trig_used), len(rows), len(big), len({r["cluster"] for r in big}), indep))
    P("by underlying  triggers/with rows/rows/big rows/clusters/independent: " + "; ".join(
        "%s %d/%d/%d/%d/%d/%d" % (u, sum(1 for t in trig if t["und"] == u), sum(1 for t in trig_used if t["und"] == u),
                                  sum(1 for r in rows if r["und"] == u), sum(1 for r in big if r["und"] == u),
                                  len({r["cluster"] for r in big if r["und"] == u}), indep_by[u]) for u in PERP))
    P("by series (big rows): " + ", ".join("%s %d" % (s, sum(1 for r in big if r["series"] == s)) for s in sorted({r["series"] for r in big})))
    P("by direction (big rows): up %d, down %d; barrier side hi %d, lo %d" % (
        sum(1 for r in big if r["dir"] == "up"), sum(1 for r in big if r["dir"] == "down"),
        sum(1 for r in big if r["kind"] == "hi"), sum(1 for r in big if r["kind"] == "lo")))
    if rows:
        P("trigger span %s to %s; |x| median %.2f%%, max %.2f%%; |d*x| median %.3f; vol median %.2f; spread at t median %.3f; "
          "T median %.1f days" % (iso(min(r["t"] for r in rows)), iso(max(r["t"] for r in rows)),
                                  100 * np.median([abs(r["x"]) for r in rows]), 100 * max(abs(r["x"]) for r in rows),
                                  np.median([abs(r["dx"]) for r in rows]), np.median([r["vol"] for r in rows]),
                                  np.median([r["spread"] for r in rows]), np.median([r["T_d"] for r in rows])))
    P("\nROWS ENTERING absorbed (|d*x|>=0.01): trigger time, und, series, rung id tail, side, x%, d, d*x, vol, S, B, T days, spread, mid t-1/t/t+1/t+2/t+4")
    for r in sorted(big, key=lambda r: (r["t"], r["id"])):
        P("  %s %-5s %-14s %-24s %-2s x=%+.2f%% d=%+.3f dx=%+.3f vol=%.2f S=%.2f B=%.2f T=%.1fd sp=%.2f mid %.3f/%.3f/%s/%s/%s" % (
            iso(r["t"]), r["und"], r["series"], r["id"][-24:], r["kind"], 100 * r["x"], r["d"], r["dx"], r["vol"], r["S"], r["B"], r["T_d"],
            r["spread"], r["m_pre"], r["m0"], *["%.3f" % r["m%d" % k] if r["m%d" % k] is not None else "  -  " for k in (1, 2, 4)]))
    if not big:
        P("NO ROWS: sample empty.")
        print("\n".join(out))
        return

    # ------------------------------------------------------------ split in time (by cluster trigger time)
    tcl = sorted({r["t"] for r in big})
    tmid = tcl[len(tcl) // 2] if len(tcl) % 2 else 0.5 * (tcl[len(tcl) // 2 - 1] + tcl[len(tcl) // 2])
    for r in big:
        r["half"] = "H1" if r["t"] < tmid else "H2"
    P("half split at %s (median trigger time of %d distinct trigger frames); H1 rows %d clusters %d, H2 rows %d clusters %d" % (
        iso(tmid), len(tcl), sum(1 for r in big if r["half"] == "H1"), len({r["cluster"] for r in big if r["half"] == "H1"}),
        sum(1 for r in big if r["half"] == "H2"), len({r["cluster"] for r in big if r["half"] == "H2"})))

    # lag rows: paired differences
    for r in big:
        for k in (1, 2, 4):
            r["lag%d" % k] = (r["a%d" % k] - r["a0"]) if (r["a%d" % k] is not None and r["a0"] is not None) else None

    # ------------------------------------------------------------ absorbed tables
    def block(title, subset):
        P("\n== %s ==" % title)
        for k in KS:
            P(cell_line("absorbed(%d)" % k, subset, "a%d" % k))

    block("ALL (rows with |d*x| >= 0.01)", big)
    for u in PERP:
        sub = [r for r in big if r["und"] == u]
        if sub:
            block("underlying %s" % u, sub)
    for dname in ("up", "down"):
        block("direction %s" % dname, [r for r in big if r["dir"] == dname])
    for h in ("H1", "H2"):
        block("time half %s" % h, [r for r in big if r["half"] == h])

    P("\n== LAG = absorbed(k) - absorbed(0), paired by row (positive = book still catching up) ==")
    for k in (1, 2, 4):
        P(cell_line("ALL lag(%d)" % k, big, "lag%d" % k))
    for h in ("H1", "H2"):
        for k in (1, 2, 4):
            P(cell_line("%s lag(%d)" % (h, k), [r for r in big if r["half"] == h], "lag%d" % k))
    for u in PERP:
        sub = [r for r in big if r["und"] == u]
        if sub:
            P(cell_line("%s lag(2)" % u, sub, "lag2"))
    for dname in ("up", "down"):
        P(cell_line("dir %s lag(2)" % dname, [r for r in big if r["dir"] == dname], "lag2"))

    # sensitivity: drop rows where the perp record crosses the barrier within t+1..t+4 (a legitimate jump of the quote to ~1)
    P("\n== SENSITIVITY: rows whose barrier the perp record does NOT cross during t+1..t+4 (%d of %d rows dropped) ==" % (
        sum(1 for r in big if r["crossed_later"]), len(big)))
    nc = [r for r in big if not r["crossed_later"]]
    for k in KS:
        P(cell_line("absorbed(%d) uncrossed" % k, nc, "a%d" % k))
    P(cell_line("lag(2) uncrossed", nc, "lag2"))

    # ------------------------------------------------------------ economics
    P("\n== ECONOMICS: mean of sign(d*x)*(mid_t+2 - mid_t), cents per contract, vs round-trip cost = 2 x (half spread at t + "
      "0.07*p*(1-p) at mid_t); rows with |d*x|>=0.01 and a t+2 mid ==")
    econ = [r for r in big if r["gross2"] is not None]
    P("rows with t+2 mid: %d of %d" % (len(econ), len(big)))
    clears = []

    def econ_line(label, sub):
        sub = [r for r in sub if r["gross2"] is not None]
        if not sub:
            return "%-18s n=  0" % label
        g = np.array([r["gross2"] for r in sub])
        cst = np.array([r["cost"] for r in sub])
        byc = {}
        for r in sub:
            byc.setdefault(r["cluster"], []).append(r["gross2"])
        tried("econ %s" % label)
        lo, hi = cluster_boot(list(byc.values()), lambda a: float(np.mean(a)))
        net = g.mean() - cst.mean()
        if g.mean() > cst.mean() and lo > cst.mean():
            clears.append(label)
        return "%-18s n=%3d cl=%2d  gross mean %s c [%s,%s]  cost %.2f c  net %s c  %s" % (
            label, len(sub), len(byc), fmt(g.mean()), fmt(lo), fmt(hi), cst.mean(), fmt(net),
            "CLEARS (mean and 90%% lower bound above cost)" if (g.mean() > cst.mean() and lo > cst.mean()) else
            ("mean above cost, interval does not clear" if g.mean() > cst.mean() else "below cost"))

    P(econ_line("ALL", econ))
    for u in PERP:
        s_ = [r for r in econ if r["und"] == u]
        if s_:
            P(econ_line(u, s_))
    for dname in ("up", "down"):
        P(econ_line("dir " + dname, [r for r in econ if r["dir"] == dname]))
    for h in ("H1", "H2"):
        P(econ_line(h, [r for r in econ if r["half"] == h]))
    P("cells clearing cost (mean AND 90%% lower bound above cost): %s" % (", ".join(clears) if clears else "none"))

    # ------------------------------------------------------------ verdict machinery
    def ci_of(sub, key, stat):
        by = {}
        for r in sub:
            if r[key] is not None:
                by.setdefault(r["cluster"], []).append(r[key])
        v = [x for c in by.values() for x in c]
        if len(by) < 2:
            return None
        lo, hi = cluster_boot(list(by.values()), stat)
        return stat(np.array(v)), lo, hi

    P("\n== PRE-REGISTERED VERDICT RULE: lag claim needs the 90% interval of the MEDIAN lag(2) to exclude zero (positive) in "
      "BOTH halves AND economics to clear cost ==")
    ok_halves = True
    for h in ("H1", "H2"):
        sub = [r for r in big if r["half"] == h]
        res = ci_of(sub, "lag2", med)
        if res is None:
            P("  %s: too few clusters" % h)
            ok_halves = False
            continue
        P("  %s: median lag(2) %s [%s,%s]" % (h, fmt(res[0]), fmt(res[1]), fmt(res[2])))
        if not (res[1] > 0):
            ok_halves = False
    allres = ci_of(big, "lag2", med)
    a0 = ci_of(big, "a0", med)
    P("  all: median lag(2) %s [%s,%s]; median absorbed(0) %s [%s,%s]" % (
        fmt(allres[0]), fmt(allres[1]), fmt(allres[2]), fmt(a0[0]), fmt(a0[1]), fmt(a0[2])))
    P("  lag interval excludes zero (positive) in both halves: %s; any economics cell clears cost: %s" % (
        "YES" if ok_halves else "NO", "YES" if clears else "NO"))
    P("  EDGE CLAIM: %s" % ("YES (both conditions met)" if (ok_halves and clears) else "NO"))
    P("\ntried: %d bootstrap/summary cells looked at (absorbed tables, lag tables, sensitivity, economics; 4000 resamples each, "
      "seed %d); no cell chosen after the fact; verdict uses only the rule above" % (len(TRIED), SEED))
    P("data spans: frames %s to %s; triggers fall %s to %s" % (iso(ts[0]), iso(ts[-1]),
                                                              iso(min(t["t"] for t in trig)) if trig else "-",
                                                              iso(max(t["t"] for t in trig)) if trig else "-"))
    print("\n".join(out))


if __name__ == "__main__":
    main()
