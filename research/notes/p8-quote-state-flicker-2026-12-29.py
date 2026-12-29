#!/usr/bin/env python3
"""P8 quote-state flicker on the two-minute books.  MEASUREMENT ONLY: no bot, no edge claimed.

Reproduce (about 10 s; reruns as close days are added to the ledger):
    bash scripts/sync_data.sh
    python3 research/notes/p8-quote-state-flicker-2026-12-29.py > research/notes/p8-quote-state-flicker-2026-12-29.out.txt

Question (P3's note, fine-mode-first-output-2026-12-29.md section 1): in the last hour of KXNATGASD the rungs flip
between a thick state (13/16, 250-500 shown) and a thin one (20/24, 6 shown).  For a MAKER, where should a post-only
quote rest?  Read-only on data/ (engine.panel only), no network, no account tools.

Data and definitions (everything a frame says is at or before its own ts; every rule at frame t uses frames <= t):
  * frames: panel.frames(data, fine=True, start=...), ONLY the near-close frames (fine == 1, ok) of the P8 series.
    The 30-minute full frames are skipped (a different cadence).  A frame is "linked" to the next one when they are
    at most GAP seconds apart (default 200; the cadence is 120 s with some short gaps and one overnight hole).  Every
    consecutive-frame statistic needs all the frames it spans to be linked.
  * rung state at a frame = (best yes bid, best yes ask, displayed size of each), prices in whole cents.  A rung is
    "two-sided" when both exist and ask > bid.  Rungs quoted 99/-- or --/01 are one-sided and are not in the sample.
  * h = hours to close at frame t, 0 < h <= 3.  Bucket 0-1h is 0 < h <= 1, 1-3h is 1 < h <= 3.  A pair of frames
    (t-1, t) is bucketed by t; a trigger or a quote at t is bucketed by t (what happens after may leave the bucket).
  * event = one ladder close (all its nested rungs are ONE bet: counts are summed within the event first).  close
    day = UTC date of the close.  Every table prints POOLED (all frames pooled) / EV (mean over events of the event's
    own rate, so a heavily sampled event does not dominate).  Per-close-day rows are printed for the headline cuts.
    There is no significance test: with this few independent close days it would be fiction.
  * only events whose close is not after the last recorded frame are used (an event still running is skipped).
  (1) change statistics of bid and ask between consecutive frames, |d| in cents.  Flicker "reversal": among the frames
      where a price moved from t-2 to t-1, the share where it was back at its t-2 level at t.  Size regime flip: a
      displayed size at least doubled or at least halved between consecutive frames.  Scope 'all' = every two-sided
      rung; 'interior' = mid between 10c and 90c at t-1 (rungs deep in or out of the money barely quote).
  (2) mean reversion.  med_t = median of the 5 frames t-5..t-1 (strictly before t; all five two-sided and linked).
      Trigger: ask_t - med_t >= 2c (ask_up) or <= -2c (ask_dn); the same for the bid.  Baseline: |dev| <= 1c.  At
      t+k (k = 1, 2, 3 frames; the frames in between linked) report thr = share at or through med_t (for ask_up:
      ask <= med), w1 = share within +-1c of med_t, rv = mean cents the price moved back toward med_t,
      sign(dev) * (x_t - x_{t+k}) (+ = reverting, - = kept going).  med_t is frozen at t, so nothing after t enters.
  (3) maker-fill proxy.  At frame t a post-only BID rests at P = median of the bid over t-4..t (five two-sided
      linked frames, including t), if P < ask_t (else a post-only order would cross: skipped, counted) .  The only
      fill signal in a frame is the ask crossing down through the bid: filled at t+1 when ask_{t+1} <= P (an absent
      ask is no fill); f<=3 is the share with a fill at any of t+1..t+3.  Mirror: a post-only ASK at the median ask
      P > bid_t, filled when bid_{t+1} >= P.  Position vs the touch at t: inside (improves the best price), at, behind.
      After a fill at t+1: dmid(h) = mid_{t+h} - mid_t and dP(h) = mid_{t+h} - P, h = 1, 2, 3 (cents), SIGNED FOR THE
      MAKER'S INVENTORY (a bid gains when the mid rises, an ask when it falls).  dP(1) is below zero by construction
      (ask <= P means mid < P).  Not-filled quotes get dmid(h) as the comparison.
    Not modelled: queue position, size (a fill is "the touch crossed", not a number of contracts), fees, a fill that
    happened and reverted between two frames (the proxy undercounts), latency.  Overlapping quotes from consecutive
    frames of one rung are not independent: n counts frames, not bets.
"""
import argparse
import calendar
import collections
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

