#!/usr/bin/env python3
"""MAKER-006 replay readiness + pre-tip supply census (PM P2, 2026-12-13). Read-only on data/snaps.

    python3 pods/P2/research/maker006_supply.py

Per NBA slate (game date in the ticker) on KXNBA1H (and 1Q): games seen, snaps inside the quoting window
(tip - 60 min >= t, tip = exp - 3 h, MAKER-006), books with room to quote 1c inside (spread >= 3c, so a
quote 1c inside still sits >= 1c from the touch on the other side), and the share of the game's lifetime
contract volume (`vol`, cumulative) that had printed by the last snap at or before tip - 60 min, versus the
last snap seen. That share is the pre-tip supply the bot can reach. No look-ahead in the bot sense: this is a
census of past snaps, not a signal; nothing here is fed to a strategy.
Slates count toward the MAKER-006 seat rule only if game date >= 12-10 (rule: snaps after 12-10 04:07Z).
"""
import collections, glob, gzip, json, os, statistics as st

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
obs = collections.defaultdict(list)          # market id -> [(t, yb, ya, vol, exp)]
ser_of = {}
for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
    try:
        d = json.load(gzip.open(f, "rt"))
    except Exception:
        continue
    t = d["ts"]
    for m in d["markets"]:
        if m.get("series") in ("KXNBA1H", "KXNBA1Q") and m.get("exp"):
            obs[m["id"]].append((t, m.get("yb"), m.get("ya"), m.get("vol") or 0.0, m["exp"]))
            ser_of[m["id"]] = (m["series"], m["event"])

slate = collections.defaultdict(lambda: {"games": set(), "win_snaps": 0, "room": 0, "pre_vol": 0.0, "last_vol": 0.0,
                                         "covered_games": set(), "spreads": []})
for mid, rows in obs.items():
    ser, ev = ser_of[mid]
    day = ev.split("-")[1][:7]               # e.g. 26DEC13
    s = slate[(ser, day)]
    s["games"].add(ev)
    rows.sort()
    exp = rows[-1][4]
    cut = exp - 4 * 3600                      # tip - 60 min
    pre = [r for r in rows if r[0] <= cut]
    for r in pre:
        if r[1] is not None and r[2] is not None:
            s["win_snaps"] += 1
            s["spreads"].append(round(r[2] - r[1], 2))
            if r[2] - r[1] >= 0.03 - 1e-9:
                s["room"] += 1
    if pre and rows[-1][0] > cut:            # seen both before and after the pull: supply share measurable
        s["covered_games"].add(ev)
        s["pre_vol"] += pre[-1][3]
        s["last_vol"] += rows[-1][3]

print("series   slate     games  games_w_pre+post  window_book_snaps  spread>=3c  median_spread  pre-tip vol share  pre-tip contracts (all legs)")
for (ser, day), s in sorted(slate.items(), key=lambda x: (x[0][0], x[0][1][2:5], x[0][1][5:])):
    share = s["pre_vol"] / s["last_vol"] if s["last_vol"] else float("nan")
    med = st.median(s["spreads"]) if s["spreads"] else None
    print(f"{ser:8s} {day}  {len(s['games']):5d}  {len(s['covered_games']):16d}  {s['win_snaps']:17d}  {s['room']:10d}  {med!s:>13}  {share:8.1%}  {s['pre_vol']:12,.0f}")
