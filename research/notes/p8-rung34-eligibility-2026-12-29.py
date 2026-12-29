"""P8 rung 3-4 book: would it quote, and could any flow fill it?  (measurement only, no bot)  2026-12-29.

READ-ONLY.  Ledger frames come only through `from engine import panel` (panel.frames: the 30-minute FULL frames, recorded
ladder frames from 2026-12-19; NOT fine frames for the ladder statistics).  The perp state needs a 2-minute perp tape; the
only reads outside `engine.panel` are data/meta/perp_tape.json (the live 24 h tape, named by the task) and the perps that
panel.frames(fine=True) carries on its near-close frames (see PERP STATE below).  No network, no writes, no Kalshi tools.
Run from anywhere:  python3 -I research/notes/p8-rung34-eligibility-2026-12-29.py > research/notes/p8-rung34-eligibility-2026-12-29.out.txt

Rules copied from strategies/p8_flow/p8_fastclock_flat_maker.py (nothing tuned):
  series->perp: KXGOLDD KXGOLDPERP, KXWTI KXWTIFUTURE, KXBRENTD KXBRENTFUTURE, KXSILVERD KXSILVERPERP,
                KXCOPPERD KXCOPPERPERP, KXNATGASD KXHHGASFUTURE
  rung filter (all must hold at frame ts): yb, ya, nb present; close - ts > 12 h; round((ya-yb)/tick) >= 4; 0.05 <= mid <= 0.95
  rank: eligible rungs of one event sorted by |mid-0.5| (stable, frame order breaks ties); ranks 1-2 = P8-05's book (lst[:2]),
        3-4 = proposed book (lst[2:4]), 5+ = the rest.
  perp_state: not open -> shut; else tape rows of the last 24 h (mid = (bid+ask)/2), v>0, n=5 rows (10 min), moves
        |log(h[i]/h[i-5])| > 1e-9, thr = sorted[min(len-1, int(0.667*len))], flat iff latest move < max(thr, 1e-9);
        needs >= 120 rows ("unknown" otherwise); quote needs: flat held 5 consecutive rows or shut, and not inside
        20:00Z-23:30Z (reopen_h 3 before 23:00Z, 0.5 after).
"""
import sys, os, json, math, bisect, collections, statistics as st, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from pathlib import Path
from engine import panel

DATA = Path(ROOT) / "data"
UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 19, tzinfo=UTC).timestamp()
SERIES = {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE",
          "KXSILVERD": "KXSILVERPERP", "KXCOPPERD": "KXCOPPERPERP", "KXNATGASD": "KXHHGASFUTURE"}
MIN_TICKS, P_LO, P_HI, MIN_H = 4, 0.05, 0.95, 12.0
FLAT_ROWS, FLAT_Q, MIN_TAPE, FLAT_HOLD = 5, 0.667, 120, 5
REOPEN_H, REOPEN_AFTER, REOPEN_UTC = 3.0, 0.5, 23.0
LOTS, LADDER_CAP, MAX_ORDERS = 10, 50.0, 24
MAX_GAP_S = 3600.0          # an interval between two full frames longer than this is not a flow interval (largest seen ~2800 s)
DENSE_S = 900.0             # a 5-row move spanning more than this is not a 10-minute move (sparse stretch of the stitched tape)
GROUPS = ("R12", "R34", "R5+")
GNAME = {"R12": "rank 1-2 (P8-05 book)", "R34": "rank 3-4 (proposed)", "R5+": "rank 5+"}


