"""Does a time-series forecast of the AAA print beat the weekly / monthly ladder's own centre? (Fable audit, 2026-12-30)

Read-only: engine.panel (Kalshi history candles, recorded frames, settlement prints). No venue call, no account tool.
For every settled KXAAAGASW / KXDIESELW / KXAAAGASM event and every day h = 1..12 before its print date:
  decision instant T = 17:00Z of that day (the day's AAA print is public by then; the daily ladder that carries it
  settled hours before);
  ladder centre  = the 0.5 crossing of the event's YES mids at the first frame in [T, T+3h] (linear between the two
                   rungs that bracket 0.5, both with a spread of 30c or less);
  forecasts      = RW (the last print), AR (last print + last daily change x sum(phi^j), phi the lag-1 autocorrelation
                   of daily changes fitted ONLY on prints dated <= the decision day, clipped to [0, 0.95]),
                   AR3 (the same with the mean of the last three changes).
Scored against the event's settlement print. Unit: the event (one weekly print); horizons of one event are NOT independent.
Run: python3 research/notes/code/fable_fuel_centre_vs_momentum.py > research/notes/code/fable_fuel_centre_vs_momentum.out.txt
"""
import collections
import datetime
import math
import statistics as st
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
UTC = datetime.timezone.utc
TARGETS = ("KXAAAGASW", "KXDIESELW", "KXAAAGASM")
DAILY = {"gas": "KXAAAGASD", "diesel": "KXDIESELD"}


def daily_prints(pr, series):
    out = {}
    for v in pr.values():
        if v.get("series") == series and v.get("v") is not None and v.get("close"):
            out[datetime.datetime.fromtimestamp(v["close"], UTC).date()] = v["v"]
    return dict(sorted(out.items()))


def centre(rs):
    pts = []
    for k, yb, ya in sorted(rs):
        if yb is None and ya is None:
            continue
        b = yb if yb is not None else 0.0
        a = ya if ya else 1.0
        pts.append((k, (a + b) / 2, a - b))
    for (k0, p0, s0), (k1, p1, s1) in zip(pts, pts[1:]):
        if p0 >= 0.5 > p1 and s0 <= 0.3 and s1 <= 0.3:
            return k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1)
    return None


def forecast(vals, h, kind):
    dd = [b - a for a, b in zip(vals, vals[1:])]
    if kind == "rw":
        return vals[-1]
    den = sum(a * a for a in dd[:-1]) or 1.0
    phi = max(0.0, min(0.95, sum(a * b for a, b in zip(dd, dd[1:])) / den))
    state = dd[-1] if kind == "ar" else sum(dd[-3:]) / 3
    return vals[-1] + state * sum(phi ** j for j in range(1, h + 1))


def rmse(e):
    return 100 * math.sqrt(sum(a * a for a in e) / len(e))


def main():
    pr = panel.prints(DATA)
    day = {u: daily_prints(pr, s) for u, s in DAILY.items()}
    rows, meta = collections.defaultdict(dict), {}
    for src in (panel.history_frames(DATA), panel.frames(DATA)):
        for fr in src:
            for m in fr.get("markets") or []:
                if m.get("series") in TARGETS and (m.get("strike") or {}).get("floor") is not None:
                    rows[m["event"]].setdefault(fr["ts"], []).append((m["strike"]["floor"], m.get("yb"), m.get("ya")))
                    meta[m["event"]] = (m["series"], m.get("close"))
    res = []
    for ev, (series, close) in meta.items():
        p = pr.get(ev)
        if not p or p.get("v") is None:
            continue
        und = "gas" if "GAS" in series else "diesel"
        cd = datetime.datetime.fromtimestamp(close, UTC).date()
        tss = sorted(rows[ev])
        for h in range(1, 13):
            d = cd - datetime.timedelta(days=h)
            t = datetime.datetime(d.year, d.month, d.day, 17, tzinfo=UTC).timestamp()
            vals = [v for dt, v in day[und].items() if dt <= d]
            fr = [x for x in tss if t <= x <= t + 3 * 3600]
            if len(vals) < 30 or d not in day[und] or not fr:
                continue
            c = centre(rows[ev][fr[0]])
            if c is not None:
                res.append({"S": series, "h": h, "tgt": p["v"], "c": c, "rw": vals[-1],
                            "ar": forecast(vals, h, "ar"), "ar3": forecast(vals, h, "ar3"), "ev": ev})
    for und, s in DAILY.items():
        v = list(day[und].values())
        d = [b - a for a, b in zip(v, v[1:])]
        m = st.mean(d)
        acf = [sum((d[i] - m) * (d[i + k] - m) for i in range(len(d) - k)) / sum((a - m) ** 2 for a in d) for k in (1, 2, 3, 7)]
        print(f"{s}: {len(v)} daily prints {min(day[und])} to {max(day[und])}; sd of the daily change {100 * st.pstdev(d):.2f}c; "
              f"autocorrelation of daily changes lag 1/2/3/7: {' / '.join(f'{a:.2f}' for a in acf)}")
    print(f"\nobservations {len(res)} on {len({r['ev'] for r in res})} settled events. rmse in cents against the settlement print.")
    for series in TARGETS:
        print(f"\n{series}")
        print("  days out | events | ladder centre | AR | AR3 | RW (last print) | AR closer than the ladder | slope of (print - centre) on (AR - centre) | ladder bias")
        for h in range(1, 13):
            x = [q for q in res if q["S"] == series and q["h"] == h]
            if len(x) < 3:
                continue
            el, ea, e3, er = ([q["tgt"] - q[k] for q in x] for k in ("c", "ar", "ar3", "rw"))
            u = [q["ar"] - q["c"] for q in x]
            den = sum(a * a for a in u)
            slope = sum(a * b for a, b in zip(u, el)) / den if den else float("nan")
            print(f"  {h:8d} | {len(x):6d} | {rmse(el):13.2f} | {rmse(ea):5.2f} | {rmse(e3):5.2f} | {rmse(er):15.2f} | "
                  f"{sum(abs(a) < abs(b) for a, b in zip(ea, el)):2d} of {len(x):2d} | {slope:+.2f} | {100 * st.mean(el):+.2f}c")


if __name__ == "__main__":
    main()
