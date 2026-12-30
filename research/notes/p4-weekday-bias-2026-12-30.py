"""P4 weekday / regime bias of the AAA DAILY ladder's centre against the print (measurement, no bot, paper only).

Pre-registration: research/notes/p4-weekday-bias-2026-12-30.prereg.txt (written before any e was computed).
Run from anywhere:  python3 -I research/notes/p4-weekday-bias-2026-12-30.py > research/notes/p4-weekday-bias-2026-12-30.out.txt
Read-only: reads data/ through engine.panel, writes nothing. Deterministic (no clock, no randomness): two runs are byte-identical
as long as data/ is not synced in between.
"""
import calendar
import collections
import datetime
import hashlib
import math
import os
import sys
from pathlib import Path
from statistics import NormalDist, median

ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
from engine.fees import fee_per_contract, kalshi_fee  # noqa: E402

try:
    import zoneinfo
    ET = zoneinfo.ZoneInfo("America/New_York")
except Exception:  # pragma: no cover
    ET = None

DATA = "data"
SERIES = ("KXAAAGASD", "KXDIESELD")
LEADS_CONF = (18, 6)           # the 40 confirmatory cells
LEADS_EXPL = (12,)             # exploratory lead
LEADS_ALL = (18, 12, 6)
STALE_S = 5400                 # decision frame at most 90 min before the target
MIN_INTERIOR = 4
MIN_CLUSTERS = 8
BAR = 3.0
MAX_GAP = 0.01                 # crossing pair strike gap, dollars (2 steps of 0.5c)
FLAT_C = 0.1                   # |previous change| < 0.1c = flat
BIAS_MIN_C = 0.5
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
N_EXPLORATORY_TOTAL = 77
EXPL_BAR = NormalDist().inv_cdf(1 - 0.05 / (2 * N_EXPLORATORY_TOTAL))
CONF_BONF = NormalDist().inv_cdf(1 - 0.05 / (2 * 40))


# ------------------------------------------------------------------------------------------ pure helpers
def ticker_date(event):
    """'K:KXAAAGASD-26DEC29' -> date(2026, 12, 29)."""
    s = event.split("-")[-1]
    return datetime.date(2000 + int(s[:2]), MONTHS[s[2:5]], int(s[5:]))


def weekday_et(close_ts):
    """Weekday of the event date D: the US Eastern weekday of (close + 60 s). The close is 23:59 ET of D-1 (03:59Z summer,
    04:59Z winter), so +60 s is 00:00 ET of D. The literal Eastern weekday of the close timestamp itself is D-1's."""
    return datetime.datetime.fromtimestamp(close_ts + 60, ET).strftime("%A")


def utc_date(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).date()


def ladder_centre(rungs):
    """rungs: [(strike, yb, ya)] two-sided (ya >= yb). Returns dict(centre, k_lo, k_hi, gap, ncross, n_interior) or dict(reason=...).
    Centre = first (lowest-strike) adjacent pair with mid_i >= 0.5 > mid_{i+1}, linear in the strike."""
    r = sorted(rungs)
    mids = [(yb + ya) / 2.0 for _, yb, ya in r]
    n_int = sum(1 for m in mids if 0.02 - 1e-9 <= m <= 0.98 + 1e-9)
    if n_int < MIN_INTERIOR:
        return {"reason": "<4 interior rungs", "n_interior": n_int}
    cross = [i for i in range(len(r) - 1) if mids[i] >= 0.5 > mids[i + 1]]
    if not cross:
        return {"reason": "no 0.5 crossing", "n_interior": n_int}
    i = cross[0]
    gap = r[i + 1][0] - r[i][0]
    if gap > MAX_GAP + 1e-9:
        return {"reason": "crossing gap > 1 c", "n_interior": n_int}
    c = r[i][0] + (mids[i] - 0.5) / (mids[i] - mids[i + 1]) * gap
    return {"centre": c, "k_lo": r[i][0], "k_hi": r[i + 1][0], "m_lo": mids[i], "m_hi": mids[i + 1], "gap": gap,
            "ncross": len(cross), "n_interior": n_int, "i": i, "sorted": r}


def cluster_stats(pairs):
    """pairs: [(cluster key, value)]. Cluster mean per key, then t of the mean of cluster means."""
    g = collections.defaultdict(list)
    for k, v in pairs:
        g[k].append(v)
    vals = [sum(x) / len(x) for _, x in sorted(g.items())]
    n = len(vals)
    out = {"n_ev": len(pairs), "n_cl": n, "mean": (sum(vals) / n) if n else float("nan"), "se": float("nan"), "t": float("nan")}
    if n >= 2:
        m = out["mean"]
        sd = math.sqrt(sum((v - m) ** 2 for v in vals) / (n - 1))
        out["sd"] = sd
        out["se"] = sd / math.sqrt(n)
        out["t"] = m / out["se"] if out["se"] > 0 else float("nan")
    return out


