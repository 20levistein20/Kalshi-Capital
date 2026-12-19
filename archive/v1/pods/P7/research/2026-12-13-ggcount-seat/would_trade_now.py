"""What p7_ggcount_coherence would trade now, computed by the strategy's own code (no reimplementation).

Two frames:
  A. ENGINE  the engine's own last slow-tick frame (data/snaps/2026-12-13/1803.json.gz) + data/meta/rules.json:
             exactly what ctx.markets held at 18:03Z.
  B. LIVE    a reconstruction from the Kalshi connector, 2026-12-13 18:15:45-18:20Z: every leg of the 13 film
             KXGGWINNER categories (get_event_odds top of book) and the three target KXGGCOUNT books
             (get_market_orderbook, full depth) + ODY-1..8 top of book (get_event_odds).
Both run GGCountCoherence.on_tick through the real engine.sdk.Context. Sizing assumptions: P7 capital
$100,000 (data/fund/state.json), room to Amber 2.5% ~ $2,500, bot cash $5,000 (only cash_frac binds below $240).
Run from the repo root: python3 pods/P7/research/2026-12-13-ggcount-seat/would_trade_now.py
"""
import gzip
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path.insert(0, ROOT)

import fund.risk as R  # noqa: E402
from engine.model import Market  # noqa: E402
from engine.sdk import Context, History  # noqa: E402
import strategies.p7_events.p7_ggcount_coherence as S  # noqa: E402

CFG = json.load(open(os.path.join(ROOT, "config/fund.json")))
RULES = json.load(open(os.path.join(ROOT, "data/meta/rules.json")))
CAP, ROOM = 100000.0, 2500.0
LIMITS = {"market_loss": R.MAX_MARKET_LOSS_FRAC * CAP,
          "subject_loss": min(R.MAX_SUBJECT_LOSS_FRAC * CAP, R.SUBJECT_ROOM_FRAC * ROOM),
          "fund_subject_loss": 1e9, "room": ROOM, "size_mult": 1.0, "state": "green", "blocked": False}

