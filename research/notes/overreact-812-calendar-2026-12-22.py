#!/usr/bin/env python3
"""OVERREACT-812: holiday-week settlement-rule and contract-roll calendar (2026-12-22). READ-ONLY, deterministic.

Run:  python3 -I research/notes/overreact-812-calendar-2026-12-22.py   (from anywhere; about 10 s)
Reads only data/snaps/*/*.json.gz, data/meta/perp_tape.json and data/cache/perp_candles.json.  Writes nothing,
no network, no Kalshi tool, no engine/ fund/ strategies/ import.

Numbers marked [SRC] below are INPUTS typed in from pages / tool results the author opened on 2026-12-22 (the
source and its retrieval stamp are printed next to them and listed in the note).  Everything else printed is
computed from data/.  Nothing here is a settlement outcome: no ladder in this note has settled, so no section
uses information from after the frame it describes (sections 3-4 use calendar rules and source prices only).
"""
import collections
import datetime as dt
import glob
import gzip
import json
import math
import os
import warnings

import numpy as np
from scipy.optimize import least_squares
from scipy.stats import norm

warnings.filterwarnings("ignore")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = lambda *p: os.path.join(ROOT, "data", *p)
UTC = dt.timezone.utc
tsd = lambda x: dt.datetime.fromtimestamp(x, UTC)
Zm = lambda x: tsd(x).strftime("%m-%d %H:%MZ")
Zs = lambda x: tsd(x).strftime("%m-%d %H:%M:%SZ")


def P(*a):
    print(*a)


# ----------------------------------------------------------------------------------------------- load
FILES = sorted(glob.glob(D("snaps", "*", "*.json.gz")))
FR = []
for f in FILES:
    d = json.load(gzip.open(f))
    if not d.get("ok"):
        continue
    perps = {v["ticker"]: v for v in d["perps"].values()}
    FR.append({"ts": d["ts"], "mk": d["markets"], "pp": perps})
FR.sort(key=lambda x: x["ts"])
TAPE = json.load(open(D("meta", "perp_tape.json")))
CAND = json.load(open(D("cache", "perp_candles.json")))["candles"]

PERP = {"GOLD": "KXGOLDPERP", "SILVER": "KXSILVERPERP", "COPPER": "KXCOPPERPERP", "NATGAS": "KXHHGASFUTURE",
        "BRENT": "KXBRENTFUTURE", "WTI": "KXWTIFUTURE"}
LAD = {  # perp key -> ladder series by horizon
    "GOLD": {"D": "KXGOLDD", "W": "KXGOLDW", "M": "KXGOLDMON"},
    "SILVER": {"D": "KXSILVERD", "W": "KXSILVERW", "M": "KXSILVERMON"},
    "COPPER": {"D": "KXCOPPERD", "W": "KXCOPPERW", "M": "KXCOPPERMON"},
    "NATGAS": {"D": "KXNATGASD", "W": "KXNATGASW", "M": "KXNATGASMON"},
    "BRENT": {"D": "KXBRENTD", "W": "KXBRENTW", "M": "KXBRENTMON"},
    "WTI": {"D": "KXWTI", "W": "KXWTIW", "M": "KXWTIDIRY"},
}


def lvl(fr, key):
    p = fr["pp"][PERP[key]]
    return p["ref"] / p["cs"], p["open"]


# ----------------------------------------------------------------------------------------------- ladder fit
def rungs_of(fr, event):
    out = []
    for m in fr["mk"]:
        if m["event"] != event:
            continue
        st = m.get("strike") or {}
        if st.get("type") != "greater" or "yb" not in m or "ya" not in m:
            continue
        out.append((st["floor"], m["yb"], m["ya"], m.get("ybs", 0), m.get("yas", 0)))
    out.sort()
    return out


def fit_event(rungs, spread_max=0.05):
    """Return (centre, sd, n, how).  Mids of two-sided rungs with spread<=spread_max and 0.03<=mid<=0.97,
    normal CDF fit P(above K)=1-Phi((K-mu)/s) when n>=4 else linear interpolation of the 0.5 crossing."""
    q = [(k, (b + a) / 2) for k, b, a, _, _ in rungs if b > 0 and a < 1 and (a - b) <= spread_max + 1e-9]
    q = [(k, m) for k, m in q if 0.03 <= m <= 0.97]
    if len(q) < 2:
        return None
    ks = np.array([k for k, _ in q])
    ms = np.minimum.accumulate(np.array([m for _, m in q]))
    cen = None
    for i in range(1, len(ks)):
        if ms[i] < 0.5 <= ms[i - 1]:
            cen = ks[i - 1] + (ks[i] - ks[i - 1]) * (ms[i - 1] - 0.5) / (ms[i - 1] - ms[i])
            break
    if cen is None:
        return None
    if len(q) >= 4:
        s0 = max((ks.max() - ks.min()) / 4, 1e-9)
        r = least_squares(lambda x: 1 - norm.cdf((ks - x[0]) / max(x[1], 1e-12)) - ms, [cen, s0],
                          bounds=([ks.min() - 10 * s0, 1e-9], [ks.max() + 10 * s0, 100 * s0]))
        if r.success and abs(r.x[0] - cen) < 2 * s0:
            return float(r.x[0]), float(r.x[1]), len(q), "fit"
    return float(cen), None, len(q), "interp"


def front_event(fr, series, after):
    evs = {}
    for m in fr["mk"]:
        if m["series"] == series and m["close"] >= after:
            evs.setdefault(m["event"], m["close"])
    return min(evs.items(), key=lambda kv: kv[1])[0] if evs else None


# =============================================================================================== section 0
P("=" * 100)
P("SECTION 0  data extents")
P(f"frames ok: {len(FR)}   first {Zm(FR[0]['ts'])}   last {Zm(FR[-1]['ts'])}")
gaps = np.diff([f['ts'] for f in FR]) / 60
P(f"frame spacing minutes: median {np.median(gaps):.1f}  max {gaps.max():.1f}")
tp = TAPE["KXHHGASFUTURE"]
P(f"perp tape rows (HH): {len(tp)}   first {Zs(tp[0][0])}   last {Zs(tp[-1][0])}")
P(f"candle files: hourly, HH last candle ts {Zs(CAND['KXHHGASFUTURE'][-1][0])}")

