"""BASISMR-305: HH mean gap (mid-ref, bps) by UTC hour and day over valid rows (spread <= 15 bps), merged 2-min tape. Usage (repo root): python3 -I research/notes/basismr_305_hh_gap_by_hour.py"""
import json, gzip, statistics as st, datetime as dt
T = json.load(gzip.open("research/notes/basismr_305_tape_merged.json.gz", "rt")); k = "KXHHGASFUTURE"; by = {}
for ts, bid, ask, last, ref in T[k]:
    if not ref or not bid or not ask: continue
    mid = (bid + ask) / 2
    if (ask - bid) / mid * 1e4 > 15: continue
    h = dt.datetime.fromtimestamp(ts, dt.UTC); by.setdefault((h.strftime("%m-%d"), h.hour), []).append((mid - ref) / ref * 1e4)
days = sorted({d for d, _ in by}); print("hour", *days)
for hr in range(24): print(hr, *[(f"{st.mean(by[(d, hr)]):7.1f}" if (d, hr) in by else "    -  ") for d in days])
