"""RATIOMR-607 step 6: could passive (maker) execution beat the taker wall once fill probability and adverse selection are counted?
Data: data/meta/perp_tape.json, 2-minute ticks [ts, bid, ask, last, ref], last 24 h (about one trading day: this is a proxy with ~1 independent
day, NOT a validation; the paper broker accepts no post-only perp order at all, see ratiomr_607_engine_wall.out.txt).
At every open two-sided tick t (spread < 50 bps) post a passive order for ONE leg-fill at our side of the touch (buy at bid_t / sell at ask_t),
wait H minutes. Two fill proxies, both ignore queue position (so both are OPTIMISTIC on top of their own definitions):
  P1  "print at or through": a later tick s in (t, t+H] with last_s <= bid_t (buy) / last_s >= ask_t (sell)   (last = last trade price)
  P2  "traded through": best ask_s <= bid_t (buy) / best bid_s >= ask_t (sell)  (the opposite touch crossed our price, so everything queued ahead filled)
If not filled by t+H the leg CHASES as a taker at the t+H touch (the price a bot that must hold the position pays).  All costs are signed bps of the
leg's mid at t (positive = we paid):
  taker now       = half-spread_t + 12
  maker (filled)  = -half-spread_t (we sit at our touch) + m
  maker (chased)  = (touch_{t+H} - mid_t)/mid_t*side + 12 (taker fee on the chase; the passive order never filled)
Expected cost = P x filled + (1-P) x chased (conditional means).  Saving = taker now - expected maker cost.  m = 2 or 5 bps.
One round trip of a ratio = 4 such leg-fills (2 entries, 2 exits); legs are summed. Run: python3 -I research/notes/ratiomr_607_makerfill.py"""
import os, json
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
tape = json.load(open(os.path.join(ROOT, "data/meta/perp_tape.json")))
LEGS = ["KXGOLDPERP", "KXSILVERPERP", "KXCOPPERPERP", "KXALUMINUMPERP", "KXPLATINUMPERP", "KXPALLADIUMPERP", "KXBRENTFUTURE", "KXWTIFUTURE", "KXDIESELFUTURE", "KXRBOBFUTURE", "KXHHGASFUTURE"]
OUT = {}   # (scenario, leg) -> (taker cost, maker-with-chase cost) per leg-fill, bps vs mid at post
def arr(t):
    r = np.array([[x[0], x[1] or np.nan, x[2] or np.nan, x[3] or np.nan, x[4] or np.nan] for x in tape[t]], dtype=float)
    return r
def study(t, H, rule, side, m):
    r = arr(t); ts, bid, ask, last = r[:, 0], r[:, 1], r[:, 2], r[:, 3]
    mid = (bid + ask) / 2; spr = (ask - bid) / mid * 1e4
    ok = np.isfinite(spr) & (spr < 50) & (spr > 0)
    n = len(ts); fills = []; chase = []; taker = []; first = []
    for i in range(n - 1):
        if not ok[i]: continue
        j_end = np.searchsorted(ts, ts[i] + H * 60, side="right") - 1
        if j_end <= i or not ok[j_end]: continue
        px = bid[i] if side > 0 else ask[i]
        hs = spr[i] / 2
        hit = None
        for s in range(i + 1, j_end + 1):
            if not (np.isfinite(last[s]) and np.isfinite(bid[s]) and np.isfinite(ask[s])): continue
            if rule == "P1":
                cond = last[s] <= px if side > 0 else last[s] >= px
            else:
                cond = ask[s] <= px if side > 0 else bid[s] >= px
            if cond: hit = s; break
        taker.append(hs + 12.0)
        if hit is not None:
            fills.append(-hs + m); chase.append(np.nan)
        else:
            touch = ask[j_end] if side > 0 else bid[j_end]
            c = (touch - mid[i]) / mid[i] * 1e4 * side + 12.0
            fills.append(np.nan); chase.append(c)
    fills = np.array(fills); chase = np.array(chase); taker = np.array(taker)
    pf = np.mean(np.isfinite(fills))
    exp = np.where(np.isfinite(fills), fills, chase)
    return dict(n=len(taker), pf=pf, taker=taker.mean(), maker=np.nanmean(exp), filled=np.nanmean(fills) if pf > 0 else np.nan, chased=np.nanmean(chase) if pf < 1 else np.nan)
for m in (2.0, 5.0):
    print("\n================ maker fee m = %.0f bps ================" % m)
    for rule in ("P1", "P2"):
        for H in (10, 30):
            print("--- fill rule %s, wait H = %d min (chase as taker after) ---" % (rule, H))
            print("%-16s %5s %6s | %8s %8s %8s | %8s %8s (bps vs mid at post, one leg-fill, buy and sell averaged)" % ("leg", "n", "P(fill)", "taker", "maker", "saving", "if-fill", "if-chase"))
            tot = {"taker": 0, "maker": 0}
            res = {}
            for t in LEGS:
                rb = study(t, H, rule, +1, m); rs = study(t, H, rule, -1, m)
                pf = (rb["pf"] + rs["pf"]) / 2; tk = (rb["taker"] + rs["taker"]) / 2; mk = (rb["maker"] + rs["maker"]) / 2
                res[t] = (tk, mk); OUT.setdefault("%s_H%d_m%g" % (rule, H, m), {})[t] = [float(tk), float(mk), float(pf)]
                print("%-16s %5d %6.2f | %8.1f %8.1f %8.1f | %8.1f %8.1f   (buy P %.2f, sell P %.2f)" % (t.replace("KX", ""), rb["n"] + rs["n"], pf, tk, mk, tk - mk,
                      np.nanmean([rb["filled"], rs["filled"]]), np.nanmean([rb["chased"], rs["chased"]]), rb["pf"], rs["pf"]))
            for a, b in (("KXGOLDPERP", "KXSILVERPERP"), ("KXCOPPERPERP", "KXGOLDPERP"), ("KXALUMINUMPERP", "KXCOPPERPERP"), ("KXPLATINUMPERP", "KXPALLADIUMPERP")):
                tk = 2 * (res[a][0] + res[b][0]); mk = 2 * (res[a][1] + res[b][1])
                print("   round trip %-22s taker %5.1f  maker-with-chase (maker both ways, chase on non-fill) %5.1f  saving %5.1f bps per $1/leg" % (a[2:8] + "/" + b[2:8], tk, mk, tk - mk))

json.dump(OUT, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "ratiomr_607_makerfill_legs.json"), "w"), indent=1)
