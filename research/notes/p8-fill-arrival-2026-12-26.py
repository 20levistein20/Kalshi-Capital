"""Do P8-05's fills arrive WITH NEWS (a real step in the ladder) or WITH THE FRAME CLOCK / the print tape?  (desk P8, quant, 2026-12-26)

Read-only on data/ and engine/.  stdlib only; run from anywhere:   python3 -I research/notes/p8-fill-arrival-2026-12-26.py
Output (full) is research/notes/p8-fill-arrival-2026-12-26.out.txt.

Inputs (all recorded, nothing from Kalshi):
  frames  engine.panel.frames(data, ...)            30-minute ledger frames 2026-12-19 23:36Z ... now (same dicts the bots saw)
  tape    data/episodes/*/steps.jsonl.gz "trades"   the recorder's trade prints (this is where ctx.trades' prints are filed:
                                                    engine/fetch.py builds snap["trades"] per market, engine/recorder.py:60 appends them to
                                                    rec_tape and :90 writes them, per slow step, for the recorder's chosen markets only)
  perps   engine.perptape.load_archive(data, extra=research/perp_tape)   the 2-minute perp tape 12-19 23:36Z ... now
  fills   data/fills/*.jsonl, bot == P8-05
  ticks   data/ticks.jsonl                          tick start times and the slow/fast flag

Definitions (all stated, none tuned):
  rung        a market of KXGOLDD KXWTI KXBRENTD KXSILVERD KXCOPPERD KXNATGASD (P8-05's six ladders), status active, yb/ya/nb present.
  eligible    >= 12 h to close, yes mid in [0.05, 0.95], spread >= 4 ticks (round((ya-yb)/tick)) at the EARLIER frame of the pair.
              (the strategy's own filters; min_spread_ticks 4, min_hours 12, p_lo/p_hi 0.05/0.95)
  NEAREST-2   per event the 2 eligible rungs whose mid is nearest 0.50 (the strategy's selection: `rungs` = 2). This is the quoted set.
  pair        two consecutive frames <= 50 min apart.  A STEP = the rung's yes mid ((yb+ya)/2) changed by >= 1 tick between them.
  perp state  at the earlier frame: 'shut' (frame perp open == 0), else the strategy's own perp_state() rule on the 2-minute tape
              (|10-min log move| under the 0.667 quantile of the non-zero 24 h moves, 5 consecutive flat rows required) = 'flat' or
              'moving'; 'unknown' = under 120 tape rows.  'reopen' = shut at the earlier frame and open at the later one.
  window      calendar, by UTC time: WEEKEND = start .. Sun 12-20 23:00Z, HOLIDAY = Thu 12-24 18:30Z .. Sun 12-27 23:00Z (CME shut;
              gold and silver perps stay open but their underlyings' cash markets are shut);  BREAK = 22:00-23:00Z of every other day;
              ORDINARY = everything else.  A weekday = Mon-Thu ORDINARY (12-21 .. 12-24 before 18:30Z).
  crossed     step moved the book through a quote one tick inside the earlier bid: yes ask(t+1) <= yb(t)+tick (a YES bid crossed) or
              yes bid(t+1) >= ya(t)-tick (a NO bid crossed).  The paper broker does NOT fill on that: it fills only on prints.
  fill rule   engine/broker.py:426-437 (_hits) and 439-500 (process_resting): a resting BUY fills only on a print by the taker on the
              other side at a token price <= its limit (through or at), 0.5 x print size, floor, q_ahead 0 for a quote that improves the bid.
              The quote is at (best bid + 1 tick) of the book it was posted against, so ANY print at the standing bid fills it.
"""
import bisect
import calendar
import glob
import gzip
import json
import math
import os
import sys
import time
from collections import defaultdict, Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
from engine import panel, perptape          # noqa: E402  (read-only readers)

DATA = Path("data")
BOT = "P8-05"
SERIES = {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE",
          "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE"}   # strategy PARAMS["series"]
MIN_TICKS, MIN_H, P_LO, P_HI, NRUNG = 4, 12.0, 0.05, 0.95, 2
FLAT_Q, FLAT_ROWS, MIN_TAPE, FLAT_HOLD = 0.667, 5, 120, 5
LOTS, LADDER_CAP, MAX_ORDERS = 10, 50.0, 24
PAIR_MAX_S = 3000.0
EPS = 1e-9
SEAT_TS = 1798236174.45          # P8-05 born 2026-12-25 22:02:54Z (accounts/P8-05.json "born")
FR0 = calendar.timegm((2026, 12, 19, 0, 0, 0))
END = calendar.timegm((2026, 12, 27, 0, 0, 0))
WK1_END = calendar.timegm((2026, 12, 20, 23, 0, 0))
HOL_START = calendar.timegm((2026, 12, 24, 18, 30, 0))
HOL_END = calendar.timegm((2026, 12, 27, 23, 0, 0))


def T(ts):
    return time.strftime("%m-%d %H:%M:%S", time.gmtime(ts))


def Tm(ts):
    return time.strftime("%m-%d %H:%M", time.gmtime(ts))


def window(ts):
    if ts < WK1_END:
        return "WEEKEND"
    if HOL_START <= ts < HOL_END:
        return "HOLIDAY"
    hh = (ts % 86400) / 3600.0
    if 22.0 <= hh < 23.0:
        return "BREAK"
    return "ORDINARY"


def is_weekday(ts):
    """Mon-Thu ORDINARY hours."""
    return window(ts) == "ORDINARY" and time.gmtime(ts).tm_wday in (0, 1, 2, 3)


def hdr(s):
    print("\n" + "=" * 118 + "\n" + s + "\n" + "=" * 118)


def pois_cdf(k, mu):
    """P(X <= k), X ~ Poisson(mu)."""
    if mu <= 0:
        return 1.0
    s, term = 0.0, math.exp(-mu)
    for i in range(0, int(k) + 1):
        if i > 0:
            term *= mu / i
        s += term
    return min(1.0, s)


def pois_tail(k, mu):
    """P(X >= k)."""
    return 1.0 if k <= 0 else max(0.0, 1.0 - pois_cdf(k - 1, mu))


def ub95(k):
    """exact one-sided 95% upper limit for a Poisson mean given k events (rule of three at k = 0)."""
    lo, hi = 0.0, 200.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if pois_cdf(k, mid) > 0.05:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def merge(iv):
    """union of [a, b) intervals -> sorted disjoint list."""
    out = []
    for a, b in sorted(iv):
        if out and a <= out[-1][1] + 1e-6:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return [(a, b) for a, b in out]


