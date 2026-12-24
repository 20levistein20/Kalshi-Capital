"""Subject-level statistics for the WTI m1/m2 replay (reads the fills_*.json written by wti-m2-replay-2026-12-24.py)."""
import json, math, pathlib, statistics
D = pathlib.Path(__file__).resolve().parent
def load(l): return json.load(open(D / ("wti-m2-replay-2026-12-24.fills_%s.json" % l)))
for label in ("m2_default", "m1_default", "m2_var1_margin0.06", "m2_var2_noentry240", "m2_var3_margin0.015"):
    d = load(label); rows = [r for r in d["rows"] if r["settled"]]
    q = sum(r["qty"] for r in rows)
    px = sum(r["qty"] * r["px"] for r in rows) / q
    fair = sum(r["qty"] * r["fair"] for r in rows) / q
    realised = sum(r["qty"] * r["edge_ct"] for r in rows) / q
    logged = sum(r["qty"] * r["logged_edge"] for r in rows) / q
    feect = sum(r["fee"] for r in rows) / q
    print("== %s: settled buys %d fills, %d lots; mean price %.3f, mean fair %.3f (fair - price %+.3f); logged edge net of fee %+.4f; realised (outcome - price) %+.4f; fee/ct %.4f" % (
        label, len(rows), q, px, fair, fair - px, logged, realised, feect))
    nets = {}
    for r in rows: nets[r["event"]] = nets.get(r["event"], 0.0) + r["net"]
    v = list(nets.values())
    print("   subjects: %d, net per subject %s; mean %+.2f" % (len(v), {k: round(x, 2) for k, x in nets.items()}, statistics.mean(v) if v else float("nan")))
    ev_lose = {}
    for r in rows:
        ev_lose.setdefault(r["event"], []).append(r["won"])
    print("   subjects with at least one losing lot: %s" % {k: (min(w) == 0.0) for k, w in ev_lose.items()})
    if label == "m2_default":
        # P(no losing lot on the day | the market's own prices are calibrated): all rungs are YES buys of one ladder, so a day is
        # lossless iff settle >= the highest strike bought; its probability is the price paid for that rung (approx., cheapest fill of it)
        pr = 1.0; pf = 1.0
        for code in sorted(nets):
            rr = [r for r in rows if r["event"] == code]
            top = max(r["strike"] for r in rr)
            top_rows = [r for r in rr if r["strike"] == top]
            p_mkt = min(r["px"] for r in top_rows); p_fair = min(r["fair"] for r in top_rows)
            print("   %s top strike bought %.2f at price %.2f (bot fair %.3f)" % (code, top, p_mkt, p_fair)); pr *= p_mkt; pf *= p_fair
        print("   P(all %d days lossless | market prices calibrated) ~ %.2f ; | bot fair calibrated ~ %.2f  => 3 lossless days is the modal outcome under both, i.e. no information" % (len(nets), pr, pf))
        sigma = math.sqrt(px * (1 - px))
        print("   per-contract payoff s.d. at the mean price: %.3f (a subject's rungs are comonotone, so this is also the per-subject s.d. of edge/contract)" % sigma)
        za, zb = 1.645, 0.842
        print("   subjects needed to detect a true realised edge delta (one-sided 5%%, power 80%%): n = ((%.3f+%.3f)*sigma/delta)^2" % (za, zb))
        for delta in (0.01, 0.02, 0.05, 0.10, 0.15):
            print("     delta %.2f: %d subjects (~%.1f years of ~250 daily events)" % (delta, math.ceil(((za + zb) * sigma / delta) ** 2), ((za + zb) * sigma / delta) ** 2 / 250.0))
        print("   with n=3 the smallest edge detectable at that size/power is %.2f per contract; with n=21 (30 calendar days of weekday dailies) %.3f" % ((za + zb) * sigma / math.sqrt(3), (za + zb) * sigma / math.sqrt(21)))
        print("   SE of the mean edge/contract from 3 subjects at sigma: %.3f; observed %+.3f  => z = %.2f (binary-payoff SE, not the 3-point sample s.d.)" % (sigma / math.sqrt(3), realised, realised / (sigma / math.sqrt(3))))