# =============================================================================================== section 1
P("=" * 100)
P("SECTION 1  what is listed (latest frame) and when the daily events were first seen (all frames)")
last = FR[-1]
P(f"latest frame {Zm(last['ts'])}")
fam = ["KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXWTI", "KXBRENTD", "KXNATGASD", "KXGOLDW", "KXSILVERW", "KXCOPPERW",
       "KXWTIW", "KXBRENTW", "KXNATGASW", "KXGOLDMON", "KXSILVERMON", "KXCOPPERMON", "KXBRENTMON", "KXNATGASMON",
       "KXWTIDIRY", "KXGOLDDIRY", "KXAAAGASD", "KXAAAGASW", "KXDIESELD", "KXDIESELW", "KXDIESELMON"]
ev = {}
for m in last["mk"]:
    if m["series"] in fam:
        e = ev.setdefault(m["event"], {"s": m["series"], "n": 0, "close": m["close"], "exp": m["exp"], "open": m["open"],
                                       "fee": tuple(m["fee"])})
        e["n"] += 1
P(f"{'event':34s} {'rungs':>5s} {'opened':>12s} {'close':>12s} {'exp':>12s} fee[type,mult,maker]")
for k, v in sorted(ev.items(), key=lambda kv: (kv[1]["close"], kv[0])):
    P(f"{k[2:]:34s} {v['n']:5d} {Zm(v['open']):>12s} {Zm(v['close']):>12s} {Zm(v['exp']):>12s} {list(v['fee'])}")
P("any event in the latest frame closing on or after 2026-12-25 00:00Z that is a DAILY series (D / KXWTI):",
  [k[2:] for k, v in ev.items() if v["s"] in ("KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXWTI", "KXBRENTD", "KXNATGASD")
   and v["close"] >= dt.datetime(2026, 12, 25, tzinfo=UTC).timestamp()] or "NONE")
P("daily events first seen with their listed `open` (lead = close - open, hours); one row per event:")
seen = {}
for fr in FR:
    for m in fr["mk"]:
        if m["series"] in ("KXGOLDD", "KXSILVERD", "KXCOPPERD", "KXWTI", "KXBRENTD", "KXNATGASD"):
            seen.setdefault(m["event"], (m["series"], m["open"], m["close"]))
for k, (s, o, c) in sorted(seen.items(), key=lambda kv: (kv[1][0], kv[1][2])):
    P(f"  {k[2:]:24s} open {Zm(o)}  close {Zm(c)}  lead {(c - o) / 3600:6.1f} h  weekday(close,UTC) {tsd(c).strftime('%a')}")

# =============================================================================================== section 2
P("=" * 100)
P("SECTION 2  perp ref freezes while the perp stays 'open' (tape, Mon 12-21 22:05Z-22:55Z) and in the weekend frames")
t0 = dt.datetime(2026, 12, 21, 22, 5, tzinfo=UTC).timestamp()
t1 = dt.datetime(2026, 12, 21, 22, 55, tzinfo=UTC).timestamp()
P(f"{'perp':16s} {'rows':>5s} {'distinct ref values 22:05-22:55Z':>34s} {'first ref change after 22:55Z':>30s} {'snap open flag at the 22:17 and 22:49 frames':>44s}")
for k in ["KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXHHGASFUTURE", "KXBRENTFUTURE", "KXWTIFUTURE", "KXRBOBFUTURE",
          "KXDIESELFUTURE"]:
    rows = [r for r in TAPE[k] if t0 <= r[0] <= t1]
    refs = sorted(set(r[4] for r in rows))
    after = [r for r in TAPE[k] if r[0] > t1]
    fc = None
    base = rows[-1][4] if rows else None
    for r in after:
        if r[4] != base:
            fc = r[0]
            break
    flags = []
    for fr in FR:
        z = tsd(fr["ts"])
        if z.day == 21 and ((z.hour == 22 and z.minute in range(10, 56))):
            flags.append(fr["pp"][k]["open"])
    P(f"{k:16s} {len(rows):5d} {len(refs):34d} {Zs(fc) if fc else 'none':>30s} {str(flags):>44s}")
P("weekend frames (Sat 12-19 23:36Z .. Sun 12-20 22:29Z): number of consecutive-frame ref changes / frames, and open flags")
wk = [f for f in FR if dt.datetime(2026, 12, 19, 23, 0, tzinfo=UTC).timestamp() <= f["ts"] <= dt.datetime(2026, 12, 20, 22, 40, tzinfo=UTC).timestamp()]
for k in ["KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXHHGASFUTURE", "KXBRENTFUTURE", "KXWTIFUTURE"]:
    rr = [f["pp"][k]["ref"] for f in wk]
    ch = sum(1 for a, b in zip(rr, rr[1:]) if a != b)
    P(f"  {k:16s} frames {len(wk)}  ref changes {ch}  open flags set {sorted(set(f['pp'][k]['open'] for f in wk))}")

# =============================================================================================== section 3
P("=" * 100)
P("SECTION 3  roll / expiry calendar computed from the written rules (inputs [SRC]); compared with the dates a chart site shows")
HOL_CME = {dt.date(2026, 12, 25), dt.date(2027, 1, 1)}  # [SRC] CME Christmas settlement PDF (Dec 25 no settlement) and holiday table row New Year's 31 Dec-1 Jan
HOL_ICE = {dt.date(2026, 12, 25), dt.date(2027, 1, 1)}  # [SRC] ICE Christmas_And_New_Year_2026.pdf: Dec 25 "closed", Jan 1 "CLOSED"; Dec 28 Brent not in exception list


def isbd(d, hol):
    return d.weekday() < 5 and d not in hol


def bd_before(d, n, hol):
    """the date n business days before d (d itself need not be a business day)."""
    x = d
    k = 0
    while k < n:
        x -= dt.timedelta(days=1)
        if isbd(x, hol):
            k += 1
    return x


def cl_ltd(delivery_year, delivery_month):  # [SRC] NYMEX rulebook ch.200 rule 200102.F (paraphrase read 2026-12-22)
    py, pm = (delivery_year, delivery_month - 1) if delivery_month > 1 else (delivery_year - 1, 12)
    d25 = dt.date(py, pm, 25)
    if isbd(d25, HOL_CME):
        return bd_before(d25, 3, HOL_CME)
    prec = bd_before(d25, 1, HOL_CME)
    return bd_before(prec, 3, HOL_CME)


