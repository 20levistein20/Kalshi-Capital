#!/usr/bin/env python3
"""STORAGE-307 measurement scaffold (2026-12-22). READ-ONLY. Run: python3 -I research/notes/storage_metals_2026-12-22.py
Reads data/cache/perp_candles.json (hourly), data/meta/perp_bars.json (30-min), data/meta/perp_tape.json (2-min) only.
No network, no Kalshi tool.  [SRC] numbers are typed from pages opened on 2026-12-22 and named in the note."""
import json, math, os, datetime as dt, statistics as st
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
J = lambda *p: json.load(open(os.path.join(ROOT, "data", *p)))
UTC = dt.timezone.utc
Z = lambda t: dt.datetime.fromtimestamp(t, UTC)
C = J("cache", "perp_candles.json")["candles"]; B = J("meta", "perp_bars.json"); T = J("meta", "perp_tape.json")
SYM = ["KXCOPPERPERP", "KXALUMINUMPERP", "KXWTIFUTURE", "KXBRENTFUTURE"]
print("== 0. measurement window actually in the ledger ==")
for s in SYM:
    c = C[s]; print(f"{s:15s} hourly candles n={len(c)} {Z(c[0][0]):%m-%d %H:%M}Z..{Z(c[-1][0]):%m-%d %H:%M}Z | 30-min bars n={len(B[s])} {Z(B[s][0][0]):%m-%d %H:%M}Z..{Z(B[s][-1][0]):%m-%d %H:%M}Z | 2-min tape n={len(T[s])} {Z(T[s][0][0]):%m-%d %H:%M}Z..{Z(T[s][-1][0]):%m-%d %H:%M}Z")
print("ledger start 2026-12-19; today 2026-12-22 -> 3 calendar days of 30-min bars, 0 COMEX/LME/EIA-Cushing prints scored by the engine.")

def rets(c):
    out = []
    for a, b in zip(c, c[1:]):
        if abs(b[0] - a[0] - 3600) < 1 and a[4] > 0 and b[4] > 0:
            out.append((b[0], math.log(b[4] / a[4])))
    return out
print("\n== 1. size of the moves a storage signal would have to predict (hourly close-to-close, consecutive hours only) ==")
SD = {}
for s in SYM:
    r = rets(C[s]); x = [v for _, v in r if v != 0.0]
    sd = st.pstdev([v for _, v in r]); SD[s] = sd
    mabs = st.mean(abs(v) for _, v in r)
    print(f"{s:15s} n={len(r)} sd1h={sd*1e4:6.1f} bps  E|r1h|={mabs*1e4:5.1f} bps  sd(daily-equiv, 6.5 open h)={(sd*math.sqrt(6.5))*1e4:6.1f} bps  zero-return share={(1-len(x)/len(r)):.2%}")
spr = T["_spread"]
print("median open-book spread (perp_tape _spread, fraction):", {k: spr[k] for k in SYM if k in spr})

print("\n== 2. cost wall and the hit rate a storage signal must reach (paper broker: 12 bps per fill, spread crossed once per leg) ==")
for s in SYM:
    cost = 2 * 12 + spr.get(s, 0) * 1e4  # bps, round trip: 2 fills + half spread each way = 1 full spread
    for h, name in [(1, "1h"), (6.5, "1 session")]:
        mabs = st.mean(abs(v) for _, v in rets(C[s])) * 1e4 * math.sqrt(h) * 0.8  # E|r| ~ 0.8 sd under normal
        sd_h = SD[s] * 1e4 * math.sqrt(h); e_abs = 0.7979 * sd_h
        p_be = 0.5 + cost / (2 * e_abs)
        # n for one-sided 5% test of hit rate p vs 0.5 with 80% power: n = ((1.645*0.5 + 0.8416*sqrt(p(1-p)))/(p-0.5))^2
        n = ((1.645 * 0.5 + 0.8416 * math.sqrt(p_be * (1 - p_be))) / (p_be - 0.5)) ** 2 if p_be < 1 else float('inf')
        print(f"{s:15s} horizon {name:9s} cost {cost:5.1f} bps  E|move| {e_abs:6.1f} bps  break-even directional hit rate {p_be:6.1%}  independent prints needed to show it (80% power) {n:8.0f}")

