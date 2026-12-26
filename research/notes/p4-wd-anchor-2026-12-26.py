#!/usr/bin/env python3
"""p4-wd-anchor-2026-12-26.py -- P4 (Retail fuel) research, PAPER MONEY.  Reads data/ through engine.panel only; writes nothing.

QUESTION. P4-06 (strategies/p4_fuel/p4_gas_ladder_drift.py) takes the 0.5 crossing of the nearest-closing DAILY ladder (KXAAAGASD)
as the 'level' and trades the WEEKLY ladder (KXAAAGASW) where its own crossing differs.  Its claim is: 'the nearest D ladder
(plus drift) predicts the weekly's final print better than the W ladder itself'.  This script tests the ANCHOR half of that claim
(c_D vs c_W) at lead times of 1..6 days, gas (KXAAAGASW/KXAAAGASD) and diesel (KXDIESELW/KXDIESELD).  The drift leg (RBOB lag 6 d,
k_up/k_down) is NOT tested: hourly perp candles only cover 30 days.  FRAMES: the history frames are hourly CLOSING bid/ask, sizes 0,
no perps; the recorded frames (from 2026-12-19 23:36Z) are ~30 min with sizes; both are used, the sample is overwhelmingly history.

PRE-DECLARED (written BEFORE any error / score was computed; coverage counts were looked at, see AMENDMENTS)
 PRIMARY (the only one): 'c_D versus c_W at L = 3 days, gas, RMSE'.  c_W = the W ladder's bot-style probit-linear 0.5 crossing, c_D =
   the crossing of the nearest-closing D event, frame-only (F) ladders, clock 'T' (below).  Statistic: RMSE(c_D) - RMSE(c_W), cents,
   on the events where both exist, 95% percentile bootstrap by event (10000 resamples, seed 20261226), plus a two-sided exact sign
   test on |e_D| vs |e_W|.  VERDICT RULE (fixed here):
     SUPPORTED     n >= 10 AND bootstrap CI upper bound < 0 AND sign-test p < 0.05.
     NOT SUPPORTED n >= 10 AND CI lower bound > -0.10 * RMSE(c_W)  (an improvement of >= 10% of the W RMSE is excluded at 95%).
     UNDERPOWERED  everything else (n < 10, or a CI that contains both 'no gain' and a >= 10% gain).
   Everything else printed is SECONDARY; the honest count of tests looked at is printed as 'N tried' (counted in code by tried()).
 DEFINITIONS
  Events: weekly event E with print date Y (from the ticker, e.g. K:KXAAAGASW-26DEC14 -> 2026-12-14), close C_W (the market `close`).
  Lead L in {1..6} days.  Clock 'T' (primary): target t* = C_W - L*86400 s.  The W frame is the LAST frame with ts <= t* whose age
   t* - ts <= 3 h (no look-ahead).  C_W is 23:59 ET, so clock T is the last hour of the ET day: the nearest D event is then in its last
   hour (it closes at the same clock).  Secondary clock 'M' (robustness): t* - 12 h (mid-day: nearest D has ~12 h left; the horizon is
   L + 0.5 days, labelled so).  Event unit = one weekly event; adjacent weeks are ONE regime, so n is the number of weeks, not of rungs.
  Ladder: rungs of the event sorted by strike (the full list = every rung of the event seen in history_markets or in any frame); value of
   a rung = the bot's rung_value (mid if two-sided; the bid if only a bid >= 0.5; else None), imported from the bot module itself.
   Frame-only 'F' ladder = the quotes of ONE frame (the hourly candle frame holds only the rungs that had a candle that hour).
   Composite 'C6' (secondary robustness): each rung's latest quote in (t* - 6 h, t*] (still no look-ahead; mixes up to 6 h of quotes).
  c_W (a) 'cross': the bot's own crossing() (probit-linear between the first rung < 0.5 and its ADJACENT predecessor >= 0.5 in the full
   list; None if that predecessor is not usable; probit clamped to [0.01,0.99]) -- imported from the bot module.
  c_W (b) 'ols' : OLS of probit(v) on strike over the usable rungs with 0.03 <= v <= 0.97 (tails excluded because the probit clamp flattens
   them), >= 3 rungs and a negative slope; median = -a/b.
  c_D = the 'cross' crossing of the nearest-closing D event with close >= frame ts that was quoted at/before t* (latest D frame <= t*, age
   <= 3 h) = label 'open'.  If none is open or its ladder has no crossing: the latest D frame <= t*, any D event, <= 30 h old, with a crossing
   = label 'stale' (age printed).  c_D is NEVER carried by a drift in this test (the bot adds one); it is the level only.
  Placebo c_D1 / c_D2: the same selection made at t* - 1 d / t* - 2 d (the D event two days earlier = the stale anchor), same labels.
  Print P(date) = the exact print of that date from aaa_exact_prints.csv (the D-event settlement prints; cross-checked against the W
   event's own panel print).  Last = P(d0-1) where d0 = UTC date of the W frame ts (a print of date d is published the morning of d, ET).
   Trend = Last + L * (P(d0-1) - P(d0-6)) / 5  (the task's spec; the true gap from the last print to Y is L+1 days, so Trend+ = Last +
   (L+1) * the same mean is also shown as an extra benchmark).  Error e = 100 * (P(Y) - forecast), cents; |e| and e^2 scored.
  Pairs (A vs B) are scored on the events where both exist: n, RMSE_A, RMSE_B, d = RMSE_A - RMSE_B (negative = A better), 95% event
   bootstrap CI, mean(|e_A|-|e_B|), wins/losses/ties and a two-sided exact sign test on |e|.
  Shift = c_D - c_W (both 'cross').  Hit = sign(shift) == sign(P(Y) - c_W) (zero shift or zero error: excluded); exact two-sided binomial
   vs 0.5, with the minimum detectable true hit rate (80% power, alpha 0.05, exact) for that n.  Also slope of (P - c_W) on shift (OLS,
   the bot's `trust` = 0.5 is the claim 'slope ~ 0.5'), n >= 4.
  The 12-28 event is unresolved (no print): not scored, shown only as an unscored live reading at the latest frame.
 AMENDMENTS / HONEST HISTORY.  (1) The header above was written, and the script first run, before any verdict; but that first full run printed the
   per-event raw rows (print next to c_W, c_D) before I had finalised anything else, so the strict-crossing errors were SEEN before step (2).
   (2) POST-HOC, added after that first run and labelled 'P.' in the output (never in the verdict): the lenient crossing (cWL/cDL), the retail-
   trend carry proxy cDT, and the pairs/shift tests built on them, because the bot-strict crossing is missing at many leads (gas L=3: n = 5).
   (3) C6 composite ladders and the 12-h-earlier clock M were pre-planned robustness variants (section G).  Nothing in the primary definition
   (c_W bot-strict crossing, c_D, L = 3, gas, RMSE, the verdict rule, n >= 10 requirement) was changed after seeing any result.
Run (repo root):  python3 -I -W ignore research/notes/p4-wd-anchor-2026-12-26.py > research/notes/p4-wd-anchor-2026-12-26.out.txt
"""
import csv
import datetime as dt
import hashlib
import math
import random
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402
from strategies.p4_fuel import p4_gas_ladder_drift as bot  # noqa: E402

