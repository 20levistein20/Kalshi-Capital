#!/usr/bin/env python3
"""P6 W51 evolve screen: would widening P6-09's series universe (one EVOLVE-BLOCK change) find any fee-net basket?

Runs P6-09's OWN code (p6_moneyline_basket_m1: events/tradeable/no_basket/yes_basket, plus the re-implemented
best-subset loop from p6_gate_count_audit.audit_04 that keeps sub-threshold candidates) over every recorded
snap, with PARAMS.series widened to every *GAME series in the ledger that P6-09 does not list. Read-only on
data/. Tie-free (YES-basket on 2 legs) is granted only to basketball series (overtime, no draw) here; 3-way
events with a TIE leg are exhaustive by the bot's own rule. Usage: python3 -W ignore pods/P6/research/p6_basket_universe_screen.py
"""
import collections, glob, gzip, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.dirname(__file__))
import p6_gate_count_audit as A  # noqa: E402
from engine.model import new_account  # noqa: E402
from engine.runner import build_view  # noqa: E402
from strategies.p6_sports.p6_moneyline_basket_m1 import MoneylineBasket  # noqa: E402

EXCLUDE = {"KXGAMEAWARDS", "KXMLBSEASONGAMES"}
BASKETBALL = {"KXABAGAME", "KXABLGAME", "KXACBGAME", "KXARGNACBGAME", "KXBBWSERIEAGAME", "KXBLEAGUEONEGAME",
              "KXBNXTGAME", "KXBSLGAME", "KXCBAGAME", "KXDBBFGAME", "KXEASLGAME", "KXEBASKETBALLGAME", "KXENBLGAME",
              "KXEUROCUPGAME", "KXEUROLEAGUEGAME", "KXFIBACHAMPGAME", "KXFIBAECUPGAME", "KXGLGGAME", "KXJBLEAGUEGAME",
              "KXKBLGAME", "KXLBPRCGAME", "KXLIDOMGAME", "KXLNBGAME", "KXLUBGAME", "KXLVBPGAME", "KXNBBGAME", "KXNBLGAME",
              "KXNCAAWBGAME", "KXPBAGAME", "KXSLBGAME", "KXVTBGAME", "KXWCBAGAME", "KXWKBLGAME", "KXWNBLGAME"}


def main():
    cfg = json.load(open(os.path.join(ROOT, "config", "fund.json")))
    snaps = A.load_snaps()
    have = set(MoneylineBasket.PARAMS["series"])
    new = set()
    for s in snaps:
        for m in s.get("markets") or []:
            ser = m.get("series") or ""
            if ser.endswith("GAME") and ser not in have and ser not in EXCLUDE:
                new.add(ser)
    P = dict(MoneylineBasket.PARAMS)
    P["series"] = sorted(new)
    P["no_tie_series"] = sorted(new & BASKETBALL)

    class Wide(MoneylineBasket):
        PARAMS = P
    bot = Wide()
    acct = new_account("P6-09w", "P6", A.CASH, snaps[0]["ts"])
    per = collections.defaultdict(lambda: collections.Counter())
    best = collections.defaultdict(lambda: (-9, None))
    T = A.Tally("P6-09w")
    orders = []
    for snap in snaps:
        now = float(snap["ts"])
        view = build_view(A.restore_sizes(snap), {})
        ctx = A.make_ctx(now, view, cfg, acct)
        row = {"ts": now, "cand": 0, "gross": 0, "net": 0, "net_sized": 0}
        n0 = len(T.top)
        A.audit_04(bot, ctx, T, row, [])
        for e, legs in bot.events(ctx).items():
            ser = legs[0].series
            per[ser]["events"] += 1
            if len(legs) >= 2 and all(bot.tradeable(ctx, m) for m in legs):
                per[ser]["inwin"] += 1
        ctx2 = A.make_ctx(now, view, cfg, acct)
        bot.on_tick(ctx2)
        orders += [(A.hm(now), o["inst"], o["qty"], o["limit"]) for o in ctx2.orders]
        acct["watch"] = ctx2._watch
    for ident, (n, g, lab, ts, sized) in T.top.items():
        ser = next(w for w in lab.split(" ") if w.startswith("KX")).split("-")[0]
        per[ser]["ident"] += 1
        per[ser]["gross>0"] += g > 1e-9
        per[ser]["net>0"] += n > 1e-9 and sized
        if n > best[ser][0]:
            best[ser] = (n, lab + " " + A.hm(ts) + ("" if sized else " NO-SIZE"))
    print(f"snaps {len(snaps)} {A.hm(snaps[0]['ts'])}..{A.hm(snaps[-1]['ts'])}; new series {len(new)}; "
          f"candidates {sum(r['cand'] for r in T.rows) if T.rows else 'n/a'}")
    print(f"tally: top identities {len(T.top)}, near(sized net>-1c/-2c) {T.near['-1c']}/{T.near['-2c']}, best {T.best}")
    print("| series | event-snaps | in-window event-snaps | identities | gross>0 | net>0 sized | best net c (label) |")
    for ser in sorted(per, key=lambda s: -per[s]["inwin"]):
        c = per[ser]
        b = best[ser]
        print(f"| {ser} | {c['events']} | {c['inwin']} | {c['ident']} | {c['gross>0']} | {c['net>0']} | "
              f"{b[0]*100:+.1f} {b[1] or ''} |")
    print(f"orders the widened bot would have placed: {len(orders)}")
    by_ev = collections.Counter(o[1].rsplit("-", 1)[0] for o in orders)
    for ev, n in by_ev.most_common():
        os_ = [o for o in orders if o[1].startswith(ev)]
        print(f"   {ev}: {n} legs, {os_[0][0]} .. {os_[-1][0]}, e.g. {os_[:2]}")


if __name__ == "__main__":
    main()
