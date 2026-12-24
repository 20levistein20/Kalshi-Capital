#!/usr/bin/env python3
"""CROSSTENOR-625 / what do the perps do while their underlying is closed? Ledger frames only (data/snaps, 30-min), read-only.
Windows (UTC, all taken from the ledger's own frame clock, none from outside): WEEKEND = frames from the first frame (Sat 12-19 23:36Z) to Sun 12-20 22:59Z;
HALT22 = 22:00-22:59Z on the weekdays 12-21,22,23 (daily 22:00-23:00Z break); THU08 = Thu 12-24 08:00-09:59Z (weekly maintenance).
For each perp and window: n frames, distinct ref values, ref range in bps, distinct mid values, mid range in bps, median spread in bps, open flag values.
Run: python3 -I research/notes/crosstenor-625-perp-closed.py"""
import glob, gzip, json, os, datetime as dt, statistics as st
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
UTC = dt.timezone.utc
def T(ts): return dt.datetime.fromtimestamp(ts, UTC)
frames = []
for p in sorted(glob.glob(ROOT + "/data/snaps/*/*.json.gz")):
    d = json.load(gzip.open(p)); frames.append((d["ts"], d["perps"]))
def win(ts):
    t = T(ts); k = (t.month, t.day, t.hour)
    if (t.month, t.day) == (12, 19) or ((t.month, t.day) == (12, 20) and t.hour < 23): return "WEEKEND Sat12-19 23:36Z..Sun12-20 22:59Z"
    if t.hour == 22 and (t.month, t.day) in ((12, 21), (12, 22), (12, 23)): return "HALT22 (22:00-22:59Z, 12-21/22/23 pooled per day)"
    if (t.month, t.day) == (12, 24) and 8 <= t.hour <= 9: return "THU08 maintenance 12-24 08:00-09:59Z"
    # windows that the ledger cannot hold yet (frames end 12-24 12:40Z); they fill in automatically after the next data sync
    if (t.month, t.day) == (12, 24) and (t.hour, t.minute) >= (18, 45): return "XMASEVE early-close tail 12-24 18:45Z..23:59Z (WTI perp next_close_ts 18:45Z)"
    if (t.month, t.day) in ((12, 25), (12, 26)) or ((t.month, t.day) == (12, 27) and t.hour < 23): return "XMAS Fri 12-25 00:00Z .. Sun 12-27 22:59Z (CME no settlement 12-25; ICE closed 12-25)"
    return None
names = ["P:KXWTIFUTURE", "P:KXBRENTFUTURE", "P:KXHHGASFUTURE", "P:KXGOLDPERP", "P:KXSILVERPERP", "P:KXCOPPERPERP", "P:KXRBOBFUTURE", "P:KXDIESELFUTURE"]
rows = {}
for ts, pp in frames:
    w = win(ts)
    if not w: continue
    for n in names:
        q = pp.get(n)
        if not q or q.get("ref") is None: continue
        key = (w, n, T(ts).strftime("%m-%d") if w.startswith("HALT22") else "")
        rows.setdefault(key, []).append(q)
print("window | perp | n | distinct ref | ref range bps | distinct mid | mid range bps | median spread bps | open flags")
for key in sorted(rows):
    v = rows[key]; w, n, day = key
    refs = [q["ref"] for q in v]; mids = [(q["bid"] + q["ask"]) / 2 for q in v if q.get("bid") and q.get("ask")]
    sp = [(q["ask"] - q["bid"]) / ((q["ask"] + q["bid"]) / 2) * 1e4 for q in v if q.get("bid") and q.get("ask")]
    rng = lambda x: (max(x) - min(x)) / (sum(x) / len(x)) * 1e4 if x else float("nan")
    print(f"{w[:22]:22s} {day:5s} | {n[2:]:15s} | n={len(v):3d} | ref {len(set(refs)):3d} | {rng(refs):7.1f} | mid {len(set(mids)):3d} | {rng(mids):7.1f} | {st.median(sp) if sp else float('nan'):7.1f} | {sorted(set(q.get('open') for q in v))}")

for w in ("XMASEVE", "XMAS"):
    if not any(k[0].startswith(w) for k in rows): print(f"{w}: 0 frames in the ledger yet (last frame {T(frames[-1][0]).strftime('%m-%d %H:%MZ')})")
