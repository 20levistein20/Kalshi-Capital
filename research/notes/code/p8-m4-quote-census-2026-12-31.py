#!/usr/bin/env python3
"""P8-07 (m4) QUOTE CENSUS (Quant P8, 2026-12-31). READ-ONLY on the ledger. Measurement only: no new bot, no edge claim.

Replays m4 ALONE through the real engine on the ledger's fine-mode frames exactly as research/notes/code/
p8-m5-order-differ-2026-12-31.py does (same run_fine / fine_replay from scripts/backtest.py, --mode fine equivalent, prints
off, perp-lag 0, first frame 2026-12-27 00:00Z, pinned to the latest recorded frame, the pin is printed), captures every
NEW/CHANGED wanted quote with that script's definition, and records for each, as the bot saw it on that tick:
  series, event, rung strike (parsed from the ticker), side, limit, rung yes bid/ask, spread (cents, ticks), the market
  record's `new` flag (engine/model.py: 1 if listed in the last 24 h) and `open` time, hours to close, perp open flag +
  ctx.perp_ref_age (bucket), and the LEAVE-ONE-OUT LADDER FAIR.

LOO ladder fair (as specified): rung YES mid = (yb+ya)/2. Among the OTHER rungs of the same event with a two-sided book
(yb and ya both present) and spread <= 6 ticks (round((ya-yb)/tick) <= 6), take the nearest strike below and the nearest
strike above (strike parsed from the ticker: -T86, -T87.50); fair = linear interpolation in strike of their YES mids. If either
side is missing: NOT COMPUTABLE (counted, never dropped, and never removed by R2).

Rules, FIXED IN ADVANCE (thresholds are never tuned; a rule removes a quote if it fires):
  R1  spread > 10 cents                           (round(100*(ya-yb), 4) > 10)
  R2  |rung mid - LOO fair| > spread/4            (computable only; strict >, 1e-9 tolerance)
  R3  the market is new: the market record's `new` flag == 1. The record DOES carry the flag, so the "first frame of the
      market id" fallback is not used. The flag means "listed in the last 24 h" (not 60 minutes).
  R4  perp ref age > 4 h, whatever the perp's `open` flag says (age None = not > 4 h; counted apart)
Supplementary (declared before the run, NOT one of the four): R3b = market `open` time within 60 minutes of the tick
(the PM's "first hour after a listing"); market age at the quote is also tabulated by bucket.
Perp state: m4 quotes only when its own state is 'flat' (open perp) or 'shut' (open flag 0), so state = shut if not open else
flat.

Example picking (fixed in advance, no cherry-picking): the removed-by-R2 (and kept, computable) quotes are sorted by
r = |dev| / (spread/4) (ties by time, token) and the 10th, 50th and 90th percentile members are printed. The live-fill quote
(KXBRENTD-26DEC3117-T86 NO) is printed as a named check.

Order capture = monkeypatches inside THIS script only (engine.sdk.Context.__init__/buy/cancel). Nothing under data/, engine/,
fund/, config/, scripts/, tests/ is touched; no hold-out reader is called with holdout=; no network; no Kalshi connector.
Usage: python3 -I research/notes/code/p8-m4-quote-census-2026-12-31.py
"""
import sys

sys.dont_write_bytecode = True

import collections
import datetime
import json
import pathlib
import re
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import backtest as bt                      # noqa: E402  (reused, not copied, not edited)
from engine import panel, sdk              # noqa: E402

DATA = ROOT / "data"
M4 = ROOT / "strategies/p8_flow/p8_fastclock_flat_maker_m4.py"
START = datetime.datetime(2026, 12, 27, 0, 0, tzinfo=datetime.timezone.utc).timestamp()
ORDER_DIFFER_PIN = 1798696020          # the pin of the order-differ run (2026-12-31 05:47Z): consistency check only
AGE_LIM_S = 4.0 * 3600.0
R1_CENTS, MAX_NB_TICKS = 10.0, 6
EPS = 1e-9
STRIKE_RE = re.compile(r"-T(\d+(?:\.\d+)?)$")

