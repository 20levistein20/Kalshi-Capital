#!/usr/bin/env python3
"""P8 research (paper money, read-only): is the Brent 12-28 ladder centre's 18-30c gap to the Brent perp a CONTRACT-ROLL
OFFSET near an ICE Brent expiry, or ordinary shut-market drift?          Request 4 of the P8 desk trader, 2026-12-26.

Run from anywhere:   python3 -I research/notes/p8-brent-roll-offset-2026-12-26.py > research/notes/p8-brent-roll-offset-2026-12-26.out.txt
Stdlib only. Deterministic (no clock, no network, no randomness). Reads data/ through engine.panel / engine.perptape; writes nothing.

DEFINITIONS (fixed in the code below, before any result was read)
  Events      every KXBRENTD and KXBRENTW event in engine.panel (history markets + recorded frames). Independent unit = one CLOSE
              TIMESTAMP (the 12-24 daily and weekly share a close and one print: counted once, the daily preferred).
  Ladder      rungs with strike.type 'greater' (YES iff print > floor); a rung is used only if yb AND ya are both quoted (two-sided)
              and ya >= yb; rung P = (yb+ya)/2.
  Centre      PRIMARY: fit P(YES at K) = 1 - Phi((K-c)/s) to the two-sided rungs with 0.03 <= P <= 0.97 (>= 4 of them) by unweighted
              least squares (Levenberg-Marquardt on (c, ln s), several starts, lowest SSE). CHECK: linear interpolation of the first
              downward 0.5 crossing over ALL two-sided rungs (bracket gap <= 2 x the ladder's modal spacing). BAND: the 0.5 crossing of
              the yb curve and of the ya curve (the centre cannot be pinned tighter than that by quotes). Errors reported in section 3.
  Perp        KXBRENTFUTURE, unit = price / contract_size (cs 0.01) = $/bbl.  History frames (before 12-19 23:36Z): the hourly candle's
              CLOSE (last trade of the hour; candle row[0] is the END of the hour, verified in section 2 against the tape).
              Recorded frames: the frame's own perp record (ref = Kalshi reference, mark = settlement mark, bid/ask/last), same tick as
              the ladder, no join needed. The primary perp field is REF (recorded) / candle close (history); mid, last and mark are
              printed beside it.
  Print       panel.prints(data)[event]['v'] (= data/meta/settle_values.json on top of the history's prints).
  Horizon     h hours before the close; history frames are hourly closing quotes (frame ts = hour end), recorded frames ~5-30 min apart.
              A frame is accepted if it is the latest at or before close-h and at most TOL (history 3600 s, recorded 1800 s) older.
  Expiry      ICE Brent: last trading day = last business day of the second month before the delivery month, EXCEPT that when it is the
              business day before Christmas Day or before New Year's Day trading ends on the previous business day (ICE product guide
              read in OVERREACT-812 section 4 and the ICE expiry page quoted in SPREADMR-215's review: Feb-27 last trade 12-30).
  DTE         calendar days from the event's close date to the next expiry date on or after it (0 on the expiry day).
  H_CM        OVERREACT-812's hypothesis: perp ref = (1-w) F1 + w F2, w = clip((d + 30 - E1)/(E2 - E1), 0, 1) (d = close date, E in
              calendar days), the ladder sits on the SECOND listed contract F2, so centre - ref = -(1-w)(F1-F2) = -(1-w) S.
"""
import bisect
import calendar
import collections
import datetime
import math
import pathlib
import statistics
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                      # noqa: E402
from engine.perptape import stitch            # noqa: E402

DATA = ROOT / "data"
SER = ("KXBRENTD", "KXBRENTW")
PERP = "KXBRENTFUTURE"
LO, HI = 0.03, 0.97
MIN_FIT = 4
MAX_RMS, MIN_S, MAX_S = 0.05, 0.1, 12.0      # frame-validity gate on the fit, added after 5 junk frames (flat 0.43-0.55 mids, 4 non-monotone rungs) gave centres of 99-236
H_LIST = [1, 2, 4, 8, 24, 48]
TOL_HIST, TOL_REC = 3600.0, 1800.0
LIVE_AGE = 3600.0                    # a perp value older than this at the frame is "shut/stale"


def utc(ts, fmt="%m-%d %H:%M"):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime(fmt)


def wd(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).weekday()


WDN = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def day_no(ts):
    return int(ts // 86400)


def date_of(dn):
    return datetime.date(1970, 1, 1) + datetime.timedelta(days=dn)


def dno(y, m, d):
    return (datetime.date(y, m, d) - datetime.date(1970, 1, 1)).days


def fmt(x, nd=3, plus=True):
    if x is None or (isinstance(x, float) and (math.isnan(x))):
        return "n/a"
    return (f"{x:+.{nd}f}" if plus else f"{x:.{nd}f}")


def summ(xs):
    xs = [x for x in xs if x is not None]
    n = len(xs)
    if n == 0:
        return dict(n=0, mean=None, sd=None, se=None, med=None, lo=None, hi=None)
    m = sum(xs) / n
    sd = statistics.stdev(xs) if n > 1 else None
    return dict(n=n, mean=m, sd=sd, se=(sd / math.sqrt(n) if sd is not None else None), med=statistics.median(xs), lo=min(xs), hi=max(xs))


def srow(label, xs, nd=3):
    s = summ(xs)
    return (f"{label:<34} n={s['n']:<3} mean={fmt(s['mean'], nd)} med={fmt(s['med'], nd)} sd={fmt(s['sd'], nd, False)} "
            f"se={fmt(s['se'], nd, False)} min={fmt(s['lo'], nd)} max={fmt(s['hi'], nd)}")


def signs(xs):
    xs = [x for x in xs if x is not None]
    return f"neg {sum(1 for x in xs if x < 0)}/{len(xs)}"


# ------------------------------------------------------------------------------------------------ ICE Brent expiry calendar
HOL = {datetime.date(2026, 12, 25), datetime.date(2027, 1, 1), datetime.date(2026, 12, 28)}   # Dec 28: UK substitute for Boxing Day (no expiry depends on it)


def last_business_day(y, m):
    d = datetime.date(y, m, calendar.monthrange(y, m)[1])
    while d.weekday() >= 5 or d in HOL:
        d -= datetime.timedelta(days=1)
    return d


def brent_last_trade(y, m):
    """(last trading day used, plain rule date) of the Brent contract for delivery month (y, m)."""
    mm, yy = m - 2, y
    if mm <= 0:
        mm += 12
        yy -= 1
    plain = last_business_day(yy, mm)
    last = plain
    if (last.month, last.day) in ((12, 24), (12, 31)):          # business day before Christmas Day / New Year's Day
        last -= datetime.timedelta(days=1)
        while last.weekday() >= 5 or last in HOL:
            last -= datetime.timedelta(days=1)
    return last, plain


CONTRACTS = []
for (y, m, lab) in [(2026, 10, "Oct26 (V26)"), (2026, 11, "Nov26 (X26)"), (2026, 12, "Dec26 (Z26)"), (2027, 1, "Jan27 (F27)"),
                    (2027, 2, "Feb27 (G27)"), (2027, 3, "Mar27 (H27)"), (2027, 4, "Apr27 (J27)")]:
    lt, plain = brent_last_trade(y, m)
    CONTRACTS.append((lab, y, m, lt, plain))
EXP = [dno(c[3].year, c[3].month, c[3].day) for c in CONTRACTS]          # ascending last-trade day numbers


def next_expiry(dn):
    i = bisect.bisect_left(EXP, dn)
    if i >= len(EXP) - 1:
        return None
    return EXP[i], EXP[i + 1]


def dte(close_ts):
    r = next_expiry(day_no(close_ts))
    return None if r is None else r[0] - day_no(close_ts)


def wgt(dn):
    r = next_expiry(dn)
    if r is None:
        return None
    e1, e2 = r
    return min(1.0, max(0.0, (dn + 30 - e1) / (e2 - e1)))


def bucket(d):
    if d is None:
        return "?"
    for hi, lab in ((0, "0 (expiry day)"), (2, "1-2"), (5, "3-5"), (10, "6-10"), (20, "11-20")):
        if d <= hi:
            return lab
    return "21-31"


BUCKETS = ["0 (expiry day)", "1-2", "3-5", "6-10", "11-20", "21-31"]


# ------------------------------------------------------------------------------------------------ centre estimation
def Phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def phi(z):
    return math.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)


