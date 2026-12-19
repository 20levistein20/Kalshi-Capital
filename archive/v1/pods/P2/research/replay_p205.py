"""Replay P2-05 (p2_wx_ladder) stateless quote rule on the engine's compact snapshots (read-only).
For each quote it would post: distance to the rung's own microprice-free mid, to the last print.
(Ladder fair = normalised microprice mids, the bot's own.) No fade/skew/pull memory, no NWS
bound (ext is not kept in compact snaps) - so this is an upper bound on what it quotes."""
import glob, gzip, json, math, statistics, sys, collections
sys.path.insert(0, "/home/claude/kalshi-capital")
from strategies.p2_maker import p2_wx_ladder as W

P = W.WeatherLadderMaker.PARAMS
SER = {"KXHIGHAUS", "KXHIGHDEN", "KXHIGHLAX"}   # P2's CIO split
rows, gates = [], collections.Counter()
files = sorted(glob.glob("/home/claude/kalshi-capital/data/snaps/*/*.json.gz"))
for f in files:
    s = json.load(gzip.open(f)); now = s["ts"]
    lad = collections.defaultdict(list)
    for m in s["markets"]:
        if m.get("cat") == "weather" and m.get("series") in SER and m.get("event"):
            lad[m["event"]].append(m)
    for ev, ms in lad.items():
        gates["ladders"] += 1
        if len(ms) < P["min_legs"]:
            gates["few_legs"] += 1; continue
        rng = [W.bucket_range(m["strike"]) for m in ms]
        o = sorted(range(len(ms)), key=lambda i: rng[i][0] if rng[i][0] is not None else -1e9)
        ms = [ms[i] for i in o]; rng = [rng[i] for i in o]
        date = W.obs_date(ev[2:]); close = min(m["close"] for m in ms)
        off = ((int(close // 3600) % 24) - 1) % 24
        cutoff = min(W.day_ts(date) + off * 3600.0, close - 3600.0)
        if now >= cutoff:
            gates["obs_day_started"] += 1; continue
        mids = []
        for m in ms:
            b = m.get("yb") if (m.get("ybs") or 0) >= P["min_level"] else None
            a = m.get("ya") if (m.get("yas") or 0) >= P["min_level"] else None
            if b is not None and a is not None:
                mids.append((b * m["yas"] + a * m["ybs"]) / (m["ybs"] + m["yas"]))
            else:
                mids.append(((m.get("yb") or 0) + (m["ya"] if m.get("ya") is not None else 1)) / 2)
        sm = sum(mids)
        if not (P["sum_ok"][0] <= sm <= P["sum_ok"][1]):
            gates["sum_bad"] += 1; continue
        fair = [x / sm for x in mids]
        for i, m in enumerate(ms):
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None: continue
            gates["rungs"] += 1
            if not (P["band"][0] <= fair[i] <= P["band"][1]):
                gates["out_of_band"] += 1; continue
            if ya - yb < P["min_spread"] - 1e-9:
                gates["spread_lt_2c"] += 1; continue
            tk = 0.01; imp = tk if ya - yb >= 3 * tk - 1e-9 else 0.0
            bid = math.floor(min(yb + imp, fair[i] - P["offset"]) / tk + 1e-9) * tk
            ask = math.ceil(max(ya - imp, fair[i] + P["offset"]) / tk - 1e-9) * tk
            mid = (yb + ya) / 2
            rows.append(dict(f=f[-20:], id=m["id"], yb=yb, ya=ya, bid=round(bid, 2), ask=round(ask, 2), fair=round(fair[i], 3),
                             mid=mid, last=m.get("last"), touch_b=abs(bid - yb) < 1e-9, touch_a=abs(ask - ya) < 1e-9))
print("snap files", len(files), dict(gates))
print("quotes", len(rows))
if rows:
    d_mid = [max(abs(r["bid"] - r["mid"]), abs(r["ask"] - r["mid"])) for r in rows]
    d_last = [min(abs(r["bid"] - r["last"]), abs(r["ask"] - r["last"])) for r in rows if r["last"] is not None]
    d_fair = [max(r["fair"] - r["bid"], r["ask"] - r["fair"]) for r in rows]
    q = lambda xs: [round(statistics.quantiles(xs, n=10)[k], 3) for k in (0, 4, 8)] if len(xs) > 9 else sorted(xs)
    print("half-width vs book mid  p10/p50/p90", q(d_mid), "max", round(max(d_mid), 3))
    print("nearest side vs last    p10/p50/p90", q(d_last), "max", round(max(d_last), 3))
    print("half-width vs ladder fair p10/p50/p90", q(d_fair))
    print("bid at touch", sum(r["touch_b"] for r in rows), "ask at touch", sum(r["touch_a"] for r in rows))
    print("spread dist of quoted rungs", collections.Counter(round(r["ya"] - r["yb"], 2) for r in rows))
    for r in rows[:8]: print(r)