def ng_ltd(delivery_year, delivery_month):  # rule recalled, NOT opened (ch.220 fetch was refused); the chart-site dates below are the check
    return bd_before(dt.date(delivery_year, delivery_month, 1), 3, HOL_CME)


def brent_ltd(delivery_year, delivery_month):  # [SRC] ICE spec 219 (opened): last Business Day of the 2nd month before; if that day is the Business Day before Christmas Day or New Year's Day, the previous Business Day
    y, m = delivery_year, delivery_month - 2
    if m < 1:
        m += 12
        y -= 1
    nxt = dt.date(y + (m == 12), (m % 12) + 1, 1)
    x = nxt - dt.timedelta(days=1)
    while not isbd(x, HOL_ICE):
        x -= dt.timedelta(days=1)
    # business day before a holiday that is Christmas Day or New Year's Day
    y2 = x + dt.timedelta(days=1)
    while not isbd(y2, HOL_ICE):
        if y2 in (dt.date(y2.year, 12, 25), dt.date(y2.year, 1, 1)):
            x = bd_before(x, 1, HOL_ICE)
            break
        y2 += dt.timedelta(days=1)
    return x


CHART = {  # [SRC] tradingview.com contracts pages, 'stored copy' retrieval stamps in the note; expiry date shown there
    "CLF27": dt.date(2026, 12, 21), "CLG27": dt.date(2027, 1, 20), "CLH27": dt.date(2027, 2, 22),
    "NGF27": dt.date(2026, 12, 29), "NGG27": dt.date(2027, 1, 27), "NGH27": dt.date(2027, 2, 24),
    "BRNG27": dt.date(2026, 12, 30), "BRNH27": dt.date(2027, 1, 29),
}
calc = {"CLF27": cl_ltd(2027, 1), "CLG27": cl_ltd(2027, 2), "CLH27": cl_ltd(2027, 3), "NGF27": ng_ltd(2027, 1),
        "NGG27": ng_ltd(2027, 2), "NGH27": ng_ltd(2027, 3), "BRNG27": brent_ltd(2027, 2), "BRNH27": brent_ltd(2027, 3)}
P(f"{'contract':8s} {'computed last trade':>20s} {'chart site shows':>18s} {'match':>6s}")
for k in CHART:
    P(f"{k:8s} {calc[k].isoformat():>20s} {CHART[k].isoformat():>18s} {str(calc[k] == CHART[k]):>6s}")
P("(COMEX gold/silver/copper Dec-26 contracts: chart site shows GCZ26 and HGZ26 last trade 2026-12-29; rule not opened.)")
# Kalshi WTI roll rule [SRC] get_market KXWTI-26DEC2318 rules_secondary: 'rolling forward to the next contract 2 business days before the current contract's last trading day'
for nm, (ly, lm) in {"Feb-27 (CLG27) -> Mar-27": (2027, 2), "Jan-27 (CLF27) -> Feb-27": (2027, 1)}.items():
    ltd = cl_ltd(ly, lm)
    P(f"Kalshi WTI-ladder roll date for {nm}: 2 business days before {ltd.isoformat()} = {bd_before(ltd, 2, HOL_CME).isoformat()}")
# Kalshi RBOB/diesel perp roll weights [SRC] help.kalshi.com/en/articles/19008072: 'five equal steps between the 5th and 9th business days'
for y, m in [(2026, 12), (2027, 1)]:
    d = dt.date(y, m, 1)
    bds = []
    while d.month == m:
        if isbd(d, HOL_CME):
            bds.append(d)
        d += dt.timedelta(days=1)
    P(f"RBOB/diesel perp weight-step business days {y}-{m:02d}: 5th={bds[4].isoformat()}  6th={bds[5].isoformat()}  7th={bds[6].isoformat()}  8th={bds[7].isoformat()}  9th={bds[8].isoformat()}   (reading 'business days of the month' is my INFERENCE)")

# =============================================================================================== section 4
P("=" * 100)
P("SECTION 4  constant-one-month index hypothesis H_CM (INFERENCE) tested on the perp refs, with source prices of unknown quote time")
P("H_CM: perp ref(t) = (1-w) F1 + w F2,  w = clip((t + 30 d - E1) / (E2 - E1), 0, 1), E = last-trade date of F1, F2.")
P("It was written down as the expiry-date version BEFORE comparing with any perp ref; a delivery-month-midpoint version was also tried and is printed as ALT.")
# [SRC] chart-site prices, 'stored copy' stamps: NG 2026-12-21 20:57Z, CL 2026-12-20 23:03Z, BRN 2026-12-20 06:12Z. The page shows no quote time.
SRCPX = {
    "NATGAS": dict(stamp=dt.datetime(2026, 12, 21, 20, 57, tzinfo=UTC), F=[3.488, 3.133, 2.308], E=[dt.date(2026, 12, 29), dt.date(2027, 1, 27), dt.date(2027, 2, 24)], names="NGF27 NGG27 NGH27"),
    "WTI": dict(stamp=dt.datetime(2026, 12, 20, 23, 3, tzinfo=UTC), F=[81.25, 80.69, 79.91], E=[dt.date(2026, 12, 21), dt.date(2027, 1, 20), dt.date(2027, 2, 22)], names="CLF27 CLG27 CLH27"),
    "BRENT": dict(stamp=dt.datetime(2026, 12, 20, 6, 12, tzinfo=UTC), F=[90.02, 87.80, 85.73], E=[dt.date(2026, 12, 30), dt.date(2027, 1, 29), dt.date(2027, 2, 26)], names="BRNG27 BRNH27 BRNJ27"),
}
DELIV_MID = {"NATGAS": [dt.date(2027, 1, 16), dt.date(2027, 2, 14), dt.date(2027, 3, 16)], "WTI": [dt.date(2027, 1, 16), dt.date(2027, 2, 14), dt.date(2027, 3, 16)],
             "BRENT": [dt.date(2027, 2, 14), dt.date(2027, 3, 16), dt.date(2027, 4, 15)]}


def cm_index(F, E, t_date, horizon=30):
    tgt = t_date + dt.timedelta(days=horizon)
    for i in range(len(F) - 1):
        if tgt <= E[i + 1] or i == len(F) - 2:
            if t_date > E[i]:
                continue
            w = min(max((tgt - E[i]).days / (E[i + 1] - E[i]).days, 0.0), 1.0)
            return (1 - w) * F[i] + w * F[i + 1], w, i
    return None


