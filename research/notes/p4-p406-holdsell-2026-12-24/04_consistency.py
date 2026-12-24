"""(2c) Table: is the centre 3.3401 (bot's 12-24 22:23Z value; the desk quotes 3.3395 from 15:13Z) consistent with (i) last print minus realised decay,
(ii) the ladder, (iii) RBOB-implied pass-through with the bot's own lag/speed? Plus the daily path 12-21..12-24 and the D-next vs W-28 slope per AAA day."""
import json, pathlib, sys, copy, datetime
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import *

S = json.load(open(HERE / "01_series.json"))
HS = json.load(open(HERE / "02_history_stats.json"))
M = json.load(open(HERE / "03_model_mechanics.json"))
pr, _ = load_prints()
mid = {d: sum(v) / 2 for d, v in pr.items()}
last_d = max(mid); last = mid[last_d]
tgt = datetime.date(2026, 12, 28)
h = (tgt - last_d).days
frames, fills = C.frames_fills()
fr = frames[-1]
ctx = H.Ctx(frames, len(frames) - 1, {}, {})
bot = G.GasLadderDrift({})
curve = G.wholesale_curve(ctx)
p = bot.p
m0 = M["margin_075"]
mu75, mu93, wx, ax = M["centre_075"], M["centre_093"], M["w28_x"], M["anchor_x"]
sdl = [r for r in S if r["t"] == T(fr["ts"])][0]["w28_sd"]
print(f"latest frame {T(fr['ts'])}Z; last print {last_d} {last:.4f}; h to 12-28 = {h} d; W-28 ladder fitted sd {100*sdl:.2f}c (OLS over {[r for r in S][-1]['w28_n']} two-sided rungs)")
D = HS["drifts_c_per_day"]
e7 = HS["errors"]["4|persistence + trailing 7-day drift"]; e0 = HS["errors"]["4|persistence (zero drift)"]
e14 = HS["errors"]["4|persistence + trailing 14-day drift"]; e3 = HS["errors"]["4|persistence + trailing 3-day drift"]
print(f"4-day-ahead error sd (c, overlapping, n_eff in brackets): zero drift {e0['sd']:.2f} [{e0['n_eff']:.0f}], 3d drift {e3['sd']:.2f} [{e3['n_eff']:.0f}], 7d drift {e7['sd']:.2f} [{e7['n_eff']:.0f}], 14d drift {e14['sd']:.2f} [{e14['n_eff']:.0f}]")

# model carried from the LAST PRINT with the bot's lag and speeds (instead of from the D-25 ladder crossing)
d0 = last_d.toordinal()
rows = []
def cf(level, margin, **kw):
    pp = copy.copy(p)
    for k, v in kw.items():
        setattr(pp, k, v)
    return G.carry_forward(level, d0, tgt.toordinal(), curve, pp, margin)[0]

sd_ref = e7["sd"] / 100.0      # the 4-day-ahead error sd of persistence+7d drift: the yardstick for "within noise"
def row(label, v, note=""):
    rows.append((label, v, note))

row("A. last print 3.3525 (zero drift)", last)
for w in (3, 7, 14, 30, 54):
    row(f"A. last print + 4 x trailing {w}-day drift ({D[str(w)]:+.2f}c/d)", last + h * D[str(w)] / 100.0)
row("A. last print + 4 x in-sample 11-01..12-24 drift (-1.55c/d) [look-ahead]", last + h * HS["errors"]["4|insample"]["drift_c_per_day"] / 100.0)
row("B. W-28 ladder 0.5 crossing (22:23Z)", wx)
row("B. D-25 ladder crossing + 3 d x W-28 slope  (= W-28)", wx)
row("B. D-25 crossing (3.3481), flat to 12-28", ax)
row(f"C. bot centre @0.75 from D-25 anchor (margin {m0})", mu75)
row("C. bot centre @0.93 from D-25 anchor", mu93)
row("C'. bot lag/speeds from the LAST PRINT 3.3525, margin 0.75", cf(last, m0))
row("C'. same, margin 0.93", cf(last, 0.9304))
row("C'. same, margin 0.75, lag_days 4 (band edge)", cf(last, m0, lag_days=4.0))
row("C'. same, margin 0.75, k_down 0.08 (counterfactual 3.6x)", cf(last, m0, k_down=0.08))
row("C'. same, margin 0.75, k_down 0.30 (counterfactual 14x)", cf(last, m0, k_down=0.30))
print(f"\n{'forecast of the 12-28 print / centre':74s} value    vs centre@0.75   in ladder sd   in 7d-drift sd ({100*sd_ref:.2f}c)")
for lab, v, note in rows:
    d = 100 * (mu75 - v)
    print(f"{lab:74s} {v:.4f}  {d:+6.2f}c      {d/(100*sdl):+5.1f}          {d/(100*sd_ref):+5.2f}")
print("column = (centre@0.75 - row) in c; ladder sd and 7d-drift sd are yardsticks (descriptive), not tests. Rows A move 1:1 with the drift window chosen.")

# daily path (frame nearest 22:20Z of each day) 12-21..12-24
print("\n=== path of each reading, last frame of each UTC day (centre only when a D event is open) ===")
print("day    last print (mid)  persist+7d drift | W-28 x   D-next(day)      slope c/day (W28-Dnext)/(days) | centre.75  centre.93 | RBOB ref")
byday = {}
for r in S:
    if r.get("w28_x"):
        byday.setdefault(r["t"][:5], []).append(r)