def day(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%d")


def hm(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%MZ")


def grp(r):
    return "R12" if r < 2 else ("R34" if r < 4 else "R5+")


def med(x):
    return st.median(x) if x else float("nan")


def mean(x):
    return sum(x) / len(x) if x else float("nan")


def f(x, nd=2):
    return "  n/a" if x != x else f"{x:.{nd}f}"


def pct(a, b):
    return "  n/a" if not b else f"{100.0 * a / b:.0f}%"


def mid_of(q):
    b, a = q.get("bid"), q.get("ask")
    if b and a:
        return (b + a) / 2.0
    return q.get("mark") or q.get("last") or q.get("ref")


# --------------------------------------------------------------------------------------------- PERP TAPE (stitched)
class Tape:
    """Per perp: sorted ts and mid. Rows come from the frame stream (panel.frames(fine=True): every frame that carries the perps,
    full frames every 30 min, near-close frames every ~2 min from 2026-12-27) and from data/meta/perp_tape.json (the engine's
    own 2-minute tape of the last 24 h; it wins where both have the tick). A json row enters only when the stream has
    reached its ts, so nothing newer than the frame being judged is ever used."""
    def __init__(self, js):
        self.ts = collections.defaultdict(list)
        self.mid = collections.defaultdict(list)
        self.js = {}
        for t, rows in js.items():
            if t.startswith("_"):
                continue
            rr = []
            for r in rows:
                m = mid_of({"bid": r[1], "ask": r[2], "last": r[3], "ref": r[4]})
                if m:
                    rr.append((float(r[0]), m))
            rr.sort()
            self.js[t] = [rr, 0]

    def add(self, t, ts, m, prefer=False):
        T, M = self.ts[t], self.mid[t]
        i = bisect.bisect_left(T, ts - 5.0)
        if i < len(T) and abs(T[i] - ts) <= 5.0:
            if prefer:
                M[i] = m
            return
        j = bisect.bisect_left(T, ts)
        T.insert(j, ts)
        M.insert(j, m)

    def feed_json(self, upto):
        for t, pr in self.js.items():
            rr, k = pr
            while k < len(rr) and rr[k][0] <= upto:
                self.add(t, rr[k][0], rr[k][1], prefer=True)
                k += 1
            pr[1] = k

    def state_at(self, t, j):
        """Bot's flat test on row j of perp t using rows of the 24 h up to and including j. -> ('flat'|'moving'|'unknown', n_valid)"""
        T, M = self.ts[t], self.mid[t]
        s = bisect.bisect_left(T, T[j] - 86400.0)
        tt, hv = [], []
        for i in range(s, j + 1):
            if M[i] and M[i] > 0:
                tt.append(T[i])
                hv.append(M[i])
        n = FLAT_ROWS
        if len(hv) < n + 1:
            return "unknown", 0
        mv, valid = [], 0
        for i in range(n, len(hv)):
            if tt[i] - tt[i - n] <= DENSE_S:
                valid += 1
                x = abs(math.log(hv[i] / hv[i - n]))
                if x > 1e-9:
                    mv.append(x)
        if valid < MIN_TAPE or tt[-1] - tt[-1 - n] > DENSE_S:
            return "unknown", valid
        mv = sorted(mv) or [1e-9]
        thr = mv[min(len(mv) - 1, int(FLAT_Q * len(mv)))]
        last = abs(math.log(hv[-1] / hv[-1 - n]))
        return ("flat" if last < max(thr, 1e-9) else "moving"), valid

    def gate(self, t, ts, is_open):
        """-> (state, hold5, valid_rows) for the frame at ts. state in shut/flat/moving/unknown."""
        if is_open is None:
            return "unknown", False, 0
        if not is_open:
            return "shut", False, 0
        T = self.ts[t]
        j = bisect.bisect_right(T, ts + 5.0) - 1
        if j < 0:
            return "unknown", False, 0
        s0, valid = self.state_at(t, j)
        if s0 != "flat":
            return s0, False, valid
        hold = True
        for k in range(1, FLAT_HOLD):
            if j - k < 0 or self.state_at(t, j - k)[0] != "flat":
                hold = False
                break
        return "flat", hold, valid


def near_reopen(ts):
    hh = (ts % 86400.0) / 3600.0
    return REOPEN_UTC - REOPEN_H <= hh < REOPEN_UTC + REOPEN_AFTER


# --------------------------------------------------------------------------------------------- PASS OVER THE LEDGER
jt = json.load(open(DATA / "meta" / "perp_tape.json"))
tape = Tape(jt)
perps_wanted = set(SERIES.values())

full_frames = 0
frame_log = []                       # (ts, ok)
obs = []                             # eligible rung observations: dict
ev_frames = collections.defaultdict(set)      # (ser, grp) -> set of frame ts
# per-frame gate and eligibility store for later sections
frame_info = []                      # dict per full frame: ts, gates{ser:(state,hold,valid,open)}, elig{ser:{event:[(rank, rec)]}}
prev = None                          # previous full frame: ts, elig_by_id {id: (ser, grp, event, rec)}, vol by id
flow_cells = collections.defaultdict(lambda: [0, 0, 0.0, 0])       # (ser, grp, id, day) -> [intervals, steps, contracts, proxy_hits]
flow_ev = collections.defaultdict(lambda: [0, 0, 0.0])             # (ser, grp, event, day) -> [intervals, steps, contracts]
flow_stats = collections.Counter()
flow_gate = collections.defaultdict(lambda: [0, 0, 0.0])           # (grp, gate class at the earlier frame) -> [intervals, steps, contracts]
ev_close = {}
na_missing = collections.Counter()

for fr, src in panel.frames(DATA, start=T0, fine=True, with_source=True):
    ts = fr["ts"]
    ps = fr.get("perps") or {}
    for pid, q in ps.items():
        t = pid[2:] if pid.startswith("P:") else pid
        m = mid_of(q)
        if m:
            tape.add(t, ts, m)
    if fr.get("fine"):
        continue
    full_frames += 1
    tape.feed_json(ts)
    gates = {}
    for ser, perp in SERIES.items():
        q = ps.get("P:" + perp)
        is_open = None if q is None else bool(q.get("open"))
        gates[ser] = tape.gate(perp, ts, is_open) + (is_open,)
    elig = {s: collections.OrderedDict() for s in SERIES}
    for m in fr["markets"]:
        ser = m.get("series")
        if ser not in SERIES or m.get("status", "active") != "active":
            continue
        yb, ya, nb, cl = m.get("yb"), m.get("ya"), m.get("nb"), m.get("close")
        if yb is None or ya is None or nb is None or not cl or (cl - ts) <= MIN_H * 3600.0:
            continue
        tk = float(m.get("tick") or 0.01)
        mid = (yb + ya) / 2.0
        if round((ya - yb) / tk) < MIN_TICKS or not (P_LO <= mid <= P_HI):
            continue
        elig[ser].setdefault(m["event"], []).append(m)
    cur = {}
    for ser, evs in elig.items():
        for ev, lst in evs.items():
            lst.sort(key=lambda m: abs((m["yb"] + m["ya"]) / 2.0 - 0.5))
            for r, m in enumerate(lst):
                g = grp(r)
                ev_frames[(ser, g)].add(ts)
                tk = float(m.get("tick") or 0.01)
                if m.get("na") is None:
                    na_missing[g] += 1
                obs.append({"ts": ts, "ser": ser, "g": g, "r": r + 1, "ev": ev, "id": m["id"], "close": m["close"],
                            "sp": round((m["ya"] - m["yb"]) / tk), "ybs": m.get("ybs") or 0.0, "nbs": m.get("yas") or 0.0,
                            "mid": (m["yb"] + m["ya"]) / 2.0})
                cur[m["id"]] = (ser, g, ev, m)
                ev_close[ev] = day(m["close"])
    frame_info.append({"ts": ts, "gates": gates, "elig": elig})
    # flow: markets eligible at the PREVIOUS full frame, volume step to this frame
    if prev is not None:
        dtt = ts - prev["ts"]
        if dtt > MAX_GAP_S:
            flow_stats["intervals_skipped_gap"] += len(prev["elig"])
        else:
            now_by_id = {m["id"]: m for m in fr["markets"] if m.get("series") in SERIES}
            d0 = day(prev["ts"])
            for mid_, (ser, g, ev, pm) in prev["elig"].items():
                gs = prev["gates"][ser]
                cls = ("unknown" if gs[0] == "unknown" else
                       "quote" if ((not near_reopen(prev["ts"])) and (gs[0] == "shut" or (gs[0] == "flat" and gs[1]))) else "no-quote")
                gcell = flow_gate[(g, cls)]
                nm = now_by_id.get(mid_)
                v0, v1 = pm.get("vol"), (nm or {}).get("vol")
                if nm is None or v0 is None or v1 is None:
                    flow_stats["intervals_no_record_or_vol"] += 1
                    continue
                dv = v1 - v0
                cell = flow_cells[(ser, g, mid_, d0)]
                ecell = flow_ev[(ser, g, ev, d0)]
                cell[0] += 1
                ecell[0] += 1
                gcell[0] += 1
                flow_stats["intervals"] += 1
                if dv > 1e-9:
                    cell[1] += 1
                    cell[2] += dv
                    ecell[1] += 1
                    ecell[2] += dv
                    gcell[1] += 1
                    gcell[2] += dv
                    # crude proxy: the last print at t is at or through the price a bot quoting one tick inside would have rested at
                    tk = float(pm.get("tick") or 0.01)
                    last = nm.get("last")
                    if last is not None and (last <= pm["yb"] + tk + 1e-9 or last >= pm["ya"] - tk - 1e-9):
                        cell[3] += 1
                elif dv < -1e-9:
                    flow_stats["negative_vol_steps"] += 1
    prev = {"ts": ts, "elig": cur, "gates": gates}

print("P8 rung 3-4 eligibility, 2026-12-29  (measurement only; paper fund; no bot, no orders)")
print(f"full frames read: {full_frames}  from {hm(frame_info[0]['ts'])} to {hm(frame_info[-1]['ts'])}; days "
      + ", ".join(f"{d}:{n}" for d, n in sorted(collections.Counter(day(x['ts']) for x in frame_info).items())))
print("recorded ladder frames start 2026-12-19 23:36Z (one frame that day); 12-29 is partial (to 08:26Z). Nothing here is a significance test.")
print(f"eligible rung-frame observations: {len(obs)};  rungs with na missing (bot does not need it): {dict(na_missing)}")

# --------------------------------------------------------------------------------------------- (a)
print("\n=== (a) ELIGIBLE FRAMES, EVENTS, CLOSE DAYS by series and rank group ===")
print("frames = full 30-min frames with >=1 eligible rung of that rank group (of %d); events = distinct ladder events; close days = distinct UTC dates of the close" % full_frames)
print(f"{'series':10s} {'group':22s} {'frames':>7s} {'events':>7s} {'closeD':>7s} {'rungs':>6s}")
tot = {}
for ser in list(SERIES) + ["ALL"]:
    for g in GROUPS:
        o = [x for x in obs if (ser == "ALL" or x["ser"] == ser) and x["g"] == g]
        fs = {x["ts"] for x in o}
        evs = {x["ev"] for x in o}
        cds = {day(x["close"]) for x in o}
        rungs = {x["id"] for x in o}
        tot[(ser, g)] = (len(fs), len(evs), len(cds))
        print(f"{ser:10s} {GNAME[g]:22s} {len(fs):7d} {len(evs):7d} {len(cds):7d} {len(rungs):6d}")

for g in GROUPS:
    print(f"  close days (UTC date of close) with an eligible {g} rung: " + ", ".join(sorted({day(x['close']) for x in obs if x['g'] == g})))
print("\nEligible events per frame day (events with >=1 eligible rung of the group at >=1 full frame that UTC day; NOT perp-gated).")
days = sorted({day(x["ts"]) for x in obs})
print(f"{'day':11s} " + " ".join(f"{g:>5s}" for g in GROUPS) + "   by series for R34: " + " ".join(f"{s[2:7]:>6s}" for s in SERIES))
perday = {g: {} for g in GROUPS}
for d in days:
    row = []
    for g in GROUPS:
        row.append(len({x["ev"] for x in obs if x["g"] == g and day(x["ts"]) == d}))
        perday[g][d] = row[-1]
    bs = [len({x["ev"] for x in obs if x["g"] == "R34" and x["ser"] == s and day(x["ts"]) == d}) for s in SERIES]
    print(f"{d:11s} " + " ".join(f"{n:5d}" for n in row) + "                      " + " ".join(f"{n:6d}" for n in bs))
fulld = [d for d in days if d not in ("2026-12-19", "2026-12-29")]
for g in GROUPS:
    v = [perday[g].get(d, 0) for d in fulld]
    print(f"  {g}: full days {fulld[0]}..{fulld[-1]} (n={len(fulld)}): mean {mean(v):.1f}, median {med(v):.0f}, min {min(v)}, max {max(v)} events/day")

print("\nSimultaneous count: at each full frame, number of events per series with >=1 eligible rung of rank 3-4, and of rank 1-2.")
for ser in SERIES:
    c34 = [sum(1 for ev, l in fi["elig"][ser].items() if len(l) >= 3) for fi in frame_info]
    c12 = [sum(1 for ev, l in fi["elig"][ser].items() if len(l) >= 1) for fi in frame_info]
    e5 = [max([len(l) for l in fi["elig"][ser].values()] or [0]) for fi in frame_info]
    print(f"  {ser:10s} events/frame with a rank-3+ rung: mean {mean(c34):.2f} max {max(c34)};  with any eligible rung: mean {mean(c12):.2f} max {max(c12)};  max eligible rungs in one event: {max(e5)}")

# --------------------------------------------------------------------------------------------- (b)
print("\n=== (b) WHAT THE BOOKS LOOK LIKE (pooled over rung-frames of the group; not independent: nested rungs, adjacent frames) ===")
print("size on the best NO bid is the record's `nbs`, which the adapter sets equal to `yas` (a NO bid at nb is a YES ask at 1-nb)")
print(f"{'series':10s} {'group':22s} {'n obs':>6s} {'spread med':>10s} {'ybs med':>9s} {'nbs med':>9s} {'mid med':>8s} {'mid p10':>8s} {'mid p90':>8s}")
for ser in list(SERIES) + ["ALL"]:
    for g in GROUPS:
        o = [x for x in obs if (ser == "ALL" or x["ser"] == ser) and x["g"] == g]
        if not o:
            print(f"{ser:10s} {GNAME[g]:22s} {0:6d}")
            continue
        mids = sorted(x["mid"] for x in o)
        print(f"{ser:10s} {GNAME[g]:22s} {len(o):6d} {med([x['sp'] for x in o]):10.1f} {med([x['ybs'] for x in o]):9.1f} "
              f"{med([x['nbs'] for x in o]):9.1f} {med(mids):8.2f} {mids[int(0.1 * len(mids))]:8.2f} {mids[min(len(mids) - 1, int(0.9 * len(mids)))]:8.2f}")
print("depth displayed at the best bid (a quote one tick INSIDE it puts us first at a new price level, so this is the depth BEHIND us, not a queue ahead of us)")
for g in GROUPS:
    o = [x for x in obs if x["g"] == g]
    print(f"  {GNAME[g]:22s} exactly ~500: {pct(sum(1 for x in o if round(x['ybs']) == 500), len(o))}  ybs>=10: {pct(sum(1 for x in o if x['ybs'] >= 10), len(o))}  nbs>=10: {pct(sum(1 for x in o if x['nbs'] >= 10), len(o))}  "
          f"ybs>=100: {pct(sum(1 for x in o if x['ybs'] >= 100), len(o))}  nbs>=100: {pct(sum(1 for x in o if x['nbs'] >= 100), len(o))}")

# --------------------------------------------------------------------------------------------- (c)
print("\n=== (c) FLOW: volume steps between consecutive full frames, for markets eligible at the PREVIOUS frame ===")
print(f"intervals used {flow_stats['intervals']} (gap > {MAX_GAP_S:.0f}s skipped: {flow_stats['intervals_skipped_gap']}; market or vol absent at the next frame: "
      f"{flow_stats['intervals_no_record_or_vol']}; negative vol steps ignored: {flow_stats['negative_vol_steps']})")
print("cell = one rung x one UTC day (of the earlier frame) x the rank group it held at the earlier frame; a step = vol(t) - vol(t-1) > 0 over one ~30 min interval;")
print("contracts = sum of the positive vol steps. A rung that drifts between groups in a day is one cell per group (cells are NOT independent).")
print(f"{'series':10s} {'group':22s} {'cells':>6s} {'rungs':>6s} {'ints/cell':>9s} {'steps med':>9s} {'steps mean':>10s} {'zero-vol':>8s} {'ctr med':>8s} {'ctr mean':>9s} {'ctr total':>10s} {'steps/100int':>12s} {'ctr/100int':>10s}")
for ser in list(SERIES) + ["ALL"]:
    for g in GROUPS:
        cells = [v for k, v in flow_cells.items() if (ser == "ALL" or k[0] == ser) and k[1] == g]
        if not cells:
            print(f"{ser:10s} {GNAME[g]:22s} {0:6d}")
            continue
        rungs = {k[2] for k in flow_cells if (ser == "ALL" or k[0] == ser) and k[1] == g}
        ints = sum(c[0] for c in cells)
        steps = [c[1] for c in cells]
        ctr = [c[2] for c in cells]
        print(f"{ser:10s} {GNAME[g]:22s} {len(cells):6d} {len(rungs):6d} {med([c[0] for c in cells]):9.1f} {med(steps):9.1f} {mean(steps):10.2f} "
              f"{pct(sum(1 for s in steps if s == 0), len(steps)):>8s} {med(ctr):8.1f} {mean(ctr):9.1f} {sum(ctr):10.0f} {100.0 * sum(steps) / ints:12.1f} {100.0 * sum(ctr) / ints:10.0f}")

print("\nSame, but cells with at least 8 eligible intervals (>= ~4 h of eligibility) only: guards against a rung that was eligible for 1-2 frames")
print(f"{'group':22s} {'cells':>6s} {'steps med':>9s} {'steps mean':>10s} {'zero-vol':>8s} {'ctr med':>8s} {'ctr mean':>9s}")
for g in GROUPS:
    cells = [v for k, v in flow_cells.items() if k[1] == g and v[0] >= 8]
    steps = [c[1] for c in cells]
    ctr = [c[2] for c in cells]
    print(f"{GNAME[g]:22s} {len(cells):6d} {med(steps):9.1f} {mean(steps):10.2f} {pct(sum(1 for s in steps if s == 0), len(steps)):>8s} {med(ctr):8.1f} {mean(ctr):9.1f}")

print("\nEvent-day level (nested rungs of one event are one bet): cell = event x UTC day x rank group; steps and contracts summed over its rungs.")
print(f"{'group':22s} {'event-days':>10s} {'events':>7s} {'closeD':>7s} {'steps med':>9s} {'steps mean':>10s} {'zero-vol':>8s} {'ctr med':>8s} {'ctr mean':>9s}")
for g in GROUPS:
    ks = [(k, v) for k, v in flow_ev.items() if k[1] == g]
    steps = [v[1] for k, v in ks]
    ctr = [v[2] for k, v in ks]
    evs = {k[2] for k, v in ks}
    print(f"{GNAME[g]:22s} {len(ks):10d} {len(evs):7d} {len({ev_close[e] for e in evs}):7d} {med(steps):9.1f} {mean(steps):10.2f} "
          f"{pct(sum(1 for s in steps if s == 0), len(steps)):>8s} {med(ctr):8.1f} {mean(ctr):9.1f}")

print("\nSame pooled flow split by the perp gate at the EARLIER frame (quote = flat held 5 rows or shut, outside 20:00-23:30Z; unknown = tape too short; no-quote = moving or in the reopen window):")
print(f"{'group':22s} {'gate':9s} {'intervals':>9s} {'steps/100int':>12s} {'ctr/100int':>10s}")
for g in GROUPS:
    for cls in ("quote", "no-quote", "unknown"):
        v = flow_gate.get((g, cls), [0, 0, 0.0])
        print(f"{GNAME[g]:22s} {cls:9s} {v[0]:9d} {100.0 * v[1] / v[0] if v[0] else float('nan'):12.1f} {100.0 * v[2] / v[0] if v[0] else float('nan'):10.0f}")

print("\nCrude fill proxy: of the positive volume steps, the share where the frame's `last` print sits at or through the price a bot one tick inside would rest at")
print("(YES bid at yb+tick: last <= yb+tick; NO bid at nb+tick: last >= ya-tick). One print per 30 minutes, so this is a lower bound on touches, not a fill count.")
for g in GROUPS:
    cs = [v for k, v in flow_cells.items() if k[1] == g]
    s, h = sum(c[1] for c in cs), sum(c[3] for c in cs)
    print(f"  {GNAME[g]:22s} steps {s:5d}  proxy hits {h:5d}  = {pct(h, s)}")

# --------------------------------------------------------------------------------------------- (d)
print("\n=== (d) PERP STATE at eligible frames (the bot's definition on a STITCHED approximation of its tape) ===")
print("tape used: rows of every frame in panel.frames(fine=True) that carries the perps (full frames each 30 min; near-close frames each ~2 min,")
print("  recorded from 2026-12-27 02:00Z, dense from 2026-12-28 00:00Z) + data/meta/perp_tape.json (2-min tape, 24 h to 2026-12-29 ~08:05Z; wins where both have the tick).")
print("  mid = (bid+ask)/2 (the engine's own _mid). A json row enters only once the stream reaches its ts (no look-ahead).")
print(f"  differences from the live tape: (1) the live bot always had 24 h of 2-min rows; before 2026-12-28 the stitched tape has few or no 2-min rows, so the state is 'unknown' there, not 'moving';")
print(f"  (2) a 5-row move spanning more than {DENSE_S:.0f} s is dropped (sparse stretches: gaps in the near-close frames), and >= {MIN_TAPE} such dense rows are required (the bot's min_tape on the dense rows);")
print("  (3) the 5-row hold (flat_hold) re-evaluates each of the last 5 rows with its own trailing 24 h, assuming the perp was open then; (4) 'open' is read from the full frame's perp record;")
print("  (5) frames are 30 min apart, the bot acts every 2 min: this is the share AT the 30-min frames, not time-weighted.")
print("  state 'unknown' = not enough dense tape (counted in the denominator and shown). quote = (flat with 5-row hold, or shut) and outside 20:00-23:30Z.")
rows_by = collections.defaultdict(collections.Counter)
tapedays = collections.defaultdict(collections.Counter)
for fi in frame_info:
    for ser, (state, hold, valid, is_open) in fi["gates"].items():
        tapedays[day(fi["ts"])][state] += 1
print("State of the six perps at every full frame, by UTC day (counts of perp-frames; 6 per frame):")
print(f"{'day':11s} {'flat':>6s} {'shut':>6s} {'moving':>7s} {'unknown':>8s}")
for d in sorted(tapedays):
    c = tapedays[d]
    print(f"{d:11s} {c['flat']:6d} {c['shut']:6d} {c['moving']:7d} {c['unknown']:8d}")
gate_ok = {}
print(f"\n{'series':10s} {'group':22s} {'elig fr':>7s} {'flat':>6s} {'shut':>6s} {'moving':>7s} {'unknown':>8s} | {'flat|shut':>9s} {'quote':>6s}   (shares of ELIGIBLE frames; 'of known' = excluding unknown)")
for ser in list(SERIES) + ["ALL"]:
    for g in ("R12", "R34"):
        cnt = collections.Counter()
        tot_f = 0
        for fi in frame_info:
            sers = [s for s in SERIES if ser in ("ALL", s)]
            for s in sers:
                if any(x for x in fi["elig"][s].values() if len(x) > (0 if g == "R12" else 2)):
                    state, hold, valid, is_open = fi["gates"][s]
                    tot_f += 1
                    cnt[state] += 1
                    q = (not near_reopen(fi["ts"])) and (state == "shut" or (state == "flat" and hold))
                    cnt["quote"] += q
                    cnt["fs"] += state in ("flat", "shut")
        known = tot_f - cnt["unknown"]
        print(f"{ser:10s} {GNAME[g]:22s} {tot_f:7d} {pct(cnt['flat'], tot_f):>6s} {pct(cnt['shut'], tot_f):>6s} {pct(cnt['moving'], tot_f):>7s} {pct(cnt['unknown'], tot_f):>8s} | "
              f"{pct(cnt['fs'], tot_f):>9s} {pct(cnt['quote'], tot_f):>6s}   of known: flat|shut {pct(cnt['fs'], known)} quote {pct(cnt['quote'], known)} (n known {known})")
print("(each row counts (series, frame) pairs with >=1 eligible rung of the group; ALL pools the six series)")
print("Perp OPEN and state known only (the part that is not a shut-perp weekend/holiday): flat share and quote share (flat held 5 rows, outside the reopen window)")
for g in ("R12", "R34"):
    nopen = nflat = nhold = nq = 0
    for fi in frame_info:
        for s in SERIES:
            if any(x for x in fi["elig"][s].values() if len(x) > (0 if g == "R12" else 2)):
                state, hold, valid, is_open = fi["gates"][s]
                if is_open and state != "unknown":
                    nopen += 1
                    nflat += state == "flat"
                    nhold += state == "flat" and hold
                    nq += state == "flat" and hold and not near_reopen(fi["ts"])
    print(f"  {GNAME[g]:22s} open&known (series,frame) pairs {nopen}: flat {pct(nflat, nopen)}, flat held 5 rows {pct(nhold, nopen)}, quote {pct(nq, nopen)}")

# cross-check: stitched tape state vs the json tape alone on the last day
print("\nCross-check of the stitched approximation: the same test run on perp_tape.json ALONE (its own rows, no stream rows) at the last 12 full frames inside the json window")
jt0 = Tape(jt)
for t in jt0.js:
    rr = jt0.js[t][0]
    for a, b in rr:
        jt0.add(t, a, b)
agree = tot_c = 0
for fi in frame_info[-12:]:
    for ser, perp in SERIES.items():
        sj = jt0.gate(perp, fi["ts"], fi["gates"][ser][3])
        ss = fi["gates"][ser]
        if sj[0] != "unknown" and ss[0] != "unknown":
            tot_c += 1
            agree += (sj[0] == ss[0] and sj[1] == ss[1]) or (sj[0] == ss[0] == "shut")
print(f"  perp-frames where both are known: {tot_c}; identical state (and hold): {agree}  (the json alone has <24 h of rows before its end; the json holds up to 24 h, so the last frames match)")
last_ts = frame_info[-1]["ts"]
print("  last full frame states (stitched):", {s[2:7]: frame_info[-1]["gates"][s][0] for s in SERIES}, hm(last_ts))

# --------------------------------------------------------------------------------------------- (e)
print("\n=== (e) WHAT THE BOOK WOULD ACTUALLY QUOTE (the bot's gate, ladder cap and 24-order budget, empty inventory) ===")
print("Replicates on_tick's loop at each full frame: per series room = 50 contracts, 2*10 per rung, events in first-seen order, budget 24 wanted orders across series (two per rung).")
print("R12 = lst[:2], R34 = lst[2:4]. held = 0 (a real bot holds inventory and has less room). A series whose perp state is UNKNOWN (tape too short) is skipped and counted as unknown, so the")
print("'gated' counts below are LOWER BOUNDS on weekdays before 2026-12-28. Per UTC day: events with >=1 rung quoted at >=1 full frame; frames = (series, frame) pairs with an eligible rung of the group.")
qd = {g: collections.defaultdict(lambda: {"ev": set(), "nocap": set(), "unc": set(), "pairs": 0, "known": 0, "quoted": 0, "rungs": 0}) for g in ("R12", "R34")}
for fi in frame_info:
    d = day(fi["ts"])
    for g, (a, b) in (("R12", (0, 2)), ("R34", (2, 4))):
        nwant = 0
        for ser in SERIES:
            state, hold, valid, is_open = fi["gates"][ser]
            cell = qd[g][d]
            cands = [(ev, lst[a:b]) for ev, lst in fi["elig"][ser].items() if lst[a:b]]
            if not cands:
                continue
            cell["pairs"] += 1
            for ev, ms in cands:
                cell["unc"].add(ev)
            if state == "unknown":
                continue
            cell["known"] += 1
            if near_reopen(fi["ts"]) or state == "moving" or (state == "flat" and not hold):
                continue
            room = LADDER_CAP
            gotany = False
            for ev, ms in cands:
                for m in ms:
                    cell["nocap"].add(ev)
                    if 2 * LOTS > room or nwant + 2 > MAX_ORDERS:
                        continue
                    room -= 2 * LOTS
                    nwant += 2
                    cell["rungs"] += 1
                    cell["ev"].add(ev)
                    gotany = True
            cell["quoted"] += gotany
for g in ("R12", "R34"):
    print(f"  {GNAME[g]:22s}  day         events: eligible(any state) | quoted, gate+cap | quoted, gate only | (series,frame) pairs: eligible, state known, with >=1 rung quoted | rungs quoted")
    for d in sorted(qd[g]):
        c = qd[g][d]
        print(f"      {d}  {len(c['unc']):8d} {len(c['ev']):18d} {len(c['nocap']):18d}      {c['pairs']:8d} {c['known']:6d} {c['quoted']:6d}      {c['rungs']:6d}")
    fd = [d for d in sorted(qd[g]) if d not in ("2026-12-19", "2026-12-29")]
    print(f"      full days 12-20..12-28: events/day eligible mean {mean([len(qd[g][d]['unc']) for d in fd]):.1f}; quoted (gate+cap, lower bound) mean {mean([len(qd[g][d]['ev']) for d in fd]):.1f}; "
          f"on 2026-12-28 (state known all day) {len(qd[g]['2026-12-28']['ev'])} of {len(qd[g]['2026-12-28']['unc'])}")

# --------------------------------------------------------------------------------------------- summary
print("\n=== LOOKS TAKEN ===")
print("Parameters: all copied from the bot (4 ticks, 0.05-0.95, 12 h, 5 rows, 0.667, 120 rows, hold 5, lots 10, cap 50, budget 24); added by me: MAX_GAP_S 3600 (touches 0 intervals),")
print("  DENSE_S 900 (tape guard), the 8-interval cell sensitivity, the 24 h-only cross-check. No parameter was tuned on a result.")
print("Looks: groups R12/R34/R5+ (3) x 6 series + pool; (a) 1 table + per-day table; (b) 1 table + size shares; (c) 1 table, 1 sensitivity (>=8 intervals), 1 event-day table, 1 proxy; (d) 1 table + day table + cross-check; (e) 1 replication = about 14 tables, each printed once.")
print("Sample: 9 full recorded days (2026-12-20..28) + 12-29 to 08:26Z + one frame 12-19; ~20-30 events per series in total; frames are 30 min apart and not independent. Nothing here is a significance test.")