def tape_ref_at(key, ts):
    rows = TAPE[PERP[key]]
    best = None
    for r in rows:
        if r[0] <= ts:
            best = r
        else:
            break
    return best


def ref_near(key, ts):
    """perp ref/cs at the latest of tape row or frame at or before ts"""
    cand = []
    r = tape_ref_at(key, ts)
    if r:
        cand.append((r[0], r[4] / FR[-1]["pp"][PERP[key]]["cs"]))
    for fr in FR:
        if fr["ts"] <= ts:
            cand.append((fr["ts"], fr["pp"][PERP[key]]["ref"] / fr["pp"][PERP[key]]["cs"]))
    return max(cand) if cand else None


P(f"{'key':7s} {'source stamp':>13s} {'F1':>8s} {'F2':>8s} {'F1-F2':>7s} {'ref used (time)':>26s} {'H_CM pred':>10s} {'w(F2)':>6s} {'ref-pred':>9s} {'ref-pred %':>10s} {'ALT pred':>9s} {'ref-ALT %':>9s}")
HCM = {}
for key, s in SRCPX.items():
    ts = s["stamp"].timestamp()
    rr = ref_near(key, ts)
    pred, w, i = cm_index(s["F"], s["E"], s["stamp"].date())
    # ALT: weights by delivery-month midpoints
    tgt = s["stamp"].date() + dt.timedelta(days=30)
    mids = DELIV_MID[key]
    wa = min(max((tgt - mids[0]).days / (mids[1] - mids[0]).days, 0), 1)
    alt = (1 - wa) * s["F"][0] + wa * s["F"][1]
    HCM[key] = (pred, rr)
    P(f"{key:7s} {s['stamp'].strftime('%m-%d %H:%M'):>13s} {s['F'][0]:8.3f} {s['F'][1]:8.3f} {s['F'][0] - s['F'][1]:7.3f} {rr[1]:10.4f} ({Zm(rr[0])}) {pred:10.4f} {w:6.3f} {rr[1] - pred:+9.4f} {100 * (rr[1] - pred) / pred:+9.2f}% {alt:9.4f} {100 * (rr[1] - alt) / alt:+8.2f}%")
P("For scale: F1-F2 as % of F1:", {k: round(100 * (s["F"][0] - s["F"][1]) / s["F"][0], 2) for k, s in SRCPX.items()})
P("Frozen/closed reference: the stamps for WTI and Brent fall in the weekend close, so their ref is the last Friday value; NG's stamp is a live Monday time.")

# ---- natgas: roll-down rate implied by the curve vs the perp's own discount to ref and its funding premium
P("-" * 100)
F, E = SRCPX["NATGAS"]["F"], SRCPX["NATGAS"]["E"]
cm = lambda dte: cm_index(F, E, dte)[0] if dte <= E[0] else None


def cm_path(d0):
    """H_CM index for natgas on date d0 using the two bracketing contracts of the 30-day-ahead target (prices held fixed)."""
    tgt = d0 + dt.timedelta(days=30)
    pairs = [(0, 1), (1, 2)]
    for a, b in pairs:
        if d0 <= E[a] or (a == 1):
            w = min(max((tgt - E[a]).days / (E[b] - E[a]).days, 0), 1)
            # if before E[a], w is relative to the pair (a,b); after E[a] pair (b, b+1) is the right one
            return (1 - w) * F[a] + w * F[b], w, a
    return None


def cm_nat(d0):
    # pair chosen by the 30-day-ahead target date (continuous at every expiry): (Jan,Feb) while target <= E[1], else (Feb,Mar)
    tgt = d0 + dt.timedelta(days=30)
    i = 0 if tgt <= E[1] else 1
    w = min(max((tgt - E[i]).days / (E[i + 1] - E[i]).days, 0), 1)
    return (1 - w) * F[i] + w * F[i + 1], w, i


P("natgas predicted path under H_CM with the stored-copy prices held FIXED (a calendar schedule, not a price forecast):")
P(f"{'date':12s} {'pair':>9s} {'w(next)':>8s} {'CM idx':>8s} {'d/day $':>8s} {'roll bps/day':>13s} {'L1 offset = F2 - CM':>20s}")
prev = None
sched = {}
d0 = dt.date(2026, 12, 20)
while d0 <= dt.date(2027, 1, 9):
    v = cm_nat(d0)
    sched[d0] = v
    d0 += dt.timedelta(days=1)
for d0, (v, w, i) in sched.items():
    nxt = sched.get(d0 + dt.timedelta(days=1))
    dd = (nxt[0] - v) if nxt else float('nan')
    # L1: ladder sits on the second contract F2 (Feb) throughout
    P(f"{d0.isoformat():12s} {'JanFeb' if i == 0 else 'FebMar':>9s} {w:8.3f} {v:8.4f} {dd:+8.4f} {1e4 * dd / v:+13.1f} {F[1] - v:+20.4f}")
P("(L1 = ladder stays on the Feb-27 price; if the ladder instead follows the same index the offset stays constant: L2.)")

# ---- observed: perp discount to ref and funding-premium proxy, tape per UTC day
P("-" * 100)
P("observed natgas perp (tape): (mid - ref)/ref in bps per UTC day, rows where the perp book is two-sided and spread < 30 bps")
byday = collections.defaultdict(list)
for t, b, a, l, r in TAPE["KXHHGASFUTURE"]:
    if b > 0 and a > b and (a - b) / ((a + b) / 2) < 0.003:
        byday[tsd(t).strftime("%m-%d")].append(1e4 * ((a + b) / 2 - r) / r)
for k, v in sorted(byday.items()):
    P(f"  {k}: rows {len(v):4d}  median {np.median(v):+7.1f} bps  p25 {np.percentile(v, 25):+7.1f}  p75 {np.percentile(v, 75):+7.1f}")
