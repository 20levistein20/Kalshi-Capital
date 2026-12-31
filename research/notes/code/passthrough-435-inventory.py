#!/usr/bin/env python3
"""PASSTHROUGH-435 step 1: what KXDIESELD / KXAAAGASD settle on and when they close, and how many events each
sample holds. COUNTS AND CLOCKS ONLY: no quote, price band or outcome is read here, so it does not touch the
pre-2026-08-22 hold-out in the sense of the idea file. Read-only (engine.panel). Run: python3 -I research/notes/code/passthrough-435-inventory.py
"""
import sys, time, collections, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel
D = ROOT / "data"
HOLD = time.mktime(time.strptime("2026-08-22", "%Y-%m-%d"))  # local tz irrelevant: only used with gmtime below
import calendar
HOLD = calendar.timegm(time.strptime("2026-08-22", "%Y-%m-%d"))
H = lambda ts: time.strftime("%Y-%m-%d %H:%M", time.gmtime(ts))

hm = panel.history_markets(D)
prints = panel.prints(D)
for s in ("KXDIESELD", "KXAAAGASD"):
    ev = {}
    for mid, ln in hm.items():
        m = ln["m"]
        if m.get("series") == s:
            e = ev.setdefault(m["event"], {"close": m["close"], "ts": ln.get("ts"), "n": 0, "title": m.get("title"), "und": m.get("und")})
            e["n"] += 1
    cl = sorted(e["close"] for e in ev.values())
    print(f"== {s}: {len(ev)} settled history events, first close {H(cl[0])}Z, last {H(cl[-1])}Z; und={next(iter(ev.values()))['und']}")
    print("   example title:", next(iter(ev.values()))["title"])
    tod = collections.Counter(time.strftime("%H:%MZ", time.gmtime(e["close"])) for e in ev.values())
    print("   close time of day (UTC):", dict(tod))
    lag = [(e["ts"] - e["close"]) / 3600 for e in ev.values() if e["ts"]]
    lag.sort()
    print(f"   settle (result filed) minus close, hours: min {lag[0]:.1f} median {lag[len(lag)//2]:.1f} max {lag[-1]:.1f}")
    bym = collections.Counter(time.strftime("%Y-%m", time.gmtime(c)) for c in cl)
    print("   events by close month:", dict(sorted(bym.items())))
    print("   events closing before 2026-08-22 (hold-out dates):", sum(1 for c in cl if c < HOLD), "| from 2026-08-22:", sum(1 for c in cl if c >= HOLD))
    rung_n = sorted(e["n"] for e in ev.values())
    print(f"   settled rungs per event: min {rung_n[0]} median {rung_n[len(rung_n)//2]} max {rung_n[-1]}")
# which events have candle frames, and the first/last candle ts
cnt = collections.Counter()
first = {}
last_h = collections.defaultdict(list)
for fr in panel.history_frames(D):
    for m in fr["markets"]:
        if m.get("series") in ("KXDIESELD", "KXAAAGASD"):
            k = (m["series"], m["event"])
            cnt[k] += 1
            first.setdefault(k, fr["ts"])
            last_h[k].append((m["close"] - fr["ts"]) / 3600)
for s in ("KXDIESELD", "KXAAAGASD"):
    ks = [k for k in cnt if k[0] == s]
    cl = sorted(first[k] for k in ks)
    ncl = sorted(min(h for h in last_h[k]) for k in ks)
    print(f"== {s}: events with at least one candle frame {len(ks)}; first candle frame {H(cl[0])}Z; hours-to-close of each event's LAST candle: min {ncl[0]:.2f} median {ncl[len(ncl)//2]:.2f} max {ncl[-1]:.2f}")
# recorded
rec = collections.defaultdict(set)
for fr in panel.frames(D):
    for m in fr.get("markets") or []:
        if m.get("series") in ("KXDIESELD", "KXAAAGASD"):
            rec[m["series"]].add(m["event"])
for s, v in rec.items():
    cl = sorted(prints[e]["close"] for e in v if e in prints and prints[e].get("close"))
    print(f"== {s}: recorded events {len(v)} ({len(cl)} with a print), first close {H(cl[0]) if cl else '-'}Z last {H(cl[-1]) if cl else '-'}Z")
