#!/usr/bin/env python3
"""P4 AAA daily pair maker: what the recorded two-minute books say, split into PAIRS and NAKED REMAINDER.

Reproduce (from the repo root, with data/ synced):
    python3 research/notes/p4-aaa-pair-maker-2026-12-30.py > research/notes/p4-aaa-pair-maker-2026-12-30.out.txt

What it does. For every run in the matrix below it calls `scripts/backtest.py`'s own `run_fine` (the function behind
`--mode fine --prints volume|strict`, same arguments the CLI passes), keeps the bot's fills (by wrapping
`fine_events`, which receives them), prints the CLI line that makes the same run, the backtest's own `prints:` and
`verdict` lines WHOLE (from `fine_lines`), and then its own accounting (LESSONS Batch 12 rule: pairs and naked apart,
close days and subject groups, never fills, are the unit).

Definitions (fixed before the first replay was read):
  * a fill = one maker buy row; contracts = its qty. A "set" = one YES lot and one NO lot of the SAME rung (market id),
    matched first-in first-out by fill time within the rung. Locked per set = 1.00 - YES price - NO price - fees; it is
    set at the second fill and does not depend on the outcome (it can be NEGATIVE: the two legs may be bought at
    prices that sum to more than 1.00 when the book moved between the fills).
  * the NAKED REMAINDER = the lots of a rung left unmatched on its heavier side; P&L = payout - price - fee, the payout
    taken from the engine's own settlement row.
  * only SETTLED events are scored (an event still open at the end of the replay is listed, not scored). Close day =
    the UTC date of the event's close. Subject group = the engine's subject key (one ladder = one bet); the gas and the
    diesel ladder of one close day are two subject groups but one wholesale move, so close days are the count of
    independent days and subject groups an upper bound on it.
  * pairs + naked must equal the backtest's per-event nets (printed as a reconciliation check).
  * the pull rule is replayed offline with the bot's own `pulled_sides` method on the replayed ticks' perp quotes, to
    say which fills of the rule-off file the rule would have prevented.
Options: --only SUBSTR keeps the runs whose label contains it; --quick runs the four base runs only."""
import argparse
import collections
import datetime as dt
import importlib.util
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
_spec = importlib.util.spec_from_file_location("bt", str(ROOT / "scripts" / "backtest.py"))
bt = importlib.util.module_from_spec(_spec)
sys.modules["bt"] = bt
_spec.loader.exec_module(bt)

FILE = "strategies/p4_fuel/p4_aaa_pair_maker.py"
DATA = str(ROOT / "data")
CFG = json.load(open(ROOT / "config" / "fund.json"))
SERIES = ("KXAAAGASD", "KXDIESELD")
PV_START = dt.datetime(2026, 12, 29, 19, 0, tzinfo=dt.timezone.utc).timestamp()   # frames carry `pv` rows from here

# label, params json, clock, perp-lag; every one is run for both series and both --prints modes unless `modes` says otherwise
MATRIX = [
    ("base", None, None, 0, ("volume", "strict")),
    ("base --perp-lag 1", None, None, 1, ("volume", "strict")),
    ("base --clock slow", None, "slow", 0, ("volume",)),
    ("V1 pull rule off", '{"pull_on": 0}', None, 0, ("volume", "strict")),
    ("V2 pull 12 bps", '{"pull_bps": 12}', None, 0, ("volume", "strict")),
    ("V3 band 0.30-0.70", '{"mid_lo": 0.30, "mid_hi": 0.70}', None, 0, ("volume", "strict")),
]

modname, cls = bt._load(FILE)
_cap = []
_orig_fine_events = bt.fine_events


def _fine_events(fills, open_pos, meta):
    _cap.append((fills, open_pos, meta))
    return _orig_fine_events(fills, open_pos, meta)


bt.fine_events = _fine_events

# count the post-only orders the broker ACCEPTED (and the ones it rejected), per market id and side
from engine import broker as _broker  # noqa: E402
_posts = []
_rejects = collections.Counter()
_orig_rest = _broker.Broker._rest


