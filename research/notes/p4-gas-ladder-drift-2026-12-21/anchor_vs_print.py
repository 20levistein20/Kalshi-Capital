"""How close was the bot's ladder anchor (0.5 crossing of the nearest daily ladder) to the AAA print that settled, for the two daily
events the ledger saw to expiry? Prints are public Kalshi results (public_results.json: highest rung that paid / lowest that did not).
Run replay.py --out FILE first (writes FILE.json). n = 2 dates: an illustration of anchor error, not a calibration."""
import json, sys, datetime
rows = json.load(open(sys.argv[1]))
bracket = {"12-20": (3.340, 3.345), "12-21": (3.340, 3.345)}   # from public_results.json: D rungs 3.340 paid / 3.345 did not, both dates
U = datetime.timezone.utc
for day, (lo, hi) in bracket.items():
    xs = []
    for r in rows:
        t = datetime.datetime.fromtimestamp(r["ts"], U)
        a = r["cnt"].get("anchor")
        # anchor frames whose nearest daily event is that date: closes 04:59Z of the date
        close = datetime.datetime(2026, int(day[:2]), int(day[3:]), 4, 59, tzinfo=U)
        if a is not None and close - datetime.timedelta(hours=24) < t < close:
            xs.append((t.strftime("%H:%MZ"), a))
    mid = 0.5 * (lo + hi)
    err = [a - mid for _t, a in xs]
    print(f"D-{day}: print in ({lo}, {hi}] mid {mid:.4f}; {len(xs)} anchor frames; anchor min {min(a for _t, a in xs):.4f} max {max(a for _t, a in xs):.4f}; "
          f"error vs mid {min(err) * 100:+.2f}c..{max(err) * 100:+.2f}c; last anchor {xs[-1][1]:.4f} at {xs[-1][0]}; print inside anchor range: {min(a for _t, a in xs) <= hi and max(a for _t, a in xs) >= lo}")
