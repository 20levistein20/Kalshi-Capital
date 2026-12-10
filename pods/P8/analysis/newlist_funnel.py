"""P8-05 (p8_newlist_maker) candidate funnel replayed over data/snaps (2026-12-10, PM Kenji Albrecht).

Why: P8-05 has oid 0 (never placed an order) after ~32 h live. This counts, per snap, how many markets survive each
filter of `targets()` in order, so the starving filter is named rather than guessed. Mirrors the file's logic on the
snapshot dicts (subject = event; the file also excludes G: sports subjects, which these 8 series never are).
Usage: python3 pods/P8/analysis/newlist_funnel.py
"""
import collections, glob, gzip, json

SERIES = {"KXNUMSHUTDOWNS", "KXSTOPGAPLEN", "KXAAAGASW", "KXAAAGASM", "KXFED", "KXCPI", "KXPAYROLLS", "KXU3"}
MAX_DAYS, MIN_SPREAD, BAND, MAX_SIB, MAX_GAP = 14, 0.03, (0.06, 0.94), 0.12, 0.25


def up_point(m):
    s = m.get("strike") or {}; t = s.get("type")
    if t in ("greater", "greater_or_equal") and s.get("floor") is not None: return float(s["floor"]), 1
    if t in ("less", "less_or_equal") and s.get("cap") is not None: return float(s["cap"]), -1
    return None


stage = collections.Counter(); snaps_with_target = 0; files = sorted(glob.glob("data/snaps/*/*.json.gz"))
ser_seen = collections.Counter(); untraded_examples = set()
for f in files:
    d = json.load(gzip.open(f)); now = d["ts"]; lad = collections.defaultdict(list); got = 0
    for m in d["markets"]:
        if m.get("series") not in SERIES: continue
        stage["0 in series"] += 1
        t = m.get("exp") or m.get("close")
        if m.get("status") not in (None, "active") or not (t and now < t <= now + MAX_DAYS * 86400): continue
        stage["1 active, <=14d"] += 1; ser_seen[m["series"]] += 1
        if m.get("und"): continue
        pt = up_point(m)
        if pt is None: continue
        stage["2 one-sided strike"] += 1
        lad[m["event"]].append((pt[0], pt[1], m))
    for e, rows in lad.items():
        rows.sort(key=lambda r: (r[0], r[2]["id"]))
        known = [(t, ((m["yb"] + m["ya"]) / 2) if s > 0 else 1 - (m["yb"] + m["ya"]) / 2, m["id"]) for t, s, m in rows
                 if m.get("yb") is not None and m.get("ya") is not None and m["ya"] - m["yb"] <= MAX_SIB and (m.get("vol") or 0) > 0]
        for t, s, m in rows:
            if not (m.get("new") or not (m.get("vol") or 0) > 0): continue
            stage["3 new or untraded"] += 1; untraded_examples.add(m["id"])
            if m.get("yb") is None or m.get("ya") is None: continue
            stage["4 two-sided quote"] += 1
            mid = (m["yb"] + m["ya"]) / 2
            if m["ya"] - m["yb"] < MIN_SPREAD: continue
            stage["5 spread >= 3c"] += 1
            if not BAND[0] <= mid <= BAND[1]: continue
            stage["6 mid in [0.06,0.94]"] += 1
            lo = [k for k in known if k[0] < t and k[2] != m["id"]]; hi = [k for k in known if k[0] > t and k[2] != m["id"]]
            if not lo or not hi: continue
            stage["7 traded neighbours both sides"] += 1
            pl, pu = lo[-1][1], hi[0][1]
            if pl < pu or pl - pu > MAX_GAP: continue
            stage["8 consistent neighbours (target)"] += 1; got += 1
    snaps_with_target += got > 0
print(f"snaps {len(files)}; snaps with >= 1 target: {snaps_with_target}")
for k in sorted(stage): print(f"  {k:34s} {stage[k]}")
print("series active within 14 d (market-snaps):", dict(ser_seen))
print("distinct new/untraded strikes:", len(untraded_examples), sorted(untraded_examples)[:12])