allv = [x for v in byday.values() for x in v]
P(f"  all rows {len(allv)}: median {np.median(allv):+.1f} bps")
_sched = lambda d: cm_nat(d)[0]
roll_now = 1e4 * (_sched(dt.date(2026, 12, 23)) - _sched(dt.date(2026, 12, 22))) / _sched(dt.date(2026, 12, 22))
roll_next = 1e4 * (_sched(dt.date(2026, 12, 31)) - _sched(dt.date(2026, 12, 30))) / _sched(dt.date(2026, 12, 30))
P(f"predicted roll-down bps/day on 12-22: {roll_now:+.1f}   on 12-30: {roll_next:+.1f}   ratio {roll_next / roll_now:.2f}   (prices held fixed at the stored-copy values)")
P(f"predicted CM change 12-22 -> 12-24: {_sched(dt.date(2026, 12, 24)) - _sched(dt.date(2026, 12, 22)):+.4f} $ ;  12-22 -> 12-31: {_sched(dt.date(2026, 12, 31)) - _sched(dt.date(2026, 12, 22)):+.4f} $")
P("same measure from the 30-min frames (perp bid/ask/ref in data/snaps, open flag 1, two-sided, spread < 30 bps), median (mid-ref)/ref in bps per UTC day -- this one persists in the ledger, the tape is a 24 h window:")
_fb = collections.defaultdict(list)
for fr in FR:
    p_ = fr["pp"]["KXHHGASFUTURE"]
    if p_["open"] == 1 and p_["bid"] > 0 and p_["ask"] > p_["bid"] and (p_["ask"] - p_["bid"]) / ((p_["ask"] + p_["bid"]) / 2) < 0.003:
        _fb[tsd(fr["ts"]).strftime("%m-%d")].append(1e4 * ((p_["ask"] + p_["bid"]) / 2 - p_["ref"]) / p_["ref"])
for k, v in sorted(_fb.items()):
    P(f"  {k}: frames {len(v):3d}  median {np.median(v):+7.1f} bps  min {min(v):+7.1f}  max {max(v):+7.1f}")
P("[prior note research/notes/basismr303_funding.out.txt, quoted not recomputed]: HH perp median mid-ref gap -38.6 bps; funding-window premium -33.41 bps/day (negative: shorts pay longs).")

# =============================================================================================== section 5
P("=" * 100)
P("SECTION 5  ladder-centre minus perp ref (open perp frames), by UTC day; daily-series front event; spread<=5c rungs; fit or interpolation")


def offs(key, hor="D"):
    out = []
    ser = LAD[key][hor]
    for fr in FR:
        lv, op = lvl(fr, key)
        if op != 1:
            continue
        e = front_event(fr, ser, fr["ts"] + 3 * 3600)
        if not e:
            continue
        f = fit_event(rungs_of(fr, e))
        if not f:
            continue
        out.append((fr["ts"], f[0] - lv, 1e4 * (f[0] - lv) / lv, f[3], e, lv))
    return out


OFF = {}
P(f"{'series':8s} {'UTC day':7s} {'frames':>6s} {'median offset':>14s} {'median bps':>11s} {'min':>9s} {'max':>9s}")
for key in ["NATGAS", "BRENT", "WTI", "COPPER", "GOLD", "SILVER"]:
    o = offs(key)
    OFF[key] = o
    byd = collections.defaultdict(list)
    for r in o:
        byd[tsd(r[0]).strftime("%m-%d")].append(r)
    for dk, rr in sorted(byd.items()):
        x = [r[1] for r in rr]
        b = [r[2] for r in rr]
        P(f"{key:8s} {dk:7s} {len(rr):6d} {np.median(x):+14.4f} {np.median(b):+11.1f} {min(x):+9.4f} {max(x):+9.4f}")
P("natgas: daily medians vs the L1 prediction (F2 - CM) for the same dates:")
for dk in ["12-21", "12-22"]:
    d0 = dt.date(2026, int(dk[:2]), int(dk[3:]))
    rr = [r for r in OFF["NATGAS"] if tsd(r[0]).strftime("%m-%d") == dk]
    if rr:
        P(f"  {dk}: measured median {np.median([r[1] for r in rr]):+.4f} (n {len(rr)})   L1 predicted {F[1] - cm_nat(d0)[0]:+.4f}   L2 (constant) -> same as first measured day")
# trend: OLS of offset on time (open frames, natgas, Dec 21 and later)
oo = [(r[0], r[1]) for r in OFF["NATGAS"]]
x = np.array([(a - oo[0][0]) / 86400 for a, _ in oo])
y = np.array([b for _, b in oo])
A = np.vstack([x, np.ones(len(x))]).T
sl, ic = np.linalg.lstsq(A, y, rcond=None)[0]
res = y - A @ np.array([sl, ic])
P(f"natgas open-frame offset OLS: n {len(x)}  span {x[-1]:.2f} days  slope {sl:+.4f} $/day  residual sd {res.std(ddof=2):.4f}  slope s.e. {res.std(ddof=2) / np.sqrt(((x - x.mean()) ** 2).sum()):.4f}   (L1 predicted slope over the same dates {(F[1] - cm_nat(dt.date(2026, 12, 22))[0]) - (F[1] - cm_nat(dt.date(2026, 12, 21))[0]):+.4f} $/day)")

P("-" * 100)
P("ladder horizon structure in the same frame (open perp): centre(W) - centre(D) and centre(M) - centre(D), $ and bps of ref; median over frames with both events fitted")
P(f"{'series':8s} {'pair':6s} {'n':>4s} {'median $':>10s} {'median bps':>11s} {'p25 bps':>9s} {'p75 bps':>9s}  latest-frame values")
for key in ["NATGAS", "BRENT", "COPPER", "GOLD", "SILVER"]:
    for hor in ["W", "M"]:
        diffs = []
        for fr in FR:
            lv, op = lvl(fr, key)
            if op != 1:
                continue
            ed = front_event(fr, LAD[key]["D"], fr["ts"] + 3 * 3600)
            eh = front_event(fr, LAD[key][hor], fr["ts"] + 3 * 3600)
            if not ed or not eh:
                continue
            fd, fh = fit_event(rungs_of(fr, ed)), fit_event(rungs_of(fr, eh))
            if fd and fh:
                diffs.append((fr["ts"], fh[0] - fd[0], 1e4 * (fh[0] - fd[0]) / lv))
        if diffs:
            b = [d[2] for d in diffs]
            P(f"{key:8s} {hor + '-D':6s} {len(diffs):4d} {np.median([d[1] for d in diffs]):+10.4f} {np.median(b):+11.1f} {np.percentile(b, 25):+9.1f} {np.percentile(b, 75):+9.1f}  last {Zm(diffs[-1][0])}: {diffs[-1][1]:+.4f} ({diffs[-1][2]:+.1f} bps)")
        else:
            P(f"{key:8s} {hor + '-D':6s}    0")

