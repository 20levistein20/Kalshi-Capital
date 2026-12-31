#!/usr/bin/env python3
"""PASSTHROUGH-435: the wing (favourite / longshot) premium on the AAA daily fuel ladders KXAAAGASD and KXDIESELD.
Read-only (engine.panel). Entry/scoring rules are scripts/cell.py's (collect, score, kalshi_fee): one observation per rung at
the NEWEST frame whose time to the close is inside the window, two-sided `greater` rungs, spread <= 5c, taker, held to the
settlement print, net of ceil(0.07*C*P*(1-P)) on a 100 lot; nested rungs of one event are one bet, events of one UTC close
day are one day; `net` below is cents a contract.

  python3 -I research/notes/code/passthrough-435-study.py --sample recorded|looked|holdout [--series KXDIESELD,KXAAAGASD]
        [--windows 0.5-1.5,1.5-3,3-6,6-24] [--table] 

Samples (by the event's close time):
  recorded : the engine's own 30-minute frames, closes from 2026-12-20 (real displayed size).
  looked   : Kalshi hourly candle history, closes 2026-08-22 .. 2026-12-19 (closing quote of an hour, size 0). Other desks
             have already looked at these months (PASSTHROUGH-420/431, p4-favourite-depth): NOT a hold-out.
  holdout  : the same candles for closes BEFORE 2026-08-22. Untouched until the idea file carries its pre-registration;
             this script refuses to run it unless research/ideas/PASSTHROUGH-435.md contains the line
             'PRE-REGISTERED BEFORE THE HOLD-OUT WAS RUN'. It prints the first close day used (the history fill moves it).
"""
import argparse, calendar, collections, math, pathlib, statistics, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
from engine import panel
import cell as C

D = ROOT / "data"
T0 = calendar.timegm(time.strptime("2026-08-22", "%Y-%m-%d"))
T1 = calendar.timegm(time.strptime("2026-12-19 12:00", "%Y-%m-%d %H:%M"))   # first recorded close is 12-20 04:59Z
DAY = lambda ts: time.strftime("%Y-%m-%d", time.gmtime(ts))

BANDS = {"NO 0-5": ("no", 0, 5), "NO 5-10": ("no", 5, 10), "YES 90-95": ("yes", 90, 95), "YES 95-100": ("yes", 95, 100),
         "NO 0-10": ("no", 0, 10), "YES 90-100": ("yes", 90, 100)}


def sample_events(sample):
    if sample == "recorded":
        return panel.frames(D), lambda c: c > T1
    if sample == "looked":
        return panel.history_frames(D), lambda c: T0 <= c <= T1
    if sample == "holdout":
        return panel.history_frames(D), lambda c: c < T0
    raise SystemExit(sample)


def rungs_of(picked, keep, spread=5.0):
    """{(series,event): {"close","rows":[{side,mid,ya,yb,net,hit,size,fav}]}} for rungs in a wing, both sides."""
    out = {}
    for (s, ev), rec in picked.items():
        if not keep(rec["close"]):
            continue
        rows = []
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100, 6) > spread + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            if mid <= 10:
                side = "no"
            elif mid >= 90:
                side = "yes"
            else:
                continue
            net, size, px = C.score(r, side)
            rows.append({"side": side, "mid": mid, "px": px, "net": net, "size": size,
                         "fav_won": (1.0 - r["pay"]) if side == "no" else r["pay"], "id": r["id"], "fee": C.fee_per_contract(px, r["mult"]) * 100})
        if rows:
            out[(s, ev)] = {"close": rec["close"], "rows": rows}
    return out


