#!/usr/bin/env python3
"""Validate and write a forecaster bot's forecasts (asof = now; every item expires within 6 h).

  python3 scripts/submit_forecast.py P7-03 forecasts.json
  input: {"forecasts": [{"id": "K:<ticker>", "p": 0.37, "conf": 0.7, "why": "...", "src": ["https://..."]}]}
Rejected items are listed; nothing without a source URL is accepted (fabricated research is cheating).
"""
import argparse
import json
import sys
import time

from _common import ROOT, rj, roster

from fund import risk as R

ap = argparse.ArgumentParser()
ap.add_argument("bot")
ap.add_argument("file")
a = ap.parse_args()
b = next((x for x in roster()["bots"] if x["id"] == a.bot), None)
if not b or b.get("species") != "forecaster":
    sys.exit(f"{a.bot} is not a seated forecaster")
raw = rj(a.file)
if raw is None:
    sys.exit("input is not valid JSON")
now = int(time.time())
ttl = int(R.FORECAST_TTL_HOURS * 3600)
ok, bad = [], []
for it in raw.get("forecasts", []):
    try:
        p = float(it["p"])
        conf = float(it.get("conf", 0.6))
        assert isinstance(it["id"], str) and it["id"].startswith("K:")
        assert 0.01 <= p <= 0.99 and 0.0 <= conf <= 1.0
        src = [s for s in it.get("src", []) if isinstance(s, str) and s.startswith("http")]
        assert src, "no source"
        assert len(str(it.get("why", ""))) >= 20, "no reasoning"
    except (KeyError, TypeError, ValueError, AssertionError) as e:
        bad.append((it.get("id"), str(e) or "invalid"))
        continue
    exp = min(int(it.get("expires") or now + ttl), now + ttl)
    ok.append({"id": it["id"], "p": round(p, 4), "conf": round(conf, 2), "expires": exp,
               "why": str(it["why"])[:400], "src": src[:5]})
out = {"asof": now, "bot": a.bot, "forecasts": ok[:20]}
(ROOT / "forecasts" / f"{a.bot}.json").write_text(json.dumps(out, indent=1) + "\n")
print(f"{len(ok)} forecasts written for {a.bot} (expire by {time.strftime('%H:%M UTC', time.gmtime(now + ttl))}); {len(bad)} rejected")
for i, why in bad:
    print("  rejected:", i, why)