REC = None
SERIES_PERP = {}
LAST_TICK = [None]
KEYS_SEEN = collections.Counter()
WATCH_ID = "K:KXBRENTD-26DEC3117-T86"     # the live-fill rung: a coverage diagnostic (does the replay see it on 12-31 morning?)


class Rec:
    def __init__(self):
        self.ticks = collections.OrderedDict()


def _ser(tok):
    p = tok.split(":")
    return p[1].split("-")[0] if len(p) >= 3 else tok


def _fmt(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def day_of(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d")


def pct(a, b):
    return "  n/a" if not b else f"{100.0 * a / b:5.1f}%"


def strike_of(mid):
    m = STRIKE_RE.search(mid or "")
    return float(m.group(1)) if m else None


def ticks_of(m):
    tk = float(m.get("tick") or 0.01)
    return round((m["ya"] - m["yb"]) / tk)


def age_bucket(age):
    if age is None:
        return "None"
    if age < 300:
        return "<5m"
    if age < 3600:
        return "5m-1h"
    if age < AGE_LIM_S:
        return "1-4h"
    if age < 86400:
        return "4-24h"
    return ">=24h"


def mkt_age_bucket(h):
    if h is None:
        return "no open"
    if h < 1:
        return "<1h"
    if h < 6:
        return "1-6h"
    if h < 24:
        return "6-24h"
    return ">=24h"


def loo(ctx, m):
    """(fair, info): fair None when not computable; info has the neighbours or the reason."""
    k = strike_of(m["id"])
    if k is None:
        return None, {"why": "own strike not parsed"}
    below, above = None, None
    for o in ctx.markets:
        if o["id"] == m["id"] or o.get("event") != m.get("event"):
            continue
        if o.get("yb") is None or o.get("ya") is None:
            continue
        ko = strike_of(o["id"])
        if ko is None or ko == k or ticks_of(o) > MAX_NB_TICKS:
            continue
        if ko < k and (below is None or ko > below[0]):
            below = (ko, (o["yb"] + o["ya"]) / 2.0, ticks_of(o))
        if ko > k and (above is None or ko < above[0]):
            above = (ko, (o["yb"] + o["ya"]) / 2.0, ticks_of(o))
    if below is None or above is None:
        why = "no rung below" if (below is None and above is not None) else (
            "no rung above" if (above is None and below is not None) else "no rung either side")
        return None, {"why": why, "below": below, "above": above}
    w = (k - below[0]) / (above[0] - below[0])
    return below[1] + w * (above[1] - below[1]), {"below": below, "above": above}


def install_patches():
    o_init, o_buy, o_cancel, o_log = sdk.Context.__init__, sdk.Context.buy, sdk.Context.cancel, sdk.Context.log

    def init(self, *a, **k):
        o_init(self, *a, **k)
        if REC is None:
            return
        t = {"now": self.now, "slow": self.tick != LAST_TICK[0],
             "rest0": [(o["id"], o["inst"], round(float(o["limit"]), 4), o["qty"]) for o in self._acct["orders"] if o["side"] == "buy"],
             "buys": [], "cancels": [], "pst": {}}
        for ser, perp in SERIES_PERP.items():
            q = self.perp(perp)
            t["pst"][ser] = ("noperp" if not q else ("open" if q.get("open") else "shut"), self.perp_ref_age(perp))
        m86 = self.get(WATCH_ID)
        t["w"] = None if m86 is None else (m86.get("yb"), m86.get("ya"), m86.get("new"), m86.get("open"))
        if 1798700400.0 <= self.now <= 1798713000.0:          # 2026-12-31 07:00Z .. 10:30Z: the event's rungs as m4 saw them
            t["ev"] = sorted(((strike_of(o["id"]), o.get("yb"), o.get("ya"), o.get("nb"), o.get("tick"), o.get("new")) for o in self.markets
                              if o.get("event") == "K:KXBRENTD-26DEC3117" and strike_of(o["id"]) is not None), key=lambda r: r[0])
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
        m = self.get(tok)
        rec = {"tok": tok, "ser": ser, "side": tok.split(":")[-1], "px": round(float(limit), 4), "qty": qty, "perp": st, "age": age,
               "post_only": bool(post_only), "fair_booked": fair}
        if m is not None:
            for kk in m:
                KEYS_SEEN[kk] += 1
            mid = (m["yb"] + m["ya"]) / 2.0
            lf, info = loo(self, m)
            op = m.get("open")
            rec.update({
                "mid_id": m["id"], "event": m.get("event"), "strike": strike_of(m["id"]), "yb": m["yb"], "ya": m["ya"],
                "spread_c": round(100.0 * (m["ya"] - m["yb"]), 4), "spread_t": ticks_of(m), "mid": mid,
                "new_flag": m.get("new"), "has_new_key": "new" in m, "open_ts": op,
                "mkt_age_h": None if op is None else (self.now - op) / 3600.0,
                "hrs_close": (m["close"] - self.now) / 3600.0 if m.get("close") else None,
                "loo": lf, "loo_info": info})
        t["buys"].append(rec)

    def cancel(self, order_id):
        t = getattr(self, "_rec", None)
        if t is not None:
            t["cancels"].append(order_id)
        o_cancel(self, order_id)

    def log(self, msg):
        o_log(self, msg)
        t = getattr(self, "_rec", None)
        if t is not None and "ev" in t:
            t.setdefault("logs", []).append(str(msg)[:160])

    sdk.Context.__init__, sdk.Context.buy, sdk.Context.cancel, sdk.Context.log = init, buy, cancel, log


def pin_ledger_end():
    last, n = None, 0
    for fr in panel.frames(DATA, start=START, fine=True, steps=True):
        last, n = fr["ts"], n + 1
    return last, n


def replay(path, params, end_ts, cfg):
    global REC, SERIES_PERP
    REC = Rec()
    LAST_TICK[0] = None
    modname, cls = bt._load(path)
    SERIES_PERP = dict(cls.PARAMS["series"])
    orig, tally = bt.fine_replay, {"dropped_after_pin": 0, "frames": 0, "last": None}

    def cut(gen):
        for s in gen:
            if s["ts"] > end_ts:
                tally["dropped_after_pin"] += 1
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
                        split=0.5, perp_lag=0, prints="off")
    finally:
        bt.fine_replay = orig
    rec, REC = REC, None
    return {"rec": rec, "r": r, "tally": tally, "secs": time.time() - t0}


def new_changed(rec):
    """Rows for every NEW/CHANGED wanted quote (order-differ definition), quote-ticks and submissions."""
    prev_w, rows, wanted_ticks, subs = set(), [], 0, 0
    for now, t in rec.ticks.items():
        cancelled = set(t["cancels"])
        kept = {(inst, lim) for oid, inst, lim, q in t["rest0"] if oid not in cancelled}
        for b in t["buys"]:
            subs += 1
            if (b["tok"], b["px"]) not in prev_w:
                rows.append(dict(b, now=now, day=day_of(now), slow=t["slow"]))
        w = kept | {(b["tok"], b["px"]) for b in t["buys"]}
        wanted_ticks += len(w)
        prev_w = w
    return rows, wanted_ticks, subs


# ------------------------------------------------------------------------------------------------ rules
def flags(x):
    """R1..R4 + R3b booleans and R2 computability for a row."""
    f = {"R1": x["spread_c"] > R1_CENTS + EPS}
    comp = x["loo"] is not None
    x["comp"] = comp
    if comp:
        x["dev"] = x["mid"] - x["loo"]
        x["ratio"] = abs(x["dev"]) / ((x["spread_c"] / 100.0) / 4.0)
    f["R2"] = bool(comp and abs(x["dev"]) > (x["spread_c"] / 100.0) / 4.0 + EPS)
    f["R3"] = x["new_flag"] == 1
    f["R4"] = x["age"] is not None and x["age"] > AGE_LIM_S
    f["R3b"] = x["mkt_age_h"] is not None and x["mkt_age_h"] * 60.0 <= 60.0
    x["f"] = f
    return f


def union(x, names):
    return any(x["f"][n] for n in names)


def tab(rows, title, keyf, order=None):
    g = collections.defaultdict(list)
    for x in rows:
        g[keyf(x)].append(x)
    print(f"  {title}")
    hdr = (f"    {'group':<22}{'quotes':>7}{'lots':>7} |" + "".join(f"{n:>13}" for n in ("R1", "R2", "R3", "R4", "R1|R2|R3|R4", "remain"))
           + f"  | {'R1|R2|R4':>12}{'remain':>8}")
    print(hdr)
    for k in sorted(g, key=order or str):
        r = g[k]
        n, lots = len(r), sum(x["qty"] for x in r)
        cells = []
        for nm in ("R1", "R2", "R3", "R4"):
            c = sum(1 for x in r if x["f"][nm])
            cells.append(f"{c:>5} {pct(c, n)}")
        u = sum(1 for x in r if union(x, ("R1", "R2", "R3", "R4")))
        cells.append(f"{u:>5} {pct(u, n)}")
        cells.append(f"{n - u:>5}{'':>7}")
        u3 = sum(1 for x in r if union(x, ("R1", "R2", "R4")))
        print(f"    {str(k):<22}{n:>7}{lots:>7} |" + "".join(f"{c:>13}" for c in cells) + f"  | {u3:>5} {pct(u3, n)}{n - u3:>8}")


def show(x, label=""):
    f = x["f"]
    bl, ab = x["loo_info"].get("below"), x["loo_info"].get("above")

    def nb(t):
        return "none" if t is None else f"T{t[0]:g} mid {t[1]:.3f} ({t[2]}t)"

    print(f"    {label}{_fmt(x['now'])} {x['tok']} @ {x['px']:.2f} x{x['qty']}  rung yes {x['yb']:.2f}/{x['ya']:.2f} spread {x['spread_c']:.0f}c = "
          f"{x['spread_t']}t, mid {x['mid']:.3f}; booked fair {x['fair_booked']:.3f}")
    print(f"        below {nb(bl)}; above {nb(ab)}; LOO fair "
          f"{('%.3f' % x['loo']) if x['comp'] else 'n/c (' + str(x['loo_info'].get('why')) + ')'}"
          + (f"; dev mid-LOO {x['dev'] * 100:+.1f}c vs spread/4 {x['spread_c'] / 4.0:.2f}c (r={x['ratio']:.2f})" if x['comp'] else ""))
    print(f"        hrs to close {x['hrs_close']:.1f}; perp {x['perp']} ref age {('%.2fh' % (x['age'] / 3600.0)) if x['age'] is not None else 'None'}; "
          f"new flag {x['new_flag']}, listed {('%.1fh' % x['mkt_age_h']) if x['mkt_age_h'] is not None else '?'} before; "
          f"R1 {int(f['R1'])} R2 {int(f['R2'])} R3 {int(f['R3'])} R4 {int(f['R4'])}")


def report(run, end_ts):
    r = run["r"]
    if "skipped" in r:
        print("SKIPPED", r["skipped"])
        return
    f = r["fine"]
    rec = run["rec"]
    first = min(rec.ticks) if rec.ticks else None
    print(f"m4: frames {f['frames']} (full {f['full_frames']}, fine-only {f['fine_frames']}), bot ticks {len(rec.ticks)}, first bot tick "
          f"{_fmt(first)}, LAST FRAME READ {_fmt(run['tally']['last'])} (pin {_fmt(end_ts)}), errors {len(r['errors'])}, "
          f"engine fills {(r.get('all') or {}).get('fills')}, replay {run['secs']:.0f}s")
    if r["errors"]:
        print("  ERRORS:", r["errors"][:2])
    rows, wanted_ticks, subs = new_changed(rec)
    print(f"\nORDERS = NEW/CHANGED wanted quotes: {len(rows)} ({sum(x['qty'] for x in rows)} contracts); all submissions "
          f"{subs}; quote-ticks (token,limit wanted at a tick) {wanted_ticks}")
    byday = collections.Counter(x["day"] for x in rows)
    chk = [x for x in rows if x["now"] <= ORDER_DIFFER_PIN]
    print(f"  consistency with the order-differ run (its pin 2026-12-31 05:47Z): quotes with ts <= pin {len(chk)} "
          f"(order-differ: 822), contracts {sum(x['qty'] for x in chk)} (8220); by day "
          + ", ".join(f"{d} {sum(1 for x in chk if x['day'] == d)}" for d in sorted({x['day'] for x in chk}))
          + "  (order-differ: 12-27 298, 12-28 128, 12-29 172, 12-30 172, 12-31 52)")
    print("  by day (whole window): " + ", ".join(f"{d} {byday[d]}" for d in sorted(byday)))
    print(f"  ticks by kind: slow submissions {sum(1 for x in rows if x['slow'])}, fine-only submissions {sum(1 for x in rows if not x['slow'])}")
    miss = [x for x in rows if "yb" not in x]
    print(f"  quotes whose market was not found in ctx at buy time: {len(miss)}")
    rows = [x for x in rows if "yb" in x]
    for x in rows:
        flags(x)
    print("  market-record fields seen on the quoted markets (count of quotes carrying each): "
          + ", ".join(f"{k} {v}" for k, v in sorted(KEYS_SEEN.items())))
    print(f"  `new` key present on {sum(1 for x in rows if x['has_new_key'])} of {len(rows)} quotes; value 1 on "
          f"{sum(1 for x in rows if x['new_flag'] == 1)}; `open` present on {sum(1 for x in rows if x['open_ts'] is not None)}")
    print(f"  hours to close at the quote: min {min(x['hrs_close'] for x in rows):.1f}, median "
          f"{sorted(x['hrs_close'] for x in rows)[len(rows) // 2]:.1f}, max {max(x['hrs_close'] for x in rows):.1f}")
    n, lots = len(rows), sum(x["qty"] for x in rows)

    print("\n" + "=" * 120)
    print("HEADLINE: quotes (and contracts) removed by each pre-declared rule alone and in union; whole window")
    print(f"  {'rule':<46}{'quotes':>8}{'share':>8}{'lots':>8}{'share':>8}{'remain q':>10}{'remain lots':>12}")

    def line(name, sel):
        q = [x for x in rows if sel(x)]
        c = sum(x["qty"] for x in q)
        print(f"  {name:<46}{len(q):>8}{pct(len(q), n):>8}{c:>8}{pct(c, lots):>8}{n - len(q):>10}{lots - c:>12}")

    line("all m4 quotes (new/changed)", lambda x: True)
    line("R1 spread > 10c", lambda x: x["f"]["R1"])
    line("R2 |mid - LOO fair| > spread/4", lambda x: x["f"]["R2"])
    line("R3 market `new` flag == 1 (listed < 24 h)", lambda x: x["f"]["R3"])
    line("R4 perp ref age > 4 h", lambda x: x["f"]["R4"])
    line("UNION R1|R2|R3|R4", lambda x: union(x, ("R1", "R2", "R3", "R4")))
    print("  supplementary (not among the four, declared before the run):")
    line("R3b market opened <= 60 min before the tick", lambda x: x["f"]["R3b"])
    line("UNION R1|R2|R4 (the union without the 24h flag)", lambda x: union(x, ("R1", "R2", "R4")))
    line("UNION R1|R2|R3b|R4", lambda x: union(x, ("R1", "R2", "R3b", "R4")))
    nc = [x for x in rows if not x["comp"]]
    print(f"  R2 NOT COMPUTABLE: {len(nc)} quotes ({pct(len(nc), n).strip()}), {sum(x['qty'] for x in nc)} contracts: "
          + ", ".join(f"{k} {v}" for k, v in sorted(collections.Counter(x['loo_info'].get('why') for x in nc).items()))
          + "; they are NOT removed by R2 (kept)")
    print(f"  R4: ref age None on {sum(1 for x in rows if x['age'] is None)} quotes (not counted as > 4 h)")

    print("\nOverlap of the four rules (quotes by which rules fire; 1 = fires):  R1 R2 R3 R4")
    ov = collections.Counter("".join(str(int(x["f"][k])) for k in ("R1", "R2", "R3", "R4")) for x in rows)
    for k, v in sorted(ov.items()):
        print(f"    {' '.join(k)}   {v:>5} ({pct(v, n).strip()})")

    print("\n" + "=" * 120)
    print("BY UTC DAY (each cell: quotes removed and share of that day's quotes; union and remain; last two columns = union R1|R2|R4)")
    tab(rows, "by UTC day", lambda x: x["day"])
    print("\nBY SERIES")
    tab(rows, "by series", lambda x: x["ser"])
    print("\nBY SERIES x UTC DAY")
    tab(rows, "by series x day", lambda x: f"{x['ser']} {x['day']}")
    print("\nNOT COMPUTABLE by series: " + ", ".join(
        f"{s} {sum(1 for x in nc if x['ser'] == s)}/{sum(1 for x in rows if x['ser'] == s)}" for s in sorted({x['ser'] for x in rows})))
    print("NOT COMPUTABLE by UTC day: " + ", ".join(
        f"{d} {sum(1 for x in nc if x['day'] == d)}/{sum(1 for x in rows if x['day'] == d)}" for d in sorted({x['day'] for x in rows})))

    print("\n" + "=" * 120)
    print("REQUEST 8: quotes on rungs WIDER than 10 cents (R1) by series (quote counts are per side; contracts = 10 per quote)")
    for ser in sorted({x["ser"] for x in rows}):
        r_ = [x for x in rows if x["ser"] == ser]
        w = [x for x in r_ if x["f"]["R1"]]
        print(f"    {ser:<10} quotes {len(r_):>4}  wider than 10c {len(w):>4} ({pct(len(w), len(r_)).strip()})  contracts {sum(x['qty'] for x in w):>5} of {sum(x['qty'] for x in r_):>5}"
              f"   spread cents: median {sorted(x['spread_c'] for x in r_)[len(r_) // 2]:.0f}, max {max(x['spread_c'] for x in r_):.0f}; "
              f"distinct rungs wider than 10c {len({x['mid_id'] for x in w})}")
    print("    spread histogram of all quotes (cents): " + ", ".join(
        f"{k} {v}" for k, v in sorted(collections.Counter(int(x['spread_c']) for x in rows).items())))

    print("\n" + "=" * 120)
    print("R4 BY SERIES (perp ref age > 4 h whatever the open flag says; the silver-perp gap)")
    print(f"    {'series':<10}{'quotes':>7}{'R4 quotes':>10}{'share':>8}{'  of which perp shut':>21}{'perp open':>11}{'age None':>10}   ref-age buckets (all quotes)")
    for ser in sorted({x["ser"] for x in rows}):
        r_ = [x for x in rows if x["ser"] == ser]
        a = [x for x in r_ if x["f"]["R4"]]
        bk = collections.Counter(age_bucket(x["age"]) for x in r_)
        print(f"    {ser:<10}{len(r_):>7}{len(a):>10}{pct(len(a), len(r_)):>8}{sum(1 for x in a if x['perp'] == 'shut'):>21}"
              f"{sum(1 for x in a if x['perp'] == 'open'):>11}{sum(1 for x in r_ if x['age'] is None):>10}   "
              + ", ".join(f"{k} {v}" for k, v in sorted(bk.items())))
    print("    perp state at the quote (state m4 saw / ref-age bucket): " + ", ".join(
        f"{k} {v}" for k, v in sorted(collections.Counter(('shut' if x['perp'] == 'shut' else 'flat(open)') + '/' + age_bucket(x['age']) for x in rows).items())))
    ro = collections.Counter(f"{x['ser']} {x['day']}" for x in rows if x['f']['R4'] and x['perp'] == 'open')
    print("    R4 rows with the perp OPEN (open flag 1 but ref age > 4 h) by series x day: "
          + (", ".join(f"{k} {v}" for k, v in sorted(ro.items())) or "none"))

    print("\n" + "=" * 120)
    print("MARKET AGE AT THE QUOTE (hours since the record's `open` time) and the `new` flag; supplementary, no rule")
    for b in ("<1h", "1-6h", "6-24h", ">=24h", "no open"):
        q = [x for x in rows if mkt_age_bucket(x["mkt_age_h"]) == b]
        print(f"    listed {b:<8} quotes {len(q):>5} ({pct(len(q), n).strip()})   with new flag 1: {sum(1 for x in q if x['new_flag'] == 1)}   "
              f"R1 {sum(1 for x in q if x['f']['R1'])}  R2 {sum(1 for x in q if x['f']['R2'])}  R4 {sum(1 for x in q if x['f']['R4'])}")
    opens = {(x["mid_id"], x["open_ts"]): x["open_ts"] for x in rows if x["open_ts"]}
    print("    market `open` time of the quoted rungs (UTC hour of day: distinct rungs): " + ", ".join(
        f"{h:02d}Z {v}" for h, v in sorted(collections.Counter(
            datetime.datetime.fromtimestamp(o, datetime.timezone.utc).hour for o in opens.values()).items())))

    print("\n" + "=" * 120)
    comp = [x for x in rows if x["comp"]]
    nf = sum(1 for x in comp if x["f"]["R2"])
    print(f"R2 DETAIL: computable {len(comp)} of {n}; fires on {nf} ({pct(nf, len(comp)).strip()} of computable)")
    if comp:
        print("    |dev| cents quantiles over computable quotes (10/50/90/max): " + "/".join(
            f"{sorted(abs(x['dev']) * 100 for x in comp)[int(q * (len(comp) - 1))]:.2f}" for q in (0.1, 0.5, 0.9, 1.0))
            + "; spread/4 cents (same): " + "/".join(
            f"{sorted(x['spread_c'] / 4 for x in comp)[int(q * (len(comp) - 1))]:.2f}" for q in (0.1, 0.5, 0.9, 1.0)))
        print("    R2 fires by spread (ticks): " + ", ".join(
            f"{k}t {sum(1 for x in comp if x['spread_t'] == k and x['f']['R2'])}/{sum(1 for x in comp if x['spread_t'] == k)}"
            for k in sorted({x['spread_t'] for x in comp})))
    rem = sorted((x for x in comp if x["f"]["R2"]), key=lambda x: (x["ratio"], x["now"], x["tok"]))
    kep = sorted((x for x in comp if not x["f"]["R2"]), key=lambda x: (x["ratio"], x["now"], x["tok"]))
    print("\n  THREE R2-REMOVED quotes (10th / 50th / 90th percentile of r = |dev|/(spread/4) among removed):")
    for q in (0.1, 0.5, 0.9):
        if rem:
            show(rem[int(q * (len(rem) - 1))], f"[removed, r-pct {int(q * 100)}] ")
    print("\n  THREE R2-KEPT quotes (computable; 10th / 50th / 90th percentile of r among kept):")
    for q in (0.1, 0.5, 0.9):
        if kep:
            show(kep[int(q * (len(kep) - 1))], f"[kept, r-pct {int(q * 100)}] ")
    live = [x for x in rows if x["mid_id"] == "K:KXBRENTD-26DEC3117-T86"]
    print("\n  NAMED CHECK: every m4 NEW/CHANGED quote on KXBRENTD-26DEC3117-T86 (the 12-31 10:00:38Z live fill was NO @0.10):")
    for x in live:
        show(x, "[T86] ")
    if not live:
        print("    none")

    print("\n" + "=" * 120)
    print("R2 SIGN (descriptive; no threshold changed): fired quotes with mid ABOVE the LOO fair vs BELOW, by rung mid")
    fr_ = [x for x in comp if x["f"]["R2"]]
    for lo, hi in ((0.0, 0.2), (0.2, 0.8), (0.8, 1.01)):
        q = [x for x in fr_ if lo <= x["mid"] < hi]
        c_ = [x for x in comp if lo <= x["mid"] < hi]
        print(f"    rung mid {lo:.1f}-{min(hi, 1.0):.1f}: computable {len(c_):>4}, R2 fires {len(q):>4}  (mid above LOO {sum(1 for x in q if x['dev'] > 0):>3}, below {sum(1 for x in q if x['dev'] < 0):>3}); "
              f"mean signed dev over ALL computable in the bucket {100 * sum(x['dev'] for x in c_) / max(1, len(c_)):+.2f}c")
    print("\n" + "=" * 120)
    print(f"COVERAGE DIAGNOSTIC: what the replay sees of {WATCH_ID} between 2026-12-31 07:00Z and 10:30Z (bot ticks, slow = a full 30-min frame)")
    lo_, hi_ = datetime.datetime(2026, 12, 31, 7, 0, tzinfo=datetime.timezone.utc).timestamp(), datetime.datetime(2026, 12, 31, 10, 30, tzinfo=datetime.timezone.utc).timestamp()
    tk_ = [(now, t) for now, t in rec.ticks.items() if lo_ <= now <= hi_]
    print(f"    ticks in the window: {len(tk_)} ({sum(1 for _, t in tk_ if t['slow'])} slow); T86 present on {sum(1 for _, t in tk_ if t['w'])} of them")
    for now, t in tk_:
        if t["slow"]:
            print(f"      {_fmt(now)} slow  T86 yes bid/ask/new/open = {t['w']}  brent perp {t['pst'].get('KXBRENTD')}  submissions {len(t['buys'])}")
    print("    m4's ranking of the Brent 12-31 event's rungs on the 09:10Z and 09:41Z frames (m4: spread >= 4 ticks and mid in [0.05,0.95],"
          " sorted by |mid-0.5|, the first 2 are quoted):")
    for now, t in tk_:
        if t["slow"] and _fmt(now) in ("2026-12-31 09:10Z", "2026-12-31 09:41Z") and t.get("ev"):
            cand = []
            for k_, yb_, ya_, nb_, tk, nw in t["ev"]:
                if yb_ is None or ya_ is None or nb_ is None:
                    continue
                sp = round((ya_ - yb_) / float(tk or 0.01))
                mid_ = (yb_ + ya_) / 2.0
                if sp >= 4 and 0.05 <= mid_ <= 0.95:
                    cand.append((abs(mid_ - 0.5), k_, yb_, ya_, sp))
            cand.sort()
            print(f"      {_fmt(now)}: rungs with a two-sided book {sum(1 for r_ in t['ev'] if r_[1] is not None and r_[2] is not None)} of {len(t['ev'])}; "
                  f"eligible (>=4 ticks) ranked: " + "; ".join(f"T{c[1]:g} {c[2]:.2f}/{c[3]:.2f} ({c[4]}t)" for c in cand[:5]))
    for now, t in tk_:
        if t["slow"] and _fmt(now) in ("2026-12-31 09:10Z", "2026-12-31 09:41Z"):
            print(f"      {_fmt(now)} m4's own ctx.log line (perp state per series [first 2 letters of the state] and q = wanted quotes): {t.get('logs')}; "
                  f"submitted tokens: {sorted((b['tok'].split(':')[1], b['tok'][-1], b['px']) for b in t['buys'])}")
    n_fast = [t for _, t in tk_ if not t["slow"]]
    print(f"    fine-only ticks in the window {len(n_fast)}; of them with T86 present {sum(1 for t in n_fast if t['w'])}; with a submission {sum(1 for t in n_fast if t['buys'])}")
    return rows


def main():
    install_patches()
    cfg = json.load(open(ROOT / "config" / "fund.json"))
    t0 = time.time()
    print("P8-07 (m4) QUOTE CENSUS   (paper only; reads data/ only; measurement, no edge claim)")
    print(f"window start: {_fmt(START)}   data dir: {DATA}")
    end_ts, nfr = pin_ledger_end()
    print(f"LEDGER END PINNED at the latest frame read: ts {end_ts:.0f} = {_fmt(end_ts)} ({nfr} frames, full + fine, from the start)")
    m4name, m4cls = bt._load(M4)
    params, note = bt.seated_params(m4name, m4cls)
    print(f"params: {params or 'file defaults'}  [{note}]   file {M4.relative_to(ROOT)}   replay: run_fine, --mode fine equivalent, prints off, perp-lag 0")
    print("Rules (fixed in advance): R1 spread > 10c; R2 |mid - LOO fair| > spread/4 (neighbours: two-sided, spread <= 6 ticks); "
          "R3 market `new` flag; R4 perp ref age > 4 h.\n")
    run = replay(M4, params, end_ts, cfg)
    report(run, end_ts)
    print(f"\nlast frame read {_fmt(run['tally']['last'])}; total {time.time() - t0:.0f}s")
    print("No edge is claimed: this counts quotes, not P&L; nothing is filled (prints off).")


if __name__ == "__main__":
    main()