def _rest(self, acct, tok, m, bside, side, qty, limit, order):
    n0, r0 = len(acct["orders"]), acct.get("rej", 0)
    out = _orig_rest(self, acct, tok, m, bside, side, qty, limit, order)
    if len(acct["orders"]) > n0:
        _posts.append((self.now, tok, round(limit, 4), acct["orders"][-1]["qty"], acct["orders"][-1].get("q_ahead", 0.0)))
    elif acct.get("rej", 0) > r0:
        _rejects[(acct.get("last_reject") or "")[:60]] += 1
    return out


_broker.Broker._rest = _rest


def utc(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


def cli(series, prints, clock, lag, params):
    s = f"python3 scripts/backtest.py {FILE} --mode fine --series {series} --prints {prints}"
    if clock:
        s += f" --clock {clock}"
    if lag:
        s += f" --perp-lag {lag}"
    if params:
        s += f" --params '{params}'"
    return s


def replay(series, prints, clock, lag, params):
    del _cap[:]
    del _posts[:]
    _rejects.clear()
    rr = bt.run_fine(modname, cls.POD, cls.CADENCE, DATA, CFG, days=bt.FINE_DAYS, series=[series], clock=clock,
                     params=json.loads(params) if params else None, split=0.5, idle_rule_off=True, cull_off=True,
                     perp_lag=lag, prints=prints)
    rr["reads_ext"] = bool(__import__("re").search(r"ctx\.ext|\.ext\(", (ROOT / FILE).read_text()))
    rr["reads_perps"] = bt.reads_perps(FILE)
    fills, open_pos, meta = _cap[0]
    rr["_posts"] = list(_posts)
    rr["_rejects"] = dict(_rejects)
    return rr, fills, open_pos, meta


def match_rung(lots_y, lots_n):
    """FIFO match YES lots with NO lots of one rung. Returns (sets, locked_dollars, naked, rows): naked is a list of
    (side, qty, price, fee) of the unmatched remainder, rows one (gap seconds between the two fills, qty, locked per set
    before fees) per matched block. Lots are (ts, qty, px, fee). The fees are 0 on these series."""
    y = [list(x) for x in sorted(lots_y)]
    n = [list(x) for x in sorted(lots_n)]
    sets, locked = 0.0, 0.0
    rows = []
    i = j = 0
    while i < len(y) and j < len(n):
        q = min(y[i][1], n[j][1])
        if q > 0:
            rows.append((abs(y[i][0] - n[j][0]), q, 1.0 - y[i][2] - n[j][2]))
            fy = y[i][3] * q / y[i][1] if y[i][1] else 0.0
            fn = n[j][3] * q / n[j][1] if n[j][1] else 0.0
            locked += q * (1.0 - y[i][2] - n[j][2]) - fy - fn
            sets += q
            y[i][3] -= fy
            n[j][3] -= fn
            y[i][1] -= q
            n[j][1] -= q
        if y[i][1] <= 1e-9:
            i += 1
        if n[j][1] <= 1e-9:
            j += 1
    naked = [("Y", l[1], l[2], l[3]) for l in y[i:] if l[1] > 1e-9] + [("N", l[1], l[2], l[3]) for l in n[j:] if l[1] > 1e-9]
    return sets, locked, naked, rows


def account(fills, open_pos, meta):
    """Pairs / naked accounting of one replay's fills. Returns a dict (see the printer)."""
    buys = [f for f in fills if f.get("side") == "buy" and f.get("maker") and not f.get("perp")]
    settles = {f["inst"]: f for f in fills if f.get("side") == "settle"}
    open_toks = set(open_pos or {})
    rungs = collections.defaultdict(lambda: {"Y": [], "N": []})
    for f in buys:
        mid, side = f["inst"].rsplit(":", 1)
        rungs[mid][side].append((f["ts"], f["qty"], f["px"], f.get("fee") or 0.0))
    ev_of = {mid: (meta.get(mid) or (mid, None, None)) for mid in rungs}
    ev_tokens = collections.defaultdict(set)
    for mid in rungs:
        for side in ("Y", "N"):
            if rungs[mid][side]:
                ev_tokens[ev_of[mid][0]].add(mid + ":" + side)
    events = {}
    for ev, toks in ev_tokens.items():
        settled = bool(toks) and all(t in settles for t in toks) and not (toks & open_toks)
        mid0 = next(m for m in rungs if ev_of[m][0] == ev)
        close = ev_of[mid0][2]
        events[ev] = {"series": ev_of[mid0][1], "close": close, "day": dt.datetime.fromtimestamp(close, dt.timezone.utc).strftime("%m-%d"),
                      "settled": settled, "rungs": 0, "sets": 0.0, "locked": 0.0, "naked": [], "naked_pnl": 0.0, "fills": 0,
                      "contracts": 0.0, "yes_c": 0.0, "no_c": 0.0, "cost": 0.0, "net_calc": 0.0,
                      "pair_rows": [], "rung_kind": collections.Counter()}
    for mid, d in rungs.items():
        ev = ev_of[mid][0]
        e = events[ev]
        e["rungs"] += 1
        sets, locked, naked, prow = match_rung(d["Y"], d["N"])
        e["pair_rows"].extend(prow)
        e["rung_kind"]["both" if d["Y"] and d["N"] else "YES only" if d["Y"] else "NO only"] += 1
        for side in ("Y", "N"):
            for ts, q, px, fee in d[side]:
                e["fills"] += 1
                e["contracts"] += q
                e["yes_c" if side == "Y" else "no_c"] += q
                e["cost"] += q * px + fee
        e["sets"] += sets
        e["locked"] += locked
        if e["settled"]:
            for side, q, px, fee in naked:
                pay = settles[mid + ":" + side]["px"]
                e["naked_pnl"] += q * (pay - px) - fee
                e["naked"].append((mid.rsplit("-", 1)[-1], side, q, px, pay))
            for side in ("Y", "N"):
                tok = mid + ":" + side
                if d[side]:
                    e["net_calc"] += settles[tok]["qty"] * settles[tok]["px"]
        else:
            for side, q, px, fee in naked:
                e["naked"].append((mid.rsplit("-", 1)[-1], side, q, px, None))
    for e in events.values():
        e["net_calc"] = e["net_calc"] - e["cost"] if e["settled"] else None
    return {"events": events, "buys": buys, "settles": settles}


def worst_case(legs):
    """The bot's own worst-case over every AAA value (legs = floor, side, qty, cost)."""
    if not legs:
        return 0.0
    ks = sorted({k for k, _s, _q, _c in legs})
    pts = [ks[0] - 1.0] + [0.5 * (x + y) for x, y in zip(ks, ks[1:])] + [ks[-1] + 1.0]
    cost = sum(c for _k, _s, _q, c in legs)
    return max(max(0.0, cost - sum(q for k, s, q, _c in legs if (v > k) == (s == "Y"))) for v in pts)


def max_held_worst(buys, meta):
    """Per event, the largest worst case of what was HELD (filled) at any fill; resting orders are not in the fills."""
    out = {}
    held = collections.defaultdict(list)
    for f in sorted(buys, key=lambda x: x["ts"]):
        mid, side = f["inst"].rsplit(":", 1)
        ev = (meta.get(mid) or (mid,))[0]
        held[ev].append((float(mid.rsplit("-", 1)[-1].lstrip("T")), side, f["qty"], f["qty"] * f["px"] + (f.get("fee") or 0.0)))
        out[ev] = max(out.get(ev, 0.0), worst_case(held[ev]))
    return out


def print_account(a, rr, label):
    posts = rr.get("_posts") or []
    rungs_posted = {p[1].rsplit(":", 1)[0] for p in posts}
    rej = rr.get("_rejects") or {}
    print(f"  (0) post-only orders accepted by the broker: {len(posts)} on {len(rungs_posted)} rungs "
          f"({sum(1 for p in posts if p[1].endswith(':Y'))} YES, {sum(1 for p in posts if p[1].endswith(':N'))} NO; "
          f"{sum(p[3] for p in posts):g} contracts posted in all, re-posts included); rejected: {sum(rej.values())}"
          + (f" ({'; '.join(f'{k} x{v}' for k, v in sorted(rej.items()))})" if rej else ""))
    if posts:
        qa = sorted(p[4] for p in posts)
        print(f"      queue ahead of each posted order (the displayed size at its price when it was posted; the replay's model of position): "
              f"median {qa[len(qa) // 2]:g} contracts, min {qa[0]:g}, max {qa[-1]:g}; orders posted into an empty queue {sum(1 for q in qa if q <= 0)} of {len(qa)}; "
              f"the fund's share of one print is execution.maker_print_fraction = {CFG['execution']['maker_print_fraction']}")
    ev = a["events"]
    buys = a["buys"]
    contracts = sum(f["qty"] for f in buys)
    yes_c = sum(f["qty"] for f in buys if f["inst"].endswith(":Y"))
    far = sum(1 for f in buys if f["inst"].rsplit(":", 1)[0] in a["_meta"] and a["_meta"][f["inst"].rsplit(":", 1)[0]][2] - f["ts"] > 3 * 3600)
    print(f"  (1) fills {len(buys)}, contracts {contracts:g} (YES {yes_c:g}, NO {contracts - yes_c:g}); fills more than 3 h from the close "
          f"{far}, inside the last 3 h {len(buys) - far}; events with fills {len(ev)} "
          f"({sum(1 for e in ev.values() if e['settled'])} settled, {sum(1 for e in ev.values() if not e['settled'])} open)")
    reg = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0])      # regime -> fills, contracts, settled lots, settled lot P&L
    for f_ in buys:
        mid_, side_ = f_["inst"].rsplit(":", 1)
        close_ = a["_meta"][mid_][2]
        ordinary = f_["ts"] >= PV_START or close_ - f_["ts"] <= 3 * 3600
        k_ = "two-minute book (inside the last 3 h, or on/after 12-29 19Z)" if ordinary else "30-minute frames, trade-through only (before 12-29 19Z, over 3 h out)"
        reg[k_][0] += 1
        reg[k_][1] += f_["qty"]
        st_ = a["settles"].get(f_["inst"])
        ev_ = a["events"].get(a["_meta"][mid_][0])
        if st_ is not None and ev_ and ev_["settled"]:
            reg[k_][2] += f_["qty"]
            reg[k_][3] += f_["qty"] * (st_["px"] - f_["px"]) - (f_.get("fee") or 0.0)
    for k_, v_ in sorted(reg.items()):
        print(f"      regime {k_}: {v_[0]} fills, {v_[1]:g} contracts; of the settled lots {v_[2]:g} contracts, lot P&L ${v_[3]:+.2f}"
              + (f" = {100.0 * v_[3] / v_[2]:+.2f}c a contract" if v_[2] else ""))
    mh = max_held_worst(buys, a["_meta"])
    kinds = collections.Counter()
    for e in ev.values():
        kinds.update(e["rung_kind"])
    print(f"      rungs with a fill: {sum(kinds.values())} of the {len(rungs_posted)} rungs quoted: both sides {kinds['both']}, YES only {kinds['YES only']}, NO only {kinds['NO only']}; "
          f"largest worst case of what was HELD in one event ${max(mh.values()) if mh else 0:.2f} (cap in the file: $60 held + resting)")
    settled = {k: e for k, e in ev.items() if e["settled"]}
    days = sorted({e["day"] for e in settled.values()})
    subj = sorted({subject_of(k, a["_meta"]) for k in settled})
    print(f"      settled close days with fills: {len(days)} {days}; subject groups with fills: {len(subj)}")
    sets = sum(e["sets"] for e in settled.values())
    locked = sum(e["locked"] for e in settled.values())
    neg = 0
    print(f"  (2) COMPLETED PAIRS (settled events): sets {sets:g}, locked ${locked:+.2f}"
          + (f" = {100.0 * locked / sets:+.2f}c a set" if sets else " (no completed set)"))
    prow = [r for e in settled.values() for r in e["pair_rows"]]
    if prow:
        edges = [(0, 600, "<= 10 min apart"), (600, 3600, "10-60 min"), (3600, 6 * 3600, "1-6 h"), (6 * 3600, 1e12, "> 6 h")]
        parts = []
        for lo, hi, name in edges:
            rr_ = [(q, l) for g, q, l in prow if lo <= g < hi or (lo == 0 and g == 0)]
            if rr_:
                qs = sum(q for q, _ in rr_)
                parts.append(f"{name}: {qs:g} sets at {100.0 * sum(q * l for q, l in rr_) / qs:+.2f}c")
        pos = sum(q for g, q, l in prow if l > 1e-9)
        zero = sum(q for g, q, l in prow if abs(l) <= 1e-9)
        negs = sum(q for g, q, l in prow if l < -1e-9)
        print(f"      sets by the time between their two fills: " + "; ".join(parts) + f"   |  sets locking > 0: {pos:g}, = 0: {zero:g}, < 0: {negs:g}")
    nk_c = nk_pnl = 0.0
    for e in settled.values():
        nk_c += sum(x[2] for x in e["naked"])
        nk_pnl += e["naked_pnl"]
    print(f"  (3) NAKED REMAINDER (settled events): contracts {nk_c:g}, P&L ${nk_pnl:+.2f}"
          + (f" = {100.0 * nk_pnl / nk_c:+.2f}c a contract" if nk_c else ""))
    net_total = sum(e["net_calc"] for e in settled.values())
    bt_rows = (rr.get("by_event") or {}).get("rows") or []
    bt_net = sum(r["net"] for r in bt_rows if r["event"] in settled)
    print(f"      total settled ${net_total:+.2f} = pairs ${locked:+.2f} + naked ${nk_pnl:+.2f} "
          f"(= ${locked + nk_pnl:+.2f}; backtest by-event nets of the same events ${bt_net:+.2f}"
          f"{'' if abs(bt_net - net_total) < 0.015 and abs(net_total - locked - nk_pnl) < 0.015 else '  <-- DOES NOT RECONCILE'})")
    print("      by event (close day, series): fills / contracts / sets / locked $ / naked contracts / naked $ / total $ / AAA print")
    for k, e in sorted(ev.items(), key=lambda kv: (kv[1]["close"], kv[0])):
        pr = a["_prints"].get(k)
        if e["settled"]:
            nc = sum(x[2] for x in e["naked"])
            ny = sum(x[2] for x in e["naked"] if x[1] == "Y")
            print(f"        {k[2:]:<22} {e['day']}  fills {e['fills']:>2}  contracts {e['contracts']:>4g}  sets {e['sets']:>4g}  locked {e['locked']:+6.2f}  "
                  f"naked {nc:>4g} (YES {ny:g}, NO {nc - ny:g})  naked ${e['naked_pnl']:+7.2f}  total ${e['net_calc']:+7.2f}  print {pr}")
            if e["naked"]:
                print("            naked lots (rung, side, qty @ price -> payout): " + "; ".join(
                    f"{r.lstrip('T')} {'YES' if sd == 'Y' else 'NO'} {q:g}@{px:.2f}->{pay:.0f}" for r, sd, q, px, pay in e["naked"]))
        else:
            print(f"        {k[2:]:<22} {e['day']}  fills {e['fills']:>2}  contracts {e['contracts']:>4g}  sets {e['sets']:>4g}  OPEN (not scored; resolves after the replay's last frame)")
    by_day = collections.defaultdict(lambda: [0.0, 0.0, 0.0])
    for e in settled.values():
        by_day[e["day"]][0] += e["locked"]
        by_day[e["day"]][1] += e["naked_pnl"]
        by_day[e["day"]][2] += e["net_calc"]
    if by_day:
        print("      by close day (pairs $ / naked $ / total $): " + "; ".join(f"{d}: {v[0]:+.2f} / {v[1]:+.2f} / {v[2]:+.2f}" for d, v in sorted(by_day.items())))
        nd = sorted(by_day.items())
        wins = sum(1 for _d, v in nd if v[1] > 0)
        print(f"      naked sign by close day: {wins} positive, {sum(1 for _d, v in nd if v[1] < 0)} negative, {sum(1 for _d, v in nd if v[1] == 0)} zero of {len(nd)} close days")
    nk_dir = collections.defaultdict(float)
    for e in settled.values():
        nk_dir[e["day"]] += sum(x[2] * (1 if x[1] == "Y" else -1) for x in e["naked"])
    return {"nk_dir": dict(nk_dir), "sets": sets, "locked": locked, "nk_c": nk_c, "nk_pnl": nk_pnl, "net": net_total, "days": by_day, "fills": len(buys),
            "contracts": contracts, "n_settled": len(settled)}