def prev_change(series_prints, d, T):
    """Previous print change (cents) known at time T for an event dated d. series_prints: {date: (v, settle_ts)}.
    Latest known date L < d with settle ts <= T; change = v(L) - v(L-1), both settled by T. Returns (change_c, lag_days) or None.
    lag_days = (d - L) - 1: 0 when D-1's print was already settled at T, 1 when only D-2's was."""
    known = [x for x, (v, ts) in series_prints.items() if x < d and ts <= T]
    if not known:
        return None
    L = max(known)
    prev = L - datetime.timedelta(days=1)
    if prev not in series_prints or series_prints[prev][1] > T:
        return None
    return (series_prints[L][0] - series_prints[prev][0]) * 100.0, (d - L).days - 1


def sign_regime(ch):
    return "up" if ch >= FLAT_C - 1e-9 else ("down" if ch <= -FLAT_C + 1e-9 else "flat")


def exec_event(ev, ebar):
    """Executable test on one event (see prereg). Returns the event's mean net per contract in cents or None (no rung)."""
    c, v = ev["centre"], ev["print"]
    nets = []
    for K, yb, ya, mk in ev["rungs"]:
        if ebar > 0 and c < K <= c + ebar / 100.0 + 1e-12:
            ask = ya
            if not (0.01 - 1e-9 <= ask <= 0.99 + 1e-9):
                continue
            pay = 1.0 if v - K > 1e-9 else 0.0
        elif ebar < 0 and c + ebar / 100.0 - 1e-12 <= K < c:
            ask = 1.0 - yb
            if not (0.01 - 1e-9 <= ask <= 0.99 + 1e-9):
                continue
            pay = 1.0 if v - K <= 1e-9 else 0.0
        else:
            continue
        nets.append((pay - ask - fee_per_contract(None, mk, ask)) * 100.0)
    return (sum(nets) / len(nets)) if nets else None


def exec_cell(evs, ebar):
    pairs, traded, no_rung = [], 0, 0
    for ev in evs:
        x = exec_event(ev, ebar)
        if x is None:
            no_rung += 1
        else:
            traded += 1
            pairs.append((ev["cluster"], x))
    st = cluster_stats(pairs)
    st["traded"], st["no_rung"] = traded, no_rung
    return st