def interp_cross(pts, level=0.5, max_gap=None):
    """pts [(K, p)] sorted by K. First downward crossing by linear interpolation: (centre, bracket gap)."""
    for (k0, p0), (k1, p1) in zip(pts, pts[1:]):
        if p0 >= level > p1:
            if max_gap is not None and (k1 - k0) > max_gap + 1e-9:
                return None, k1 - k0
            return k0 + (k1 - k0) * (p0 - level) / (p0 - p1), k1 - k0
    return None, None


def sse_of(pts, c, s):
    return sum((p - (1.0 - Phi((k - c) / s))) ** 2 for k, p in pts)


def lm_fit(pts, c0, s0, iters=200):
    c, u = c0, math.log(s0)
    lam = 1e-2
    cur = sse_of(pts, c, math.exp(u))
    for _ in range(iters):
        s = math.exp(u)
        a11 = a12 = a22 = b1 = b2 = 0.0
        for k, p in pts:
            z = (k - c) / s
            f = phi(z)
            j1, j2 = f / s, f * z
            r = p - (1.0 - Phi(z))
            a11 += j1 * j1
            a12 += j1 * j2
            a22 += j2 * j2
            b1 += j1 * r
            b2 += j2 * r
        moved = False
        for _try in range(30):
            m11, m22 = a11 + lam * (a11 + 1e-9), a22 + lam * (a22 + 1e-9)
            det = m11 * m22 - a12 * a12
            if abs(det) < 1e-300:
                lam *= 10
                continue
            dc = (m22 * b1 - a12 * b2) / det
            du = (m11 * b2 - a12 * b1) / det
            nc, nu = c + dc, u + du
            if not (-50 < nu < 8):
                lam *= 10
                continue
            ns = sse_of(pts, nc, math.exp(nu))
            if ns < cur:
                moved = abs(cur - ns) > 1e-14 or abs(dc) > 1e-9
                c, u, cur = nc, nu, ns
                lam = max(lam / 3.0, 1e-9)
                break
            lam *= 4
        if not moved:
            break
    return c, math.exp(u), cur


def fit_centre(pts):
    """pts [(K, p)] (already filtered to [LO, HI]); returns (c, s, sse) or None."""
    if len(pts) < MIN_FIT:
        return None
    ks = [k for k, _ in pts]
    span = max(ks) - min(ks)
    c0i, _ = interp_cross(pts)
    kc = min(pts, key=lambda kp: abs(kp[1] - 0.5))[0]
    starts = []
    for c0 in ((c0i,) if c0i is not None else ()) + (kc, statistics.median(ks)):
        for s0 in (max(0.1, span / 4.0), max(0.1, span / 12.0)):
            starts.append((c0, s0))
    best = None
    for c0, s0 in starts[:4]:
        r = lm_fit(pts, c0, s0)
        if best is None or r[2] < best[2] - 1e-15:
            best = r
    return best


def grid_fit(pts):
    """Independent check of the fit: successive grid zoom on (c, ln s), no derivatives."""
    ks = [k for k, _ in pts]
    c_lo, c_hi = min(ks) - 2.0, max(ks) + 2.0
    s_lo, s_hi = 0.02, max(ks) - min(ks) + 5.0
    best = None
    for _ in range(14):
        cs = [c_lo + (c_hi - c_lo) * i / 20 for i in range(21)]
        ss = [math.exp(math.log(s_lo) + (math.log(s_hi) - math.log(s_lo)) * i / 20) for i in range(21)]
        best = None
        for c in cs:
            for s in ss:
                v = sse_of(pts, c, s)
                if best is None or v < best[0]:
                    best = (v, c, s)
        _, bc, bs = best
        dc, du = (c_hi - c_lo) / 10, (math.log(s_hi) - math.log(s_lo)) / 10
        c_lo, c_hi = bc - dc, bc + dc
        s_lo, s_hi = math.exp(math.log(bs) - du), math.exp(math.log(bs) + du)
    return best[1], best[2], best[0]


def modal_spacing(ks):
    ks = sorted(set(ks))
    gaps = [round(b - a, 2) for a, b in zip(ks, ks[1:])]
    if not gaps:
        return None
    return collections.Counter(gaps).most_common(1)[0][0]


def analyse_ladder(ms):
    """ms: market records of ONE event in ONE frame."""
    pts = []
    allk = []
    for m in ms:
        k = m["strike"]["floor"]
        allk.append(k)
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or ya is None or ya < yb:
            continue
        pts.append((k, (yb + ya) / 2.0, yb, ya))
    pts.sort()
    out = dict(n_all=len(ms), n_two=len(pts))
    sp = modal_spacing(allk)
    out["spacing"] = sp
    mg = 2.0 * sp if sp else None
    out["c_int"], out["gap"] = interp_cross([(k, p) for k, p, _, _ in pts], max_gap=mg)
    out["c_lo"], _ = interp_cross([(k, b) for k, _, b, _ in pts], max_gap=mg)
    out["c_hi"], _ = interp_cross([(k, a) for k, _, _, a in pts], max_gap=mg)
    fp = [(k, p) for k, p, _, _ in pts if LO <= p <= HI]
    out["n_fit"] = len(fp)
    out["c_fit"] = out["s_fit"] = out["sse"] = out["jk"] = None
    out["raw"] = None
    out["why"] = "few" if len(fp) < MIN_FIT else None
    r = fit_centre(fp)
    if r is not None:
        out["raw"] = r
        rms = math.sqrt(r[2] / len(fp))
        ks_ = [k for k, _ in fp]
        out["why"] = ("rms" if rms > MAX_RMS else "s" if not (MIN_S <= r[1] <= MAX_S) else "c" if not (min(ks_) - 1.0 <= r[0] <= max(ks_) + 1.0) else None)
        if out["why"] is None:
            out["c_fit"], out["s_fit"], out["sse"] = r
    if out["c_fit"] is not None:
        if len(fp) >= 5:
            cs = []
            for i in range(len(fp)):
                rr = fit_centre(fp[:i] + fp[i + 1:])
                if rr is not None:
                    cs.append(rr[0])
            if len(cs) == len(fp):
                mc = sum(cs) / len(cs)
                n = len(cs)
                out["jk"] = math.sqrt((n - 1) / n * sum((c - mc) ** 2 for c in cs))
    out["pts"] = fp
    return out


# ------------------------------------------------------------------------------------------------ data
def load_events():
    ev = {}
    for mid, ln in panel.history_markets(DATA).items():
        m = ln["m"]
        if m.get("series") in SER and m["event"] not in ev:
            ev[m["event"]] = dict(close=float(m["close"]), series=m["series"], src="history", print=None)
    for e, v in panel.prints(DATA).items():
        if e in ev:
            ev[e]["print"] = float(v["v"])
        elif v.get("series") in SER:
            ev[e] = dict(close=float(v["close"]), series=v["series"], src="recorded", print=float(v["v"]))
    return ev


def load_ladder_frames(ev):
    rows = []
    for fr in panel.history_frames(DATA):
        by = collections.defaultdict(list)
        for m in fr["markets"]:
            if m.get("series") in SER and (m.get("strike") or {}).get("type") == "greater":
                by[m["event"]].append(m)
        for e, ms in by.items():
            rows.append((e, float(fr["ts"]), "hist", analyse_ladder(ms), None))
            ev.setdefault(e, dict(close=float(ms[0]["close"]), series=ms[0]["series"], src="history", print=None))
    for fr in panel.frames(DATA):
        if not fr.get("ok"):
            continue
        by = collections.defaultdict(list)
        for m in fr["markets"]:
            if m.get("series") in SER and (m.get("strike") or {}).get("type") == "greater":
                by[m["event"]].append(m)
        pp = (fr.get("perps") or {}).get("P:" + PERP)
        for e, ms in by.items():
            rows.append((e, float(fr["ts"]), "rec", analyse_ladder(ms), pp))
            ev.setdefault(e, dict(close=float(ms[0]["close"]), series=ms[0]["series"], src="recorded", print=None))
    return rows