# ---- B. live pulls (yes_bid, yes_ask); None = no YES bid. get_event_odds 18:15:45-18:17:36Z.
LEGS = {
    "DRA27": {"CLU": (None, .02), "TIE": (None, .01), "POS": (.06, .07), "ODY": (.40, .43), "FJO": (None, .01),
              "BOL": (.50, .53), "ALL": (.02, .03)},
    "BOX27": {"YOU": (.49, .57), "TOY": (.01, .06), "TIE": (.01, .05), "THE": (.15, .23), "SPI": (.01, .08),
              "OBS": (.10, .19), "MIC": (.01, .06), "GOD": (.01, .05), "BAC": (.01, .05)},
    "SCORE27": {"TIE": (.01, .05), "THE": (.45, .55), "PRO": (.03, .11), "LAB": (.03, .11), "DUN": (.05, .13),
                "BEH": (.19, .28), "ART": (.01, .08)},
    "DACTO27": {"TIE": (None, .02), "SSTA": (None, .03), "RPAT": (None, .03), "PPAS": (None, .04),
                "MDAM": (.19, .21), "JOH": (None, .09), "ASCO": (.72, .79)},
    "SACTR27": {"TOKA": (.17, .22), "TIE": (None, .05), "SMOR": (.04, .11), "SHUL": (.01, .02), "PCRU": (.45, .53),
                "KOFL": (None, .01), "AHAT": (.22, .23)},
    "SACTO27": {"AGAR": (.22, .28), "TIE": (None, .03), "SROC": (.02, .08), "PGIA": (.32, .38), "JLEG": (.07, .12),
                "GUI": (.22, .23), "ENOR": (None, .05)},
    "DIR27": {"JEIS": (.01, .03), "TIE": (None, .01), "OWIL": (.01, .04), "MMCD": (.01, .02), "JAMB": (.22, .24),
              "CNOL": (.67, .68), "AINA": (.01, .03)},
    "SONG27": {"YOU": (.05, .10), "WHE": (.01, .05), "TIE": (.01, .05), "THI": (.08, .14), "THE": (.01, .05),
               "LAN": (.58, .60), "IKN": (.21, .31)},
    "COM27": {"WIL": (.36, .42), "TIE": (None, .01), "PRO": (.08, .09), "OBS": (.01, .04), "IPLA": (None, .06),
              "INV": (.44, .45), "DEB": (.07, .08)},
    "SCR27": {"WIL": (.17, .18), "TIE": (None, .01), "POS": (.02, .05), "INV": (.39, .40), "DEB": (.01, .02),
              "BOL": (.20, .27), "ALL": (.01, .02)},
    "CACTO27": {"YBOR": (.01, .02), "TIE": (None, .01), "TCRU": (.03, .05), "SROG": (.01, .02), "RGOS": (None, .01),
                "JMAL": (.83, .84), "AIPP": (.09, .14)},
    "NEL27": {"TIE": (None, .03), "POS": (.16, .20), "MIN": (.01, .06), "LAB": (.63, .69), "FJO": (.01, .07),
              "FAT": (.01, .06), "ALL": (.01, .08)},
    "DACTR27": {"EBLU": (.01, .06), "VEIF": (.07, .12), "TIE": (None, .01), "SHUL": (.09, .18), "RREI": (.01, .02),
                "LSEY": (None, .02), "JDOY": (.69, .78)},
}
# KXGGCOUNT books, get_market_orderbook ~18:20Z: resting bids per side, Kalshi order (worst first).
BOOKS = {
    "ODY-3": {"yes": [(.01, 50000.01), (.02, 562), (.08, 825), (.09, 156), (.58, 200), (.59, 5)],
              "no": [(.04, 1549), (.05, 2461), (.12, 848), (.14, 252), (.15, 100), (.16, 52), (.32, 200), (.34, 200),
                     (.35, 100), (.36, 1)]},
    "WHN-2": {"yes": [(.01, 50000.01), (.02, 562), (.03, 100), (.06, 100), (.21, 305), (.22, 52), (.52, 200), (.53, 5)],
              "no": [(.09, 100), (.10, 1408), (.11, 270), (.12, 215), (.14, 64), (.16, 132), (.18, 111), (.19, 49),
                     (.38, 200), (.39, 1)]},
    "AAS-1": {"yes": [(.01, 50000.01), (.02, 60), (.05, 14), (.06, 652), (.10, 145), (.35, 5), (.37, 300), (.38, 5)],
              "no": [(.10, 779), (.11, 100), (.20, 950), (.21, 1175), (.26, 370), (.30, 80), (.32, 78), (.33, 49),
                     (.54, 200), (.55, 1)]},
}
# ODY ladder top of book, get_event_odds 18:16:21Z (yes_bid, ybs, yes_ask, yas)
ODY_TOP = {1: (.92, 200, .97, 1), 2: (.80, 5, .87, 1), 3: (.59, 5, .64, 1), 4: (.30, 5, .38, 1), 5: (.10, 5, .19, 200),
           6: (.02, 5, .08, 200), 7: (.01, .01, .05, 200), 8: (.01, .01, .05, 200)}
LIVE_NOW = 1797186000.0   # 2026-12-13T18:20:00Z


def count_market(film, n, yb, ybs, ya, yas, lv=None):
    m = {"id": f"K:KXGGCOUNT-10JAN27{film}-{n}", "event": f"K:KXGGCOUNT-10JAN27{film}", "series": "KXGGCOUNT",
         "cat": "culture", "close": 1800198000.0, "exp": 1799593200.0, "open": 1796767200.0,
         "yb": yb, "ya": ya, "ybs": ybs, "yas": yas, "nb": round(1 - ya, 2) if ya else None,
         "na": round(1 - yb, 2) if yb else None, "nbs": yas, "nas": ybs,
         "strike": {"type": "greater_or_equal", "floor": float(n), "cap": None}, "mx": 0, "fee": ["k", 1.0, 0],
         "tick": 0.01, "status": "active"}
    if lv:
        m["lv"] = lv
    return Market(m)


