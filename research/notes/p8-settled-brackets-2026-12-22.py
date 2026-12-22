#!/usr/bin/env python3
"""P8 full-ladder settlement brackets for the 12-21 daily events (2026-12-22). READ-ONLY.

Run: python3 -I research/notes/p8-settled-brackets-2026-12-22.py   (no network, no Kalshi tool, no writes)
Inputs: research/notes/p8-settled-rungs-2026-12-22/settled_*.json (every rung's `result`, copied from the
public get_market tool by five subagents; the 11 boundary rungs were re-fetched by the lead and match) and
data/meta/perp_tape.json (rows [ts, bid, ask, last, ref]), cs from the newest snapshot.
USES OUTCOMES: this is an after-the-fact measurement of the settlement-source basis, never a trading rule.
Bracket: settle in (L, U] where L = highest YES strike, U = lowest NO strike (rule: YES iff settle > K).
"""
import glob, gzip, json, os, datetime as dt
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SD = os.path.join(R, "research/notes/p8-settled-rungs-2026-12-22")
tape = json.load(open(os.path.join(R, "data/meta/perp_tape.json")))
snap = json.load(gzip.open(sorted(glob.glob(os.path.join(R, "data/snaps/*/*.json.gz")))[-1]))["perps"]
cs = {k[2:]: v["cs"] for k, v in snap.items()}
SER = [("brent", "settled_brent_copper.json", "KXBRENTD", "KXBRENTFUTURE", "22:00:00"),
       ("copper", "settled_brent_copper.json", "KXCOPPERD", "KXCOPPERPERP", "22:00:00"),
       ("gold", "settled_gold.json", "KXGOLDD", "KXGOLDPERP", "22:00:00"),
       ("silver", "settled_silver.json", "KXSILVERD", "KXSILVERPERP", "22:00:00"),
       ("natgas", "settled_natgas.json", "KXNATGASD", "KXHHGASFUTURE", "22:00:00"),
       ("wti@19:28:42", "settled_wti.json", "KXWTI", "KXWTIFUTURE", "19:28:42"),
       ("wti@19:30:42", "settled_wti.json", "KXWTI", "KXWTIFUTURE", "19:30:42")]
def ts(hms):
    return dt.datetime.strptime("2026-12-21 " + hms, "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp()
print("series | rungs fin yes/no | bracket (L,U] | width | ref/cs at row | settle-ref interval | in bps of ref")
for name, fn, pre, perp, hms in SER:
    rows = [r for r in json.load(open(os.path.join(SD, fn))) if r["ticker"].startswith(pre + "-")]
    assert all(r["status"] == "finalized" and r["result"] in ("yes", "no") for r in rows), name
    y = sorted(r["strike"] for r in rows if r["result"] == "yes"); n = sorted(r["strike"] for r in rows if r["result"] == "no")
    L, U = max(y), min(n); assert L < U, "non-monotone"
    assert not [s for s in n if s < L] and not [s for s in y if s > U]
    t = ts(hms); rw = [x for x in tape[perp] if x[0] <= t][-1]
    ref = rw[4] / cs[perp]; lo, hi = L - ref, U - ref
    print(f"{name:13s}| {len(rows)} {len(y)}/{len(n)} | ({L}, {U}] | {U-L:.4g} | {ref:.4f} (row {dt.datetime.fromtimestamp(rw[0],dt.timezone.utc):%H:%M:%S}Z) | ({lo:+.4f}, {hi:+.4f}] | ({lo/ref*1e4:+.0f}, {hi/ref*1e4:+.0f}] bps")
