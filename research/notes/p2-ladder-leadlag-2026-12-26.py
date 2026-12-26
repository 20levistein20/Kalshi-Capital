#!/usr/bin/env python3
"""P2 (Energy spreads) pre-registered study: do the WTI and Brent daily ladders price each other's news with a lag?

Pre-registration: research/notes/p2-ladder-leadlag-2026-12-26.prereg.txt (written before any number was computed).
Run:  python3 -I research/notes/p2-ladder-leadlag-2026-12-26.py > research/notes/p2-ladder-leadlag-2026-12-26.out.txt
Deterministic, pure python, read-only on data/, no network, no randomness. Series: KXWTI and KXBRENTD only.

Operationalisations where the pre-registration is silent (fixed BEFORE any number was computed, not tuned):
  * Settle clock of an event = its `close` field, accepted only if exp == close, one close per event, and the close is
    14:30 ET (KXWTI) / 17:00 ET (KXBRENTD) using US Eastern time (EDT until 2026-11-01 06:00Z, EST after). Otherwise the
    clock is "not established" and the day is dropped (the pre-registered rule).
  * Day = UTC date of the venue close. A day is a pair only if it has exactly ONE KXWTI event and exactly ONE KXBRENTD
    event; a day with two events of one series is dropped (the pre-registration says "one WTI event ... per day").
  * "Frame" = a ts of the global frame grid (all frames, any series). "t-kh" must be exactly that ts minus k hours and be
    a frame; the ladder of the event must be valid at every point it needs, otherwise the day is dropped for that test.
  * Ladder rungs: 'greater' strikes, strike = floor; PAV = non-increasing isotonic regression (equal weights); crossing =
    the unique i with m_i >= 0.5 > m_(i+1), linear interpolation; not bracketed (incl. last pooled mid == 0.5) -> dropped.
  * OLS: through the origin (R2 uncentered, HC1 with n/(n-1)) and with intercept (R2 centered, HC1 with n/(n-2)).
  * Half samples: days sorted by date; first half = days before the median day (index n//2), second half = the rest;
    "same sign in both halves" = slope sign in each half equals the sign of the full-sample slope, for the spec tested.
  * VERDICT per primary test (1h lag for T1; the 2h/3h lags are reporting grid only):
      UNTESTABLE  if n days < 40 (cannot meet the pre-registered n gate), else
      SIGNAL      if, in BOTH specs (origin and intercept), |t| >= 2.5 and both half-sample slopes share the sign of the
                  full slope; else NO SIGNAL.
  * Trade test runs only if a primary test is SIGNAL (it is then run on the traded side given by sign(x), literally).
Recorded frames (panel.frames, 2026-12-19 on) are used only for the separately reported recorded sample.
"""
import sys, os, math, bisect, calendar, collections, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from engine import panel  # noqa: E402

DATA = os.path.join(ROOT, "data")
SERIES = ("KXWTI", "KXBRENTD")
H = 3600.0
T_CRIT = 2.5
N_MIN = 40


def utc(y, mo, d, h=0, mi=0):
    return float(calendar.timegm((y, mo, d, h, mi, 0)))


DST_START, DST_END = utc(2026, 3, 8, 7), utc(2026, 11, 1, 6)


def et_off(ts):
    return -4 * H if DST_START <= ts < DST_END else -5 * H


def et_clock(ts):
    t = dt.datetime.fromtimestamp(ts + et_off(ts), dt.timezone.utc)
    return t.strftime("%H:%M")