def rate(n, h):
    return (n / h) if h > 0 else float("nan")


def ser_of(body):
    return body[2:].split("-")[0]


# ------------------------------------------------------------------------------------------------ loaders
def load_frames():
    out = []
    for f in panel.frames(DATA, start=FR0, end=END):
        if not f.get("ok", True):
            continue
        rungs = {}
        for m in f["markets"]:
            if m.get("series") in SERIES and m.get("status") in (None, "active"):
                rungs[m["id"]] = m
        out.append({"ts": f["ts"], "r": rungs, "p": f.get("perps") or {}})
    return out


def load_tape():
    """{market id with 'K:': sorted [(ts, yp, n, side)]}, de-duplicated on (ticker, ts, yp, n, side) (the recorder filed 1.6% twice);
    and {step ts: set of market ids in that step's books}."""
    seen, by, steps = set(), defaultdict(list), {}
    ndup = 0
    for f in sorted(glob.glob(str(DATA / "episodes" / "*" / "steps.jsonl.gz"))):
        for line in gzip.open(f, "rt"):
            r = json.loads(line)
            steps[round(r["ts"], 3)] = set("K:" + t for t in (r.get("books") or {}))
            for p in r.get("trades") or []:
                k = (p["t"], p["ts"], p["yp"], p["n"], p["side"])
                if k in seen:
                    ndup += 1
                    continue
                seen.add(k)
                by["K:" + p["t"]].append((p["ts"], p["yp"], p["n"], p["side"]))
    for v in by.values():
        v.sort()
    return by, ndup, steps


def load_fills():
    out = []
    for f in sorted(glob.glob(str(DATA / "fills" / "*.jsonl"))):
        for line in open(f):
            if line.strip():
                r = json.loads(line)
                if r.get("bot") == BOT:
                    out.append(r)
    return sorted(out, key=lambda r: r["ts"])


def load_ticks():
    t = []
    for line in open(DATA / "ticks.jsonl"):
        if line.strip():
            r = json.loads(line)
            t.append((r["ts"], bool(r.get("slow"))))
    return t


# ------------------------------------------------------------------------------------------------ perp state (the strategy's rule, on the recorded 2-minute tape)
class PerpTape:
    def __init__(self, rows):
        self.ts, self.mid = [], []
        for r in rows:
            ts, b, a, last = r[0], r[1], r[2], r[3]
            v = (b + a) / 2.0 if (b and a) else last
            if v is not None and v > 0:
                self.ts.append(ts)
                self.mid.append(v)
        n = FLAT_ROWS
        self.mv = [None] * len(self.mid)
        for i in range(n, len(self.mid)):
            self.mv[i] = abs(math.log(self.mid[i] / self.mid[i - n]))

    def state_at_row(self, j):
        """strategy.perp_state() for an OPEN perp evaluated at tape row j: 'flat' | 'moving' | 'unknown'."""
        n = FLAT_ROWS
        lo = bisect.bisect_right(self.ts, self.ts[j] - 86400.0)
        if j - lo + 1 < MIN_TAPE:
            return "unknown"
        mv = sorted(x for x in (self.mv[i] for i in range(lo + n, j + 1)) if x is not None and x > EPS) or [EPS]
        thr = mv[min(len(mv) - 1, int(FLAT_Q * len(mv)))]
        last = abs(math.log(self.mid[j] / self.mid[j - n]))
        return "flat" if last < max(thr, EPS) else "moving"

    def state(self, ts):
        """state with the 5-consecutive-flat-rows hold the strategy applies before quoting an open perp."""
        j = bisect.bisect_right(self.ts, round(ts)) - 1
        if j < FLAT_ROWS + FLAT_HOLD:
            return "unknown"
        s0 = self.state_at_row(j)
        if s0 != "flat":
            return s0
        for k in range(1, FLAT_HOLD):
            if self.state_at_row(j - k) != "flat":
                return "moving"          # flat now but not for 5 rows: the strategy does not quote it yet
        return "flat"


def tick_of(m):
    return float(m.get("tick") or 0.01)


def spread_ticks(m):
    return round((m["ya"] - m["yb"]) / tick_of(m))


def eligible(m, now, min_ticks=MIN_TICKS):
    if m.get("yb") is None or m.get("ya") is None or m.get("nb") is None or not m.get("close"):
        return False
    if (m["close"] - now) <= MIN_H * 3600.0:
        return False
    mid = (m["yb"] + m["ya"]) / 2.0
    return spread_ticks(m) >= min_ticks and P_LO <= mid <= P_HI


def nearest2(rungs, now, min_ticks=MIN_TICKS):
    """The strategy's selection: per (series, event) the NRUNG eligible rungs nearest 50c."""
    ev = defaultdict(list)
    for m in rungs.values():
        if eligible(m, now, min_ticks):
            ev[(m["series"], m["event"])].append(m)
    out = []
    for lst in ev.values():
        lst.sort(key=lambda m: abs((m["yb"] + m["ya"]) / 2.0 - 0.5))
        out += lst[:NRUNG]
    return out


def hits(side_tok, L, pr):
    """engine/broker.py _hits() for a resting BUY of token side_tok ('Y'/'N') at limit L against print pr=(ts, yp, n, side)."""
    _, yp, _, ts_side = pr
    px = yp if side_tok == "Y" else round(1.0 - yp, 6)
    if ts_side != ("no" if side_tok == "Y" else "yes") or px > L + 1e-9:
        return False, False
    return True, abs(px - L) < 1e-6


def prints_between(tape, mid, a, b):
    """prints on market `mid` with a < ts <= b."""
    v = tape.get(mid) or []
    lo = bisect.bisect_right(v, (a, 1e9, 1e9, "~"))
    hi = bisect.bisect_right(v, (b, 1e9, 1e9, "~"))
    return v[lo:hi]