# ------------------------------------------------------------------------------------------ selftest
def selftest():
    ok = True

    def chk(name, cond, detail=""):
        nonlocal ok
        print("  selftest %-58s %s %s" % (name, "ok" if cond else "FAIL", detail))
        ok = ok and cond

    print("SELFTEST")
    # 1. two-rung hand case: mids .62 and .38 at 3.340 / 3.345 -> centre 3.3425
    r = ladder_centre([(3.33, 0.99, 0.99), (3.335, 0.80, 0.82), (3.34, 0.61, 0.63), (3.345, 0.37, 0.39), (3.35, 0.15, 0.17), (3.355, 0.02, 0.04)])
    chk("hand case mids .62/.38 -> centre 3.3425", abs(r["centre"] - 3.3425) < 1e-9, "centre=%.6f" % r["centre"])
    # 2. linear synthetic ladder, known centre 3.35 exactly
    lin = []
    for j in range(21):
        K = round(3.30 + 0.005 * j, 4)
        m = 1.0 - (K - 3.30) / 0.10
        lin.append((K, m - 0.01, m + 0.01))
    r = ladder_centre(lin)
    chk("linear ladder, known centre 3.35", abs(r["centre"] - 3.35) < 1e-9, "centre=%.8f ncross=%d" % (r["centre"], r["ncross"]))
    # 3. normal-cdf ladder rounded to the 1c quote tick, known mean 3.3425 sd 2c: centre within 0.3c
    nd = NormalDist(3.3425, 0.02)
    ng = []
    for j in range(21):
        K = round(3.30 + 0.005 * j, 4)
        m = round(1.0 - nd.cdf(K), 2)
        ng.append((K, max(0.0, m - 0.01), min(1.0, m + 0.01)))
    r = ladder_centre(ng)
    chk("normal ladder (1c ticks), known centre 3.3425 within 0.3c", abs(r["centre"] - 3.3425) < 0.003, "centre=%.5f" % r["centre"])
    # 4. skip rules
    chk("fewer than 4 interior rungs is dropped", ladder_centre(lin[:3] + [(3.5, 0.0, 0.01)]).get("reason") == "<4 interior rungs")
    chk("no crossing is dropped", ladder_centre([(3.3 + 0.005 * j, 0.80, 0.82) for j in range(6)]).get("reason") == "no 0.5 crossing")
    holey = [x for x in lin if abs(x[0] - 3.35) > 0.0049 and abs(x[0] - 3.345) > 0.0049 and abs(x[0] - 3.355) > 0.0049]
    chk("crossing gap > 1c (missing rungs) is dropped", ladder_centre(holey).get("reason") == "crossing gap > 1 c")
    # 5. weekday mapping on two known dates (hand-derived: 2026-12-25 is a Friday)
    c1 = float(calendar.timegm((2026, 12, 29, 4, 59, 0)))   # D = Tue 12-29, close 23:59 EST on Mon 12-28
    c2 = float(calendar.timegm((2026, 8, 22, 3, 59, 0)))    # D = Sat 08-22, close 23:59 EDT on Fri 08-21
    chk("weekday 2026-12-29 close 04:59Z -> Tuesday", weekday_et(c1) == "Tuesday", weekday_et(c1))
    chk("weekday 2026-08-22 close 03:59Z (EDT) -> Saturday", weekday_et(c2) == "Saturday", weekday_et(c2))
    chk("ticker date agrees (12-29 / 08-22)", ticker_date("K:KXAAAGASD-26DEC29") == datetime.date(2026, 12, 29) and ticker_date("K:KXDIESELD-26AUG22") == datetime.date(2026, 8, 22))
    chk("UTC date of the close = D", utc_date(c1) == datetime.date(2026, 12, 29) and utc_date(c2) == datetime.date(2026, 8, 22))
    # 6. cluster t on known numbers: 1..8 -> mean 4.5, sd 2.44949, t = 5.196
    st = cluster_stats([(i, float(i)) for i in range(1, 9)])
    chk("cluster t of 1..8 = 5.196", abs(st["t"] - 5.196152) < 1e-4, "t=%.6f" % st["t"])
    st = cluster_stats([("a", 1.0), ("a", 3.0), ("b", 2.0), ("c", 5.0)])   # cluster means 2, 2, 5
    chk("cluster means (gas+diesel of a date are one cluster)", st["n_cl"] == 3 and abs(st["mean"] - 3.0) < 1e-12, "n_cl=%d mean=%.3f" % (st["n_cl"], st["mean"]))
    # 7. fee check: 100 contracts at 0.50 -> $1.75
    chk("taker fee 100 @ 0.50 = $1.75", abs(kalshi_fee(0.5, 100) - 1.75) < 1e-12)
    # 8. previous change has no look-ahead: D-1 settles after T -> the D-2 minus D-3 pair is used
    d = datetime.date(2026, 12, 10)
    day = lambda k: d - datetime.timedelta(days=k)  # noqa: E731
    sp = {day(1): (3.30, 1000.0), day(2): (3.20, 500.0), day(3): (3.10, 100.0)}
    pc0 = prev_change(sp, d, 800.0)
    chk("T before D-1 settles -> lagged pair (D-2)-(D-3) = +10c, lag 1", pc0 is not None and abs(pc0[0] - 10.0) < 1e-9 and pc0[1] == 1)
    pc = prev_change(sp, d, 1200.0)
    chk("T after D-1 settles -> pair D-1 minus D-2 = +10c, lag 0", pc is not None and abs(pc[0] - 10.0) < 1e-9 and pc[1] == 0)
    chk("sign regime cut at 0.1c", sign_regime(0.1) == "up" and sign_regime(0.05) == "flat" and sign_regime(-0.1) == "down" and sign_regime(-0.09) == "flat")
    # 9. executable test on a hand case: centre 3.3425, ebar +0.6c, rungs 3.345 (YES ask .40) and 3.35: only 3.345 is in (centre, centre+0.6c]
    mk = {"fee": ["k", 1.0, 0]}
    ev = {"centre": 3.3425, "print": 3.3480, "rungs": [(3.34, 0.60, 0.62, mk), (3.345, 0.36, 0.40, mk), (3.35, 0.15, 0.17, mk)], "cluster": 1}
    x = exec_event(ev, 0.6)
    want = (1.0 - 0.40 - fee_per_contract(None, mk, 0.40)) * 100.0
    chk("executable YES on the one rung in (centre, centre+0.6c]", x is not None and abs(x - want) < 1e-9, "net=%.4fc (hand: 1-0.40-fee(0.40)=%.4fc)" % (x, want))
    ev2 = dict(ev, print=3.3400)
    x = exec_event(ev2, -0.6)   # ebar<0: rungs with centre-0.6c <= K < centre : 3.34 (3.3365 <= 3.34 < 3.3425), NO ask = 1-0.60 = 0.40, pays (print<=3.34)
    want = (1.0 - 0.40 - fee_per_contract(None, mk, 0.40)) * 100.0
    chk("executable NO on the one rung in [centre-0.6c, centre)", x is not None and abs(x - want) < 1e-9, "net=%.4fc" % x)
    print("  selftest overall: %s" % ("PASS" if ok else "FAIL"))
    return ok