print("\n== 3. EIA Wednesday print (15:30Z): WTI/Brent/Cu/Al hourly candle starting 15:00Z, and the next 2 hours, Wednesdays in the candle file ==")
wed = [t for t, _ in rets(C["KXWTIFUTURE"]) if Z(t).weekday() == 2 and Z(t).hour == 15]
print("Wednesdays with a 15:00Z return in candles:", [f"{Z(t):%m-%d}" for t in wed], "n =", len(wed))
for s in SYM:
    d = dict(rets(C[s])); rows = []
    for t in wed:
        a, b, c2 = d.get(t), d.get(t + 3600), d.get(t + 7200)
        rows.append((a, b, c2))
    fmt = lambda v: "   n/a" if v is None else f"{v*1e4:+6.1f}"
    cont = [1 if (a is not None and b is not None and a * (b + (c2 or 0)) > 0) else 0 for a, b, c2 in rows if a is not None and b is not None and a != 0]
    print(f"{s:15s} 15Z / 16Z / 17Z bps by Wed:", " | ".join("/".join(fmt(v) for v in r) for r in rows), f"| continuation (next 2h same sign as print hour) {sum(cont)}/{len(cont)}")
# same-hour reference sd on non-Wednesdays
for s in ["KXWTIFUTURE"]:
    r = [v for t, v in rets(C[s]) if Z(t).hour == 15 and Z(t).weekday() in (0, 1, 3, 4)]
    print(f"{s} 15Z hour on Mon/Tue/Thu/Fri: n={len(r)} rms={math.sqrt(sum(v*v for v in r)/len(r))*1e4:.1f} bps")

print("\n== 3b. WTI fade of the 15:00Z hour (enter at 16:00Z open = 15Z close, exit 18:00Z; gross bps = -sign(15Z ret) * (16Z+17Z ret)); Wednesdays vs control weekdays ==")
d = dict(rets(C["KXWTIFUTURE"]))
def fade(ts):
    out = []
    for t in ts:
        a, b, c2 = d.get(t), d.get(t + 3600), d.get(t + 7200)
        if None in (a, b, c2) or a == 0: continue
        out.append(-math.copysign(1, a) * (b + c2) * 1e4)
    return out
wf = fade(wed)
ctl = fade([t for t in d if Z(t).hour == 15 and Z(t).weekday() in (0, 1, 3, 4)])
for name, v in [("Wednesday (EIA print)", wf), ("control Mon/Tue/Thu/Fri 15Z", ctl)]:
    m = st.mean(v); se = st.pstdev(v) / math.sqrt(len(v)) * math.sqrt(len(v) / (len(v) - 1)) if len(v) > 1 else float('nan')
    print(f"{name:30s} n={len(v)} mean gross {m:+7.1f} bps se {se:5.1f}  wins {sum(1 for x in v if x>0)}/{len(v)}  net of 26 bps cost: {m-26:+7.1f}")
print("control uses all 15Z hours incl. other-day news; Wed sample is the in-sample pattern that prompted the pre-registration (selection bias: looked at 4 symbols x 2 windows, WTI and Brent are one event).")

print("\n== 4. [SRC] inputs typed from pages opened 2026-12-22 (not computed here) ==")
print("EIA Cushing stocks kb (eia.gov pet_stoc_wstk_a_EPC0_SAX_mbbl_w.htm): 11/06 27356, 11/13 26147, 11/20 25613, 11/27 25023, 12/04 24491, 12/11 24234; release 12/16, next 12/23")
cu = [27356, 26147, 25613, 25023, 24491, 24234]
print("weekly changes kb:", [b - a for a, b in zip(cu, cu[1:])], " six-week cum", cu[-1] - cu[0])
print("LME Al (alcircle 2026-12-09, for 12-08): cash bid 2948.50, 3M bid 2812 -> cash-3M +136.50 $/t = %.2f%% of 3M; opening stocks 211,350 t; cancelled warrants 12,400 t (+3,950 t, +46.75%%)" % (136.5/2812*100))
print("LME Al total stocks (thevaultreport 12-16): 218.4k t; 30-day range 208.7k-226.2k t")
print("COMEX Cu (metalcharts 12-21, stored copy 12-22 05:03Z): total 812,256 st, registered 458,867, eligible 353,389, daily change -2,501 st = %.2f%% of total" % (2501/812256*100))
print("COMEX Cu vs perp notional: copper perp OI notional $251.6k, 24h volume notional $195k (connector 12-22 07:29Z) vs 812,256 st x 2000 lb x $5.45 = $%.1f bn of warehoused metal" % (812256*2000*5.45/1e9))
