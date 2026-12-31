#!/usr/bin/env python3
"""P8 holiday question (desk trader request 4): what would m4's quoting rule select on a holiday session, and is the spread
it sees real depth? A measurement on the recorded ledger. Read-only on data/, no network, no bot, no edge claim.

    python3 -I research/notes/p8-holiday-wti-2026-12-31-rule-census.py > research/notes/p8-holiday-wti-2026-12-31-rule-census.out.txt

Reads strategies/p8_flow/p8_fastclock_flat_maker_m4.py's rule (copied below, line by line, with its numbers taken from the
file's PARAMS at run time, and the seated bot has no param override: `seated_params` -> None):
  * per series with a perp, state(perp) = shut | unknown | flat | moving from the perp's own 2-minute TAPE (bid/ask mid), the
    rule `perp_state`: shut if the perp quote is not open; unknown if < min_tape (120) tape rows in the last 24 h; else the
    latest 5-row |log move| against the 0.667 quantile of the nonzero 5-row moves of that 24 h tape;
  * the bot quotes only if state is shut, or flat for flat_hold (5) consecutive bot ticks, and not inside the reopen
    window (20:00Z to 23:30Z, near_reopen);
  * rungs: markets of the series with yb, ya, nb quoted and close - now > 12 h; spread round((ya-yb)/tick) >= 4 ticks and
    0.05 <= mid <= 0.95; per event the 2 rungs nearest mid 0.5; room/budget caps (max_orders 24, ladder_cap 50 held 0).
It does NOT model: the order's fill, queue, the bot's resting orders, other bots. The live bot ticks every ~2 minutes and
sees the whole universe each time; the ledger records a far market (> 3 h from its close) only in the 30-minute full frames
(plus `pv` rows of markets that traded since 12-29 19Z), so the RUNG part is evaluated at the 30-minute full frames only
(about 47 a day), the PERP gate at every 2-minute tape tick. KXWTI's rungs are all > 12 h from their close or not selectable,
so every WTI selection is a far-market observation.

Perp "open" at a tape tick: the frame's perp row if a frame of that tick exists (full or fine), else the 30-minute perp bar
(`meta/perp_bars.json`) of that slot (the bar's flag is the last tick of its slot).
"""
import bisect, calendar, collections, gzip, json, math, pathlib, statistics, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
T0 = float(calendar.timegm((2026, 12, 25, 0, 0, 0)))
T1 = 1798692394.0                      # pinned: last frame on the ledger when this was written is 2026-12-31 04:46:33Z
DAYS = ["12-25", "12-26", "12-27", "12-28", "12-29", "12-30", "12-31"]
KIND = {"12-25": "HOLIDAY Fri", "12-26": "holiday wkend Sat", "12-27": "holiday wkend Sun", "12-28": "normal Mon",
        "12-29": "normal Tue", "12-30": "normal Wed", "12-31": "normal Thu (to 04:46Z)"}
SERIES = {"KXWTI": "KXWTIFUTURE", "KXBRENTD": "KXBRENTFUTURE", "KXGOLDD": "KXGOLDPERP",
          "KXSILVERD": "KXSILVERPERP", "KXNATGASD": "KXHHGASFUTURE"}        # the order of the bot's PARAMS["series"] (budget order)
ORDER = ["KXGOLDD", "KXWTI", "KXBRENTD", "KXSILVERD", "KXNATGASD"]           # PARAMS order: gold, WTI, Brent, silver, natgas
FOCUS = ["KXWTI", "KXBRENTD", "KXGOLDD"]
# m4 PARAMS (read from the file by test below, asserted equal)
P = dict(lots=10, rungs=2, min_spread_ticks=4, p_lo=0.05, p_hi=0.95, min_hours=12.0, ladder_cap=50.0, flat_rows=5, flat_q=0.667,
         min_tape=120, reopen_h=3.0, reopen_after=0.5, max_orders=24, flat_hold=5, reopen_utc=23.0)
