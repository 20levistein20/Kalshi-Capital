"""Replay P2-02 (p2_mention_lp_inside) and P2-03 (p2_mention_noskew) on the engine's compact snapshots (read-only).

Per LESSONS 12-09 (P6-01): a maker's price must come from its fair; the touch is only a bound. This script drives
each bot's REAL on_tick (imported, roster params applied) with a real engine.sdk.Context built from every snapshot,
with flat positions, empty memory and no prints. So fades, flow/print pulls and inventory unwinds never fire: this
is the stateless quote function, an upper bound on what each bot posts. Every order is turned into a YES-price
quote (buy Y at L = YES bid L; buy N at L = YES offer 1 - L).

Independent value V, in order (labelled per quote):
  last   - last trade, when the market printed since the previous snapshot of the same day (vol rose; ~31 min) and
           the print lies inside [yb, ya]. The only input not taken from the current touch.
  micro  - microprice (yb*yas + ya*ybs)/(ybs+yas) on a non-template book with >= MIN_SZ on both sides. NOT fully
           independent of the touch (same two prices), but size-weighted, unlike the bots' plain mid.
  none   - nothing honest is available (template, thin or stale book). Counted, never given a value.
Book classes: template = spread >= 15c, or <= 1 lot on both sides with vol24 == 0 (lesson's definition);
dead = not template but vol24 < 4 (no flow, P2-02's whole universe); informative = the rest.
Fill proxy: in the next snapshot of the same day, did the market print (vol rose) and did `last` reach our level?
Also: P2-03's ledger fills vs the snapshot before and the newest snapshot (tiny sample, unsettled)."""
import collections
import glob
import gzip
import json
import statistics
import sys

sys.path.insert(0, "/home/claude/kalshi-capital")
from engine.model import Market  # noqa: E402
from engine.sdk import Context, History  # noqa: E402
from strategies.p2_maker import p2_mention_lp_inside as LP  # noqa: E402
from strategies.p2_maker import p2_mention_noskew as NS  # noqa: E402

ROOT = "/home/claude/kalshi-capital"
MIN_SZ = 10
roster = {b["id"]: b for b in json.load(open(f"{ROOT}/fund/roster.json"))["bots"]}
BOTS = {"P2-02": LP.MentionLpInsideMaker, "P2-03": NS.MentionNoSkewMaker}
EQ = {b: json.load(open(f"{ROOT}/data/accounts/{b}.json"))["alloc"] for b in BOTS}


def klass(m):
    sp = m["ya"] - m["yb"]
    if sp >= 0.15 - 1e-9 or ((m.get("ybs") or 0) <= 1 and (m.get("yas") or 0) <= 1 and not (m.get("vol24") or 0)):
        return "template"
    return "dead" if (m.get("vol24") or 0) < 4 else "informative"


def value(m, prev):
    yb, ya, last = m["yb"], m["ya"], m.get("last")
    fresh = prev is not None and (m.get("vol") or 0) > (prev.get("vol") or 0) + 1e-9
    if fresh and last is not None and yb - 1e-9 <= last <= ya + 1e-9:
        return last, "last"
    bs, as_ = m.get("ybs") or 0, m.get("yas") or 0
    if klass(m) != "template" and min(bs, as_) >= MIN_SZ:
        return (yb * as_ + ya * bs) / (bs + as_), "micro"
    return None, "none"


def micro(m):
    bs, as_ = m.get("ybs") or 0, m.get("yas") or 0
    return (m["yb"] * as_ + m["ya"] * bs) / (bs + as_) if bs + as_ > 0 else (m["yb"] + m["ya"]) / 2


def run_bot(bid, cls, snap, now):
    bot = cls((roster.get(bid) or {}).get("params"))
    ms = [Market(d) for d in snap["markets"]]
    view = {"markets": ms, "by_id": {m["id"]: m for m in ms}, "trades": {}, "ext": {}, "settled": {}}
    acct = {"mem": {}, "pos": {}, "orders": [], "cash": EQ[bid], "watch": []}
    ctx = Context(now=now, tick=1, bot=bid, pod="P2", cfg={}, acct=acct, equity=EQ[bid], view=view,
                  history=History([]), limits=None)
    bot.on_tick(ctx)
    return bot, ctx, view["by_id"]


