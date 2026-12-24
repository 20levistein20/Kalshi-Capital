"""(1) How much of the RBOB lag-window rise the D-anchor margin absorbs: I1 = x_D - RBOB(d0-6d); when retail does not follow, I1 falls instead of
the model predicting a rise. (2) The pre-registered centres for the kill rule: at the last anchored frame at least 6.0 days before the 12-28 AAA
print (taken as 12-28 14:00Z), the W-28 model centre under I1, hand-in-force, 0.75 and 0.93, and the ladder crossing; printed so the rule can be
scored on the print without re-deciding anything."""
import json, sys, statistics as st, datetime
sys.path.insert(0, __file__.rsplit("/", 1)[0])
from common import *
j = json.load(open("02_implied_margin_per_frame.json")); rows = j["rows"]
byd = {}
for r in rows: byd.setdefault(r["d0"], []).append(r)
print("=== (1) per D date: n frames, first/last x_D, RBOB(d0-6d), I1 (cents for levels)")
for d in sorted(byd):
    rs = byd[d]
    print(datetime.date.fromordinal(d).isoformat(), len(rs), f"x_D {rs[0]['xD']:.4f}->{rs[-1]['xD']:.4f}  RBOB lag6 {rs[0]['rbob_lag6']:.4f}->{rs[-1]['rbob_lag6']:.4f}  I1 {rs[0]['I1_m']:.3f}->{rs[-1]['I1_m']:.3f}  hand {rs[0]['hand_m']}->{rs[-1]['hand_m']}  I_W {rs[0]['I_W']}->{rs[-1]['I_W']}")
a, b = rows[0], rows[-1]
dx, dr = 100 * (b["xD"] - a["xD"]), 100 * (b["rbob_lag6"] - a["rbob_lag6"])
print(f"\nfirst anchored frame {a['t']} -> newest {b['t']}: x_D {dx:+.2f}c; RBOB lag-6 level {dr:+.2f}c; I1 {100*(b['I1_m']-a['I1_m']):+.2f}c")
d1 = [r for r in rows if r["d0"] == min(byd)]; 
d22, d24 = byd[sorted(byd)[1]][-1], byd[sorted(byd)[-1]][-1]
print(f"last frame of D-22 -> last frame of D-24: x_D {100*(d24['xD']-d22['xD']):+.2f}c; RBOB lag-6 {100*(d24['rbob_lag6']-d22['rbob_lag6']):+.2f}c; I1 {100*(d24['I1_m']-d22['I1_m']):+.2f}c "
      f"=> of a {100*(d24['rbob_lag6']-d22['rbob_lag6']):.1f}c rise in the lagged wholesale the anchor passed {100*(d24['xD']-d22['xD']):.1f}c to retail; the margin read took the rest ({-100*(d24['I1_m']-d22['I1_m']):.1f}c) as 'margin'")

print("\n=== (2) pre-registered centres at the last anchored frame >= 6.0 days before the 12-28 print (12-28 14:00Z)")
t_print = datetime.datetime(2026, 12, 28, 14, 0, tzinfo=UTC).timestamp()
cut = t_print - 6 * 86400
cand = [r for r in rows if r["ts"] <= cut]
r = cand[-1]
print("frame", r["t"], "(last anchored frame at or before", T(cut), ")")
cx = r["cxW"]
for name in ("m075", "m093", "hand", "I1", "S93", "S75"):
    p = r[name]; print(f"  {name:5s} margin {p['m']:.3f} centre {p['mu']:.4f} shift {p['shift_c']:+.2f}c (need {p['need_c']:.2f}c) gate {p['gate']}")
print(f"  ladder crossing {cx:.4f}")
mu_I = r["I1"]["mu"]
print(f"  I1 centre {mu_I:.4f} vs ladder {cx:.4f}: midpoint {0.5*(mu_I+cx):.4f}; the I1 centre beats the ladder iff the 12-28 print is on I1's side of the midpoint (print > {0.5*(mu_I+cx):.4f})")
json.dump({"frame": r["t"], "cx": cx, "centres": {n: r[n] for n in ("m075", "m093", "hand", "I1", "S93", "S75")}}, open("05_prereg_centres.json", "w"), indent=1)
