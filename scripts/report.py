#!/usr/bin/env python3
"""The CRO's one-screen daily risk report (also used for the owner's push notification).

  python3 scripts/report.py [--write reports/<date>.md]
"""
import argparse
import subprocess
import time

from _common import DATA, ROOT, rj

ap = argparse.ArgumentParser()
ap.add_argument("--write", default=None)
a = ap.parse_args()
now = time.time()
h = rj(DATA / "health.json", {}) or {}
site = rj(DATA / "site" / "data.json", {}) or {}
f = site.get("fund", {})
ev = []
try:
    import json
    for ln in open(DATA / "fund" / "events.jsonl"):
        e = json.loads(ln)
        if now - e["ts"] < 86400:
            ev.append(e)
except FileNotFoundError:
    pass
lines = [f"# Kalshi Capital daily risk report — {time.strftime('%Y-%m-%d', time.gmtime(now))}", "",
         f"AUM ${f.get('aum', 0):,.0f} (paper) · P&L since launch {f.get('pnl', 0):+,.0f} · reserve ${f.get('reserve', 0):,.0f} · "
         f"engine {'OK' if h and now - h.get('ts', 0) < 1200 else 'SILENT'} (tick {h.get('tick')}) · HALT {'ON' if h.get('halt') else 'off'}", "",
         "| Pod | PM | State | Equity | Life P&L | Week | DD | Room |", "|---|---|---|---|---|---|---|---|"]
for p in site.get("pods", []):
    if p["status"] != "active":
        lines.append(f"| {p['id']} | {p['pm']} | DEAD | — | — | — | — | — |")
        continue
    lines.append(f"| {p['id']} {p['label']} | {p['pm']} | {p['state']}{' ♛' if p['standing'] == 'king' else ''} | ${p['equity']:,.0f} | "
                 f"{p['pnl']:+,.0f} | {p['week_pnl']:+,.0f} | {p['loss'] * 100:.2f}% | ${p['room']:,.0f} |")
kinds = {}
for e in ev:
    kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
lines += ["", "Last 24 h: " + (", ".join(f"{k} {v}" for k, v in sorted(kinds.items())) or "no events")]
bots = [b for b in site.get("bots", []) if b["status"] == "active"]
if bots:
    best = max(bots, key=lambda b: b["pnl"] or 0)
    worst = min(bots, key=lambda b: b["pnl"] or 0)
    lines.append(f"Best bot {best['id']} {best['pnl']:+.2f} · worst {worst['id']} {worst['pnl']:+.2f} · "
                 f"{sum(b['fills'] for b in bots)} fills · {sum(1 for b in bots if b.get('graduated'))} graduated")
g = subprocess.run(["python3", str(ROOT / "scripts" / "ci_guard.py"), "--since", "24 hours ago"], capture_output=True, text=True, cwd=ROOT)
flags = [x for x in g.stdout.splitlines() if "::" in x]
lines.append("Compliance: " + ("; ".join(x.split("::")[-1] for x in flags[:5]) if flags else "clean"))
out = "\n".join(lines) + "\n"
print(out)
if a.write:
    p = ROOT / a.write
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(out)
