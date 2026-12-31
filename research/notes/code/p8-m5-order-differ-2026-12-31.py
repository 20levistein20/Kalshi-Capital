#!/usr/bin/env python3
"""P8 m5-vs-m4 order replay (Quant P8, 2026-12-31). READ-ONLY on the ledger (data/ is only read, never written).

Question (PM's pre-declared rule, pods/P8/decisions.jsonl last line): m5 (m4 + one guard: skip a series whose perp is shut
with ctx.perp_ref_age None or > 4 h) may replace seated P8-07 (m4) only if a replay shows >= 10% of ORDERS differ.

What this does: runs BOTH files through the real engine on the ledger's fine-mode frames, exactly as
`scripts/backtest.py --mode fine` does (it imports `run_fine` / `fine_replay` from there; backtest.py is not edited),
from the first frame on 2026-12-27 00:00Z to a pinned last frame, and records every order each bot emits.

How orders are captured (monkeypatches live in THIS script only, applied to the engine classes in this process):
  * engine.sdk.Context.__init__  -> per tick: the bot's resting buy orders at tick start, and for each mandate series the
                                    perp's `open` flag and ctx.perp_ref_age() as the bot saw them;
  * engine.sdk.Context.buy / .cancel -> the order dicts the bot submits and the orders it pulls;
  * engine.broker.Broker.execute -> whether the engine accepted each submitted order (rested) or rejected it.
No Kalshi connector is called; no network; nothing under data/, engine/, fund/, config/, scripts/, tests/ is touched.

Definitions
  submission      one ctx.buy call that reaches the engine (m4/m5 only call it for a NEW token or a CHANGED price: a quote
                  already resting at the wanted price is kept without a call, which keeps its queue position)
  wanted quote    (token, limit) in the bot's wanted set after a tick = resting orders it did not cancel + its submissions
  NEW/CHANGED     a submission whose (token, limit) was NOT in the same bot's wanted set after its previous tick. This is
                  the PM's "order". The other submissions are the same wanted quote re-posted unchanged (an order that
                  expired after its ttl of 2 slow ticks, or one the engine rejected last tick): counted apart.
  m5 "does not place" an m4 order  = that (token, limit) is not in m5's wanted set after the same tick.
  m5-only order   = an m5 NEW/CHANGED order whose (token, limit) is not in m4's wanted set after the same tick.
Perp state per order is what the bot saw at that tick for the order's own series perp: open flag (ctx.perp(perp)['open'])
and ref age bucket (< 4 h, >= 4 h, None; m5's guard is age None or > 4 h).

Usage (from anywhere):
  python3 -I research/notes/code/p8-m5-order-differ-2026-12-31.py [--perp-lag 0 1] [--prints off|volume|strict]
Default: plain run and `--perp-lag 1` run, no fills (prints off).
"""
import sys

sys.dont_write_bytecode = True

import argparse
import collections
import datetime
import json
import pathlib
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import backtest as bt                      # noqa: E402  (reused, not copied, not edited)
from engine import broker as brk, panel, sdk   # noqa: E402

DATA = ROOT / "data"
M4 = ROOT / "strategies/p8_flow/p8_fastclock_flat_maker_m4.py"
M5 = ROOT / "strategies/p8_flow/p8_fastclock_flat_maker_m5.py"
START = datetime.datetime(2026, 12, 27, 0, 0, tzinfo=datetime.timezone.utc).timestamp()
HOLIDAY_DAY = "2026-12-27"
SHUT_MAX_S = 4.0 * 3600.0

# ------------------------------------------------------------------------------------------------ recorder
REC = None                    # the Rec of the replay in progress
BY_ORDER = {}                 # id(order dict) -> its record, valid within one tick
SERIES_PERP = {}              # series -> perp ticker (the bot's PARAMS["series"])
LAST_TICK = [None]            # engine tick number of the previous bot tick: it moves on SLOW ticks (full frames) only


class Rec:
    def __init__(self):
        self.ticks = collections.OrderedDict()      # now -> {"rest0", "buys", "cancels", "pst"}