DATA = str(ROOT / "data")
PRINTS_CSV = ROOT / "research/notes/p4-aaa-exact-prints-2026-12-26/aaa_exact_prints.csv"
FUELS = {"gas": ("KXAAAGASW", "KXAAAGASD"), "diesel": ("KXDIESELW", "KXDIESELD")}
SER2FUEL = {s: f for f, ss in FUELS.items() for s in ss}
LEADS = [1, 2, 3, 4, 5, 6]
MAXAGE = 3 * 3600.0
STALE_MAX = 30 * 3600.0
BOOT_N, SEED = 10000, 20261226
MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
TRIED = {"n": 0, "by": defaultdict(int)}


def tried(kind):
    TRIED["n"] += 1
    TRIED["by"][kind] += 1


def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


def ev_date(eid):
    t = eid.split("-")[-1]
    return dt.date(2000 + int(t[:2]), MON[t[2:5]], int(t[5:7]))


def utc(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc)


# ------------------------------------------------------------------------------------------------ data
def load_prints():
    out = {}
    with open(PRINTS_CSV) as f:
        for r in csv.DictReader(f):
            out[dt.date.fromisoformat(r["date"])] = {"gas": float(r["gas"]), "diesel": float(r["diesel"])}
    return out


def build():
    """snaps[event] = [(ts, {strike: (yb, ya)})] ascending; meta[event] = {series, fuel, close, strikes:set, src}."""
    meta, snaps = {}, defaultdict(list)
    for r in panel.history_markets(DATA).values():
        m = r["m"]
        if m.get("series") in SER2FUEL and (m.get("strike") or {}).get("floor") is not None:
            e = meta.setdefault(m["event"], {"series": m["series"], "fuel": SER2FUEL[m["series"]], "close": m["close"],
                                             "strikes": set(), "src": set()})
            e["strikes"].add(float(m["strike"]["floor"]))
            e["close"] = max(e["close"], m["close"])
    n_hist = n_rec = 0
    for src, it in (("hist", panel.history_frames(DATA)), ("rec", panel.frames(DATA))):
        for fr in it:
            by = defaultdict(dict)
            for m in fr["markets"]:
                if m.get("series") not in SER2FUEL:
                    continue
                st = m.get("strike") or {}
                if st.get("floor") is None or st.get("type") not in ("greater", "greater_or_equal"):
                    continue
                e = meta.setdefault(m["event"], {"series": m["series"], "fuel": SER2FUEL[m["series"]], "close": m["close"],
                                                 "strikes": set(), "src": set()})
                e["strikes"].add(float(st["floor"]))
                e["close"] = max(e["close"], m["close"])
                e["src"].add(src)
                by[m["event"]][float(st["floor"])] = (m.get("yb"), m.get("ya"))
            if by:
                n_hist += src == "hist"
                n_rec += src == "rec"
            for ev, q in by.items():
                if fr["ts"] <= meta[ev]["close"] + 3600:
                    snaps[ev].append((fr["ts"], q))
    for ev in snaps:
        snaps[ev].sort(key=lambda x: x[0])
    return meta, dict(snaps), n_hist, n_rec


