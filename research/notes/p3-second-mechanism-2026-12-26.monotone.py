#!/usr/bin/env python3 -I
"""Part 2c: outcome-free ladder monotonicity arbitrage. For K_i < K_j (both 'greater', same event, same frame): buy YES_i at ya_i
and NO_j at 1 - yb_j; pays >= 1 always (2 if K_i < print <= K_j is false... pays exactly 1 if S<=K_i or S>K_j... see note), cost ya_i + 1 - yb_j + fees.
Net sure profit per contract = yb_j - ya_i - fee(ya_i) - fee(1 - yb_j). Uses NO outcomes. Recorded frames (synchronous, sizes) and, as a caveat check,
history candle closes (same-hour closing quotes, not simultaneous)."""
import sys, pathlib, collections
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "scripts"))
import cell
from engine import panel
DATA = str(ROOT / "data")
NAT = ("NATGAS", "TTF", "NGAS", "HHGAS")
def scan(frames, label):
    pairs = cases = cases05 = cases_sz = 0
    best = []
    seen_events = set(); series_cnt = collections.Counter(); crossed = 0
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None: continue
        per = {}
        for m in fr.get("markets") or []:
            s = m.get("series") or ""
            if not any(x in s for x in NAT): continue
            if (m.get("strike") or {}).get("type") != "greater": continue
            fl = (m["strike"] or {}).get("floor")
            if fl is None or m.get("yb") is None or m.get("ya") is None: continue
            if m.get("close") and m["close"] <= fr["ts"]: continue
            per.setdefault((s, m.get("event")), []).append(m)
        for (s, ev), ms in per.items():
            ms.sort(key=lambda m: m["strike"]["floor"])
            seen_events.add(ev)
            for a in range(len(ms)):
                for b in range(a + 1, len(ms)):
                    i, j = ms[a], ms[b]
                    pairs += 1
                    gross = j["yb"] - i["ya"]
                    if gross <= 0: continue
                    crossed += 1
                    fee = cell.fee_per_contract(i["ya"], (i.get("fee") or [0, 1.0])[1] or 1.0) + cell.fee_per_contract(1 - j["yb"], (j.get("fee") or [0, 1.0])[1] or 1.0)
                    net = (gross - fee) * 100
                    if net > 0:
                        cases += 1
                        sz = min(i.get("yas") or 0, j.get("ybs") or 0)
                        if net >= 0.5:
                            cases05 += 1
                            if sz >= 10: cases_sz += 1
                        best.append((round(net, 2), s, ev, i["id"], j["id"], round(i["ya"], 3), round(j["yb"], 3), sz, round(fr["ts"])))
                        series_cnt[s] += 1
    print(f"[{label}] events scanned {len(seen_events)}; rung pairs {pairs}; pairs with yb_j > ya_i (crossed) {crossed}; net > 0 after both fees {cases}; >= 0.5c {cases05}; >= 0.5c with displayed size >= 10 both legs {cases_sz}")
    for b in sorted(best, reverse=True)[:8]: print("   ", b)
    print("    by series:", dict(series_cnt))
scan(panel.frames(DATA), "recorded frames, real size")
scan(panel.history_frames(DATA), "history candle closes (hourly closing quote per market; not simultaneous; size 0)")
