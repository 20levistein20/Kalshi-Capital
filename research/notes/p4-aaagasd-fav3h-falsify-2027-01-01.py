#!/usr/bin/env python3
"""Falsify the P4 lead: buy YES on KXAAAGASD rungs with a YES mid 90-98c, 2.5-3.5 h before the close.

Read-only. Reads data only through scripts/cell.py and engine.panel default readers (no hold-out: the months before
2026-08-22 are never opened, holdout= is never passed). Run from the repo root:
    python3 research/notes/p4-aaagasd-fav3h-falsify-2027-01-01.py > research/notes/p4-aaagasd-fav3h-falsify-2027-01-01.out.txt

Part 1  cell.py runs (every one counted; --tried = 798 + runs made before it).
Part 2  decomposition of the candle close days of the lead cell (my own code on cell.collect rows).
Part 3  recorded books (panel.frames(fine=True)): every rung in the band 2.5-3.5 h out, with size and result.
"""
import collections
import math
import os
import statistics
import sys
import time
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import cell                                   # noqa: E402
from _common import DATA                      # noqa: E402
from engine import fine, panel                # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402

BASE_TRIED = 798
RUNS = 0
LOG = []          # (n, description)


def run_cell(desc, series, band, side, window, placebo=(), horizons=(1.0, 2.0, 3.0, 6.0)):
    """One cell.py study, counted. --tried = BASE_TRIED + the runs made before this one."""
    global RUNS
    tried = BASE_TRIED + RUNS
    res = cell.study(str(DATA), list(series), band, side, window, 5.0, horizons, list(placebo), tried)
    RUNS += 1
    LOG.append((RUNS, desc, tried))
    print(f"\n{'#' * 100}\n### cell run {RUNS}: {desc}   [equivalent CLI: --series {','.join(series)} --band "
          f"{band[0]:g}-{band[1]:g} --side {side} --h {window[0]:g}-{window[1]:g} --tried {tried}"
          + (f" --placebo {','.join(placebo)}" if placebo else "") + "]\n" + "#" * 100)
    print(cell.markdown(res))
    return res


def H(t):
    print(f"\n{'=' * 100}\n{t}\n{'=' * 100}")


def cents(x):
    return f"{x:+.2f}c"


# ------------------------------------------------------------------ Part 1
H("PART 1  cell.py runs")
S = ["KXAAAGASD"]
B = (90.0, 98.0)
run_cell("LEAD reproduced: YES 90-98, 2.5-3.5 h; placebos diesel daily + both weeklies (never pooled)", S, B, "yes",
         (2.5, 3.5), placebo=["KXDIESELD", "KXAAAGASW", "KXDIESELW"], horizons=(1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0))
for w in [(2.0, 3.0), (3.0, 4.0), (3.5, 4.5), (4.0, 5.0), (5.0, 6.0)]:
    run_cell(f"neighbouring window YES 90-98, {w[0]:g}-{w[1]:g} h", S, B, "yes", w)
for b in [(85.0, 90.0), (95.0, 98.0), (90.0, 95.0)]:
    run_cell(f"neighbouring band YES {b[0]:g}-{b[1]:g}, 2.5-3.5 h", S, b, "yes", (2.5, 3.5))
for p in ["KXDIESELD", "KXAAAGASW", "KXDIESELW"]:
    run_cell(f"placebo alone: {p} YES 90-98, 2.5-3.5 h", [p], B, "yes", (2.5, 3.5))

# ------------------------------------------------------------------ shared data for parts 2 and 3
results = cell.binary(panel.outcomes(str(DATA)))
prints = panel.prints(str(DATA))
pr_by_event = {k: v for k, v in prints.items() if k.startswith("K:KXAAAGASD-")}
order = sorted(pr_by_event, key=lambda k: pr_by_event[k]["close"])
prev_print = {order[i]: pr_by_event[order[i - 1]]["v"] for i in range(1, len(order))}


def floor_of(mid):
    return float(mid.rsplit("-", 1)[1])


def fee1(px, mult):
    """taker fee for ONE contract: 0.07 x mult x p x (1-p) rounded up to the cent, in dollars."""
    raw = 0.07 * mult * px * (1 - px)
    return math.ceil(raw * 100 - 1e-9) / 100 if raw > 0 else 0.0


