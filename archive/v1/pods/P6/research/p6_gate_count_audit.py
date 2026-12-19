#!/usr/bin/env python3
"""P6 gate-count audit: are the four zero-order taker arb scanners PATIENT, BLIND or BROKEN?

LESSONS 12-11 (P4-04 rule): a bot whose normal state is "no orders" must show what its gates let through;
zero in-window events for a series that listed today is an outage. P6-02/03/04/06 only ctx.log when they
fire, so this script replays every recorded engine snapshot through each bot's OWN code, read-only, and
counts what each gate lets through.

Usage (from the repo root; read-only on data/, writes nothing):

    python3 pods/P6/research/p6_gate_count_audit.py                 # all snaps under data/snaps/
    python3 pods/P6/research/p6_gate_count_audit.py --per-snap      # also one line per bot per snap
    python3 pods/P6/research/p6_gate_count_audit.py --control       # P6-04 UTALAL positive-control detail

How a snap becomes a tick (what IS modelled):
  - Every data/snaps/<day>/<HHMM>.json.gz with ok=true is one tick at its ts, in time order.
  - Markets are rebuilt as the live engine builds them: engine.model.Market, non-stale only (engine.runner
    build_view, imported). The recorder's _compact drops `nbs`/`nas`; they are restored exactly as the adapter
    sets them (engine/adapters/kalshi.py:107: nbs = yas if nb else 0, nas = ybs if na else 0). Without this
    every NO-leg size reads 0 and every candidate fails the size gate (a replay artefact, not a bot defect).
  - The real engine.sdk.Context is built with a stub account (engine.model.new_account, cash $2,500 = the
    bots' live cash, no positions, no resting orders), an empty History, and limits market_loss $500
    (0.5% x $100k pod capital) / subject_loss $750 (0.30 x ~$2,500 room; assumed, not read from the gate).
    Context.buy only appends to ctx.orders: on_tick's orders are CAPTURED, never executed (no broker).
  - Each bot's ctx.memory (its cooldown dict) is kept between snaps as the engine keeps acct["mem"].
  - Gates counted with the bot's own functions where they exist (all imported read-only):
      P6-02 ladder_of, start_of, GameLadderSweep.sport/.collect, ctx.cost_per/ctx.fee
      P6-03 game_key, team_line, GameLineCoherence.games/.baskets
      P6-04 MoneylineBasket.events/.tradeable/.exhaustive/.no_basket/.yes_basket
      P6-06 rung_line, subject_key, PropLadderPair.ladders/.best_pair, per_contract_cost
    RE-IMPLEMENTED (to count candidates whose margin is below the bot's threshold, which the bot discards
    without trace): P6-02 the market-level window gate of collect (p6_game_ladder_sweep.py:103-111) and the
    rung-vs-cheapest-looser-ask loop of on_tick (:175-187); P6-03 the identity loop of baskets
    (p6_game_line_coherence.py:128-143); P6-04 the NO-subset loop of no_basket (p6_moneyline_basket.py:107-122)
    and the YES sum of yes_basket (:124-135); P6-06 the pair loop of best_pair (p6_prop_ladder_pair.py:129-154).
    The bot's own function is also called on the same input and the two must agree on which candidates clear
    min_net (any disagreement is printed as MISMATCH).
  - Definitions. universe = events (P6-03: games) of the bot's series present in the snap. in-window = those
    with >= 1 market through the bot's time gates (P6-04: every leg tradeable, >= 2 legs). candidates = the
    identities the bot evaluates (P6-02: rung vs cheapest looser YES ask; P6-03: ML/spread and cross-team
    pairs; P6-04: one NO-basket (best subset) + one YES-basket where exhaustive, per event; P6-06: rung pairs).
    gross = payoff floor - sum of leg prices; net = bot's own formula, leg fees by ctx.fee at the bot's own
    displayed size q = floor(fill_frac x displayed ask size) (q forced to 1 where the book shows < 2 lots;
    such candidates could not trade and are counted as no-size). Margins in cents per contract.

What is NOT modelled: the 2-minute fast ticks between 30-min snaps (the live bot sees ~15x more frames,
and fast ticks re-quote by ticker, so their book vintage differs); top-5 depth (`lv`) for watched markets
(snaps carry top of book only, so P6-02's sweep walks one level); markets the fetch filters out (non-priority
series with vol24 < 25 or spread > 25c, and any market with neither bid nor ask) are invisible to the bot
live too, so they are not a replay gap; the broker, fills, positions and the gate's sizing.
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import gzip
import json
import math
import os
import statistics as st
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT)

from engine.model import Market, new_account  # noqa: E402
from engine.runner import build_view  # noqa: E402
from engine.sdk import Context, History, subject_key  # noqa: E402
from strategies.p6_sports import p6_game_ladder_sweep as S02  # noqa: E402
from strategies.p6_sports import p6_game_line_coherence as S03  # noqa: E402
from strategies.p6_sports import p6_moneyline_basket as S04  # noqa: E402
from strategies.p6_sports import p6_prop_ladder_pair as S06  # noqa: E402

LIMITS = {"market_loss": 500.0, "subject_loss": 750.0, "blocked": None}
CASH = 2500.0
CONTROL_EVENT = "K:KXNBAGAME-26DEC10UTALAL"
CONTROL_FILL_TS = 1796864414.43      # data/fills/2026-12-10.jsonl, P6-04 LAL/UTA YES x8


def hm(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


def load_snaps():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        with gzip.open(f, "rt") as fh:
            d = json.load(fh)
        if not d.get("ok", True):
            continue
        out.append(d)
    out.sort(key=lambda d: d["ts"])
    return out


def restore_sizes(snap):
    """Copy of the snap with nbs/nas restored as engine/adapters/kalshi.py:107 sets them live."""
    ms = []
    for d in snap.get("markets") or []:
        d = dict(d)
        d.setdefault("nbs", d.get("yas", 0.0) if d.get("nb") is not None else 0.0)
        d.setdefault("nas", d.get("ybs", 0.0) if d.get("na") is not None else 0.0)
        ms.append(d)
    return {"ts": snap["ts"], "ok": True, "markets": ms}


def make_ctx(now, view, cfg, acct):
    return Context(now=now, tick=0, bot=acct["bot"], pod="P6", cfg=cfg, acct=acct, equity=CASH, view=view,
                   history=History([]), limits=dict(LIMITS))


def qty(*sizes, frac=0.5):
    q = math.floor(min(sizes) * frac)
    return q


def net_at(ctx, legs, payoff, frac):
    """legs [(market, px, displayed size)]. Returns (gross, net, q, sized) per contract, bot formula."""
    q = qty(*[s for _, _, s in legs], frac=frac)
    sized = q >= 1
    qq = max(1, q)
    gross = payoff - sum(px for _, px, _ in legs)
    net = gross - sum(ctx.fee(m.id, px, qq) for m, px, _ in legs) / qq
    return gross, net, qq, sized


class Tally:
    def __init__(self, bot):
        self.bot = bot
        self.rows = []
        self.best = None
        self.orders = []
        self.logs = []
        self.errors = []
        self.mismatch = []
        self.notes = defaultdict(int)
        self.near = defaultdict(int)          # sized candidates with net above -1c / -2c
        self.top = {}                         # identity -> best (net, gross, label, ts, sized)

    def cand(self, ts, gross, net, sized, label, row):
        row["cand"] += 1
        row["gross"] += gross > 1e-9
        row["net"] += net > 1e-9
        row["net_sized"] += net > 1e-9 and sized
        if sized:
            self.near["-1c"] += net > -0.01
            self.near["-2c"] += net > -0.02
        if row.get("best") is None or net > row["best"]:
            row["best"] = net
        if self.best is None or net > self.best[0]:
            self.best = (net, gross, label, ts, sized)
        ident = label.split(" q")[0]
        ident = " + ".join(x.split("@")[0] for x in ident.split(" + "))
        if ident not in self.top or net > self.top[ident][0]:
            self.top[ident] = (net, gross, label, ts, sized)


# ----------------------------------------------------------------------------- P6-02
def audit_02(bot, ctx, T, row):
    p = bot.p
    uni, inwin, unparsed = set(), set(), 0
    for m in ctx.series(*p.series):
        if m.series not in p.series:
            continue
        uni.add(m.event)
        t_out = m.exp or m.close                                   # :103-111 re-implemented
        if t_out is None or t_out - ctx.now > p.max_days * 86400.0:
            continue
        start = S02.start_of(m, float(p.exp_after_start_h.get(bot.sport(m.series), 3.0)))
        if ctx.now > start - p.pregame_buffer_min * 60.0:
            continue
        inwin.add(m.event)
        if S02.ladder_of(m) is None:
            unparsed += 1
    lad = bot.collect(ctx)                                         # bot's own
    row.update(universe=len(uni), inwin=len(inwin), groups=len(lad), unparsed=unparsed)
    for key, rungs in sorted(lad.items()):                         # :175-187 re-implemented, all comparisons
        best_loose = None
        for line, m in rungs:
            if best_loose is not None and m.yb is not None:
                py, pn = best_loose.ya, round(1.0 - m.yb, 6)
                if p.min_px <= py <= 1 - p.min_px and p.min_px <= pn <= 1 - p.min_px:
                    legs = [(best_loose, py, best_loose.ask_size("Y")), (m, pn, m.ask_size("N"))]
                    g, n, q, sized = net_at(ctx, legs, 1.0, p.fill_frac)
                    T.cand(ctx.now, g, n, sized, f"YES {best_loose.id[2:]}@{py:.2f} + NO {m.id[2:]}@{pn:.2f} q{q}", row)
                    own = bot.sweep(ctx, best_loose, m, 10 ** 6)  # bot's own sweep: non-None iff it would trade
                    if (own is not None) != (n >= p.min_net and sized and 1 - ctx.cost_per(best_loose.id, py)
                                             - ctx.cost_per(m.id, pn) >= p.min_net):
                        T.mismatch.append((hm(ctx.now), best_loose.id, m.id, own, round(n, 4)))
                else:
                    T.notes["pairs outside min_px"] += 1
            if m.ya is not None and (best_loose is None or m.ya < best_loose.ya):
                best_loose = m


# ----------------------------------------------------------------------------- P6-03
def audit_03(bot, ctx, T, row):
    p = bot.p
    names = tuple(s + k[1] for s in p.sports for k in p.kinds)
    uni, unparsed = set(), 0
    for m in ctx.series(*names):
        gk = S03.game_key(m, p.kinds)
        if gk is None and any((m.series or "") == s + k[1] for s in p.sports for k in p.kinds):
            T.notes["markets dropped: game code fails _GAME regex"] += 1       # p6_game_line_coherence.py:19,30
            T.notes.setdefault("dropped events", set()).add(m.event[2:])
        if gk is None or gk[0] not in p.sports:
            continue
        uni.add((gk[0], gk[1]))
        if S03.team_line(m, gk[2], gk[1])[0] is None:
            unparsed += 1
    games = bot.games(ctx)                                         # bot's own
    both = sum(1 for r in games.values() if {t[2] == "ml" for t in r} == {True, False})
    row.update(universe=len(uni), inwin=len(games), groups=both, unparsed=unparsed)
    for (sport, code), rungs in sorted(games.items()):
        own = {(l1[0].id, l2[0].id) for _, _, l1, l2, _, _ in bot.baskets(ctx, rungs)}   # bot's own, net >= min_net
        srcs = {}
        for team, _, src, _ in rungs:
            if src != "ml":
                srcs.setdefault(team, set()).add(src)
        if any(len(v) > 1 for v in srcs.values()):
            T.notes["games with mixed line sources"] += 1
            continue
        mine = set()
        for a in range(len(rungs)):                                # :128-143 re-implemented, no gross filter
            ta, la, _, ma = rungs[a]
            for b in range(len(rungs)):
                if a == b:
                    continue
                tb, lb, _, mb = rungs[b]
                if ta == tb and la == 0.0 and lb > 0.0:
                    if ma.ya is None or mb.yb is None:
                        continue
                    l1, l2 = (ma, ma.ya, ma.ask_size("Y")), (mb, round(1 - mb.yb, 6), mb.ask_size("N"))
                    tag = f"YES {ma.id[2:]}@{l1[1]:.2f} + NO {mb.id[2:]}@{l2[1]:.2f}"
                elif ta < tb and not (la == 0.0 and lb == 0.0):
                    if ma.yb is None or mb.yb is None:
                        continue
                    l1, l2 = (ma, round(1 - ma.yb, 6), ma.ask_size("N")), (mb, round(1 - mb.yb, 6), mb.ask_size("N"))
                    tag = f"NO {ma.id[2:]}@{l1[1]:.2f} + NO {mb.id[2:]}@{l2[1]:.2f}"
                else:
                    continue
                if not all(p.min_px <= leg[1] <= 1 - p.min_px for leg in (l1, l2)):
                    T.notes["pairs outside min_px"] += 1
                    continue
                g, n, q, sized = net_at(ctx, [l1, l2], 1.0, p.fill_frac)
                T.cand(ctx.now, g, n, sized, tag + f" q{q}", row)
                if g > 1e-9 and sized and n >= p.min_net:
                    mine.add((ma.id, mb.id))
        if mine != own:
            T.mismatch.append((hm(ctx.now), code, sorted(mine ^ own)))


# ----------------------------------------------------------------------------- P6-04
def audit_04(bot, ctx, T, row, control):
    p = bot.p
    evs = bot.events(ctx)                                          # bot's own
    inwin = {e: legs for e, legs in evs.items() if len(legs) >= 2 and all(bot.tradeable(ctx, m) for m in legs)}
    row.update(universe=len(evs), inwin=len(inwin), groups=sum(1 for legs in evs.values() if len(legs) < 2),
               unparsed=0)
    for event, legs in sorted(inwin.items()):
        own = [x for x in (bot.no_basket(ctx, legs), bot.yes_basket(ctx, legs)) if x is not None]
        mine = 0
        m0 = legs[0]
        if (m0.series or "").endswith("GAME") and not bot.is_game(m0):
            # game code fails _GAME (p6_moneyline_basket.py:18), so tradeable() skips the pre-game cutoff (:81-85)
            sport = m0.series[:-4]
            est = S04.start_of(m0, float(p.exp_after_start_h.get(sport, 3.0)))
            T.notes["frames let through without pre-game cutoff (game regex miss)"] += 1
            if est is not None and ctx.now > est - p.pregame_buffer_min * 60.0:
                T.notes["...of which past the estimated start (in-play)"] += 1
                T.notes.setdefault("in-play frames", []).append(f"{event[2:]} {hm(ctx.now)} (est start {hm(est)})")
        # NO-basket: :107-122 re-implemented, best subset by net, no min_net filter
        cand = [m for m in legs if m.yb is not None and p.min_px <= 1 - m.yb <= 1 - p.min_px]
        cand.sort(key=lambda m: (-m.yb, m.id))
        best = None
        for n in range(2, min(len(cand), p.max_legs) + 1):
            s = cand[:n]
            g, nt, q, sized = net_at(ctx, [(m, round(1 - m.yb, 6), m.ask_size("N")) for m in s], n - 1.0, p.fill_frac)
            if best is None or nt > best[1]:
                best = (g, nt, q, sized, s)
        if best is not None:
            g, nt, q, sized, s = best
            T.cand(ctx.now, g, nt, sized, f"NO x{len(s)} {event[2:]} " + "+".join(f"{m.id.split('-')[-1]}@{1 - m.yb:.2f}" for m in s) + f" q{q}", row)
            mine += nt >= p.min_net and sized
        # YES-basket: :124-135 re-implemented
        ctrl = None
        if bot.exhaustive(legs) and all(m.ya is not None and p.min_px <= m.ya <= 1 - p.min_px for m in legs):
            g, nt, q, sized = net_at(ctx, [(m, m.ya, m.ask_size("Y")) for m in legs], 1.0, p.fill_frac)
            T.cand(ctx.now, g, nt, sized, f"YES {event[2:]} " + "+".join(f"{m.id.split('-')[-1]}@{m.ya:.2f}" for m in legs) + f" q{q}", row)
            mine += nt >= p.min_net and sized
            ctrl = (g, nt, q, sized)
        elif bot.exhaustive(legs):
            T.notes["exhaustive events with a leg outside min_px or no ask"] += 1
        else:
            T.notes["non-exhaustive events (NO-basket only)"] += 1
        if mine != len(own):
            T.mismatch.append((hm(ctx.now), event, mine, len(own)))
        if event == CONTROL_EVENT:
            control.append((ctx.now, [(m.id.split("-")[-1], m.yb, m.ya, m.ybs, m.yas) for m in legs], ctrl, len(own)))
    if CONTROL_EVENT in evs and CONTROL_EVENT not in inwin:
        legs = evs[CONTROL_EVENT]
        control.append((ctx.now, [(m.id.split("-")[-1], m.yb, m.ya, m.ybs, m.yas) for m in legs], "out of window", 0))


# ----------------------------------------------------------------------------- P6-06
def audit_06(bot, ctx, T, row):
    p = bot.p
    uni, inwin, unparsed = set(), set(), 0
    for m in ctx.series(*p.series):
        if m.series not in p.series:
            continue
        uni.add(m.event)
        t_out = m.exp or m.close
        if t_out is None:
            continue
        left = t_out - ctx.now
        if left > p.max_days * 86400.0 or left < p.min_minutes_left * 60.0:
            continue
        sport = next((k for k in sorted(p.exp_after_start_h, key=len, reverse=True) if m.series.startswith(k)), None)
        start = S06.start_of(m, float(p.exp_after_start_h.get(sport, 3.0)))
        if start is None or ctx.now > start - p.pregame_buffer_min * 60.0:
            continue
        inwin.add(m.event)
        if S06.rung_line(m)[0] is None or "|" not in subject_key(m):
            unparsed += 1
    lad = bot.ladders(ctx)                                         # bot's own
    row.update(universe=len(uni), inwin=len(inwin), groups=len(lad), unparsed=unparsed)
    for key, rungs in sorted(lad.items()):
        own = bot.best_pair(ctx, rungs, 150.0)                     # bot's own (budget = pair_usd, nothing held)
        mine = 0
        for i in range(len(rungs)):                                # :129-154 re-implemented, no gross filter
            li, lo = rungs[i]
            if lo.ya is None or not (p.min_px <= lo.ya <= 1 - p.min_px):
                continue
            for j in range(i + 1, len(rungs)):
                lj, hi = rungs[j]
                if lj <= li or hi.yb is None:
                    continue
                no_px = round(1.0 - hi.yb, 6)
                if not (p.min_px <= no_px <= 1 - p.min_px):
                    T.notes["pairs outside min_px"] += 1
                    continue
                g, n, q, sized = net_at(ctx, [(lo, lo.ya, lo.ask_size("Y")), (hi, no_px, hi.ask_size("N"))], 1.0, p.fill_frac)
                T.cand(ctx.now, g, n, sized, f"YES {lo.id[2:]}@{lo.ya:.2f} + NO {hi.id[2:]}@{no_px:.2f} q{q}", row)
                mine += g > 1e-9 and sized and n >= p.min_net
        if (mine > 0) != (own is not None):
            T.mismatch.append((hm(ctx.now), key, mine, own is not None))


def _set(m, yb=None, ya=None, size=50.0):
    """Overwrite a quote in a replay copy (harness check only), keeping the adapter's NO-side mirror."""
    if yb is not None:
        m.update(yb=yb, ybs=size, na=round(1 - yb, 6), nas=size)
    if ya is not None:
        m.update(ya=ya, yas=size, nb=round(1 - ya, 6), nbs=size)


