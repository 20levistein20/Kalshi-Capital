"""P8 maker research: which universe series charge a maker fee? Read-only. python3 -I research/notes/p8-maker-fee-series-2026-12-22.py (repo root).
Inputs: data/cache/kalshi_series.json (GET /series fee_type + multiplier, cached by the engine), config/fund.json (universe.series_by_pod, fees.maker_series)."""
import json, os
os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/../..")
ser = json.load(open("data/cache/kalshi_series.json")); asof = ser["ts"]; ser = ser["v"]
cfg = json.load(open("config/fund.json")); u = cfg["universe"]["series_by_pod"]; forced = set(cfg["fees"]["maker_series"])
print("series table size", len(ser), "; fee types:", {t: sum(1 for v in ser.values() if v["f"] == t) for t in sorted({v["f"] for v in ser.values()})})
mk = {k for k, v in ser.items() if "maker" in v["f"]}
print("series with a maker fee in GET /series:", len(mk))
allu = sorted({s for v in u.values() for s in v})
print("universe series (all pods):", len(allu))
hit = [s for s in allu if s in mk or s in forced]
miss = [s for s in allu if s not in ser]
print("universe series that charge a maker fee (GET /series or config maker_series):", hit)
print("universe series absent from the cached /series table:", miss)
print("commodity-category series in the table:", sum(1 for v in ser.values() if v["c"] == "Commodities"), "; of those with a maker fee:", [k for k, v in ser.items() if v["c"] == "Commodities" and k in mk])
for p in ("P8",):
    print(p, {s: (ser.get(s, {}).get("f"), ser.get(s, {}).get("m")) for s in u[p]})
