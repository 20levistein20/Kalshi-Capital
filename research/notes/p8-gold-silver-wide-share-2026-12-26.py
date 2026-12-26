#!/usr/bin/env python3
"""P8 desk, 2026-12-26 standing trader request: how often is the nearest-to-the-money rung of the gold and silver DAILY
ladders (KXGOLDD, KXSILVERD) >= 4 ticks wide at >= 12 h / >= 24 h lead, with the perp-flat condition of P8-05, and is the
width a fixed incumbent quote or a moving market.

Run:  python3 -I research/notes/p8-gold-silver-wide-share-2026-12-26.py > research/notes/p8-gold-silver-wide-share-2026-12-26.out.txt

Stdlib only (the repo's own engine.panel / engine.perptape readers are imported for reading data/; nothing is written
under data/). Read-only. No Kalshi call.

SOURCES (a cell never mixes them)
  rec : recorded ledger frames, ~30 min apart, real sizes, perps in the frame (engine.panel.frames).
  hist: Kalshi hourly candles filed by the engine (engine.panel.history_frames): yb/ya are the CLOSING best bid/ask of the
        hour, sizes 0, no perps in the frame.
PERP-FLAT CONDITION (P8-05, strategies/p8_flow/p8_fastclock_flat_maker.py::perp_state and on_tick)
  rec : reproduced from the perp's own 2-minute tape (research/perp_tape recovered rows + data/meta/perp_tape_archive +
        data/meta/perp_tape.json via engine.perptape.stitch): open flag of the frame; mid=(bid+ask)/2 (else last); h = mids > 0
        in the 24 h window ending at the frame; n=5 rows; need >= 120 rows; moves = |ln(h[i]/h[i-5])|, those > 1e-9;
        thr = sorted(moves)[min(len-1, int(0.667*len))]; flat if the last move < max(thr, 1e-9); shut if the frame says closed.
        The bot also needs flat_hold = 5 consecutive flat 2-minute rows before quoting an open perp: reproduced by requiring
        the state to be flat at each of the last 5 tape rows (the frame's open flag is used for all five). 'gate' = shut, or
        flat with the 5-row hold.  'flat' = open and flat with the hold (shut excluded).
  hist: PROXY, not the bot's rule. No 2-minute tape exists before 2026-12-19 and the hourly perp candles
        (data/cache/perp_candles.json) start 2026-11-26 02:00Z, so history frames before 2026-11-27 02:00Z (24 h of candles
        needed) have NO flat condition (state 'unknown', counted only in the 'ungated' cells). Proxy: candle close of the
        frame's hour vs the previous hour's close, |ln(c[T]/c[T-1h])|, flat if below the 0.667 quantile (same index formula)
        of the up-to-24 hourly moves ending at T, needs >= 10 moves; no candle at T = 'shut'; no candle at T-1h = 'unknown'.
        One hourly move is a different quantity from a 10-minute move; the proxy is checked against the tape rule on
        recorded hours in the output.
ASSUMPTIONS
  nearest rung = the two-sided rung (yb and ya present, 0 < mid < 1) whose yes mid is closest to 0.50 (tie: lower strike).
  A rung without a two-sided quote is not in the ladder for that frame (a history frame can miss a rung that was one-sided).
  spread ticks = round((ya - yb) / tick). lead = (close - frame ts) / 3600.
"""
import bisect
import math
import os
import random
import sys
import time
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from pathlib import Path                                    # noqa: E402
from engine import panel, perptape                          # noqa: E402
from engine.store import read_json                          # noqa: E402

DATA = Path(ROOT) / "data"
SERIES = {"KXGOLDD": "KXGOLDPERP", "KXSILVERD": "KXSILVERPERP"}
FLAT_Q, FLAT_ROWS, MIN_TAPE, FLAT_HOLD = 0.667, 5, 120, 5
MIN_HOURLY_MOVES = 10
MIN_EVENTS = 10                                             # fewer close days in a cell: 'uninformative'
BOOT = 2000


def fts(t):
    return time.strftime("%m-%d %H:%M", time.gmtime(t))


