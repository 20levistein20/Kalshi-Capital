"""Per-tick trace of P4-06 and P4-05: position, mark the engine used (re-derived with the engine's own rule from the
same-tick snapshot and checked against the ledger's equity), snapshot bid/ask/last/tick, equity contribution.
Run:  python3 01_trace_p4.py > 01_trace_p4.txt      (also writes trace_p4.csv next to it)
"""
import csv, os, statistics, sys
from collections import Counter
from mark_lib import *

HERE = os.path.dirname(os.path.abspath(__file__))
snaps = load_snaps()
snap_by_int = {int(ts): i for i, (ts, _) in enumerate(snaps)}
fills = load_fills()
eq = load_equity()
SEAT = {"P4-06": None, "P4-05": None}

csvw = csv.writer(open(HERE + "/trace_p4.csv", "w", newline=""))
csvw.writerow(["bot", "tick_ts", "tick_utc", "snap_ts", "snap_age_s", "token", "q", "avg", "engine_mark", "source",
               "snap_bid", "snap_ask", "snap_last", "snap_tick", "mark_on_tick_grid", "strict_mark_nobid0",
               "contrib_engine", "contrib_strict", "delta_vs_strict", "row_equity_csv", "recon_equity", "recon_minus_csv"])

summary = {}
for bot in ("P4-06", "P4-05"):
    rows = eq[bot]
    # seating = first row with nonzero position or first row of the bot
    start = rows[0][1]
    rp = Replay(bot, fills, start)
    print(f"=== {bot}: seated {utc(rows[0][0])} start equity {start:.2f}; {len(rows)} equity rows; "
          f"{sum(1 for r in rows if int(r[0]) in snap_by_int)} on a slow tick with a persisted snapshot")
    stat = dict(n_snap_rows=0, n_pos_rows=0, match0=0, matchk=Counter(), unexplained=[], fast_rows=0, fast_prev=0,
                fast_next=0, fast_neither=0, diffs=[], delta=[], off_grid=[], srcs=Counter(), maxabs_recon=0.0)
    for (T, e_csv, flows, npos) in rows:
        rp.advance(T)
        idx = snap_by_int.get(int(T))
        held = {t: dict(p) for t, p in rp.pos.items()}
        if not held:
            continue
        if idx is None:
            stat["fast_rows"] += 1
            # equity at a fast tick vs the nearest slow-tick snapshots on each side (prices only)
            j = max(i for i, (ts, _) in enumerate(snaps) if ts <= T) if snaps[0][0] <= T else None
            def recon_at(i):
                if i is None or i >= len(snaps):
                    return None
                tot = rp.cash
                for t, p in held.items():
                    mid, sd = t[:-2], t[-1]
                    mk, _ = engine_mark(snaps[i][1].get(mid), sd, p["mk"], p["avg"])
                    tot += p["q"] * mk
                return tot
            rp_prev, rp_next = recon_at(j), recon_at(None if j is None else j + 1)
            if rp_prev is not None and abs(round(rp_prev, 2) - e_csv) <= 0.011:
                stat["fast_prev"] += 1
            elif rp_next is not None and abs(round(rp_next, 2) - e_csv) <= 0.011:
                stat["fast_next"] += 1
            else:
                stat["fast_neither"] += 1
            continue
        stat["n_snap_rows"] += 1
        stat["n_pos_rows"] += 1
        sts, mk_by = snaps[idx]
        tot_engine, tot_strict = rp.cash, rp.cash
        lines = []
        for t, p in held.items():
            mid, sd = t[:-2], t[-1]
            m = mk_by.get(mid)
            mk, src = engine_mark(m, sd, p["mk"], p["avg"])
            sm = strict_mark(m, sd)
            rp.pos[t]["mk"] = mk
            bid = side_bid(m, sd) if m else None
            if m is None:
                ask = None
            elif sd == "Y":
                ask = m.get("ya")
            else:
                ask = round(1.0 - m["yb"], 6) if m.get("yb") else None
            tick = (m or {}).get("tick") or 0.01
            ong = on_grid(mk, tick)
            tot_engine += p["q"] * mk
            tot_strict += p["q"] * sm
            stat["srcs"][src] += 1
            if not ong:
                stat["off_grid"].append((T, t, mk, tick, p["q"], p["q"] * (mk - round(mk / tick) * tick), p["q"] * (mk - math.floor(mk / tick + 1e-9) * tick)))
            lines.append([bot, T, utc(T), sts, round(T - sts, 3), t, p["q"], round(p["avg"], 4), round(mk, 6), src,
                          bid, ask, (m or {}).get("last"), tick, int(ong), sm, round(p["q"] * mk, 4), round(p["q"] * sm, 4),
                          round(p["q"] * (mk - sm), 4)])
        d = tot_engine - e_csv
        stat["maxabs_recon"] = max(stat["maxabs_recon"], abs(round(tot_engine, 2) - e_csv))
        stat["diffs"].append(tot_engine - e_csv)
        stat["delta"].append((T, tot_engine - tot_strict, tot_strict))
        for ln in lines:
            csvw.writerow(ln + [e_csv, round(tot_engine, 4), round(round(tot_engine, 2) - e_csv, 4)])
        # lag test: which snapshot's prices reproduce the ledger equity? k = 0 is the same-tick snapshot.
        found = None
        for k in range(0, 12):
            if idx - k < 0:
                break
            tot = rp.cash
            for t, p in held.items():
                mk, _ = engine_mark(snaps[idx - k][1].get(t[:-2]), t[-1], p["mk"], p["avg"])
                tot += p["q"] * mk
            if abs(round(tot, 2) - e_csv) <= 0.011:
                found = k
                break
        if found is None:
            stat["unexplained"].append((T, e_csv, round(tot_engine, 2)))
        elif found == 0:
            stat["match0"] += 1
        else:
            stat["matchk"][(found, round((T - snaps[idx - found][0]) / 60, 1))] += 1
    summary[bot] = stat
    print(f"cash replayed at last row {rp.cash:.2f}; account file cash "
          f"{json.load(open(D + '/accounts/' + bot + '.json'))['cash']:.2f}")
    n = stat["n_snap_rows"]
    print(f"slow ticks with a position: {n};  recon equity == ledger equity (+-0.011) with the SAME-tick snapshot: "
          f"{stat['match0']}/{n}; matched only by an older snapshot: {sum(stat['matchk'].values())} {dict(stat['matchk'])}; "
          f"unexplained: {len(stat['unexplained'])} {stat['unexplained'][:5]}")
    print(f"max |recon - csv| over slow ticks: ${stat['maxabs_recon']:.2f}; mark sources at slow ticks: {dict(stat['srcs'])}")
    fr = stat["fast_rows"]
    print(f"fast (10-min) equity rows with a position, no persisted snapshot: {fr}; equal to the previous slow snapshot's marks: "
          f"{stat['fast_prev']}, to the next slow snapshot's: {stat['fast_next']}, neither (price moved between snapshots): {stat['fast_neither']}")
    if stat["delta"]:
        ds = [x[1] for x in stat["delta"]]
        nz = [x for x in ds if x > 1e-9]
        print(f"engine equity minus strict-bid(no bid=0) equity over {len(ds)} slow ticks: mean ${statistics.mean(ds):.4f}, "
              f"max ${max(ds):.4f}, min ${min(ds):.4f}, last ${ds[-1]:.4f}; ticks with a gap > 0: {len(nz)}; sum over ticks ${sum(ds):.3f}")
    if stat["off_grid"]:
        og = stat["off_grid"]
        print(f"marks off the market's tick grid at {len(og)} (tick,token) observations: tokens {sorted(set(o[1] for o in og))}; "
              f"mark values {sorted(set(round(o[2],4) for o in og))}; tick {sorted(set(o[3] for o in og))}")
        print(f"  equity effect of an off-grid mark vs rounding it to nearest tick: mean ${statistics.mean(o[5] for o in og):+.4f}, "
              f"max ${max(o[5] for o in og):+.4f}; vs flooring to tick: mean ${statistics.mean(o[6] for o in og):+.4f}, max ${max(o[6] for o in og):+.4f}")
    else:
        print("no off-grid marks at any slow tick")
    print()