def injection_check(snap, cfg):
    """Harness self-test: plant one 6c violation per bot in a copy of `snap` and run the bot's own on_tick.
    A bot that emits orders here is wired to the replay correctly, so zero orders on real snaps is not a
    harness artefact. P6-04 gets the live fill's own prices (LAL ask 0.70, UTA ask 0.24)."""
    out = {}
    ok = lambda px: px is not None and 0.10 <= px <= 0.85                                  # noqa: E731
    for bid, cls, _, _, _ in BOTS:
        bot, view = cls(), build_view(restore_sizes(snap), {})
        ctx = make_ctx(snap["ts"], view, cfg, new_account(bid, "P6", CASH, snap["ts"]))
        what = None
        if bid == "P6-02":
            for _, rungs in sorted(bot.collect(ctx).items()):
                if ok(rungs[0][1].ya):
                    _set(rungs[1][1], yb=round(rungs[0][1].ya + 0.06, 2))
                    _set(rungs[0][1], ya=rungs[0][1].ya)
                    what = f"{rungs[1][1].id[2:]} bid := {rungs[0][1].id[2:]} ask + 6c"
                    break
        elif bid == "P6-03":
            for _, rungs in sorted(bot.games(ctx).items()):
                ml = [r for r in rungs if r[2] == "ml" and ok(r[3].ya)]
                sp = [r for r in rungs if ml and r[2] != "ml" and r[0] == ml[0][0]]
                if ml and sp:
                    _set(sp[0][3], yb=round(ml[0][3].ya + 0.06, 2))
                    _set(ml[0][3], ya=ml[0][3].ya)
                    what = f"{sp[0][3].id[2:]} bid := {ml[0][3].id[2:]} ask + 6c"
                    break
        elif bid == "P6-04":
            legs = bot.events(ctx).get(CONTROL_EVENT) or []
            for m in legs:
                _set(m, ya={"LAL": 0.70, "UTA": 0.24}[m.id.split("-")[-1]])
            what = f"{CONTROL_EVENT[2:]} asks := 0.70 / 0.24" if legs else None
        else:
            for _, rungs in sorted(bot.ladders(ctx).items()):
                if ok(rungs[0][1].ya):
                    _set(rungs[1][1], yb=round(rungs[0][1].ya + 0.06, 2))
                    _set(rungs[0][1], ya=rungs[0][1].ya)
                    what = f"{rungs[1][1].id[2:]} bid := {rungs[0][1].id[2:]} ask + 6c"
                    break
        ctx = make_ctx(snap["ts"], view, cfg, new_account(bid, "P6", CASH, snap["ts"]))
        bot.on_tick(ctx)
        out[bid] = (what, [(o["inst"][2:], o["qty"], o["limit"]) for o in ctx.orders], list(ctx._logs))
    return out


