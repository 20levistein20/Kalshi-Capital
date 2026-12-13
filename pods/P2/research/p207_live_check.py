"""P2-07 live check (PM P2, 2026-12-13). Read-only: archived snaps + the P2-07 account on the synced ledger.

1. Listing clock: when each next-day KXHIGH ladder of P2-07's seven series first appears (market `open`).
2. Shoulder supply: replays P2-07's own in-window + band + edge filter (imported from the strategy, no copy)
   on every archived snap, so 'in-window ladders: N, shoulder picks: M' can be compared with what the
   archive says it should be at that clock time. Fees: maker cost is taken as 0 (KXHIGH is maker-free; the
   strategy itself skips any ladder with fee[2] != 0). Snaps are a 30-min grain and may hold partial ladders;
   a ladder with < min_legs legs in a snap is counted as 'partial', not as a miss.
3. The account: notes, resting orders, positions, rejects.
No look-ahead: every count uses only the fields of the snap at that time.
"""
import collections, datetime as dt, glob, gzip, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from strategies.p2_maker.p2_wx_shoulder_no_m2 import LST_UTC, WeatherShoulderNoMaker, day_ts, obs_day  # noqa: E402

P = WeatherShoulderNoMaker.PARAMS
SER = set(P["series"])
Z = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H:%MZ")

opens, rows = {}, []
for path in sorted(glob.glob(os.path.join(ROOT, "data/snaps/*/*.json.gz"))):
    try:
        snap = json.load(gzip.open(path, "rt"))
    except Exception:
        continue
    now = snap.get("ts") or 0
    lad = collections.defaultdict(list)
    for m in snap.get("markets", []):
        if m.get("series") in SER and m.get("cat") == "weather" and m.get("event"):
            lad[m["event"]].append(m)
            opens.setdefault(m["event"], m.get("open") or 0)
    inwin = partial = picks = 0
    for ev, ms in lad.items():
        day, off = obs_day(ev), LST_UTC.get(ms[0]["series"])
        close = min((m.get("close") or 0) for m in ms)
        if day is None or off is None or not close:
            continue
        if now >= day_ts(day) + off * 3600 or close - now > P["max_days"] * 86400:
            continue
        if len(ms) < P["min_legs"]:
            partial += 1
            continue
        inwin += 1
        raw = [((m.get("yb") or 0) + (m["ya"] if m.get("ya") is not None else 1.0)) / 2 for m in ms]
        tot = sum(raw)
        for m, r in zip(ms, raw):
            ya = m.get("ya")
            if m.get("yb") is None or ya is None or tot <= 0 or r / tot >= P["band_cap"]:
                continue
            if not (P["y_lo"] - 1e-9 <= ya <= P["y_hi"] + 1e-9):
                continue
            b = 1 - ya
            edge = b * (1 + P["ret"]) - b - P["haircut"]
            if edge >= P["min_edge"]:
                picks += 1
    rows.append((now, inwin, partial, picks))

print("== 1. listing clock (first `open` of each ladder in the archive)")
clock = collections.Counter(Z(o)[6:] for o in opens.values() if o)
print("  open time-of-day UTC:", dict(clock), " ladders:", len(opens))
print("== 2. archived snaps: in-window full ladders / partial / shoulder picks (P2-07 filter)")
for now, a, b, c in rows:
    if a or b:
        print(f"  {Z(now)}  in-window {a:2d}  partial {b:2d}  picks {c:2d}")
win = [r for r in rows if r[1]]
print(f"  snaps with >=1 in-window full ladder: {len(win)}; with >=1 pick: {sum(1 for r in win if r[3])};"
      f" picks per such snap: {sum(r[3] for r in win) / max(1, len(win)):.2f}")
print("== 3. P2-07 account")
acc = json.load(open(os.path.join(ROOT, "data/accounts/P2-07.json")))
for k in ("alloc", "cash", "n_fills", "rej", "errs", "last_reject", "last_error", "notes"):
    print(f"  {k}: {acc.get(k)}")
print(f"  resting orders: {len(acc.get('orders') or [])}; positions: {len(acc.get('pos') or {})}")