def subject_of(event, meta):
    from fund.subjects import subject_key
    for mid, (ev, ser, close) in meta.items():
        if ev == event:
            return subject_key({"id": mid, "event": ev, "series": ser, "close": close, "und": "AAAGAS" if ser == "KXAAAGASD" else "AAADIESEL",
                                "strike": {"type": "greater", "floor": 1.0}})
    return event


def prints_of_events():
    sv = json.load(open(ROOT / "data" / "meta" / "settle_values.json"))
    return {k: v.get("v") for k, v in sv.items()}


def run_one(label, series, prints, clock, lag, params, results):
    cmd = cli(series, prints, clock, lag, params)
    print("=" * 118)
    print(f"[{label}] {series} --prints {prints}")
    print("  command: " + cmd)
    rr, fills, open_pos, meta = replay(series, prints, clock, lag, params)
    if "skipped" in rr:
        print("  skipped:", rr["skipped"])
        return None
    lines = bt.fine_lines(rr)
    for ln in lines:
        if ln.startswith("prints:") or ln.startswith("verdict") or ln.startswith("perp clock"):
            print("  " + ln)
    a = account(fills, open_pos, meta)
    a["_meta"] = meta
    a["_prints"] = prints_of_events()
    out = print_account(a, rr, label)
    results[(label, series, prints)] = {"acc": a, "out": out, "fills": fills, "meta": meta, "rr": rr}
    return a


