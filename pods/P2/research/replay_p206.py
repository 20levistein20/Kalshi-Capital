"""Replay P2-06 (p2_wx_shoulder_no) stateless quote rule on the engine's compact snapshots (read-only).
P2-06 joins the best NO bid (1 - YES ask). For each candidate: the gap between our NO bid and an independent
NO value (1 - the bucket's ladder-normalised YES mid), and to the last print. No NWS veto (ext is not kept in
compact snaps), no hold/fade memory - so this is an upper bound on what it quotes."""
import glob, gzip, json, statistics, collections

P = dict(series={"KXHIGHAUS", "KXHIGHCHI", "KXHIGHDEN", "KXHIGHLAX", "KXHIGHMIA", "KXHIGHNY", "KXHIGHPHIL"},
         min_legs=6, y_lo=0.13, y_hi=0.18, band_cap=0.20, cutoff_h=25.0, max_days=3)
rows, gates = [], collections.Counter()
files = sorted(glob.glob("/home/claude/kalshi-capital/data/snaps/*/*.json.gz"))
for f in files:
    s = json.load(gzip.open(f)); now = s["ts"]
    lad = collections.defaultdict(list)
    for m in s["markets"]:
        if m.get("cat") == "weather" and m.get("series") in P["series"] and m.get("event"):
            lad[m["event"]].append(m)
    for ev, ms in lad.items():
        gates["ladders"] += 1
        close = min(m.get("close") or 0 for m in ms)
        if len(ms) < P["min_legs"]:
            gates["few_legs"] += 1; continue
        if now >= close - P["cutoff_h"] * 3600 or close - now > P["max_days"] * 86400:
            gates["window"] += 1; continue
        raw = [((m.get("yb") or 0) + (m["ya"] if m.get("ya") is not None else 1)) / 2 for m in ms]
        tot = sum(raw)
        for m, r in zip(ms, raw):
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or r / tot >= P["band_cap"]:
                continue
            if not (P["y_lo"] - 1e-9 <= ya <= P["y_hi"] + 1e-9):
                continue
            no_bid = 1 - ya; no_val = 1 - r / tot
            rows.append(dict(id=m["id"], ya=ya, yb=yb, spread=round(ya - yb, 2), no_bid=round(no_bid, 2),
                             edge_vs_ladder=round(no_val - no_bid, 4), last=m.get("last"), vol24=m.get("vol24")))
q = lambda xs: [round(statistics.quantiles(xs, n=10)[k], 3) for k in (0, 4, 8)] if len(xs) > 9 else sorted(xs)
print("snap files", len(files), dict(gates), "candidate quotes", len(rows), "distinct markets", len({r["id"] for r in rows}))
if rows:
    print("NO-bid edge vs ladder-normalised value (c)  p10/p50/p90", [round(100 * x, 2) for x in q([r["edge_vs_ladder"] for r in rows])])
    print("YES spread of quoted rungs", collections.Counter(r["spread"] for r in rows))
    lp = [abs((1 - r["last"]) - r["no_bid"]) for r in rows if r["last"] is not None]
    print("|NO bid - (1 - last)| p10/p50/p90", q(lp))
    print("vol24 p10/p50/p90", q([r["vol24"] or 0 for r in rows]))
