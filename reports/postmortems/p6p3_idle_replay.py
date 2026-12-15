#!/usr/bin/env python3
"""CRO post-mortem replay (2026-12-15 bell B): P6-02, P6-03, P6-06 and P3-05, all retired `idle` with 0 fills.

Read-only on data/. Replays every ok snapshot under data/snaps through each bot's OWN window/grouping code
(P6-02 GameLadderSweep.collect, P6-03 GameLineCoherence.games, P6-06 PropLadderPair.ladders, P3-05
StaleBracketPickoff.collect/.sibling/.tight) and measures, per subject-frame (one ladder / one game / one
bracket in one snapshot), the closest approach to the bot's trigger:

  P6-02, P6-06  gross = stricter rung YES bid - looser rung YES ask (every looser/stricter pair, all prices)
  P6-03         identity 1: spread_k YES bid - same-team ML YES ask; identity 2: YES bid A-side + YES bid B-side - 1
  P3-05         edge = sibling fair - (ask + taker fee) per side, for the 8 near-spot brackets of the 2 nearest
                closes per underlying. This is the PRICE condition only. The bot additionally needs a spot jump
                between consecutive 2-min ticks and an unchanged quote (price and size): those cannot be tested
                on 30-min snaps, and they can only remove candidates, so this count is an upper bound.
                Spot is not in the snaps: it is approximated by the KXBTCD/KXETHD strike where the ladder mid
                crosses 0.50 (linear interpolation); it only selects WHICH 8 brackets are "near".

Net uses ctx.fee at q = floor(0.5 x min displayed ask size) (q >= 1), as the bots do. Uses the P6 researcher's
harness helpers (pods/P6/research/p6_gate_count_audit.py: load_snaps, restore_sizes, make_ctx) unchanged.

Usage: python3 reports/postmortems/p6p3_idle_replay.py
"""
from __future__ import annotations

import bisect
import collections
import json
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pods", "P6", "research"))

import p6_gate_count_audit as H  # noqa: E402
from engine.model import new_account  # noqa: E402
from engine.runner import build_view  # noqa: E402
from strategies.p3_ranges import p3_stale_pickoff as S05  # noqa: E402
from strategies.p6_sports import p6_game_ladder_sweep as S02  # noqa: E402
from strategies.p6_sports import p6_game_line_coherence as S03  # noqa: E402
from strategies.p6_sports import p6_prop_ladder_pair as S06  # noqa: E402

C = 100.0


def bucket(g):
    c = round(g * C)
    if c > 0:
        return ">0c"
    if c == 0:
        return "0c"
    if c == -1:
        return "-1c"
    if c >= -4:
        return "-4..-2c"
    return "<=-5c"


ORDER = [">0c", "0c", "-1c", "-4..-2c", "<=-5c"]


def net_of(ctx, legs, payoff=1.0):
    q = max(1, math.floor(0.5 * min(s for _, _, s in legs)))
    gross = payoff - sum(px for _, px, _ in legs)
    return gross, gross - sum(ctx.fee(m.id, px, q) for m, px, _ in legs) / q, q


class Acc:
    def __init__(self, name):
        self.name = name
        self.frames = 0              # subject-frames with >= 1 evaluable pair
        self.hist = collections.Counter()
        self.hist_px = collections.Counter()   # same, pairs restricted to the bot's min_px band
        self.exact = collections.Counter()
        self.exact_px = collections.Counter()
        self.pos = []                # (ts, gross, net, label) for gross > 0
        self.best_net = None
        self.subjects = set()
        self.snaps_with = 0

    def frame(self, key, best, best_px):
        if best is None:
            return
        self.frames += 1
        self.subjects.add(key)
        self.hist[bucket(best)] += 1
        self.exact[round(best * C)] += 1
        if best_px is not None:
            self.hist_px[bucket(best_px)] += 1
            self.exact_px[round(best_px * C)] += 1

    def show(self):
        h = " ".join(f"{k} {self.hist[k]}" for k in ORDER)
        hp = " ".join(f"{k} {self.hist_px[k]}" for k in ORDER)
        print(f"{self.name}: {self.frames} subject-frames ({len(self.subjects)} distinct subjects, "
              f"{self.snaps_with} snaps with >= 1)")
        print(f"  best gross per subject-frame, all prices : {h}")
        print(f"  best gross per subject-frame, min_px band: {hp}")
        top = lambda c: ", ".join(f"{k:+d}c x{c[k]}" for k in sorted(c, reverse=True)[:4])  # noqa: E731
        print(f"  top cents, all prices: {top(self.exact)}; min_px band: {top(self.exact_px)}")
        print(f"  gross > 0 pair-frames: {len(self.pos)}")
        for ts, g, n, lab in sorted(self.pos, key=lambda r: -r[2])[:8]:
            print(f"    {H.hm(ts)} gross {g*C:+.1f}c net {n*C:+.1f}c {lab}")