def ladder(snaps, ev, t, mode):
    """{strike: (yb, ya)} known at time t for event ev, or (None, age).  F: one frame <= t, age <= 3 h.  C6: latest quote per rung in
    (t-6h, t].  Returns (quotes, age of the newest frame in seconds) or (None, None)."""
    sl = snaps.get(ev)
    if not sl:
        return None, None
    lo, hi = 0, len(sl)
    while lo < hi:
        mid = (lo + hi) // 2
        if sl[mid][0] <= t:
            lo = mid + 1
        else:
            hi = mid
    j = lo - 1
    if j < 0 or t - sl[j][0] > MAXAGE:
        return None, None
    if mode == "F":
        return sl[j][1], t - sl[j][0]
    q = {}
    k = j
    while k >= 0 and t - sl[k][0] < 6 * 3600.0:
        for strike, ya_yb in sl[k][1].items():
            q.setdefault(strike, ya_yb)
        k -= 1
    return q, t - sl[j][0]


def rows_of(strikes, quotes):
    out = []
    for k in sorted(strikes):
        yb, ya = quotes.get(k, (None, None))
        m = SimpleNamespace(yb=yb, ya=ya)
        out.append((k, bot.rung_value(m), m))
    return out


def cross_of(strikes, quotes, lenient=False):
    """The bot's crossing (default), or the POST-HOC lenient version: probit-linear between the first usable rung < 0.5 and the previous
    USABLE rung (>= 0.5), even if unusable rungs lie between them."""
    rows = rows_of(strikes, quotes)
    if not lenient:
        cx = bot.crossing(rows)
        return None if cx is None else cx["x"]
    use = [(k, v) for k, v, _m in rows if v is not None]
    for i in range(1, len(use)):
        if use[i][1] < 0.5:
            if use[i - 1][1] < 0.5:
                return None
            ka, va = use[i - 1]
            kb, vb = use[i]
            za, zb = bot.probit(va), bot.probit(vb)
            return ka + (kb - ka) * za / (za - zb)
    return None


def ols_of(strikes, quotes):
    pts = [(k, bot.probit(v)) for k, v, _m in rows_of(strikes, quotes) if v is not None and 0.03 <= v <= 0.97]
    if len(pts) < 3:
        return None
    mx = sum(k for k, _ in pts) / len(pts)
    mz = sum(z for _, z in pts) / len(pts)
    sxx = sum((k - mx) ** 2 for k, _ in pts)
    if sxx <= 0:
        return None
    b = sum((k - mx) * (z - mz) for k, z in pts) / sxx
    if b >= 0:
        return None
    return mx - mz / b


def dcross(meta, snaps, fuel, t, mode, lenient=False):
    """(x, label, age_s, event) of the D anchor at time t, or None.  open = nearest-closing D event with close >= t; else stale."""
    dser = FUELS[fuel][1]
    devs = [(m["close"], e) for e, m in meta.items() if m["series"] == dser and e in snaps]
    opn = sorted((c, e) for c, e in devs if c >= t and snaps[e][0][0] <= t)
    if opn:
        c, e = opn[0]
        q, age = ladder(snaps, e, t, mode)
        if q is not None:
            x = cross_of(meta[e]["strikes"], q, lenient)
            if x is not None:
                return x, "open", age, e
    for c, e in sorted(devs, reverse=True):
        sl = snaps[e]
        for ts, q in reversed(sl):
            if ts > t:
                continue
            if t - ts > STALE_MAX:
                break
            qq, age = ladder(snaps, e, ts, mode)
            if qq is None:
                continue
            x = cross_of(meta[e]["strikes"], qq, lenient)
            if x is not None:
                return x, "stale", t - ts, e
            # continue to older frames of this event, then older events
    return None


# ------------------------------------------------------------------------------------------------ stats
def rmse(v):
    return math.sqrt(sum(x * x for x in v) / len(v))


def mean(v):
    return sum(v) / len(v)


def sd(v):
    m = mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def binom_p(k, n):
    """two-sided exact vs 0.5."""
    if n == 0:
        return None
    kk = min(k, n - k)
    p = sum(math.comb(n, i) for i in range(kk + 1)) / 2.0 ** n
    return min(1.0, 2 * p)