def pct(xs, p):
    if not xs:
        return None
    s = sorted(xs)
    k = (len(s) - 1) * p
    lo = int(math.floor(k))
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def month_table(rec, hist, out):
    out.append("")
    out.append("(1m) DRIFT: share of nearest-rung observations >= 4 ticks wide by the month the event closed (ungated), and the mean number of "
               "two-sided rungs per ladder frame at lead >= 12 h")
    out.append(f"{'src':5s} {'series':10s} {'close month':11s} {'lead':13s} {'frames':>6s} {'events':>6s} {'wide':>5s} {'share%':>7s}  {'2-sided rungs/ladder':>20s}")
    for S in (hist, rec):
        for ser in SERIES:
            for mo in sorted({time.strftime("%Y-%m", time.gmtime(o["close"])) for o in S.obs if o["ser"] == ser}):
                for lname, lo, hi in (("lead>=12h", 12, 1e9), ("12<=lead<24h", 12, 24), ("24<=lead<36h", 24, 36)):
                    sel = [o for o in S.obs if o["ser"] == ser and lo <= o["lead"] < hi and time.strftime("%Y-%m", time.gmtime(o["close"])) == mo]
                    if not sel:
                        continue
                    nr = sum(o["nr"] for o in sel) / len(sel)
                    w = sum(1 for o in sel if o["w"] >= 4)
                    nev = len({o["ev"] for o in sel})
                    out.append(f"{S.name:5s} {ser:10s} {mo:11s} {lname:13s} {len(sel):6d} {nev:6d} {w:5d} {100.0 * w / len(sel):7.1f}  {nr:20.1f}"
                               + ("  uninformative (<10 events)" if nev < MIN_EVENTS else ""))


def fnum(x, nd=1):
    return "-" if x is None else f"{x:.{nd}f}"


# ------------------------------------------------------------------------------------------- perp states
def tape_mids(rows):
    """[(ts, mid)] with the bot's filter: mid=(b+a)/2 if both else last; keep v > 0."""
    out = []
    for r in rows:
        ts, b, a, last = r[0], r[1], r[2], r[3]
        v = (b + a) / 2.0 if (b and a) else last
        if v is not None and v > 0:
            out.append((ts, v))
    return out


def tape_state_at(mt, tss, j, is_open):
    """P8-05 perp_state at tape row j (window = rows with ts in [ts_j - 86400, ts_j])."""
    if not is_open:
        return "shut"
    t = tss[j]
    lo = bisect.bisect_left(tss, t - 86400.0)
    h = [mt[i][1] for i in range(lo, j + 1)]
    n = FLAT_ROWS
    if len(h) < MIN_TAPE:
        return "unknown"
    mv = sorted(x for x in (abs(math.log(h[i] / h[i - n])) for i in range(n, len(h))) if x > 1e-9) or [1e-9]
    thr = mv[min(len(mv) - 1, int(FLAT_Q * len(mv)))]
    last = abs(math.log(h[-1] / h[-n - 1]))
    return "flat" if last < max(thr, 1e-9) else "moving"


class TapePerp:
    def __init__(self, rows):
        self.mt = tape_mids(rows)
        self.tss = [x[0] for x in self.mt]

    def state(self, frame_ts, is_open):
        """(state, hold_ok): state at the last tape row <= round(frame ts); hold_ok = flat at each of the last 5 rows."""
        j = bisect.bisect_right(self.tss, round(frame_ts)) - 1
        if j < 0 or frame_ts - self.tss[j] > 600:             # no row, or a hole in the tape
            return "unknown", False
        st = tape_state_at(self.mt, self.tss, j, is_open)
        if st != "flat":
            return st, st == "shut"
        ok = all(tape_state_at(self.mt, self.tss, j - k, is_open) == "flat" for k in range(FLAT_HOLD) if j - k >= 0)
        return st, ok


class CandlePerp:
    def __init__(self, candles):
        self.c = {r[0]: r[4] for r in candles if r[4] is not None and r[4] > 0}
        self.first = min(self.c) if self.c else None

    def state(self, T):
        if self.first is None or T < self.first + 24 * 3600:
            return "unknown"
        if T not in self.c:
            return "shut"
        if (T - 3600) not in self.c:
            return "unknown"
        mv = []
        for k in range(24):
            a, b = self.c.get(T - k * 3600), self.c.get(T - (k + 1) * 3600)
            if a and b:
                mv.append(abs(math.log(a / b)))
        if len(mv) < MIN_HOURLY_MOVES:
            return "unknown"
        mv = sorted(x for x in mv if x > 1e-9) or [1e-9]
        thr = mv[min(len(mv) - 1, int(FLAT_Q * len(mv)))]
        last = abs(math.log(self.c[T] / self.c[T - 3600]))
        return "flat" if last < max(thr, 1e-9) else "moving"