# ------------------------------------------------------------------------------------------ data
def load():
    P = panel.prints(DATA)
    H = panel.history_markets(DATA)
    hist_events = set(x["m"].get("event") for x in H.values())
    events = []
    for e, p in sorted(P.items(), key=lambda kv: (kv[1].get("close") or 0, kv[0])):
        if p.get("series") in SERIES and p.get("v") is not None:
            events.append({"event": e, "series": p["series"], "close": float(p["close"]), "print": float(p["v"]), "settle_ts": float(p["ts"]),
                           "date": ticker_date(e), "sample": "history" if e in hist_events else "recorded"})
    return P, H, events


def collect_frames(events, sample):
    """{event: [(ts, [market rows of that event])]} in time order, from the history frames or the recorded frames."""
    evs = [x for x in events if x["sample"] == sample]
    want = set(x["event"] for x in evs)
    t0 = min(x["close"] for x in evs) - 30 * 3600
    t1 = max(x["close"] for x in evs)
    it = panel.history_frames(DATA, start=t0, end=t1) if sample == "history" else panel.frames(DATA, start=t0, end=t1, fine=True)
    store = collections.defaultdict(list)
    for f in it:
        if f.get("ok") is False:
            continue
        by = collections.defaultdict(list)
        for m in f.get("markets") or []:
            if m.get("event") in want:
                by[m["event"]].append(m)
        for e, rows in by.items():
            store[e].append((float(f["ts"]), rows))
    for e in store:
        store[e].sort(key=lambda x: x[0])
    return store


def decide(ev, lead, store, hygiene):
    """Returns (record or None, reason)."""
    target = ev["close"] - 3600.0 * lead
    fr = [x for x in store.get(ev["event"], []) if x[0] <= target + 1e-6]
    if not fr:
        return None, "no frame holding the event (not yet listed)"
    ts, rows = fr[-1]
    if target - ts > STALE_S:
        return None, "last frame older than 90 min"
    seen, two = set(), []
    for m in rows:
        if m["id"] in seen:
            hygiene["dup_ids"] += 1
            continue
        seen.add(m["id"])
        yb, ya, st = m.get("yb"), m.get("ya"), (m.get("strike") or {}).get("floor")
        if yb is None or ya is None or st is None:
            continue
        if ya < yb - 1e-9:
            hygiene["crossed"] += 1
            continue
        two.append((float(st), float(yb), float(ya), m))
    res = ladder_centre([(k, b, a) for k, b, a, _ in two])
    if "centre" not in res:
        return None, res["reason"]
    if res["ncross"] > 1:
        hygiene["multi_cross"] += 1
    c = res["centre"]
    v = ev["print"]
    e_c = (v - c) * 100.0
    inside = res["k_lo"] + 1e-9 < v <= res["k_hi"] + 1e-9
    where = "inside" if inside else ("below" if v <= res["k_lo"] + 1e-9 else "above")
    steps = [b[0] - a[0] for a, b in zip(res["sorted"], res["sorted"][1:])]
    rec = dict(ev, lead=lead, frame_ts=ts, centre=c, e=e_c, where=where, gap=res["gap"], k_lo=res["k_lo"], k_hi=res["k_hi"],
               m_lo=res["m_lo"], m_hi=res["m_hi"], i=res["i"], xspread=100.0 * ((res["sorted"][res["i"]][2] - res["sorted"][res["i"]][1]) + (res["sorted"][res["i"] + 1][2] - res["sorted"][res["i"] + 1][1])) / 2.0, n_two=len(two), n_int=res["n_interior"], cluster=utc_date(ev["close"]),
               weekday=weekday_et(ev["close"]), rungs=[(k, b, a, m) for k, b, a, m in two], steps=steps, sorted=res["sorted"])
    return rec, "ok"


# ------------------------------------------------------------------------------------------ printing helpers
def fmt(x, nd=3):
    return "nan" if x is None or (isinstance(x, float) and math.isnan(x)) else ("%+.*f" % (nd, x))


def cell_row(label, recs, ebar_exec=True, bar=BAR):
    """One table line + the cell dict. recs = events of the cell."""
    st = cluster_stats([(r["cluster"], r["e"]) for r in recs])
    if st["n_cl"] < MIN_CLUSTERS:
        return "  %-34s n_ev %3d  n_cl %3d   n too small" % (label, st["n_ev"], st["n_cl"]), st
    mabs = sum(abs(r["e"]) for r in recs) / len(recs)
    flag = "CLEARS" if abs(st["t"]) >= bar else ""
    return ("  %-34s n_ev %3d  n_cl %3d  mean e %8.3fc  SE %6.3f  t %7.2f  mean|e| %5.2fc  %s" % (label, st["n_ev"], st["n_cl"], st["mean"], st["se"], st["t"], mabs, flag)).rstrip(), st