BUCKETS = [(0, 4), (4, 8), (8, 12), (12, 16), (16, 20), (20, 24)]


def day_of(t):
    return time.strftime("%m-%d", time.gmtime(t))


def bucket_of(t):
    h = (t % 86400) / 3600.0
    for i, (a, b) in enumerate(BUCKETS):
        if a <= h < b:
            return i
    return len(BUCKETS) - 1


def check_params():
    src = (ROOT / "strategies/p8_flow/p8_fastclock_flat_maker_m4.py").read_text()
    for k, v in P.items():
        assert f'"{k}": {v!r}' in src or f'"{k}": {v}' in src, (k, v)
    assert '"KXWTI": "KXWTIFUTURE"' in src


def load_tape():
    """{perp: [(ts, mid)]} from data/meta/perp_tape_archive (every 2-minute tick, kept for good) + the live tape file."""
    rows = collections.defaultdict(dict)
    d = DATA / "meta" / "perp_tape_archive"
    for fp in sorted(d.glob("2026-12-2*.jsonl*")) + sorted(d.glob("2026-12-3*.jsonl*")):
        op = gzip.open if fp.suffix == ".gz" else open
        with op(fp, "rt") as f:
            for line in f:
                try:
                    ts, q = json.loads(line)
                except ValueError:
                    continue
                for t, v in q.items():
                    b, a, last, ref = v
                    mid = (b + a) / 2.0 if (b and a) else last
                    rows[t][ts] = (mid, ref)
    return {t: sorted((ts, m, r) for ts, (m, r) in dd.items()) for t, dd in rows.items()}


def perp_state(tape, ts_list, perp, now, is_open):
    """The rule of m4.perp_state on the tape rows <= round(now) and within 24 h."""
    if not is_open:
        return "shut"
    rows = tape.get(perp, [])
    ts_list_p = ts_list[perp]
    hi = bisect.bisect_right(ts_list_p, round(now))
    lo = bisect.bisect_left(ts_list_p, round(now) - 86400.0)
    h = [m for (_, m, _) in rows[lo:hi] if m and m > 0]
    n = P["flat_rows"]
    if len(h) < P["min_tape"]:
        return "unknown"
    mv = sorted(x for x in (abs(math.log(h[i] / h[i - n])) for i in range(n, len(h))) if x > 1e-9) or [1e-9]
    thr = mv[min(len(mv) - 1, int(P["flat_q"] * len(mv)))]
    last = abs(math.log(h[-1] / h[-n - 1]))
    return "flat" if last < max(thr, 1e-9) else "moving"


def near_reopen(now):
    hh = (now % 86400.0) / 3600.0
    lo = P["reopen_utc"] - P["reopen_h"]
    return lo <= hh < P["reopen_utc"] + P["reopen_after"]


def picks(ms, now):
    """The rungs m4 would quote in one series at one tick (its code, before the gates on the perp): list of rungs."""
    ms = [m for m in ms if m.get("yb") is not None and m.get("ya") is not None and m.get("nb") is not None and m.get("close")
          and (m["close"] - now) > P["min_hours"] * 3600.0]
    events = {}
    cand = 0
    for m in ms:
        tk = float(m.get("tick") or 0.01)
        mid = (m["yb"] + m["ya"]) / 2.0
        if round((m["ya"] - m["yb"]) / tk) < P["min_spread_ticks"] or not (P["p_lo"] <= mid <= P["p_hi"]):
            continue
        events.setdefault(m["event"], []).append(m)
    out = []
    for ev, lst in events.items():
        lst.sort(key=lambda m: abs((m["yb"] + m["ya"]) / 2.0 - 0.5))
        out.extend(lst[: P["rungs"]])
    return ms, out


def med(x):
    x = [v for v in x if v is not None]
    return round(statistics.median(x), 2) if x else None