def centre_of(rows):
    """Strike where the YES mid crosses 50c, interpolated on the rungs of the frame (None when it does not)."""
    pts = sorted((floor_of(r["id"]), (r["yb"] + r["ya"]) / 2) for r in rows)
    for (f0, m0), (f1, m1) in zip(pts, pts[1:]):
        if m0 >= 0.5 >= m1 and m0 != m1:
            return f0 + (f1 - f0) * (m0 - 0.5) / (m0 - m1)
    return None


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


# ------------------------------------------------------------------ Part 2
H("PART 2  decomposition of the lead's candle close days (AAAGASD YES 90-98c, 2.5-3.5 h)")
windows = {"2.5-3.5": (2.5, 3.5), "2.0-3.0": (2.0, 3.0), "3.0-4.0": (3.0, 4.0), "3.5-4.5": (3.5, 4.5),
           "4-5": (4.0, 5.0), "5-6": (5.0, 6.0)}
hist = cell.collect(panel.history_frames(str(DATA)), results, S, windows)


def day_table(window, band, side="yes"):
    """Per close day: mean net over the event's in-band rungs (as cell.events_of) plus the detail rows."""
    out = []
    for (s, ev), rec in hist[window].items():
        det = []
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > 5.0 + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            if not band[0] - 1e-9 <= mid < band[1] - 1e-9:
                continue
            net, _, px = cell.score(r, side)
            det.append({"id": r["id"], "floor": floor_of(r["id"]), "yb": r["yb"], "ya": r["ya"], "mid": mid,
                        "pay": r["pay"], "net": net, "fee100": cell.fee_per_contract(px, r["mult"]) * 100,
                        "fee1": fee1(px, r["mult"]) * 100, "px": px})
        if det:
            out.append({"event": ev, "close": rec["close"], "ts": rec["ts"], "day": cell.day_of(rec["close"]),
                        "net": statistics.fmean(d["net"] for d in det), "rungs": det,
                        "pnl_p": statistics.fmean(d["px"] for d in det), "allrows": rec["rows"]})
    return sorted(out, key=lambda e: e["close"])


def h0_z(days):
    """z of the day nets against the calibration null: each day a coin with P(win) = its mean price + fee, sd from
    that, not from the sample. A one-loss sample has a sample sd far under the null sd."""
    tot = sum(d["net"] for d in days) / 100.0
    var = sum(d["pnl_p"] * (1 - d["pnl_p"]) for d in days)
    return tot / math.sqrt(var) if var > 0 else float("nan")


lead = day_table("2.5-3.5", B)
nets = [d["net"] for d in lead]
st = cell.stats(nets)
print(f"\nreproduction: {len(lead)} close days, {len(sum((d['rungs'] for d in lead), []))} rungs, mean {cents(st['mean'])}, "
      f"t {st['t']:.2f}, losing days {st['lost']}, worst {st['worst']:+.1f}c   (cell.py says +3.01c, t 3.65, 1 of 64, -46.7c)")
print(f"dates {lead[0]['day']} .. {lead[-1]['day']}")

# --- calibration-null view of the lead and every neighbouring cell (my own, alongside cell.py's t)
print("\n--- Calibration-null z (mine, not cell.py's): total net / sqrt(sum p(1-p)) over close days. cell.py's t uses the")
print("--- sample sd, which with one loss in 64 is far under the sd a 95c bet has. The mean-net and day counts are cell.py's.")
print("| window h | band YES | days | net/day | cell-style t | losing days | rungs hit | null z | P(<= losses by luck @ break-even) |")
print("|---|---|---|---|---|---|---|---|---|")
for wname in windows:
    for band in [(90.0, 98.0), (85.0, 90.0), (95.0, 98.0), (90.0, 95.0)]:
        if wname != "2.5-3.5" and band != (90.0, 98.0):
            continue
        dt = day_table(wname, band)
        if not dt:
            continue
        ns = [d["net"] for d in dt]
        s2 = cell.stats(ns)
        lost = sum(1 for n in ns if n < 0)
        pbar = statistics.fmean(d["pnl_p"] for d in dt)
        # break-even win prob incl. fee ~ pbar + mean fee
        pbe = pbar + statistics.fmean(r["fee100"] for d in dt for r in d["rungs"]) / 100
        tail = binom_cdf(lost, len(dt), 1 - pbe)
        hits = sum(r["pay"] for d in dt for r in d["rungs"])
        nr = sum(len(d["rungs"]) for d in dt)
        print(f"| {wname} | {band[0]:g}-{band[1]:g} | {len(dt)} | {cents(s2['mean'])} | {s2['t']:.2f} | {lost} | {hits:g}/{nr} | "
              f"{h0_z(dt):.2f} | {tail:.3f} |")

