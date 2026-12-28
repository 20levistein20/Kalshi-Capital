#!/usr/bin/env python3
"""P5 desk: the first SETTLED path-market outcomes (engine history filing of 2026-12-27) against the desk's reflection pricing.

Read-only. Reads engine.panel (history_markets, history_frames, perp_candles) and engine.fees; writes nothing.
Deterministic (fixed seed, no clock). Run from anywhere:  python3 <this file>   (arg `inv` prints sections 1-3 only).

PRE-REGISTRATION (fixed before any edge, Brier or P&L number was printed; the first run used `inv`, which prints only
inventory, coverage and the print-vs-perp basis; nothing below was changed afterwards):

 Events      Every market of a series whose name matches MAX|MIN|HIGHM|LOWM|HIT|WHEN in panel.history_markets. An event is COMPLETE
             if the date in its id is <= 2026-12-27 (a live month whose early-hit rungs alone have settled is not a sample).
             Only complete events enter any score. One event = one independent bet; nested rungs are one bet.
 Event end   T_E. WTI series: the date in the id at 19:00 America/New_York (checked against the latest rung close, printed).
             AAA series: the latest rung close. ICE's last settle in a WTI window is 14:30 ET on the last weekday <= T_E.
 Why not T=each rung's own close: a rung that is hit closes EARLY (at the hit), so "T-24h of its own close" selects on the
             outcome. Frames are therefore T_E - H, H in {168,72,48,24,12,6,2} h, and a rung is in the sample at a frame only if
             its close > that frame (it was alive), whatever its outcome. The history keeps only the ~192 h before EACH rung's own
             close, so a rung hit before the frame has no row after its close.
 Quote       As-of row = the latest hourly row of the rung with ts <= T and T - ts <= 3 h (closing bid/ask of that hour; one quote
             an hour, sizes unknown). Usable = both yb and ya present and yb <= ya. mid = (yb+ya)/2.
 Samples     S1 = usable and spread <= 0.15 (PRIMARY).  S2 = S1 and 0.05 <= mid <= 0.95 (contested).  S3 = usable, any spread.
 Perp        KXWTIFUTURE hourly candles (ts = period END), underlying = price / 0.01 (cs of the live frames; the printed basis checks it).
             Only candles with end <= T are used. S = close of the last such candle (age <= 72 h, a weekend), else unpriced.
 Vol         sigma_hat = engine.sdk.realized_vol of the candle closes with end in (T-336h, T] (sum of squared log returns over
             elapsed time, annualised, YEAR_S = 365 d). Needs >= 120 returns. No multiplier, no floor, no uncertainty band
             (the desk's M4 uses 1.15 x, a 0.12 floor and +-20%: NOT used; one raw vol, so the formula itself is what is scored).
 Window      w0 = earliest `open` among the event's listed rungs ('between Issuance and <date>'; data/meta/rules.json holds the rule
             text of LIVE markets only, so no settled event has its own text here). Sensitivity: w0 = first UTC day of the event month.
 Formula     DESK.reflect (strategies/p5_path/p5_reflect_extremum_m4.py), kind hi for MAX/HIGHM (B = strike floor), lo for MIN/LOWM
             (B = strike cap), shift = 0.5826 sigma sqrt(86400 s / YEAR_S) (daily settle observation, as the desk's MAP), horizon
             = (T_E - 4.5 h - T) in years (4.5 h = 14:30 ET settle to 19:00 ET close); horizon <= 0 -> reflection unpriced.
 Running ext. Desk rule on perp hourly HIGHS (hi) / LOWS (lo): strict = candles on UTC days >= day(w0)+1, wide = days >= day(w0),
             hit_buf 0.004. strict beyond B(1 -+ buf) = PERP-DECIDED YES (reported apart, not in the model sample);
             wide within buf of B (and not strict) = AMBIGUOUS (unpriced, as the desk stands aside); else reflection from S.
             The perp archive starts 2026-10-14 14:00Z: a window opened earlier has an INCOMPLETE running extreme (flagged).
 Truth state ICE settles are public, so at T a rung is TRUTH-DECIDED YES if res = 1 and its hit settle <= T, where hit settle = the
             last 14:30-ET weekday settle <= the rung's close (US holidays ignored); TRUTH-DECIDED NO if res = 0 and T >= the
             event's last settle. These rungs are NOT in the model sample (S1..S3 model rows are truth-undecided only).
             A price-based lag check (first row with yb >= 0.90 after the hit settle) is printed, not used.
 Scores      Brier = mean (p - outcome)^2. Event value at an offset = mean over its eligible rungs; event value = mean over the
             offsets with >= 1 rung; pooled value = mean over events. Model and market are scored on the SAME rungs. n events printed
             with every number.
 Edge        Buy the model-favoured side at the ask (YES if p > mid else NO at 1 - yb), taker fee = engine.fees.kalshi_fee(px, 100,
             mult)/100 per contract, P&L = payoff - price - fee. Trade only if p_side - price - fee >= 0.05 (the desk's min_edge)
             [E1], or every rung [E0]. Event P&L at an offset = mean over its traded rungs; event value = mean over offsets with a trade.
 Intervals   Over EVENTS only: exact bootstrap (all n^n resamples when n^n <= 2e6, else 20000 seeded) 2.5/97.5 percentiles of the
             mean, min/max of the event values, and the exact two-sided binomial sign test (k positive of n). With n of 1 to 3 these
             are descriptive; any positive number is a lead, not an edge.
 Decided     (a) TRUTH-DECIDED rungs (no model): the market price on them, and the net P&L of buying the certain side at the ask at the
             first row >= decision + 1 h (YES rungs: hit settle; NO rungs: last settle), event value = mean over rungs. (b) PERP-DECIDED
             rungs at the offsets: buy YES at the ask when the perp strict extreme passed B and the rung is not yet truth-decided;
             event value = mean over its perp-decided rung-frames. (c) the basis: perp mid
             of the 14:00 and 15:00 ET candle closes on a hit day vs the ICE settle print v of the rung (v is per rung in the history).
 Added after the first full run (declared here, counted in 'Tried'): (d) a funnel of truth-decided rungs (rows after the decision) and the
             rung-row price distribution from decision + 1 h to close; D0 = the same first-row P&L as (a) but at the first row >= the
             decision itself (no +1 h wait), because D1 had very few tradable rungs; D95 = per rung the first row >= decision + 1 h with ask < 0.95; section 4b lists every model-sample rung.
             Table (a) of section 7 was changed after the first run to use the one side that matters (ya for YES-decided, yb for NO-decided)
             instead of requiring both sides.
 Tried       Every cell whose score is computed is counted by tried(); the total is printed.
"""
import sys
import math
import random
import bisect
import datetime as dt
from zoneinfo import ZoneInfo
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from engine import panel                                  # noqa: E402
from engine.fees import kalshi_fee                        # noqa: E402
from engine.sdk import realized_vol, YEAR_S               # noqa: E402
from strategies.p5_path.p5_reflect_extremum_m4 import ReflectExtremumM4 as DESK   # noqa: E402