def load_candles():
    import json
    c = json.load(open(DATA / "cache" / "perp_candles.json"))["candles"][PERP]
    rows = sorted((float(r[0]), float(r[4]) * 100.0) for r in c if r[4] is not None)       # (end-of-hour ts, close $/bbl)
    return [r[0] for r in rows], [r[1] for r in rows]


def main():
    out = print
    ev = load_events()
    frames = load_ladder_frames(ev)
    frames.sort(key=lambda r: (r[1], r[0]))
    c_ts, c_px = load_candles()
    tape = stitch(DATA, extra=[str(ROOT / "research" / "perp_tape")], tickers={PERP})[PERP]
    tape = [r for r in tape if r[4] is not None]
    t_ts = [r[0] for r in tape]
    first_rec = min(r[1] for r in frames if r[2] == "rec")

    out("P8 / Brent roll offset, 2026-12-26 (paper money, read-only)")
    out("=" * 100)
    out(f"panel coverage: {panel.coverage(DATA)}")
    out(f"Brent D/W events known: {len(ev)}  (history {sum(1 for e in ev.values() if e['src']=='history')}, recorded-only {sum(1 for e in ev.values() if e['src']=='recorded')});"
        f" with a print: {sum(1 for e in ev.values() if e['print'] is not None)}")
    out(f"ladder frames (event x frame): history {sum(1 for r in frames if r[2]=='hist')} (hourly closing quotes, sizes 0, no perps), recorded {sum(1 for r in frames if r[2]=='rec')}")
    out(f"perp hourly candles: {len(c_ts)}, end-of-hour stamps {utc(c_ts[0],'%F %H:%M')}Z .. {utc(c_ts[-1],'%F %H:%M')}Z; tape rows (stitched, ref present) {len(tape)}, "
        f"{utc(t_ts[0],'%F %H:%M')}Z .. {utc(t_ts[-1],'%F %H:%M')}Z; recorded frames (with the perp record) from {utc(first_rec,'%F %H:%M')}Z")
    out("")

    # ---------------------------------------------------------------------------------------- 1. expiry calendar
    out("1. ICE BRENT EXPIRY CALENDAR (derived from the rule: last business day of the second month before delivery; ICE ends it one business day earlier when it is the day before Christmas/New Year's Day)")
    out(f"{'contract':<14}{'delivery':<10}{'plain rule date':<20}{'last trade used'}")
    for lab, y, m, lt, plain in CONTRACTS:
        note = "   <- one business day earlier (the plain date is the business day before New Year's Day)" if lt != plain else ""
        out(f"{lab:<14}{y}-{m:02d}    {str(plain)+' '+WDN[plain.weekday()]:<20}{lt} {WDN[lt.weekday()]}{note}")
    out("Sample (events from 08-24) crosses four expiries: V26 08-31, X26 09-30, Z26 10-30, F27 11-30; the next, G27, is 12-30 (2 days after the 12-28 close).")
    out(f"12-28 DTE (calendar days to the next expiry) = {dno(2026,12,30)-dno(2026,12,28)}; business days 12-29, 12-30 = 2 (whether ICE Brent trades on Mon 12-28, a UK substitute bank holiday, is not verified).")
    out("")

    # ---------------------------------------------------------------------------------------- 2. perp fields and candle bridge
    out("2. PERP FIELDS AND THE CANDLE BRIDGE (unit: price / contract_size 0.01 = $/bbl)")

    def tape_at(ts, tol=200.0):
        i = bisect.bisect_right(t_ts, ts) - 1
        if i < 0 or ts - t_ts[i] > tol:
            return None
        return tape[i]

    out("candle close minus tape field, with the candle stamp shifted by `shift` seconds (stamps are END of hour if shift 0 matches best):")
    for shift in (-3600, 0, 3600):
        for fld, name in ((3, "last"), (4, "ref")):
            d = []
            for t, px in zip(c_ts, c_px):
                r = tape_at(t + shift)
                if r is not None and r[fld] is not None:
                    d.append(px - r[fld] * 100.0)
            s = summ(d)
            ma = statistics.mean([abs(x) for x in d]) if d else None
            out(f"  shift {shift:+5d}s vs tape {name:<4}: n={s['n']:<3} mean={fmt(s['mean'])} sd={fmt(s['sd'],3,False)} mean|d|={fmt(ma,3,False)}")
    out("  => stamp = end of the hour; candle close = the tape's last trade at that instant. Bridge from candle close (history) to the recorded fields:")
    d_ref = [px - tape_at(t)[4] * 100 for t, px in zip(c_ts, c_px) if tape_at(t) is not None]
    d_mid = [px - (tape_at(t)[1] + tape_at(t)[2]) * 50 for t, px in zip(c_ts, c_px) if tape_at(t) is not None and tape_at(t)[1] and tape_at(t)[2]]
    out("  " + srow("candle close - ref ($/bbl)", d_ref))
    out("  " + srow("candle close - (bid+ask)/2", d_mid))
    seenpp = {}
    for r in frames:
        if r[2] == "rec" and r[4]:
            seenpp[r[1]] = r[4]
    mk = [(pp["mark"] - pp["last"]) * 100 for pp in seenpp.values() if pp.get("mark") is not None and pp.get("last") is not None]
    out(f"  recorded perp records: {len(seenpp)} frames; mark == last in {sum(1 for x in mk if abs(x) < 1e-9)} of {len(mk)} frames")
    out("  " + srow("recorded mark - ref ($/bbl)", [(pp["mark"] - pp["ref"]) * 100 for pp in seenpp.values() if pp.get("mark") is not None and pp.get("ref")]))
    out("  " + srow("recorded last - ref ($/bbl)", [(pp["last"] - pp["ref"]) * 100 for pp in seenpp.values() if pp.get("last") is not None and pp.get("ref")]))
    out("  " + srow("recorded mid - ref, open frames", [((pp["bid"] + pp["ask"]) / 2 - pp["ref"]) * 100 for pp in seenpp.values() if pp.get("bid") and pp.get("ask") and pp.get("ref") and pp.get("open")]))
    out(f"  contract_size values in the recorded perp records: {sorted(set(pp.get('cs') for pp in seenpp.values()))}")
    out("")

    # ---------------------------------------------------------------------------------------- 3. centre method errors
    out("3. CENTRE ESTIMATION: METHOD AND ERROR (all event-frames)")
    rows_ok = [r for r in frames if r[3]["c_fit"] is not None]
    wc = collections.Counter(r[3]["why"] for r in frames if r[3]["c_fit"] is None)
    out(f"event-frames with a fit centre: {len(rows_ok)} of {len(frames)}; with an interpolated 0.5 crossing: {sum(1 for r in frames if r[3]['c_int'] is not None)}")
    out(f"  no fit centre: {dict(wc)}  (few = fewer than {MIN_FIT} two-sided rungs in [{LO},{HI}]; rms/s/c = failed the validity gate rms <= {MAX_RMS}, {MIN_S} <= s <= {MAX_S}, centre within one $ of the fitted strikes)")
    out(f"  gate removed {sum(1 for r in frames if r[3]['why'] in ('rms','s','c'))} frames = {100*sum(1 for r in frames if r[3]['why'] in ('rms','s','c'))/len(frames):.1f}% of event-frames; the gate was added after reading 5 junk frames (flat 0.43-0.55 mids; a 4-rung non-monotone frame fitted to 236)")
    d_if = [r[3]["c_int"] - r[3]["c_fit"] for r in rows_ok if r[3]["c_int"] is not None]
    out("  " + srow("interp - fit centre ($/bbl)", d_if))
    out(f"  mean |interp - fit| {statistics.mean([abs(x) for x in d_if]):.3f}, median {statistics.median([abs(x) for x in d_if]):.3f}, 95th pct {sorted(abs(x) for x in d_if)[int(0.95*len(d_if))]:.3f}")
    for sp in (0.5, 2.0):
        dd = [abs(r[3]["c_int"] - r[3]["c_fit"]) for r in rows_ok if r[3]["c_int"] is not None and r[3]["spacing"] == sp]
        if dd:
            out(f"  strike spacing {sp}: n={len(dd)} mean |interp - fit| {statistics.mean(dd):.3f} median {statistics.median(dd):.3f} max {max(dd):.3f}")
    w = [r[3]["c_hi"] - r[3]["c_lo"] for r in rows_ok if r[3]["c_lo"] is not None and r[3]["c_hi"] is not None]
    out("  " + srow("quote band: ya-crossing - yb-crossing", w))
    for sp in (0.5, 2.0):
        ww = [r[3]["c_hi"] - r[3]["c_lo"] for r in rows_ok if r[3]["c_lo"] is not None and r[3]["c_hi"] is not None and r[3]["spacing"] == sp]
        if ww:
            out(f"  quote band, spacing {sp}: n={len(ww)} median {statistics.median(ww):.3f} mean {statistics.mean(ww):.3f}")
    jk = [r[3]["jk"] for r in rows_ok if r[3]["jk"] is not None]
    out("  " + srow("jackknife sd of the fit (leave one rung out)", jk))
    out("synthetic check of linear-interpolation bias: true N(c, s), rungs every d, c at 25/50/75% between rungs (interp - c, $/bbl):")
    for d in (0.5, 2.0):
        for s in (0.5, 1.0, 2.0):
            errs = []
            for frac in (0.25, 0.5, 0.75):
                c = 90.0 + frac * d
                pts = [(90.0 + d * i, 1.0 - Phi((90.0 + d * i - c) / s)) for i in range(-8, 9)]
                x, _ = interp_cross(pts)
                errs.append(x - c)
            out(f"  d={d} s={s}: {' '.join(f'{e:+.4f}' for e in errs)}  (max |.| {max(abs(e) for e in errs):.4f})")
    out("")

    # ---------------------------------------------------------------------------------------- horizon selection
    by_ev = collections.defaultdict(list)
    for r in frames:
        by_ev[r[0]].append(r)
    for e in by_ev:
        by_ev[e].sort(key=lambda r: r[1])

    def perp_at(ts, src, pp):
        d = dict(ref=None, mid=None, last=None, mark=None, candle=None, age=None, open=None, lvl=None, lvl_name=None)
        if src == "rec" and pp:
            u = 1.0 / (pp.get("cs") or 0.01)
            d["ref"] = pp["ref"] * u if pp.get("ref") else None
            d["last"] = pp["last"] * u if pp.get("last") else None
            d["mark"] = pp["mark"] * u if pp.get("mark") else None
            if pp.get("bid") and pp.get("ask"):
                d["mid"] = (pp["bid"] + pp["ask"]) / 2 * u
            d["open"] = pp.get("open")
            d["lvl"], d["lvl_name"] = d["ref"], "ref"
            d["age"] = 0.0 if pp.get("open") else None          # recorded ref of a shut perp is frozen: age unknown here, handled in section 10
        i = bisect.bisect_right(c_ts, ts) - 1
        if i >= 0 and ts - c_ts[i] <= 30 * 86400:
            d["candle"] = c_px[i]
            if d["lvl"] is None:
                d["lvl"], d["lvl_name"] = c_px[i], "candle"
                d["age"] = ts - c_ts[i]
        return d

    def pick(e, target, tol):
        best = None
        for r in by_ev.get(e, []):
            if r[1] <= target + 1e-6:
                best = r
            else:
                break
        if best is None or target - best[1] > tol:
            return None
        return best

    by_close = {}
    for e, v in ev.items():
        k = v["close"]
        if k not in by_close or (v["series"] == "KXBRENTD" and ev[by_close[k]]["series"] != "KXBRENTD"):
            by_close[k] = e
    closes = sorted(by_close)

    recs = []
    for k in closes:
        e = by_close[k]
        v = ev[e]
        israc = bool(by_ev.get(e)) and by_ev[e][-1][2] == "rec"
        for h in H_LIST:
            fr = pick(e, k - h * 3600, TOL_REC if israc else TOL_HIST)
            if fr is None:
                continue
            pe = perp_at(fr[1], fr[2], fr[4])
            recs.append(dict(close=k, event=e, series=v["series"], print=v["print"], h=h, ts=fr[1], src=fr[2], a=fr[3], pe=pe,
                             centre=fr[3]["c_fit"], dte=dte(k), wd=wd(k)))
    worst, nchk = 0.0, 0
    for r in recs:
        if r["centre"] is not None:
            gc, _, _ = grid_fit(r["a"]["pts"])
            worst = max(worst, abs(gc - r["centre"]))
            nchk += 1
    out(f"independent grid-zoom fit vs the LM fit on the {nchk} horizon frames used below: max |c_grid - c_LM| = {worst:.4f} $/bbl")
    out("")

    # ---------------------------------------------------------------------------------------- 4. event table
    out("4. EVENT TABLE (one row per independent close, daily preferred; centre = normal-CDF fit; perp = ref (recorded) or candle close (history); $/bbl)")
    out(f"{'close (UTC)':<13}{'wd':<4}{'ser':<6}{'DTE':>4}{'print':>8}{'ctr@4h':>8}{'prp@4h':>8}{'c-p@4h':>8}{'perp@cl':>8}{'prt-prp':>8}{'ctr24h':>8}{'prp24h':>8}{'c-p24h':>8}  notes")
    ev_rows = []
    for k in closes:
        e = by_close[k]
        v = ev[e]
        sel = {r["h"]: r for r in recs if r["close"] == k}
        r4, r24 = sel.get(4), sel.get(24)
        pcl, pname = None, ""
        i = bisect.bisect_right(c_ts, k) - 1
        if i >= 0 and k - c_ts[i] <= 3600:
            pcl, pname = c_px[i], "c"
        j = bisect.bisect_right(t_ts, k) - 1
        if j >= 0 and k - t_ts[j] <= 300:
            pcl, pname = tape[j][4] * 100.0, "r"
        row = dict(close=k, event=e, series=v["series"], print=v["print"], dte=dte(k), wd=wd(k), pcl=pcl, pname=pname)
        row["c4"] = r4["centre"] if r4 else None
        row["p4"] = r4["pe"]["lvl"] if (r4 and r4["pe"]["age"] is not None and r4["pe"]["age"] <= LIVE_AGE) else None
        row["c24"] = r24["centre"] if r24 else None
        row["p24"] = r24["pe"]["lvl"] if r24 else None
        row["p24age"] = r24["pe"]["age"] if r24 else None
        ev_rows.append(row)
        d4 = (row["c4"] - row["p4"]) if row["c4"] is not None and row["p4"] is not None else None
        d24 = (row["c24"] - row["p24"]) if row["c24"] is not None and row["p24"] is not None else None
        pd = (v["print"] - pcl) if (v["print"] is not None and pcl is not None) else None
        note = ("" if v["print"] is not None else "unsettled ") + ("perp24 stale" if row["p24age"] and row["p24age"] > LIVE_AGE else "")
        out(f"{utc(k):<13}{WDN[row['wd']]:<4}{v['series'][-1]:<6}{(row['dte'] if row['dte'] is not None else -1):>4}{fmt(v['print'],2,False):>8}{fmt(row['c4'],2,False):>8}{fmt(row['p4'],2,False):>8}{fmt(d4,2):>8}"
            f"{fmt(pcl,2,False):>8}{fmt(pd,2):>8}{fmt(row['c24'],2,False):>8}{fmt(row['p24'],2,False):>8}{fmt(d24,2):>8}  {note}")
    out("")

    # ---------------------------------------------------------------------------------------- 5. print continuity at expiries
    out("5. PRINT AND PERP AROUND EACH EXPIRY (does the PRINT series itself step at the roll?)")
    prow = [(r["close"], r["print"], r["pcl"]) for r in ev_rows if r["print"] is not None]
    out(f"{'expiry':<7}{'last print on/before':<24}{'first print after':<24}{'dprint':>8}{'dperp':>8}{'dprt-dprp':>10}")
    for E in EXP[:4]:
        before = [x for x in prow if day_no(x[0]) <= E]
        after = [x for x in prow if day_no(x[0]) > E]
        if not before or not after:
            continue
        b, a = before[-1], after[0]
        dq = (a[2] - b[2]) if (a[2] is not None and b[2] is not None) else None
        out(f"{str(date_of(E))[5:]:<7}{utc(b[0])} {b[1]:>7.2f}     {utc(a[0])} {a[1]:>7.2f}   {a[1]-b[1]:>+8.2f}{fmt(dq,2):>8}{fmt(a[1]-b[1]-dq if dq is not None else None,2):>10}")
    sdp = [abs(prow[i + 1][1] - prow[i][1]) for i in range(len(prow) - 1) if prow[i + 1][0] - prow[i][0] < 5 * 86400]
    out(f"  all consecutive print changes (gap < 5 days): n={len(sdp)}, mean |d| {statistics.mean(sdp):.2f}, median {statistics.median(sdp):.2f}, sd of d {statistics.pstdev([prow[i+1][1]-prow[i][1] for i in range(len(prow)-1) if prow[i+1][0]-prow[i][0] < 5*86400]):.2f}")
    out("  (a print-to-print step across an expiry includes the market move; only 11-30 has a perp column, so only that row separates a roll step from a move.)")
    out("")

    # ---------------------------------------------------------------------------------------- 6. offsets by DTE and weekday
    out("6. CENTRE MINUS PERP (ladder centre - perp level at the same time) and PRINT MINUS PERP, by days to ICE expiry and by weekday. n = independent closes.")
    out("   Perp levels exist only from 11-26 (candles from 11-26 02:00Z, tape/recorded from 12-19): the 08-31, 09-30 and 10-30 expiries have a ladder and a print but NO perp.")
    for h in (2, 4, 8, 24):
        out(f"-- h = {h} h before the close; perp = candle close (history) or ref (recorded); only frames whose perp value is at most {LIVE_AGE/3600:.0f} h old")
        sel = [r for r in recs if r["h"] == h and r["centre"] is not None and r["pe"]["lvl"] is not None and r["pe"]["age"] is not None and r["pe"]["age"] <= LIVE_AGE]
        for bk in BUCKETS:
            xs = [r["centre"] - r["pe"]["lvl"] for r in sel if bucket(r["dte"]) == bk]
            if xs:
                out("   " + srow(f"centre-perp, DTE {bk}", xs, 2) + "  " + signs(xs))
        for lab_, hi_ in (("DTE 0-5 pooled", 5), ("DTE 0-10 pooled", 10)):
            xs = [r["centre"] - r["pe"]["lvl"] for r in sel if r["dte"] <= hi_]
            if xs:
                out("   " + srow(f"centre-perp, {lab_}", xs, 2) + "  " + signs(xs))
        out("   " + srow("centre-perp, all", [r["centre"] - r["pe"]["lvl"] for r in sel], 2) + "  " + signs([r["centre"] - r["pe"]["lvl"] for r in sel]))
        for i in range(5):
            xs = [r["centre"] - r["pe"]["lvl"] for r in sel if r["wd"] == i]
            if xs:
                out("   " + srow(f"centre-perp, weekday {WDN[i]}", xs, 2))
    out("")
    out("-- PRINT minus perp at the close (perp = candle ending at the close or tape ref at the close)")
    sel = [r for r in ev_rows if r["print"] is not None and r["pcl"] is not None]
    for bk in BUCKETS:
        xs = [r["print"] - r["pcl"] for r in sel if bucket(r["dte"]) == bk]
        if xs:
            out("   " + srow(f"print-perp, DTE {bk}", xs, 2) + "  " + signs(xs))
    for lab_, hi_ in (("DTE 0-5 pooled", 5), ("DTE 0-10 pooled", 10)):
        xs = [r["print"] - r["pcl"] for r in sel if r["dte"] <= hi_]
        if xs:
            out("   " + srow(f"print-perp, {lab_}", xs, 2) + "  " + signs(xs))
    out("   " + srow("print-perp, all", [r["print"] - r["pcl"] for r in sel], 2) + "  " + signs([r["print"] - r["pcl"] for r in sel]))
    for i in range(5):
        xs = [r["print"] - r["pcl"] for r in sel if r["wd"] == i]
        if xs:
            out("   " + srow(f"print-perp, weekday {WDN[i]}", xs, 2))
    out("   recorded closes (perp = tape ref at the close): " + "; ".join(f"{utc(r['close'],'%m-%d')} {fmt(r['print']-r['pcl'],2)} (DTE {r['dte']})" for r in sel if r["pname"] == "r"))
    ratio = [r["print"] / r["pcl"] for r in sel]
    out(f"   unit check: print / perp in $/bbl, median {statistics.median(ratio):.4f}, range {min(ratio):.3f}..{max(ratio):.3f}")
    out("")
    out("   path of the basis by day (closes with a perp level): print - perp at the close; centre@4h - perp@4h; (1-w) of H_CM")
    for r in ev_rows:
        if r["pcl"] is None:
            continue
        d4 = (r["c4"] - r["p4"]) if r["c4"] is not None and r["p4"] is not None else None
        pd = (r["print"] - r["pcl"]) if r["print"] is not None else None
        w = wgt(day_no(r["close"]))
        out(f"   {utc(r['close'],'%m-%d')} {WDN[r['wd']]} DTE {r['dte']:>2} (1-w)={fmt(1-w if w is not None else None,3,False)}  print-perp {fmt(pd,2)}  ctr@4h-perp@4h {fmt(d4,2)}")
    out("")

    # ---------------------------------------------------------------------------------------- 7. errors vs print
    out("7. WHO IS CLOSER TO THE REALISED PRINT, THE LADDER CENTRE OR THE PERP?  error = print - predictor; n = independent closes with both")
    for h in (1, 2, 4, 8, 24):
        sel = [r for r in recs if r["h"] == h and r["print"] is not None and r["centre"] is not None and r["pe"]["lvl"] is not None
               and r["pe"]["age"] is not None and r["pe"]["age"] <= LIVE_AGE]
        if not sel:
            out(f"-- h={h}h: no close with a two-sided centre and a live perp")
            continue
        ec = [r["print"] - r["centre"] for r in sel]
        ep = [r["print"] - r["pe"]["lvl"] for r in sel]
        win = sum(1 for a, b in zip(ec, ep) if abs(a) < abs(b))
        out(f"-- h={h}h: n={len(sel)}  centre err mean {fmt(statistics.mean(ec),2)} MAE {statistics.mean(abs(x) for x in ec):.2f} RMSE {math.sqrt(statistics.mean(x*x for x in ec)):.2f}"
            f" | perp err mean {fmt(statistics.mean(ep),2)} MAE {statistics.mean(abs(x) for x in ep):.2f} RMSE {math.sqrt(statistics.mean(x*x for x in ep)):.2f} | centre closer in {win} of {len(sel)}")
        for bk in BUCKETS + ["0-5 pooled", "6-20 pooled"]:
            ss = [r for r in sel if (bucket(r["dte"]) == bk if bk in BUCKETS else (r["dte"] <= 5 if bk == "0-5 pooled" else 6 <= r["dte"] <= 20))]
            if ss:
                a = [r["print"] - r["centre"] for r in ss]
                b = [r["print"] - r["pe"]["lvl"] for r in ss]
                wn = sum(1 for x, y in zip(a, b) if abs(x) < abs(y))
                out(f"     DTE {bk:<15} n={len(ss):<3} centre err mean {fmt(statistics.mean(a),2)} MAE {statistics.mean(abs(x) for x in a):.2f} | perp err mean {fmt(statistics.mean(b),2)} MAE {statistics.mean(abs(x) for x in b):.2f} | centre closer {wn}/{len(ss)}")
    out("")
    out("   Ladder centre vs print on ALL events with frames (no perp needed; every expiry cycle since 09-23): error = print - centre")
    for h in (2, 4, 8, 24):
        sel = [r for r in recs if r["h"] == h and r["print"] is not None and r["centre"] is not None]
        out(f"-- h={h}h: " + srow("print - centre", [r['print'] - r['centre'] for r in sel], 2) + f"  MAE {statistics.mean(abs(r['print']-r['centre']) for r in sel):.2f}")
        for bk in BUCKETS:
            xs = [r["print"] - r["centre"] for r in sel if bucket(r["dte"]) == bk]
            if xs:
                out("   " + srow(f"DTE {bk}", xs, 2) + f"  MAE {statistics.mean(abs(x) for x in xs):.2f}  " + signs(xs).replace("neg", "centre above print in"))
        for lab_, hi_ in (("DTE 0-2 pooled", 2), ("DTE 0-5 pooled", 5)):
            xs = [r["print"] - r["centre"] for r in sel if r["dte"] <= hi_]
            if xs:
                out("   " + srow(lab_, xs, 2) + f"  MAE {statistics.mean(abs(x) for x in xs):.2f}  " + signs(xs).replace("neg", "centre above print in"))
    out("   by expiry cycle, h=4h (error = print - centre; DTE<=5 = the last 5 days before that expiry):")
    sel4 = [r for r in recs if r["h"] == 4 and r["print"] is not None and r["centre"] is not None]
    for i, E in enumerate(EXP[:4]):
        lo = EXP[i - 1] if i else dno(2026, 8, 1)
        xs = [r["print"] - r["centre"] for r in sel4 if lo < day_no(r["close"]) <= E]
        nr = [r["print"] - r["centre"] for r in sel4 if lo < day_no(r["close"]) <= E and r["dte"] <= 5]
        out("   " + srow(f"cycle ending {date_of(E)}", xs, 2) + "   | DTE<=5: " + srow("", nr, 2).strip())
    out("")

    # ---------------------------------------------------------------------------------------- 8. H_CM fit
    out("8. H_CM (OVERREACT-812): centre - perp = -(1-w) S.  S fitted by least squares through the origin on closes that have a perp level (S = F1 - F2 in $/bbl).")
    for (lab, e_lo, e_hi) in (("cycle ending 11-30 (F27 expiry), closes 11-26..11-30", dno(2026, 11, 25), dno(2026, 11, 30)),
                              ("cycle ending 12-30 (G27 expiry), closes 12-01..12-24", dno(2026, 11, 30), dno(2026, 12, 30))):
        for h in (4, 24):
            sel = [r for r in recs if r["h"] == h and r["centre"] is not None and r["pe"]["lvl"] is not None and r["pe"]["age"] is not None
                   and r["pe"]["age"] <= LIVE_AGE and e_lo < day_no(r["close"]) <= e_hi]
            if len(sel) < 3:
                out(f"-- {lab}, h={h}: n={len(sel)} (too few)")
                continue
            x = [1.0 - wgt(day_no(r["close"])) for r in sel]
            y = [r["centre"] - r["pe"]["lvl"] for r in sel]
            S = -sum(a * b for a, b in zip(x, y)) / sum(a * a for a in x)
            res = [b + S * a for a, b in zip(x, y)]
            sd = math.sqrt(sum(q * q for q in res) / (len(sel) - 1))
            seS = sd / math.sqrt(sum(a * a for a in x))
            mx, my = sum(x) / len(x), sum(y) / len(y)
            sxx = sum((a - mx) ** 2 for a in x)
            sl = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx if sxx > 0 else float("nan")
            ic = my - sl * mx
            out(f"-- {lab}, h={h}: n={len(sel)}; through-origin S = {S:.3f} +- {seS:.3f} (resid sd {sd:.3f}); free OLS offset = {ic:+.3f} {sl:+.3f}*(1-w)   [(1-w) {min(x):.3f}..{max(x):.3f}]")
            for r, a, b in zip(sel, x, y):
                out(f"      {utc(r['close'],'%m-%d')} {WDN[r['wd']]} DTE {r['dte']:>2} (1-w) {a:.3f}  offset {b:+.2f}  H_CM(S) {-S*a:+.2f}  resid {b+S*a:+.2f}")
    out("")

    # ---------------------------------------------------------------------------------------- 9. the 12-28 close
    out("9. THE 12-28 CLOSE (KXBRENTD-26DEC2817): the ladder centre against every perp field, every recorded frame")
    tgt = "K:KXBRENTD-26DEC2817"
    k28 = ev[tgt]["close"]
    out(f"close {utc(k28,'%F %H:%M')}Z, DTE {dte(k28)}, (1-w) {1-wgt(day_no(k28)):.3f}; recorded frames: {len(by_ev[tgt])}")
    out(f"{'frame (UTC)':<13}{'rungs':>6}{'ctr fit':>9}{'ctr int':>9}{'bnd lo':>8}{'bnd hi':>8}{'s':>6}{'ref':>8}{'mark':>8}{'last':>8}{'mid':>8}{'open':>5}{'c-ref':>8}{'c-mark':>8}{'c-mid':>8}")
    f28 = []
    for e_, ts, src, a, pp in by_ev[tgt]:
        pe = perp_at(ts, src, pp)
        f28.append((ts, a, pe))
        cf = a["c_fit"]
        out(f"{utc(ts):<13}{a['n_two']:>6}{fmt(cf,2,False):>9}{fmt(a['c_int'],2,False):>9}{fmt(a['c_lo'],2,False):>8}{fmt(a['c_hi'],2,False):>8}{fmt(a['s_fit'],2,False):>6}"
            f"{fmt(pe['ref'],2,False):>8}{fmt(pe['mark'],2,False):>8}{fmt(pe['last'],2,False):>8}{fmt(pe['mid'],2,False):>8}{str(pe['open']):>5}"
            f"{fmt(cf-pe['ref'],2) if cf and pe['ref'] else 'n/a':>8}{fmt(cf-pe['mark'],2) if cf and pe['mark'] else 'n/a':>8}{fmt(cf-pe['mid'],2) if cf and pe['mid'] else 'n/a':>8}")
    out("")
    refs = [(ts, pe["ref"]) for ts, a, pe in f28 if pe["ref"]]
    i = len(tape) - 1
    while i > 0 and tape[i - 1][4] == tape[-1][4]:
        i -= 1
    first_frozen = tape[i][0]                     # first tape row carrying the ref value that is still current
    out(f"perp ref now {refs[-1][1]:.2f}; the tape shows it unchanged since {utc(first_frozen,'%F %H:%M')}Z (the tape's last row {utc(tape[-1][0],'%F %H:%M')}Z, i.e. frozen {(tape[-1][0]-first_frozen)/3600:.1f} h); "
        f"ICE halts 12-24 19:00Z (OVERREACT-812); every one of the {len(f28)} recorded 12-28 frames lies inside the freeze.")
    sel_after = [x for x in f28 if x[0] >= first_frozen and x[1]["c_fit"] is not None and x[2]["ref"]]
    out("   " + srow("frames since the freeze: ctr - ref", [x[1]["c_fit"] - x[2]["ref"] for x in sel_after], 2))
    out("   " + srow("frames since the freeze: ctr - mark", [x[1]["c_fit"] - x[2]["mark"] for x in sel_after if x[2]["mark"]], 2))
    out("   " + srow("frames since the freeze: ctr - mid", [x[1]["c_fit"] - x[2]["mid"] for x in sel_after if x[2]["mid"]], 2))
    out("   " + srow("frames since the freeze: ctr(interp) - ref", [x[1]["c_int"] - x[2]["ref"] for x in sel_after if x[1]["c_int"] is not None], 2))
    out("")
    p24 = ev["K:KXBRENTD-26DEC2417"]["print"]
    ref_frozen = refs[-1][1]
    late = sel_after[-12:]
    ctr_late = statistics.median([x[1]["c_fit"] for x in late])
    mark_last = f28[-1][2]["mark"]
    out(f"   DECOMPOSITION: 12-24 print {p24:.2f}; frozen ref {ref_frozen:.2f}; mark {fmt(mark_last,2,False)}; 12-28 centre (median of the last {len(late)} frames) {ctr_late:.2f}")
    out(f"   centre - frozen ref = {ctr_late-ref_frozen:+.2f}  =  (centre - 12-24 print) {ctr_late-p24:+.2f}  +  (12-24 print - frozen ref) {p24-ref_frozen:+.2f}")
    out("   (12-24 print - ref) = the print source's basis to the perp at the last live close, DTE 6; (centre - 12-24 print) = how far the ladder prices the next close from the last print.")
    out("")
    out("   H_CM projection for the 12-28 close: offset = -(1-w) S, (1-w) = " + f"{1-wgt(day_no(k28)):.3f}" + ", S fitted on the 12-01..12-24 closes:")
    for h in (4, 24):
        sel = [r for r in recs if r["h"] == h and r["centre"] is not None and r["pe"]["lvl"] is not None and r["pe"]["age"] is not None
               and r["pe"]["age"] <= LIVE_AGE and dno(2026, 11, 30) < day_no(r["close"]) <= dno(2026, 12, 30)]
        if len(sel) < 3:
            continue
        x = [1.0 - wgt(day_no(r["close"])) for r in sel]
        y = [r["centre"] - r["pe"]["lvl"] for r in sel]
        S = -sum(a * b for a, b in zip(x, y)) / sum(a * a for a in x)
        omega = 1 - wgt(day_no(k28))
        pred = -S * omega
        obs_ref, obs_mark = ctr_late - ref_frozen, (ctr_late - mark_last if mark_last else None)
        out(f"     h={h} (n={len(sel)}): S = {S:.3f} -> projected centre - live ref at 12-28 = {pred:+.3f}; observed centre - frozen ref {obs_ref:+.2f}, centre - mark {fmt(obs_mark,2)}")
        out(f"        share of the observed gap explained by the projected roll offset: vs ref {pred/obs_ref:.0%}" + (f", vs mark {pred/obs_mark:.0%}" if obs_mark else ""))
        w_f = wgt(day_no(first_frozen))
        drift = -(wgt(day_no(k28)) - w_f) * S
        out(f"        ref's own roll drift between the freeze day ({date_of(day_no(first_frozen))}, w {w_f:.3f}) and 12-28 (w {wgt(day_no(k28)):.3f}): {drift:+.3f} (a live ref would have moved by this with no market move)")
    # implied S from the recent stable stretch: S_t = -(print - perp at close)/(1-w)
    srows = [(r["close"], r["dte"], -(r["print"] - r["pcl"]) / (1 - wgt(day_no(r["close"])))) for r in ev_rows
             if r["print"] is not None and r["pcl"] is not None and r["close"] > dno(2026, 11, 30) * 86400 + 86400 and wgt(day_no(r["close"])) < 0.99]
    out("   implied calendar spread S_t = -(print - perp at close)/(1-w) per close of the 12-30 cycle (what H_CM needs the F1-F2 spread to be; the 12-20 chart copy in OVERREACT-812 says 2.22):")
    out("      " + "  ".join(f"{utc(k,'%m-%d')}:{sv:+.2f}" for k, d_, sv in srows))
    S4 = statistics.mean([sv for k, d_, sv in srows][-4:])
    out(f"   mean of the last four closes (12-21..12-24): S = {S4:.2f};  mean of all {len(srows)}: {statistics.mean([sv for _, _, sv in srows]):.2f}  (sd of the last four {statistics.stdev([sv for _, _, sv in srows][-4:]):.2f})")
    w28, w24 = wgt(day_no(k28)), wgt(dno(2026, 12, 24))
    live_off = -(1 - w28) * S4
    drift = -(w28 - w24) * S4
    out(f"   H_CM with S = {S4:.2f}: (a) offset of the ladder to a LIVE ref at the 12-28 close = -(1-w28) S = {live_off:+.2f}  [(1-w28) = {1-w28:.3f}];"
        f" (b) roll-down the ref would have made between 12-24 (w {w24:.3f}) and 12-28 (w {w28:.3f}) = {drift:+.2f};  (a)+(b) = {live_off+drift:+.2f} expected centre - FROZEN ref with no news")
    obs_ref, obs_mark = ctr_late - ref_frozen, ctr_late - mark_last
    out(f"   observed: centre - frozen ref {obs_ref:+.2f}, centre - mark {obs_mark:+.2f}  ->  (a) alone explains {live_off/obs_ref:.0%} of the ref gap and {live_off/obs_mark:.0%} of the mark gap;  (a)+(b) explains {(live_off+drift)/obs_ref:.0%} of the ref gap (the remainder {obs_ref-(live_off+drift):+.2f} would be news/risk premium)")
    out(f"   model-free: 12-24 print - frozen ref = {p24-ref_frozen:+.2f} = {(p24-ref_frozen)/obs_ref:.0%} of the ref gap; centre - 12-24 print = {ctr_late-p24:+.2f} (section 11: normal size for a Monday ladder)")
    out("")

    # ---------------------------------------------------------------------------------------- 10. shut-perp frames
    out("10. SHUT-PERP FRAMES: ladder centre at 24 h / 48 h before a close that follows a gap (perp value older than 6 h at the frame) vs the stale perp and vs the print")
    out(f"{'close':<13}{'wd':<4}{'h':>3}{'ctr':>8}{'perp last':>10}{'age h':>7}{'c-perp':>8}{'print':>8}{'prt-ctr':>8}{'prt-prp':>8}")
    for r in recs:
        if r["h"] in (24, 48) and r["centre"] is not None and r["pe"]["candle"] is not None and r["src"] == "hist" and r["pe"]["age"] is not None and r["pe"]["age"] > 6 * 3600 and r["close"] > c_ts[0]:
            pr = r["print"]
            lv = r["pe"]["lvl"]
            out(f"{utc(r['close']):<13}{WDN[r['wd']]:<4}{r['h']:>3}{r['centre']:>8.2f}{lv:>10.2f}{r['pe']['age']/3600:>7.1f}{r['centre']-lv:>+8.2f}"
                f"{fmt(pr,2,False):>8}{fmt(pr-r['centre'] if pr else None,2):>8}{fmt(pr-lv if pr else None,2):>8}")
    # ---------------------------------------------------------------------------------------- 11. shut-market drift baseline
    out("")
    out("11. SHUT-MARKET DRIFT BASELINE: on every Monday close, the ladder centre 66 h before it (Sat 04:00Z, the same clock as the 12-26 03:58Z read; perp shut) minus the previous close's print")
    out("    (frame = latest at or before close-66h and at most 3 h older; previous close = the closes list's preceding event with a print; 12-28's previous close is Thu 12-24 because 12-25 has no ladder)")
    prints_by_close = [(k, ev[by_close[k]]["print"]) for k in closes if ev[by_close[k]]["print"] is not None]
    rows11 = []
    for k in closes:
        if wd(k) != 0:
            continue
        e = by_close[k]
        fr = pick(e, k - 66 * 3600, 3 * 3600)
        prev = [pr for kk, pr in prints_by_close if kk < k]
        if fr is None or fr[3]["c_fit"] is None or not prev:
            continue
        pk = [kk for kk, pr in prints_by_close if kk < k][-1]
        rows11.append((k, fr[3]["c_fit"], prev[-1], ev[e]["print"], pk))
    out(f"{'close':<13}{'ctr@66h':>9}{'prev print':>11}{'ctr-prev':>9}{'print-prev':>11}{'(print-ctr)':>12}")
    for k, c, pp_, pr, pk in rows11:
        out(f"{utc(k):<13}{c:>9.2f}{pp_:>11.2f}{c-pp_:>+9.2f}{fmt(pr-pp_ if pr is not None else None,2):>11}{fmt(pr-c if pr is not None else None,2):>12}")
    xs = [c - pp_ for k, c, pp_, pr, pk in rows11 if pr is not None]
    out("   " + srow("settled Mondays: ctr@66h - prev print", xs, 2) + "  " + signs(xs))
    out("   " + srow("settled Mondays: |ctr@66h - prev print|", [abs(x) for x in xs], 2))
    out("   " + srow("settled Mondays: print - prev print (the weekend move)", [pr - pp_ for k, c, pp_, pr, pk in rows11 if pr is not None], 2))
    k28c = [r for r in rows11 if r[0] == k28]
    if k28c:
        out(f"   12-28: ctr@66h {k28c[0][1]:.2f} minus the 12-24 print {k28c[0][2]:.2f} = {k28c[0][1]-k28c[0][2]:+.2f}")
    out("")

    # ---------------------------------------------------------------------------------------- 12. does the ladder add anything beyond the trailing basis?
    out("12. WALK-FORWARD: perp + mean of the last 3 earlier closes' (print - perp at close) versus the ladder centre, same frame, error vs the print (no look-ahead: only prints of earlier closes)")
    brow = []
    for r in ev_rows:
        if r["print"] is not None and r["pcl"] is not None:
            brow.append((r["close"], r["print"] - r["pcl"]))
    for h in (2, 4, 8):
        wins = []
        for r in recs:
            if r["h"] != h or r["print"] is None or r["centre"] is None or r["pe"]["lvl"] is None or r["pe"]["age"] is None or r["pe"]["age"] > LIVE_AGE:
                continue
            prior = [b for kk, b in brow if kk < r["close"]]
            if len(prior) < 3:
                continue
            b3 = statistics.mean(prior[-3:])
            wins.append((r["print"] - r["centre"], r["print"] - r["pe"]["lvl"], r["print"] - (r["pe"]["lvl"] + b3)))
        if wins:
            out(f"-- h={h}h n={len(wins)}: MAE centre {statistics.mean(abs(a) for a,_,_ in wins):.2f} | raw perp {statistics.mean(abs(b) for _,b,_ in wins):.2f} | perp + trailing-3 basis {statistics.mean(abs(c) for _,_,c in wins):.2f}"
                f" | centre beats perp+basis in {sum(1 for a,_,c in wins if abs(a) < abs(c))} of {len(wins)}; perp+basis beats raw perp in {sum(1 for _,b,c in wins if abs(c) < abs(b))} of {len(wins)}")
    out("")

    # ---------------------------------------------------------------------------------------- 13. empirical decay of the basis towards expiry
    out("13. EMPIRICAL PATH OF print - perp(close) IN THE 12-30 CYCLE (closes with DTE <= 20, n closes; consecutive days are strongly autocorrelated, so the effective n is smaller than shown)")
    pts13 = [(r["dte"], r["print"] - r["pcl"]) for r in ev_rows if r["print"] is not None and r["pcl"] is not None and r["dte"] is not None and r["dte"] <= 20 and r["close"] > dno(2026, 11, 30) * 86400]
    xs_, ys_ = [a for a, _ in pts13], [b for _, b in pts13]
    mx, my = statistics.mean(xs_), statistics.mean(ys_)
    sxx = sum((a - mx) ** 2 for a in xs_)
    sl = sum((a - mx) * (b - my) for a, b in zip(xs_, ys_)) / sxx
    ic = my - sl * mx
    res = [b - (ic + sl * a) for a, b in zip(xs_, ys_)]
    sd = math.sqrt(sum(q * q for q in res) / (len(xs_) - 2))
    se_sl = sd / math.sqrt(sxx)
    pred2 = ic + sl * 2
    se_pred = sd * math.sqrt(1 + 1 / len(xs_) + (2 - mx) ** 2 / sxx)
    out(f"   n={len(pts13)} closes, DTE {min(xs_)}..{max(xs_)}: print - perp = {ic:+.3f} {sl:+.4f} * DTE   (slope se {se_sl:.4f}, resid sd {sd:.3f})")
    out(f"   extrapolated to DTE 2 (12-28): {pred2:+.2f} +- {se_pred:.2f} (1 sd prediction); H_CM says -(1-w)S = about 0 to -0.16 there; persistence of the last 4 closes (12-21..12-24) says {statistics.mean([b for kk, b in brow][-4:]):+.2f}")
    out(f"   (trend over DTE 16 -> 6 on the recorded/candle closes: {[ (a, round(b,2)) for a, b in sorted(pts13, reverse=True) ]})")
    out("")

    # ---------------------------------------------------------------------------------------- 14. term structure of the ladders (daily vs weekly vs monthly) and 12-24 daily vs weekly
    out("14. LADDER TERM STRUCTURE: do the 12-28 daily, the 12-31 weekly and the 12-31 monthly (all after/before the 12-30 G27 expiry) share one centre?  (recorded frames)")
    mon = {}
    for fr in panel.frames(DATA):
        if not fr.get("ok"):
            continue
        by = collections.defaultdict(list)
        for m in fr["markets"]:
            if m.get("series") in ("KXBRENTMON", "KXBRENTW", "KXBRENTD") and (m.get("strike") or {}).get("type") == "greater" and m["event"] in (
                    "K:KXBRENTMON-26DEC3117", "K:KXBRENTW-26DEC3117", "K:KXBRENTD-26DEC2817", "K:KXBRENTW-26DEC2417", "K:KXBRENTD-26DEC2417"):
                by[m["event"]].append(m)
        if by:
            mon[fr["ts"]] = {e: analyse_ladder(ms) for e, ms in by.items()}
    def cc(a):
        return a["c_fit"] if a and a["c_fit"] is not None else (a["c_int"] if a else None)
    tss14 = sorted(t for t in mon if "K:KXBRENTD-26DEC2817" in mon[t])
    out(f"{'frame':<13}{'D 12-28':>9}{'W 12-31':>9}{'MON 12-31':>10}{'W-D':>7}{'MON-D':>7}  (fit centre; MON/W rungs are $2 apart, so +-0.1 to 0.3 interpolation error; rungs two-sided: D/W/MON)")
    for t in tss14[::3]:
        d, w_, m_ = mon[t].get("K:KXBRENTD-26DEC2817"), mon[t].get("K:KXBRENTW-26DEC3117"), mon[t].get("K:KXBRENTMON-26DEC3117")
        cd, cw, cm = cc(d), cc(w_), cc(m_)
        out(f"{utc(t):<13}{fmt(cd,2,False):>9}{fmt(cw,2,False):>9}{fmt(cm,2,False):>10}{fmt(cw-cd if cw and cd else None,2):>7}{fmt(cm-cd if cm and cd else None,2):>7}  {d['n_two'] if d else 0}/{w_['n_two'] if w_ else 0}/{m_['n_two'] if m_ else 0}")
    dd_ = [cc(mon[t]["K:KXBRENTD-26DEC2817"]) for t in tss14]
    mm_ = [(cc(mon[t].get("K:KXBRENTMON-26DEC3117")), cc(mon[t]["K:KXBRENTD-26DEC2817"])) for t in tss14 if mon[t].get("K:KXBRENTMON-26DEC3117") and cc(mon[t].get("K:KXBRENTMON-26DEC3117")) and cc(mon[t]["K:KXBRENTD-26DEC2817"])]
    ww_ = [(cc(mon[t].get("K:KXBRENTW-26DEC3117")), cc(mon[t]["K:KXBRENTD-26DEC2817"])) for t in tss14 if mon[t].get("K:KXBRENTW-26DEC3117") and cc(mon[t].get("K:KXBRENTW-26DEC3117")) and cc(mon[t]["K:KXBRENTD-26DEC2817"])]
    out("   " + srow("MON(12-31) - D(12-28), all frames", [a - b for a, b in mm_], 2))
    out("   " + srow("W(12-31) - D(12-28), all frames", [a - b for a, b in ww_], 2))
    out("   (second-listed theory: after G27 expires 12-30 the ladder sits on J27 and should step DOWN by the Mar-Apr spread, about 2 on the 12-20 chart copy (87.80 vs 85.73); one fixed contract: difference ~ 0)")
    out("   12-24 daily vs weekly (same close, same print), fit centre at h hours before the close:")
    for h in (48, 24, 8, 4, 2):
        a_ = pick("K:KXBRENTD-26DEC2417", ev["K:KXBRENTD-26DEC2417"]["close"] - h * 3600, TOL_REC)
        b_ = pick("K:KXBRENTW-26DEC2417", ev["K:KXBRENTD-26DEC2417"]["close"] - h * 3600, TOL_REC)
        ca, cb = (a_[3]["c_fit"] if a_ else None), (b_[3]["c_fit"] if b_ else None)
        out(f"     h={h:>2}: D {fmt(ca,2,False)}  W {fmt(cb,2,False)}  W-D {fmt(cb-ca if ca and cb else None,2)}")

    out("done")


if __name__ == "__main__":
    main()