def main():
    check_params()
    tape = load_tape()
    ts_list = {p: [r[0] for r in rows] for p, rows in tape.items()}
    bars = json.load(open(DATA / "meta" / "perp_bars.json"))
    bar_open = {p: {r[0]: int(bool(r[4])) for r in rows} for p, rows in bars.items()}
    # frames: perps of every frame (open flag per tick), full frames' markets
    fopen = collections.defaultdict(dict)       # perp -> {ts: open}
    full = []                                   # (ts, markets of the 5 series, perps)
    refage = collections.defaultdict(list)      # (perp) -> [(ts, age_s, open, stale_ref)]
    nfine = 0
    for fr, src in panel.frames(str(DATA), start=T0, end=T1, fine=True, with_source=True):
        ts = fr["ts"]
        pp = fr.get("perps") or {}
        for k, q in pp.items():
            if isinstance(q, dict):
                t = k.split(":", 1)[-1]
                fopen[t][round(ts)] = int(bool(q.get("open")))
        if src == "fine":
            nfine += 1
            continue
        ms = [m for m in fr.get("markets") or [] if isinstance(m, dict) and m.get("series") in SERIES]
        full.append((ts, ms, {k.split(":", 1)[-1]: q for k, q in pp.items() if isinstance(q, dict)}))
    print(f"census window 2026-12-25T00:00Z to {time.strftime('%F %T', time.gmtime(T1))}Z; {len(full)} full 30-minute frames, {nfine} fine frames")
    print("m4 rule constants:", P)

    def is_open(perp, t):
        k = round(t)
        v = fopen[perp].get(k)
        if v is None:
            for dk in (-1, 1, -2, 2, -60, 60):
                v = fopen[perp].get(k + dk)
                if v is not None:
                    break
        if v is not None:
            return bool(v)
        slot = int(t // 1800) * 1800.0
        b = bar_open.get(perp, {}).get(slot)
        return True if b is None else bool(b)

    # ---- the per-tape-tick perp gate, run-length of flat states (bot memory `fl`)
    gate = {}                                   # perp -> {ts: (state, gate_pass)}
    for ser, perp in SERIES.items():
        fl = 0
        g = {}
        for (ts, mid, ref) in tape[perp]:
            if ts < T0 - 3600 or ts > T1:
                continue
            st = perp_state(tape, ts_list, perp, ts, is_open(perp, ts))
            fl = fl + 1 if st == "flat" else 0
            ok = not (st in ("moving", "unknown") or near_reopen(ts) or (st == "flat" and fl < P["flat_hold"]))
            g[ts] = (st, ok)
        gate[perp] = g

    # ---- (a) the perp gate over 2-minute ticks, per day and 4 h bucket
    print("\n=== (A) PERP GATE at every 2-minute tape tick: share of ticks at which the perp part of the rule lets the bot quote "
          "(shut or flat for 5 ticks, outside 20:00-23:30Z), and the state mix. ticks = tape rows.")
    for ser in FOCUS:
        perp = SERIES[ser]
        print(f"\n-- {ser} / {perp}")
        print("day   kind                    ticks  gate%  shut% flat% moving% unknown% reopen-window%")
        for d in DAYS:
            rows = [(t, v) for t, v in gate[perp].items() if day_of(t) == d and T0 <= t <= T1]
            n = len(rows)
            if not n:
                continue
            c = collections.Counter(v[0] for _, v in rows)
            ok = sum(1 for _, v in rows if v[1])
            rw = sum(1 for t, _ in rows if near_reopen(t))
            print(f"{d}  {KIND[d]:22s} {n:5d}  {100*ok/n:5.1f}  {100*c['shut']/n:5.1f} {100*c['flat']/n:5.1f} {100*c['moving']/n:7.1f} {100*c['unknown']/n:8.1f} {100*rw/n:10.1f}")
        print("  by 4-hour bucket (UTC), gate% per day:  buckets " + " ".join(f"{a:02d}-{b:02d}" for a, b in BUCKETS))
        for d in DAYS:
            cells = []
            for i in range(len(BUCKETS)):
                r = [v for t, v in gate[perp].items() if day_of(t) == d and bucket_of(t) == i and T0 <= t <= T1]
                cells.append(f"{100*sum(1 for v in r if v[1])/len(r):5.0f}" if r else "    -")
            print(f"   {d} " + " ".join(cells))

    # ---- (b) the rung rule at the 30-minute full frames
    print("\n=== (B) RUNG RULE at the 30-minute full frames (the only recorded view of a far market). "
          "'wide' = at least one rung passes the spread/price/12 h rule whatever the perp does; 'select' = wide AND the perp gate "
          "passes at that tick (the tape tick at or before the frame); 'spread' = quoted YES spread in ticks of the rungs picked; "
          "sizes = displayed YES-bid size (ybs) and YES-ask size (yas = the NO-bid size) of the picked rungs, contracts.")
    per = {}                                    # (ser, day, bucket) -> accumulators
    detail = collections.defaultdict(list)
    prev_row = {}
    flat_obs = collections.defaultdict(lambda: [0, 0])    # (ser, day) -> [rows unchanged vs previous full frame, rows]
    vol_prev = {}
    vol_day = collections.defaultdict(float)
    vol_frames = collections.defaultdict(lambda: [0, 0])
    mvol = collections.defaultdict(list)        # market id -> [(ts, vol)] from the full frames
    picked_obs = []                             # (ser, day, ts, id, |mid-.5|, spread ticks) for gate-passing picks
    allspr = collections.defaultdict(list)
    for ts, ms, pp in full:
        d, bk = day_of(ts), bucket_of(ts)
        budget = P["max_orders"]
        want_n = 0
        for ser in ORDER:
            perp = SERIES[ser]
            sm = [m for m in ms if m.get("series") == ser]
            cand, sel = picks(sm, ts)
            # gate at the last tape tick <= ts
            tl = ts_list[perp]
            i = bisect.bisect_right(tl, round(ts)) - 1
            g = gate[perp].get(tl[i]) if i >= 0 else None
            gpass = bool(g and g[1])
            state = g[0] if g else "none"
            # budget replay (bot order: gold, WTI, Brent, silver, natgas; 2 orders a rung)
            chosen = []
            if gpass:
                held_room = P["ladder_cap"]
                for m in sel:
                    if 2 * P["lots"] > held_room or want_n + 2 > budget:
                        continue
                    held_room -= 2 * P["lots"]
                    want_n += 2
                    chosen.append(m)
            a = per.setdefault((ser, d, bk), {"n": 0, "wide": 0, "sel": 0, "sel_budget": 0, "sp": [], "ybs": [], "yas": [], "state": collections.Counter(), "ncand": []})
            a["n"] += 1
            a["state"][state] += 1
            a["wide"] += 1 if sel else 0
            a["sel"] += 1 if (sel and gpass) else 0
            a["sel_budget"] += 1 if chosen else 0
            a["ncand"].append(len(cand))
            for m in (sel if gpass else []):
                tk = float(m.get("tick") or 0.01)
                picked_obs.append((ser, d, ts, m["id"], abs((m["yb"] + m["ya"]) / 2.0 - 0.5), round((m["ya"] - m["yb"]) / tk)))
                a["sp"].append(round((m["ya"] - m["yb"]) / tk))
                a["ybs"].append(m.get("ybs"))
                a["yas"].append(m.get("yas"))
            for m in sel:       # all wide rungs (gate or not): the book the bot would see
                tk = float(m.get("tick") or 0.01)
                detail[(ser, d)].append((ts, m["id"], round((m["ya"] - m["yb"]) / tk), m.get("ybs"), m.get("yas"), m["yb"], m["ya"]))
            for m in cand:
                tk = float(m.get("tick") or 0.01)
                allspr[(ser, d)].append(round((m["ya"] - m["yb"]) / tk))
            for m in sm:
                key = m["id"]
                row = (m.get("yb"), m.get("ya"), m.get("ybs"), m.get("yas"))
                if key in prev_row and m.get("yb") is not None:
                    flat_obs[(ser, d)][1] += 1
                    flat_obs[(ser, d)][0] += 1 if prev_row[key] == row else 0
                prev_row[key] = row
                v = m.get("vol")
                if v is not None:
                    mvol[key].append((ts, float(v)))
                if v is not None:
                    if key in vol_prev and v > vol_prev[key] + 1e-9:
                        vol_day[(ser, d)] += v - vol_prev[key]
                    vol_prev[key] = v
    for ser in FOCUS:
        print(f"\n-- {ser}  (per day: full frames n, wide%, select% [= wide and perp gate], select% after the 24-order budget, "
              f"median quoted spread of picked rungs (ticks), median displayed ybs / yas, median candidate rungs (mid .05-.95, >12 h))")
        print("day   kind                    frames wide%  select% sel+bud% spr_med ybs_med yas_med  n_cand_med")
        for d in DAYS:
            ks = [k for k in per if k[0] == ser and k[1] == d]
            if not ks:
                continue
            n = sum(per[k]["n"] for k in ks)
            w = sum(per[k]["wide"] for k in ks)
            s = sum(per[k]["sel"] for k in ks)
            sb = sum(per[k]["sel_budget"] for k in ks)
            sp = [x for k in ks for x in per[k]["sp"]]
            yb = [x for k in ks for x in per[k]["ybs"]]
            ya = [x for k in ks for x in per[k]["yas"]]
            nc = [x for k in ks for x in per[k]["ncand"]]
            print(f"{d}  {KIND[d]:22s} {n:5d} {100*w/n:6.1f} {100*s/n:7.1f} {100*sb/n:7.1f} {str(med(sp)):>8} {str(med(yb)):>7} {str(med(ya)):>7}  {str(med(nc)):>8}")
        print("  by 4-hour bucket (UTC): select% | median picked spread (ticks), frames per cell in ()")
        print("   day   " + "  ".join(f"{a:02d}-{b:02d}       " for a, b in BUCKETS))
        for d in DAYS:
            cells = []
            for i in range(len(BUCKETS)):
                a = per.get((ser, d, i))
                if not a or not a["n"]:
                    cells.append("     -      ")
                else:
                    cells.append(f"{100*a['sel']/a['n']:3.0f}|{str(med(a['sp']) if a['sp'] else '-'):>4}({a['n']:2d}) ")
            print(f"   {d} " + " ".join(cells))
    # ---- (c) is the spread real: the book's life
    print("\n=== (C) IS THE SPREAD REAL? per series and day, from the 30-minute full frames of ALL listed rungs of the series "
          "(candidates = quoted, mid .05-.95, >12 h to close)")
    print("ser        day  kind                    spread_med(all cand rungs)  spread>=4 share  rows unchanged vs 30 min before  contracts traded (sum of vol steps, full-frame view)")
    for ser in FOCUS:
        for d in DAYS:
            sp = allspr.get((ser, d), [])
            fo = flat_obs.get((ser, d), [0, 0])
            if not sp:
                print(f"{ser:9s} {d}  {KIND[d]:22s} no candidate rungs")
                continue
            print(f"{ser:9s} {d}  {KIND[d]:22s}  {str(med(sp)):>8}   {100*sum(1 for x in sp if x >= 4)/len(sp):10.1f}%   {100*fo[0]/max(1,fo[1]):12.1f}% ({fo[1]} rows)   {vol_day.get((ser, d), 0):12.1f}")

    # ---- (g) what the picked rungs do: how far from 0.5, and does anything trade on them in the next 30 minutes
    print("\n=== (G) THE PICKED RUNGS (those the rule selects at a gate-passing full frame): per series and day, rung-frames, mean |mid - 0.5|, "
          "mean quoted spread (ticks), and TRADE RATE = share of those rung-frames whose market's cumulative `vol` is higher at the NEXT full "
          "frame (any trade in the following 30 min; `vol` is recorded for every market, so this one is not undercounted before 12-29 19Z), "
          "and the mean contracts traded in that 30 min (the step in vol, all prices and sides).")
    print("ser        day  kind                    rung-frames  mean|mid-.5|  mean spread  trade rate  mean contracts/30min  median contracts/30min")
    for ser in FOCUS:
        for d in DAYS:
            obs = [o for o in picked_obs if o[0] == ser and o[1] == d]
            if not obs:
                print(f"{ser:9s} {d}  {KIND[d]:22s} none"); continue
            tr, cs = [], []
            for (_, _, ts, mid_, dist, spr) in obs:
                series_v = mvol[mid_]
                j = bisect.bisect_right([x[0] for x in series_v], ts)
                if j >= len(series_v) or series_v[j][0] - ts > 2400:
                    continue
                cur = [x for x in series_v if x[0] == ts]
                if not cur:
                    continue
                dv = series_v[j][1] - cur[0][1]
                tr.append(1 if dv > 1e-9 else 0)
                cs.append(max(0.0, dv))
            print(f"{ser:9s} {d}  {KIND[d]:22s} {len(obs):9d}   {sum(o[4] for o in obs)/len(obs):9.3f}    {sum(o[5] for o in obs)/len(obs):8.2f}   "
                  f"{100*sum(tr)/max(1,len(tr)):7.1f}% ({len(tr)})   {sum(cs)/max(1,len(cs)):12.1f}   {statistics.median(cs) if cs else 0:12.1f}")

    # ---- (h) the reopen gap: the perp mid across the holiday close vs ordinary 2.5 h moves
    print("\n=== (H) PERP REOPEN GAP from the 30-minute perp bars (meta/perp_bars.json: [slot start, mid, ref, spread, open]). "
          "Holiday: last bar before the shut stretch vs the first OPEN bar after it, % move of mid and of ref. Scale: the median and 90th percentile of the "
          "absolute 2.5-hour (5-bar) % move of mid over bars that are open on 12-28..12-30.")
    for ser in ("KXWTI", "KXBRENTD"):
        perp = SERIES[ser]
        rows = [r for r in bars[perp]]
        shut = [i for i, r in enumerate(rows) if not r[4] and T0 - 86400 * 2 <= r[0] <= T1]
        # holiday stretch = the longest run of closed bars
        best, cur = (0, 0), None
        for i, r in enumerate(rows):
            if not r[4]:
                cur = (cur[0], i) if cur else (i, i)
                if cur[1] - cur[0] > best[1] - best[0]:
                    best = cur
            else:
                cur = None
        a, b = best
        pre, post = rows[a - 1], rows[b + 1]
        gm = 100 * (post[1] / pre[1] - 1)
        gr = 100 * (post[2] / pre[2] - 1) if pre[2] and post[2] else None
        print(f"{perp}: longest closed run {time.strftime('%m-%d %H:%MZ', time.gmtime(rows[a][0]))} to {time.strftime('%m-%d %H:%MZ', time.gmtime(rows[b][0]))} "
              f"({(rows[b][0]-rows[a][0])/3600+0.5:.1f} h); last bar before it {time.strftime('%m-%d %H:%MZ', time.gmtime(pre[0]))} mid {pre[1]} ref {pre[2]}; "
              f"first open bar after it {time.strftime('%m-%d %H:%MZ', time.gmtime(post[0]))} mid {post[1]} ref {post[2]}: mid {gm:+.2f}%, ref {gr:+.2f}%" if gr is not None else
              f"{perp}: gap mid {gm:+.2f}%")
        moves = []
        for i in range(5, len(rows)):
            if all(rows[j][4] for j in range(i - 5, i + 1)) and calendar.timegm((2026, 12, 28, 0, 0, 0)) <= rows[i][0] < calendar.timegm((2026, 12, 31, 0, 0, 0)):
                moves.append(abs(100 * (rows[i][1] / rows[i - 5][1] - 1)))
        moves.sort()
        print(f"   ordinary 2.5 h |move| on open bars 12-28..12-30: n {len(moves)}, median {moves[len(moves)//2]:.2f}%, p90 {moves[int(.9*len(moves))]:.2f}%")

    # ---- (d) perp reference age / flatness at full frames, per series
    print("\n=== (D) PERP REFERENCE at the full frames (ts - ref_ts; negative = index newer than the frame, as in frames before the 12-29 perps-first fix); "
          "open = share of frames with the perp open; stale_ref = share flagged by the adapter; m4 does NOT read ref: its flat test is the perp's own bid/ask mid.")
    refd = collections.defaultdict(list)
    for ts, ms, pp in full:
        for ser in FOCUS:
            q = pp.get(SERIES[ser])
            if not q:
                continue
            ra = None if q.get("ref_ts") is None else ts - float(q["ref_ts"])
            refd[(ser, day_of(ts))].append((ra, int(bool(q.get("open"))), int(bool(q.get("stale_ref")))))
    print("ser        day  frames  open%  median ref age (min)  share age>5min  share age<0  stale_ref%")
    for ser in FOCUS:
        for d in DAYS:
            r = refd.get((ser, d), [])
            if not r:
                continue
            ages = [x[0] for x in r if x[0] is not None]
            print(f"{ser:9s} {d}  {len(r):5d}  {100*sum(x[1] for x in r)/len(r):5.1f}  {str(round(statistics.median(ages)/60,1) if ages else '-'):>14}  "
                  f"{100*sum(1 for a in ages if a > 300)/max(1,len(ages)):12.1f}%  {100*sum(1 for a in ages if a < 0)/max(1,len(ages)):9.1f}%  {100*sum(x[2] for x in r)/len(r):8.1f}")
    # ---- (e) hourly csv of the rung rule for WTI
    print("\n=== (E) KXWTI by UTC hour: day,hour,frames,select_frames,wide_frames  (CSV; 'select' = wide AND perp gate)")
    hr = collections.defaultdict(lambda: [0, 0, 0])
    for ts, ms, pp in full:
        sm = [m for m in ms if m.get("series") == "KXWTI"]
        cand, sel = picks(sm, ts)
        tl = ts_list[SERIES["KXWTI"]]
        i = bisect.bisect_right(tl, round(ts)) - 1
        g = gate[SERIES["KXWTI"]].get(tl[i]) if i >= 0 else None
        k = (day_of(ts), int((ts % 86400) // 3600))
        hr[k][0] += 1
        hr[k][1] += 1 if (sel and g and g[1]) else 0
        hr[k][2] += 1 if sel else 0
    for k in sorted(hr):
        print(f"{k[0]},{k[1]:02d},{hr[k][0]},{hr[k][1]},{hr[k][2]}")
    # ---- (f) which rungs and what the book looked like on the picked WTI rungs: a sample line per day
    print("\n=== (F) KXWTI wide rungs seen (any gate): count, distinct events, distinct rungs, median spread, median ybs/yas, per day")
    for d in DAYS:
        r = detail.get(("KXWTI", d), [])
        if not r:
            print(f"{d}: none"); continue
        ev = {x[1].rsplit("-T", 1)[0] for x in r}
        print(f"{d}: {len(r)} rung-frames, events {sorted(e.replace('K:KXWTI-', '') for e in ev)}, rungs {len({x[1] for x in r})}, spread med {med([x[2] for x in r])}, "
              f"ybs med {med([x[3] for x in r])}, yas med {med([x[4] for x in r])}, ybs<10 share {100*sum(1 for x in r if (x[3] or 0) < 10)/len(r):.0f}%, yas<10 share {100*sum(1 for x in r if (x[4] or 0) < 10)/len(r):.0f}%")


if __name__ == "__main__":
    main()