def main():
    ok = selftest()
    if not ok:
        print("SELFTEST FAILED: stop")
        sys.exit(1)
    prereg = Path("research/notes/p4-weekday-bias-2026-12-30.prereg.txt")
    print("\nPREREG md5 %s  (%s)" % (hashlib.md5(prereg.read_bytes()).hexdigest(), prereg.name))
    P, H, events = load()
    print("DATA: %d prints for %s; last close date %s; history sample %d events, recorded sample %d events" % (
        len(events), "+".join(SERIES), max(e["date"] for e in events),
        sum(1 for e in events if e["sample"] == "history"), sum(1 for e in events if e["sample"] == "recorded")))
    print("CONFIGURATION: leads confirmatory %s h, exploratory %s h; stale cap %d s; >= %d interior rungs; >= %d clusters; bar t >= %.1f; flat < %.1fc; Bonferroni z for 40 tests = %.3f; "
          "exploratory bar for %d tests = %.3f" % (LEADS_CONF, LEADS_EXPL, STALE_S, MIN_INTERIOR, MIN_CLUSTERS, BAR, FLAT_C, CONF_BONF, N_EXPLORATORY_TOTAL, EXPL_BAR))

    hyg = collections.Counter()
    # print-vs-rung-result hygiene (history rungs)
    pv = {e["event"]: e["print"] for e in events}
    dis = tot = 0
    for x in H.values():
        m = x["m"]
        if m.get("series") in SERIES and m.get("event") in pv and (m.get("strike") or {}).get("floor") is not None and x.get("res") is not None:
            tot += 1
            if (1.0 if pv[m["event"]] - m["strike"]["floor"] > 1e-9 else 0.0) != float(x["res"]):
                dis += 1
    print("HYGIENE history rungs: %d with a result; result disagrees with (print > strike): %d" % (tot, dis))
    wd_mismatch = sum(1 for e in events if weekday_et(e["close"]) != DAYS[e["date"].weekday()])
    print("HYGIENE weekday (Eastern, close+60s) vs ticker date weekday mismatches: %d of %d events" % (wd_mismatch, len(events)))
    lags = sorted((e["settle_ts"] - e["close"]) / 3600.0 for e in events)
    print("HYGIENE settle lag after close (h): min %.2f median %.2f max %.2f" % (lags[0], lags[len(lags) // 2], lags[-1]))
    print("HYGIENE close time UTC (hh:mm) counts: %s" % dict(sorted(collections.Counter(datetime.datetime.fromtimestamp(e["close"], datetime.timezone.utc).strftime("%H:%M") for e in events).items())))

    stores = {s: collect_frames(events, s) for s in ("history", "recorded")}
    print("FRAMES: history events with any frame %d, recorded events with any frame %d" % (len(stores["history"]), len(stores["recorded"])))

    # series print tables for regimes
    sp = {s: {e["date"]: (e["print"], e["settle_ts"]) for e in events if e["series"] == s} for s in SERIES}
    dchg = {}
    med = {}
    for s in SERIES:
        ds = sorted(sp[s])
        ch = [abs(sp[s][b][0] - sp[s][a][0]) * 100.0 for a, b in zip(ds, ds[1:]) if (b - a).days == 1]
        dchg[s] = ch
        med[s] = median(ch)
    print("PRINT CHANGES (descriptive): consecutive-date one-day |change| count / median (c): %s" % ", ".join("%s %d / %.3f" % (s, len(dchg[s]), med[s]) for s in SERIES))

    # decisions
    recs = {}      # (sample, series, lead) -> [rec]
    drops = collections.defaultdict(collections.Counter)
    tot_ev = collections.Counter()
    for sample in ("history", "recorded"):
        for s in SERIES:
            for lead in LEADS_ALL:
                key = (sample, s, lead)
                recs[key] = []
                for ev in [x for x in events if x["sample"] == sample and x["series"] == s]:
                    tot_ev[key] += 1
                    r, why = decide(ev, lead, stores[sample], hyg)
                    if r is None:
                        drops[key][why] += 1
                        continue
                    pc = prev_change(sp[s], ev["date"], r["frame_ts"])
                    if pc is None:
                        r["prev"], r["lag"], r["sign"], r["size"] = None, None, None, None
                    else:
                        r["prev"], r["lag"] = pc
                        r["sign"] = sign_regime(pc[0])
                        r["size"] = "big" if abs(pc[0]) >= med[s] - 1e-12 else "small"
                    recs[key].append(r)
    print("HYGIENE duplicate market ids in chosen frames: %d; crossed quotes (ya < yb) in chosen frames: %d; events with several 0.5 crossings (first pair used): %d" % (hyg["dup_ids"], hyg["crossed"], hyg["multi_cross"]))

    print("\n=== 1. EVENT COUNTS: events with a usable decision frame, and drops by reason (history = hourly CLOSING quotes; recorded = book at the frame instant) ===")
    for sample in ("history", "recorded"):
        for s in SERIES:
            for lead in LEADS_ALL:
                key = (sample, s, lead)
                dr = "; ".join("%s: %d" % (k, v) for k, v in sorted(drops[key].items())) or "none"
                print("  %-8s %-9s lead %2d h: events %3d  usable %3d  dropped %3d  [%s]" % (sample, s, lead, tot_ev[key], len(recs[key]), tot_ev[key] - len(recs[key]), dr))
    nreg = collections.Counter()
    for key, rs in recs.items():
        for r in rs:
            nreg[(key, "none" if r["prev"] is None else ("D-1 pair" if r["lag"] == 0 else "lagged D-2 pair"))] += 1
    print("  previous-change source among usable history events: " + "; ".join("%s lead %d: %s" % (k[0][1], k[0][2], "%s %d" % (k[1], v)) for k, v in sorted(nreg.items(), key=lambda kv: (kv[0][0][1], kv[0][0][2], kv[0][1])) if k[0][0] == "history"))

    print("\n=== 2. UNCONDITIONAL e = print - centre (cents), by sample, series and lead (descriptive; the typical miss next to the 0.005 strike step and the 1c quote tick) ===")
    for sample in ("history", "recorded"):
        for s in SERIES:
            for lead in LEADS_ALL:
                rs = recs[(sample, s, lead)]
                if not rs:
                    print("  %-8s %-9s lead %2d h: no usable event" % (sample, s, lead))
                    continue
                es = [r["e"] for r in rs]
                st = cluster_stats([(r["cluster"], r["e"]) for r in rs])
                rm = math.sqrt(sum(x * x for x in es) / len(es))
                steps = [x for r in rs for x in r["steps"]]
                gaps = [r["gap"] for r in rs]
                share = collections.Counter(r["where"] for r in rs)
                tt = "t %6.2f SE %.3f" % (st["t"], st["se"]) if st["n_cl"] >= MIN_CLUSTERS else "n too small for t"
                print("  %-8s %-9s lead %2d h: n %3d  mean e %+7.3fc  rmse %6.3fc  mean|e| %6.3fc  median e %+7.3fc  %s  | strike step median %.2fc, crossing gap median %.2fc | print inside centre bracket %.1f%% (%d/%d), below %d, above %d | spread of the two crossing rungs (ya-yb): mean %.2fc median %.2fc" % (
                    sample, s, lead, len(rs), st["mean"], rm, sum(abs(x) for x in es) / len(es), median(es), tt, median(steps) * 100, median(gaps) * 100,
                    100.0 * share["inside"] / len(rs), share["inside"], len(rs), share["below"], share["above"],
                    sum(r["xspread"] for r in rs) / len(rs), median([r["xspread"] for r in rs])))
    print("  pooled gas+diesel per lead, history (cluster = UTC close date, cluster value = mean e of the date's events):")
    pooled_unc = {}
    for lead in LEADS_ALL:
        rs = recs[("history", "KXAAAGASD", lead)] + recs[("history", "KXDIESELD", lead)]
        if not rs:
            print("    lead %2d h: no usable event" % lead)
            continue
        st = cluster_stats([(r["cluster"], r["e"]) for r in rs])
        pooled_unc[lead] = st
        tt = "t %6.2f SE %.3f" % (st["t"], st["se"]) if st["n_cl"] >= MIN_CLUSTERS else "n too small"
        print("    lead %2d h: n_ev %3d  n_cl %3d  mean e %+7.3fc  %s%s" % (lead, st["n_ev"], st["n_cl"], st["mean"], tt, "  CLEARS(exploratory bar)" if st["n_cl"] >= MIN_CLUSTERS and abs(st["t"]) >= EXPL_BAR else ""))

    # ------------------------------------------------------------ cells
    clearing = []     # (family, label, evs, st, confirmatory)
    scored_conf = []  # (|t|, label, mean, n_cl) of every scored confirmatory cell

    def run_cells(title, cells, confirmatory, bar):
        print("\n" + title)
        for label, evs in cells:
            line, st = cell_row(label, evs, bar=bar)
            print(line)
            if confirmatory and st["n_cl"] >= MIN_CLUSTERS:
                scored_conf.append((abs(st["t"]), label, st["mean"], st["n_cl"]))
            if st["n_cl"] >= MIN_CLUSTERS and abs(st["t"]) >= (BAR if confirmatory else EXPL_BAR) - 1e-12:
                clearing.append((label, evs, st, confirmatory))

    for lead in LEADS_CONF:
        for s in SERIES:
            rs = recs[("history", s, lead)]
            run_cells("=== 3. WEEKDAY CELLS, history sample, %s, lead %d h (confirmatory; weekday = Eastern weekday of the event date D, close 23:59 ET on D-1) ===" % (s, lead),
                      [("%s %s %dh" % (d[:3], s[2:5], lead), [r for r in rs if r["weekday"] == d]) for d in DAYS], True, BAR)
    for lead in LEADS_CONF:
        for s in SERIES:
            rs = recs[("history", s, lead)]
            run_cells("=== 4. SIGN-REGIME CELLS, history sample, %s, lead %d h (confirmatory; previous change known at the decision frame) ===" % (s, lead),
                      [("prev %s %s %dh" % (g, s[2:5], lead), [r for r in rs if r["sign"] == g]) for g in ("up", "flat", "down")], True, BAR)
    for lead in LEADS_EXPL:
        for s in SERIES:
            rs = recs[("history", s, lead)]
            run_cells("=== 5a. EXPLORATORY weekday cells, history sample, %s, lead %d h ===" % (s, lead),
                      [("%s %s %dh" % (d[:3], s[2:5], lead), [r for r in rs if r["weekday"] == d]) for d in DAYS], False, EXPL_BAR)
            run_cells("=== 5b. EXPLORATORY sign-regime cells, history sample, %s, lead %d h ===" % (s, lead),
                      [("prev %s %s %dh" % (g, s[2:5], lead), [r for r in rs if r["sign"] == g]) for g in ("up", "flat", "down")], False, EXPL_BAR)
    for lead in (6, 12):
        for s in SERIES:
            rs = recs[("history", s, lead)]
            run_cells("=== 5c. EXPLORATORY size split (|previous change| >= series median %.3fc = big), history sample, %s, lead %d h ===" % (med[s], s, lead),
                      [("prev %s %s %dh" % (g, s[2:5], lead), [r for r in rs if r["size"] == g]) for g in ("big", "small")], False, EXPL_BAR)
    for s in SERIES:    # unconditional exploratory rows get their own clearing check
        for lead in LEADS_ALL:
            rs = recs[("history", s, lead)]
            st = cluster_stats([(r["cluster"], r["e"]) for r in rs])
            if st["n_cl"] >= MIN_CLUSTERS and abs(st["t"]) >= EXPL_BAR:
                clearing.append(("unconditional %s %dh" % (s[2:5], lead), rs, st, False))

    # ------------------------------------------------------------ executable test
    print("\n=== 6. EXECUTABLE TEST, every cell with |t| >= its bar and >= 8 clusters (taker at the ask, net of taker fee, cents a contract; ebar is the cell's own mean e: in-sample, optimistic) ===")
    conf_pass = []
    expl_pass = []
    n_conf_clear = 0
    for label, evs, st, confirmatory in clearing:
        ebar = st["mean"]
        ex = exec_cell(evs, ebar)
        big = abs(ebar) > BIAS_MIN_C
        txt = "  %-26s [%s] mean e %+.3fc t %.2f n_cl %d |ebar|>0.5c: %s | " % (label, "CONFIRMATORY" if confirmatory else "exploratory", ebar, st["t"], st["n_cl"], "yes" if big else "no")
        if ex["n_cl"] >= 1:
            txt += "traded %d events (no rung in the interval: %d), mean net %+.3fc SE %.3f t %.2f over %d clusters" % (ex["traded"], ex["no_rung"], ex["mean"], ex["se"], ex["t"], ex["n_cl"])
        else:
            txt += "no trade (no rung in the interval for any event)"
        positive = ex["n_cl"] >= MIN_CLUSTERS and ex["mean"] > 0
        print(txt + ("  -> POSITIVE" if positive else "  -> not positive / too few clusters"))
        if confirmatory:
            n_conf_clear += 1
            if big and positive:
                conf_pass.append(label)
        elif big and positive:
            expl_pass.append(label)
    if not clearing:
        print("  no cell (confirmatory or exploratory) reaches its bar with >= 8 clusters: nothing to test")

    # ------------------------------------------------------------ recorded per-event lines
    print("\n=== 7. RECORDED SAMPLE, per event (book at the frame instant; 10 events a series; descriptive only, no weekday or regime cell reaches 8 clusters) ===")
    for s in SERIES:
        for lead in (12, 6):
            rs = recs[("recorded", s, lead)]
            print("  %s lead %d h: usable %d of %d" % (s, lead, len(rs), tot_ev[("recorded", s, lead)]))
            for r in rs:
                print("    %s %-3s frame %s UTC  centre %.4f print %.4f e %+7.3fc  bracket (%.3f,%.3f] %s  rungs two-sided %d interior %d" % (
                    r["date"], r["weekday"][:3], datetime.datetime.fromtimestamp(r["frame_ts"], datetime.timezone.utc).strftime("%m-%d %H:%M"), r["centre"], r["print"], r["e"],
                    r["k_lo"], r["k_hi"], r["where"], r["n_two"], r["n_int"]))

    # ------------------------------------------------------------ hand-check lines
    print("\n=== 8. SAMPLE LINES TO CHECK BY HAND (history, lead 6 h): the rungs around the 0.5 crossing, the interpolation, the print ===")
    for s in SERIES:
        rs = recs[("history", s, 6)]
        picks = [rs[0], rs[len(rs) // 2], rs[-1]] if rs else []
        for r in picks:
            i = r["i"]
            near = r["sorted"][max(0, i - 2): i + 4]
            print("  %s %s (%s) close %s UTC  frame %s UTC (lead target %s)" % (
                s, r["event"].split("-")[-1], r["weekday"], datetime.datetime.fromtimestamp(r["close"], datetime.timezone.utc).strftime("%m-%d %H:%M"),
                datetime.datetime.fromtimestamp(r["frame_ts"], datetime.timezone.utc).strftime("%m-%d %H:%M"),
                datetime.datetime.fromtimestamp(r["close"] - 6 * 3600, datetime.timezone.utc).strftime("%H:%M")))
            print("    rungs (strike yb ya mid): " + " | ".join("%.3f %.2f %.2f %.3f" % (k, b, a, (b + a) / 2) for k, b, a in near))
            print("    pair K_lo %.3f (mid %.3f) K_hi %.3f (mid %.3f): centre = %.3f + (%.3f - 0.5)/(%.3f - %.3f) * %.3f = %.5f; print %.4f; e = (print - centre) * 100 = %+.3fc; print %s the bracket" % (
                r["k_lo"], r["m_lo"], r["k_hi"], r["m_hi"], r["k_lo"], r["m_lo"], r["m_lo"], r["m_hi"], r["gap"], r["centre"], r["print"], r["e"], r["where"]))
            ch = "n/a" if r["prev"] is None else "%+.2fc (lag %d)" % (r["prev"], r["lag"])
            print("    previous change known at the frame: %s -> sign %s, size %s; cluster (UTC close date) %s" % (ch, r["sign"], r["size"], r["cluster"]))

    # ------------------------------------------------------------ verdict
    print("\n=== 9. VERDICT against the pre-registered kill rule ===")
    print('  KILL RULE (quoted whole): "no cell clears t >= 3.0 with >= 8 clusters and a positive executable net -> measured null."')
    conf_cells = 0
    conf_scored = 0
    for lead in LEADS_CONF:
        for s in SERIES:
            rs = recs[("history", s, lead)]
            for evs in [[r for r in rs if r["weekday"] == d] for d in DAYS] + [[r for r in rs if r["sign"] == g] for g in ("up", "flat", "down")]:
                conf_cells += 1
                if cluster_stats([(r["cluster"], r["e"]) for r in evs])["n_cl"] >= MIN_CLUSTERS:
                    conf_scored += 1
    print("  confirmatory cells tried: %d; scored (>= 8 clusters): %d; 'n too small': %d; clearing |t| >= 3.0: %d" % (conf_cells, conf_scored, conf_cells - conf_scored, n_conf_clear))
    top = sorted(scored_conf, key=lambda x: (-x[0], x[1]))[:3]
    print("  largest |t| among the scored confirmatory cells: " + "; ".join("%s |t| %.2f (mean e %+.3fc, %d clusters)" % (b, a, c, d) for a, b, c, d in top))
    if conf_pass:
        print("  VERDICT: LEAD, replay on recorded frames before any seat. Cells: %s" % ", ".join(conf_pass))
    else:
        print("  VERDICT: measured null (no confirmatory cell clears t >= 3.0 with >= 8 clusters and a positive executable net).")
    if expl_pass:
        print("  EXPLORATORY LEAD (outside the verdict; bar %.2f for %d tests): %s" % (EXPL_BAR, N_EXPLORATORY_TOTAL, ", ".join(expl_pass)))
    else:
        print("  exploratory cells (12 h lead, size split, unconditional): none clears the %d-test bar %.2f with a positive executable net." % (N_EXPLORATORY_TOTAL, EXPL_BAR))


if __name__ == "__main__":
    main()