def pull_replica(series, lag=0):
    """Replay the bot's own pull rule on the replayed ticks' perp quotes. Returns [(ts, {side set per series})]."""
    spec = importlib.util.spec_from_file_location("pm_bot", str(ROOT / FILE))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    bot = mod.AaaPairMaker()

    class C:
        def __init__(s):
            s.memory, s.now, s.q = {}, 0.0, {}

        def perp(s, t):
            return s.q.get(t)

        def perp_mid(s, t):
            q = s.q.get(t)
            if not q:
                return None
            b, a = q.get("bid"), q.get("ask")
            m = (b + a) / 2.0 if (b and a) else (q.get("mark") or q.get("last"))
            return m

        def log(s, x):
            s.logged = getattr(s, "logged", 0) + (1 if str(x).startswith("perp move") else 0)

    gen, _info = bt.fine_replay(DATA, bt.FINE_DAYS, [series], cfg=CFG, perp_lag=lag, prints="off")
    ctx, rows = C(), []
    for snap in gen:
        if snap is None:
            continue
        ctx.now = snap["ts"]
        ctx.q = {(k[2:] if k.startswith("P:") else k): v for k, v in (snap.get("perps") or {}).items()}   # the engine keys perps "P:<ticker>"
        rows.append((snap["ts"], bot.pulled_sides(ctx)))
    pull_replica.measurable = getattr(ctx, "logged", 0)
    return rows