def p02(bot, ctx, A):
    p = bot.p
    lad = bot.collect(ctx)
    A.snaps_with += bool(lad)
    for key, rungs in lad.items():
        best = best_px = None
        for i in range(len(rungs)):
            li, lo = rungs[i]
            if lo.ya is None:
                continue
            for j in range(i + 1, len(rungs)):
                lj, hi = rungs[j]
                if lj <= li or hi.yb is None:
                    continue
                g = hi.yb - lo.ya
                best = g if best is None else max(best, g)
                inband = p.min_px <= lo.ya <= 1 - p.min_px and p.min_px <= 1 - hi.yb <= 1 - p.min_px
                if inband:
                    best_px = g if best_px is None else max(best_px, g)
                if g > 1e-9:
                    gg, n, q = net_of(ctx, [(lo, lo.ya, lo.ask_size("Y")), (hi, round(1 - hi.yb, 6), hi.ask_size("N"))])
                    A.pos.append((ctx.now, gg, n, f"YES {lo.id[2:]}@{lo.ya:.2f} + NO {hi.id[2:]}@{1-hi.yb:.2f} q{q}"
                                  f"{'' if inband else ' (outside min_px)'}"))
        A.frame(key, best, best_px)


def p06(bot, ctx, A):
    p = bot.p
    lad = bot.ladders(ctx)
    A.snaps_with += bool(lad)
    for key, rungs in lad.items():
        best = best_px = None
        for i in range(len(rungs)):
            li, lo = rungs[i]
            if lo.ya is None:
                continue
            for j in range(i + 1, len(rungs)):
                lj, hi = rungs[j]
                if lj <= li or hi.yb is None:
                    continue
                g = hi.yb - lo.ya
                best = g if best is None else max(best, g)
                inband = p.min_px <= lo.ya <= 1 - p.min_px and p.min_px <= 1 - hi.yb <= 1 - p.min_px
                if inband:
                    best_px = g if best_px is None else max(best_px, g)
                if g > 1e-9:
                    gg, n, q = net_of(ctx, [(lo, lo.ya, lo.ask_size("Y")), (hi, round(1 - hi.yb, 6), hi.ask_size("N"))])
                    A.pos.append((ctx.now, gg, n, f"YES {lo.id[2:]}@{lo.ya:.2f} + NO {hi.id[2:]}@{1-hi.yb:.2f} q{q}"
                                  f"{'' if inband else ' (outside min_px)'}"))
        A.frame(key, best, best_px)


def p03(bot, ctx, A, A1, A2):
    p = bot.p
    games = bot.games(ctx)
    A.snaps_with += bool(games)
    for key, rungs in games.items():
        kinds = {r[2] == "ml" for r in rungs}
        best = best_px = None
        b1 = b2 = None
        for a in range(len(rungs)):
            ta, la, _, ma = rungs[a]
            for b in range(len(rungs)):
                if a == b:
                    continue
                tb, lb, _, mb = rungs[b]
                if ta == tb and la == 0.0 and lb > 0.0:
                    if ma.ya is None or mb.yb is None:
                        continue
                    g, legs, which = mb.yb - ma.ya, [(ma, ma.ya, ma.ask_size("Y")), (mb, round(1 - mb.yb, 6), mb.ask_size("N"))], 1
                elif ta < tb and not (la == 0.0 and lb == 0.0):
                    if ma.yb is None or mb.yb is None:
                        continue
                    g, legs, which = ma.yb + mb.yb - 1.0, [(ma, round(1 - ma.yb, 6), ma.ask_size("N")),
                                                           (mb, round(1 - mb.yb, 6), mb.ask_size("N"))], 2
                else:
                    continue
                best = g if best is None else max(best, g)
                if which == 1:
                    b1 = g if b1 is None else max(b1, g)
                else:
                    b2 = g if b2 is None else max(b2, g)
                inband = all(p.min_px <= px <= 1 - p.min_px for _, px, _ in legs)
                if inband:
                    best_px = g if best_px is None else max(best_px, g)
                if g > 1e-9:
                    gg, n, q = net_of(ctx, legs)
                    A.pos.append((ctx.now, gg, n, " + ".join(f"{m.id[2:]}@{px:.2f}" for m, px, _ in legs) + f" q{q}"
                                  f" id{which}{'' if inband else ' (outside min_px)'}"))
        A.frame(key, best, best_px)
        A1.frame(key, b1, None)
        A2.frame(key, b2, None)


def ladder_spot(ladder):
    """Strike where the threshold ladder's mid crosses 0.50 (approximate spot; ladder = [(floor, id, m)])."""
    pts = [(fl, m.mid) for fl, _, m in ladder if m.mid is not None]
    for (f0, p0), (f1, p1) in zip(pts, pts[1:]):
        if p0 >= 0.5 >= p1 and p0 != p1:
            return f0 + (p0 - 0.5) / (p0 - p1) * (f1 - f0)
    return None