DATA = str(REPO / "data")
ET = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
HOURS = [168, 72, 48, 24, 12, 6, 2]
STALE_S = 3 * 3600
SPREAD_MAX = 0.15
CONTEST = (0.05, 0.95)
CS = 0.01
WIN_H = 336
MIN_RET = 120
HIT_BUF = 0.004
SHIFT_K = 0.5826
MIN_EDGE = 0.05
LAST_COMPLETE = dt.date(2026, 12, 27)
PATH_RE = ("MAX", "MIN", "HIGHM", "LOWM", "HIT", "WHEN")
MON = {m: i + 1 for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
SEED = 20261228

TRIED = {}


def tried(label):
    TRIED[label] = TRIED.get(label, 0) + 1


def fmt_t(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%MZ") if ts is not None else "None"


def f2(x, n=3):
    return "   n/a" if x is None else ("%+.*f" % (n, x))


def f3(x, n=3):
    return "  n/a" if x is None else ("%.*f" % (n, x))


# ------------------------------------------------------------------ time helpers (ICE settle 14:30 ET)
def settle_ts(d):
    return dt.datetime(d.year, d.month, d.day, 14, 30, tzinfo=ET).timestamp()


def last_settle_le(ts):
    d = dt.datetime.fromtimestamp(ts, ET).date()
    for _ in range(10):
        if d.weekday() < 5 and settle_ts(d) <= ts:
            return settle_ts(d)
        d -= dt.timedelta(days=1)
    return None


def parse_event_date(series, event):
    tok = event.rsplit("-", 1)[-1]
    a, mon, b = int(tok[:2]), MON[tok[2:5]], int(tok[5:])
    if series.endswith("HIGHM") or series.endswith("LOWM"):
        d, y = a, b
    else:
        y, d = a, b
    return dt.date(2000 + y, mon, d)


def kind_of(series):
    return "hi" if (series.endswith("MAX") or series.endswith("MAXM") or series.endswith("HIGHM")) else "lo"


# ------------------------------------------------------------------ statistics over events
def boot_mean(vals, rng_seed=SEED):
    """(mean, lo, hi, mode) exact-bootstrap 2.5/97.5 percentiles of the mean over events."""
    n = len(vals)
    if n == 0:
        return None
    m = sum(vals) / n
    if n == 1:
        return (m, m, m, "n=1")
    if n ** n <= 2_000_000:
        import itertools
        means = sorted(sum(vals[i] for i in c) / n for c in itertools.product(range(n), repeat=n))
        mode = "exact %d^%d" % (n, n)
    else:
        rng = random.Random(rng_seed)
        means = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(20000))
        mode = "20000 seeded"
    lo = means[int(0.025 * (len(means) - 1))]
    hi = means[int(math.ceil(0.975 * (len(means) - 1)))]
    return (m, lo, hi, mode)


def sign_p(k, n):
    """exact two-sided binomial p-value of k positives out of n at p = 0.5."""
    if n == 0:
        return None
    pr = [math.comb(n, i) / 2 ** n for i in range(n + 1)]
    return min(1.0, sum(p for p in pr if p <= pr[k] + 1e-12))


def fmt_ev(vals, scale=1.0, nd=4):
    """text: n, mean [boot lo, hi] (min..max) k+/n sign p."""
    if not vals:
        return "n=0"
    b = boot_mean([v * scale for v in vals])
    k = sum(1 for v in vals if v > 0)
    return "n=%d mean %s boot[%s,%s] (%s) min %s max %s  +:%d/%d signp %.3f" % (
        len(vals), f2(b[0], nd), f2(b[1], nd), f2(b[2], nd), b[3], f2(min(vals) * scale, nd), f2(max(vals) * scale, nd),
        k, len(vals), sign_p(k, len(vals)))


# ------------------------------------------------------------------ load
def load():
    hm = panel.history_markets(DATA)
    ev = {}
    for mid, ln in hm.items():
        m = ln["m"]
        s = m.get("series") or ""
        if not any(t in s for t in PATH_RE):
            continue
        ev.setdefault(m["event"], {"series": s, "rungs": {}})["rungs"][mid] = {
            "id": mid, "res": ln.get("res"), "ts": ln.get("ts"), "v": ln.get("v"), "vol": ln.get("vol"),
            "close": m["close"], "open": m.get("open"), "strike": m.get("strike") or {}, "fee": m.get("fee") or ["k", 1.0, 0],
            "event": m["event"], "series": s, "tail": mid.rsplit("-", 1)[-1]}
    for e, d in ev.items():
        s = d["series"]
        d["kind"] = kind_of(s)
        d["date"] = parse_event_date(s, e)
        d["complete"] = d["date"] <= LAST_COMPLETE
        rs = list(d["rungs"].values())
        for r in rs:
            r["B"] = r["strike"].get("floor") if d["kind"] == "hi" else r["strike"].get("cap")
        d["w0"] = min(r["open"] for r in rs if r["open"] is not None)
        d["max_close"] = max(r["close"] for r in rs)
        d["wti"] = s.startswith("KXWTI")
        if d["wti"]:
            d["T_E"] = dt.datetime(d["date"].year, d["date"].month, d["date"].day, 19, 0, tzinfo=ET).timestamp()
            d["last_settle"] = last_settle_le(d["T_E"])
        else:
            d["T_E"] = d["max_close"]
            d["last_settle"] = None
    return hm, ev


def load_quotes(ev):
    ids = {r["id"] for d in ev.values() for r in d["rungs"].values()}
    lo = min(r["open"] for d in ev.values() for r in d["rungs"].values() if r["open"]) - 3600
    hi = max(r["close"] for d in ev.values() for r in d["rungs"].values()) + 3600
    q = {i: [] for i in ids}
    for fr in panel.history_frames(DATA, start=lo, end=hi):
        t = fr["ts"]
        for m in fr["markets"]:
            i = m.get("id")
            if i in q:
                q[i].append((t, m.get("yb"), m.get("ya"), m.get("last"), m.get("volh")))
    for i in q:
        q[i].sort()
    return q


def asof(rows, T):
    """latest row with ts <= T and T - ts <= STALE_S -> (ts, yb, ya, last, volh) or None."""
    ts = [r[0] for r in rows]
    k = bisect.bisect_right(ts, T) - 1
    if k < 0 or T - rows[k][0] > STALE_S:
        return None
    return rows[k]


def usable(row):
    return row is not None and row[1] is not None and row[2] is not None and row[1] <= row[2]


# ------------------------------------------------------------------ perp
class Perp:
    def __init__(self, rows):
        self.rows = rows
        self.ts = [r[0] for r in rows]

    def upto(self, T):
        return bisect.bisect_right(self.ts, T)           # candles with end <= T are rows[:k]

    def spot(self, T):
        k = self.upto(T)
        if k == 0 or T - self.ts[k - 1] > 72 * 3600:
            return None
        return self.rows[k - 1][4] / CS

    def vol(self, T):
        k = self.upto(T)
        j = bisect.bisect_right(self.ts, T - WIN_H * 3600)
        ser = [(self.rows[i][0], self.rows[i][4] / CS) for i in range(j, k)]
        if len(ser) - 1 < MIN_RET:
            return None, len(ser) - 1
        return realized_vol(ser), len(ser) - 1

    def extremes(self, T, w0, kind):
        """(strict, wide) running extreme in underlying USD over candles with end <= T; None if no candle."""
        k = self.upto(T)
        d0 = int(w0 // 86400)
        st = wd = None
        for r in self.rows[:k]:
            day = int((r[0] - 1) // 86400)
            x = (r[2] if kind == "hi" else r[3]) / CS
            if day >= d0:
                wd = x if wd is None else (max(wd, x) if kind == "hi" else min(wd, x))
            if day >= d0 + 1:
                st = x if st is None else (max(st, x) if kind == "hi" else min(st, x))
        return st, wd

    def price(self, T):
        return (self.rows[self.upto(T) - 1][4] / CS) if self.upto(T) else None


def perp_status(kind, B, st, wd):
    if st is not None and ((kind == "hi" and st >= B * (1 + HIT_BUF)) or (kind == "lo" and st <= B * (1 - HIT_BUF))):
        return "hit"
    if wd is not None and ((kind == "hi" and wd >= B * (1 - HIT_BUF)) or (kind == "lo" and wd <= B * (1 + HIT_BUF))):
        return "amb"
    return "open"


# ------------------------------------------------------------------ truth state
def truth_state(r, d, T):
    if not d["wti"] or r["res"] is None:
        return None
    if r["res"] == 1.0:
        hs = last_settle_le(r["close"])
        return "YES" if (hs is not None and hs <= T) else None
    if r["res"] == 0.0 and T >= d["last_settle"]:
        return "NO"
    return None


def fee_pc(r, px):
    mult = r["fee"][1] if len(r["fee"]) > 1 and r["fee"][1] is not None else 1.0
    return kalshi_fee(px, 100, mult) / 100.0


def trade(r, p, row, thr):
    """(pnl, side, edge) for the model-favoured side at the ask, or None."""
    yb, ya = row[1], row[2]
    mid = 0.5 * (yb + ya)
    o = r["res"]
    if p > mid:
        side, px, pw, win = "Y", ya, p, o
    else:
        side, px, pw, win = "N", 1.0 - yb, 1.0 - p, 1.0 - o
    if px <= 0.0 or px >= 1.0:
        return None
    fee = fee_pc(r, px)
    edge = pw - px - fee
    if thr is not None and edge < thr:
        return None
    return (win - px - fee, side, edge)


# ------------------------------------------------------------------ main
def main(stage):
    hm, ev = load()
    out = print
    out("P5 path-history calibration, script p5-path-history-calibration-2026-12-28.py")
    out("repo data: history_markets %d markets; last data day %s" % (len(hm), LAST_COMPLETE))
    pcs = panel.perp_candles(DATA)
    perp = Perp(pcs["KXWTIFUTURE"])
    out("WTI perp candles (end stamps): %d rows %s .. %s; cs used %.2f" % (len(perp.rows), fmt_t(perp.ts[0]), fmt_t(perp.ts[-1]), CS))

    # ---- 1 inventory
    out("\n== 1. INVENTORY: every history market of a path-matching series, by event ==")
    ser = {}
    for d in ev.values():
        ser.setdefault(d["series"], []).append(d)
    out("series matched in panel.history_markets: " + ", ".join("%s(%d events)" % (s, len(v)) for s, v in sorted(ser.items())))
    allout = panel.outcomes(DATA)
    import re
    extra = {}
    for k in allout:
        mm = re.match(r"K:(KX[A-Z0-9]+)-", k)
        if mm and any(t in mm.group(1) for t in PATH_RE):
            extra[mm.group(1)] = extra.get(mm.group(1), 0) + 1
    out("series with a result anywhere in panel.outcomes (n results): " + ", ".join("%s %d" % (s, n) for s, n in sorted(extra.items())))
    out("  of these NOT in history_markets (no static fields, no frames, so not usable here): " +
        (", ".join(s for s in sorted(extra) if s not in ser) or "none"))
    import json
    rules = json.load(open(REPO / "data" / "meta" / "rules.json"))
    nrule = sum(1 for d in ev.values() for r in d["rungs"].values() if rules.get(r["id"]))
    out("rule text in data/meta/rules.json for %d of %d inventoried rungs (live markets only)" % (nrule, sum(len(d["rungs"]) for d in ev.values())))
    hdr = "%-26s %-5s %4s %4s %4s %-15s %-12s %-12s %-12s %-12s %s"
    out(hdr % ("event", "kind", "rung", "YES", "NO", "strikes", "w0 (earliest open)", "latest close", "T_E used", "last settle", "complete"))
    for e in sorted(ev):
        d = ev[e]
        rs = d["rungs"].values()
        ky = [r["B"] for r in rs]
        ny = sum(1 for r in rs if r["res"] == 1.0)
        nn = sum(1 for r in rs if r["res"] == 0.0)
        out(hdr % (e[2:], d["kind"], len(d["rungs"]), ny, nn, "%g..%g" % (min(ky), max(ky)), fmt_t(d["w0"]), fmt_t(d["max_close"]),
                   fmt_t(d["T_E"]), fmt_t(d["last_settle"]) if d["last_settle"] else "-", "yes" if d["complete"] else "NO (live month)"))
    out("rung early closes: number of rungs of each event closing before the event end (hit rungs close at the hit)")
    for e in sorted(ev):
        d = ev[e]
        early = sum(1 for r in d["rungs"].values() if r["close"] < d["T_E"] - 3600)
        yes_early = sum(1 for r in d["rungs"].values() if r["close"] < d["T_E"] - 3600 and r["res"] == 1.0)
        out("  %-26s early-closed %3d of %3d (YES %d)   rung sets with both outcomes: %s" % (
            e[2:], early, len(d["rungs"]), yes_early,
            "yes" if any(r["res"] == 1.0 for r in d["rungs"].values()) and any(r["res"] == 0.0 for r in d["rungs"].values()) else "NO (one outcome only)"))
    for e in sorted(ev):
        d = ev[e]
        if d["wti"]:
            out("  T_E check %-24s id-date 19:00 ET %s vs latest rung close %s (%s)" % (
                e[2:], fmt_t(d["T_E"]), fmt_t(d["max_close"]), "equal" if abs(d["T_E"] - d["max_close"]) <= 3600 else "DIFFERENT"))

    # ---- 2 coverage
    out("\n== 2. PERP COVERAGE per WTI event (candles needed from w0 for the running extreme, and 120 hourly returns before the first frame) ==")
    for e in sorted(ev):
        d = ev[e]
        if not d["wti"]:
            continue
        first = perp.ts[0]
        cov = "none before event end" if d["T_E"] <= first else ("running extreme INCOMPLETE (w0 %s, candles from %s)" % (fmt_t(d["w0"]), fmt_t(first))
                                                                  if first > d["w0"] + 86400 else "complete from w0")
        vs = []
        for H in HOURS:
            sg, n = perp.vol(d["T_E"] - H * 3600)
            vs.append("%s" % ("%.2f" % sg if sg else "-"))
        out("  %-24s T_E %s  %s ; sigma_hat at H=%s: %s" % (e[2:], fmt_t(d["T_E"]), cov, "/".join(str(h) for h in HOURS), " ".join(vs)))
    out("  pricing needs WTI perp candles: events before %s are skipped, not invented" % fmt_t(perp.ts[0]))
    out("  AAA series: no perp exists (no pricing); the venue's AAA path markets get a market-only score.")

    # ---- 3 basis
    out("\n== 3. VENUE PRINT vs PERP: per distinct hit settle print v (rung level), perp = mean of closes of the 14:00 and 15:00 ET candles on the hit day ==")
    seen = set()
    rows_b = []
    for e in sorted(ev):
        d = ev[e]
        if not d["wti"]:
            continue
        for r in sorted(d["rungs"].values(), key=lambda x: (x["B"], x["id"])):
            if r["res"] != 1.0 or r["v"] is None:
                continue
            hs = last_settle_le(r["close"])
            key = (e, r["v"], hs)
            if key in seen:
                continue
            seen.add(key)
            day = dt.datetime.fromtimestamp(hs, ET).date()
            ends = [dt.datetime(day.year, day.month, day.day, h, 0, tzinfo=ET).timestamp() for h in (14, 15)]
            cl = []
            for t in ends:
                k = bisect.bisect_left(perp.ts, t)
                if k < len(perp.ts) and perp.ts[k] == t:
                    cl.append(perp.rows[k][4] / CS)
            rows_b.append((e, day, r["v"], (sum(cl) / len(cl)) if len(cl) == 2 else None))
    out("%-26s %-11s %8s %9s %8s %7s" % ("event", "hit day ET", "v", "perp", "perp-v", "%"))
    bas = []
    for e, day, v, pm in rows_b:
        if pm is None:
            out("%-26s %-11s %8.2f %9s %8s %7s" % (e[2:], day, v, "no candle", "", ""))
        else:
            out("%-26s %-11s %8.2f %9.2f %+8.2f %+6.1f%%" % (e[2:], day, v, pm, pm - v, (pm / v - 1) * 100))
            bas.append((pm - v, (pm / v - 1) * 100))
    if bas:
        m = sum(b[0] for b in bas) / len(bas)
        sd = (sum((b[0] - m) ** 2 for b in bas) / max(1, len(bas) - 1)) ** 0.5
        out("basis perp - ICE print over %d settle days: mean %+.2f USD, sd %.2f, min %+.2f, max %+.2f; mean %+.1f%% (the same print can recur in several rungs and events; days are the unit)" % (
            len(bas), m, sd, min(b[0] for b in bas), max(b[0] for b in bas), sum(b[1] for b in bas) / len(bas)))
        out("a perp-implied hit test with hit_buf %.1f%% is therefore %s" % (HIT_BUF * 100, "unreliable in both directions" if max(abs(b[1]) for b in bas) > HIT_BUF * 100 else "usable"))

    out("\nlag check (price-based, not used): first row with yb >= 0.90 after the hit settle, in hours after it, over truth-decided YES rungs")
    q = load_quotes(ev)
    lags = []
    for e in sorted(ev):
        d = ev[e]
        if not d["wti"]:
            continue
        for r in d["rungs"].values():
            if r["res"] != 1.0:
                continue
            hs = last_settle_le(r["close"])
            rows = [x for x in q[r["id"]] if x[0] >= hs and x[1] is not None and x[1] >= 0.90]
            if rows:
                lags.append((rows[0][0] - hs) / 3600.0)
    if lags:
        lags.sort()
        out("  rungs %d, lag h: min %.1f median %.1f max %.1f; share with lag <= 1 h %.0f%%" % (
            len(lags), lags[0], lags[len(lags) // 2], lags[-1], 100.0 * sum(1 for x in lags if x <= 1.0) / len(lags)))
    if stage == "inv":
        return

    # ---------------------------------------------------------------- model sample
    cells = {}          # (event, H) -> dict of lists
    perp_hit_rows = {}  # (event, H) -> rows perp-decided YES
    status_count = {}
    flips = 0
    nstat = 0
    truth_rows = {}     # (event, H) -> truth-decided alive rungs [(rung, state, row)]
    for e in sorted(ev):
        d = ev[e]
        if not d["complete"]:
            continue
        month0 = dt.datetime(d["date"].year, d["date"].month, 1, tzinfo=UTC).timestamp()
        for H in HOURS:
            T = d["T_E"] - H * 3600
            c = {"model": [], "mkt_only": [], "perp_hit": [], "amb": 0, "unpriced": 0, "dead": 0, "noquote": 0, "truth": 0}
            sg, nret = (perp.vol(T) if d["wti"] else (None, 0))
            S = perp.spot(T) if d["wti"] else None
            horizon = (d["T_E"] - 4.5 * 3600 - T) / YEAR_S if d["wti"] else None
            for r in sorted(d["rungs"].values(), key=lambda x: (x["B"], x["id"])):
                if r["close"] <= T or (r["open"] is not None and r["open"] > T):
                    c["dead"] += 1
                    continue
                row = asof(q[r["id"]], T)
                ts_ = truth_state(r, d, T)
                if ts_ is not None:
                    c["truth"] += 1
                    truth_rows.setdefault((e, H), []).append((r, ts_, row))
                    continue
                if not usable(row):
                    c["noquote"] += 1
                    continue
                spread = row[2] - row[1]
                rec = {"r": r, "row": row, "mid": 0.5 * (row[1] + row[2]), "spread": spread}
                if not d["wti"]:
                    c["mkt_only"].append(rec)
                    continue
                if S is None or sg is None or horizon is None:
                    c["unpriced"] += 1
                    continue
                st, wd = perp.extremes(T, d["w0"], d["kind"])
                stt = perp_status(d["kind"], r["B"], st, wd)
                st2, wd2 = perp.extremes(T, month0, d["kind"])
                nstat += 1
                if perp_status(d["kind"], r["B"], st2, wd2) != stt:
                    flips += 1
                status_count[stt] = status_count.get(stt, 0) + 1
                if stt == "hit":
                    c["perp_hit"].append(rec)
                    continue
                if stt == "amb":
                    c["amb"] += 1
                    continue
                if horizon <= 0:
                    c["unpriced"] += 1
                    continue
                shift = SHIFT_K * sg * math.sqrt(86400.0 / YEAR_S)
                p = DESK.reflect(S, r["B"], horizon, sg, d["kind"], shift)
                if p is None:
                    c["unpriced"] += 1
                    continue
                rec["p"] = p
                c["model"].append(rec)
            c["sg"], c["S"], c["nret"], c["T"] = sg, S, nret, T
            cells[(e, H)] = c

    out("\n== 4. MODEL SAMPLE: rungs by state at each frame (alive = close > frame; usable quote; perp status vs truth) ==")
    out("sigma_hat/S are the desk's raw reflection inputs at the frame; 'truth' = ICE-settle-decided rungs (excluded from the model rows)")
    out("%-24s %4s %-12s %6s %8s %5s %5s %5s %6s %5s %5s %7s" % ("event", "H", "frame", "sigma", "S", "alive", "model", "perpH", "amb", "truth", "unpr", "noquote"))
    for (e, H) in sorted(cells, key=lambda k: (k[0], HOURS.index(k[1]))):
        c = cells[(e, H)]
        d = ev[e]
        if not d["wti"]:
            continue
        nal = len(c["model"]) + len(c["perp_hit"]) + c["amb"] + c["truth"] + c["unpriced"] + c["noquote"]
        out("%-24s %4d %-12s %6s %8s %5d %5d %5d %6d %5d %5d %7d" % (
            e[2:], H, fmt_t(c["T"]), ("%.3f" % c["sg"]) if c["sg"] else "-", ("%.2f" % c["S"]) if c["S"] else "-", nal,
            len(c["model"]), len(c["perp_hit"]), c["amb"], c["truth"], c["unpriced"], c["noquote"]))
    out("perp status over all priced rung-frames: %s; status changed by w0 = month start in %d of %d" % (
        ", ".join("%s %d" % (k, v) for k, v in sorted(status_count.items())), flips, nstat))

    out("\n== 4b. EVERY RUNG OF THE MODEL SAMPLE (S3: usable quote, any spread; truth-undecided; perp status open) ==")
    out("%-20s %4s %7s %6s %6s %6s %6s %6s %3s %s" % ("event", "H", "B", "p_mod", "yb", "ya", "mid", "sprd", "res", "S1"))
    for (e, H) in sorted(cells, key=lambda k: (k[0], HOURS.index(k[1]))):
        for x in cells[(e, H)]["model"]:
            out("%-20s %4d %7.2f %6.3f %6.2f %6.2f %6.3f %6.2f %3d %s" % (
                e[2:], H, x["r"]["B"], x["p"], x["row"][1], x["row"][2], x["mid"], x["spread"], int(x["r"]["res"]), "y" if x["spread"] <= SPREAD_MAX else "-"))
    out("perp-decided rung-frames (strict extreme past B by the buffer), not truth-decided:")
    for (e, H) in sorted(cells, key=lambda k: (k[0], HOURS.index(k[1]))):
        for x in cells[(e, H)]["perp_hit"]:
            out("%-20s %4d %7.2f   yb %s ya %s  res %d" % (e[2:], H, x["r"]["B"], x["row"][1], x["row"][2], int(x["r"]["res"])))

    # ---- helper: sample filters
    def pick(c, samp):
        rs = c["model"]
        if samp == "S1":
            return [x for x in rs if x["spread"] <= SPREAD_MAX]
        if samp == "S2":
            return [x for x in rs if x["spread"] <= SPREAD_MAX and CONTEST[0] <= x["mid"] <= CONTEST[1]]
        return rs

    def pick_mkt(c, samp):
        rs = c["mkt_only"]
        if samp == "S1":
            return [x for x in rs if x["spread"] <= SPREAD_MAX]
        if samp == "S2":
            return [x for x in rs if x["spread"] <= SPREAD_MAX and CONTEST[0] <= x["mid"] <= CONTEST[1]]
        return rs

    # ---- 5 brier
    out("\n== 5. BRIER: model (reflection on perp, truth-undecided rungs) vs market mid vs outcome, same rungs, by event and offset ==")
    out("unit = event; event value = mean over offsets of the mean over rungs; model-market < 0 means the model is better")

    def brier_table(group_fn, title, samp):
        out("\n-- %s, sample %s --" % (title, samp))
        out("%-24s %s" % ("event / offset H (n rungs: model Brier / market Brier)", ""))
        evvals = {}
        for e in sorted(ev):
            d = ev[e]
            if not d["complete"] or not group_fn(d):
                continue
            per = []
            parts = []
            for H in HOURS:
                rs = pick(cells[(e, H)], samp)
                if not rs:
                    parts.append("H%d -" % H)
                    continue
                tried("brier %s %s %s H%d" % (samp, title, e, H))
                bm = sum((x["p"] - x["r"]["res"]) ** 2 for x in rs) / len(rs)
                bk = sum((x["mid"] - x["r"]["res"]) ** 2 for x in rs) / len(rs)
                per.append((bm, bk))
                parts.append("H%d n%d %.4f/%.4f" % (H, len(rs), bm, bk))
            if per:
                evvals[e] = (sum(p[0] for p in per) / len(per), sum(p[1] for p in per) / len(per))
                out("  %-22s %s" % (e[2:], " | ".join(parts)))
                out("  %-22s EVENT mean over %d offsets: model %.4f market %.4f diff %+.4f" % ("", len(per), evvals[e][0], evvals[e][1], evvals[e][0] - evvals[e][1]))
            else:
                out("  %-22s no rung in the sample at any offset" % e[2:])
        return evvals

    def pooled_line(label, evvals):
        if not evvals:
            out("  %-30s n events 0" % label)
            return
        tried("brier pooled " + label)
        dm = [v[0] - v[1] for v in evvals.values()]
        mm = [v[0] for v in evvals.values()]
        mk = [v[1] for v in evvals.values()]
        out("  %-30s n events %d: model Brier %.4f market Brier %.4f; diff (model - market) %s" % (label, len(dm), sum(mm) / len(mm), sum(mk) / len(mk), fmt_ev(dm, 1.0, 4)))

    summary = {}
    for samp in ("S1", "S2", "S3"):
        for title, fn in (("KXWTIMAX", lambda d: d["series"] == "KXWTIMAX"), ("KXWTIMIN", lambda d: d["series"] == "KXWTIMIN")):
            summary[(samp, title)] = brier_table(fn, title, samp)
        out("  pooled over series, sample %s:" % samp)
        allv = {}
        for t in ("KXWTIMAX", "KXWTIMIN"):
            pooled_line(t, summary[(samp, t)])
            allv.update(summary[(samp, t)])
        pooled_line("KXWTIMAX+KXWTIMIN pooled", allv)
        summary[(samp, "ALL")] = allv

    # ---- 6 edge
    out("\n== 6. EDGE: buy the model-favoured side at the ask, net of the taker fee (engine/fees.py), per contract ==")
    out("E1 = trade only if the model's net edge >= %.2f; E0 = every rung. Event value = mean over offsets with a trade of the mean over traded rungs." % MIN_EDGE)

    def edge_for(e, samp, thr):
        per = []
        parts = []
        for H in HOURS:
            rs = pick(cells[(e, H)], samp)
            res_ = [trade(x["r"], x["p"], x["row"], thr) for x in rs]
            res_ = [t for t in res_ if t is not None]
            if not res_:
                parts.append("H%d -" % H)
                continue
            tried("edge %s thr %s %s H%d" % (samp, thr, e, H))
            per.append(sum(t[0] for t in res_) / len(res_))
            parts.append("H%d n%d %+.3f(%s)" % (H, len(res_), per[-1], "".join(sorted(set(t[1] for t in res_)))))
        return (sum(per) / len(per) if per else None), parts

    edge_vals = {}
    for samp in ("S1", "S2", "S3"):
        for thr, lab in ((MIN_EDGE, "E1"), (None, "E0")):
            out("\n-- sample %s, rule %s --" % (samp, lab))
            by = {}
            for e in sorted(ev):
                d = ev[e]
                if not d["complete"] or not d["wti"]:
                    continue
                v, parts = edge_for(e, samp, thr)
                if v is None:
                    out("  %-22s no trade at any offset" % e[2:])
                    continue
                out("  %-22s %s" % (e[2:], " | ".join(parts)))
                out("  %-22s EVENT net P&L/contract %+.4f" % ("", v))
                by[e] = v
            for t in ("KXWTIMAX", "KXWTIMIN"):
                vals = [v for e, v in by.items() if ev[e]["series"] == t]
                tried("edge pooled %s %s %s" % (samp, lab, t))
                out("  %-12s %s" % (t, fmt_ev(vals, 1.0, 4)))
            tried("edge pooled %s %s all" % (samp, lab))
            out("  %-12s %s" % ("POOLED", fmt_ev(list(by.values()), 1.0, 4)))
            edge_vals[(samp, lab)] = by

    # ---- 7 truth-decided
    out("\n== 7. ALREADY-DECIDED RUNGS: the market's price on rungs ICE settles had decided (no model) ==")
    out("(a) frames at the offsets: truth-decided alive rungs. YES-decided: the side that matters is the YES ask (want ~1); NO-decided: the YES bid (NO ask = 1 - yb; want yb ~0)")
    out("%-24s %4s %6s %6s %6s %8s %8s %8s %8s" % ("event", "H", "state", "alive", "quoted", "mean px", "min px", "px<.95", "no side"))
    for e in sorted(ev):
        d = ev[e]
        if not d["complete"] or not d["wti"]:
            continue
        for H in HOURS:
            rows = truth_rows.get((e, H), [])
            for stt in ("YES", "NO"):
                sel = [(r, row) for r, s_, row in rows if s_ == stt]
                if not sel:
                    continue
                tried("decided frame %s %s H%d" % (stt, e, H))
                if stt == "YES":
                    px = [row[2] for r, row in sel if row is not None and row[2] is not None]
                else:
                    px = [1.0 - row[1] for r, row in sel if row is not None and row[1] is not None]
                if not px:
                    out("%-24s %4d %6s %6d %6d  (no %s on any of the %d rungs)" % (e[2:], H, stt, len(sel), 0, "YES ask" if stt == "YES" else "YES bid", len(sel)))
                    continue
                out("%-24s %4d %6s %6d %6d %8.3f %8.3f %8d %8d" % (e[2:], H, stt, len(sel), len(px), sum(px) / len(px), min(px), sum(1 for x in px if x < 0.95), len(sel) - len(px)))

    def decided_first_row(lag_s, label, show_detail, cap=None):
        dec_events = {"YES": {}, "NO": {}}
        detail = []
        for e in sorted(ev):
            d = ev[e]
            if not d["wti"] or not d["complete"]:
                continue
            for stt in ("YES", "NO"):
                pn = []
                asks = []
                for r in sorted(d["rungs"].values(), key=lambda x: (x["B"], x["id"])):
                    if stt == "YES":
                        if r["res"] != 1.0:
                            continue
                        t_dec = last_settle_le(r["close"])
                    else:
                        if r["res"] != 0.0:
                            continue
                        t_dec = d["last_settle"]
                    rows = [x for x in q[r["id"]] if x[0] >= t_dec + lag_s and x[0] <= r["close"]]
                    pick_ = None
                    for x in (rows if cap is not None else rows[:1]):       # D1/D0: the first row only; D95: the first row under the cap
                        if stt == "YES":
                            if x[2] is None:
                                continue
                            px_, win = x[2], 1.0
                        else:
                            if x[1] is None:
                                continue
                            px_, win = 1.0 - x[1], 1.0
                        if px_ <= 0 or px_ >= 1:
                            continue
                        if cap is not None and px_ >= cap:
                            continue
                        pick_ = (x, px_, win)
                        break
                    if pick_ is None:
                        continue
                    x, px, win = pick_
                    fee = fee_pc(r, px)
                    pn.append(win - px - fee)
                    asks.append(px)
                    detail.append((e, stt, r["tail"], x[0] - t_dec, px, win - px - fee, x[4]))
                if pn:
                    tried("decided first row %s %s %s" % (label, stt, e))
                    dec_events[stt][e] = sum(pn) / len(pn)
                    out("  %-24s %-3s rungs %3d mean ask %.3f min ask %.3f  asks<0.95: %3d  net P&L/contract %+.4f" % (
                        e[2:], stt, len(pn), sum(asks) / len(asks), min(asks), sum(1 for a in asks if a < 0.95), sum(pn) / len(pn)))
        for stt in ("YES", "NO"):
            for t in ("KXWTIMAX", "KXWTIMIN"):
                vals = [v for e, v in dec_events[stt].items() if ev[e]["series"] == t]
                tried("decided pooled %s %s %s" % (label, stt, t))
                out("  decided %-3s %-9s %s" % (stt, t, fmt_ev(vals, 1.0, 4)))
            tried("decided pooled %s %s all" % (label, stt))
            out("  decided %-3s %-9s %s" % (stt, "POOLED", fmt_ev(list(dec_events[stt].values()), 1.0, 4)))
        n_shown = 0
        for e, stt, tail, lag, px, pnl, vh in detail:
            if px < 0.95:
                if not n_shown:
                    out("  rungs bought below 0.95 (event, state, rung, hours after decision, price paid, net P&L, contracts traded in that hour = volh):")
                out("  %-22s %-3s %-8s +%4.1f h  px %.2f  net %+.3f  volh %s" % (e[2:], stt, tail, lag / 3600.0, px, pnl, vh))
                n_shown += 1
        if not n_shown:
            out("  no rung was bought below 0.95")
        return dec_events

    out("\n(b) D1: first row >= decision + 1 h per rung (a decision = the settle that decided it), buy the CERTAIN side at the ask, net of the taker fee")
    out("    YES rungs: ask = ya; NO rungs (after the event's last settle): ask = 1 - yb, needs a bid. Event value = mean over rungs.")
    dec_events = decided_first_row(3600, "D1", True)
    out("\n(b') D0 (added after the first run): the same at the first row >= the decision itself (the closing quote of the hour that holds the settle, or the next)")
    dec_events0 = decided_first_row(0, "D0", True)
    out("\n(b'') D95 (added after the first run): per rung the first row >= decision + 1 h whose ask is below 0.95 (a trigger a taker could run), same P&L")
    dec_events95 = decided_first_row(3600, "D95", True, cap=0.95)

    out("\n(d) funnel of truth-decided rungs: how many were still quoted after the decision (the market closes at the hit, often within hours)")
    out("%-24s %-3s %6s %9s %10s %10s %9s  %s" % ("event", "st", "rungs", "row>=dec", "ask@>=dec+1h", "rows>=dec+1h", "rows<.95", "(rung-rows from decision + 1 h to close; YES: ya < .95, NO: 1 - yb < .95; mid-price in the last col)"))
    for e in sorted(ev):
        d = ev[e]
        if not d["wti"] or not d["complete"]:
            continue
        for stt in ("YES", "NO"):
            n = n_dec = n_ask = nrows = nlow = 0
            mids = []
            for r in d["rungs"].values():
                if (stt == "YES") != (r["res"] == 1.0):
                    continue
                t_dec = last_settle_le(r["close"]) if stt == "YES" else d["last_settle"]
                n += 1
                rows = [x for x in q[r["id"]] if x[0] >= t_dec and x[0] <= r["close"]]
                if rows:
                    n_dec += 1
                late = [x for x in rows if x[0] >= t_dec + 3600]
                side = [x for x in late if (x[2] is not None if stt == "YES" else x[1] is not None)]
                if side:
                    n_ask += 1
                for x in side:
                    nrows += 1
                    pxx = x[2] if stt == "YES" else 1.0 - x[1]
                    if pxx < 0.95:
                        nlow += 1
                    if x[1] is not None and x[2] is not None:
                        mids.append(0.5 * (x[1] + x[2]) if stt == "YES" else 1.0 - 0.5 * (x[1] + x[2]))
            if n:
                tried("decided funnel %s %s" % (stt, e))
                out("%-24s %-3s %6d %9d %10d %10d %9d  mid-based decided-side price mean %s over %d two-sided rows" % (
                    e[2:], stt, n, n_dec, n_ask, nrows, nlow, ("%.3f" % (sum(mids) / len(mids))) if mids else "-", len(mids)))

    out("\n(c) PERP-DECIDED YES rungs at the offsets (strict perp extreme past B by the buffer) that were NOT truth-decided: buy YES at the ask")
    pe = {}
    conf = {"perp_hit_truth_yes_later": 0, "perp_hit_truth_no": 0}
    for e in sorted(ev):
        d = ev[e]
        if not d["complete"] or not d["wti"]:
            continue
        pn = []
        for H in HOURS:
            rs = [x for x in cells[(e, H)]["perp_hit"] if x["row"][2] is not None]
            for x in rs:
                r = x["r"]
                ya = x["row"][2]
                if ya <= 0 or ya >= 1:
                    continue
                if r["res"] == 1.0:
                    conf["perp_hit_truth_yes_later"] += 1
                else:
                    conf["perp_hit_truth_no"] += 1
                pn.append((r["res"] - ya - fee_pc(r, ya)))
            if rs:
                tried("perp-decided %s H%d" % (e, H))
        if pn:
            pe[e] = sum(pn) / len(pn)
            out("  %-24s rung-frames %3d  net P&L/contract (mean over rung-frames; one event) %+.4f" % (e[2:], len(pn), pe[e]))
    out("  perp said hit, rung not yet ICE-decided: later YES %d, resolved NO %d rung-frames" % (conf["perp_hit_truth_yes_later"], conf["perp_hit_truth_no"]))
    tried("perp-decided pooled")
    out("  POOLED %s" % fmt_ev(list(pe.values()), 1.0, 4))

    # ---- 8 AAA
    out("\n== 8. AAA national-average path markets: market mid vs outcome only (no perp, so no model), same offsets from the latest rung close ==")
    for samp in ("S1", "S2", "S3"):
        out("\n-- sample %s --" % samp)
        evb = {}
        for e in sorted(ev):
            d = ev[e]
            if d["wti"] or not d["complete"]:
                continue
            per = []
            parts = []
            for H in HOURS:
                rs = pick_mkt(cells[(e, H)], samp)
                if not rs:
                    parts.append("H%d -" % H)
                    continue
                tried("aaa %s %s H%d" % (samp, e, H))
                bk = sum((x["mid"] - x["r"]["res"]) ** 2 for x in rs) / len(rs)
                per.append(bk)
                parts.append("H%d n%d %.4f" % (H, len(rs), bk))
            if per:
                evb[e] = sum(per) / len(per)
            out("  %-22s %s%s" % (e[2:], " | ".join(parts), ("  EVENT %.4f" % evb[e]) if e in evb else "  no rung in the sample"))
        for t in ("KXAAAGASMAXM", "KXAAAGASMINM"):
            vals = [v for e, v in evb.items() if ev[e]["series"] == t]
            out("  %-14s n events %d mean market Brier %s" % (t, len(vals), ("%.4f" % (sum(vals) / len(vals))) if vals else "-"))
        out("  %-14s n events %d mean market Brier %s" % ("both", len(evb), ("%.4f" % (sum(evb.values()) / len(evb))) if evb else "-"))

    # ---- 9 tried
    out("\n== 9. TRIED ==")
    fam = {}
    for k, v in TRIED.items():
        fam[k.split(" ")[0] + " " + (k.split(" ")[1] if k.split(" ")[0] in ("brier", "edge", "decided", "aaa") else "")] = fam.get(k.split(" ")[0] + " " + (k.split(" ")[1] if k.split(" ")[0] in ("brier", "edge", "decided", "aaa") else ""), 0) + 1
    out("score cells computed (each (sample, series/event, offset) or pooled line counted once): %d" % len(TRIED))
    out("sample definitions %d (S1, S2, S3), edge rules %d (E1, E0), spread filters 2 (<=%.2f, none), perp-decided rule 1, truth-decided entry rules 3 (D1 +1 h, D0, D95), each for YES and NO" % (3, 2, SPREAD_MAX))
    out("variants of the model: 1 (raw vol, no multiplier). Variants NOT run: vol multipliers, vol windows other than 336 h, basis-shifted spot, other offsets.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "full")
