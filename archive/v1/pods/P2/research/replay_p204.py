"""Replay P2-04 (p2_tsa_ladder) stateless quote rule on the engine's compact snapshots (read-only).

  python3 pods/P2/research/replay_p204.py

For each rung it would quote (flat inventory, no hold/fade memory, i.e. the most it would ever quote):
bid/ask vs the touch, vs the book mid (the bot's own fair), vs the last print, and vs an independent value:
a probit fit Phi^-1(mid) = a + b*K interpolated between the nearest informative
neighbour rungs below and above (spread <= 8c, 3c <= mid <= 97c; no extrapolation). The compact snapshots carry only part of each TSA ladder
(8-9 of 17 KXTSAW rungs, 1-4 KXTSAD rungs), so the bot's monotonicity check sees fewer neighbours than live.
Gates are counted per rung in the order the bot applies them.
"""
import collections, glob, gzip, json, math, os, statistics, sys

ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)
from engine.model import Market  # noqa: E402
from engine.sdk import norm_cdf  # noqa: E402
from strategies.p2_maker import p2_tsa_ladder as T  # noqa: E402

P = T.TsaLadderMaker.PARAMS
S = T.TsaLadderMaker()


def probit(p):
    lo, hi = -8.0, 8.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if norm_cdf(mid) < p else (lo, mid)
    return (lo + hi) / 2


def fit_value(rows, skip):
    """Probit-linear interpolation between the nearest informative rung below and above skip's K
    (spread <= 8c, 3c <= mid <= 97c). No extrapolation: None unless both neighbours exist."""
    k0 = T.strike_k(skip)
    lo = hi = None
    for m in rows:
        if m is skip or m.yb is None or m.ya is None or m.ya - m.yb > 0.08 + 1e-9:
            continue
        mid, k = (m.yb + m.ya) / 2, T.strike_k(m)
        if not 0.03 <= mid <= 0.97:
            continue
        if k < k0 and (lo is None or k > lo[0]):
            lo = (k, probit(mid))
        if k > k0 and (hi is None or k < hi[0]):
            hi = (k, probit(mid))
    if lo is None or hi is None:
        return None
    w = (k0 - lo[0]) / (hi[0] - lo[0])
    return norm_cdf(lo[1] + w * (hi[1] - lo[1]))


class Ctx:
    def __init__(self, now):
        self.now = now


def q3(xs):
    xs = sorted(xs)
    if len(xs) < 10:
        return [round(x, 3) for x in xs]
    qs = statistics.quantiles(xs, n=10)
    return [round(qs[0], 3), round(statistics.median(xs), 3), round(qs[8], 3)]


def main():
    files = sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz")))
    rows, gates, ladders_seen = [], collections.Counter(), collections.Counter()
    for f in files:
        snap = json.load(gzip.open(f))
        now = snap["ts"]
        ctx = Ctx(now)
        lad = collections.defaultdict(list)
        for d in snap["markets"]:
            m = Market(d)
            if m.series in P["series"] and m.event and m.close and T.strike_k(m) is not None:
                lad[m.event].append(m)
        hr = (now % 86400) / 3600
        for ev, ms in sorted(lad.items()):
            ladders_seen[ev] += 1
            ms = sorted(ms, key=lambda m: (T.strike_k(m), m.id))
            gates["ladder_snaps"] += 1
            if P["rel_utc"][0] <= hr < P["rel_utc"][1]:
                gates["L_release_window"] += 1
                continue
            if not S.live(ctx, ms[0]):
                left = (ms[0].close - now) / 3600
                gates["L_outside_window(left %.0fh)" % left if ms[0].series == "KXTSAD" else "L_outside_window_W"] += 1
                continue
            for i, m in enumerate(ms):
                gates["rungs"] += 1
                if m.yb is None or m.ya is None:
                    gates["one_sided"] += 1; continue
                spread, mid = m.ya - m.yb, (m.yb + m.ya) / 2
                if spread < P["min_spread"] - 1e-9:
                    gates["spread_1c"] += 1; continue
                if not (P["band"][0] <= mid <= P["band"][1]):
                    gates["out_of_band"] += 1; continue
                if (m.vol24 or 0) < P["min_vol24"]:
                    gates["vol24_low"] += 1; continue
                if S.rung(ctx, m, ms[i + 1:], {}) is None:
                    gates["incoherent_or_fee"] += 1; continue
                tk = m.tick or 0.01
                fr = mid
                imp = tk if spread >= 3 * tk - 1e-9 else 0.0
                bid = min(m.yb + imp, fr - P["half_edge"])
                ask = max(m.ya - imp, fr + P["half_edge"])
                bid = round(math.floor(bid / tk + 1e-9) * tk, 4)
                ask = round(math.ceil(ask / tk - 1e-9) * tk, 4)
                bid, ask = min(bid, round(m.ya - tk, 4)), max(ask, round(m.yb + tk, 4))
                size = int(min(P["size"], P["vol_share"] * (m.vol24 or 0)))
                if size < 1:
                    gates["size0"] += 1; continue
                v = fit_value(ms, m)
                rows.append(dict(snap=f[-23:-8], id=m.id[2:], yb=m.yb, ya=m.ya, bid=bid, ask=ask, mid=round(mid, 3),
                                 last=m.last, val=None if v is None else round(v, 3), vol24=round(m.vol24 or 0),
                                 size=size, ybs=m.ybs, yas=m.yas))
    print("snap files", len(files), "TSA ladders seen (snaps):", dict(ladders_seen))
    print("gates:", dict(gates))
    print("quotes", len(rows))
    if not rows:
        return
    hw = [max(r["mid"] - r["bid"], r["ask"] - r["mid"]) for r in rows]
    dl = [min(abs(r["bid"] - r["last"]), abs(r["ask"] - r["last"])) for r in rows if r["last"] is not None]
    inside_last = sum(1 for r in rows if r["last"] is not None and r["bid"] <= r["last"] <= r["ask"])
    dv = [(r["val"] - r["bid"], r["ask"] - r["val"]) for r in rows if r["val"] is not None]
    print("half-width vs book mid (c)  p10/p50/p90", [round(100 * x, 1) for x in q3(hw)])
    print("nearest side vs last (c)   p10/p50/p90", [round(100 * x, 1) for x in q3(dl)], " last inside [bid,ask]:",
          inside_last, "/", len(dl))
    if dv:
        print("vs probit value: value-bid (c) p10/p50/p90", [round(100 * x, 1) for x in q3([a for a, b in dv])],
              " ask-value (c)", [round(100 * x, 1) for x in q3([b for a, b in dv])], " n", len(dv),
              " a side through value:", sum(1 for a, b in dv if a < 0 or b < 0))
    print("bid at touch", sum(abs(r["bid"] - r["yb"]) < 1e-9 for r in rows), "one inside", sum(r["bid"] > r["yb"] + 1e-9 for r in rows),
          "| ask at touch", sum(abs(r["ask"] - r["ya"]) < 1e-9 for r in rows), "one inside", sum(r["ask"] < r["ya"] - 1e-9 for r in rows))
    print("spread of quoted rungs", dict(sorted(collections.Counter(round(r["ya"] - r["yb"], 2) for r in rows).items())))
    print("rungs quoted", dict(collections.Counter(r["id"] for r in rows)))
    for r in rows[:: max(1, len(rows) // 10)]:
        print(" ", r)


if __name__ == "__main__":
    main()
