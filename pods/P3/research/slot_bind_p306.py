"""P3-06 max_resting slot-binding replay (condition (b) of the W52 max_days rule). PM Ilse Varga, 2026-12-13.

Pre-registered (decisions.jsonl, 12-13 13:10Z): seat a max_days 7 -> 3 mutant only if BOTH
  (a) at >= 60 fill events, filled qty beyond 72 h is still < 5%  (fill_tau_p306.py), and
  (b) a per-snapshot replay of candidates() shows max_resting (16) binding while a <= 72 h candidate was cut
      in >= 10% of snapshots.
This is (b). It walks every recorded snapshot in time order and replays P3-06's OWN candidates() (seated PARAMS)
and the on_tick slot loop against a simulated resting book:
  - models = proxy (failopen_p3.py: spot = KXBTCD/KXETHD 50% crossing, sigma = max(20%, DVOL now)); index: none;
  - manage(): cancel near close (< min_hours); fade when the YES ask >= y0 + fade_up -> market done until close;
  - ttl: an order lives `ttl` snapshots (the order's `exp` counts the engine's slow tick, ~30 min = one snapshot);
  - placement: walk candidates in edge order, stop at max_new or len(live)+len(fresh) >= max_resting.
A snapshot is BOUND when the walk stopped on the slot cap while a not-placed candidate with tau <= 72 h remained.
Bias, stated: no fills (a filled order frees its slot: overstates occupancy), no per-subject/market dollar room
(skips would leave slots free: overstates occupancy), 30-min instead of 2-min ticks (fewer fades seen: overstates
occupancy; fewer placement passes: understates it). Net: an UPPER bound on binding. If it is < 10%, (b) fails.
Validation printed: simulated live count/taus at the last snapshot vs the bot's real data/accounts orders now.
The rule's words count a snapshot BOUND whatever holds the 16 slots; max_days 3 can only help when one of them is
held at tau > 72 h, so that mechanism count is printed too and is the one the decision uses.
Usage (from the repo root): python3 pods/P3/research/slot_bind_p306.py
"""
import glob, gzip, json, sys

sys.path.insert(0, ".")
sys.path.insert(0, "pods/P3/research")
from types import SimpleNamespace as NS
from engine.model import Market
from failopen_p3 import Ctx, proxy_spot, DVOL  # noqa: E402  (audited harness; prints its own T1-T3 first)
from strategies.p3_ranges.p3_tail_maker import BracketTailMaker

B = BracketTailMaker.__new__(BracketTailMaker)
B.p = p = NS(**BracketTailMaker.PARAMS)
H72 = 72 * 3600.0
print("\n== P3-06 slot-binding replay ==")
live, done = {}, {}          # tok -> dict(exp, y0, mid, close);  mid -> close
n = bound = full = 0
far_slot = slot = 0
cut72 = []
last_ts = None
gaps = 0
for f in sorted(glob.glob("data/snaps/*/*.json.gz")):
    s = json.load(gzip.open(f))
    if not s.get("ok"):
        continue
    now = s["ts"]
    if last_ts is not None and now - last_ts > 3 * 3600:
        gaps += 1            # engine outage: the real book kept its orders; keep the sim's too (ttl is in ticks)
    last_ts = now
    allm = [Market(d) for d in s["markets"]]
    ms = [m for m in allm if (m.get("series") or "") in p.series and m.get("status", "active") == "active"]
    ctx = Ctx(now, ms)
    ctx.log = lambda *_: None
    models = {}
    for und in ("BTC", "ETH"):
        sp = proxy_spot([m for m in allm if (m.get("series") or "").startswith(("KXBTC", "KXETH"))], und, now + 86400)
        if sp:
            models[und] = (sp, max(p.vol_floor, DVOL[und]))
    done = {k: v for k, v in done.items() if v > now}
    # manage()
    for tok in list(live):
        o = live[tok]
        m = ctx.get(o["mid"])
        o["exp"] -= 1
        if m is None or o["close"] - now < p.min_hours * 3600:
            del live[tok]
        elif m.get("ya") is not None and m.get("ya") >= o["y0"] + p.fade_up - 1e-9:
            done[o["mid"]] = o["close"]; del live[tok]
        elif o["exp"] <= 0:
            del live[tok]
    cands = B.candidates(ctx, models, done, set(live))
    fresh, stop_cap = [], False
    rest = []
    for i, (edge, mid_id, m, px, fair, y) in enumerate(cands):
        if len(fresh) >= p.max_new:
            rest = cands[i:]; break
        if len(live) + len(fresh) >= p.max_resting:
            stop_cap = True; rest = cands[i:]; break
        fresh.append((m.token("N"), mid_id, m.get("close"), y))
    for tok, mid_id, close, y in fresh:
        live[tok] = {"exp": p.ttl, "y0": y, "mid": mid_id, "close": close}
    n += 1
    full += len(live) >= p.max_resting
    slot += len(live)
    far_slot += sum(1 for o in live.values() if o["close"] - now > H72)
    c72 = [r for r in rest if r[2].get("close") - now <= H72]
    if stop_cap and c72:
        bound += 1
        cut72.append((now, len(c72), sum(1 for o in live.values() if o["close"] - now > H72)))
print(f"snapshots {n} (outage gaps {gaps}); book full (16 live) in {full}; mean live {slot / max(n, 1):.1f}, "
      f"of which tau > 72 h {far_slot / max(n, 1):.1f}")
print(f"BOUND (slot cap stopped the walk while a <= 72 h candidate was cut): {bound} of {n} = {100.0 * bound / max(n, 1):.1f}%  "
      f"(rule (b) needs >= 10%)")
for t, k, far in cut72[:12]:
    print(f"   ts {t:.0f}: {k} cut <=72h candidate(s); live slots held at tau > 72 h: {far}")
real = json.load(open("data/accounts/P3-06.json")).get("orders") or []
tau = lambda c: round((c - last_ts) / 3600)  # noqa: E731
print("validation at the last snapshot: sim live", len(live), sorted(tau(o["close"]) for o in live.values()),
      "| real resting now", len(real), sorted(tau(o["mm"]["close"]) for o in real if o.get("side") == "buy"))
bf = sum(1 for _, _, far in cut72 if far > 0)
print(f"BOUND AND a slot held at tau > 72 h (the only case max_days 3 frees a slot for the cut candidate): {bf} of {n} "
      f"= {100.0 * bf / max(n, 1):.1f}%")
print("RULE (b) as worded:", "MET" if bound >= 0.10 * n else "NOT MET",
      "| mechanism version (far slot held):", "MET" if bf >= 0.10 * n else "NOT MET")