daypts = {}
for d, rs in byday.items():
    r = [x for x in rs if x.get("mu_0.75") is not None][-1] if any(x.get("mu_0.75") is not None for x in rs) else rs[-1]
    r = rs[-1] if rs[-1].get("mu_0.75") is not None else r
    lp = datetime.date.fromisoformat(r["print_date"])
    d7 = (mid[lp] - mid[lp - datetime.timedelta(7)]) / 7
    f7 = mid[lp] + (tgt - lp).days * d7
    nd = datetime.date.fromordinal(r["d_day"]) if r.get("d_day") else None
    sl = ((r["w28_x"] - r["d_x"]) / (tgt - nd).days) if nd else None
    daypts[d] = {"t": r["t"], "lp": mid[lp], "f7": f7, "w28": r["w28_x"], "dx": r.get("d_x"), "mu75": r.get("mu_0.75"), "mu93": r.get("mu_0.93"), "rbob": r["rbob_ref"], "slope": sl}
    print(f"{d} {r['t'][6:]}Z {mid[lp]:.4f} ({lp.strftime('%m-%d')})  {f7:.4f}         | {r['w28_x']:.4f}  {('%.4f' % r['d_x']) if r.get('d_x') else '   -   '} ({nd.strftime('%m-%d') if nd else '--'})   {('%+.2f' % (100*sl)) if sl is not None else '  -  ':>6}                      | {('%.4f' % r['mu_0.75']) if r.get('mu_0.75') else '  -   '}   {('%.4f' % r['mu_0.93']) if r.get('mu_0.93') else '  -   '} | {r['rbob_ref']:.4f}")
k = sorted(daypts)
a, b = daypts[k[0]], daypts[k[-1]]
print(f"\nmoves {k[0]} {a['t'][6:]}Z -> {k[-1]} {b['t'][6:]}Z (c):  W-28 ladder {100*(b['w28']-a['w28']):+.2f}   centre@0.75 {100*(b['mu75']-a['mu75']):+.2f}   centre@0.93 {100*(b['mu93']-a['mu93']):+.2f}   "
      f"last print {100*(b['lp']-a['lp']):+.2f}   persist+7d-drift forecast {100*(b['f7']-a['f7']):+.2f}   RBOB ref {100*(b['rbob']-a['rbob']):+.2f}")
# matched windows for the trader's numbers
def at(t):
    return min(S, key=lambda r: abs(r["ts"] - t))
t1 = datetime.datetime(2026, 12, 23, 17, 27, tzinfo=UTC).timestamp(); t2 = datetime.datetime(2026, 12, 24, 18, 20, tzinfo=UTC).timestamp()
r1, r2 = at(t1), at(t2)
print(f"\ntrader window 12-23 17:27Z -> 12-24 18:20Z (frames {r1['t']} and {r2['t']}): RBOB ref {r1['rbob_ref']:.4f}->{r2['rbob_ref']:.4f} ({100*(r2['rbob_ref']-r1['rbob_ref']):+.2f}c); "
      f"W-28 crossing {r1['w28_x']:.4f}->{r2['w28_x']:.4f} ({100*(r2['w28_x']-r1['w28_x']):+.2f}c); centre@0.75 {r1['mu_0.75']:.4f}->{r2['mu_0.75']:.4f} ({100*(r2['mu_0.75']-r1['mu_0.75']):+.2f}c) "
      f"[centre anchor changed D-24 -> D-25 in between]")
t0 = datetime.datetime(2026, 12, 24, 6, 35, tzinfo=UTC).timestamp(); r0 = at(t0)
print(f"desk window 12-24 06:35Z -> 18:20Z (frame {r0['t']}): W-28 {r0['w28_x']:.4f}->{r2['w28_x']:.4f} ({100*(r2['w28_x']-r0['w28_x']):+.2f}c) -- the -0.2c the trader quotes; RBOB ref {r0['rbob_ref']:.4f}->{r2['rbob_ref']:.4f} ({100*(r2['rbob_ref']-r0['rbob_ref']):+.2f}c)")
live = [r for r in S if r["ts"] >= datetime.datetime(2026, 12, 24, 18, 17, tzinfo=UTC).timestamp()]
print(f"RBOB perp ref: 18:17Z {live[0]['rbob_ref']:.4f}; from 18:48Z to 22:23Z it is frozen at {sorted(set(r['rbob_ref'] for r in live[1:]))} ({len(live)-1} frames; bid/ask 2.4166/2.4336 = closed market). The bot reads this stale ref for 'now' but lag 6 d keeps it out of the 12-28 centre anyway.")

# D-ladder vs print at ~1 day: first frame in which each D event had a crossing, and the last frame before close
print("\n=== D-ladder crossing at listing (~24 h ahead) and at the last frame before close vs the print (c, mid of bracket) ===")
for ev, dd in (("DEC22", datetime.date(2026, 12, 22)), ("DEC23", datetime.date(2026, 12, 23)), ("DEC24", datetime.date(2026, 12, 24))):
    rs = [r for r in S if r.get("d_ev") == ev and r.get("d_x")]
    if not rs:
        continue
    f, l = rs[0], rs[-1]
    print(f"D-{ev[3:]}: first {f['t']}Z {f['d_x']:.4f} ({100*(f['d_x']-mid[dd]):+.2f}c)  last {l['t']}Z {l['d_x']:.4f} ({100*(l['d_x']-mid[dd]):+.2f}c)  print {mid[dd]:.4f}")
rs = [r for r in S if r.get("d_ev") == "DEC25" and r.get("d_x")]
print(f"D-25: first {rs[0]['t']}Z {rs[0]['d_x']:.4f}   latest {rs[-1]['t']}Z {rs[-1]['d_x']:.4f}   (print due ~12-25 14:17Z)")
json.dump({"rows": rows, "daypts": daypts, "sd_ladder_c": 100 * sdl, "sd_ref_c": 100 * sd_ref}, open(HERE / "04_consistency.json", "w"), indent=1, default=str)