def cell_events(wing, band):
    side, lo, hi = BANDS[band][0], BANDS[band][1], BANDS[band][2]
    ev = []
    for (s, e), rec in wing.items():
        rs = [r for r in rec["rows"] if r["side"] == side and lo <= r["mid"] < hi + (1e-9 if hi == 100 else 0)]
        if side == "no":
            rs = [r for r in rs if lo <= r["mid"] < hi]
        if rs:
            ev.append({"series": s, "event": e, "close": rec["close"], "day": DAY(rec["close"]),
                       "net": statistics.fmean(r["net"] for r in rs), "rungs": len(rs),
                       "lost": sum(1 for r in rs if r["fav_won"] < 0.5), "exp_lost": sum(1 - r["px"] for r in rs),
                       "sizes": [r["size"] for r in rs], "fee": statistics.fmean(r["fee"] for r in rs),
                       "gross": statistics.fmean(r["net"] + r["fee"] for r in rs), "win": statistics.fmean(100 * (1 - r["px"]) for r in rs)})
    return sorted(ev, key=lambda e: (e["close"], e["series"]))


def line(label, ev):
    if not ev:
        return f"| {label} | 0 | 0 | 0 | | | | | | | | |"
    days = C.by_day(ev)
    dv = [v for _, v in days]
    st = C.stats(dv)
    h1, h2 = C.halves(dv)
    lost_r = sum(e["lost"] for e in ev)
    n_r = sum(e["rungs"] for e in ev)
    exp_r = sum(e["exp_lost"] for e in ev)
    lost_ev = sum(1 for e in ev if e["lost"])
    # break-even loss rate per rung: gross win (1-ask) minus fee over the full 100c risk at the ask: q* = (win - fee)/(win + (100 - win))
    be = statistics.fmean(e["win"] - e["fee"] for e in ev) / 100.0
    return (f"| {label} | {len(dv)} | {len(ev)} | {n_r} | {C._c(st['mean'])} | {C._t(st['t'])} | {st['lost']} | {C._c(st['worst'], '{:+.1f}c')} | "
            f"{lost_r} ({lost_ev} ev) / {exp_r:.1f} | {100 * be:.2f}% | {C._c(h1)} / {C._c(h2)} | first close day {days[0][0]} |")


HEAD = ("| cell | close days | events | rungs | net / day | t | losing days | worst day | losing rungs (events) / expected at the ask "
        "| break-even loss rate | first half / second half | |\n|---|---|---|---|---|---|---|---|---|---|---|---|")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", required=True)
    ap.add_argument("--series", default="KXDIESELD,KXAAAGASD")
    ap.add_argument("--windows", default="0.5-1.5,1.5-3,3-6,6-24")
    ap.add_argument("--bands", default=",".join(BANDS))
    a = ap.parse_args()
    if a.sample == "holdout":
        idea = ROOT / "research" / "ideas" / "PASSTHROUGH-435.md"
        if not idea.exists() or "PRE-REGISTERED BEFORE THE HOLD-OUT WAS RUN" not in idea.read_text(encoding="utf-8"):
            raise SystemExit("REFUSED: the hold-out is run only after PASSTHROUGH-435.md carries its pre-registration")
    series = a.series.split(",")
    wins = {w: tuple(float(x) for x in w.split("-")) for w in a.windows.split(",")}
    results = C.binary(panel.outcomes(D))
    frames, keep = sample_events(a.sample)
    got = C.collect(frames, results, series, wins)
    print(f"sample {a.sample}; series {series}; fee: ceil(0.07*100*P*(1-P)) per 100 lot; entry = newest frame inside each window (spread <= 5c)")
    nclose = sorted({rec['close'] for w in got.values() for rec in w.values() if keep(rec['close'])})
    print(f"events' close days in sample: {len({DAY(c) for c in nclose})}; FIRST CLOSE DAY USED {DAY(nclose[0]) if nclose else '-'}, last {DAY(nclose[-1]) if nclose else '-'}")
    tried = 0
    for w in wins:
        wing = rungs_of(got[w], keep)
        print(f"\n### window {w} h before the close; frame hours-to-close of the picked frames (median): "
              f"{statistics.median([(r['close'] - r['ts']) / 3600 for r in got[w].values() if keep(r['close'])] or [float('nan')]):.2f}")
        print(HEAD)
        for sset, name in ((series, "pool"),) + tuple(([s], s) for s in series if len(series) > 1):
            for b in a.bands.split(","):
                ev = [e for e in cell_events(wing, b) if e["series"] in sset]
                print(line(f"{name} {b}", ev)); tried += 1
    print(f"\ncells printed (counts toward --tried): {tried}")
