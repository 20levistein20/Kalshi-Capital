"""Task 2 (P4-06), dollars: if the closed-book mid-vs-ref bias (-7.39c on RBOB mid; the bot reads REF, so 0 in fact) HAD entered W-28's model centre, what would it
do to the model's own fair on the held YES 118 x >3.34 and YES 14 x >3.36, and to the order/exit logic?  Uses the bot's survival()/candidates() fair formula
(fair = f(k - trust*shift), clipped to rung mid +- fair_cap).  These are MODEL fairs, not P&L: the held legs settle on the 12-28 print, whatever the model says."""
import copy, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from h import *

frames = load_frames(); N = len(frames) - 1
f6 = fills_of("P4-06")
i0 = next(i for i, f in enumerate(frames) if f["ts"] >= ACC6["born"])
base = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0)
for i in range(i0, N):
    base.step(frames, i, params={"margin": margin_at(frames[i]["ts"])})
bot = G.GasLadderDrift({"margin": 0.75}); p = bot.p
rep = Rep(G.GasLadderDrift, "P4-06", f6, 1250.0); rep.mem = copy.deepcopy(base.mem)
ctx = rep.ctx_at(frames, N)
evs = bot.open_events(ctx, {})
w28 = [e for e in evs.values() if e["ser"] == G.WEEKLY][0]
d_ev = min((e["close"], ev) for ev, e in evs.items() if e["ser"] == G.DAILY)[1]
anchor = G.crossing(evs[d_ev]["rows"])["x"]; d0 = evs[d_ev]["day"]
curve = G.wholesale_curve(ctx)
cx = G.crossing(w28["rows"])
f = G.survival(w28["rows"])
held = {k: q for k, q in ctx.positions.items() if q.q > 0}
print("held:", {k[-12:]: (q.q, round(q.avg, 4)) for k, q in held.items()}, "| W-28 crossing", round(cx["x"], 4), "| bids of the held rungs:", {m.id[-6:]: (m.yb, m.ya) for _k, _v, m in w28["rows"] if m.id[-6:] in ("3.3400", "3.3600")})
BIAS = -0.0739
for param_margin in (0.75, 0.93):
    margin, _med, _n = G.margin_view(rep.mem["prt"], curve, G.GasLadderDrift({"margin": param_margin}).p)       # the margin the bot really uses (prior shrunk with the 3 prints)
    print(f"\n margin param {param_margin} -> effective {margin:.4f}")
    mu0, sens0 = G.carry_forward(anchor, d0, w28["day"], curve, p, margin)
    need0 = max(p.min_shift, (ctx.fee(w28["rows"][cx["b"]][2].id, 0.5, 100) / 100.0 + cx["hs"]) / cx["dens"] + p.margin_z * p.margin_sd * sens0 + p.interp)
    def flips(dv):
        cc = (curve[0], [v + dv for v in curve[1]], curve[2])
        mu, sens = G.carry_forward(anchor, d0, w28["day"], cc, p, margin)
        need = max(p.min_shift, (ctx.fee(w28["rows"][cx["b"]][2].id, 0.5, 100) / 100.0 + cx["hs"]) / cx["dens"] + p.margin_z * p.margin_sd * sens + p.interp)
        sh = mu - cx["x"]
        return sh <= -need and abs(sh) >= need
    flip_dv = next((-0.001 * j for j in range(1, 2000) if flips(-0.001 * j)), None)      # scan 0.1c steps downward: the need depends on the walk direction, so no bisection
    for lab, dv in (("as is (reads ref)", 0.0), ("bar-mid (-7.39c) in ALL W-28 lookups [counterfactual upper bound]", BIAS), (f"{100*flip_dv:.1f}c in all lookups (first 0.1c step of a uniform lookup move that flips an exit)", flip_dv)):
        cc = (curve[0], [v + dv for v in curve[1]], curve[2])
        mu, sens = G.carry_forward(anchor, d0, w28["day"], cc, p, margin)
        shift = mu - cx["x"]
        need = max(p.min_shift, (ctx.fee(w28["rows"][cx["b"]][2].id, 0.5, 100) / 100.0 + cx["hs"]) / cx["dens"] + p.margin_z * p.margin_sd * sens + p.interp)
        tot, parts = 0.0, []
        for tok, q in held.items():
            k = float(tok.split("-")[-1].split(":")[0]); m = next(m for kk, v, m in w28["rows"] if abs(kk - k) < 1e-9); v = next(v for kk, v, m in w28["rows"] if abs(kk - k) < 1e-9)
            v = f(k) if v is None else v          # >3.36 has no bid today (rung_value None): the bot would skip it in candidates(); the survival curve stands in for its mid here
            fair = min(v + p.fair_cap, max(v - p.fair_cap, f(k - p.trust * shift)))
            parts.append((k, v, round(fair, 4), q.q)); tot += q.q * fair
        flip = shift <= -need and abs(shift) >= need
        print(f"  {lab:70s} centre {mu:.4f} shift {100*shift:+.2f}c need {100*need:.2f}c -> {'THESIS-FLIP EXIT' if flip else 'no exit'}; model fair of held legs (rung mid -> fair, qty): {parts}; sum qty*fair ${tot:.2f}")