# ------------------------------------------------------------------------------------------------ main
def main():
    fr = load_frames()
    tape, ndup, steps = load_tape()
    fills = load_fills()
    ticks = load_ticks()
    tick_ts = [t for t, _ in ticks]
    allrows = perptape.load_archive(DATA, extra=[str(ROOT / "research" / "perp_tape")])
    ptapes = {perp: PerpTape(allrows.get(perp) or []) for perp in SERIES.values()}

    def tick_index(p_ts):
        """the engine tick that fetches a print: the last tick that started <= print ts + 8 s (prints are fetched 20-90 s into a tick)."""
        return bisect.bisect_right(tick_ts, p_ts + 8.0) - 1

    hdr("0. INPUTS AND SAMPLE SIZES")
    print("script: research/notes/p8-fill-arrival-2026-12-26.py (python3 -I); data ledger last tick %s (tick n=%d)" % (T(ticks[-1][0]), len(ticks)))
    print("frames: %d, %s .. %s UTC; gaps between consecutive frames (min): %s" % (
        len(fr), T(fr[0]["ts"]), T(fr[-1]["ts"]),
        dict(Counter(round((b["ts"] - a["ts"]) / 60) for a, b in zip(fr, fr[1:])))))
    nr = Counter()
    for f in fr:
        for m in f["r"].values():
            nr[m["series"]] += 1
    print("rung-frames recorded (all rungs of the six series): %s" % dict(nr))
    ntp = sum(len(v) for v in tape.values())
    sizes = sorted(set(len(s) for s in steps.values()))
    print("print tape: %d prints on %d markets after dropping %d exact duplicates; recorder step books hold %d..%d markets per step (chosen markets only)"
          % (ntp, len(tape), ndup, sizes[0], sizes[-1]))
    print("P8-05 fills in the ledger: %d rows, %d lots, first %s, last %s UTC (seated %s)" % (
        len(fills), sum(f["qty"] for f in fills), T(fills[0]["ts"]), T(fills[-1]["ts"]), T(SEAT_TS)))
    print("NOTE: the request said 6 fills 00:46-03:03Z and none in the next ~3 h; the ledger now holds %d fills: the 7th-10th are Brent T88 fills at %s .. %s UTC"
          % (len(fills), T(fills[6]["ts"]), T(fills[9]["ts"])))

    # ---- perp state per frame per series
    st = []
    for f in fr:
        d = {}
        for ser, perp in SERIES.items():
            q = f["p"].get("P:" + perp)
            if q is None:
                d[ser] = "unknown"
            elif not q.get("open"):
                d[ser] = "shut"
            else:
                d[ser] = ptapes[perp].state(f["ts"])
        st.append(d)
    opn = [{ser: bool((f["p"].get("P:" + SERIES[ser]) or {}).get("open")) for ser in SERIES} for f in fr]
    print("perp state by series over all frames: %s" % {ser: dict(Counter(d[ser] for d in st)) for ser in SERIES})

    # ============================================================================ (a)
    hdr("A. LADDER MID STEPS PER HOUR on wide rungs (>= 4 ticks), by series x perp state x window")
    print("pairs = consecutive frames <= 50 min apart; a rung-pair counts if the rung is eligible at the earlier frame and still quoted at the later one.")
    agg = {"ALL": defaultdict(lambda: defaultdict(float)), "NEAR2": defaultdict(lambda: defaultdict(float))}
    evagg = {"ALL": defaultdict(lambda: defaultdict(float)), "NEAR2": defaultdict(lambda: defaultdict(float))}
    vanished = Counter()
    skipped_gap = 0
    pairinfo = []
    for i in range(len(fr) - 1):
        a, b = fr[i], fr[i + 1]
        dt = b["ts"] - a["ts"]
        if dt > PAIR_MAX_S:
            skipped_gap += 1
            continue
        w = window(a["ts"])
        sel = {m["id"] for m in nearest2(a["r"], a["ts"])}
        evseen = {"ALL": {}, "NEAR2": {}}
        for m in a["r"].values():
            if not eligible(m, a["ts"]):
                continue
            ser = m["series"]
            s0 = st[i][ser]
            if s0 == "shut" and opn[i + 1][ser]:
                s0 = "reopen"
            mb = b["r"].get(m["id"])
            if mb is None or mb.get("yb") is None or mb.get("ya") is None:
                vanished[(ser, s0)] += 1
                continue
            tk = tick_of(m)
            mid0, mid1 = (m["yb"] + m["ya"]) / 2.0, (mb["yb"] + mb["ya"]) / 2.0
            step = abs(mid1 - mid0) >= tk - EPS
            step2 = abs(mid1 - mid0) >= 2 * tk - EPS
            crossY = mb["ya"] <= m["yb"] + tk + EPS
            crossN = mb["yb"] >= m["ya"] - tk - EPS
            for setn in ("ALL", "NEAR2"):
                if setn == "NEAR2" and m["id"] not in sel:
                    continue
                key = (ser, s0, w)
                g = agg[setn][key]
                g["pairs"] += 1
                g["hours"] += dt / 3600.0
                g["steps"] += 1 if step else 0
                g["steps2"] += 1 if step2 else 0
                g["cross"] += 1 if (step and (crossY or crossN)) else 0
                e = evseen[setn].setdefault((m["event"], key), [0, False])
                e[0] += 1
                e[1] = e[1] or step
        for setn in ("ALL", "NEAR2"):
            for (ev, key), (nr_, anystep) in evseen[setn].items():
                g = evagg[setn][key]
                g["evpairs"] += 1
                g["evhours"] += dt / 3600.0
                g["evsteps"] += 1 if anystep else 0
        pairinfo.append((i, dt))
    print("frame pairs: %d used, %d skipped (gap > 50 min); rung-pairs where the rung had no quote at the next frame: %d" % (
        len(pairinfo), skipped_gap, sum(vanished.values())))

    def prow(label, g, e):
        pr = g.get("pairs", 0)
        st_ = g.get("steps", 0)
        return "%-34s %6d %8.1f %6d %9.3f %8.3f %9.3f | %6d %6d %9.3f | %5d" % (
            label, pr, g.get("hours", 0), st_, rate(st_, g.get("hours", 0)), rate(st_, pr), rate(g.get("steps2", 0), g.get("hours", 0)),
            e.get("evpairs", 0), e.get("evsteps", 0), rate(e.get("evsteps", 0), e.get("evhours", 0)), g.get("cross", 0))

    colh = "%-34s %6s %8s %6s %9s %8s %9s | %6s %6s %9s | %5s" % (
        "series state window", "rungpr", "rung-h", "steps", "steps/h", "P(step)", "step2/h", "evpr", "evstep", "evstep/h", "cross")
    states = ["shut", "flat", "moving", "unknown", "reopen"]
    wins = ["ORDINARY", "BREAK", "WEEKEND", "HOLIDAY"]

    def pool(setn, pred):
        g, e = defaultdict(float), defaultdict(float)
        for key, v in agg[setn].items():
            if pred(*key):
                for k, x in v.items():
                    g[k] += x
                for k, x in evagg[setn][key].items():
                    e[k] += x
        return g, e

    for setn, name in (("ALL", "ALL eligible wide rungs"), ("NEAR2", "NEAREST-2 per event (the set P8-05 quotes)")):
        print("\n-- %s --" % name)
        print(colh)
        for ser in SERIES:
            for s0 in states:
                for w in wins:
                    key = (ser, s0, w)
                    if key in agg[setn]:
                        print(prow("%-9s %-7s %-9s" % (ser, s0, w), agg[setn][key], evagg[setn][key]))
        print("-- pooled over series, by state x window (%s) --" % setn)
        print(colh)
        for s0 in states:
            for w in wins:
                g, e = pool(setn, lambda ser_, s_, w_: s_ == s0 and w_ == w)
                if g["pairs"]:
                    print(prow("ALL %-7s %-9s" % (s0, w), g, e))
        print("-- pooled over series and window, by state (%s) --" % setn)
        for s0 in states:
            g, e = pool(setn, lambda ser_, s_, w_: s_ == s0)
            if g["pairs"]:
                print(prow("ALL %-7s all-windows" % s0, g, e))
        print("-- shut-or-flat rungs only: energy/copper/natgas vs gold/silver, by window (%s) --" % setn)
        for grp, sers in (("WTI/BRENT/NG/COPPER", ["KXWTI", "KXBRENTD", "KXNATGASD", "KXCOPPERD"]), ("GOLD/SILVER", ["KXGOLDD", "KXSILVERD"])):
            for w in wins:
                g, e = pool(setn, lambda ser_, s_, w_: ser_ in sers and s_ in ("shut", "flat") and w_ == w)
                if g["pairs"]:
                    print(prow("%-20s %-9s" % (grp, w), g, e))
    print("\nReading: 'steps/h' is steps per rung-hour (nested rungs of one event step together, so the independent unit is the event-pair: 'evstep/h' = event-pairs"
          "\nwith >= 1 stepped rung per event-hour).  'step2/h' = steps of >= 2 ticks per rung-hour.  'cross' = steps that carried the new book through a quote one tick inside the old bid (not a fill by itself).")

    # ============================================================================ (b)
    hdr("B. EACH P8-05 FILL: did the rung's mid / the print tape move?")
    print("broker rule (engine/broker.py:426-462, printed from the source file, nothing retyped):")
    src = open(ROOT / "engine" / "broker.py").read().split("\n")
    for n_ in range(426, 463):
        print("  broker.py:%d: %s" % (n_, src[n_ - 1]))
    fts = [f["ts"] for f in fr]
    rows_b = []
    tick_slow = {int(t): s for t, s in ticks}
    print()
    for k, fl in enumerate(fills, 1):
        inst = fl["inst"]
        body, side_tok = inst.rsplit(":", 1)
        L = fl["px"]
        i0 = bisect.bisect_right(fts, fl["ts"]) - 1
        i1 = bisect.bisect_right(fts, fl["ts"] + 150.0)
        F0 = fr[i0]
        F1 = fr[i1] if i1 < len(fr) else None
        Fm = fr[i0 - 1] if i0 >= 1 else None

        def yes_mid(F):
            m = F["r"].get(body) if F else None
            return None if m is None or m.get("yb") is None or m.get("ya") is None else (m["yb"] + m["ya"]) / 2.0

        def tokq(F):
            m = F["r"].get(body) if F else None
            if not m or m.get("yb") is None:
                return (None, None)
            return (m["yb"], m["ya"]) if side_tok == "Y" else (m["nb"], m["na"])
        m0 = F0["r"].get(body)
        tk = tick_of(m0) if m0 else 0.01
        mm, m0v, m1v = yes_mid(Fm), yes_mid(F0), yes_mid(F1)
        dpre = None if (mm is None or m0v is None) else (m0v - mm) / tk
        dpost = None if (m0v is None or m1v is None) else (m1v - m0v) / tk
        b0, a0 = tokq(F0)
        b1, a1 = tokq(F1)
        slow = tick_slow.get(int(fl["ts"]))
        cand = [p for p in prints_between(tape, body, fl["ts"] - 150.0, fl["ts"] + 150.0) if hits(side_tok, L, p)[0]]
        got = math.floor(sum(0.5 * p[2] for p in cand) + 1e-9)
        pr_best = min(cand, key=lambda p: abs(p[0] - fl["ts"])) if cand else None
        step_pre = dpre is not None and abs(dpre) >= 1 - EPS
        step_post = dpost is not None and abs(dpost) >= 1 - EPS
        through = (a1 is not None and a1 <= L + EPS)
        if not cand:
            pclass = "NO RECORDED PRINT (tape gap)"
        else:
            pxt = pr_best[1] if side_tok == "Y" else round(1 - pr_best[1], 6)
            if b0 is None:
                pclass = "print, no F0 book"
            elif abs(pxt - L) < 1e-6:
                pclass = "print AT our limit"
            elif abs(pxt - b0) < 1e-6:
                pclass = "print AT the standing bid of frame F0 (through our quote by %d tick)" % round((L - pxt) / tk)
            elif pxt < b0 - 1e-6:
                pclass = "print BELOW the standing bid of F0 (book had moved down)"
            else:
                pclass = "print between F0 bid and our limit"
        rows_b.append(dict(k=k, fl=fl, body=body, side=side_tok, L=L, i0=i0, dpre=dpre, dpost=dpost, step_pre=step_pre, step_post=step_post,
                           through=through, pclass=pclass, cand=cand, got=got, slow=slow))
        f_ = lambda x: "-" if x is None else "%+.1f" % x
        print("fill %d  %s  %s %s  %d @ %.2f  (%s tick, %.1f min after frame %s)" % (
            k, T(fl["ts"]), body[2:], side_tok, fl["qty"], L, "slow" if slow else "fast", (fl["ts"] - F0["ts"]) / 60.0, Tm(F0["ts"])))
        print("    frames: Fm %s  F0 %s  F1 %s (first frame > fill+150 s)" % (Tm(Fm["ts"]) if Fm else "-", Tm(F0["ts"]), Tm(F1["ts"]) if F1 else "(none yet)"))
        print("    yes mid change in ticks: before the fill (Fm->F0) %s ; across the fill (F0->F1) %s ;  held-token bid/ask at F0 %s/%s, at F1 %s/%s ; L - bid(F0) = %s tick"
              % (f_(dpre), f_(dpost), b0, a0, b1, a1, "-" if b0 is None else "%d" % round((L - b0) / tk)))
        print("    perp state at F0: %s | hit prints within +-150 s of the fill tick (eligible vs L): %d, sum of 0.5n floored = %d vs filled %d %s"
              % (st[i0][ser_of(body)], len(cand), got, fl["qty"], ("(consistent: print capacity >= filled)" if got >= fl["qty"] else "(print capacity < filled: tape incomplete)") if cand else "(no print on tape)"))
        for p in cand[:4]:
            print("      print %s  taker %s, yes-price %.2f, n %.2f  (%+.1f s vs fill ts)" % (T(p[0]), p[3], p[1], p[2], p[0] - fl["ts"]))
        print("    class: %s | mid stepped before=%s across=%s | F1 token ask <= L (book through our quote)? %s" % (pclass, step_pre, step_post, through))
        print("    markout at F1: mid %s c, bid %s c" % (
            "-" if (b1 is None) else "%+.1f" % (100 * (((a1 + b1) / 2.0) - L)), "-" if b1 is None else "%+.1f" % (100 * (b1 - L))))
    print("\n-- summary of the %d fills (%d lots) --" % (len(rows_b), sum(r["fl"]["qty"] for r in rows_b)))
    print("hit print on the recorded tape: %s" % dict(Counter(("print recorded" if r["cand"] else "no recorded print") for r in rows_b)))
    for k_, v in Counter(r["pclass"] for r in rows_b).items():
        print("  %-84s %d fills" % (k_, v))
    nmeas = sum(1 for r in rows_b if r["dpost"] is not None)
    print("yes mid stepped >= 1 tick in the frame interval BEFORE the fill (Fm->F0): %d of %d fills" % (
        sum(1 for r in rows_b if r["step_pre"]), sum(1 for r in rows_b if r["dpre"] is not None)))
    print("yes mid stepped >= 1 tick in the interval ACROSS the fill (F0->F1):       %d of %d fills (F1 exists)" % (sum(1 for r in rows_b if r["step_post"]), nmeas))
    print("no mid step in either interval (print-only fills, F1 exists):             %d of %d" % (
        sum(1 for r in rows_b if not r["step_pre"] and not r["step_post"] and r["dpost"] is not None), nmeas))
    print("F1 held-token ask <= our limit (the book stepped through our quote):      %d of %d" % (sum(1 for r in rows_b if r["through"]), nmeas))
    sl = Counter(r["slow"] for r in rows_b)
    print("fill tick type: slow (30-min) %d, fast (2-min) %d; a slow tick is 1 in 15 ticks => %.1f of %d expected if fills ignore the clock"
          % (sl[True], sl[False], len(rows_b) / 15.0, len(rows_b)))
    ep = []
    for r in rows_b:
        if ep and ep[-1]["body"] == r["body"] and r["fl"]["ts"] - ep[-1]["last"] <= 1800:
            ep[-1]["n"] += 1
            ep[-1]["last"] = r["fl"]["ts"]
        else:
            ep.append({"body": r["body"], "n": 1, "first": r["fl"]["ts"], "last": r["fl"]["ts"]})
    print("fill EPISODES (same rung, fills <= 30 min apart): %d episodes for %d fills: %s" % (
        len(ep), len(rows_b), "; ".join("%s %s x%d" % (Tm(e["first"]), e["body"][2:], e["n"]) for e in ep)))

    # ============================================================================ (c)
    hdr("C. FILLS PER QUOTING HOUR vs POISSON AT THE WEEKDAY PRINT RATE")
    print("-- C0. tape completeness on the eligible NEAREST-2 rung-pairs: recorded print contracts / venue 'vol' delta between the two frames --")
    cov = defaultdict(lambda: [0.0, 0.0, 0, 0])
    for (i, dt) in pairinfo:
        a, b = fr[i], fr[i + 1]
        w = window(a["ts"])
        sb, sa = steps.get(round(b["ts"], 3), set()), steps.get(round(a["ts"], 3), set())
        for m in nearest2(a["r"], a["ts"]):
            mb = b["r"].get(m["id"])
            if mb is None:
                continue
            c = cov[(m["series"], "ORDINARY" if w == "BREAK" else w)]
            if m["id"] in sa and m["id"] in sb:
                c[0] += sum(p[2] for p in prints_between(tape, m["id"], a["ts"], b["ts"]))
                c[1] += max(0.0, (mb.get("vol") or 0.0) - (m.get("vol") or 0.0))
                c[2] += 1
            else:
                c[3] += 1
    print("%-10s %-9s %9s %9s %7s %8s %9s" % ("series", "window", "rec n", "vol delta", "ratio", "pairs", "not-in-books"))
    for key in sorted(cov):
        c = cov[key]
        print("%-10s %-9s %9.1f %9.1f %7s %8d %9d" % (key[0], key[1], c[0], c[1], "%.2f" % (c[0] / c[1]) if c[1] > 0 else "-", c[2], c[3]))
    print("(ratio < 1: the tape misses prints, so the counts below are LOWER bounds on the print rate.  Pairs whose rung is not in the recorder's books at both frames are dropped.)")

    print("\n-- C1. quoted rung-sides reconstructed from the frames (strategy rules re-run at each frame; held inventory from the fills) --")
    print("assumptions: the quote set at a frame lasts until the next frame (the bot re-prices every 2 min; books between frames are unseen); reopen guard 20:00-23:30Z;")
    print("inventory room = 50 - held per series (YES+NO) must be >= 2 x 10 lots; at most 24 quotes; quote prices bid+1 tick on both sides.  'loose' admits 3-tick books too.")
    end_data = ticks[-1][0]
    fills_by_ser = [(fl["ts"], ser_of(fl["inst"].rsplit(":", 1)[0]), fl["qty"]) for fl in fills]

    def held_at(ts, ser):
        return sum(q for t_, s_, q in fills_by_ser if t_ < ts and s_ == ser)
    quoted = {"strict": [], "loose": []}
    wh = {"strict": defaultdict(float), "loose": defaultdict(float)}
    for mode, mt in (("strict", 4), ("loose", 3)):
        for i, f in enumerate(fr):
            if f["ts"] < SEAT_TS:
                continue
            t0 = f["ts"]
            t1 = min(fr[i + 1]["ts"] if i + 1 < len(fr) else end_data, t0 + 3000.0)
            hh = (t0 % 86400.0) / 3600.0
            if 20.0 <= hh < 23.5:
                continue
            nq = 0
            for ser in SERIES:
                if st[i][ser] in ("moving", "unknown"):
                    continue
                cuts = [t0] + [t_ for t_, s_, q_ in fills_by_ser if s_ == ser and t0 < t_ < t1] + [t1]     # inventory changes inside the frame
                evs = defaultdict(list)
                for m in f["r"].values():
                    if m["series"] == ser and eligible(m, t0, mt):
                        evs[m["event"]].append(m)
                for sa_, sb_ in zip(cuts, cuts[1:]):
                    room = LADDER_CAP - held_at(sa_ + 1.0, ser)
                    for lst in evs.values():
                        lst.sort(key=lambda m: abs((m["yb"] + m["ya"]) / 2.0 - 0.5))
                        for m in lst[:NRUNG]:
                            if 2 * LOTS > room or nq + 2 > MAX_ORDERS:
                                continue
                            room -= 2 * LOTS
                            tk = tick_of(m)
                            for sd, bid, oask in (("Y", m["yb"], m["ya"]), ("N", m["nb"], m["na"])):
                                px = round(bid + tk, 4)
                                if oask is None or px > oask - tk + EPS:
                                    continue
                                quoted[mode].append((i, m["id"], sd, px, sa_, sb_, ser))
                                nq += 1
                                wh[mode][(ser, sd)] += (sb_ - sa_) / 3600.0
                    # (the rung loop above re-sorts per segment; room restarts per segment because the held count may have changed)
    wall = {}
    for mode in ("strict", "loose"):
        tot = defaultdict(float)
        for (ser, sd), h in wh[mode].items():
            tot[ser] += h
        frames_q = merge((q[4], q[5]) for q in quoted[mode])
        wall[mode] = sum((b - a) for a, b in frames_q) / 3600.0
        print("[%s] quoting wall-hours (>= 1 live quote) %.2f h (one continuous stretch if intervals = 1: %d); rung-side-hours by series: %s; total %.1f"
              % (mode, wall[mode], len(frames_q), {k: round(v, 1) for k, v in tot.items()}, sum(tot.values())))
    print("per-frame quote sets (strict), seat to now:")
    byframe = defaultdict(list)
    for (i, mid_, sd, px, t0, t1, ser) in quoted["strict"]:
        byframe[i].append((mid_[2:], sd))
    for i in sorted(byframe):
        rungs_ = sorted(set(m for m, s in byframe[i]))
        print("   frame %s: %2d quotes on %d rungs: %s" % (Tm(fr[i]["ts"]), len(byframe[i]), len(rungs_), ", ".join(r.replace("26DEC", "") for r in rungs_)))
    print("held inventory by series at the end (lots, YES+NO): %s" % {s: held_at(end_data + 1, s) for s in SERIES if held_at(end_data + 1, s)})
    cum, wti_cap = 0, None
    for ts_, ser, q in fills_by_ser:
        if ser == "KXWTI":
            cum += q
            if LADDER_CAP - cum < 2 * LOTS and wti_cap is None:
                wti_cap = (ts_, cum)
    if wti_cap:
        print("WTI inventory reached %d lots at %s UTC => room %.0f < 20: the strategy quotes no more WTI rungs from then on (ladder_cap 50)" % (
            wti_cap[1], T(wti_cap[0]), LADDER_CAP - wti_cap[1]))

    print("\n-- C2. what the broker rule gives on the recorded tape for those quotes (simulated fill-ticks) vs the real fills --")
    sims = {}
    for mode in ("strict", "loose"):
        sim = {}
        for (i, mid_, sd, px, t0, t1, ser) in quoted[mode]:
            for p in prints_between(tape, mid_, t0, t1):
                ok, at = hits(sd, px, p)
                if ok and 0.5 * p[2] >= 1.0:
                    q = sim.setdefault((mid_, sd, tick_index(p[0])), [p[0], 0.0, ser])
                    q[1] += 0.5 * p[2]
        sims[mode] = sim
        used = set()
        matched = 0
        for r in rows_b:
            ti = tick_index(r["fl"]["ts"])
            for (m_, sd_, tj) in sim:
                if m_ == r["body"] and sd_ == r["side"] and abs(tj - ti) <= 1 and (m_, sd_, tj) not in used:
                    used.add((m_, sd_, tj))
                    matched += 1
                    break
        print("[%s] simulated fill-ticks: %d (rung-side-ticks with a hit print of >= 2 contracts); by series %s; real fills matched to a simulated tick (+-1 tick, same rung and side): %d of %d"
              % (mode, len(sim), dict(Counter(v[2] for v in sim.values())), matched, len(rows_b)))
        unm = [(k_, v) for k_, v in sorted(sim.items(), key=lambda kv: kv[1][0]) if k_ not in used]
        print("      simulated but no real fill: %d" % len(unm))
        for k_, v in unm[:30]:
            print("        %s %s %s  %.1f lots (0.5 x print)" % (T(v[0]), k_[0][2:], k_[1], v[1]))
        if len(unm) > 30:
            print("        ... %d more" % (len(unm) - 30))
        un_real = [r for r in rows_b if not any(m_ == r["body"] and sd_ == r["side"] and abs(tj - tick_index(r["fl"]["ts"])) <= 1 for (m_, sd_, tj) in sim)]
        print("      real fills with no simulated tick: %d  %s" % (len(un_real), ", ".join("%s %s%s" % (Tm(r["fl"]["ts"]), r["body"][2:], r["side"]) for r in un_real)))

    print("\n-- C3. print flow on the quoted-type rungs: WEEKDAY (Mon-Thu ordinary hours) vs this FREEZE, NEAREST-2 rungs, by series --")
    print("vol = venue 'vol' delta between frames, ALL such rung-pairs (no tape needed); tape = recorder prints on the rung-pairs whose rung is in the recorder's books at both frames ('cov' pairs);")
    print("fill-tick = (rung, side, engine tick) holding >= 1 print the broker rule would fill for a quote at that frame's best bid + 1 tick (hit, 0.5 n >= 1), counted per rung-SIDE-hour.")
    cats = [("WEEKDAY, any perp state", lambda ts_, s0, w: is_weekday(ts_)),
            ("WEEKDAY, perp shut/flat", lambda ts_, s0, w: is_weekday(ts_) and s0 in ("shut", "flat")),
            ("FREEZE (weekend+holiday), shut/flat", lambda ts_, s0, w: w in ("WEEKEND", "HOLIDAY") and s0 in ("shut", "flat"))]
    acc = defaultdict(lambda: defaultdict(float))
    tab = defaultdict(lambda: [0, 0])      # (window, stepped) -> [fill-ticks, rung-side-pairs]   (covered pairs, perp shut/flat)
    for (i, dt) in pairinfo:
        a, b = fr[i], fr[i + 1]
        w = window(a["ts"])
        sb, sa = steps.get(round(b["ts"], 3), set()), steps.get(round(a["ts"], 3), set())
        for m in nearest2(a["r"], a["ts"]):
            ser = m["series"]
            mb = b["r"].get(m["id"])
            if mb is None or mb.get("yb") is None or mb.get("ya") is None:
                continue
            s0 = st[i][ser]
            tk = tick_of(m)
            stp = abs((mb["yb"] + mb["ya"]) / 2.0 - (m["yb"] + m["ya"]) / 2.0) >= tk - EPS
            cov_ = m["id"] in sa and m["id"] in sb
            prs = prints_between(tape, m["id"], a["ts"], b["ts"]) if cov_ else []
            ftk = 0
            if cov_:
                for sd, bid in (("Y", m["yb"]), ("N", m["nb"])):
                    L = round(bid + tk, 4)
                    ftk += len(set(tick_index(p[0]) for p in prs if hits(sd, L, p)[0] and 0.5 * p[2] >= 1.0))
            for ci, (cname, cf) in enumerate(cats):
                if cf(a["ts"], s0, w):
                    g = acc[(ser, ci)]
                    g["pairs"] += 1
                    g["h"] += dt / 3600.0
                    g["vol"] += max(0.0, (mb.get("vol") or 0.0) - (m.get("vol") or 0.0))
                    if cov_:
                        g["cpairs"] += 1
                        g["ch"] += dt / 3600.0
                        g["prints"] += len(prs)
                        g["contracts"] += sum(p[2] for p in prs)
                        g["cvol"] += max(0.0, (mb.get("vol") or 0.0) - (m.get("vol") or 0.0))
                        g["ftk"] += ftk
            if cov_ and s0 in ("shut", "flat"):
                g = tab[("ORDINARY" if w in ("BREAK", "ORDINARY") else "FREEZE", stp)]
                g[0] += ftk
                g[1] += 2
    print("%-10s %-28s %6s %7s %9s | %5s %7s %9s %9s %5s %11s" % ("series", "category", "pairs", "rung-h", "vol/h/rng", "cov", "cov rng-h", "prints/h", "tape/vol", "ftk", "ftk/rs-h"))
    for ser in SERIES:
        for ci, (cname, cf) in enumerate(cats):
            g = acc.get((ser, ci))
            if not g:
                continue
            print("%-10s %-28s %6d %7.1f %9.2f | %5d %7.1f %9.2f %9s %5d %11s" % (
                ser, cname, g["pairs"], g["h"], rate(g["vol"], g["h"]), g["cpairs"], g["ch"], rate(g["prints"], g["ch"]),
                "%.2f" % (g["contracts"] / g["cvol"]) if g["cvol"] > 0 else "-", g["ftk"], "%.4f" % rate(g["ftk"], 2 * g["ch"]) if g["ch"] > 0 else "-"))
    print("(vol/h/rng = contracts per rung-hour from the frames; prints/h = recorder prints per rung-hour on 'cov' pairs; tape/vol = recorded contracts / vol delta on 'cov' pairs;")
    print(" ftk = fill-ticks counted on those pairs; ftk/rs-h per rung-SIDE-hour (2 sides per rung-hour).)")

    print("\n-- C3b. expected fill-ticks if fills were a Poisson process at the WEEKDAY (any perp state) rate, over the reconstructed quoted rung-side-hours --")
    print("rate used per series = weekday-any-state ftk per rung-side-hour on tape-covered pairs; 'corr' divides by that series' weekday tape/vol ratio (an upper sensitivity for the missing prints).")
    obs_ser = Counter(ser_of(r["body"]) for r in rows_b)
    ndist = len(set(tick_index(r["fl"]["ts"]) for r in rows_b))
    for mode in ("strict", "loose"):
        print("[%s]" % mode)
        tot_mu = tot_mu_c = tot_h = 0.0
        for ser in SERIES:
            h = sum(v for (s_, sd), v in wh[mode].items() if s_ == ser)
            if h <= 0:
                continue
            g = acc.get((ser, 0))
            if g and g["ch"] > 0:
                lr = rate(g["ftk"], 2 * g["ch"])
                ratio = (g["contracts"] / g["cvol"]) if g["cvol"] > 0 else None
                lrc = (lr / ratio) if ratio else lr
                note = "weekday covered rung-side-hours %.1f, ftk %d" % (2 * g["ch"], g["ftk"])
            else:
                lr = lrc = float("nan")
                note = "no weekday tape-covered rung-pairs: rate unmeasured"
            mu, muc = lr * h, lrc * h
            tot_mu += mu if mu == mu else 0.0
            tot_mu_c += muc if muc == muc else 0.0
            tot_h += h
            print("   %-10s quoted rung-side-hours %6.1f  weekday ftk/rs-h %.4f (corr %.4f)  expected %.2f (corr %.2f)  observed fills %d   [%s]" % (
                ser, h, lr, lrc, mu, muc, obs_ser.get(ser, 0), note))
        print("   TOTAL      quoted rung-side-hours %6.1f  expected fill-ticks %.2f (corr %.2f); observed %d fills in %d distinct ticks, %d episodes"
              % (tot_h, tot_mu, tot_mu_c, len(rows_b), ndist, len(ep)))
        mu_ub = 0.0
        for ser in ("KXWTI", "KXBRENTD"):
            h = sum(v for (s_, sd), v in wh[mode].items() if s_ == ser)
            g = acc.get((ser, 0))
            if g and g["ch"] > 0 and h > 0:
                mu_ub += ub95(int(g["ftk"])) / (2 * g["ch"]) * h
        print("   WTI+Brent only, weekday rate at its exact 95%% UPPER limit (WTI 0 of %.1f rs-h, Brent 1 of %.1f rs-h): expected %.2f fill-ticks; P(X >= %d episodes) = %.3g, P(X >= %d fills) = %.3g"
              % (2 * acc[("KXWTI", 0)]["ch"], 2 * acc[("KXBRENTD", 0)]["ch"], mu_ub, len(ep), pois_tail(len(ep), mu_ub), len(rows_b), pois_tail(len(rows_b), mu_ub)))
        for lab, k_ in (("fills", len(rows_b)), ("episodes", len(ep))):
            print("   Poisson mu %.2f: P(X >= %d %s) = %.3g ; with mu %.2f (corr): %.3g" % (tot_mu, k_, lab, pois_tail(k_, tot_mu), tot_mu_c, pois_tail(k_, tot_mu_c)))
        print("   per quoting wall-hour (%.2f h): observed %.2f fills/h, %.2f episodes/h ; expected %.2f fill-ticks/h (corr %.2f)"
              % (wall[mode], len(rows_b) / wall[mode], len(ep) / wall[mode], tot_mu / wall[mode], tot_mu_c / wall[mode]))
        print("   realized simulated fill-ticks on the reconstructed quoted rungs (this freeze, tape) = %d ; real fill-ticks %d" % (len(sims[mode]), ndist))

    print("\n-- C4. is fill-capable print flow tied to a mid step?  (NEAREST-2 rung-sides, perp shut or flat, tape-covered pairs) --")
    print("%-10s %-14s %12s %12s %12s" % ("window", "mid stepped?", "rs-pairs", "fill-ticks", "ticks/pair"))
    for key in sorted(tab):
        g = tab[key]
        print("%-10s %-14s %12d %12d %12.4f" % (key[0], "STEP" if key[1] else "no step", g[1], g[0], g[0] / g[1] if g[1] else float("nan")))
    for w in ("ORDINARY", "FREEZE"):
        ns, sp = tab.get((w, False), [0, 0]), tab.get((w, True), [0, 0])
        if ns[0] + sp[0]:
            print("   %s: %d of %d fill-ticks (%.0f%%) sit in a frame interval where the rung's mid did not move >= 1 tick; those intervals are %.0f%% of the rung-side-pairs"
                  % (w, ns[0], ns[0] + sp[0], 100.0 * ns[0] / (ns[0] + sp[0]), 100.0 * ns[1] / (ns[1] + sp[1])))

    print("\n-- C6. the quiet spell after the last WTI fill (03:03:00Z to 05:18:00Z; the Brent fill at 05:19:31Z rests on a print at 05:18:47Z): what was quoted, what traded --")
    q0, q1 = calendar.timegm((2026, 12, 26, 3, 3, 0)), calendar.timegm((2026, 12, 26, 5, 18, 0))
    print("window %.2f h.  strict-reconstructed quotes whose frame interval overlaps it, with ALL recorded prints on the rung in the window and those the broker rule would fill:" % ((q1 - q0) / 3600.0))
    seenr = {}
    for (i, mid_, sd, px, t0, t1, ser) in quoted["strict"]:
        if t1 <= q0 or t0 >= q1:
            continue
        lo, hi = max(t0, q0), min(t1, q1)
        d = seenr.setdefault((mid_, sd), {"h": 0.0, "prints": [], "fill": 0})
        d["h"] += (hi - lo) / 3600.0
        for p in prints_between(tape, mid_, lo, hi):
            d["prints"].append(p)
            if hits(sd, px, p)[0] and 0.5 * p[2] >= 1.0:
                d["fill"] += 1
    for (mid_, sd), d in sorted(seenr.items()):
        print("   %-34s %s  quoted %.2f h  prints %3d (%.0f contracts)  broker-fillable prints %d" % (mid_[2:], sd, d["h"], len(d["prints"]), sum(p[2] for p in d["prints"]), d["fill"]))
    print("   -> rung-sides quoted in the window: %d on %d series; with at least one broker-fillable print: %d" % (
        len(seenr), len(set(k[0].split(":")[1].split("-")[0] for k in seenr)), sum(1 for d in seenr.values() if d["fill"])))
    obs_rate_ep = len(ep) / wall["strict"]
    print("   unconditional check: episode rate over the whole quoting time = %.2f/h, so P(no episode in %.2f h) = exp(-rate x h) = %.2f if the rate were constant (it was not: WTI left the quote set at 03:03Z)"
          % (obs_rate_ep, (q1 - q0) / 3600.0, math.exp(-obs_rate_ep * (q1 - q0) / 3600.0)))

    print("\n-- C5. real fills per UTC hour since the seat (dispersion) --")
    h0 = int(SEAT_TS // 3600) * 3600
    nh = int((end_data - h0) // 3600) + 1
    cnt = [0] * nh
    for r in rows_b:
        cnt[int((r["fl"]["ts"] - h0) // 3600)] += 1
    qh = [0.0] * nh
    for (a_, b_) in merge((q[4], q[5]) for q in quoted["strict"]):
        t_ = a_
        while t_ < b_:
            idx = int((t_ - h0) // 3600)
            nxt = min(b_, h0 + (idx + 1) * 3600)
            qh[idx] += (nxt - t_) / 3600.0
            t_ = nxt
    for k_ in range(nh):
        print("   %s  fills %d   quoting hours (strict) %.2f" % (time.strftime("%m-%d %H:00Z", time.gmtime(h0 + k_ * 3600)), cnt[k_], qh[k_]))
    used_h = [c for c, q in zip(cnt, qh) if q >= 0.5]
    mean = sum(used_h) / len(used_h)
    var = sum((c - mean) ** 2 for c in used_h) / (len(used_h) - 1) if len(used_h) > 1 else float("nan")
    print("   hours with >= 0.5 quoting hours: %d; mean fills %.2f, variance %.2f, variance/mean %.2f (Poisson = 1; n = %d hours: a weak read)"
          % (len(used_h), mean, var, var / mean if mean else float("nan"), len(used_h)))

    hdr("D. WHAT THIS DOES NOT SAY")
    print("1. n: %d fills, %d episodes, %d rungs; the shut-perp frame sample is 2 freeze windows (12-19/20, 12-24 18:30Z..now) and one ordinary stretch (12-21..12-24)." % (
        len(rows_b), len(ep), len(set(r["body"] for r in rows_b))))
    print("2. Frames are 30 minutes apart; the bot ticks every 2.  Books between frames are unseen, so 'quoted hours' and 'wide' are frame-based estimates (strict vs loose bracket them).")
    print("3. The tape is the recorder's: only chosen markets, with a known gap on WTI T80.49 02:57-03:27Z (p8-05-fill-audit-2026-12-26.md).  See C0 for the coverage ratio.")
    print("4. The print tape is the world without our quote: a 'simulated fill' is what the paper rule does, not what a real queue would do.")
    print("5. Gold/silver perp state uses the strategy rule on the 2-minute tape at frame time; what the bot saw on each tick between frames is not observable.")


if __name__ == "__main__":
    main()