# --- pooled wider band at the same frame, and rung-level scoring (the lead averages nested rungs of one event into one day)
dt_w = day_table("2.5-3.5", (85.0, 98.0))
ns_w = [d["net"] for d in dt_w]
s_w = cell.stats(ns_w)
print(f"\nmy own pool YES 85-98 at the same frame (union of runs 1 and 7; NOT a cell.py run): {len(dt_w)} days, {cents(s_w['mean'])}, "
      f"cell-style t {s_w['t']:.2f}, losing days {s_w['lost']}, null z {h0_z(dt_w):.2f}")
rung_nets = [r["net"] for d in lead for r in d["rungs"]]
sr = cell.stats(rung_nets)
print(f"\nrung-level (every in-band rung its own bet, no averaging of nested rungs): {sr['n']} rungs, mean {cents(sr['mean'])}, "
      f"t {sr['t']:.2f}, losing {sr['lost']}, worst {sr['worst']:+.1f}c")
print(f"lead day-level with the event's WORST rung instead of the mean of its rungs: "
      f"{cents(statistics.fmean(min(r['net'] for r in d['rungs']) for d in lead))}, t "
      f"{cell.stats([min(r['net'] for r in d['rungs']) for d in lead])['t']:.2f}")
print("(on the losing day the nested 4.4650 rung, ask 0.99, won +0.9c and averaged the -94.4c of the 4.4700 rung down to -46.7c)")

# --- by month
print("\n--- by month (close day's month)")
print("| month | days | net/day | losing | min day | max day |")
print("|---|---|---|---|---|---|")
g = collections.defaultdict(list)
for d in lead:
    g[d["day"][:7]].append(d["net"])
for m, v in sorted(g.items()):
    print(f"| {m} | {len(v)} | {cents(statistics.fmean(v))} | {sum(1 for x in v if x < 0)} | {min(v):+.1f}c | {max(v):+.1f}c |")

# --- by weekday (of the close day = the AAA print day named by the event)
print("\n--- by weekday of the close day (UTC date of the close = the date in the event name)")
print("| weekday | days | net/day | losing |")
print("|---|---|---|---|")
g = collections.defaultdict(list)
for d in lead:
    g[time.strftime("%a", time.strptime(d["day"], "%Y-%m-%d"))].append(d["net"])
for wd in ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]:
    v = g.get(wd, [])
    if v:
        print(f"| {wd} | {len(v)} | {cents(statistics.fmean(v))} | {sum(1 for x in v if x < 0)} |")

# --- by print move vs previous day's print
print("\n--- by the AAA national average's move on the print day (print minus the previous day's print; ex post)")
print("flat = |move| <= 0.10c (prints carry 4 decimals; AAA itself shows 3); the event must have a previous-day print")
print("| move | days | net/day | losing | mean |move| |")
print("|---|---|---|---|---|")
g = collections.defaultdict(list)
mv = {}
for d in lead:
    ev = d["event"]
    if ev not in prev_print or ev not in pr_by_event:
        continue
    m = (pr_by_event[ev]["v"] - prev_print[ev]) * 100.0
    mv[ev] = m
    k = "rose" if m > 0.10 else "fell" if m < -0.10 else "flat"
    g[k].append((d["net"], abs(m)))
for k in ["rose", "flat", "fell"]:
    v = g.get(k, [])
    if v:
        print(f"| {k} | {len(v)} | {cents(statistics.fmean(x for x, _ in v))} | {sum(1 for x, _ in v if x < 0)} | "
              f"{statistics.fmean(a for _, a in v):.2f}c |")
