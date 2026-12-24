#!/usr/bin/env python3
"""MAKER-811 freeze inventory: will the holiday freeze (12-24 early close to the Sunday 12-27 23:00Z reopen) have any
daily-ladder rung that the probe bot's own gates (strategies/p8_flow/p8_fastclock_flat_maker.py PARAMS: >12 h to close,
spread >= 3 ticks, mid in 0.05-0.95) would quote?  READ-ONLY (data/snaps + the bot file's PARAMS).  Run from the repo root:
    python3 -I research/notes/maker811_freeze_inventory.py
Part 1: listing lead of every daily-six event (first frame it appears in vs its close): when does Kalshi list the next day's ladder?
Part 2: per recorded frame since 12-23, how many rungs pass the bot's price/spread/hours gates (perp state ignored), by series.
Part 3: the latest frame's events and their close times, so the freeze can be read off directly.
Caveat: first-seen is censored at the first recorded frame (2026-12-19 23:36Z), so the 12-21 events' lead is a lower bound."""
import datetime
import glob
import gzip
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from strategies.p8_flow.p8_fastclock_flat_maker import FastClockFlatMaker  # noqa: E402

P = FastClockFlatMaker.PARAMS
SER = tuple(P["series"])


def t(x):
    return datetime.datetime.fromtimestamp(x, datetime.timezone.utc).strftime("%a %m-%d %H:%MZ")


frames = []
for f in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
    try:
        frames.append(json.load(gzip.open(f, "rt")))
    except Exception:
        pass
print(f"frames {len(frames)}  first {t(frames[0]['ts'])}  last {t(frames[-1]['ts'])}")

print("\nPART 1  listing lead (first recorded frame -> close)")
first, close = {}, {}
for d in frames:
    for m in d["markets"]:
        if m["series"] in SER:
            first.setdefault(m["event"], d["ts"])
            close[m["event"]] = m["close"]
for e in sorted(first, key=lambda e: close[e]):
    print(f"  {e[2:]:<22} first {t(first[e])}  close {t(close[e])}  lead {(close[e]-first[e])/3600:5.1f} h")

print("\nPART 2  rungs passing the bot's gates per frame (perp state ignored): count by series, since 12-23 00:00Z")
cut = datetime.datetime(2026, 12, 23, tzinfo=datetime.timezone.utc).timestamp()
for d in frames:
    if d["ts"] < cut:
        continue
    cnt = {s: 0 for s in SER}
    for m in d["markets"]:
        s = m["series"]
        if s not in SER or m.get("status") not in (None, "active"):
            continue
        ya, nb = m.get("ya"), m.get("nb")
        if ya is None or nb is None:
            continue
        yb = round(1 - m["na"], 4) if m.get("na") is not None else None
        # engine view: yb = best YES bid, ya = best YES ask, nb = best NO bid
        yb = m.get("yb", yb)
        if yb is None:
            continue
        tk = float(m.get("tick") or 0.01)
        if (m["close"] - d["ts"]) <= P["min_hours"] * 3600:
            continue
        if round((ya - yb) / tk) < P["min_spread_ticks"] or not (P["p_lo"] <= (ya + yb) / 2 <= P["p_hi"]):
            continue
        cnt[s] += 1
    print(f"  {t(d['ts'])}  " + " ".join(f"{s[2:6]}:{n:2d}" for s, n in cnt.items()) + f"  total {sum(cnt.values())}")

print("\nPART 3  latest frame events (daily-six) and close")
ev = {}
for m in frames[-1]["markets"]:
    if m["series"] in SER:
        ev.setdefault(m["event"], [m["close"], 0])[1] += 1
for e, (c, n) in sorted(ev.items(), key=lambda kv: kv[1][0]):
    print(f"  {e[2:]:<22} close {t(c)}  legs {n}  hours to last frame {(c-frames[-1]['ts'])/3600:5.1f}")