def binom_mde(n, alpha=0.05, power=0.8):
    rej = [k for k in range(n + 1) if binom_p(k, n) <= alpha]
    if not rej:
        return None
    p1 = 0.5
    while p1 < 1.0:
        p1 = round(p1 + 0.005, 3)
        if sum(math.comb(n, k) * p1 ** k * (1 - p1) ** (n - k) for k in rej if k > n / 2) >= power:
            return p1
    return 1.0


def boot_ci(ea, eb, seed=SEED, block=1):
    """95% percentile bootstrap CI of RMSE(ea) - RMSE(eb), events resampled with replacement (moving blocks of `block` consecutive events
    if block > 1; the lists are in date order)."""
    rng = random.Random(seed)
    n = len(ea)
    ds = []
    for _ in range(BOOT_N):
        idx = []
        while len(idx) < n:
            s0 = rng.randrange(n)
            idx.extend([(s0 + i) % n for i in range(block)])
        idx = idx[:n]
        ds.append(rmse([ea[i] for i in idx]) - rmse([eb[i] for i in idx]))
    ds.sort()
    return ds[int(0.025 * BOOT_N)], ds[int(0.975 * BOOT_N) - 1]


def pair(name, ea, eb, kind, block=1):
    """ea, eb: error lists (cents, same events in date order).  Returns dict, counts one test tried."""
    tried(kind)
    n = len(ea)
    if n < 2:
        return {"n": n, "name": name}
    wa = sum(1 for a, b in zip(ea, eb) if abs(a) < abs(b) - 1e-9)
    wb = sum(1 for a, b in zip(ea, eb) if abs(b) < abs(a) - 1e-9)
    lo, hi = boot_ci(ea, eb, block=block)
    return {"name": name, "n": n, "ra": rmse(ea), "rb": rmse(eb), "d": rmse(ea) - rmse(eb), "lo": lo, "hi": hi,
            "dabs": mean([abs(a) - abs(b) for a, b in zip(ea, eb)]), "wa": wa, "wb": wb, "ties": n - wa - wb,
            "p": binom_p(wa, wa + wb) if wa + wb else None}


def fp(x, nd=2):
    return "  n/a" if x is None else "%.*f" % (nd, x)


def pline(r):
    if r["n"] < 2:
        return "  %-34s n=%d (too few)" % (r["name"], r["n"])
    return "  %-34s n=%2d RMSE %6.2f vs %6.2f  d=%+6.2f [%+6.2f,%+6.2f]  mean(|eA|-|eB|)=%+6.2f  A better %2d / B better %2d / tie %d  sign p=%s" % (
        r["name"], r["n"], r["ra"], r["rb"], r["d"], r["lo"], r["hi"], r["dabs"], r["wa"], r["wb"], r["ties"], fp(r["p"], 3))


# ------------------------------------------------------------------------------------------------ the experiment
def experiment(meta, snaps, prints, mode, clock_shift_h, label):
    """rows[(fuel, L)] = list of dicts per resolved weekly event, in date order."""
    rows = defaultdict(list)
    cov = defaultdict(lambda: defaultdict(int))
    for ev in sorted((e for e, m in meta.items() if m["series"] in ("KXAAAGASW", "KXDIESELW")), key=lambda e: (meta[e]["close"], e)):
        m = meta[ev]
        fuel, Y = m["fuel"], ev_date(ev)
        pY = prints.get(Y, {}).get(fuel)
        for L in LEADS:
            key = (fuel, L)
            cov[key]["events"] += 1
            if pY is None:
                cov[key]["no_print"] += 1
                continue
            t = m["close"] - L * 86400.0 - clock_shift_h * 3600.0
            q, age = ladder(snaps, ev, t, mode)
            if q is None:
                cov[key]["no_W_frame"] += 1
                continue
            # the frame time actually used
            sl = snaps[ev]
            tw = t - age
            cW = cross_of(m["strikes"], q)
            cWo = ols_of(m["strikes"], q)
            cWL = cross_of(m["strikes"], q, True)
            cov[key]["W_frame"] += 1
            cov[key]["cW_cross"] += cW is not None
            cov[key]["cW_ols"] += cWo is not None
            dd = dcross(meta, snaps, fuel, tw, mode)
            dL = dcross(meta, snaps, fuel, tw, mode, True)
            d1 = dcross(meta, snaps, fuel, tw - 86400.0, mode)
            d2 = dcross(meta, snaps, fuel, tw - 2 * 86400.0, mode)
            d0 = utc(tw).date()
            last, p6 = prints.get(d0 - dt.timedelta(1), {}).get(fuel), prints.get(d0 - dt.timedelta(6), {}).get(fuel)
            hz = L + clock_shift_h / 24.0
            tr = None if last is None or p6 is None else last + hz * (last - p6) / 5.0
            trp = None if last is None or p6 is None else last + (hz + 1.0) * (last - p6) / 5.0
            cDT = None
            if dd is not None and last is not None and p6 is not None:
                cDT = 100 * (dd[0] + (Y - ev_date(dd[3])).days * (last - p6) / 5.0)
            f = {"cWL": None if cWL is None else 100 * cWL, "cDL": None if dL is None else 100 * dL[0], "cDT": cDT, "ev": ev, "Y": Y, "p": 100 * pY, "age_h": age / 3600.0, "nrung": sum(1 for k, v, _ in rows_of(m["strikes"], q) if v is not None),
                 "cW": None if cW is None else 100 * cW, "cWo": None if cWo is None else 100 * cWo,
                 "cD": None if dd is None else 100 * dd[0], "cD_lab": None if dd is None else dd[1],
                 "cD_age": None if dd is None else dd[2] / 3600.0, "cD1": None if d1 is None else 100 * d1[0],
                 "cD2": None if d2 is None else 100 * d2[0], "last": None if last is None else 100 * last,
                 "trend": None if tr is None else 100 * tr, "trendp": None if trp is None else 100 * trp,
                 "tw": tw, "d2lab": None if d2 is None else d2[1]}
            cov[key]["cD"] += dd is not None
            cov[key]["cD_open"] += dd is not None and dd[1] == "open"
            cov[key]["cD_stale"] += dd is not None and dd[1] == "stale"
            cov[key]["both"] += dd is not None and cW is not None
            rows[key].append(f)
    return rows, cov


