#!/usr/bin/env python3
"""PASSTHROUGH-435: is the wing premium's one-sidedness the drift of the sample? Looked sample only (closes 2026-08-22..12-19; never the
hold-out). Per event: the settlement print against the previous event's print of the same series (the day-on-day change, known only
afterwards), and the losing wing rungs. python3 -I research/notes/code/passthrough-435-drift.py
"""
import importlib.util, pathlib, statistics, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("st435", ROOT / "research/notes/code/passthrough-435-study.py")
S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
C, panel, D, DAY = S.C, S.panel, S.D, S.DAY
series = ["KXDIESELD", "KXAAAGASD"]
prints = panel.prints(D)
results = C.binary(panel.outcomes(D))
frames, keep = S.sample_events("looked")
got = {k: v for k, v in C.collect(frames, results, series, {"w": (0.5, 1.5)})["w"].items() if keep(v["close"])}
byser = {s: sorted([(p["close"], e, p["v"]) for e, p in prints.items() if p.get("series") == s and p.get("v") is not None]) for s in series}
chg = {}
for s, l in byser.items():
    for (c0, e0, v0), (c1, e1, v1) in zip(l, l[1:]):
        if c1 - c0 < 2 * 86400:
            chg[e1] = (v1 - v0) * 100
wing = S.rungs_of(got, lambda c: True)
print("looked sample, entry frame 0.5-1.5 h; change = print minus the previous day's print, cents (ex post)")
for s in series:
    ch = [chg[e] for (s_, e) in wing if s_ == s and e in chg]
    print(f"{s}: events {len(ch)}, mean daily change {statistics.fmean(ch):+.2f}c, share of days up {sum(x > 0 for x in ch) / len(ch):.2f}, down {sum(x < 0 for x in ch) / len(ch):.2f}")
print("\n| cell | day type | events | rungs | net per event | losing events |\n|---|---|---|---|---|---|")
for lab, side, lo, hi in (("NO 0-10", "no", 0, 10), ("YES 90-100", "yes", 90, 100.0001)):
    for typ, f in (("print up", lambda x: x > 0.05), ("print flat (|chg|<=0.05c)", lambda x: abs(x) <= 0.05), ("print down", lambda x: x < -0.05)):
        ev = []
        for (s, e), rec in wing.items():
            if e not in chg or not f(chg[e]):
                continue
            rs = [r for r in rec["rows"] if r["side"] == side and lo <= r["mid"] < hi]
            if rs:
                ev.append((statistics.fmean(r["net"] for r in rs), len(rs), any(r["fav_won"] < .5 for r in rs)))
        if ev:
            print(f"| {lab} | {typ} | {len(ev)} | {sum(x[1] for x in ev)} | {statistics.fmean(x[0] for x in ev):+.2f}c | {sum(x[2] for x in ev)} |")
print("\nlosing wing events and their day-on-day print change:")
for (s, e), rec in sorted(wing.items(), key=lambda kv: kv[1]["close"]):
    for r in rec["rows"]:
        if r["fav_won"] < 0.5:
            print(f"  {s} {e} {r['side'].upper()} mid {r['mid']:.1f}c ask {r['px']*100:.0f}c: change {chg.get(e, float('nan')):+.2f}c, close {DAY(rec['close'])}")