# ------------------------------------------------------------------------------------------- loading
class Src:
    """One source (rec or hist): per-frame ladders, per-rung quote series, per-frame perp mid."""

    def __init__(self, name):
        self.name = name
        self.fts = []                                          # frame times
        self.rung = {}                                         # rid -> {"ev","ser","k","close","tick","q": {ts: (yb,ya)}}
        self.ev_rungs = defaultdict(set)                       # event -> rung ids
        self.perp = defaultdict(dict)                          # series -> {ts: perp mid in underlying units}
        self.pstate = defaultdict(dict)                        # series -> {ts: (state, hold_ok)}
        self.obs = []                                          # one per (frame, event): nearest rung
        self._sp = {}

    def add_frame(self, ts, markets):
        self.fts.append(ts)
        by_ev = defaultdict(list)
        for m in markets:
            ser = m.get("series")
            if ser not in SERIES:
                continue
            r = self.rung.get(m["id"])
            if r is None:
                k = (m.get("strike") or {}).get("floor")
                r = self.rung[m["id"]] = {"ev": m["event"], "ser": ser, "k": k, "close": m["close"],
                                          "tick": float(m.get("tick") or 0.01), "q": {}, "id": m["id"]}
                self.ev_rungs[m["event"]].add(m["id"])
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or ya <= yb or not (0.0 < (yb + ya) / 2.0 < 1.0):
                continue
            r["q"][ts] = (round(yb, 4), round(ya, 4))
            by_ev[m["event"]].append(r)
        for ev, rs in by_ev.items():
            rs.sort(key=lambda r: (abs((r["q"][ts][0] + r["q"][ts][1]) / 2.0 - 0.5), r["k"] if r["k"] is not None else 0))
            best = rs[0]
            yb, ya = best["q"][ts]
            d0 = abs((yb + ya) / 2.0 - 0.5)
            d1 = abs((rs[1]["q"][ts][0] + rs[1]["q"][ts][1]) / 2.0 - 0.5) if len(rs) > 1 else 9
            self.obs.append({"src": self.name, "ts": ts, "ser": best["ser"], "ev": ev, "rid": best["id"],
                             "yb": yb, "ya": ya, "tick": best["tick"], "mid": (yb + ya) / 2.0,
                             "w": int(round((ya - yb) / best["tick"])), "lead": (best["close"] - ts) / 3600.0,
                             "tie": abs(d1 - d0) < 1e-9, "nr": len(rs), "close": best["close"]})

    def spacing(self, ev):
        if ev not in self._sp:
            ks = sorted({self.rung[i]["k"] for i in self.ev_rungs[ev] if self.rung[i]["k"] is not None})
            d = sorted(b - a for a, b in zip(ks, ks[1:]) if b - a > 1e-9)
            self._sp[ev] = d[len(d) // 2] if d else None
        return self._sp[ev]

    def qat(self, rid, ts, tol=0.0):
        """Two-sided quote of a rung at ts (exact for hist; nearest frame within tol seconds for rec)."""
        q = self.rung[rid]["q"]
        if ts in q:
            return ts, q[ts]
        if tol:
            i = bisect.bisect_left(self.fts, ts)
            best = None
            for j in (i - 1, i):
                if 0 <= j < len(self.fts) and abs(self.fts[j] - ts) <= tol and self.fts[j] in q:
                    if best is None or abs(self.fts[j] - ts) < abs(best - ts):
                        best = self.fts[j]
            if best is not None:
                return best, q[best]
        return None, None


def load():
    rec, hist = Src("rec"), Src("hist")
    tape_all = perptape.stitch(DATA, extra=[os.path.join(ROOT, "research", "perp_tape")],
                               tickers=set(SERIES.values()))
    tp = {p: TapePerp(tape_all.get(p, [])) for p in SERIES.values()}
    cs = {}
    for fr in panel.frames(DATA):
        ts = fr["ts"]
        rec.add_frame(ts, fr["markets"])
        for ser, perp in SERIES.items():
            q = (fr.get("perps") or {}).get("P:" + perp)
            if not q:
                continue
            cs[perp] = q.get("cs") or cs.get(perp) or 1.0
            b, a = q.get("bid"), q.get("ask")
            mid = (b + a) / 2.0 if (b and a) else (q.get("mark") or q.get("last"))
            if mid:
                rec.perp[ser][ts] = mid / cs[perp]
            rec.pstate[ser][ts] = tp[perp].state(ts, bool(q.get("open")))
    cj = read_json(DATA / "cache" / "perp_candles.json", {}) or {}
    cp = {p: CandlePerp((cj.get("candles") or {}).get(p, [])) for p in SERIES.values()}
    for fr in panel.history_frames(DATA):
        ts = fr["ts"]
        hist.add_frame(ts, fr["markets"])
        for ser, perp in SERIES.items():
            c = cp[perp].c.get(ts)
            if c and cs.get(perp):
                hist.perp[ser][ts] = c / cs[perp]
            hist.pstate[ser][ts] = (cp[perp].state(ts), None)
    for s in (rec, hist):
        s.fts.sort()
        for o in s.obs:
            ps = s.pstate[o["ser"]].get(o["ts"], ("unknown", False))
            o["pst"] = ps[0]
            o["known"] = ps[0] != "unknown"
            if s.name == "rec":
                o["gate"] = ps[0] == "shut" or (ps[0] == "flat" and ps[1])
                o["flat"] = ps[0] == "flat" and ps[1]
                o["flat_nohold"] = ps[0] == "flat"
            else:
                o["gate"] = ps[0] in ("shut", "flat")
                o["flat"] = ps[0] == "flat"
                o["flat_nohold"] = ps[0] == "flat"
    return rec, hist, tp, cp, cs


# ------------------------------------------------------------------------------------------- (1) shares
def boot_share(groups, rng):
    """groups: {event: [wide, n]}; cluster bootstrap over events, 5th/95th percentile of sum(wide)/sum(n)."""
    ev = list(groups)
    if len(ev) < 2:
        return None, None
    vals = []
    for _ in range(BOOT):
        w = n = 0
        for _ in ev:
            g = groups[ev[rng.randrange(len(ev))]]
            w += g[0]
            n += g[1]
        if n:
            vals.append(w / n)
    return pct(vals, 0.05), pct(vals, 0.95)


LEADS = [("lead>=12h", 12, 1e9), ("lead>=24h", 24, 1e9), ("12<=lead<24h", 12, 24), ("24<=lead<36h", 24, 36),
         ("lead>=36h", 36, 1e9)]


def share_table(title, obs_by_src, gates, out, rng, minw=4):
    out.append("")
    out.append(title)
    out.append(f"{'src':5s} {'series':10s} {'gate':12s} {'lead':13s} {'frames':>6s} {'events':>6s} {'wide':>5s} {'wide_ev':>7s} "
               f"{'share%':>7s} {'ev-mean%':>8s} {'90%CI(ev boot)':>15s}  note")
    res = {}
    for src, obs in obs_by_src:
        for ser in SERIES:
            for gname in gates:
                for lname, lo, hi in LEADS:
                    sel = [o for o in obs if o["ser"] == ser and lo <= o["lead"] < hi and
                           (gname == "ungated" or o.get(gname))]
                    g = defaultdict(lambda: [0, 0])
                    for o in sel:
                        g[o["ev"]][1] += 1
                        g[o["ev"]][0] += 1 if o["w"] >= minw else 0
                    n = sum(v[1] for v in g.values())
                    w = sum(v[0] for v in g.values())
                    nev = len(g)
                    wev = sum(1 for v in g.values() if v[0])
                    evm = (sum(v[0] / v[1] for v in g.values()) / nev) if nev else None
                    lo_ci, hi_ci = boot_share(dict(g), rng) if nev >= 2 else (None, None)
                    note = "uninformative (<10 events)" if nev < MIN_EVENTS else ""
                    if nev == 0:
                        note = "no frames"
                    sh = (100.0 * w / n) if n else None
                    ci = fnum(None if lo_ci is None else 100 * lo_ci) + "-" + fnum(None if hi_ci is None else 100 * hi_ci)
                    out.append(f"{src:5s} {ser:10s} {gname:12s} {lname:13s} {n:6d} {nev:6d} {w:5d} {wev:7d} "
                               f"{fnum(sh):>7s} {fnum(None if evm is None else 100 * evm):>8s} {ci:>15s}  {note}")
                    res[(src, ser, gname, lname)] = (n, nev, w, wev, sh, evm, lo_ci, hi_ci, note)
    return res


# ------------------------------------------------------------------------------------------- (2) fixed quote
BINS = [("no perp move", None, 0.0), ("0<|dP|<=0.1 sp", 0.0, 0.1), ("0.1-0.25 sp", 0.1, 0.25),
        ("0.25-0.5 sp", 0.25, 0.5), ("0.5-1 sp", 0.5, 1.0), (">1 sp", 1.0, 1e9)]


def pair_rows(S, min_lead=12.0, need_perp=True):
    """For each nearest-rung obs at lead >= 12 h: next frame's quote of the SAME rung and the perp move in rung spacings."""
    step_lo, step_hi = (3000, 4200) if S.name == "hist" else (1200, 2400)
    rows = []
    for o in S.obs:
        if o["lead"] < min_lead:
            continue
        sp = S.spacing(o["ev"])
        P0 = S.perp[o["ser"]].get(o["ts"])
        if not sp or (need_perp and P0 is None):
            continue
        i = bisect.bisect_right(S.fts, o["ts"])
        if i >= len(S.fts):
            continue
        t1 = S.fts[i]
        if not (step_lo <= t1 - o["ts"] <= step_hi):
            continue
        P1 = S.perp[o["ser"]].get(t1)
        q1 = S.rung[o["rid"]]["q"].get(t1)
        if q1 is None or (need_perp and P1 is None):
            continue
        rows.append({"o": o, "same": q1 == (o["yb"], o["ya"]), "r": (abs(P1 - P0) / sp) if (P0 is not None and P1 is not None) else None,
                     "dmid": abs((q1[0] + q1[1]) / 2 - o["mid"]) * 100})
    return rows


def fixed_quote_tables(S, out):
    rows = pair_rows(S)
    out.append("")
    out.append(f"[{S.name}] consecutive-frame pairs, nearest rung at lead >= 12 h, the SAME rung two-sided at the next frame "
               f"(dt {'1 h' if S.name == 'hist' else '~30 min'}), perp = {'hourly candle close' if S.name == 'hist' else 'frame perp mid'}; "
               "'sp' = the event's median strike spacing in underlying units; not gated by perp state (the test needs the perp to move)")
    out.append(f"{'series':10s} {'width@t':9s} {'perp move':17s} {'pairs':>6s} {'events':>6s} {'(yb,ya) unch%':>14s} {'med |dmid| c':>13s} {'p90 |dmid| c':>13s}")
    for ser in SERIES:
        for wname, wf in (("wide>=4", lambda o: o["w"] >= 4), ("narrow<4", lambda o: o["w"] < 4)):
            rs = [r for r in rows if r["o"]["ser"] == ser and wf(r["o"])]
            for nm, lo, hi in BINS:
                if lo is None:
                    sel = [r for r in rs if r["r"] <= 1e-12]
                else:
                    sel = [r for r in rs if lo < r["r"] <= hi] if hi < 1e8 else [r for r in rs if r["r"] > lo]
                if not sel:
                    out.append(f"{ser:10s} {wname:9s} {nm:17s} {0:6d}")
                    continue
                evn = len({r["o"]["ev"] for r in sel})
                un = 100.0 * sum(1 for r in sel if r["same"]) / len(sel)
                dm = [r["dmid"] for r in sel]
                out.append(f"{ser:10s} {wname:9s} {nm:17s} {len(sel):6d} {evn:6d} {un:14.1f} {pct(dm, .5):13.1f} {pct(dm, .9):13.1f}"
                           + ("" if evn >= MIN_EVENTS else "  uninformative"))
            for nm, thr in (("CUM >1 spacing", 1.0), ("CUM >0.5 spacing", 0.5), ("CUM >0.25 spacing", 0.25)):
                sel = [r for r in rs if r["r"] > thr]
                if sel:
                    evn = len({r["o"]["ev"] for r in sel})
                    un = 100.0 * sum(1 for r in sel if r["same"]) / len(sel)
                    out.append(f"{ser:10s} {wname:9s} {nm:17s} {len(sel):6d} {evn:6d} {un:14.1f}" + ("" if evn >= MIN_EVENTS else "  uninformative"))
                else:
                    out.append(f"{ser:10s} {wname:9s} {nm:17s} {0:6d}")
            out.append(f"{ser:10s} {wname:9s} {'ALL pairs':17s} {len(rs):6d} {len({r['o']['ev'] for r in rs}):6d} "
                       f"{(100.0 * sum(1 for r in rs if r['same']) / len(rs)) if rs else 0:14.1f}")
    allp = pair_rows(S, need_perp=False)
    out.append(f"[{S.name}] same pairs WITHOUT requiring a perp value (the whole {S.name} stretch): share of (yb, ya) unchanged at the next frame")
    for ser in SERIES:
        for wname, wf in (("wide>=4", lambda o: o["w"] >= 4), ("narrow<4", lambda o: o["w"] < 4)):
            rs = [r for r in allp if r["o"]["ser"] == ser and wf(r["o"])]
            if rs:
                out.append(f"  {ser:10s} {wname:9s} pairs {len(rs):5d} events {len({r['o']['ev'] for r in rs}):3d} unchanged {100.0 * sum(1 for r in rs if r['same']) / len(rs):5.1f}%")
    return rows


def run_lengths(S, out):
    """Maximal runs of consecutive frames where the nearest rung is the same, 4+ ticks wide, lead >= 12 h and (yb, ya) does
    not change. Reported: how many runs, their span in hours, the perp's range during the run in rung spacings."""
    by_ev = defaultdict(list)
    for o in S.obs:
        by_ev[o["ev"]].append(o)
    maxgap = 4200 if S.name == "hist" else 2400
    runs = []
    for ev, os_ in by_ev.items():
        os_.sort(key=lambda o: o["ts"])
        cur = []
        for o in os_:
            ok = o["lead"] >= 12 and o["w"] >= 4
            if cur and ok and o["rid"] == cur[-1]["rid"] and (o["yb"], o["ya"]) == (cur[-1]["yb"], cur[-1]["ya"]) \
                    and o["ts"] - cur[-1]["ts"] <= maxgap:
                cur.append(o)
                continue
            if len(cur) >= 2:
                runs.append(cur)
            cur = [o] if ok else []
        if len(cur) >= 2:
            runs.append(cur)
    out.append("")
    out.append(f"[{S.name}] runs of the nearest rung 4+ ticks wide with (yb, ya) unchanged over >= 2 consecutive frames, lead >= 12 h")
    nw = sum(1 for o in S.obs if o["lead"] >= 12 and o["w"] >= 4)
    out.append(f"  nearest-rung 4+ wide frames at lead>=12: {nw}; runs: {len(runs)}; frames inside runs: {sum(len(r) for r in runs)}")
    for ser in SERIES:
        rs = [r for r in runs if r[0]["ser"] == ser]
        if not rs:
            out.append(f"  {ser}: no runs")
            continue
        hrs = sorted((r[-1]["ts"] - r[0]["ts"]) / 3600.0 for r in rs)
        out.append(f"  {ser}: runs {len(rs)}, events {len({r[0]['ev'] for r in rs})}, median span {pct(hrs, .5):.1f} h, "
                   f"p90 {pct(hrs, .9):.1f} h, max {hrs[-1]:.1f} h")
        for r in sorted(rs, key=lambda r: -(r[-1]["ts"] - r[0]["ts"]))[:5]:
            ev = r[0]["ev"]
            sp = S.spacing(ev)
            ps = [S.perp[ser].get(o["ts"]) for o in r]
            ps = [p for p in ps if p is not None]
            rng_sp = (max(ps) - min(ps)) / sp if ps and sp else None
            out.append(f"     {ev[-14:]} {fts(r[0]['ts'])} -> {fts(r[-1]['ts'])} ({(r[-1]['ts'] - r[0]['ts']) / 3600:.1f} h, {len(r)} frames) "
                       f"rung {r[0]['rid'][-8:]} yb/ya {r[0]['yb']:.2f}/{r[0]['ya']:.2f}, perp range {fnum(rng_sp, 2)} spacings (sp={sp})")
    return runs


def anchor_table(S, out):
    out.append("")
    out.append(f"[{S.name}] (yb, ya) of the nearest rung in 4+ tick frames at lead >= 12 h: widths and the 6 most common pairs")
    for ser in SERIES:
        sel = [o for o in S.obs if o["ser"] == ser and o["lead"] >= 12 and o["w"] >= 4]
        if not sel:
            out.append(f"  {ser}: none")
            continue
        c = Counter((o["yb"], o["ya"]) for o in sel)
        wc = Counter(o["w"] for o in sel)
        out.append(f"  {ser}: n={len(sel)} widths {dict(sorted(wc.items()))} (exactly 4: {100.0 * wc.get(4, 0) / len(sel):.1f}%); top pairs " +
                   ", ".join(f"{a:.2f}/{b:.2f}:{n}" for (a, b), n in c.most_common(6)))


# ------------------------------------------------------------------------------------------- (3) realised cost
def cost_table(S, outcomes, out):
    out.append("")
    out.append(f"[{S.name}] |change| of the nearest rung's yes mid after a 4+ tick frame at lead >= 12 h (cents). The half spread to the "
               "mid is 2 ticks = 2c; P8-05 quotes one tick inside the bid, so its edge to the mid is 1c at a 4-tick spread. "
               "'gate' = P8-05 perp condition (hist: candle proxy, frames from 11-27 only).")
    out.append(f"{'series':10s} {'gate':8s} {'horizon':14s} {'n':>5s} {'events':>6s} {'median c':>9s} {'p90 c':>7s} {'mean c':>7s} "
               f"{'>2c %':>6s} {'>1c %':>6s}  note")
    tol = 0.0 if S.name == "hist" else 600.0
    for ser in SERIES:
        for gname in ("gate", "ungated"):
            base = [o for o in S.obs if o["ser"] == ser and o["lead"] >= 12 and o["w"] >= 4 and (gname == "ungated" or o.get("gate"))]
            for hname, kind in (("next 1 h", 3600), ("next 3 h", 10800), ("to last quote", "last"), ("to settlement", "settle")):
                vals, evs, lastlead = [], set(), []
                miss = 0
                for o in base:
                    r = S.rung[o["rid"]]
                    if kind in (3600, 10800):
                        t1, q1 = S.qat(o["rid"], o["ts"] + kind, tol)
                        if q1 is None:
                            miss += 1
                            continue
                        vals.append(abs((q1[0] + q1[1]) / 2 - o["mid"]) * 100)
                    elif kind == "last":
                        ts_ = [t for t in r["q"] if t < r["close"]]
                        if not ts_:
                            miss += 1
                            continue
                        t1 = max(ts_)
                        q1 = r["q"][t1]
                        vals.append(abs((q1[0] + q1[1]) / 2 - o["mid"]) * 100)
                        lastlead.append((r["close"] - t1) / 3600.0)
                    else:
                        oc = outcomes.get(o["rid"])
                        if oc is None or oc[0] is None:
                            miss += 1
                            continue
                        vals.append(abs(oc[0] - o["mid"]) * 100)
                    evs.add(o["ev"])
                if not vals:
                    out.append(f"{ser:10s} {gname:8s} {hname:14s} {0:5d} {0:6d}  (no data; {miss} of {len(base)} frames without the later value)")
                    continue
                note = []
                if len(evs) < MIN_EVENTS:
                    note.append("uninformative (<10 events)")
                if miss:
                    note.append(f"{miss} of {len(base)} frames lack the later value")
                if lastlead:
                    note.append(f"median lead of last quote {pct(lastlead, .5):.1f} h")
                out.append(f"{ser:10s} {gname:8s} {hname:14s} {len(vals):5d} {len(evs):6d} {pct(vals, .5):9.1f} {pct(vals, .9):7.1f} "
                           f"{sum(vals) / len(vals):7.1f} {100.0 * sum(1 for v in vals if v > 2.0 + 1e-9) / len(vals):6.1f} "
                           f"{100.0 * sum(1 for v in vals if v > 1.0 + 1e-9) / len(vals):6.1f}  " + "; ".join(note))


# ------------------------------------------------------------------------------------------- main
def main():
    out = []
    P = out.append
    P("P8 gold/silver daily ladders: share of frames with the nearest-to-the-money rung >= 4 ticks wide")
    P("research/notes/p8-gold-silver-wide-share-2026-12-26.py (read-only on data/)")
    rec, hist, tp, cp, cs = load()
    outcomes = panel.outcomes(DATA)
    rng = random.Random(8)
    P(f"perp contract size cs: {cs}")
    for S in (rec, hist):
        P(f"[{S.name}] frames {len(S.fts)} ({fts(S.fts[0])} .. {fts(S.fts[-1])}), obs (frame x event) {len(S.obs)}, "
          f"events {len({o['ev'] for o in S.obs})}: " +
          ", ".join(f"{ser} {len({o['ev'] for o in S.obs if o['ser'] == ser})}" for ser in SERIES))
        gaps = Counter(int(round((b - a) / 60)) for a, b in zip(S.fts, S.fts[1:]))
        P(f"[{S.name}] minutes between frames (most common): " + ", ".join(f"{k}:{v}" for k, v in gaps.most_common(6)))
    ties = sum(1 for o in rec.obs + hist.obs if o["tie"] and o["lead"] >= 12)
    P(f"nearest-rung ties (two rungs equally close to 0.50) at lead>=12h: {ties} of {sum(1 for o in rec.obs + hist.obs if o['lead'] >= 12)} obs")
    few = Counter(o["src"] for o in rec.obs + hist.obs if o["lead"] >= 12 and o["nr"] <= 3)
    P(f"obs at lead>=12h with <=3 two-sided rungs in the event: {dict(few)}")

    P("")
    P("PERP STATE at the frames (lead >= 12 h obs, counts of (frame, event) observations)")
    for S in (rec, hist):
        for ser in SERIES:
            c = Counter(o["pst"] for o in S.obs if o["ser"] == ser and o["lead"] >= 12)
            ch = Counter(o["gate"] for o in S.obs if o["ser"] == ser and o["lead"] >= 12)
            P(f"  {S.name:4s} {ser:10s} states {dict(c)}  gate(shut or flat+5-row hold; hist = candle proxy flat/shut) {dict(ch)}")
    hs = [o for o in hist.obs if o["lead"] >= 12]
    first_ok = min((o["ts"] for o in hs if o["pst"] != "unknown"), default=None)
    P(f"  hist: first frame with a candle-proxy state {fts(first_ok) if first_ok else '-'}; hist events with lead>=12h obs "
      f"{len({o['ev'] for o in hs})}, of them with a proxy state at some frame {len({o['ev'] for o in hs if o['pst'] != 'unknown'})}")

    P("")
    P("PROXY CHECK: tape rule (P8-05, without the hold) vs hourly-candle proxy at the same hour ends, recorded stretch")
    for ser, perp in SERIES.items():
        T = math.ceil((rec.fts[0] + 25 * 3600) / 3600) * 3600
        conf = Counter()
        while T <= rec.fts[-1]:
            j = bisect.bisect_right(tp[perp].tss, T) - 1
            if j >= 0 and T - tp[perp].tss[j] <= 300:
                conf[(tape_state_at(tp[perp].mt, tp[perp].tss, j, True), cp[perp].state(T))] += 1
            T += 3600
        n = sum(conf.values())
        agree = sum(v for (a, b), v in conf.items() if a == b)
        both = {k: v for k, v in conf.items() if k[0] in ("flat", "moving") and k[1] in ("flat", "moving")}
        nb = sum(both.values())
        ab = sum(v for (a, b), v in both.items() if a == b)
        P(f"  {perp}: hours {n}, states agree {100.0 * agree / n:.1f}% (flat/moving both known: {nb}, agree {100.0 * ab / max(nb, 1):.1f}%); "
          f"(tape, proxy) counts {dict(conf)}")

    rec60 = [o for o in rec.obs if (o["ts"] % 3600) < 1800]
    share_table("(1) SHARE OF (frame, event) OBSERVATIONS WHOSE NEAREST RUNG IS >= 4 TICKS WIDE",
                [("rec", rec.obs), ("hist", hist.obs)], ["ungated", "known", "gate", "flat"], out, rng)
    month_table(rec, hist, out)
    share_table("(1b) recorded, hourly subsample only (frames in the first half of the hour)", [("rec60", rec60)],
                ["ungated", "gate"], out, rng)
    share_table("(1c) recorded, perp 'flat' WITHOUT the 5-row hold (sensitivity)", [("rec", rec.obs)], ["flat_nohold"], out, rng)
    share_table("(1d) width >= 5 ticks (the 'almost all exactly 4' check)", [("rec", rec.obs), ("hist", hist.obs)],
                ["ungated", "gate"], out, rng, minw=5)

    P("")
    P("RECORDED per-event detail (nearest rung): frames / wide frames at lead >= 12 h, gated, >= 24 h, widths seen")
    for ser in SERIES:
        for ev in sorted({o["ev"] for o in rec.obs if o["ser"] == ser}):
            sel = [o for o in rec.obs if o["ev"] == ev and o["lead"] >= 12]
            g = [o for o in sel if o["gate"]]
            P(f"  {ev}: lead>=12 frames {len(sel)} wide {sum(1 for o in sel if o['w'] >= 4)}; gated {len(g)} wide {sum(1 for o in g if o['w'] >= 4)}; "
              f"lead>=24 frames {sum(1 for o in sel if o['lead'] >= 24)} wide {sum(1 for o in sel if o['lead'] >= 24 and o['w'] >= 4)}; "
              f"widths {dict(sorted(Counter(o['w'] for o in sel).items()))}")

    P("")
    P("(2) FIXED INCUMBENT QUOTE OR MOVING MARKET")
    for S in (hist, rec):
        anchor_table(S, out)
    for S in (hist, rec):
        fixed_quote_tables(S, out)
        run_lengths(S, out)

    P("")
    P("(3) REALISED COST OF BEING WRONG")
    for S in (hist, rec):
        cost_table(S, outcomes, out)
    P("")
    P("end")
    print("\n".join(out))


if __name__ == "__main__":
    main()