def p05(bot, ctx, A, stats):
    p = bot.p
    ladders, brackets = bot.collect(ctx)
    keys, per_und = [], {}
    for key in sorted(brackets, key=lambda k: (k[1], k[0])):
        if per_und.get(key[0], 0) < p.events_per_und:
            keys.append(key)
            per_und[key[0]] = per_und.get(key[0], 0) + 1
    stats["keys"].append(len(keys))
    A.snaps_with += bool(keys)
    for key in keys:
        ladder = ladders.get(key)
        if not ladder:
            stats["key_no_ladder"] += 1
            continue
        spot = ladder_spot(ladder)
        if spot is None:
            stats["key_no_spot"] += 1
            continue
        floors = [r[0] for r in ladder]
        near = []
        for b in brackets[key]:
            lo, hi = float(b.strike["floor"]), float(b.strike["cap"])
            if hi > lo and abs((lo + hi) / 2.0 - spot) <= p.near_widths * (hi - lo):
                near.append((abs((lo + hi) / 2.0 - spot), b.id, b, lo, hi))
        near.sort(key=lambda r: (r[0], r[1]))
        for _, bid, b, lo, hi in near[: p.per_event]:
            stats["near"] += 1
            tol = p.tol_frac * (hi - lo)
            L, H_ = bot.sibling(ladder, floors, lo, tol), bot.sibling(ladder, floors, hi, tol)
            if L is None or H_ is None or L.id == H_.id:
                stats["no_sibling"] += 1
                continue
            if not bot.tight(L) or not bot.tight(H_):
                stats["sibling_wide"] += 1
                continue
            stats["sib_ok"] += 1
            fair = min(1.0, max(0.0, L.mid - H_.mid))
            best = None
            for side, ask, sz, fs in (("Y", b.ya, b.yas, fair), ("N", b.na, b.nas, 1.0 - fair)):
                if ask is None or not sz or not (0.02 <= ask <= 0.98):
                    continue
                e = fs - ctx.cost_per(bid, ask)
                if best is None or e > best[0]:
                    best = (e, side, ask, fs)
            if best is None:
                stats["no_ask"] += 1
                continue
            A.frame(bid, best[0], None)
            if best[0] >= 0:
                A.pos.append((ctx.now, best[0], best[0], f"{bid[2:]} {best[1]} ask {best[2]:.2f} fair {best[3]:.3f}"))


def main():
    with open(os.path.join(ROOT, "config", "fund.json")) as f:
        cfg = json.load(f)
    snaps = H.load_snaps()
    print(f"snaps: {len(snaps)} ({H.hm(snaps[0]['ts'])} .. {H.hm(snaps[-1]['ts'])})\n")
    b02, b03, b06, b05 = S02.GameLadderSweep(), S03.GameLineCoherence(), S06.PropLadderPair(), S05.StaleBracketPickoff()
    A02, A03, A06 = Acc("P6-02 ladder (event, team)"), Acc("P6-03 game (both identities)"), Acc("P6-06 ladder (series, player)")
    A03a, A03b = Acc("P6-03 identity 1 (spread bid - ML ask)"), Acc("P6-03 identity 2 (cross-team bid sum - 1)")
    A05 = Acc("P3-05 near-spot bracket, edge = fair - ask - fee (best side)")
    st05 = collections.Counter()
    st05["keys"] = []
    for snap in snaps:
        now = float(snap["ts"])
        view = build_view(H.restore_sizes(snap), {})
        mk = lambda bid: H.make_ctx(now, view, cfg, new_account(bid, "P6", H.CASH, now))  # noqa: E731
        p02(b02, mk("P6-02"), A02)
        p03(b03, mk("P6-03"), A03, A03a, A03b)
        p06(b06, mk("P6-06"), A06)
        p05(b05, mk("P3-05"), A05, st05)
    for A in (A02, A03, A03a, A03b, A06):   # (identity 1/2 rows: the band line and snap count are not filled)
        A.show()
        print()
    A05.show()
    k = st05.pop("keys")
    print(f"  (und, close) keys per snap: min {min(k)} median {sorted(k)[len(k)//2]} max {max(k)}; "
          f"funnel {dict(st05)}")
    e = sorted(round(x * C) for x in [r[1] for r in A05.pos])
    strict = [r for r in A05.pos if r[1] >= S05.StaleBracketPickoff.PARAMS["net_min"] - 1e-9]
    print(f"  edge >= 0 frames: {len(e)}; edge >= net_min 3c (unrounded, as the bot): {len(strict)} bracket-frames in "
          f"{len({r[0] for r in strict})} snaps")


if __name__ == "__main__":
    main()