def z(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")


def zd(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")


def zc(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%H:%M")


def f(x, n=6):
    return "nan" if x is None else ("%." + str(n) + "f") % x


# --------------------------------------------------------------------------------------------- ladder centre
def pav_nonincreasing(vals):
    blocks = []  # [sum, count]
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


def centre(rungs):
    """rungs: [(strike, yb, ya, id)]. -> (c, None) or (None, reason)."""
    q = sorted((s, (yb + ya) / 2.0) for s, yb, ya, _ in rungs if yb is not None and ya is not None)
    if len(q) < 4:
        return None, "fewer than 4 two-sided rungs"
    st = [a for a, _ in q]
    m = pav_nonincreasing([b for _, b in q])
    for i in range(len(m) - 1):
        if m[i] >= 0.5 > m[i + 1]:
            if m[i] == 0.5:
                return st[i], None
            return st[i] + (m[i] - 0.5) / (m[i] - m[i + 1]) * (st[i + 1] - st[i]), None
    return None, "0.5 not bracketed"


# --------------------------------------------------------------------------------------------- regression
def ols(xs, ys):
    n = len(xs)
    if n < 4:
        return None
    sxx0 = math.fsum(x * x for x in xs)
    sxy0 = math.fsum(x * y for x, y in zip(xs, ys))
    syy0 = math.fsum(y * y for y in ys)
    b0 = sxy0 / sxx0
    e0 = [y - b0 * x for x, y in zip(xs, ys)]
    se0 = math.sqrt(n / (n - 1) * math.fsum(x * x * e * e for x, e in zip(xs, e0)) / sxx0 ** 2)
    r20 = 1 - math.fsum(e * e for e in e0) / syy0
    mx, my = math.fsum(xs) / n, math.fsum(ys) / n
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    sxy = math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = math.fsum((y - my) ** 2 for y in ys)
    b1 = sxy / sxx
    a1 = my - b1 * mx
    e1 = [y - a1 - b1 * x for x, y in zip(xs, ys)]
    se1 = math.sqrt(n / (n - 2) * math.fsum((x - mx) ** 2 * e * e for x, e in zip(xs, e1)) / sxx ** 2)
    r21 = 1 - math.fsum(e * e for e in e1) / syy
    return {"n": n, "b0": b0, "t0": b0 / se0, "r20": r20, "b1": b1, "t1": b1 / se1, "r21": r21, "a1": a1,
            "mx": mx, "my": my}


def slope_only(xs, ys, spec):
    if len(xs) < 2:
        return None
    if spec == 0:
        d = math.fsum(x * x for x in xs)
        return math.fsum(x * y for x, y in zip(xs, ys)) / d if d > 0 else None
    n = len(xs)
    mx, my = math.fsum(xs) / n, math.fsum(ys) / n
    d = math.fsum((x - mx) ** 2 for x in xs)
    return math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys)) / d if d > 0 else None


def sgn(v):
    return 0 if v is None or v == 0 else (1 if v > 0 else -1)


def halves(obs, spec):
    obs = sorted(obs, key=lambda o: o["day"])
    n = len(obs)
    if n < 4:
        return None, None, None
    med = obs[n // 2]["day"]
    a = [o for o in obs if o["day"] < med]
    b = [o for o in obs if o["day"] >= med]
    sa = slope_only([o["x"] for o in a], [o["y"] for o in a], spec)
    sb = slope_only([o["x"] for o in b], [o["y"] for o in b], spec)
    return (len(a), sa), (len(b), sb), med


def report_test(label, obs):
    """prints regression + halves, returns verdict dict."""
    obs = sorted(obs, key=lambda o: o["day"])
    xs, ys = [o["x"] for o in obs], [o["y"] for o in obs]
    r = ols(xs, ys)
    print("  %s: n days = %d" % (label, len(obs)))
    if obs:
        nr = sorted(sum(1 for q in o["rungs"] if q[1] is not None and q[2] is not None) for o in obs)
        print("    first day %s, last day %s; two-sided rungs in the decision-frame ladder of the traded event: min %d, median %d, max %d" % (
            obs[0]["day"], obs[-1]["day"], nr[0], nr[len(nr) // 2], nr[-1]))
    if r is None:
        print("    too few observations for a regression")
        return {"n": len(obs), "pass": False, "r": None}
    n = r["n"]
    sdx = math.sqrt(math.fsum((x - r["mx"]) ** 2 for x in xs) / (n - 1))
    sdy = math.sqrt(math.fsum((y - r["my"]) ** 2 for y in ys) / (n - 1))
    print("    mean x = %s  sd x = %s | mean y = %s  sd y = %s" % (f(r["mx"]), f(sdx), f(r["my"]), f(sdy)))
    print("    through origin : slope = %s  t(HC1) = %s  R2(uncentered) = %s" % (f(r["b0"]), f(r["t0"], 4), f(r["r20"])))
    print("    with intercept : slope = %s  t(HC1) = %s  R2 = %s  intercept = %s" % (f(r["b1"]), f(r["t1"], 4),
                                                                                  f(r["r21"]), f(r["a1"])))
    ok = {}
    for spec, name, b, t in ((0, "origin", r["b0"], r["t0"]), (1, "intercept", r["b1"], r["t1"])):
        ha, hb, med = halves(obs, spec)
        sa, sb = ha[1], hb[1]
        same = sgn(sa) == sgn(b) == sgn(sb) and sgn(b) != 0
        print("    halves (%s): split at median day %s | first half n=%d slope=%s | second half n=%d slope=%s | "
              "same sign as full slope in both halves: %s" % (name, med, ha[0], f(sa), hb[0], f(sb), same))
        ok[name] = (abs(t) >= T_CRIT) and same
    ok_n = n >= N_MIN
    passed = ok_n and ok["origin"] and ok["intercept"]
    print("    gate: n >= %d: %s | |t| >= %.1f and half signs (origin): %s | (intercept): %s" % (
        N_MIN, ok_n, T_CRIT, ok["origin"], ok["intercept"]))
    return {"n": n, "pass": passed, "r": r, "ok_n": ok_n, "ok": ok}


# --------------------------------------------------------------------------------------------- load events
hm = panel.history_markets(DATA)
prn = panel.prints(DATA)
out_all = panel.outcomes(DATA)
events = {}


def new_event(key, ser, src):
    return {"key": key, "series": ser, "src": src, "closes": set(), "exps": set(), "rungs": {}, "res": {}, "ts": set(),
            "v": set()}


for mid, r in hm.items():
    m = r["m"]
    if m.get("series") not in SERIES:
        continue
    E = events.setdefault(m["event"], new_event(m["event"], m["series"], "history"))
    E["closes"].add(m.get("close"))
    E["exps"].add(m.get("exp"))
    E["rungs"][mid] = (m.get("strike") or {}).get("floor")
    E["res"][mid] = r.get("res")
    if r.get("ts") is not None:
        E["ts"].add(r["ts"])
    if r.get("v") is not None:
        E["v"].add(r["v"])

REC_START = utc(2026, 12, 19)
rec_frames = [fr for fr in panel.frames(DATA, start=REC_START)]
for fr in rec_frames:
    for m in fr.get("markets", []):
        if m.get("series") not in SERIES:
            continue
        ev = m["event"]
        if ev in events and events[ev]["src"] == "history":
            continue
        E = events.setdefault(ev, new_event(ev, m["series"], "recorded"))
        E["closes"].add(m.get("close"))
        E["exps"].add(m.get("exp"))
        E["rungs"][m["id"]] = (m.get("strike") or {}).get("floor")
        if m["id"] in out_all:
            E["res"][m["id"]] = out_all[m["id"]][0]
            E["ts"].add(out_all[m["id"]][1])
for ev, E in events.items():
    p = prn.get(ev)
    if p is not None and p.get("v") is not None:
        E["print"] = p["v"]
    else:
        E["print"] = None
    if E["src"] == "recorded" and E["print"] is not None:
        E["v"].add(E["print"])

print("=" * 100)
print("P2 ladder lead-lag study (pre-registered 2026-12-26). Series KXWTI, KXBRENTD only. Output of this script, unedited.")
print("=" * 100)
print("coverage:", panel.coverage(DATA))
print()

# --------------------------------------------------------------------------------------------- clocks
print("-" * 100)
print("SETTLE CLOCKS measured from close / exp / ts of each event (ET = US Eastern: EDT before 2026-11-01 06:00Z)")
print("-" * 100)
for ser in SERIES:
    evs = sorted((E for E in events.values() if E["series"] == ser), key=lambda E: min(E["closes"]))
    print("%s: %d events (%d history, %d recorded)" % (ser, len(evs), sum(E["src"] == "history" for E in evs),
                                                      sum(E["src"] == "recorded" for E in evs)))
    groups = collections.OrderedDict()
    for E in evs:
        if len(E["closes"]) != 1:
            k = ("MULTIPLE CLOSES", "")
        else:
            c = next(iter(E["closes"]))
            k = (zc(c) + "Z", et_clock(c) + " ET", "exp==close" if E["exps"] == {c} else "exp!=close")
        groups.setdefault(k, []).append(E)
    for k, g in groups.items():
        cl = [next(iter(E["closes"])) for E in g if len(E["closes"]) == 1]
        print("   close %s = %s %s: %d events, first close %s, last close %s" % (
            k[0], k[1] if len(k) > 1 else "", k[2] if len(k) > 2 else "", len(g), z(min(cl)) if cl else "-",
            z(max(cl)) if cl else "-"))
    lag = []
    for E in evs:
        if len(E["closes"]) == 1 and E["ts"]:
            lag.append((min(E["ts"]) - next(iter(E["closes"]))) / 60.0)
    lag.sort()
    if lag:
        print("   outcome ts minus close (min): n=%d min=%s p25=%s median=%s p75=%s max=%s" % (
            len(lag), f(lag[0], 1), f(lag[len(lag) // 4], 1), f(lag[len(lag) // 2], 1),
            f(lag[(3 * len(lag)) // 4], 1), f(lag[-1], 1)))
    nlag = sum(1 for v in lag if v < 60)
    print("   events whose outcome ts is less than 60 min after close: %d" % nlag)
print()

# --------------------------------------------------------------------------------------------- frames (history)
hist_start, hist_end = utc(2026, 8, 1), utc(2026, 12, 27)
frame_ts = []
lad = {}  # ts -> {event: [(strike, yb, ya, id)]}
hist_ev = {k for k, E in events.items() if E["src"] == "history"}
for fr in panel.history_frames(DATA, start=hist_start, end=hist_end):
    frame_ts.append(fr["ts"])
    d = {}
    for m in fr["markets"]:
        if m.get("event") in hist_ev:
            d.setdefault(m["event"], []).append((m["strike"]["floor"], m.get("yb"), m.get("ya"), m["id"]))
    lad[fr["ts"]] = d
frame_ts = sorted(set(frame_ts))
fset = set(frame_ts)
print("history frames loaded: %d, first %s, last %s; frames with any KXWTI/KXBRENTD rung: %d; ts on the hour: %d" % (
    len(frame_ts), z(frame_ts[0]), z(frame_ts[-1]), sum(1 for t in frame_ts if lad[t]),
    sum(1 for t in frame_ts if t % 3600 == 0)))
print("recorded frames loaded (2026-12-19 on): %d, first %s, last %s" % (
    len(rec_frames), z(rec_frames[0]["ts"]), z(rec_frames[-1]["ts"])))
print()


def last_frame_le(x):
    i = bisect.bisect_right(frame_ts, x)
    return frame_ts[i - 1] if i else None


def first_frame_ge(x):
    i = bisect.bisect_left(frame_ts, x)
    return frame_ts[i] if i < len(frame_ts) else None


def ladder_at(ev, ts):
    if ts is None or ts not in fset:
        return None, "frame missing", []
    rungs = lad[ts].get(ev, [])
    if not rungs:
        return None, "event has no rungs in frame", []
    c, why = centre(rungs)
    return c, why, rungs


# --------------------------------------------------------------------------------------------- pairs and day accounting
by_day = collections.defaultdict(lambda: {"KXWTI": [], "KXBRENTD": []})
bad_clock_events = []
for E in events.values():
    if len(E["closes"]) != 1:
        bad_clock_events.append(E["key"])
        continue
    by_day[zd(next(iter(E["closes"])))][E["series"]].append(E)
days_all = sorted(by_day)
print("-" * 100)
print("DAY ACCOUNTING (day = UTC date of the venue close)")
print("-" * 100)
print("events with more than one close value: %s" % (bad_clock_events or "none"))
print("days with at least one event: %d (%s .. %s)" % (len(days_all), days_all[0], days_all[-1]))
d0 = dt.date.fromisoformat(days_all[0])
d1 = dt.date.fromisoformat(days_all[-1])
nev = []
d = d0
while d <= d1:
    if d.weekday() < 5 and d.isoformat() not in by_day:
        nev.append(d.isoformat())
    d += dt.timedelta(days=1)
print("weekdays in range with neither a KXWTI nor a KXBRENTD event: %d %s" % (len(nev), nev))

WCLOCK, BCLOCK = "14:30", "17:00"
drop = collections.OrderedDict()
pairs = []  # eligible pair-days
for dday in days_all:
    w, b = by_day[dday]["KXWTI"], by_day[dday]["KXBRENTD"]
    why = None
    if not w and not b:
        why = "no event"
    elif not w:
        why = "no KXWTI event that day"
    elif not b:
        why = "no KXBRENTD event that day"
    elif len(w) > 1 or len(b) > 1:
        why = "duplicate events of one series that day (%s)" % ", ".join(
            sorted(E["key"] for E in w + b if (E in w and len(w) > 1) or (E in b and len(b) > 1)))
    else:
        W, B = w[0], b[0]
        Wc, Bc = next(iter(W["closes"])), next(iter(B["closes"]))
        if W["print"] is None or B["print"] is None:
            why = "settlement print missing (event not settled yet)"
        elif W["exps"] != {Wc} or B["exps"] != {Bc} or et_clock(Wc) != WCLOCK or et_clock(Bc) != BCLOCK:
            why = "settle clock not established (WTI close %sZ=%s ET, Brent close %sZ=%s ET; need %s / %s ET, exp==close)" % (
                zc(Wc), et_clock(Wc), zc(Bc), et_clock(Bc), WCLOCK, BCLOCK)
        elif W["src"] != "history" or B["src"] != "history":
            why = "recorded-frame day (reported separately)"
        elif not any(ts for ts in frame_ts if W["key"] in lad[ts]) or not any(ts for ts in frame_ts if B["key"] in lad[ts]):
            why = "no frames for the event (before the candle history starts)"
    if why:
        drop[dday] = why
    else:
        pairs.append((dday, by_day[dday]["KXWTI"][0], by_day[dday]["KXBRENTD"][0]))

reasons = collections.Counter(v.split(" (")[0] for v in drop.values())
print("days dropped before any test, by reason:")
for k, v in sorted(reasons.items(), key=lambda kv: (-kv[1], kv[0])):
    print("   %4d  %s" % (v, k))
print("eligible history pair-days (exactly one KXWTI + one KXBRENTD, clocks established, settled, frames exist): %d" % len(pairs))
print("eligible pair-day events: WTI %d, Brent %d" % (len(pairs), len(pairs)))
print("dropped days (date: reason):")
for k, v in drop.items():
    print("   %s: %s" % (k, v))
rec_days = [k for k, v in drop.items() if v.startswith("recorded-frame day") or
            any(E["src"] == "recorded" for s in SERIES for E in by_day[k][s])]
print("recorded-sample days (any recorded event): %s" % rec_days)
for k in rec_days:
    print("   %s: %s | WTI events %s | Brent events %s" % (k, drop.get(k, "eligible"),
          [(E["key"], zc(next(iter(E["closes"]))) + "Z", E["print"]) for E in by_day[k]["KXWTI"]],
          [(E["key"], zc(next(iter(E["closes"]))) + "Z", E["print"]) for E in by_day[k]["KXBRENTD"]]))
print()

# --------------------------------------------------------------------------------------------- T1 / T2 observations
lg = math.log


def settle_print(E):
    return E["print"]


def t1_obs(dday, W, B, L):
    Wc = next(iter(W["closes"]))
    t1 = last_frame_le(Wc - 2 * H)
    if t1 is None:
        return None, "no decision frame", None
    tl = t1 - L * H
    pts = {}
    for name, ev, t in (("W(t1)", W["key"], t1), ("W(t1-%dh)" % L, W["key"], tl), ("B(t1)", B["key"], t1),
                        ("B(t1-%dh)" % L, B["key"], tl)):
        c, why, rungs = ladder_at(ev, t)
        if c is None:
            return None, "%s: %s" % (name, why), None
        pts[name] = (c, rungs)
    cW1, cW0 = pts["W(t1)"][0], pts["W(t1-%dh)" % L][0]
    cB1, cB0 = pts["B(t1)"][0], pts["B(t1-%dh)" % L][0]
    P = settle_print(W)
    if not (P > 0):
        return None, "non-positive print", None
    x = lg(cB1 / cB0) - lg(cW1 / cW0)
    y = lg(P / cW1)
    return {"day": dday, "x": x, "y": y, "t": t1, "c": cW1, "rungs": pts["W(t1)"][1], "ev": W["key"]}, None, None


def t2_obs(dday, W, B):
    Wc, Bc = next(iter(W["closes"])), next(iter(B["closes"]))
    tl = last_frame_le(Wc - H)
    t2 = first_frame_ge(Wc + 1800.0)
    if t2 is None or t2 > Bc - H:
        return None, "no decision frame in [W_settle+30min, B_settle-60min]", None
    cWl, why, _ = ladder_at(W["key"], tl)
    if cWl is None:
        return None, "W(t_last): %s" % why, None
    cB2, why, rungs = ladder_at(B["key"], t2)
    if cB2 is None:
        return None, "B(t2): %s" % why, None
    PW, PB = W["print"], B["print"]
    if not (PW > 0 and PB > 0):
        return None, "non-positive print", None
    return {"day": dday, "x": lg(PW / cWl), "y": lg(PB / cB2), "t": t2, "c": cB2, "rungs": rungs, "ev": B["key"],
            "tlast": tl}, None, None


samples = {}
droplog = {}
for L in (1, 2, 3):
    ob, dl = [], collections.Counter()
    for dday, W, B in pairs:
        o, why, _ = t1_obs(dday, W, B, L)
        if o:
            ob.append(o)
        else:
            dl[why] += 1
            droplog.setdefault(("T1", L), {})[dday] = why
    samples[("T1", L)] = ob
    print("T1 lag %dh: usable days %d of %d eligible; dropped %d: %s" % (L, len(ob), len(pairs), len(pairs) - len(ob),
                                                                       dict(dl) if dl else "none"))
ob, dl = [], collections.Counter()
for dday, W, B in pairs:
    o, why, _ = t2_obs(dday, W, B)
    if o:
        ob.append(o)
    else:
        dl[why] += 1
        droplog.setdefault(("T2", 0), {})[dday] = why
samples[("T2", 0)] = ob
print("T2: usable days %d of %d eligible; dropped %d: %s" % (len(ob), len(pairs), len(pairs) - len(ob), dict(dl) if dl else "none"))
for k, v in droplog.items():
    print("   dropped days %s: %s" % (k, "; ".join("%s (%s)" % (d_, w_) for d_, w_ in sorted(v.items()))))
print()

# --------------------------------------------------------------------------------------------- primary regressions
print("-" * 100)
print("PRIMARY TESTS (history sample only; Bonferroni line: |t| >= %.1f, same slope sign in both halves, n >= %d days)" % (T_CRIT, N_MIN))
print("-" * 100)
print("T1 (Brent -> WTI): y1 = ln(P_W / c_W(t1)); x1 = ln(cB(t1)/cB(t1-L)) - ln(cW(t1)/cW(t1-L)); decision frame t1 = last frame <= W_settle - 2h")
res = {}
res["T1"] = report_test("T1 L=1h (PRIMARY)", samples[("T1", 1)])
report_test("T1 L=2h (reporting grid)", samples[("T1", 2)])
report_test("T1 L=3h (reporting grid)", samples[("T1", 3)])
print()
print("T2 (WTI surprise -> Brent): x2 = ln(P_W / c_W(t_last)), t_last = last frame <= W_settle - 1h; y2 = ln(P_B / c_B(t2)), t2 = first frame >= W_settle + 30min and <= B_settle - 60min")
res["T2"] = report_test("T2 (PRIMARY)", samples[("T2", 0)])
print()


def verdict(r):
    if r["r"] is None or not r["ok_n"]:
        return "UNTESTABLE"
    return "SIGNAL" if r["pass"] else "NO SIGNAL"


print("VERDICTS: T1 = %s (n=%d days) | T2 = %s (n=%d days)" % (verdict(res["T1"]), res["T1"]["n"], verdict(res["T2"]), res["T2"]["n"]))
print()

# --------------------------------------------------------------------------------------------- trade test (gated)
print("-" * 100)
print("TRADE TEST (runs only for a primary test whose verdict is SIGNAL)")
print("-" * 100)


def pct(vals, p):
    s = sorted(vals)
    k = (len(s) - 1) * p
    lo = int(math.floor(k))
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def fee_cents(p):
    # taker fee, C=100 contracts: ceil to the cent of 0.07*100*p*(1-p) dollars; per contract in cents = that dollar figure
    return math.ceil(round(0.07 * 100 * p * (1 - p) * 100, 9)) / 100.0


def trade_test(name, obs):
    obs = sorted(obs, key=lambda o: o["day"])
    bets = []
    for i, o in enumerate(obs):
        if i < 15:
            continue
        thr = pct([abs(p["x"]) for p in obs[:i]], 0.8)
        if o["x"] == 0 or abs(o["x"]) < thr:
            continue
        q = [r for r in o["rungs"] if r[1] is not None and r[2] is not None]
        if not q:
            continue
        r = sorted(q, key=lambda r: (abs(r[0] - o["c"]), r[0]))[0]
        res_ = events[o["ev"]]["res"].get(r[3])
        if res_ is None:
            continue
        if o["x"] > 0:
            p, payoff = r[2], res_
        else:
            p, payoff = 1.0 - r[1], 1.0 - res_
        fee = fee_cents(p)
        net = 100.0 * (payoff - p) - fee
        bets.append({"day": o["day"], "net": net, "net_s": net - 1.0, "thr": thr, "rung": r[3], "p": p})
    print("  %s: bets = %d of %d days (first 15 days only build the percentile)" % (name, len(bets), len(obs)))
    if len(bets) < 2:
        print("    too few bets")
        return
    for key, lab in (("net", "no extra slippage"), ("net_s", "with 1c extra slippage")):
        v = [b[key] for b in bets]
        n = len(v)
        m = math.fsum(v) / n
        sd = math.sqrt(math.fsum((a - m) ** 2 for a in v) / (n - 1))
        t = m / (sd / math.sqrt(n)) if sd > 0 else float("nan")
        hit = sum(1 for a in v if a > 0) / n
        med = bets[n // 2]["day"]
        h1 = [b[key] for b in bets if b["day"] < med]
        h2 = [b[key] for b in bets if b["day"] >= med]
        m1 = math.fsum(h1) / len(h1) if h1 else float("nan")
        m2 = math.fsum(h2) / len(h2) if h2 else float("nan")
        print("    %s: mean net cents/contract = %s  t = %s  hit rate = %s  n = %d | halves mean %s (n=%d) / %s (n=%d)" % (
            lab, f(m, 4), f(t, 4), f(hit, 4), n, f(m1, 4), len(h1), f(m2, 4), len(h2)))
    v = [b["net_s"] for b in bets]
    n = len(v)
    m = math.fsum(v) / n
    sd = math.sqrt(math.fsum((a - m) ** 2 for a in v) / (n - 1))
    t = m / (sd / math.sqrt(n)) if sd > 0 else float("nan")
    med = bets[n // 2]["day"]
    h1 = [b["net_s"] for b in bets if b["day"] < med]
    h2 = [b["net_s"] for b in bets if b["day"] >= med]
    seat = m >= 2.0 and t >= 2.5 and n >= 15 and h1 and h2 and math.fsum(h1) > 0 and math.fsum(h2) > 0
    print("    seat-worthy by the pre-registered rule (mean net >= 2c after slippage, t >= 2.5, n bets >= 15, both halves positive): %s" % bool(seat))


ran = False
for tag in ("T1", "T2"):
    if verdict(res[tag]) == "SIGNAL":
        ran = True
        trade_test(tag, samples[("T1", 1)] if tag == "T1" else samples[("T2", 0)])
if not ran:
    print("  NOT RUN: neither primary test is SIGNAL.")
print()

# --------------------------------------------------------------------------------------------- exploratory
print("-" * 100)
print("EXPLORATORY (labelled as such; cannot support a seat): did the ladder of a WTI event whose close is NOT 14:30 ET")
print("collapse after 14:30 ET? 'live' = two-sided rung with 0.05 < mid < 0.95; last frame <= 14:30 ET vs first frame > 14:30 ET.")
print("-" * 100)
odd = [E for E in events.values() if E["series"] == "KXWTI" and len(E["closes"]) == 1 and et_clock(next(iter(E["closes"]))) != WCLOCK
       and E["print"] is not None]
for E in sorted(odd, key=lambda E: min(E["closes"])):
    c = next(iter(E["closes"]))
    day0 = utc(*map(int, zd(c).split("-")))
    t1430 = day0 - et_off(day0 + 12 * H) + 14.5 * H  # 14:30 ET of the close date, in UTC seconds
    if E["src"] == "history":
        seq = [(t, [(r[1], r[2]) for r in lad[t].get(E["key"], [])]) for t in frame_ts]
    else:
        seq = []
        for fr in rec_frames:
            seq.append((fr["ts"], [(m.get("yb"), m.get("ya")) for m in fr.get("markets", []) if m.get("event") == E["key"]]))
    pre = [(t, q) for t, q in seq if t <= t1430 and q]
    post = [(t, q) for t, q in seq if t > t1430 and t <= c and q]

    def live(q):
        return sum(1 for yb, ya in q if yb is not None and ya is not None and 0.05 < (yb + ya) / 2 < 0.95), \
            sum(1 for yb, ya in q if yb is not None and ya is not None)
    a = pre[-1] if pre else None
    b = post[0] if post else None
    print("  %s (close %s Z, print %s): before 14:30 ET frame %s live/two-sided %s | after: frame %s live/two-sided %s" % (
        E["key"], z(c), E["print"], z(a[0]) if a else "none", live(a[1]) if a else "-", z(b[0]) if b else "none",
        live(b[1]) if b else "-"))
print()
print("END")