def hourly_vol(key, days=7):
    c = CAND[PERP[key]]
    c = [r for r in c if r[0] >= c[-1][0] - days * 86400]
    r = []
    for a, b in zip(c, c[1:]):
        if abs(b[0] - a[0] - 3600) < 1 and a[4] > 0 and b[4] > 0:
            x = math.log(b[4] / a[4])
            if x != 0:
                r.append(x)
    return float(np.std(r, ddof=1)), len(r)



# =============================================================================================== section 5b
P("=" * 100)
P("SECTION 5b  H_CM + L1 across NATGAS / BRENT / WTI: predicted ladder-minus-ref offset = F[1] - CM(t) with the stored-copy curve held fixed, vs the measured daily medians")
P("L1: the ladder's index sits on the SECOND listed contract (NG Feb-27, Brent Mar-27, WTI Feb-27 as the rules text says) and the perp ref is the constant-30-day blend.")
CURVE = {  # [SRC] chart-site stored copies; contracts in order starting with the one that is FRONT on 12-20
    "NATGAS": ([3.488, 3.133, 2.308, 2.287], [dt.date(2026, 12, 29), dt.date(2027, 1, 27), dt.date(2027, 2, 24), dt.date(2027, 3, 29)], "Jan Feb Mar Apr"),
    "BRENT": ([90.02, 87.80, 85.73, 84.08], [dt.date(2026, 12, 30), dt.date(2027, 1, 29), dt.date(2027, 2, 26), dt.date(2027, 3, 31)], "Feb Mar Apr May"),
    "WTI": ([81.25, 80.69, 79.91, 78.94], [dt.date(2026, 12, 21), dt.date(2027, 1, 20), dt.date(2027, 2, 22), dt.date(2027, 3, 22)], "Jan Feb Mar Apr"),
}


def cm_gen(F_, E_, d0, horizon=30):
    tgt = d0 + dt.timedelta(days=horizon)
    i = 0
    while i < len(F_) - 2 and tgt > E_[i + 1]:
        i += 1
    w = min(max((tgt - E_[i]).days / (E_[i + 1] - E_[i]).days, 0.0), 1.0)
    return (1 - w) * F_[i] + w * F_[i + 1], w, i


MEAS = {}
for key in CURVE:
    byd = collections.defaultdict(list)
    for r in OFF[key]:
        byd[tsd(r[0]).strftime("%m-%d")].append(r[1])
    MEAS[key] = byd
P(f"{'series':7s} {'day':6s} {'n':>3s} {'measured med':>13s} {'within-day sd':>14s} {'s.e.(med)':>10s} {'L1 predicted':>13s} {'meas-pred':>10s} {'as % of (F1-F2)':>16s}")
for key, (F_, E_, nm) in CURVE.items():
    for dk in ["12-20", "12-21", "12-22"]:
        v = MEAS[key].get(dk)
        if not v or len(v) < 5:
            continue
        d0 = dt.date(2026, int(dk[:2]), int(dk[3:]))
        pr = F_[1] - cm_gen(F_, E_, d0)[0]
        P(f"{key:7s} {dk:6s} {len(v):3d} {np.median(v):+13.4f} {np.std(v, ddof=1):14.4f} {np.std(v, ddof=1) / math.sqrt(len(v)):10.4f} {pr:+13.4f} {np.median(v) - pr:+10.4f} {100 * (np.median(v) - pr) / (F_[0] - F_[1]) if key != 'WTI' else float('nan'):16.1f}")
P("(WTI: F1 expired 12-21 so F1-F2 is not the scale; its predicted offsets are the F2->F3 weight 0.78 x w.  Brent measured on 12-20 has n<5 and is not shown.)")
P("forward schedule (prices held fixed; this is a CALENDAR of the weights, not a price forecast):")
P(f"{'date':11s} " + " ".join(f"{k + ' CM':>10s} {k[:3] + ' off':>9s} {k[:3] + ' roll bps/d':>13s}" for k in CURVE))
d0 = dt.date(2026, 12, 22)
while d0 <= dt.date(2027, 1, 9):
    cells = []
    for key, (F_, E_, nm) in CURVE.items():
        c0 = cm_gen(F_, E_, d0)[0]
        c1 = cm_gen(F_, E_, d0 + dt.timedelta(days=1))[0]
        cells.append(f"{c0:10.4f} {F_[1] - c0:+9.4f} {1e4 * (c1 - c0) / c0:+13.1f}")
    P(f"{d0.isoformat():11s} " + " ".join(cells))
    d0 += dt.timedelta(days=1)
P("scale of one-day move in the offset at today's weights (price units / day): " + ", ".join(
    f"{k} {cm_gen(v[0], v[1], dt.date(2026, 12, 23))[0] - cm_gen(v[0], v[1], dt.date(2026, 12, 22))[0]:+.4f}" for k, v in CURVE.items()))
P("short-perp carry arithmetic (7 or 8 days, bps of notional), roll-down from the schedule, funding from the prior note basismr303_funding.out.txt (quoted, not recomputed):")
for key, days, fund in [("NATGAS", 7, -33.41), ("BRENT", 8, 0.00)]:
    F_, E_, nm = CURVE[key]
    c0 = cm_gen(F_, E_, dt.date(2026, 12, 22))[0]
    tgt = dt.date(2026, 12, 22) + dt.timedelta(days=days)
    c1 = cm_gen(F_, E_, tgt)[0]
    roll = 1e4 * (c1 - c0) / c0
    # funding paid by shorts when the perp trades below ref (fund negative: longs receive)
    fpay = fund * days  # bps; negative = shorts pay
    P(f"  {key:7s} {days} d: index roll {roll:+.0f} bps (short gains {-roll:+.0f});  funding {fund:+.2f} bps/day x {days} = {fpay:+.0f} (short receives {fpay * -1 if fund > 0 else fpay:+.0f});  fees -24;  net short = {-roll + (fpay if fund < 0 else -fpay) - 24:+.0f} bps")
P("sd of a 7-8 day perp move at the 7-day hourly vol (annualised from section 7 sigma_h x sqrt(8760)):")
for key, days in [("NATGAS", 7), ("BRENT", 8)]:
    sh, _ = hourly_vol(key) if "hourly_vol" in globals() else (float("nan"), 0)
    P(f"  {key:7s} hourly {1e4 * sh:.1f} bps -> annualised {100 * sh * math.sqrt(8760):.0f}% -> {days}-day sd {1e4 * sh * math.sqrt(24 * days):.0f} bps")