BOTS = [("P6-02", S02.GameLadderSweep, audit_02, "events (totals+spread)", "ladders>=2 rungs"),
        ("P6-03", S03.GameLineCoherence, audit_03, "games (ML+spread)", "games with ML and spread"),
        ("P6-04", S04.MoneylineBasket, audit_04, "result events", "events with <2 legs listed"),
        ("P6-06", S06.PropLadderPair, audit_06, "prop events", "player ladders>=2 rungs")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-snap", action="store_true")
    ap.add_argument("--control", action="store_true")
    a = ap.parse_args()
    with open(os.path.join(ROOT, "config", "fund.json")) as f:
        cfg = json.load(f)
    snaps = load_snaps()
    print(f"snaps: {len(snaps)} ({hm(snaps[0]['ts'])} .. {hm(snaps[-1]['ts'])}); days "
          f"{sorted({hm(s['ts'])[:5] for s in snaps})}")
    tallies, control = {}, []
    for bid, cls, fn, _, _ in BOTS:
        bot = cls()
        T = Tally(bid)
        acct = new_account(bid, "P6", CASH, snaps[0]["ts"])
        for snap in snaps:
            now = float(snap["ts"])
            view = build_view(restore_sizes(snap), {})
            row = {"ts": now, "cand": 0, "gross": 0, "net": 0, "net_sized": 0}
            try:
                fn(bot, make_ctx(now, view, cfg, acct), T, row, *((control,) if bid == "P6-04" else ()))
            except Exception as e:                              # a crash in the bot's own helpers
                T.errors.append((hm(now), "audit", repr(e)[:120]))
            ctx = make_ctx(now, view, cfg, acct)                # fresh ctx; acct["mem"] carries across snaps
            try:
                bot.on_tick(ctx)
            except Exception as e:
                T.errors.append((hm(now), "on_tick", repr(e)[:120]))
            row["orders"] = len(ctx.orders)
            T.orders += [(hm(now), o["inst"][2:], o["qty"], o["limit"]) for o in ctx.orders]
            T.logs += [(hm(now), s) for s in ctx._logs]
            acct["watch"] = ctx._watch
            T.rows.append(row)
        tallies[bid] = T

    print("\n| bot | snaps | universe med/max | in-window med/max | min in-window | groups med | unparsed in-window mkts "
          "| candidates (med/snap) | gross>0 | net>0 (sized) | sized net>-1c / >-2c | median per-snap best net c "
          "| best net c/ct (gross) | orders | errors |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for bid, _, _, _, gname in BOTS:
        T = tallies[bid]
        R = T.rows
        u = [r.get("universe", 0) for r in R]
        w = [r.get("inwin", 0) for r in R]
        g = [r.get("groups", 0) for r in R]
        c = [r["cand"] for r in R]
        b = T.best
        best = (f"{b[0]*100:+.1f} ({b[1]*100:+.1f}) {b[2]} {hm(b[3])}{'' if b[4] else ' NO-SIZE'}" if b else "none")
        print(f"| {bid} | {len(R)} | {st.median(u):.0f}/{max(u)} | {st.median(w):.0f}/{max(w)} | {min(w)} | "
              f"{st.median(g):.0f} ({gname}) | {sum(r.get('unparsed', 0) for r in R)} | {sum(c)} ({st.median(c):.0f}) | "
              f"{sum(r['gross'] for r in R)} | {sum(r['net'] for r in R)} ({sum(r['net_sized'] for r in R)}) | "
              f"{T.near['-1c']} / {T.near['-2c']} | "
              f"{st.median([r['best'] for r in R if r.get('best') is not None]) * 100:+.1f} | {best} | "
              f"{len(T.orders)} | {len(T.errors)} |")
    for bid, _, _, _, _ in BOTS:
        T = tallies[bid]
        print(f"\n{bid}: notes {dict(T.notes)}")
        print(f"  zero in-window snaps: {[hm(r['ts']) for r in T.rows if r.get('inwin', 0) == 0]}")
        if T.errors:
            print(f"  ERRORS ({len(T.errors)}): {T.errors[:5]}")
        if T.mismatch:
            print(f"  MISMATCH own-function vs re-implementation ({len(T.mismatch)}): {T.mismatch[:5]}")
        for o in T.orders[:12]:
            print(f"  order {o}")
        for l in T.logs[:6]:
            print(f"  log {l}")
        for n, g, lab, ts, sized in sorted(T.top.values(), key=lambda x: -x[0])[:5]:
            print(f"  top identity: net {n*100:+.1f}c gross {g*100:+.1f}c {lab} {hm(ts)}{'' if sized else ' NO-SIZE'}")
        top = sorted(((r["ts"], r) for r in T.rows), key=lambda x: -x[1]["gross"])[:3]
        print(f"  snaps with most gross>0: {[(hm(t), r['gross'], r['net']) for t, r in top if r['gross']]}")
        if a.per_snap:
            for r in T.rows:
                print(f"  {hm(r['ts'])} uni {r.get('universe')} win {r.get('inwin')} grp {r.get('groups')} cand {r['cand']} "
                      f"gross {r['gross']} net {r['net']} orders {r['orders']}")
    probe = min(snaps, key=lambda s: abs(s["ts"] - (CONTROL_FILL_TS - 1700)))          # the 00:32Z snap
    print(f"\nHarness self-test (planted violations in a copy of the {hm(probe['ts'])} snap, bot's own on_tick):")
    for bid, (what, orders, logs) in injection_check(probe, cfg).items():
        print(f"  {bid}: planted {what} -> {len(orders)} orders {orders[:2]} log {logs[:1]}")
    print(f"\nPositive control P6-04 {CONTROL_EVENT[2:]} (live fill {hm(CONTROL_FILL_TS)}: LAL YES 8 @0.70 + UTA YES 8 @0.24):")
    for ts, legs, ctrl, n_own in control:
        if a.control or abs(ts - CONTROL_FILL_TS) <= 2 * 3600:
            if isinstance(ctrl, tuple):
                g, n, q, sized = ctrl
                c = f"YES-basket gross {g*100:+.1f}c net {n*100:+.1f}c q{q}{'' if sized else ' NO-SIZE'}; bot fires: {n_own > 0}"
            else:
                c = str(ctrl)
            print(f"  {hm(ts)} ({(ts - CONTROL_FILL_TS)/60:+.0f} min) legs(yb,ya,ybs,yas) {legs} -> {c}")


if __name__ == "__main__":
    main()
