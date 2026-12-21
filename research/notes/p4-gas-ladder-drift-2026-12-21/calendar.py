"""Frozen-state eligibility calendar for the next 5 days (a PROJECTION, not a measurement).

Assumptions, all printed: the last recorded frame's prices stay frozen (anchor level = the D ladder's last 0.5 crossing, the
weekly ladder's crossing, density and spread as at that frame); RBOB stays at its last ref after the last bar; listing pattern as
recorded (a daily ladder lists about 13:05Z the day before its date and closes 04:59Z on its date; the weekly one stays
until its own date 04:59Z); no AAA prints are available. Uses the bot's own functions (crossing, carry_forward, margin_view).
Run: python3 research/notes/p4-gas-ladder-drift-2026-12-21/calendar.py"""
import datetime
import gzip
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import strategies.p4_fuel.p4_gas_ladder_drift as G  # noqa: E402
from engine.model import Market  # noqa: E402
from engine.perptape import PerpHistory  # noqa: E402
from engine.fees import kalshi_fee  # noqa: E402

U = datetime.timezone.utc
fmt = lambda t: datetime.datetime.fromtimestamp(t, U).strftime("%a %m-%d %H:%MZ")  # noqa: E731
last = sorted((ROOT / "data" / "snaps").glob("*/*.json.gz"))[-1]
snap = json.load(gzip.open(last, "rt"))
t_last = snap["ts"]


def event_rows(series, day):
    ms = [Market(m) for m in snap["markets"] if m["series"] == series]
    ms = [m for m in ms if G.parse_id(m.id) and G.parse_id(m.id)[1] == day]
    return sorted(((float(m.strike["floor"]), G.rung_value(m), m) for m in ms), key=lambda r: r[0])


days = {s: sorted({G.parse_id(m["id"])[1] for m in snap["markets"] if m["series"] == s and G.parse_id(m["id"])}) for s in (G.DAILY, G.WEEKLY)}
d_rows = event_rows(G.DAILY, days[G.DAILY][0])
w_day = days[G.WEEKLY][0]
w_rows = event_rows(G.WEEKLY, w_day)
cxd, cxw = G.crossing(d_rows), G.crossing(w_rows)
bars = json.load(open(ROOT / "data" / "meta" / "perp_bars.json"))[G.WHOLESALE]
bars = [r for r in bars if r[0] <= t_last]
cand = json.load(open(ROOT / "data" / "cache" / "perp_candles.json"))
ph = PerpHistory(None, {G.WHOLESALE: bars}, {"candles": {G.WHOLESALE: [r for r in cand["candles"][G.WHOLESALE] if r[0] <= t_last]}})


class Stub:
    now = t_last + 1.0

    def perp_hist(self, tk, field="mid", res="tape", n=None, und=False):
        return ph.series(tk, field, res, n)

    def perp(self, tk):
        return {"ref": bars[-1][2], "cs": 1.0}


class Q(dict):
    __getattr__ = dict.get


Stub.perp = lambda self, tk: Q(ref=bars[-1][2], cs=1.0)
curve = G.wholesale_curve(Stub())
p = G.GasLadderDrift().p
margin = p.margin
print(f"last frame {fmt(t_last)}: D crossing {cxd['x']:.4f} (anchor, held flat), W {fmt(0) if False else ''}day {w_day} crossing {cxw['x']:.4f}, dens {cxw['dens']:.2f}/$, half-spread {cxw['hs']:.3f}, RBOB last ref {bars[-1][2]}")
print(f"margin {margin}, lag {p.lag_days}, k_up {p.k_up}, k_down {p.k_down}, margin_z {p.margin_z}; no prints assumed\n")
print("day | window (UTC)                | anchor event | beyond | h | mu    | shift  | need  | gate")
d0day = days[G.DAILY][0]
start = G.datetime.date(2026, 12, 22).toordinal()
for day in range(start, start + 5):
    for label, a, b, anchor_day in (("00:00-04:59", 0.0, 4.98, day), ("05:00-13:04", 5.0, 13.07, None), ("13:05-23:59", 13.08, 24.0, day + 1)):
        t = G.day_ts(day) + (a + b) / 2 * 3600
        if anchor_day is None:
            print(f"{datetime.date.fromordinal(day)} | {label} no daily ladder open |  -  | - | - | - | - | - | no_anchor (no_open_daily)")
            continue
        if w_day <= anchor_day:
            print(f"{datetime.date.fromordinal(day)} | {label} | D {datetime.date.fromordinal(anchor_day)} | none (weekly date {datetime.date.fromordinal(w_day)} <= anchor) | - | - | - | - | no_events_beyond")
            continue
        mu, sens = G.carry_forward(cxd["x"], anchor_day, w_day, curve, p, margin)
        shift = mu - cxw["x"]
        fee = kalshi_fee(0.5, 100) / 100.0
        need = max(p.min_shift, (fee + cxw["hs"]) / cxw["dens"] + p.margin_z * p.margin_sd * sens + p.interp)
        gate = "shift_small" if abs(shift) < need else ("gap_too_big" if abs(shift) > p.max_gap else "passes shift/gap -> edge+size gates (needs live prices)")
        print(f"{datetime.date.fromordinal(day)} | {label} | D {datetime.date.fromordinal(anchor_day)} | W {datetime.date.fromordinal(w_day)} | {w_day - anchor_day} | {mu:.4f} | {shift * 100:+.2f}c | {need * 100:.2f}c | {gate}")