# =============================================================================================== section 6
P("=" * 100)
P("SECTION 6  do the ladders' implied levels move when the perp ref is frozen?  |centre change| between consecutive frames (<=50 min apart), bps of ref")
P("frozen = the perp ref is identical in both frames; moving = it changed.  Weekly / monthly events (they trade through every halt).")
P(f"{'perp':7s} {'ladder':12s} {'frozen n':>8s} {'mean|d|':>8s} {'med|d|':>8s} {'moving n':>9s} {'mean|d|':>8s} {'med|d|':>8s} {'med ratio f/m':>14s}   (rungs per fit are few for NATGASMON/WTIDIRY: fit noise)")
for key, sers in [("NATGAS", ["M", "W"]), ("BRENT", ["M", "W"]), ("WTI", ["M"]), ("COPPER", ["M", "W"]), ("GOLD", ["M", "W"]), ("SILVER", ["M", "W"])]:
    for hor in sers:
        ser = LAD[key][hor]
        cur = []
        prev = None
        for fr in FR:
            lv = fr["pp"][PERP[key]]["ref"] / fr["pp"][PERP[key]]["cs"]
            e = front_event(fr, ser, fr["ts"] + 3600)
            f = fit_event(rungs_of(fr, e)) if e else None
            if f is None or e is None:
                prev = None
                continue
            if prev and prev[2] == e and fr["ts"] - prev[0] <= 50 * 60:
                cur.append((prev[3] == lv, 1e4 * abs(f[0] - prev[1]) / lv))
            prev = (fr["ts"], f[0], e, lv)
        fz = [x[1] for x in cur if x[0]]
        mv = [x[1] for x in cur if not x[0]]
        if fz and mv:
            P(f"{key:7s} {ser:12s} {len(fz):8d} {np.mean(fz):8.2f} {np.median(fz):8.2f} {len(mv):9d} {np.mean(mv):8.2f} {np.median(mv):8.2f} {np.median(fz) / np.median(mv):14.2f}")
        else:
            P(f"{key:7s} {ser:12s} {len(fz):8d} {'-':>8s} {'-':>8s} {len(mv):9d}")
P("Reading: ratio near 0 = the ladder level does not move while the perp ref is frozen (the market treats the index as frozen with the exchange); near 1 = it keeps moving.")
P("Caveat: 'frozen' frames are mostly the weekend (Brent/WTI/NG/copper) or silver all weekend; gold's ref moves on the weekend (section 2), so gold has few frozen frames.")

# ---- ladder level vs the source futures prices at the source stamp
P("-" * 100)
P("ladder centres (daily / weekly / monthly) at the frame nearest each source stamp, against the source F1, F2 (chart-site stored copies, quote time unknown)")
for key, hor_list in [("NATGAS", ["D", "W", "M"]), ("BRENT", ["D", "W", "M"]), ("WTI", ["D"])]:
    st = SRCPX[key]["stamp"].timestamp()
    fr = min(FR, key=lambda f: abs(f["ts"] - st))
    F_ = SRCPX[key]["F"]
    lv = fr["pp"][PERP[key]]["ref"] / fr["pp"][PERP[key]]["cs"]
    out = []
    for hor in hor_list:
        ser = LAD[key][hor]
        e = front_event(fr, ser, fr["ts"] + 3600)
        f = fit_event(rungs_of(fr, e)) if e else None
        out.append(f"{ser}: " + (f"{f[0]:.4f} (vs F1 {f[0] - F_[0]:+.3f}, vs F2 {f[0] - F_[1]:+.3f})" if f else "no fit"))
    P(f"{key:7s} frame {Zm(fr['ts'])} (stamp {SRCPX[key]['stamp'].strftime('%m-%d %H:%M')}Z, perp open flag {fr['pp'][PERP[key]]['open']}) ref {lv:.4f}  F1 {F_[0]}  F2 {F_[1]}  |  " + "  |  ".join(out))
fr = FR[-1]
P("latest frame natgas (F2 = 3.133 stored copy):", {LAD['NATGAS'][h]: round(fit_event(rungs_of(fr, front_event(fr, LAD['NATGAS'][h], fr['ts'] + 3600)))[0], 4) for h in ['D', 'W', 'M']}, "ref", round(fr['pp']['KXHHGASFUTURE']['ref'] / fr['pp']['KXHHGASFUTURE']['cs'], 4))
P("latest frame brent  (F1 90.02 / F2 87.80 stored copy):", {LAD['BRENT'][h]: round(fit_event(rungs_of(fr, front_event(fr, LAD['BRENT'][h], fr['ts'] + 3600)))[0], 3) for h in ['D', 'W', 'M']}, "ref", round(fr['pp']['KXBRENTFUTURE']['ref'] / fr['pp']['KXBRENTFUTURE']['cs'], 3))

# =============================================================================================== section 7
P("=" * 100)
P("SECTION 7  Dec 24 / Dec 31 events: width of the ladder vs a diffusion to (R1) the exchange halt and (R2) the Kalshi close.  Latest frame.")
P("R1 = source carries the last printed value forward after the exchange halt (secondary rule: 'the most recently available published data will be used').")
P("R2 = a 24/7 index keeps publishing until the Kalshi close (Kalshi market page: 'Pyth ... 24/7 index (Index.NATGAS/USD)', for dailies settling after 2026-08-31).")


def session_hours(t0, t1):
    """CME-style active hours between two epoch times: weekdays 23:00Z(prev)-22:00Z, closed Fri 22:00Z-Sun 23:00Z, closed 22:00-23:00Z daily; Dec 25 closed."""
    h = 0.0
    t = t0
    step = 300.0
    while t < t1:
        z = tsd(t + step / 2)
        wd, hr = z.weekday(), z.hour + z.minute / 60
        act = True
        if wd == 4 and hr >= 22:
            act = False
        if wd == 5:
            act = False
        if wd == 6 and hr < 23:
            act = False
        if 22 <= hr < 23:
            act = False
        if z.date() == dt.date(2026, 12, 25):
            act = False
        if act:
            h += step / 3600
        t += step
    return h