def _ser(tok):
    p = tok.split(":")
    return p[1].split("-")[0] if len(p) >= 3 else tok


def _age_bucket(age):
    if age is None:
        return "None"
    return "<4h" if age < SHUT_MAX_S else ">=4h"


def install_patches():
    o_init, o_buy, o_cancel, o_exec = sdk.Context.__init__, sdk.Context.buy, sdk.Context.cancel, brk.Broker.execute

    def init(self, *a, **k):
        o_init(self, *a, **k)
        if REC is None:
            return
        BY_ORDER.clear()
        t = {"now": self.now, "slow": self.tick != LAST_TICK[0],
             "rest0": [(o["id"], o["inst"], round(float(o["limit"]), 4), o["qty"]) for o in self._acct["orders"] if o["side"] == "buy"],
             "buys": [], "cancels": [], "pst": {}}
        for ser, perp in SERIES_PERP.items():
            q = self.perp(perp)
            t["pst"][ser] = ("noperp" if not q else ("open" if q.get("open") else "shut"), self.perp_ref_age(perp))
        LAST_TICK[0] = self.tick
        REC.ticks[self.now] = t
        self._rec = t

    def buy(self, tok, qty, fair, limit=None, post_only=False, ttl=None, tag=""):
        o_buy(self, tok, qty, fair, limit=limit, post_only=post_only, ttl=ttl, tag=tag)
        t = getattr(self, "_rec", None)
        if t is None:
            return
        ser = _ser(tok)
        st, age = t["pst"].get(ser, ("?", None))
        rec = {"tok": tok, "ser": ser, "side": tok.split(":")[-1], "px": round(float(limit), 4), "qty": qty,
               "post_only": bool(post_only), "perp": st, "age": age, "ageb": _age_bucket(age),
               "executed": False, "accepted": False}
        t["buys"].append(rec)
        BY_ORDER[id(self.orders[-1])] = rec

    def cancel(self, order_id):
        t = getattr(self, "_rec", None)
        if t is not None:
            t["cancels"].append(order_id)
        o_cancel(self, order_id)

    def execute(self, acct, order):
        rec = BY_ORDER.get(id(order))
        rej0, n0 = acct.get("rej", 0), len(acct["orders"])
        out = o_exec(self, acct, order)
        if rec is not None:
            rec["executed"] = True
            rec["accepted"] = acct.get("rej", 0) == rej0 and len(acct["orders"]) > n0
            rec["why"] = None if rec["accepted"] else acct.get("last_reject")
            if rec["accepted"]:
                rec["rest_qty"] = acct["orders"][-1]["qty"]
        return out

    sdk.Context.__init__, sdk.Context.buy, sdk.Context.cancel, brk.Broker.execute = init, buy, cancel, execute