def pull_effect(fills_off, meta, series, lag=0):
    """Which fills of the rule-off file would the pull rule have prevented? A fill is prevented when its side was
    pulled at any bot tick from the tick that posted the order up to (but excluding) the fill's own tick."""
    rows = pull_replica(series, lag)
    ticks = [t for t, _ in rows]
    n_pull = collections.Counter()
    for t, p in rows:
        for ser, sides in p.items():
            if ser != series:
                continue                      # this replay's own ladder: the other series' sides do not touch its orders
            for s in sides:
                n_pull[(ser, s)] += 1
    out = []
    for f in fills_off:
        if f.get("side") != "buy" or not f.get("maker"):
            continue
        mid, side = f["inst"].rsplit(":", 1)
        ser = (meta.get(mid) or (None, None, None))[1]
        lo, hi = f.get("posted_ts") or f["ts"], f["ts"]
        hit = any(lo - 1.0 <= t < hi and side in p.get(ser, ()) for t, p in rows)
        out.append((f, hit))
    return out, n_pull, len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    from engine import fine as fine_mod, panel
    cov = fine_mod.coverage(DATA)
    print("P4 AAA daily pair maker: pairs vs naked remainder on the recorded two-minute books")
    print(f"file {FILE} (sha256 {__import__('hashlib').sha256((ROOT / FILE).read_bytes()).hexdigest()[:16]})")
    print(f"near-close coverage: {cov.get('days')} days, first {cov.get('first')} last {cov.get('last')}; "
          f"frames carry `pv` rows (book before each trade, for markets outside their last 3 h) only from {utc(PV_START)}")
    results = {}
    for label, params, clock, lag, modes in MATRIX:
        if a.quick and label != "base":
            continue
        if a.only and a.only not in label:
            continue
        for series in SERIES:
            for prints in modes:
                run_one(label, series, prints, clock, lag, params, results)
    # ---- pooled summary across the two series, one line per run -------------------------------------------------------
    print("=" * 118)
    print("POOLED (gas + diesel daily), settled events only: one line per run. Close days are the independent unit.")
    print("(fills include those of the event still open at the end of the replay; every other column is settled events only)")
    print(f"{'run':<22}{'prints':<8}{'fills':>6}{'contr':>7}{'sets':>6}{'locked$':>9}{'c/set':>7}{'naked c':>8}{'naked$':>9}{'total$':>9}  close days (naked $ by day)")
    seen = sorted({(k[0], k[2]) for k in results}, key=lambda x: ([m[0] for m in MATRIX].index(x[0]), x[1]))
    pooled = {}
    for label, prints in seen:
        parts = [results[(label, s, prints)]["out"] for s in SERIES if (label, s, prints) in results]
        if not parts:
            continue
        fills = sum(p["fills"] for p in parts)
        contr = sum(p["contracts"] for p in parts)
        sets = sum(p["sets"] for p in parts)
        locked = sum(p["locked"] for p in parts)
        nkc = sum(p["nk_c"] for p in parts)
        nkp = sum(p["nk_pnl"] for p in parts)
        days = collections.defaultdict(float)
        for p in parts:
            for d, v in p["days"].items():
                days[d] += v[1]
        pooled[(label, prints)] = {"fills": fills, "sets": sets, "locked": locked, "nkp": nkp, "nkc": nkc, "days": dict(days)}
        print(f"{label:<22}{prints:<8}{fills:>6}{contr:>7g}{sets:>6g}{locked:>9.2f}{(100 * locked / sets if sets else float('nan')):>7.2f}{nkc:>8g}{nkp:>9.2f}{locked + nkp:>9.2f}  "
              + ", ".join(f"{d} {v:+.2f}" for d, v in sorted(days.items())))
    # ---- the naked remainder against the move of the print ------------------------------------------------------------
    sv = prints_of_events()
    print("=" * 118)
    print("NAKED REMAINDER AGAINST THE MOVE (base, --prints volume, perp-lag 0): AAA print of each close day, its change on the day before,")
    print("and the naked book's direction (YES contracts minus NO contracts) and P&L. Independent close days are the count of rows with a settled naked book.")
    for series, pref in (("KXAAAGASD", "gas"), ("KXDIESELD", "diesel")):
        r = results.get(("base", series, "volume"))
        if not r:
            continue
        by = {int(k[-2:]): v for k, v in sv.items() if k.startswith("K:" + series + "-26DEC")}
        rows = []
        for d in range(25, 31):
            if d not in by:
                continue
            ch = (by[d] - by[d - 1]) * 100 if d - 1 in by else None
            day = f"12-{d:02d}"
            nk = r["out"]["days"].get(day)
            rows.append((day, by[d], ch, r["out"]["nk_dir"].get(day), nk[1] if nk else None))
        print(f"  {pref}: " + "; ".join(
            f"{day}: print {v} ({'n/a' if ch is None else f'{ch:+.2f}c'}), naked {'-' if nd is None else f'{nd:+g}'} lots, naked ${'-' if nk is None else f'{nk:+.2f}'}"
            for day, v, ch, nd, nk in rows))
    # ---- what the pull rule changed ------------------------------------------------------------------------------------
    if ("V1 pull rule off", "volume") in pooled or ("V1 pull rule off", "strict") in pooled:
        print("=" * 118)
        print("(4) WHAT THE PULL RULE CHANGED (same file, rule on = `base`, rule off = V1). Two views:")
        print("    (a) run against run; (b) the rule replayed offline on the rule-off fills: which of them it would have prevented.")
        for prints in ("volume", "strict"):
            for lab_on in ("base", "base --perp-lag 1"):
                on, off = pooled.get((lab_on, prints)), pooled.get(("V1 pull rule off", prints))
                if on and off:
                    print(f"    (a) {lab_on:<18} --prints {prints:<7} rule on : fills {on['fills']:>3} sets {on['sets']:g} locked ${on['locked']:+.2f} naked {on['nkc']:g} c ${on['nkp']:+.2f}   |   "
                          f"rule off: fills {off['fills']:>3} sets {off['sets']:g} locked ${off['locked']:+.2f} naked {off['nkc']:g} c ${off['nkp']:+.2f}   |   rule changed total by ${(on['locked'] + on['nkp']) - (off['locked'] + off['nkp']):+.2f}")
        for lag in (0, 1):
            for series in SERIES:
                key = ("V1 pull rule off", series, "volume")
                if key not in results:
                    continue
                eff, n_pull, n_ticks = pull_effect(results[key]["fills"], results[key]["meta"], series, lag)
                tot = len(eff)
                hit = [f for f, h in eff if h]
                st_ = results[key]["acc"]["settles"]
                lot = [(f, f["qty"] * (st_[f["inst"]]["px"] - f["px"])) for f in hit if f["inst"] in st_]
                print(f"    (b) {series} perp-lag {lag}: the rule fires (a side withheld) on {sum(n_pull.values())} series-side-ticks of {n_ticks} replayed ticks "
                      f"({', '.join(f'{k[0]} {k[1]}: {v}' for k, v in sorted(n_pull.items())) or 'never'}; a perp move was measurable on {pull_replica.measurable} ticks); of the rule-off run's {tot} buys, "
                      f"{len(hit)} ({sum(f['qty'] for f in hit):g} contracts) fall in a pulled window; the settled ones earned ${sum(p_ for _f, p_ in lot):+.2f} "
                      f"on {sum(f['qty'] for f, _p in lot):g} contracts (what the rule would have skipped, before what the skipped quote's re-posts would have done)")
    print("=" * 118)
    print("WINDOW: recorded days only. The replay covers the near-close coverage printed at the top; settled events scored above are those whose")
    print("results exist in data/meta/settled.json at the time of the run. Frames before " + utc(PV_START) + " hold no `pv` book for a market outside its last")
    print("3 h, so far-from-close fills of the 12-27 and 12-28 closes are seen every 30 minutes and only on a trade-through (an undercount).")


if __name__ == "__main__":
    main()