def live_frame():
    ms = []
    for ev, legs in LEGS.items():
        for code, (yb, ya) in legs.items():
            ms.append(Market({"id": f"K:KXGGWINNER-{ev}-{code}", "event": f"K:KXGGWINNER-{ev}",
                              "series": "KXGGWINNER", "cat": "culture", "close": 1831129200.0, "exp": 1799643540.0,
                              "yb": yb, "ya": ya, "nb": round(1 - ya, 2), "na": round(1 - yb, 2) if yb else None,
                              "mx": 1, "fee": ["k", 1.0, 0], "tick": 0.01, "status": "active"}))
    for key, bk in BOOKS.items():
        film, n = key.split("-")
        yes = sorted(bk["yes"], key=lambda x: -x[0])
        no = sorted(bk["no"], key=lambda x: -x[0])
        lv = {"yes": [list(x) for x in yes], "no": [list(x) for x in no]}
        if film == "ODY":
            continue
        ms.append(count_market(film, int(n), yes[0][0], yes[0][1], round(1 - no[0][0], 2), no[0][1], lv))
    for n, (yb, ybs, ya, yas) in ODY_TOP.items():
        lv = None
        if n == 3:
            bk = BOOKS["ODY-3"]
            lv = {"yes": [list(x) for x in sorted(bk["yes"], key=lambda x: -x[0])],
                  "no": [list(x) for x in sorted(bk["no"], key=lambda x: -x[0])]}
        ms.append(count_market("ODY", n, yb, ybs, ya, yas, lv))
    return ms, LIVE_NOW


def engine_frame():
    d = json.load(gzip.open(os.path.join(ROOT, "data/snaps/2026-12-13/1803.json.gz")))
    return [Market(m) for m in d["markets"]], d["ts"]


def run(label, markets, now, params=None):
    view = {"markets": markets, "by_id": {m.id: m for m in markets}, "rules": RULES}
    acct = {"mem": {}, "cash": 5000.0, "orders": [], "pos": {}, "watch": []}
    ctx = Context(now=now, tick=0, bot="P7-xx", pod="P7", cfg=CFG, acct=acct, equity=5000.0, view=view,
                  history=History([]), limits=LIMITS)
    strat = S.GGCountCoherence(params)
    print(f"\n=== {label} (params override {params or {}}) ===")
    idx = S.nominee_index()
    films, cats = strat.films(ctx), strat.categories(ctx)
    for fname in ("the odyssey", "wild horse nine", "all of a sudden", "the invite"):
        f = films.get(fname)
        if not f:
            print(f"  {fname}: no KXGGCOUNT strike in frame")
            continue
        probs, why = strat.film_probs(f, cats, idx)
        print(f"  {fname}: strikes in frame {sorted(f['ladder'])}, n_ladder {f['n_ladder']}, "
              f"probs {[round(x, 3) for x in probs] if probs else None} {why or ''}")
        if not probs:
            continue
        for n in sorted(f["ladder"]):
            m = f["ladder"][n]
            ind, com = S.tail_independent(probs, n), S.tail_comonotone(probs, n)
            for side in ("N", "Y"):
                ask = m.ask(side)
                if ask is None:
                    continue
                fc = max(ind, com) if side == "N" else min(ind, com)
                fee1 = ctx.fee(m.id, ask, 1)
                e_i = ((1 - ind) if side == "N" else ind) - ask - fee1
                e_c = ((1 - com) if side == "N" else com) - ask - fee1
                print(f"    n{n} {side}: ask {ask:.2f} ind {ind:.3f} com {com:.3f} fair_cons {fc:.3f} "
                      f"fee1 {fee1:.2f} edge ind {e_i * 100:+.1f}c com {e_c * 100:+.1f}c")
    strat.on_tick(ctx)
    for o in ctx.orders:
        m = ctx.get(o["inst"])
        cost = o["qty"] * o["limit"] + ctx.fee(m.id, o["limit"], o["qty"])
        print(f"  ORDER {o['inst'][2:]} qty {o['qty']} limit {o['limit']:.2f} fair {o['fair']:.4f} "
              f"cost ${cost:.2f} tag {o['tag']}")
    for line in ctx._logs:
        print("  log:", line)
    return ctx.orders


if __name__ == "__main__":
    ms, now = engine_frame()
    run("A. ENGINE frame 18:03Z", ms, now)
    ms, now = live_frame()
    run("B. LIVE reconstruction 18:15-18:20Z, new file (min_qty 10, min_usd 5)", ms, now)
    run("B'. LIVE reconstruction, guard off (as the 651968e9 version)", ms, now, {"min_qty": 0, "min_usd": 0.0})