SERIES = ("KXNATGASD", "KXBRENTD", "KXWTI", "KXGOLDD", "KXSILVERD", "KXAAAGASD", "KXDIESELD")
BUCKETS = ("0-1h", "1-3h")
KS = (1, 2, 3)


def parse_start(s):
    if s.replace(".", "", 1).isdigit():
        return float(s)
    y, m, d = (int(x) for x in s.split("-"))
    return calendar.timegm((y, m, d, 0, 0, 0))


def cents(x):
    return None if x is None else int(round(float(x) * 100))


def bucket_of(h):
    return "0-1h" if h <= 1 else "1-3h"


# --------------------------------------------------------------------------------------------- load
def load(data, start, series, gap):
    T, recs, meta = [], collections.defaultdict(dict), {}
    for fr in panel.frames(str(data), fine=True, start=start):
        if not fr.get("fine") or not fr.get("ok", True):
            continue
        idx = len(T)
        T.append(fr["ts"])
        for m in fr["markets"]:
            if m.get("series") not in series or m.get("status", "active") != "active":
                continue
            rid = m["id"]
            recs[rid][idx] = (cents(m.get("yb")), cents(m.get("ya")),
                              float(m.get("ybs") or 0.0), float(m.get("yas") or 0.0))
            if rid not in meta:
                close = float(m["close"])
                meta[rid] = (m["series"], m["event"], close, time.strftime("%Y-%m-%d", time.gmtime(close)))
    brk = [0] * len(T)  # brk[i] = number of unlinked steps up to frame i; i..j contiguous iff brk[i] == brk[j]
    for i in range(1, len(T)):
        brk[i] = brk[i - 1] + (0 if T[i] - T[i - 1] <= gap else 1)
    return T, recs, meta, brk


def two(s):
    return s is not None and s[0] is not None and s[1] is not None and s[1] > s[0]


# --------------------------------------------------------------------------------------------- counters
class Acc:
    def __init__(self):
        self.d = collections.defaultdict(lambda: collections.defaultdict(float))

    def inc(self, key, name, v=1.0):
        self.d[key][name] += v

    def collect(self, fam, cell, bucket=None, series=None, day=None):
        out = collections.defaultdict(lambda: collections.defaultdict(float))
        for (f, s, e, dy, b, c), cnt in self.d.items():
            if f != fam or c != cell or (bucket and b != bucket) or (series and s != series) or (day and dy != day):
                continue
            for k, v in cnt.items():
                out[(e, dy)][k] += v
        return out


def rate(ent, num, den, scale=100.0):
    """(pooled, event-mean, n events with den > 0, den total) of num/den, scaled."""
    tn = sum(e[num] for e in ent.values())
    td = sum(e[den] for e in ent.values())
    per = [e[num] / e[den] for e in ent.values() if e[den] > 0]
    if td <= 0:
        return None, None, 0, 0
    return scale * tn / td, scale * sum(per) / len(per), len(per), td


def f2(r, w=5, dec=1):
    if r is None or r[0] is None:
        return " " * (2 * w) + "  - "
    return f"{r[0]:{w}.{dec}f}/{r[1]:<{w}.{dec}f}"


class Looks:
    def __init__(self):
        self.n = 0
        self.by = collections.Counter()

    def __call__(self, table):
        self.n += 1
        self.by[table] += 1
        return f"L{self.n:03d}"


