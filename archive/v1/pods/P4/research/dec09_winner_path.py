"""Path of each Dec 9 KXHIGH winning bucket (market-decided, see dec09_provisional.py) through the Dec 9-10 snapshots:
YES bid/ask and rank of its mid in the ladder. Tests WEATHER-006's open window: after the local peak, was the bracket
above the hourly-METAR max offered at <= 0.40? Reads data/snaps (read-only)."""
import glob, gzip, json
WIN = {"KXHIGHAUS-26DEC09": "B65.5", "KXHIGHCHI-26DEC09": "B47.5", "KXHIGHDEN-26DEC09": "B47.5",
       "KXHIGHLAX-26DEC09": "B76.5", "KXHIGHMIA-26DEC09": "B85.5", "KXHIGHNY-26DEC09": "B50.5",
       "KXHIGHPHIL-26DEC09": "B52.5"}
rows = {ev: [] for ev in WIN}
for f in sorted(glob.glob("data/snaps/2026-12-09/*.json.gz")) + sorted(glob.glob("data/snaps/2026-12-10/*.json.gz")):
    hhmm = f.split("/")[-2][-2:] + "/" + f.split("/")[-1][:4]
    d = json.load(gzip.open(f))
    ladders = {}
    for m in d["markets"]:
        ev = m["event"][2:]
        if ev in WIN:
            ladders.setdefault(ev, []).append(m)
    for ev, ms in ladders.items():
        mid = lambda m: ((m.get("yb") or 0) + (m.get("ya") if m.get("ya") is not None else 1)) / 2
        ms = sorted(ms, key=mid, reverse=True)
        w = [m for m in ms if m["id"].endswith("-" + WIN[ev])]
        if w:
            w = w[0]; rows[ev].append((hhmm, w.get("yb"), w.get("ya"), 1 + ms.index(w)))
for ev, r in rows.items():
    print(ev, WIN[ev], " ".join(f"{t}:{b}/{a}#{k}" for t, b, a, k in r[::2]))
