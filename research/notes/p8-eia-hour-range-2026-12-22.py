"""P8 maker research: does the hour containing a scheduled EIA release move the perps more than a normal open hour?
Read-only. Run: python3 -I research/notes/p8-eia-hour-range-2026-12-22.py (repo root). Input: data/cache/perp_candles.json (hourly [ts,o,h,l,c,vol], ~30 days).
Release times are the task brief's / P8 notes' (Wed 15:30Z crude, gas storage normally Thu 15:30Z but Wed 12-23 17:00Z): I could not open eia.gov (fetch refused), so they are NOT source-checked.
Statistic: range_bps = (high-low)/open*1e4 of the hourly candle. event_hour = the 15:00Z candle (covers 15:30Z). Baseline = median range of the other candles 13:00-20:00Z that day with volume>0 and range>0.
"""
import json, os, datetime as dt, statistics as st
os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/../..")
c = json.load(open("data/cache/perp_candles.json"))["candles"]
def rng(r): return (r[2] - r[3]) / r[1] * 1e4 if r[1] else None
for tk, wd, label in (("KXWTIFUTURE", 2, "Wed crude"), ("KXBRENTFUTURE", 2, "Wed crude"), ("KXRBOBFUTURE", 2, "Wed crude"), ("KXHHGASFUTURE", 3, "Thu gas (normal day)")):
    byday = {}
    for r in c[tk]:
        d = dt.datetime.fromtimestamp(r[0], dt.timezone.utc)
        byday.setdefault(d.date(), {})[d.hour] = r
    print(f"\n{tk} ({label}) event-hour range vs same-day 13-20Z median range")
    ratios = []
    for day, h in sorted(byday.items()):
        if day.weekday() != wd or 15 not in h: continue
        ev = rng(h[15])
        base = [rng(h[x]) for x in range(13, 21) if x != 15 and x in h and h[x][5] > 0 and rng(h[x])]
        if not base or not ev: print(" ", day, "no data"); continue
        ratios.append(ev / st.median(base))
        print(f"  {day} event {ev:6.1f} bps  baseline median {st.median(base):6.1f} bps  ratio {ev/st.median(base):5.2f}  vol {h[15][5]:,.0f}")
    if ratios: print(f"  n={len(ratios)} median ratio {st.median(ratios):.2f}  mean {sum(ratios)/len(ratios):.2f}")