def err(r, k):
    return None if r[k] is None else r["p"] - r[k]


def paired_errs(rs, a, b):
    xs = [(err(r, a), err(r, b)) for r in rs if err(r, a) is not None and err(r, b) is not None]
    return [x for x, _ in xs], [y for _, y in xs]


def main():
    prints = load_prints()
    meta, snaps, nh, nr = build()
    print("p4-wd-anchor: does the nearest daily (D) ladder predict the weekly (W) print better than the W ladder?  PAPER MONEY, no look-ahead")
    print("bot module md5 %s | prints csv md5 %s" % (md5(ROOT / "strategies/p4_fuel/p4_gas_ladder_drift.py"), md5(PRINTS_CSV)))
    print("FRAMES: history frames = hourly CLOSING bid/ask, size 0, no perps (%d frames with a gas/diesel W or D market); recorded frames = ~30 min "
          "with sizes (%d frames, from 2026-12-19 23:36Z).  Bulk of the sample is the history." % (nh, nr))
    wev = sorted(e for e, m in meta.items() if m["series"] in ("KXAAAGASW", "KXDIESELW"))
    res = [e for e in wev if prints.get(ev_date(e))]
    print("W events seen: %d (gas %d, diesel %d); resolved (print on file): %d; unresolved: %s" % (
        len(wev), sum(meta[e]["fuel"] == "gas" for e in wev), sum(meta[e]["fuel"] == "diesel" for e in wev), len(res),
        ", ".join(e for e in wev if e not in res)))
    chk = panel.prints(DATA)
    dif = [abs(chk[e]["v"] - prints[ev_date(e)][meta[e]["fuel"]]) for e in res if e in chk]
    print("check: W event panel print vs csv print for the W date: %d events checked, max |diff| %.6f; %d resolved W events have no panel print" % (
        len(dif), max(dif) if dif else float("nan"), sum(1 for e in res if e not in chk)))
    print("pre-declared primary: c_D vs c_W, L = 3 d, gas, RMSE (clock T, frame-only F).  Verdict rule: see script header.")

    # ---- primary variant
    rows, cov = experiment(meta, snaps, prints, "F", 0.0, "T/F")
    print("\n== COVERAGE (clock T, frame-only F): resolved weekly events at each lead; coverage only, no errors ==")
    print("fuel   L  events no_print no_W_frame(<=3h) W_frame  cW_cross cW_ols  cD(open+stale)  open stale  both(cW&cD)")
    for fuel in FUELS:
        for L in LEADS:
            c = cov[(fuel, L)]
            print("%-6s %d  %5d %8d %10d %9d %9d %6d  %8d %12d %5d %10d" % (
                fuel, L, c["events"], c["no_print"], c["no_W_frame"], c["W_frame"], c["cW_cross"], c["cW_ols"], c["cD"], c["cD_open"], c["cD_stale"], c["both"]))
    wk = sorted(meta[e]["close"] for e in wev if "hist" in meta[e]["src"] and meta[e]["fuel"] == "gas")
    print("(W_frame counts resolved events that have a W quote frame at that lead.  Gas weeks with history candle frames: %d, closing %s .. %s; "
          "all other weeks have no candles on file.  Recorded frames add the 12-21 week from 2026-12-19 23:36Z only.)" % (
              len(wk), utc(wk[0]).date() if wk else "-", utc(wk[-1]).date() if wk else "-"))
    for fuel in FUELS:
        fl = sorted((meta[e]["close"] - snaps[e][0][0]) / 3600.0 for e in wev if meta[e]["fuel"] == fuel and e in snaps)
        print("first W quote before close (h), %s: n %d, min %.1f, median %.1f, max %.1f; events first quoted >= 144h: %d, >= 120h: %d, >= 72h: %d, >= 24h: %d" % (
            fuel, len(fl), fl[0], fl[len(fl) // 2], fl[-1], *[sum(1 for x in fl if x >= h) for h in (144, 120, 72, 24)]))
    print("W events with any quote frame: " + ", ".join("%s=%d" % (f, sum(1 for e in wev if meta[e]["fuel"] == f and e in snaps)) for f in FUELS))

    # ---- raw per-event rows
    print("\n== RAW per event (cents; e = print - forecast).  lab = D anchor label (open/stale, age h) ==")
    print("fuel   L  event                 age_h nrung  print   cW     cWols  cD     lab(age)     cD1    cD2    last   trend  trend+")
    for fuel in FUELS:
        for L in LEADS:
            for r in rows[(fuel, L)]:
                print("%-6s %d  %-20s %5.1f %4d %7.1f %s %s %s %-11s %s %s %s %s %s" % (
                    fuel, L, r["ev"][2:], r["age_h"], r["nrung"], r["p"], *[("%6s" % fp(r[k], 1)) for k in ("cW", "cWo", "cD")],
                    "%s(%.0f)" % (r["cD_lab"], r["cD_age"]) if r["cD_lab"] else "none", *[("%6s" % fp(r[k], 1)) for k in ("cD1", "cD2", "last", "trend", "trendp")]))

    # ---- A: common-set scores
    print("\n== A. SCORES on the common set (events where c_W cross, c_D, last and trend all exist), error cents.  RMSE | MAE ==")
    print("fuel   L   n   cW(cross)        cD               last             trend            trend+(L+1)")
    for fuel in FUELS:
        for L in LEADS:
            rs = [r for r in rows[(fuel, L)] if all(r[k] is not None for k in ("cW", "cD", "last", "trend"))]
            if not rs:
                print("%-6s %d %3d  (none)" % (fuel, L, 0))
                continue
            cells = []
            for k in ("cW", "cD", "last", "trend", "trendp"):
                e = [err(r, k) for r in rs]
                cells.append("%6.2f | %5.2f" % (rmse(e), mean([abs(x) for x in e])))
            print("%-6s %d %3d  %s" % (fuel, L, len(rs), "  ".join(cells)))

    # ---- B: pairs
    PAIRS = [("cD", "cW"), ("cD1", "cW"), ("cD2", "cW"), ("cD", "cWo"), ("cD", "last"), ("cD", "trend"), ("cW", "last"), ("cW", "trend"),
             ("cD", "trendp"), ("cW", "trendp"), ("cD", "cD2"), ("cD", "cD1"),
             ("cDT", "cW"), ("cDT", "trend"), ("cDT", "cD")]
    print("\n== B. PAIRED comparisons by event (A vs B; d = RMSE_A - RMSE_B in cents, negative = A better; 95% bootstrap CI by event; sign test on |e|) ==")
    prim = None
    for fuel in FUELS:
        for L in LEADS:
            print("[%s, L=%d d]%s" % (fuel, L, "   <-- PRIMARY pair is cD vs cW at gas L=3" if (fuel, L) == ("gas", 3) else ""))
            for a, b in PAIRS:
                ea, eb = paired_errs(rows[(fuel, L)], a, b)
                kind = "primary" if (fuel, L, a, b) == ("gas", 3, "cD", "cW") else "pair"
                r = pair("%s vs %s" % (a, b), ea, eb, kind)
                if kind == "primary":
                    prim = r
                print(pline(r))
    # ---- C: shift
    def shift_table(rws, kd, kw, title, kind_prefix):
        print(title)
        print("fuel   L  n_used  hits  hit%   p       MDE_hit  mean|shift| c   slope(P-cW on shift) [se]  n_slope")
        for fuel in FUELS:
            for L in LEADS:
                xs = [(r[kd] - r[kw], r["p"] - r[kw]) for r in rws[(fuel, L)] if r[kd] is not None and r[kw] is not None]
                nz = [(s_, e_) for s_, e_ in xs if s_ != 0 and e_ != 0]
                hits = sum(1 for s_, e_ in nz if (s_ > 0) == (e_ > 0))
                tried(kind_prefix + "shift")
                p = binom_p(hits, len(nz))
                mde = binom_mde(len(nz)) if nz else None
                sl = ""
                if len(xs) >= 4 and sd([s_ for s_, _ in xs]) > 0:
                    tried(kind_prefix + "slope")
                    mx, my = mean([s_ for s_, _ in xs]), mean([e_ for _, e_ in xs])
                    sxx = sum((s_ - mx) ** 2 for s_, _ in xs)
                    b = sum((s_ - mx) * (e_ - my) for s_, e_ in xs) / sxx
                    a0 = my - b * mx
                    se = math.sqrt(sum((e_ - a0 - b * s_) ** 2 for s_, e_ in xs) / (len(xs) - 2) / sxx)
                    sl = "%6.2f [%5.2f]  %d" % (b, se, len(xs))
                print("%-6s %d  %5d %5d %5.0f  %-7s %-8s %8.2f      %s" % (
                    fuel, L, len(nz), hits, 100.0 * hits / len(nz) if nz else float("nan"), fp(p, 3), fp(mde, 3) if mde else "n/a(n<6)",
                    mean([abs(s_) for s_, _ in xs]) if xs else float("nan"), sl))

    shift_table(rows, "cD", "cW", "\n== C. P4-06-style SHIFT = c_D - c_W: does sign(shift) predict sign(print - c_W)?  (exact two-sided binomial; MDE = smallest "
                "true hit rate with 80% power at that n) ==", "")

    # ---- D: decay
    print("\n== D. ANCHOR DECAY (placebo): RMSE vs the W print, cents, on events where cD, cD1 (1 d earlier), cD2 (2 d earlier) and cW all exist ==")
    print("fuel   L   n    cD     cD1    cD2    cW   | cD2 label stale share")
    for fuel in FUELS:
        for L in LEADS:
            rs = [r for r in rows[(fuel, L)] if all(r[k] is not None for k in ("cD", "cD1", "cD2", "cW"))]
            if not rs:
                print("%-6s %d %3d  (none)" % (fuel, L, 0))
                continue
            print("%-6s %d %3d %6.2f %6.2f %6.2f %6.2f | %d/%d" % (fuel, L, len(rs), *[rmse([err(r, k) for r in rs]) for k in ("cD", "cD1", "cD2", "cW")],
                                                                  sum(1 for r in rs if r["d2lab"] == "stale"), len(rs)))
    # ---- E: open-only for primary
    print("\n== E. SECONDARY: c_D open-only (stale anchors dropped), cD vs cW ==")
    for fuel in FUELS:
        for L in LEADS:
            rs = [r for r in rows[(fuel, L)] if r["cD_lab"] == "open"]
            ea, eb = paired_errs(rs, "cD", "cW")
            print("[%s L=%d] %s" % (fuel, L, pline(pair("cD(open) vs cW", ea, eb, "open_only"))))

    # ---- P: POST-HOC lenient crossing and the retail-trend carry proxy
    print("\n== P. POST-HOC (added AFTER the first full run showed that the bot-strict crossing is missing at many leads, e.g. gas L=3 n=5; NOT part "
          "of the verdict) ==")
    print("lenient crossing = probit-linear between the first usable rung < 0.5 and the previous USABLE rung, even if unusable rungs lie between; used for BOTH c_W and c_D")
    print("cDT = c_D carried to the print date with the RETAIL-print trend (c_D + days(anchor date -> W date) x mean daily change of the 5 prints before the frame): a "
          "proxy for the bot's drift leg, which itself cannot be tested (the RBOB candles on file start 2026-12-10 and the bot lags RBOB by 6 d)")
    print("coverage lenient (events with c_W / c_D lenient):  " + "; ".join(
        "%s L%d %d/%d" % (f, L, sum(1 for r in rows[(f, L)] if r["cWL"] is not None), sum(1 for r in rows[(f, L)] if r["cDL"] is not None))
        for f in FUELS for L in LEADS))
    for fuel in FUELS:
        for L in LEADS:
            print("[%s, L=%d d]" % (fuel, L))
            for a_, b_ in (("cDL", "cWL"), ("cDL", "trend"), ("cWL", "trend"), ("cWL", "last"), ("cDL", "last")):
                ea, eb = paired_errs(rows[(fuel, L)], a_, b_)
                print(pline(pair("%s vs %s" % (a_, b_), ea, eb, "posthoc_pair")))
    shift_table(rows, "cDL", "cWL", "-- POST-HOC lenient shift (c_DL - c_WL) vs sign(print - c_WL)", "posthoc_")
    print("-- POST-HOC lenient c_W/c_D scores on the common set (RMSE | MAE, cents): events where cWL, cDL, last, trend, cDT exist")
    print("fuel   L   n   cWL              cDL              cDT              last             trend")
    for fuel in FUELS:
        for L in LEADS:
            rs = [r for r in rows[(fuel, L)] if all(r[k] is not None for k in ("cWL", "cDL", "cDT", "last", "trend"))]
            if not rs:
                print("%-6s %d %3d  (none)" % (fuel, L, 0))
                continue
            print("%-6s %d %3d  %s" % (fuel, L, len(rs), "  ".join("%6.2f | %5.2f" % (rmse([err(r, k) for r in rs]), mean([abs(err(r, k)) for r in rs]))
                                                           for k in ("cWL", "cDL", "cDT", "last", "trend"))))

    # ---- F: primary result + block bootstrap
    print("\n== F. PRIMARY RESULT (pre-declared): c_D vs c_W, L = 3 d, gas, RMSE ==")
    ea, eb = paired_errs(rows[("gas", 3)], "cD", "cW")
    print(pline(prim))
    blk = pair("cD vs cW block-bootstrap(3)", ea, eb, "primary_block", block=3)
    print("robustness (moving block of 3 consecutive weeks, adjacent weeks = one regime): CI [%+.2f, %+.2f]" % (blk["lo"], blk["hi"]) if blk["n"] >= 2 else "block bootstrap: n too small")
    if prim["n"] < 10:
        verdict = "UNDERPOWERED"
        why = "n = %d < 10 paired events" % prim["n"]
    elif prim["hi"] < 0 and prim["p"] is not None and prim["p"] < 0.05:
        verdict = "SUPPORTED"
        why = "CI upper %+.2f < 0 and sign p %.3f < 0.05" % (prim["hi"], prim["p"])
    elif prim["lo"] > -0.10 * prim["rb"]:
        verdict = "NOT SUPPORTED"
        why = "CI lower %+.2f > -10%% of RMSE(c_W) = %+.2f: a >= 10%% gain is excluded" % (prim["lo"], -0.10 * prim["rb"])
    else:
        verdict = "UNDERPOWERED"
        why = "CI [%+.2f, %+.2f] contains both no gain and a >= 10%% gain (-%.2f)" % (prim["lo"], prim["hi"], 0.10 * prim["rb"])
    print("VERDICT (rule fixed in the header): %s -- %s" % (verdict, why))
    se_d = (prim["hi"] - prim["lo"]) / 3.92 if prim["n"] >= 2 else float("nan")
    print("minimum detectable RMSE difference at this n (2.8 x bootstrap se): %.2f cents (RMSE of c_W is %.2f)" % (2.8 * se_d, prim["rb"] if prim["n"] >= 2 else float("nan")))

    # ---- G: robustness variants
    print("\n== G. ROBUSTNESS (secondary): same pair cD vs cW and the shift test under (i) composite C6 ladders, (ii) clock M (t*-12h, horizon L+0.5 d) ==")
    for vname, mode, sh in (("C6 composite, clock T", "C", 0.0), ("F frame-only, clock M (-12h)", "F", 12.0), ("C6 composite, clock M (-12h)", "C", 12.0)):
        rr, cc = experiment(meta, snaps, prints, mode, sh, vname)
        print("-- %s" % vname)
        for fuel in FUELS:
            for L in LEADS:
                c = cc[(fuel, L)]
                ea, eb = paired_errs(rr[(fuel, L)], "cD", "cW")
                nz = [(r["cD"] - r["cW"], r["p"] - r["cW"]) for r in rr[(fuel, L)] if r["cD"] is not None and r["cW"] is not None]
                nz = [(s, e) for s, e in nz if s != 0 and e != 0]
                h = sum(1 for s, e in nz if (s > 0) == (e > 0))
                tried("shift")
                print("[%s L=%d] W_frame %2d cW %2d | %s | shift hits %d/%d p=%s" % (
                    fuel, L, c["W_frame"], c["cW_cross"], pline(pair("cD vs cW", ea, eb, "robust_pair")).strip(), h, len(nz), fp(binom_p(h, len(nz)), 3)))

    # ---- H: live unscored reading
    print("\n== H. LIVE (unscored) reading of the unresolved event(s) at the newest frame; no print exists, nothing is scored ==")
    tmax = max(s[-1][0] for s in snaps.values())
    for ev in wev:
        if ev in res:
            continue
        m = meta[ev]
        q, age = ladder(snaps, ev, tmax, "F")
        if q is None:
            print("%s: no W frame within 3 h of the newest frame" % ev)
            continue
        cW = cross_of(m["strikes"], q)
        dd = dcross(meta, snaps, m["fuel"], tmax - age, "F")
        last = prints.get(utc(tmax).date() - dt.timedelta(1), {}).get(m["fuel"])
        lastd = max(prints)
        print("%s newest frame age %.1f h, lead %.2f d: c_W %s, c_D %s (%s), shift %s, last print on file %s (%s)" % (
            ev, age / 3600.0, (m["close"] - (tmax - age)) / 86400.0, fp(None if cW is None else 100 * cW, 1),
            fp(None if dd is None else 100 * dd[0], 1), "-" if dd is None else "%s %s" % (dd[1], dd[3][2:]),
            fp(None if (cW is None or dd is None) else 100 * (dd[0] - cW), 2), fp(100 * prints[lastd][m["fuel"]], 1), lastd))

    print("\n== N TRIED ==")
    print("tests/comparisons computed and printed (each pair x lead x fuel x variant, each shift test, each slope): %d  %s" % (
        TRIED["n"], dict(sorted(TRIED["by"].items()))))
    print("1 of them is the pre-declared primary; all others are secondary.  At alpha 0.05 about %.0f of the sign tests alone would be 'significant' by luck." % (0.05 * (TRIED["by"]["pair"] + TRIED["by"]["robust_pair"] + TRIED["by"]["open_only"] + TRIED["by"]["posthoc_pair"])))


if __name__ == "__main__":
    main()