dec24 = dt.datetime(2026, 12, 24, tzinfo=UTC)
HALT = {  # [SRC] CME trading-hours page TAS early closes (Dec 24 ET): copper 12:00, silver 12:25, gold 12:30, energy 13:30; ICE Brent: settlement 13:28-13:30 ET, trading ceases 14:00 ET.  UTC = ET+5
    "GOLD": dec24 + dt.timedelta(hours=17, minutes=30), "SILVER": dec24 + dt.timedelta(hours=17, minutes=25),
    "COPPER": dec24 + dt.timedelta(hours=17), "NATGAS": dec24 + dt.timedelta(hours=18, minutes=30),
    "BRENT": dec24 + dt.timedelta(hours=19), "WTI": dec24 + dt.timedelta(hours=18, minutes=30)}
CASES = [("GOLD", "W", "KXGOLDW-26DEC2413"), ("SILVER", "W", "KXSILVERW-26DEC2413"), ("COPPER", "W", "KXCOPPERW-26DEC2413"),
         ("NATGAS", "W", "KXNATGASW-26DEC2417"), ("BRENT", "W", "KXBRENTW-26DEC2417"),
         ("GOLD", "M", "KXGOLDMON-26DEC3117"), ("SILVER", "M", "KXSILVERMON-26DEC3117"), ("COPPER", "M", "KXCOPPERMON-26DEC3117"),
         ("NATGAS", "M", "KXNATGASMON-26DEC3117"), ("BRENT", "M", "KXBRENTMON-26DEC3117")]
dec31 = dt.datetime(2026, 12, 31, tzinfo=UTC)
HALT31 = {"BRENT": dec31 + dt.timedelta(hours=20)}  # [SRC] ICE: Dec 31 trading ceases 15:00 ET = 20:00Z; CME other products 'regular close per product schedule' (hours not found)
P(f"{'event':24s} {'c':>9s} {'sd(fit)':>9s} {'sd bps':>7s} {'sigma_h bps':>11s} {'T1 act h':>9s} {'T2 act h':>9s} {'model sd1 bps':>13s} {'model sd2 bps':>13s} {'fit/sd1':>8s} {'fit/sd2':>8s}  rungs fitted  halt(R1 end) -> close")
for key, hor, e in CASES:
    f = fit_event(rungs_of(last, "K:" + e))
    close = [m["close"] for m in last["mk"] if m["event"] == "K:" + e][0]
    sh, nh = hourly_vol(key)
    lv, _ = lvl(last, key)
    h1 = (HALT31.get(key) if "26DEC31" in e and key in HALT31 else (HALT[key] if "26DEC24" in e else tsd(close)))
    h1 = h1.timestamp() if isinstance(h1, dt.datetime) else h1
    if h1 > close:
        h1 = close
    T1 = session_hours(last["ts"], h1)
    # R2: all hours until close counted as active (upper bound) after the halt, nothing counted on weekends/Dec 25 gaps -> use session hours plus post-halt hours up to close on the same day
    T2 = T1 + max(0.0, (close - h1) / 3600) if tsd(h1).date() == tsd(close).date() else T1 + session_hours(h1, close) + max(0.0, (close - h1) / 3600) * 0
    if f is None:
        P(f"{e:24s} no fit")
        continue
    c, s = f[0], f[1]
    sd1 = sh * math.sqrt(T1) * 1e4
    sd2 = sh * math.sqrt(T2) * 1e4
    sbps = 1e4 * s / c if s else float("nan")
    P(f"{e:24s} {c:9.4f} {s if s else float('nan'):9.4f} {sbps:7.0f} {1e4 * sh:11.1f} {T1:9.1f} {T2:9.1f} {sd1:13.0f} {sd2:13.0f} {sbps / sd1:8.2f} {sbps / sd2:8.2f}  {f[2]:>3d} {f[3]:>6s}   {Zm(h1)} -> {Zm(close)}")
P("R1 vs R2 differ only by the hours between the exchange halt and the Kalshi close (T2 - T1); with the fit/sd ratios above the ladder width cannot tell the two readings apart today.")
P("price difference at a rung k fit-sd from the centre, cents (centre held fixed), R1 sd vs R2 sd, for the Dec 24 17:00 ET energy weeklies:")
for key, hor, e in CASES[3:5]:
    f = fit_event(rungs_of(last, "K:" + e))
    sh, _ = hourly_vol(key)
    close = [m["close"] for m in last["mk"] if m["event"] == "K:" + e][0]
    T1 = session_hours(last["ts"], HALT[key].timestamp())
    T2 = T1 + (close - HALT[key].timestamp()) / 3600
    for k in (0.5, 1.0, 1.5):
        K = f[0] + k * sh * math.sqrt(T1) * f[0]
        p1 = 1 - norm.cdf((K - f[0]) / (sh * math.sqrt(T1) * f[0]))
        p2 = 1 - norm.cdf((K - f[0]) / (sh * math.sqrt(T2) * f[0]))
        P(f"  {e:22s} rung at +{k:.1f} sd1: P_R1 {100 * p1:5.1f}c  P_R2 {100 * p2:5.1f}c  diff {100 * (p2 - p1):+.2f}c")

# =============================================================================================== section 8
P("=" * 100)
P("SECTION 8  fee arithmetic for a taker buying the 'decided' side (C = 100 contracts), fee = ceil(0.07*C*P*(1-P)) in dollars, shown per contract in cents")
P(f"{'ask P':>6s} {'fee $ (C=100)':>14s} {'fee c/ct':>9s} {'gross to 100c':>14s} {'net c/ct':>9s}")
for p in [0.90, 0.93, 0.95, 0.96, 0.97, 0.98, 0.99]:
    fee = math.ceil(round(0.07 * 100 * p * (1 - p) * 100, 6)) / 100
    P(f"{p:6.2f} {fee:14.2f} {fee:9.2f} {100 * (1 - p):14.1f} {100 * (1 - p) - fee:9.2f}")
P("perp fee in the paper broker: 12 bps of notional per fill; round trip 24 bps. HH perp at 3.222: 24 bps = %.3f $/MMBtu." % (0.0024 * 3.222))
P("natgas roll-down carry for a short HH perp over 7 days (12-22 -> 12-29), predicted bps vs costs:")
P(f"  roll-down {roll_now:+.1f} bps/day x 7 = {roll_now * 7:+.0f} bps;  funding premium observed (prior note, quoted) -33.4 bps/day paid by shorts x 7 = -234 bps;  fees -24 bps")
P(f"  net expected = {-roll_now * 7:+.0f}(roll gain, short side) - 234 - 24 = {-roll_now * 7 - 234 - 24:+.0f} bps  [funding rate is a one-window figure; sign and size are INFERENCE, not a measurement of future payments]")
P("end")