# --------------------------------------------------------------------------------------------- analysis
def analyse(T, recs, meta, brk, complete, win, mindev):
    A = Acc()
    skip = collections.Counter()
    ctx = collections.defaultdict(list)  # (series, bucket) -> [(spread, min size)] two-sided frames
    for rid, st in recs.items():
        series, event, close, day = meta[rid]
        if event not in complete:
            continue
        idxs = sorted(st)
        for i in idxs:
            h = (close - T[i]) / 3600.0
            if not (0 < h <= 3):
                continue
            b = bucket_of(h)
            s = st[i]
            if not two(s):
                continue
            ctx[(series, b)].append((s[1] - s[0], min(s[2], s[3])))
            # ---------------- (1) consecutive frames
            p = st.get(i - 1)
            if p is not None and two(p) and brk[i - 1] == brk[i]:
                mid_p = (p[0] + p[1]) / 2.0
                for scope in ("all", "interior"):
                    if scope == "interior" and not (10 <= mid_p <= 90):
                        continue
                    key = ("P", series, event, day, b, scope)
                    A.inc(key, "n")
                    for nm, a, c in (("b", p[0], s[0]), ("a", p[1], s[1])):
                        d = abs(c - a)
                        if d:
                            A.inc(key, nm + "chg")
                            A.inc(key, nm + ("1" if d == 1 else "2" if d == 2 else "34" if d <= 4 else "5p"))
                        A.inc(key, nm + "abs", d)
                    if (p[0] != s[0]) or (p[1] != s[1]):
                        A.inc(key, "either")
                    for nm, a, c in (("b", p[2], s[2]), ("a", p[3], s[3])):
                        if a > 0 and c > 0:
                            A.inc(key, nm + "sz_n")
                            if c >= 2 * a or c <= 0.5 * a:
                                A.inc(key, nm + "sz_flip")
                    pp = st.get(i - 2)
                    if pp is not None and two(pp) and brk[i - 2] == brk[i]:
                        for nm, x0, x1, x2 in (("b", pp[0], p[0], s[0]), ("a", pp[1], p[1], s[1])):
                            if x0 != x1:
                                A.inc(key, nm + "rev_n")
                                if x2 == x0:
                                    A.inc(key, nm + "rev")
            # ---------------- (2) mean reversion vs the trailing 5-frame median (frames t-win..t-1)
            if i - win >= 0 and brk[i - win] == brk[i]:
                past = [st.get(i - j) for j in range(1, win + 1)]
                if all(two(x) for x in past):
                    for side, ix in (("ask", 1), ("bid", 0)):
                        med = statistics.median([x[ix] for x in past])
                        dev = s[ix] - med
                        if dev >= mindev:
                            cell = side + "_up"
                        elif dev <= -mindev:
                            cell = side + "_dn"
                        elif abs(dev) <= 1:
                            cell = side + "_base"
                        else:
                            continue
                        key = ("R", series, event, day, b, cell)
                        A.inc(key, "n0")
                        A.inc(key, "adev", abs(dev))
                        for k in KS:
                            j = st.get(i + k)
                            if j is None or brk[i] != brk[i + k] or j[ix] is None:
                                continue
                            x = j[ix]
                            A.inc(key, f"n{k}")
                            if abs(x - med) <= 1:
                                A.inc(key, f"w1_{k}")
                            if cell.endswith("_base"):
                                continue
                            sg = 1 if dev > 0 else -1
                            if sg * (x - med) <= 0:
                                A.inc(key, f"thr_{k}")
                            A.inc(key, f"rv_{k}", sg * (s[ix] - x))  # cents moved back toward the median (+ = reverting)
            # ---------------- (3) maker-fill proxy: quote at the median of the 5 frames t-win+1..t
            if i - (win - 1) >= 0 and brk[i - (win - 1)] == brk[i]:
                wnd = [st.get(i - j) for j in range(0, win)]
                if all(two(x) for x in wnd):
                    nx = st.get(i + 1)
                    if nx is None or brk[i] != brk[i + 1]:
                        skip["no next frame"] += 1
                        continue
                    for side in ("bid", "ask"):
                        if side == "bid":
                            P = statistics.median([x[0] for x in wnd])
                            if not (1 <= P < s[1]):
                                skip["bid quote would cross (P >= ask)"] += 1
                                continue
                            rel = P - s[0]
                            filled = nx[1] is not None and nx[1] <= P
                            sg = 1.0
                        else:
                            P = statistics.median([x[1] for x in wnd])
                            if not (s[0] < P <= 99):
                                skip["ask quote would cross (P <= bid)"] += 1
                                continue
                            rel = s[1] - P
                            filled = nx[0] is not None and nx[0] >= P
                            sg = -1.0
                        posn = "inside" if rel > 0 else "at" if rel == 0 else "behind"
                        full = all(st.get(i + k) is not None for k in KS) and brk[i] == brk[i + 3]
                        any3 = None
                        if full:
                            any3 = any((st[i + k][1] is not None and st[i + k][1] <= P) if side == "bid"
                                       else (st[i + k][0] is not None and st[i + k][0] >= P) for k in KS)
                        mid0 = (s[0] + s[1]) / 2.0
                        for cp in ("all", posn):
                            key = ("F", series, event, day, b, f"{side}|{cp}")
                            A.inc(key, "nq")
                            if filled:
                                A.inc(key, "f1")
                            if full:
                                A.inc(key, "n3")
                                if any3:
                                    A.inc(key, "f3")
                            for k in KS:
                                j = st.get(i + k)
                                if j is None or not two(j) or brk[i] != brk[i + k]:
                                    continue
                                mk = (j[0] + j[1]) / 2.0
                                if filled:
                                    if k <= 2 and two(nx):
                                        j2 = st.get(i + 1 + k)
                                        if j2 is not None and two(j2) and brk[i] == brk[i + 1 + k]:
                                            A.inc(key, f"nD{k}")
                                            A.inc(key, f"dD{k}", sg * ((j2[0] + j2[1]) / 2.0 - (nx[0] + nx[1]) / 2.0))
                                    A.inc(key, f"nF{k}")
                                    A.inc(key, f"dmF{k}", sg * (mk - mid0))
                                    A.inc(key, f"dpF{k}", sg * (mk - P))
                                else:
                                    A.inc(key, f"nU{k}")
                                    A.inc(key, f"dmU{k}", sg * (mk - mid0))
    return A, skip, ctx


