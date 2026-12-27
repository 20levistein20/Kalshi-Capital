#!/usr/bin/env python3
"""P2 pre-registered test: is bias_Brent - bias_WTI of the daily ladder centres a persistent, tradable signal?

Pre-registration: the section "## PRE-REGISTRATION" of research/notes/p2-ladder-bias-diff-2026-12-27.md, written before any
number below was computed. The script prints the sha256 of that text so a later edit shows.
Run:  python3 -I research/notes/p2_ladder_bias_diff_2026_12_27.py > research/notes/p2-ladder-bias-diff-2026-12-27.out.txt
Deterministic, pure python, read-only on data/, no network, no randomness.

Operationalisations where the pre-registration is silent (fixed before the first run, not tuned):
  * "last frame with ts <= T_ref - 90 min" = the last frame of the sample in which the event has any record at all (history
    candle rows exist only for an hour in which the market has a candle); the 65-minute staleness rule then applies to that ts.
  * Rungs with strike floor None, or without both sides, do not count. Frames with ok == False are skipped.
  * Print check: rung result must equal 1 if print > floor else 0, over every rung of the event with a known result.
  * Day = date in the event id (YYMMMDD); ET = US Eastern (EDT until 2026-11-01 06:00Z).
  * Half-sample split: pairs sorted by date, first half = first n//2 pairs.
"""
import sys, os, math, bisect, calendar, collections, hashlib, re, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402

DATA = os.path.join(ROOT, "data")
NOTE = os.path.join(ROOT, "research", "notes", "p2-ladder-bias-diff-2026-12-27.md")
WTI, BRENT = "KXWTI", "KXBRENTD"
SERIES = (WTI, BRENT)
H = 3600.0
LEAD = 90 * 60.0
STALE = 65 * 60.0
MAX_SPREAD = 0.20
MIN_RUNGS = 4
FEE = 0.07
GATE_T, GATE_N = 2.0, 20
TRADE_MEAN, TRADE_T, TRADE_N = 2.0, 2.5, 15
MONTHS = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def utc(y, mo, d, h=0, mi=0):
    return float(calendar.timegm((y, mo, d, h, mi, 0)))


DST_START, DST_END = utc(2026, 3, 8, 7), utc(2026, 11, 1, 6)


def et_off(ts):
    return -4 * H if DST_START <= ts < DST_END else -5 * H


def et_clock(ts):
    return dt.datetime.fromtimestamp(ts + et_off(ts), dt.timezone.utc).strftime("%H:%M")


