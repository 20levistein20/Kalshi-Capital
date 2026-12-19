"""P6 post-buzzer ladder-lock screen (archive, read-only).

Question (SETTLELAG-008, the P6-shaped slice): after Kalshi closes an NBA game's KXNBAGAME winner
market, the player props stay open 10-26 min. Do the props' OWN ladders contain a fee-net monotone
lock in that window -- YES on rung a + NO on rung b > a of the same player/stat, which pays >= $1 in
every outcome -- so that the post-close residual is reachable by arithmetic alone, with no box score?

Frames: data/snaps/*/*.json.gz (slow tick, ~30 min). A game is "post-close" in a frame when its
KXNBAGAME legs were in an earlier frame (<= 8 h before) and are absent from this one, while its props
are still listed. Pre-close frames of the same games are counted as a control.
A planted control (rung 10+ YES ask 0.50 vs rung 12+ YES bid 0.60 -> lock 0.90) must fire.

Usage: python3 -W ignore pods/P6/research/p6_postbuzzer_ladder_screen.py
"""
import glob, gzip, json, math, re, sys
from collections import defaultdict

PROPS = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBABLK", "KXNBASTL")
TK = re.compile(r"^K:(KXNBA[A-Z0-9]+)-(\d\d[A-Z]{3}\d\d)([A-Z]+)-([A-Z0-9]+?)-?(\d+)$")


def fee(p, c=100):
    return math.ceil(0.07 * c * p * (1 - p) - 1e-9) / 100.0 / c  # $ per contract, taker


def parse(mid):
    m = TK.match(mid)
    if not m:
        return None
    series, date, game, player, strike = m.groups()
    return series, date + game, player, int(strike)


def locks(rungs):
    """rungs: {strike: market}. Return list of (gross, net, size, a, b)."""
    out = []
    ks = sorted(rungs)
    for i, a in enumerate(ks):
        ya = rungs[a].get("ya")
        if ya is None:
            continue
        for b in ks[i + 1:]:
            yb = rungs[b].get("yb")  # NO ask on b = 1 - YES bid on b
            if yb is None:
                continue
            na = round(1 - yb, 4)
            cost = ya + na
            gross = 1 - cost
            net = gross - fee(ya) - fee(na)
            size = min(rungs[a].get("yas") or 0, rungs[b].get("ybs") or 0)
            out.append((round(gross, 4), round(net, 4), size, a, b))
    return out


def main():
    files = sorted(glob.glob("data/snaps/*/*.json.gz"))
    seen_game = {}  # game -> last ts seen with KXNBAGAME
    stats = defaultdict(lambda: [0, 0, 0, 0])  # phase -> [ladder-frames, pairs, gross>0, net>0]
    hits, best = [], {}
    # planted control
    ctl = locks({10: {"ya": 0.50, "yas": 50}, 12: {"yb": 0.60, "ybs": 50}})
    assert any(n > 0 for _, n, *_ in ctl), "control did not fire"
    for f in files:
        try:
            d = json.load(gzip.open(f))
        except Exception:
            continue
        ts = d.get("ts", 0)
        games_now = set()
        ladders = defaultdict(dict)
        for m in d["markets"]:
            s = m.get("series")
            if s == "KXNBAGAME":
                g = m["event"].split("-", 1)[1]
                games_now.add(g)
                seen_game[g] = ts
            elif s in PROPS and m.get("status") == "active":
                p = parse(m["id"])
                if p:
                    ladders[(p[0], p[1], p[2])][p[3]] = m
        for (series, game, player), rungs in ladders.items():
            if len(rungs) < 2:
                continue
            if game in games_now:
                phase = "pre-close"
            elif game in seen_game and 0 < ts - seen_game[game] <= 8 * 3600:
                phase = "post-close"
            else:
                continue
            L = locks(rungs)
            st = stats[phase]
            st[0] += 1
            st[1] += len(L)
            for g, n, sz, a, b in L:
                st[2] += g > 0
                st[3] += n > 0
                key = phase
                if key not in best or n > best[key][0]:
                    best[key] = (n, g, sz, f, f"{series}-{game}-{player} {a}+/{b}+")
                if g > 0:
                    hits.append((phase, f, f"{series}-{game}-{player}", a, b, g, n, sz))
    print(f"frames {len(files)}; control fires: yes")
    for ph in ("pre-close", "post-close"):
        lf, pr, gp, npos = stats[ph]
        print(f"{ph:10s} ladder-frames {lf:6d} pairs {pr:7d} gross>0 {gp:4d} net>0 {npos:4d} best {best.get(ph)}")
    for h in hits[:40]:
        print("HIT", *h)


if __name__ == "__main__":
    main()