# --------------------------------------------------------------------------------------------- report
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--start", default="2026-12-26", help="unix ts or YYYY-MM-DD (UTC)")
    ap.add_argument("--series", default=",".join(SERIES))
    ap.add_argument("--gap", type=float, default=200.0)
    ap.add_argument("--win", type=int, default=5)
    ap.add_argument("--mindev", type=int, default=2)
    a = ap.parse_args()
    series = tuple(x for x in a.series.split(",") if x)

    T, recs, meta, brk = load(a.data, parse_start(a.start), series, a.gap)
    if not T:
        print("no near-close frames; run bash scripts/sync_data.sh")
        return
    last = T[-1]
    events = {}
    for rid, (s, e, close, day) in meta.items():
        ev = events.setdefault(e, {"series": s, "close": close, "day": day, "rungs": 0, "two": 0})
        ev["rungs"] += 1
        if any(two(x) and 0 < (close - T[i]) / 3600.0 <= 3 for i, x in recs[rid].items()):
            ev["two"] += 1
    complete = {e for e, v in events.items() if v["close"] <= last and v["two"] > 0}
    nodata = {e for e, v in events.items() if v["close"] <= last and v["two"] == 0}
    A, skip, ctx = analyse(T, recs, meta, brk, complete, a.win, a.mindev)
    L = Looks()
    days = sorted({events[e]["day"] for e in complete})
    dts = [T[i] - T[i - 1] for i in range(1, len(T))]
    P = print

    P("P8 QUOTE-STATE FLICKER on the two-minute books            *** MEASUREMENT ONLY: no edge is claimed ***")
    P(f"data {a.data}; frames {time.strftime('%F %T', time.gmtime(T[0]))}Z .. {time.strftime('%F %T', time.gmtime(last))}Z, "
      f"{len(T)} near-close frames; median dt {statistics.median(dts):.0f}s, {sum(1 for d in dts if d > a.gap)} unlinked steps (> {a.gap:.0f}s)")
    P(f"series {','.join(series)}; params: gap {a.gap:.0f}s, window {a.win} frames, trigger {a.mindev}c, h in (0,3]")
    P(f"N INDEPENDENT CLOSE DAYS: {len(days)} ({', '.join(days)})  |  events used: {len(complete)}  "
      f"(one event = one bet; nested rungs are NOT independent)")
    for s in series:
        ev = sorted((v["day"], v["close"], v["rungs"], v["two"]) for e, v in events.items() if v["series"] == s and e in complete)
        inc = sorted(time.strftime("%F %H:%MZ", time.gmtime(v["close"])) + (" (closed, but no rung was ever two-sided within 3 h: all 99/-- or --/01)" if e in nodata else " (not closed yet)")
                     for e, v in events.items() if v["series"] == s and e not in complete)
        P(f"  {s:10s} events {len(ev)}: " + "; ".join(f"{time.strftime('%F %H:%MZ', time.gmtime(c))} ({r} rungs seen, {t} ever two-sided)" for d, c, r, t in ev)
          + (f"   [skipped: {', '.join(inc)}]" if inc else ""))
    P("Cells are POOLED/EV: pooled over frames / mean over events of the event's own rate.  Every printed row is one 'look' (Lnnn).")
    P("Quotes whose rule could not be evaluated: " + (", ".join(f"{k} {v}" for k, v in sorted(skip.items())) or "none"))
    P("")

    def rows_series(tag):
        return [None] + list(series), tag

    # ---- T0 context
    P("== T0 context: two-sided rung-frames, median spread (c) and median displayed size at the thinner touch ==")
    P(f"{'':5s} {'series':10s} {'h':5s} {'rung-frames':>11s} {'med spread':>10s} {'med min size':>12s}")
    for s in list(series) + [None]:
        for b in BUCKETS:
            v = [x for (ss, bb), l in ctx.items() if (s is None or ss == s) and bb == b for x in l]
            if not v:
                continue
            P(f"{L('T0')} {s or 'ALL':10s} {b:5s} {len(v):11d} {statistics.median(x[0] for x in v):10.0f} {statistics.median(x[1] for x in v):12.1f}")
    P("")

    # ---- T1a
    def t1_header(extra=""):
        P(f"{'':5s} {'series':10s} {'h':5s} {'day':10s} {'pairs':>7s} {'ev':>3s}  {'bid chg %':>11s} {'ask chg %':>11s} {'either %':>11s}  {'mean|db| c':>11s} {'mean|da| c':>11s}")

    def t1_row(tag, scope, s, b, dy=None):
        ent = A.collect("P", scope, b, s, dy)
        n = rate(ent, "n", "n")
        P(f"{L(tag)} {s or 'ALL':10s} {b:5s} {dy or 'all':10s} {int(n[3]):7d} {n[2]:3d}  "
          f"{f2(rate(ent, 'bchg', 'n'))} {f2(rate(ent, 'achg', 'n'))} {f2(rate(ent, 'either', 'n'))}  "
          f"{f2(rate(ent, 'babs', 'n', 1), 4, 2)} {f2(rate(ent, 'aabs', 'n', 1), 4, 2)}")

    P("== T1a: how often does the best bid / ask price move between consecutive frames, and by how much (scope all) ==")
    t1_header()
    for s in [None] + list(series):
        for b in BUCKETS:
            t1_row("T1a", "all", s, b)
    P("-- by close day (ALL series pooled) --")
    for dy in days:
        for b in BUCKETS:
            t1_row("T1a-day", "all", None, b, dy)
    P("")
    P("== T1a-interior: same, only rungs with mid 10-90c at t-1 ==")
    t1_header()
    for s in [None] + list(series):
        for b in BUCKETS:
            t1_row("T1a-int", "interior", s, b)
    P("")

    # ---- T1b size distribution of changes
    for nm, lab in (("a", "ASK"), ("b", "BID")):
        P(f"== T1b: size of the {lab} move when it moves, % of moves in each bin of |d| (scope all) ==")
        P(f"{'':5s} {'series':10s} {'h':5s} {'moves':>7s} {'ev':>3s}  {'1c':>11s} {'2c':>11s} {'3-4c':>11s} {'5c+':>11s}")
        for s in [None] + list(series):
            for b in BUCKETS:
                ent = A.collect("P", "all", b, s)
                n = rate(ent, nm + "chg", nm + "chg")
                P(f"{L('T1b-' + nm)} {s or 'ALL':10s} {b:5s} {int(n[3]):7d} {n[2]:3d}  "
                  + " ".join(f2(rate(ent, nm + x, nm + "chg"), 4, 0) for x in ("1", "2", "34", "5p")))
        P("")

    # ---- T1c flicker
    P("== T1c: flicker. reversal = after a price moved t-2 -> t-1, share back at its t-2 level at t; size flip = displayed size x2 or /2 ==")
    P(f"{'':5s} {'series':10s} {'h':5s} {'ask moved':>9s} {'ask reversal %':>14s} {'bid moved':>9s} {'bid reversal %':>14s} {'ask size flip %':>16s} {'bid size flip %':>16s}")
    for s in [None] + list(series):
        for b in BUCKETS:
            ent = A.collect("P", "all", b, s)
            ra, rb = rate(ent, "arev", "arev_n"), rate(ent, "brev", "brev_n")
            P(f"{L('T1c')} {s or 'ALL':10s} {b:5s} {int(ra[3]):9d} {f2(ra):>14s} {int(rb[3]):9d} {f2(rb):>14s} "
              f"{f2(rate(ent, 'asz_flip', 'asz_n')):>16s} {f2(rate(ent, 'bsz_flip', 'bsz_n')):>16s}")
    P("-- by close day (ALL series pooled) --")
    for dy in days:
        for b in BUCKETS:
            ent = A.collect("P", "all", b, None, dy)
            ra, rb = rate(ent, "arev", "arev_n"), rate(ent, "brev", "brev_n")
            P(f"{L('T1c-day')} {dy:10s} {b:5s} {int(ra[3]):9d} {f2(ra):>14s} {int(rb[3]):9d} {f2(rb):>14s} "
              f"{f2(rate(ent, 'asz_flip', 'asz_n')):>16s} {f2(rate(ent, 'bsz_flip', 'bsz_n')):>16s}")
    P("")

    # ---- T2 mean reversion
    P(f"== T2: mean reversion. After a frame where the price is >= {a.mindev}c above/below its trailing {a.win}-frame median (frames t-{a.win}..t-1), "
      f"where is it k frames later? ==")
    P("   thr = at or through the frozen median (not for base rows), w1 = within 1c of it, rv = mean cents moved back toward the median (+ = reverting).  Base = |dev| <= 1c.")
    P("   dev = mean |deviation| of the trigger in cents.")
    P(f"{'':5s} {'cell':9s} {'series':10s} {'h':5s} {'day':10s} {'trig':>6s} {'ev':>3s} {'dev c':>6s} | " + " | ".join(f"k={k}: {'thr %':>11s} {'w1 %':>11s} {'rv c':>11s}" for k in KS))

    def t2_row(tag, cell, s, b, dy=None):
        ent = A.collect("R", cell, b, s, dy)
        n0 = rate(ent, "n0", "n0")
        parts = []
        for k in KS:
            if cell.endswith("_base"):
                thr, retr = f"{'-':>11s}", f"{'-':>11s}"
            else:
                thr = f2(rate(ent, f"thr_{k}", f"n{k}"))
                retr = f2(rate(ent, f"rv_{k}", f"n{k}", 1.0), 4, 2)
            parts.append(f"k={k}: {thr} {f2(rate(ent, f'w1_{k}', f'n{k}'))} {retr}")
        P(f"{L(tag)} {cell:9s} {s or 'ALL':10s} {b:5s} {dy or 'all':10s} {int(n0[3]):6d} {n0[2]:3d} {(rate(ent, 'adev', 'n0', 1.0)[0] or 0):6.2f} | " + " | ".join(parts))

    cells = ("ask_up", "ask_dn", "bid_up", "bid_dn", "ask_base", "bid_base")
    for cell in cells:
        for b in BUCKETS:
            t2_row("T2", cell, None, b)
    P("-- by close day (ALL series pooled) --")
    for dy in days:
        for cell in cells[:4]:
            for b in BUCKETS:
                t2_row("T2-day", cell, None, b, dy)
    P("-- per series --")
    for s in series:
        for cell in cells[:4]:
            for b in BUCKETS:
                t2_row("T2-series", cell, s, b)
    P("")

    # ---- T3 fill proxy
    P("== T3a: maker-fill proxy. Post-only quote at the trailing-median price of the last 5 frames (incl. t); filled when the opposite touch crosses it at t+1 ==")
    P("   cell = side|position vs the touch at t.  f1 = share filled at t+1; f<=3 = share filled at any of t+1..t+3.")
    hdr = f"{'':5s} {'cell':14s} {'series':10s} {'h':5s} {'day':10s} {'quotes':>8s} {'ev':>3s} {'f1 %':>11s} {'f<=3 %':>11s}"
    P(hdr)

    def t3_cell(tag, cell, s, b, dy=None):
        ent = A.collect("F", cell, b, s, dy)
        n = rate(ent, "nq", "nq")
        P(f"{L(tag)} {cell:14s} {s or 'ALL':10s} {b:5s} {dy or 'all':10s} {int(n[3]):8d} {n[2]:3d} "
          f"{f2(rate(ent, 'f1', 'nq'))} {f2(rate(ent, 'f3', 'n3'))}")

    for side in ("bid", "ask"):
        for cp in ("all", "inside", "at", "behind"):
            for b in BUCKETS:
                t3_cell("T3a", f"{side}|{cp}", None, b)
    P("-- by close day (ALL series pooled, position all) --")
    for dy in days:
        for side in ("bid", "ask"):
            for b in BUCKETS:
                t3_cell("T3a-day", f"{side}|all", None, b, dy)
    P("-- per series (position all) --")
    for s in series:
        for side in ("bid", "ask"):
            for b in BUCKETS:
                t3_cell("T3a-series", f"{side}|all", s, b)
    P("")

    P("== T3b: after a fill at t+1: mean mid change in cents, signed for the maker's inventory (+ = good for the maker) ==")
    P("   drift = mid_{t+1+j} - mid_{t+1}, the move AFTER the fill frame, j = 1, 2 (same signing).")
    P("   dmid(h) = mid_{t+h} - mid_t ; dP(h) = mid_{t+h} - P (bid) / P - mid_{t+h} (ask); dP(1) < 0 by construction.  Not-filled: dmid(h) of the quotes NOT filled at t+1.")
    P(f"{'':5s} {'cell':14s} {'h':5s} {'filled':>7s} {'ev':>3s} | " + " | ".join(f"h={k}: {'dmid':>11s} {'dP':>11s} {'unfilled dmid':>13s}" for k in KS))

    def t3b_row(tag, cell, s, b, dy=None):
        ent = A.collect("F", cell, b, s, dy)
        n = rate(ent, "f1", "f1")
        parts = []
        for k in KS:
            parts.append(f"h={k}: {f2(rate(ent, f'dmF{k}', f'nF{k}', 1), 4, 2)} {f2(rate(ent, f'dpF{k}', f'nF{k}', 1), 4, 2)} "
                         f"{f2(rate(ent, f'dmU{k}', f'nU{k}', 1), 4, 2):>13s}")
        parts.append("drift after the fill frame: +1 " + f2(rate(ent, "dD1", "nD1", 1), 4, 2) + "  +2 " + f2(rate(ent, "dD2", "nD2", 1), 4, 2))
        P(f"{L(tag)} {cell:14s} {b:5s} {int(n[3]):7d} {n[2]:3d} | " + " | ".join(parts))

    for side in ("bid", "ask"):
        for cp in ("all", "inside", "at", "behind"):
            for b in BUCKETS:
                t3b_row("T3b", f"{side}|{cp}", None, b)
    P("-- by close day (ALL series pooled, position all) --")
    for dy in days:
        for side in ("bid", "ask"):
            for b in BUCKETS:
                t3b_row("T3b-day", f"{side}|all", None, b, dy)
    P("")

    # ---- footer
    P(f"LOOKS: {L.n} rows printed, each one a cut (series x bucket x cell x day).  By table: "
      + ", ".join(f"{k} {v}" for k, v in sorted(L.by.items())))
    P(f"N INDEPENDENT CLOSE DAYS: {len(days)} ({', '.join(days)}); events {len(complete)}.  MEASUREMENT ONLY: nothing here is an edge, a rule, or a bot;")
    P("    the frames hold no prints, so 'filled' means 'the opposite touch crossed the quote at the next frame', with no queue, size or fee.")


if __name__ == "__main__":
    main()