def z(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def f(x, n=3):
    return "nan" if x is None else ("%." + str(n) + "f") % x


# ---------------------------------------------------------------------------------------------------- ladder centre
def pav_nonincreasing(vals):
    blocks = []
    for v in vals:
        blocks.append([v, 1])
        while len(blocks) > 1 and blocks[-2][0] / blocks[-2][1] < blocks[-1][0] / blocks[-1][1]:
            s, c = blocks.pop()
            blocks[-1][0] += s
            blocks[-1][1] += c
    out = []
    for s, c in blocks:
        out += [s / c] * c
    return out


def usable(m):
    k = (m.get("strike") or {}).get("floor")
    yb, ya = m.get("yb"), m.get("ya")
    return k is not None and yb is not None and ya is not None and ya >= yb


def centre(rungs, skip=None):
    """rungs: list of (strike, yb, ya, id). Returns (c, n_used, n_wide)."""
    q, wide = [], 0
    for s, yb, ya, mid in rungs:
        if mid == skip or yb is None or ya is None or ya < yb:
            continue
        if ya - yb > MAX_SPREAD + 1e-12:
            wide += 1
            continue
        q.append((s, (yb + ya) / 2.0))
    q.sort()
    if len(q) < MIN_RUNGS:
        return None, len(q), wide
    st = [a for a, _ in q]
    m = pav_nonincreasing([b for _, b in q])
    for i in range(len(m) - 1):
        if m[i] >= 0.5 > m[i + 1]:
            if m[i] == 0.5:
                return st[i], len(q), wide
            return st[i] + (m[i] - 0.5) / (m[i] - m[i + 1]) * (st[i + 1] - st[i]), len(q), wide
    return None, len(q), wide


# ---------------------------------------------------------------------------------------------------- statistics
def mean_sd_t(xs):
    n = len(xs)
    if n < 2:
        return None
    m = math.fsum(xs) / n
    sd = math.sqrt(math.fsum((x - m) ** 2 for x in xs) / (n - 1))
    t = m / (sd / math.sqrt(n)) if sd > 0 else None
    # Newey-West lag 1 (Bartlett) on the mean, series in date order
    e = [x - m for x in xs]
    g0 = math.fsum(v * v for v in e) / n
    g1 = math.fsum(e[i] * e[i - 1] for i in range(1, n)) / n
    var = (g0 + 2 * 0.5 * g1) / n
    tnw = m / math.sqrt(var) if var > 0 else None
    return {"n": n, "mean": m, "sd": sd, "t": t, "t_nw": tnw}


def ols(xs, ys):
    n = len(xs)
    if n < 4:
        return None
    mx, my = math.fsum(xs) / n, math.fsum(ys) / n
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None
    sxy = math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = math.fsum((y - my) ** 2 for y in ys)
    b = sxy / sxx
    a = my - b * mx
    e = [y - a - b * x for x, y in zip(xs, ys)]
    se = math.sqrt(n / (n - 2) * math.fsum((x - mx) ** 2 * ee * ee for x, ee in zip(xs, e)) / sxx ** 2)
    sig2 = math.fsum(ee * ee for ee in e) / (n - 2)
    se_c = math.sqrt(sig2 / sxx)
    return {"n": n, "a": a, "b": b, "t": b / se if se > 0 else None, "t_classic": b / se_c if se_c > 0 else None,
            "r2": 1 - math.fsum(ee * ee for ee in e) / syy if syy > 0 else None}


# ---------------------------------------------------------------------------------------------------- load
def parse_event(ev):
    m = re.search(r"-(\d\d)([A-Z]{3})(\d\d)(?:\d\d)?$", ev)
    if not m:
        return None
    return "20%s-%02d-%s" % (m.group(1), MONTHS[m.group(2)], m.group(3))


hm = panel.history_markets(DATA)
prn = panel.prints(DATA)
out_all = panel.outcomes(DATA)


def new_ev(ev, ser, src):
    return {"event": ev, "series": ser, "src": src, "closes": set(), "rungs": {}, "day": parse_event(ev)}


events = {}
for mid, r in hm.items():
    m = r["m"]
    if m.get("series") in SERIES:
        E = events.setdefault(m["event"], new_ev(m["event"], m["series"], "history"))
        E["closes"].add(m.get("close"))
        E["rungs"][mid] = (m.get("strike") or {}).get("floor")

REC_START = utc(2026, 12, 19)
rec_frames_n = 0
rec_data = []          # (ts, {event: [(strike, yb, ya, id)]})
for fr in panel.frames(DATA, start=REC_START):
    if fr.get("ok") is False:
        continue
    rec_frames_n += 1
    d = {}
    for m in fr.get("markets", []):
        if m.get("series") in SERIES:
            ev = m["event"]
            if ev in events and events[ev]["src"] == "history":
                continue
            E = events.setdefault(ev, new_ev(ev, m["series"], "recorded"))
            E["closes"].add(m.get("close"))
            fl = (m.get("strike") or {}).get("floor")
            E["rungs"][m["id"]] = fl
            d.setdefault(ev, []).append((fl, m.get("yb"), m.get("ya"), m["id"]))
    rec_data.append((fr["ts"], d))

hist_data = []
hist_ev = {k for k, E in events.items() if E["src"] == "history"}
for fr in panel.history_frames(DATA, start=utc(2026, 8, 1), end=utc(2026, 12, 27)):
    d = {}
    for m in fr["markets"]:
        if m.get("event") in hist_ev:
            d.setdefault(m["event"], []).append(((m.get("strike") or {}).get("floor"), m.get("yb"), m.get("ya"), m["id"]))
    hist_data.append((fr["ts"], d))

pre_txt = open(NOTE, encoding="utf-8").read().split("## PRE-REGISTRATION")[1].split("=== RESULTS ===")[0]
print("=" * 110)
print("P2 ladder-bias-difference study (pre-registered 2026-12-27). Series %s and %s. Output of this script, unedited." % SERIES)
print("prereg sha256[:16] = %s" % hashlib.sha256(pre_txt.encode()).hexdigest()[:16])
print("coverage:", panel.coverage(DATA))
print("history frames %d (%s .. %s) | recorded frames %d (%s .. %s)" % (
    len(hist_data), z(hist_data[0][0]), z(hist_data[-1][0]), len(rec_data), z(rec_data[0][0]), z(rec_data[-1][0])))
print("=" * 110)

# ---------------------------------------------------------------------------------------------------- event audit
def audit(E):
    """print check. Returns (ok, reason)."""
    p = prn.get(E["event"])
    if p is None or p.get("v") is None:
        return False, "no print"
    bad = []
    n = 0
    for mid, fl in E["rungs"].items():
        if fl is None or mid not in out_all:
            continue
        n += 1
        want = 1 if p["v"] > fl else 0
        if int(round(out_all[mid][0])) != want:
            bad.append(mid)
    if n == 0:
        return False, "no rung results"
    if bad:
        return False, "print inconsistent with %d of %d rung results" % (len(bad), n)
    return True, ""


per_day = collections.defaultdict(lambda: collections.defaultdict(list))
for ev, E in events.items():
    if E["day"]:
        per_day[(E["series"], E["day"])]["ev"].append(ev)
dup_days = {k for k, v in per_day.items() if len(v["ev"]) > 1}

print("\nEVENT AUDIT (all events of both series, before any cell)")
for src in ("history", "recorded"):
    for ser in SERIES:
        evs = [E for E in events.values() if E["src"] == src and E["series"] == ser]
        clocks = collections.Counter()
        for E in evs:
            c = min(E["closes"]) if len(E["closes"]) == 1 else None
            clocks["multi" if c is None else "%s ET close (%s)" % (et_clock(c), "Z" + dt.datetime.fromtimestamp(c, dt.timezone.utc).strftime("%H:%M"))] += 1
        wk = collections.Counter(dt.date.fromisoformat(E["day"]).strftime("%a") for E in evs)
        print("  %-8s %-9s events %3d | clocks %s | weekdays %s" % (src, ser, len(evs), dict(clocks), dict(wk)))
aud = {}
for ev, E in events.items():
    aud[ev] = audit(E)
bad_ev = [(ev, aud[ev][1]) for ev in sorted(aud) if not aud[ev][0]]
print("  events failing the print check or lacking a print: %d" % len(bad_ev))
for ev, why in bad_ev:
    print("    %s (%s): %s" % (ev, events[ev]["src"], why))
print("  duplicate series-days dropped:", sorted(dup_days))

# ---------------------------------------------------------------------------------------------------- cells
def settle_ref(E, mode):
    """T_ref for the event under the cell's rule."""
    c = min(E["closes"])
    if mode == "close":
        return c
    # settle clock: WTI 14:30 ET that day, Brent = close
    if E["series"] == WTI:
        y, mo, d = (int(x) for x in E["day"].split("-"))
        t = utc(y, mo, d, 14, 30)
        return t - et_off(t)  # 14:30 ET as UTC
    return c


def decision(E, frames_ts, frames_d, mode):
    """-> (frame ts, rungs, lead_min, why)"""
    tref = settle_ref(E, mode)
    target = tref - LEAD
    i = bisect.bisect_right(frames_ts, target)
    while i > 0:
        i -= 1
        rungs = frames_d[i].get(E["event"])
        if rungs:
            ts = frames_ts[i]
            if target - ts > STALE:
                return None, None, None, "stale (last frame %.0f min before target)" % ((target - ts) / 60)
            return ts, rungs, (tref - ts) / 60.0, None
        if frames_ts[i] < target - STALE:
            break
    return None, None, None, "no frame with the event before the target"


def build_cell(name, src, mode, wti_clock):
    ft = [t for t, _ in (hist_data if src == "history" else rec_data)]
    fd = [d for _, d in (hist_data if src == "history" else rec_data)]
    drops = collections.Counter()
    rows = {WTI: {}, BRENT: {}}
    wide_total = 0
    for ev, E in events.items():
        if E["src"] != src:
            continue
        key = (E["series"], E["day"])
        if key in dup_days:
            drops["duplicate day"] += 1
            continue
        if len(E["closes"]) != 1:
            drops["multiple closes"] += 1
            continue
        c = next(iter(E["closes"]))
        clk = et_clock(c)
        if E["series"] == WTI and wti_clock is not None and clk != wti_clock:
            drops["WTI close clock %s ET not %s (other regime)" % (clk, wti_clock)] += 1
            continue
        if E["series"] == BRENT and clk != "17:00":
            drops["Brent close clock %s ET not 17:00" % clk] += 1
            continue
        if not aud[ev][0]:
            drops["print check: " + aud[ev][1]] += 1
            continue
        ts, rungs, lead, why = decision(E, ft, fd, mode)
        if ts is None:
            drops[why.split(" (")[0]] += 1
            continue
        cen, nused, wide = centre(rungs)
        wide_total += wide
        if cen is None:
            drops["ladder: %s" % ("<4 usable rungs" if nused < MIN_RUNGS else "0.5 not bracketed")] += 1
            continue
        P = prn[ev]["v"]
        rows[E["series"]][E["day"]] = {"event": ev, "ts": ts, "lead": lead, "c": cen, "P": P, "bias": 1e4 * (cen - P) / P,
                                       "nrungs": nused, "rungs": rungs}
    days = sorted(set(rows[WTI]) & set(rows[BRENT]))
    pairs = [{"day": d, "bW": rows[WTI][d]["bias"], "bB": rows[BRENT][d]["bias"],
              "d": rows[BRENT][d]["bias"] - rows[WTI][d]["bias"], "W": rows[WTI][d], "B": rows[BRENT][d]} for d in days]
    return {"name": name, "src": src, "mode": mode, "wti_clock": wti_clock, "drops": drops, "rows": rows, "pairs": pairs,
            "wide": wide_total}


def lagged(pairs):
    """[(prev, cur)] using previous pair-day with a calendar gap <= 4 days."""
    out = []
    for i in range(1, len(pairs)):
        g = (dt.date.fromisoformat(pairs[i]["day"]) - dt.date.fromisoformat(pairs[i - 1]["day"])).days
        if g <= 4:
            out.append((pairs[i - 1], pairs[i]))
    return out


def report(cell):
    P = cell["pairs"]
    print("\n" + "-" * 110)
    print("CELL %s: sample %s | T_ref %s | WTI close clock %s ET" % (cell["name"], cell["src"], cell["mode"], cell["wti_clock"] or "any"))
    print("-" * 110)
    print("  events dropped before pairing:", dict(cell["drops"]) or "none")
    print("  rungs removed by the 20c spread filter in decision ladders: %d" % cell["wide"])
    print("  usable events: WTI %d, Brent %d; PAIR-DAYS n = %d" % (len(cell["rows"][WTI]), len(cell["rows"][BRENT]), len(P)))
    if P:
        for ser in SERIES:
            ls = sorted(r["lead"] for r in cell["rows"][ser].values())
            if ls:
                print("  realised lead before T_ref, %s: min %.0f median %.0f max %.0f min" % (ser, ls[0], ls[len(ls) // 2], ls[-1]))
        print("  first %s last %s" % (P[0]["day"], P[-1]["day"]))
    res = {"n": len(P), "pass": False}
    if len(P) >= 2:
        for lab, key in (("d = bias_B - bias_W", "d"), ("bias_B", "bB"), ("bias_W", "bW")):
            s = mean_sd_t([p[key] for p in P])
            print("  %-20s n %d mean %8.2f bp  sd %8.2f  t %s  (NW lag-1 t %s)" % (lab, s["n"], s["mean"], s["sd"], f(s["t"], 2), f(s["t_nw"], 2)))
        L = lagged(P)
        xs, ys = [a["d"] for a, _ in L], [b["d"] for _, b in L]
        o = ols(xs, ys)
        res["pairs"] = len(L)
        if o:
            md = math.fsum(p["d"] for p in P) / len(P)
            same = sum(1 for x, y in zip(xs, ys) if (x - md) * (y - md) > 0)
            h = len(L) // 2
            o1, o2 = ols(xs[:h], ys[:h]), ols(xs[h:], ys[h:])
            print("  PERSISTENCE d_t on d_(t-1): n pairs %d | slope %s  HC1 t %s  (classic t %s)  R2 %s  intercept %s" % (
                o["n"], f(o["b"], 4), f(o["t"], 2), f(o["t_classic"], 2), f(o["r2"], 4), f(o["a"], 1)))
            print("    same-sign share (around the cell mean): %d of %d | half slopes: first %s (n %d), second %s (n %d)" % (
                same, len(L), f(o1["b"], 3) if o1 else "nan", h, f(o2["b"], 3) if o2 else "nan", len(L) - h))
            res["o"] = o
            res["pass"] = (o["t"] is not None and abs(o["t"]) >= GATE_T and o["n"] >= GATE_N)
        else:
            print("  PERSISTENCE: too few lagged pairs (%d)" % len(L))
        bw, bb = [p["bW"] for p in P], [p["bB"] for p in P]
        mw, mb = math.fsum(bw) / len(bw), math.fsum(bb) / len(bb)
        cv = math.fsum((a - mw) * (b - mb) for a, b in zip(bw, bb))
        den = math.sqrt(math.fsum((a - mw) ** 2 for a in bw) * math.fsum((b - mb) ** 2 for b in bb))
        print("  EXPLORATORY (added after the first run, counted in tried): corr(bias_W, bias_B) = %s over %d days" % (f(cv / den if den else None, 3), len(P)))
        print("  GATE (|HC1 t| >= %.1f on >= %d pairs): %s" % (GATE_T, GATE_N, "PASS" if res["pass"] else "NOT MET"))
    else:
        print("  too few pair-days for any statistic. GATE: NOT MET")
    print("  day table (day | bias_W bp | bias_B bp | d | WTI c, P | Brent c, P | lead min W/B):")
    for p in P:
        print("    %s  %8.1f %8.1f %8.1f | %.3f %.3f | %.3f %.3f | %.0f/%.0f" % (
            p["day"], p["bW"], p["bB"], p["d"], p["W"]["c"], p["W"]["P"], p["B"]["c"], p["B"]["P"], p["W"]["lead"], p["B"]["lead"]))
    return res


CELLS = [("H-A", "history", "close", "14:30"), ("R-literal", "recorded", "close", "18:30"),
         ("R-settle", "recorded", "settle", "18:30")]
built, results = {}, {}
for nm, src, mode, clk in CELLS:
    built[nm] = build_cell(nm, src, mode, clk)
    results[nm] = report(built[nm])

tried = len(CELLS) + 1   # +1: the exploratory correlation line, added after the first run
passing = [nm for nm, r in results.items() if r["pass"]]

# ---------------------------------------------------------------------------------------------------- trade test
print("\n" + "=" * 110)
if not passing:
    print("TRADE TEST: not run. No cell met the persistence bar (|HC1 t| >= %.1f on >= %d pairs)." % (GATE_T, GATE_N))
else:
    for nm in passing:
        cell = built[nm]
        P = cell["pairs"]
        L = lagged(P)
        idx = {p["day"]: i for i, (a, p) in enumerate(L)}
        bets = []
        for k, (prev, cur) in enumerate(L):
            past = L[:k]
            if len(past) < 10:
                continue
            o = ols([a["d"] for a, _ in past], [b["d"] for _, b in past])
            if not o:
                continue
            pred = o["a"] + o["b"] * prev["d"]
            side = "B" if pred > 0 else "W"
            R = cur[side]
            rungs = R["rungs"]
            cands = [(abs(s - R["c"]), s, yb, ya, mid) for s, yb, ya, mid in rungs
                     if s is not None and yb is not None and ya is not None and ya >= yb and ya - yb <= MAX_SPREAD + 1e-12]
            if not cands:
                continue
            _, s, yb, ya, mid = min(cands)
            if mid not in out_all:
                continue
            c_loo, _, _ = centre(rungs, skip=mid)
            p_no = 1.0 - yb
            pay = 1.0 - float(out_all[mid][0])
            fee = FEE * p_no * (1 - p_no)
            bets.append({"day": cur["day"], "side": side, "strike": s, "p": p_no, "pay": pay, "net": 100 * (pay - p_no - fee),
                         "c_loo": c_loo})
        tried += 1
        print("TRADE TEST in %s (buy NO at ask on the rung nearest the centre of the ladder predicted overpriced; fee %.2f*p*(1-p)):" % (nm, FEE))
        nets = [b["net"] for b in bets]
        s = mean_sd_t(nets)
        if s:
            print("  days %d | mean %.2f c/contract | t %s | hit %d of %d" % (s["n"], s["mean"], f(s["t"], 2), sum(1 for b in bets if b["pay"] == 1.0), len(bets)))
            print("  tradable iff mean >= %.1f, t >= %.1f, n >= %d: %s" % (TRADE_MEAN, TRADE_T, TRADE_N,
                  s["mean"] >= TRADE_MEAN and (s["t"] or 0) >= TRADE_T and s["n"] >= TRADE_N))
        else:
            print("  too few bets (%d)" % len(bets))
print("\ntried = %d (3 cells x persistence + 1 exploratory correlation%s)" % (tried, "; plus %d trade test(s)" % (tried - len(CELLS) - 1) if tried > len(CELLS) + 1 else ""))
