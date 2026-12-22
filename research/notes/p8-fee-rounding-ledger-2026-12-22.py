"""P8 maker research: how much of the paper ledger's event-contract fees is per-fill ceil-to-the-cent rounding?
Read-only. Run: python3 -I research/notes/p8-fee-rounding-ledger-2026-12-22.py  (repo root)
Inputs: data/fills/*.jsonl (every paper fill), data/cache/kalshi_series.json (fee multiplier M per series).
Model fee (unrounded) = 0.07*M*qty*px*(1-px) taker; 0.0175*M*... maker only on series in config fees.maker_series / 'maker' in fee type.
Paper fee (engine/fees.py) = ceil to the cent per fill. Kalshi docs (docs.kalshi.com fee_rounding): trade fee ceil to 1e-6 plus a per-order rounding accumulator rebated in cent steps, so real overpayment ~ 0 over many fills.
"""
import json, glob, os, math, re, collections
os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/../..")
cfg = json.load(open("config/fund.json")); mk_series = set(cfg["fees"]["maker_series"])
ser = json.load(open("data/cache/kalshi_series.json"))["v"]
fills = []
for f in sorted(glob.glob("data/fills/*.jsonl")):
    for l in open(f):
        l = l.strip()
        if l: fills.append(json.loads(l))
print("fills", len(fills), "files", len(glob.glob("data/fills/*.jsonl")))
tot = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])  # n, qty, paper fee, model fee, notional
bysz = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])
skipped = collections.Counter()
for r in fills:
    inst = r["inst"]
    if r.get("perp") or inst.startswith("P:"): skipped["perp"] += 1; continue
    m = re.match(r"K:([A-Z0-9]+)-", inst)
    if not m: skipped["noparse"] += 1; continue
    s = m.group(1); M = ser.get(s, {}).get("m", 1.0)
    px, q = r["px"], r["qty"]; mk = bool(r.get("maker"))
    if mk and not (s in mk_series or "maker" in ser.get(s, {}).get("f", "")):
        model = 0.0
    else:
        model = (0.0175 if mk else 0.07) * M * q * px * (1 - px)
    paper = r["fee"]
    for key in (("ALL",), (r["pod"],), ("taker" if not mk else "maker",)):
        a = tot[key]; a[0] += 1; a[1] += q; a[2] += paper; a[3] += model; a[4] += q * px
    if not mk:
        b = "1-4" if q < 5 else "5-19" if q < 20 else "20-99" if q < 100 else "100+"
        a = bysz[b]; a[0] += 1; a[1] += q; a[2] += paper; a[3] += model
print("skipped", dict(skipped))
print(f"{'group':8}{'fills':>7}{'ctrcts':>10}{'paper$':>10}{'model$':>10}{'excess$':>9}{'excess%':>8}{'excess c/ctr':>13}")
for k, a in sorted(tot.items(), key=lambda kv: kv[0]):
    ex = a[2] - a[3]
    print(f"{k[0]:8}{a[0]:7}{a[1]:10.0f}{a[2]:10.2f}{a[3]:10.2f}{ex:9.2f}{100*ex/a[2] if a[2] else 0:8.1f}{100*ex/a[1] if a[1] else 0:13.3f}")
print("\ntaker fills by clip size (qty)")
print(f"{'clip':8}{'fills':>7}{'ctrcts':>10}{'paper$':>10}{'model$':>10}{'excess%of paper':>16}{'paper c/ctr':>12}{'model c/ctr':>12}")
for b in ("1-4", "5-19", "20-99", "100+"):
    a = bysz[b]
    if a[0]: print(f"{b:8}{a[0]:7}{a[1]:10.0f}{a[2]:10.2f}{a[3]:10.2f}{100*(a[2]-a[3])/a[2]:16.1f}{100*a[2]/a[1]:12.3f}{100*a[3]/a[1]:12.3f}")