print("\nby size of the move (terciles of |move|, cents):")
am = sorted(abs(x) for x in mv.values())
cuts = (am[len(am) // 3], am[2 * len(am) // 3])
print(f"cuts {cuts[0]:.2f}c / {cuts[1]:.2f}c")
g = collections.defaultdict(list)
for d in lead:
    if d["event"] in mv:
        a = abs(mv[d["event"]])
        g["small" if a <= cuts[0] else "mid" if a <= cuts[1] else "big"].append(d["net"])
print("| |move| | days | net/day | losing |\n|---|---|---|---|")
for k in ["small", "mid", "big"]:
    v = g[k]
    print(f"| {k} | {len(v)} | {cents(statistics.fmean(v))} | {sum(1 for x in v if x < 0)} |")

# --- rung-level: distance to the final print (ex post), distance to the ladder centre and previous print (ex ante)
print("\n--- per rung: distance to the centre of the ladder at the quote (strike where the YES mid crosses 50c, ex ante),")
print("--- distance to the previous day's print (ex ante, public), and margin to the final print (ex post); cents, YES rungs")
rungrows = []
for d in lead:
    cen = centre_of(d["allrows"])
    ev = d["event"]
    for r in d["rungs"]:
        rungrows.append({**r, "event": ev, "day": d["day"],
                         "dc": None if cen is None else (cen - r["floor"]) * 100.0,
                         "dp": (prev_print[ev] - r["floor"]) * 100.0 if ev in prev_print else None,
                         "dm": (pr_by_event[ev]["v"] - r["floor"]) * 100.0, "nin": len(d["rungs"])})
print(f"{len(rungrows)} rungs on {len(lead)} days; {sum(1 for r in rungrows if r['dc'] is None)} with no centre crossing")


def bucket(label, key, cuts_):
    print(f"\nby {label}:")
    print("| bucket | rungs | net/rung | hit | mean ask |\n|---|---|---|---|---|")
    edges = [-1e9] + list(cuts_) + [1e9]
    for lo, hi in zip(edges, edges[1:]):
        v = [r for r in rungrows if r[key] is not None and lo <= r[key] < hi]
        if v:
            name = f"{'-inf' if lo < -1e8 else lo:>5} to {'+inf' if hi > 1e8 else hi}"
            print(f"| {name} | {len(v)} | {cents(statistics.fmean(r['net'] for r in v))} | "
                  f"{statistics.fmean(r['pay'] for r in v):.2f} | {statistics.fmean(r['ya'] for r in v) * 100:.1f}c |")


bucket("distance of the rung below the ladder centre at the quote, cents (ex ante)", "dc", [1.0, 2.0, 3.0, 4.0, 6.0])
bucket("distance of the rung below the previous day's print, cents (ex ante)", "dp", [-1.0, 0.0, 1.0, 2.0, 4.0])
bucket("margin of the final print above the rung, cents (ex post)", "dm", [0.0, 0.5, 1.0, 2.0, 4.0])
print("\nby rung price (ask):")
print("| ask band | rungs | net/rung | hit |\n|---|---|---|---|")
for lo, hi in [(0.90, 0.93), (0.93, 0.95), (0.95, 0.97), (0.97, 0.99)]:
    v = [r for r in rungrows if lo <= r["ya"] < hi]
    if v:
        print(f"| {lo*100:g}-{hi*100:g}c | {len(v)} | {cents(statistics.fmean(r['net'] for r in v))} | "
              f"{statistics.fmean(r['pay'] for r in v):.2f} |")
print("\nby number of in-band rungs in the event (nested rungs):")
for n_ in sorted(set(r["nin"] for r in rungrows)):
    v = [r for r in rungrows if r["nin"] == n_]
    print(f"  {n_} in-band rung(s): {len(v)} rungs, net/rung {cents(statistics.fmean(r['net'] for r in v))}")

# --- the losing day(s)
print("\n--- losing day(s): every in-band rung, and the whole ladder at the quote")
for d in lead:
    if d["net"] >= 0:
        continue
    ev = d["event"]
    print(f"\n{ev} close day {d['day']}, quote frame {time.strftime('%F %T', time.gmtime(d['ts']))}Z, "
          f"{(d['close'] - d['ts']) / 3600:.2f} h before close; day net {d['net']:+.1f}c")
    print(f"final print {pr_by_event[ev]['v']:.4f}; previous day's print "
          f"{prev_print.get(ev, float('nan')):.4f}; move {mv.get(ev, float('nan')):+.2f}c")
    for r in d["rungs"]:
        print(f"  in-band rung {r['id']}: yb {r['yb']:.2f} ya {r['ya']:.2f} pay {r['pay']:g} net {r['net']:+.1f}c "
              f"(floor - print = {(r['floor'] - pr_by_event[ev]['v']) * 100:+.2f}c)")
    print("  ladder at the quote (floor: yb/ya, result):")
    for r in sorted(d["allrows"], key=lambda r: floor_of(r["id"])):
        f_ = floor_of(r["id"])
        if 0.2 <= (r["yb"] + r["ya"]) / 2 <= 0.995:
            print(f"    {f_:.4f}: {r['yb']:.2f}/{r['ya']:.2f}  result {r['pay']:g}")

# --- tail-of-days: what the result rests on
print("\n--- does the mean rest on a few days? (cell.py's t on the days after removing the k best days, and the loss day kept)")
sorted_days = sorted(lead, key=lambda d: d["net"], reverse=True)
for k in (0, 5, 10):
    rest = [d["net"] for d in sorted_days[k:]]
    s_ = cell.stats(rest)
    print(f"  drop {k:2d} best days: n {s_['n']}, mean {cents(s_['mean'])}, t {s_['t']:.2f}")
print("  (every winning day pays about the same 3-5c because the price is ~95c; there is no 'few big days': the result")
print("   is the win frequency, 63 of 64, against a 95.5c break-even price, so it rests on ONE loss not happening more often)")
wins = [d["net"] for d in lead if d["net"] > 0]
print(f"  winning days: n {len(wins)}, mean {statistics.fmean(wins):+.2f}c, min {min(wins):+.2f}c, max {max(wins):+.2f}c")

# --- was there an ask at all?  (candle closes: a rung with a bid but no ask is not buyable)
print("\n--- was there an ask?  same frame rule as cell.py, but keep rungs with no ask (the lead scores only two-sided rungs)")
offs = cell.settle_offsets()
pick = {}
for fr in panel.history_frames(str(DATA)):
    if fr.get("ts") is None:
        continue
    per = collections.defaultdict(list)
    for m in fr.get("markets") or []:
        if m.get("series") != "KXAAAGASD" or (m.get("strike") or {}).get("type") != "greater":
            continue
        close = m.get("close")
        settle = fine.settle_of(m, offs)
        if not close or settle <= fr["ts"]:
            continue
        per[m.get("event")].append(m)
    for ev, ms in per.items():
        hh = (fine.settle_of(ms[0], offs) - fr["ts"]) / 3600.0
        if 2.5 <= hh <= 3.5:
            if ev not in pick or fr["ts"] > pick[ev][0]:
                pick[ev] = (fr["ts"], ms)
lead_ev = {d["event"]: d for d in lead}
tot_one, tot_none, tot_wide = 0, 0, 0
rows_no_ask = []
per_day_counts = []
for ev, (ts, ms) in sorted(pick.items(), key=lambda kv: kv[1][0]):
    res_ = results.get(ms[0]["id"])
    if ev not in pr_by_event:
        continue
    n_ok = n_none = n_wide = 0
    for m in ms:
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or not 0.89 <= yb < 1.0:
            continue
        if ya is None or not yb < ya <= 1.0:
            n_none += 1
            rows_no_ask.append((ev, m["id"], yb, ya, results.get(m["id"])))
        elif (ya - yb) * 100 > 5 + 1e-9:
            n_wide += 1
        else:
            mid = (yb + ya) * 50
            if 90 <= mid < 98:
                n_ok += 1
    per_day_counts.append((ev, n_ok, n_none, n_wide, ev in lead_ev))
    tot_one += n_ok
    tot_none += n_none
    tot_wide += n_wide
print(f"days with a frame 2.5-3.5 h out: {len(per_day_counts)}; lead cell days (>=1 tradable in-band rung): "
      f"{sum(1 for x in per_day_counts if x[4])}")
print(f"rungs with a YES bid 89-99c at that frame: tradable in band {tot_one}; with NO ask at all {tot_none}; "
      f"two-sided but spread >5c {tot_wide}")
nn_lt98 = [r for r in rows_no_ask if r[2] < 0.98]
print(f"no-ask rungs with a bid under 98c (i.e. a rung that could have sat in the band if it had an ask): {len(nn_lt98)}; "
      f"bid distribution of all no-ask rungs: " + ", ".join(f"{k*100:g}c: {v}" for k, v in sorted(collections.Counter(round(r[2], 2) for r in rows_no_ask).items())))
print(f"days with a YES-bid 89-99c rung but no tradable in-band rung: "
      f"{sum(1 for x in per_day_counts if not x[4] and (x[2] or x[3]))}; days with no such rung at all: "
      f"{sum(1 for x in per_day_counts if not x[4] and not (x[2] or x[3]))}")
c = collections.Counter(x[1] for x in per_day_counts)
print("tradable in-band rungs per day (0,1,2,...): " + ", ".join(f"{k}: {v} days" for k, v in sorted(c.items())))
nn = [r for r in rows_no_ask]
if nn:
    print(f"no-ask rungs: {len(nn)}, of which resolved YES {sum(1 for r in nn if r[4] == 1.0)}, NO {sum(1 for r in nn if r[4] == 0.0)}; "
          f"mean bid {statistics.fmean(r[2] for r in nn) * 100:.1f}c. A no-ask rung cannot be bought at all; the lead never scored it.")
print("mean ask of the scored rungs: " + f"{statistics.fmean(r['ya'] for r in rungrows) * 100:.2f}c, "
      f"mean bid {statistics.fmean(r['yb'] for r in rungrows) * 100:.2f}c, mean spread "
      f"{statistics.fmean((r['ya'] - r['yb']) for r in rungrows) * 100:.2f}c")
print("history frames are hourly candle CLOSES: one quote an hour, size 0 (unknown).")

# ------------------------------------------------------------------ Part 3
H("PART 3  recorded books: KXAAAGASD, rungs with YES mid 90-98c (spread <= 5c), newest frame 2.5-3.5 h before the close")
print("engine.panel.frames(fine=True): 30-minute frames plus near-close frames (fine frames exist from 2026-12-26 on).")
print("THIS IS DAYS, NOT MONTHS. Fee per contract = 0.07 x p x (1-p) rounded UP to the cent, ONE contract (the conservative")
print("book); the 100-lot figure cell.py uses (fee of 100 contracts / 100) is shown beside it.\n")
rec_res = results
wins3 = {"w": (2.5, 3.5), "m180": (175 / 60.0, 185 / 60.0)}
recd = cell.collect(panel.frames(str(DATA), fine=True), rec_res, S, wins3)
recd_h = {}
allev = sorted({ev for (s, ev) in recd["w"]})
print(f"recorded events that have a settled result and a frame in the window: {len(allev)}")


def show(win, label):
    print(f"\n--- {label}")
    print("| event | frame (UTC) | h to close | rung | bid | ask | ask size | result | net 1-lot fee | net 100-lot fee |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    days = {}
    nrow = 0
    for (s, ev), rec in sorted(recd[win].items(), key=lambda kv: kv[1]["close"]):
        hh = (rec["close"] - rec["ts"]) / 3600.0
        hit = False
        ev_nets1, ev_nets100 = [], []
        for r in sorted(rec["rows"], key=lambda r: floor_of(r["id"])):
            mid = (r["yb"] + r["ya"]) * 50
            if (r["ya"] - r["yb"]) * 100 > 5 + 1e-9 or not 90 <= mid < 98:
                continue
            n1 = (r["pay"] - r["ya"] - fee1(r["ya"], r["mult"])) * 100
            n100 = (r["pay"] - r["ya"]) * 100 - cell.fee_per_contract(r["ya"], r["mult"]) * 100
            ev_nets1.append(n1)
            ev_nets100.append(n100)
            hit = True
            nrow += 1
            print(f"| {ev} | {time.strftime('%m-%d %H:%M', time.gmtime(rec['ts']))} | {hh:.2f} | {floor_of(r['id']):.4f} | "
                  f"{r['yb']:.2f} | {r['ya']:.2f} | {r['yas']:.0f} | {'YES' if r['pay'] == 1 else 'NO'} | {n1:+.1f}c | {n100:+.1f}c |")
        if not hit:
            print(f"| {ev} | {time.strftime('%m-%d %H:%M', time.gmtime(rec['ts']))} | {hh:.2f} | (no rung in the band) | | | | | | |")
        else:
            days[cell.day_of(rec["close"])] = (statistics.fmean(ev_nets1), statistics.fmean(ev_nets100))
    k = len(days)
    if k:
        n1 = [v[0] for v in days.values()]
        n100 = [v[1] for v in days.values()]
        print(f"\n{k} close days with a rung, {nrow} rungs; wins {sum(1 for x in n1 if x > 0)}, losses {sum(1 for x in n1 if x < 0)}; "
              f"net per close day, 1-lot fee: {cents(statistics.fmean(n1))} (min {min(n1):+.1f}c); 100-lot fee: {cents(statistics.fmean(n100))}")
    else:
        print("no close day with a rung in the band")


show("w", "newest frame 2.5-3.5 h before the close (cell.py's rule)")
show("m180", "frame nearest 3.0 h (+-5 min) before the close")

# recorded events in the band at any hour, to say how often the band is populated at all
print("\n--- every recorded KXAAAGASD event (12-19 to now): settled?  any frame 2.5-3.5 h out?  in-band rungs at the newest one?")
evs = {}
for fr in panel.frames(str(DATA), fine=True):
    for m in fr.get("markets") or []:
        if m.get("series") == "KXAAAGASD" and m.get("event"):
            evs.setdefault(m["event"], m.get("close"))
print(f"recorded events seen: {len(evs)}")
for ev, cl in sorted(evs.items(), key=lambda kv: kv[1] or 0):
    settled = results.get(next((m for m in []), ""), None)
    key = ("KXAAAGASD", ev)
    inwin = key in recd["w"]
    nin = 0
    if inwin:
        nin = sum(1 for r in recd["w"][key]["rows"] if 90 <= (r["yb"] + r["ya"]) * 50 < 98 and (r["ya"] - r["yb"]) * 100 <= 5 + 1e-9)
    has_res = any(results.get(r["id"]) is not None for r in (recd["w"][key]["rows"] if inwin else []))
    print(f"  {ev}  close {time.strftime('%F %H:%MZ', time.gmtime(cl))}  scored-frame-in-window {inwin}  in-band rungs {nin}"
          f"{'' if inwin else '  (closes 2027-01-01 04:59Z, print not yet in panel.outcomes when this ran: unsettled)'}")

# the ladder at the scored frame on every recorded day, raw (keeps rungs with no ask), so an empty band is explained
print("\n--- raw ladder at the same newest-in-window frame, every recorded settled day: rungs with a YES bid of 80c or more")
print("    (bid/ask, ask size, result; 'no ask' = nothing to buy; '*' = the rung is in the 90-98c mid band with spread <= 5c)")
rawpick = {}
for fr in panel.frames(str(DATA), fine=True):
    if fr.get("ts") is None:
        continue
    per = collections.defaultdict(list)
    for m in fr.get("markets") or []:
        if m.get("series") == "KXAAAGASD" and (m.get("strike") or {}).get("type") == "greater" and m.get("close"):
            per[m.get("event")].append(m)
    for ev, ms in per.items():
        hh = (ms[0]["close"] - fr["ts"]) / 3600.0
        if 2.5 <= hh <= 3.5 and (ev not in rawpick or fr["ts"] > rawpick[ev][0]):
            rawpick[ev] = (fr["ts"], ms)
for ev, (ts_, ms) in sorted(rawpick.items(), key=lambda kv: kv[1][0]):
    if not any(results.get(m["id"]) is not None for m in ms):
        print(f"  {ev}: not settled yet (no result in panel.outcomes)")
        continue
    bits = []
    for m in sorted(ms, key=lambda m: floor_of(m["id"])):
        yb, ya = m.get("yb"), m.get("ya")
        if yb is None or yb < 0.80:
            continue
        if ya is None or not yb < ya <= 1.0:
            bits.append(f"{floor_of(m['id']):.4f} {yb:.2f}/no ask")
        else:
            star = "*" if 90 <= (yb + ya) * 50 < 98 and (ya - yb) * 100 <= 5 + 1e-9 else ""
            bits.append(f"{floor_of(m['id']):.4f} {yb:.2f}/{ya:.2f} x{m.get('yas') or 0:.0f} {'Y' if results.get(m['id']) == 1 else 'N'}{star}")
    print(f"  {ev} @{time.strftime('%m-%d %H:%M', time.gmtime(ts_))}Z: " + ("; ".join(bits) if bits else "no rung with a bid >= 80c"))

H("RUN LOG")
for n, d, t in LOG:
    print(f"run {n:2d}: --tried {t:4d}  {d}")
print(f"\nTOTAL cell.py runs in this task: {RUNS}  (798 + {RUNS} = {BASE_TRIED + RUNS} looks counted fund-wide for this lead)")
print(f"each run also prints 4-7 horizon rows and a mirror row; those are not separately counted in --tried.")