# ------------------------------------------------------------------------------------------------ replay
def _fmt(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def pin_ledger_end():
    """Latest frame the replay can read: drain the same time-ordered stream fine_replay reads, keep the last real ts."""
    last, n = None, 0
    for fr in panel.frames(DATA, start=START, fine=True, steps=True):
        last, n = fr["ts"], n + 1
    return last, n


def replay(path, params, end_ts, lag, prints, cfg):
    global REC, SERIES_PERP
    REC = Rec()
    LAST_TICK[0] = None
    modname, cls = bt._load(path)
    SERIES_PERP = dict(cls.PARAMS["series"])
    orig, tally = bt.fine_replay, {"dropped_after_pin": 0, "frames": 0, "last": None}

    def cut(gen):
        for s in gen:
            if s["ts"] > end_ts:
                tally["dropped_after_pin"] += 1          # the closing frame that reveals results, or frames newer than the pin
                break
            tally["frames"] += 1
            tally["last"] = s["ts"]
            yield s

    def wrapped(*a, **k):
        fs, info = orig(*a, **k)
        return (None if fs is None else cut(fs)), info

    bt.fine_replay = wrapped
    t0 = time.time()
    try:
        r = bt.run_fine(modname, cls.POD, cls.CADENCE, DATA, cfg, days=bt.FINE_DAYS, series=None, clock=None, params=params,
                        split=0.5, perp_lag=lag, prints=prints)
    finally:
        bt.fine_replay = orig
    rec, REC = REC, None
    return {"rec": rec, "r": r, "tally": tally, "secs": time.time() - t0, "cls": cls, "modname": modname}


def digest(rec):
    """Per tick: list of submission records with kind, and the wanted set after the tick."""
    prev_w, out = set(), collections.OrderedDict()
    for now, t in rec.ticks.items():
        cancelled = set(t["cancels"])
        kept = {(inst, lim) for oid, inst, lim, q in t["rest0"] if oid not in cancelled}
        for b in t["buys"]:
            b["kind"] = "new" if (b["tok"], b["px"]) not in prev_w else "reasked"
        w = kept | {(b["tok"], b["px"]) for b in t["buys"]}
        out[now] = {"buys": t["buys"], "W": w, "pst": t["pst"], "n_cancel": len(t["cancels"]), "slow": t["slow"]}
        prev_w = w
    return out


# ------------------------------------------------------------------------------------------------ analysis
def day_of(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d")


def pct(a, b):
    return "n/a" if not b else f"{100.0 * a / b:5.1f}%"


def compare(d4, d5):
    """Rows for every m4 NEW/CHANGED order (diff flag), every m5 NEW/CHANGED order (m5-only flag) and counters."""
    ticks = sorted(set(d4) | set(d5))
    rows4, rows5, c = [], [], collections.Counter()
    qrows = []                                       # every wanted quote at every tick (for the snapshot share)
    for now in ticks:
        a, b = d4.get(now), d5.get(now)
        if a is None or b is None:
            c["ticks_in_one_only"] += 1
            continue
        c["ticks"] += 1
        c["ticks_slow" if a["slow"] else "ticks_fine"] += 1
        if a["slow"] != b["slow"]:
            c["tick_kind_mismatch"] += 1
        c["sub_m4_on_" + ("slow" if a["slow"] else "fine")] += len(a["buys"])
        c["sub_m5_on_" + ("slow" if b["slow"] else "fine")] += len(b["buys"])
        c["wanted_ticks_m4_on_" + ("slow" if a["slow"] else "fine")] += len(a["W"])
        c["wanted_ticks_m5_on_" + ("slow" if b["slow"] else "fine")] += len(b["W"])
        c["wanted_m4_not_m5_on_" + ("slow" if a["slow"] else "fine")] += len(a["W"] - b["W"])
        for tok, px in a["W"]:
            ser = _ser(tok)
            st, age = a["pst"].get(ser, ("?", None))
            qrows.append({"day": day_of(now), "ser": ser, "perp": st, "ageb": _age_bucket(age), "diff": (tok, px) not in b["W"], "qty": 1})
        k5 = {(x["tok"], x["px"], x["qty"], x["post_only"]) for x in b["buys"]}
        k4 = {(x["tok"], x["px"], x["qty"], x["post_only"]) for x in a["buys"]}
        if a["buys"] or b["buys"]:
            c["ticks_any_submission"] += 1
        if a["W"] or b["W"]:
            c["ticks_any_wanted"] += 1
        if a["W"] != b["W"]:
            c["ticks_wanted_differ"] += 1
        c["wanted_ticks_m4"] += len(a["W"])
        c["wanted_ticks_m5"] += len(b["W"])
        c["wanted_m4_not_m5"] += len(a["W"] - b["W"])
        c["wanted_m5_not_m4"] += len(b["W"] - a["W"])
        c["cancels_m4"] += a["n_cancel"]
        c["cancels_m5"] += b["n_cancel"]
        for x in a["buys"]:
            c["sub_m4"] += 1
            c["sub_m4_accepted"] += 1 if x["accepted"] else 0
            c["sub_m4_not_in_m5"] += 0 if (x["tok"], x["px"], x["qty"], x["post_only"]) in k5 else 1
            if x["kind"] == "new":
                rows4.append(dict(x, now=now, day=day_of(now), slow=a["slow"], diff=(x["tok"], x["px"]) not in b["W"]))
        for x in b["buys"]:
            c["sub_m5"] += 1
            c["sub_m5_accepted"] += 1 if x["accepted"] else 0
            c["sub_m5_not_in_m4"] += 0 if (x["tok"], x["px"], x["qty"], x["post_only"]) in k4 else 1
            if x["kind"] == "new":
                rows5.append(dict(x, now=now, day=day_of(now), slow=b["slow"], only=(x["tok"], x["px"]) not in a["W"]))
    return rows4, rows5, c, qrows


def table(title, rows4, rows5, keyf, order=None):
    g4, g5 = collections.defaultdict(lambda: [0, 0, 0]), collections.defaultdict(int)
    for x in rows4:
        g = g4[keyf(x)]
        g[0] += 1
        g[1] += 1 if x["diff"] else 0
        g[2] += x["qty"] if x["diff"] else 0
    for x in rows5:
        g5[keyf(x)] += 1 if x["only"] else 0
    keys = sorted(set(g4) | set(g5), key=order or str)
    print(f"    {title}")
    print(f"      {'group':<34}{'m4 orders':>10}{'m5 skips':>10}{'share':>8}{'m5-only':>9}")
    for k in keys:
        n, d, _ = g4.get(k, [0, 0, 0])
        print(f"      {str(k):<34}{n:>10}{d:>10}{pct(d, n):>8}{g5.get(k, 0):>9}")


def window_line(label, rows4, rows5, sel):
    r4 = [x for x in rows4 if sel(x)]
    r5 = [x for x in rows5 if sel(x)]
    n, d = len(r4), sum(1 for x in r4 if x["diff"])
    o = sum(1 for x in r5 if x["only"])
    print(f"    {label:<34} m4 orders {n:>5}   m5 does not place {d:>5}   share {pct(d, n)}   m5-only {o:>3}  "
          f"(m5 orders {len(r5)})")


def report(tag, run4, run5, end_ts, lag, prints):
    d4, d5 = digest(run4["rec"]), digest(run5["rec"])
    rows4, rows5, c, qrows = compare(d4, d5)
    print("=" * 118)
    print(f"RUN {tag}: --perp-lag {lag}, --prints {prints}")
    for nm, run in (("m4", run4), ("m5", run5)):
        r = run["r"]
        if "skipped" in r:
            print(f"  {nm}: SKIPPED {r['skipped']}")
            return None
        f, al = r["fine"], r.get("all") or {}
        first = min(run["rec"].ticks) if run["rec"].ticks else None
        print(f"  {nm}: frames {f['frames']} (full {f['full_frames']}, fine-only {f['fine_frames']}), bot ticks {len(run['rec'].ticks)}, "
              f"first bot tick {_fmt(first) if first else None}, last frame read {_fmt(run['tally']['last'])}, "
              f"errors {len(r['errors'])}, engine fills {al.get('fills')}, replay {run['secs']:.0f}s")
        for ln in bt.perp_clock_lines(f):
            print("      " + ln)
        if r["errors"]:
            print("      ERRORS:", r["errors"][:2])
    if c["ticks_in_one_only"]:
        print(f"  WARNING: {c['ticks_in_one_only']} ticks exist for one bot only")
    n4, n5 = len(rows4), len(rows5)
    nd = sum(1 for x in rows4 if x["diff"])
    n5o = sum(1 for x in rows5 if x["only"])
    print(f"\n  TICKS replayed (both bots): {c['ticks']}")
    print(f"  ticks where either bot made a submission: {c['ticks_any_submission']}   "
          f"ticks where either held a wanted quote: {c['ticks_any_wanted']}   ticks where the wanted sets differ: {c['ticks_wanted_differ']}")
    print(f"  ORDERS = NEW/CHANGED wanted quotes:  m4 {n4}   m5 {n5}   m4 orders m5 does NOT place {nd} = {pct(nd, n4)}   "
          f"m5-only {n5o}")
    print(f"  contracts: m4 new/changed {sum(x['qty'] for x in rows4):.0f}, m4 not placed by m5 {sum(x['qty'] for x in rows4 if x['diff']):.0f}")
    print(f"  ALL SUBMISSIONS (new/changed + re-asked unchanged): m4 {c['sub_m4']} (accepted {c['sub_m4_accepted']})   "
          f"m5 {c['sub_m5']} (accepted {c['sub_m5_accepted']})   m4 submissions with no identical m5 submission that tick "
          f"{c['sub_m4_not_in_m5']} = {pct(c['sub_m4_not_in_m5'], c['sub_m4'])}   m5 submissions with no identical m4 one {c['sub_m5_not_in_m4']}")
    print(f"  cancels: m4 {c['cancels_m4']}  m5 {c['cancels_m5']}")
    print(f"  TICK KINDS (a slow tick is a 30-minute full frame; a fine-only frame holds only markets within 3 h of their close, so "
          f"these bots, which quote rungs > 12 h from the close, see NO rung on it and pull what rests): slow ticks {c['ticks_slow']}, fine-only ticks {c['ticks_fine']}"
          f"{'  (KIND MISMATCH ' + str(c['tick_kind_mismatch']) + ')' if c['tick_kind_mismatch'] else ''}")
    print(f"      submissions: m4 {c['sub_m4_on_slow']} on slow / {c['sub_m4_on_fine']} on fine-only;  m5 {c['sub_m5_on_slow']} on slow / {c['sub_m5_on_fine']} on fine-only")
    print(f"      wanted quotes held after the tick: m4 {c['wanted_ticks_m4_on_slow']} on slow / {c['wanted_ticks_m4_on_fine']} on fine-only;  "
          f"m5 {c['wanted_ticks_m5_on_slow']} on slow / {c['wanted_ticks_m5_on_fine']} on fine-only")
    print(f"  QUOTE-TICKS (token,limit wanted at a tick): m4 {c['wanted_ticks_m4']}  m5 {c['wanted_ticks_m5']}  m4 held but m5 not "
          f"{c['wanted_m4_not_m5']} = {pct(c['wanted_m4_not_m5'], c['wanted_ticks_m4'])}   m5 held but m4 not {c['wanted_m5_not_m4']}")
    print("\n  WINDOWS (share of m4's NEW/CHANGED orders that m5 does not place)")
    window_line("whole window 12-27..pin", rows4, rows5, lambda x: True)
    window_line(f"{HOLIDAY_DAY} alone (holiday weekend)", rows4, rows5, lambda x: x["day"] == HOLIDAY_DAY)
    window_line("12-28 .. pin", rows4, rows5, lambda x: x["day"] > HOLIDAY_DAY)
    print("\n  SNAPSHOT SHARE (does not depend on how often a bot re-quotes): every (token, limit) m4 wants at a tick; "
          "'m5 lacks' = m5 does not want it that tick")
    for label, sel in (("whole window", lambda x: True), (f"{HOLIDAY_DAY} alone", lambda x: x["day"] == HOLIDAY_DAY),
                       ("12-28 .. pin", lambda x: x["day"] > HOLIDAY_DAY)):
        q = [x for x in qrows if sel(x)]
        print(f"    {label:<34} m4 wanted quote-ticks {len(q):>5}   m5 lacks {sum(1 for x in q if x['diff']):>5}   "
              f"share {pct(sum(1 for x in q if x['diff']), len(q))}")
    for title, keyf in (("by series", lambda x: x["ser"]), ("by UTC day", lambda x: x["day"]), ("by perp state", lambda x: f"{x['perp']}/{x['ageb']}")):
        g = collections.defaultdict(lambda: [0, 0])
        for x in qrows:
            g[keyf(x)][0] += 1
            g[keyf(x)][1] += 1 if x["diff"] else 0
        print(f"      snapshot {title}: " + "; ".join(f"{k} {v[1]}/{v[0]} ({pct(v[1], v[0]).strip()})" for k, v in sorted(g.items())))
    print("\n  BREAKDOWNS (m4 NEW/CHANGED orders; 'm5 skips' = m5 does not place it; 'm5-only' = m5 orders m4 lacks)")
    table("by series", rows4, rows5, lambda x: x["ser"])
    table("by UTC day", rows4, rows5, lambda x: x["day"])
    bo = {"shut/<4h": 0, "shut/>=4h": 1, "shut/None": 2, "open/<4h": 3, "open/>=4h": 4, "open/None": 5}
    table("by perp state at the order (open flag / ref-age bucket)", rows4, rows5, lambda x: f"{x['perp']}/{x['ageb']}",
          order=lambda k: bo.get(k, 9))
    table("by series x perp state", rows4, rows5, lambda x: f"{x['ser']} {x['perp']}/{x['ageb']}")
    table("by UTC day x perp state", rows4, rows5, lambda x: f"{x['day']} {x['perp']}/{x['ageb']}")
    guard = [x for x in rows4 if x["diff"]]
    off = [x for x in guard if not (x["perp"] == "shut" and (x["age"] is None or x["age"] > SHUT_MAX_S))]
    nong = [x for x in rows4 if not x["diff"] and x["perp"] == "shut" and (x["age"] is None or x["age"] > SHUT_MAX_S)]
    print(f"\n  consistency: m4 orders m5 skips that are NOT (shut and age None/>4h): {len(off)}; "
          f"m4 orders placed by m5 although shut and age None/>4h: {len(nong)}")
    for x in (off + nong)[:10]:
        print("      ", _fmt(x["now"]), x["tok"], x["px"], x["perp"], x["age"])
    if n5o:
        print("  m5-ONLY ORDERS (first 15):")
        for x in [y for y in rows5 if y["only"]][:15]:
            print("      ", _fmt(x["now"]), x["tok"], x["px"], x["qty"], x["perp"], x["ageb"])
    return {"lag": lag, "prints": prints, "m4": n4, "m5": n5, "diff": nd, "m5only": n5o, "ticks": c["ticks"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--perp-lag", type=int, nargs="+", default=[0, 1])
    ap.add_argument("--prints", choices=["off", "volume", "strict"], default="off")
    a = ap.parse_args()
    install_patches()
    cfg = json.load(open(ROOT / "config" / "fund.json"))
    t0 = time.time()
    print("P8 m5-vs-m4 order replay   (paper only; reads data/ only)")
    print(f"window start: {_fmt(START)} (fine frames exist from 2026-12-27)   data dir: {DATA}")
    end_ts, nfr = pin_ledger_end()
    print(f"LEDGER END PINNED at the latest frame read: ts {end_ts:.0f} = {_fmt(end_ts)} ({nfr} frames, full + fine, from the start); "
          f"every replay below is cut at that ts")
    m4name, m4cls = bt._load(M4)
    m5name, m5cls = bt._load(M5)
    assert m4cls.PARAMS == m5cls.PARAMS, "m4 and m5 PARAMS differ"
    params, note = bt.seated_params(m4name, m4cls)
    print(f"params for BOTH bots: {params or 'file defaults (identical PARAMS in m4 and m5)'}  [{note}]")
    print(f"m4 {M4.relative_to(ROOT)}   m5 {M5.relative_to(ROOT)}   SHUT_MAX_H m5 = {m5cls.SHUT_MAX_H}")
    summ = []
    for lag in a.perp_lag:
        run4 = replay(M4, params, end_ts, lag, a.prints, cfg)
        run5 = replay(M5, params, end_ts, lag, a.prints, cfg)
        s = report(f"lag{lag}", run4, run5, end_ts, lag, a.prints)
        if s:
            summ.append(s)
    print("=" * 118)
    print("SUMMARY (share of m4's NEW/CHANGED orders that m5 does not place)")
    for s in summ:
        print(f"  --perp-lag {s['lag']} --prints {s['prints']}: ticks {s['ticks']}, m4 {s['m4']}, m5 {s['m5']}, m5 skips {s['diff']} "
              f"= {pct(s['diff'], s['m4'])}, m5-only {s['m5only']}")
    print(f"ledger end pinned at {_fmt(end_ts)}; total {time.time() - t0:.0f}s")
    print("No edge is claimed: this counts orders, not P&L. The replay fills nothing unless --prints is given.")


if __name__ == "__main__":
    main()