files = sorted(glob.glob(f"{ROOT}/data/snaps/*/*.json.gz"))
snaps = [(f, json.load(gzip.open(f))) for f in files]
rows = {b: [] for b in BOTS}
elig = {b: [] for b in BOTS}
gates = {b: collections.Counter() for b in BOTS}
ment_cls = collections.Counter()
prev_by_day = {}
for i, (f, s) in enumerate(snaps):
    day = f.split("/")[-2]
    prev = prev_by_day.get(day)
    prevmap = {m["id"]: m for m in prev["markets"]} if prev else {}
    nxt = snaps[i + 1][1] if i + 1 < len(snaps) and snaps[i + 1][0].split("/")[-2] == day else None
    nxtmap = {m["id"]: m for m in nxt["markets"]} if nxt else {}
    now = s["ts"]
    for m in s["markets"]:
        if (m.get("series") or "").startswith("KXEARNINGSMENTION") and m.get("yb") is not None and m.get("ya") is not None:
            ment_cls[klass(m)] += 1
    for bid, cls in BOTS.items():
        bot, ctx, by_id = run_bot(bid, cls, s, now)
        pool = [m for m in ctx.markets if (m.series or "").startswith("KXEARNINGSMENTION")]
        ok = [m for m in pool if bot.eligible(ctx, m)]
        elig[bid].append(len(ok))
        for m in pool:  # first failing gate, for the gate table
            p = bot.p
            if m.yb is None or m.ya is None:
                gates[bid]["no two-sided book"] += 1; continue
            if bid == "P2-02" and (m.vol24 or 0) >= p.max_vol24:
                gates[bid]["vol24 >= 4"] += 1; continue
            d = (LP.call_ts if bid == "P2-02" else NS.call_day)(m.event)
            end = m.exp or m.close
            if d is None or d - now > p.lead_days * 86400:
                gates[bid]["call > lead_days away"] += 1; continue
            if now >= d + p.cutoff_utc_h * 3600 - (p.lead_s or 0):
                gates[bid]["call day (cutoff)"] += 1; continue
            if end is None or end - now > p.max_settle_days * 86400:
                gates[bid]["settle > max_settle_days"] += 1; continue
            if bot.eligible(ctx, m):
                gates[bid]["ELIGIBLE"] += 1
            else:
                gates[bid]["band/spread/size shape"] += 1
        for o in ctx.orders:
            mid_id, side = o["inst"][:-2], o["inst"][-1]
            m = by_id[mid_id]
            q = o["limit"] if side == "Y" else round(1 - o["limit"], 4)
            qside = "bid" if side == "Y" else "ask"
            V, src = value(m, prevmap.get(mid_id))
            mid = (m["yb"] + m["ya"]) / 2
            n = nxtmap.get(mid_id)
            printed = n is not None and (n.get("vol") or 0) > (m.get("vol") or 0) + 1e-9
            through = printed and n.get("last") is not None and (
                n["last"] <= q + 1e-9 if qside == "bid" else n["last"] >= q - 1e-9)
            rows[bid].append(dict(
                id=mid_id, t=now, side=qside, q=q, qty=o["qty"], fair=o["fair"], cls=klass(m), src=src,
                mid=mid, spread=round(m["ya"] - m["yb"], 4), vol24=m.get("vol24") or 0,
                d_mid=q - mid, d_micro=q - micro(m), d_last=None if m.get("last") is None else q - m["last"],
                edge_v=None if V is None else (V - q if qside == "bid" else q - V),
                d_touch=(q - m["yb"]) if qside == "bid" else (m["ya"] - q),
                printed=printed, through=through, has_next=n is not None))
    prev_by_day[day] = s


def qs(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 10:
        return f"n={len(xs)} " + str(sorted(round(100 * x, 1) for x in xs))
    k = statistics.quantiles(xs, n=10)
    return f"n={len(xs)} p10/p50/p90 = {100 * k[0]:.1f} / {100 * statistics.median(xs):.1f} / {100 * k[8]:.1f} c"


print(f"snapshots {len(files)} ({files[0].split('snaps/')[1]} .. {files[-1].split('snaps/')[1]}); "
      f"mention two-sided book-observations by class: {dict(ment_cls)}")
for bid, rs in rows.items():
    print(f"\n=== {bid} {BOTS[bid].__name__}  alloc {EQ[bid]}  roster params {(roster.get(bid) or {}).get('params')}")
    print("eligible strikes per snapshot:", elig[bid], "| first failing gate over all mention obs:", dict(gates[bid]))
    print(f"quotes {len(rs)} on {len({r['id'] for r in rs})} markets; by book class {dict(collections.Counter(r['cls'] for r in rs))}; "
          f"by value source {dict(collections.Counter(r['src'] for r in rs))}; sides {dict(collections.Counter(r['side'] for r in rs))}")
    if not rs:
        continue
    print("  quoted spread", qs([r["spread"] for r in rs]), "| vol24 p50", statistics.median(r["vol24"] for r in rs))
    for side in ("bid", "ask"):
        ss = [r for r in rs if r["side"] == side]
        if not ss:
            continue
        print(f"  [{side}] n={len(ss)}")
        print("    q - mid      ", qs([r["d_mid"] for r in ss]))
        print("    q - micro    ", qs([r["d_micro"] for r in ss]))
        print("    |q - last|   ", qs([abs(r["d_last"]) for r in ss if r["d_last"] is not None]))
        print("    inside touch ", qs([r["d_touch"] for r in ss]), "(how far inside the displayed touch)")
        for c in ("informative", "dead", "template"):
            cc = [r["edge_v"] for r in ss if r["cls"] == c and r["edge_v"] is not None]
            if cc:
                print(f"    edge vs V ({c:11s}, +=we are cheap side)", qs(cc), f"| |edge|>=10c: {sum(abs(x) >= 0.10 for x in cc)}")
        for src in ("last", "micro"):
            cc = [r["edge_v"] for r in ss if r["src"] == src]
            if cc:
                print(f"    edge vs V from {src:5s} only", qs(cc))
        print(f"    at mid (|q-mid|<=0.5c): {sum(abs(r['d_mid']) <= 0.005 + 1e-9 for r in ss)}/{len(ss)}; "
              f"behind the displayed touch: {sum(r['d_touch'] < -1e-9 for r in ss)}/{len(ss)}; "
              f"exactly 1 tick inside: {sum(abs(r['d_touch'] - 0.01) < 1e-9 for r in ss)}/{len(ss)}")
    nx =[r for r in rs if r["has_next"]]
    print(f"  fill proxy (next snap same day): {len(nx)} quotes, market printed in {sum(r['printed'] for r in nx)}, "
          f"last at/through our level in {sum(r['through'] for r in nx)}")
    print("  fair - book mid (c) on every quote:", dict(collections.Counter(round(100 * (r["fair"] - r["mid"]), 2) for r in rs)),
          "-> fair is the touch's own mid minus a constant (circular)")

# P2-03 ledger fills against the book before the fill and the newest snapshot (unsettled; markout is a mark, not P&L)
fills = []
for fn in sorted(glob.glob(f"{ROOT}/data/fills/*.jsonl")):
    for line in open(fn):
        r = json.loads(line)
        if r.get("pod") == "P2" and r.get("bot") in BOTS:
            fills.append(r)
print(f"\n=== ledger fills: {dict(collections.Counter(r['bot'] for r in fills))}")
last_snap = {m["id"]: m for m in snaps[-1][1]["markets"]}
out = []
for r in fills:
    mid_id, side = r["inst"][:-2], r["inst"][-1]
    before = [s for f, s in snaps if s["ts"] <= r["ts"]]
    m0 = next((m for m in before[-1]["markets"] if m["id"] == mid_id), None) if before else None
    m1 = last_snap.get(mid_id)
    yes_px = r["px"] if side == "Y" else 1 - r["px"]
    long_yes = (side == "Y") == (r["side"] == "buy")   # +1 contract of YES exposure
    sgn = 1 if long_yes else -1
    k0 = klass(m0) if m0 and m0.get("yb") is not None and m0.get("ya") is not None else "?"
    mid0 = (m0["yb"] + m0["ya"]) / 2 if k0 != "?" else None
    mid1 = (m1["yb"] + m1["ya"]) / 2 if m1 and m1.get("yb") is not None and m1.get("ya") is not None else None
    out.append((r["bot"], mid_id.split("-", 1)[1], r["side"], side, r["qty"], round(yes_px, 3), k0,
                None if mid0 is None else round(100 * (yes_px - mid0), 1),
                None if mid1 is None else round(100 * sgn * (mid1 - yes_px), 1)))
print("bot  market  side tok qty yes_px class_before  (yes_px - mid_before)c  markout_to_newest_mid_c(signed)")
for o in out:
    print("  ", *o)
mk = [(o[4], o[8]) for o in out if o[8] is not None]
if mk:
    print(f"size-weighted markout to newest mid: {sum(q * x for q, x in mk) / sum(q for q, _ in mk):.2f}c over "
          f"{sum(q for q, _ in mk)} contracts, {len(mk)} fills (unsettled, one morning, same few calls)")
    print("fill price vs mid before:", qs([o[7] / 100 for o in out if o[7] is not None and o[3] == 'N']), "(NO-token fills, YES-equivalent)")
