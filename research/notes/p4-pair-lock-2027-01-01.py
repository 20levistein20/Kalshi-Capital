#!/usr/bin/env python3
"""P4 AAA daily pair maker m1 (lock-only second leg + stale exit) against its parent, on the recorded two-minute books.

Reproduce (repo root, data/ synced, no network):
    python3 research/notes/p4-pair-lock-2027-01-01.py > research/notes/p4-pair-lock-2027-01-01.out.txt
    (about 30 minutes: every run is one `scripts/backtest.py --mode fine` replay, two at a time; the output is deterministic,
     runs are printed in matrix order whatever order they finish in.)  --only SUBSTR keeps the runs whose label contains it.

The question (MAKER-825): does posting the SECOND leg only at a price that locks a strictly positive spread, and opening
a first leg only where such a lock exists, with a stale exit, change the sign of the plain pair maker's result?

What it does. Every run calls `scripts/backtest.py`'s own `run_fine` (the function behind `--mode fine --prints volume|strict`,
same arguments the CLI passes) and keeps the bot's fills by wrapping `fine_events`. It prints the CLI line that makes the same
run, the backtest's `prints:` / `perp clock` / `verdict` lines WHOLE, and its own accounting, in three books:
  * SETS   (completed pairs): one YES lot and one NO lot of the SAME rung, matched first-in first-out; locked per set =
            1.00 - YES price - NO price - fees, fixed at the second fill. The gap between the two fills is printed.
  * EXITED the unmatched lots sold by the bot's taker exit ("stale exit" tag): P&L = sale price - lot price - fees.
  * HELD   the unmatched lots left to the AAA print (the parent's "naked remainder"): P&L = payout - price - fee.
  A sale removes lots from the unmatched part of its side (oldest first), the same rule the bot books with.
Definitions fixed before any replay was read (MAKER-825): the unit is the UTC close day; only SETTLED events are scored
(an event is settled when every token still held at the end has its settlement row and none is still open; an event whose
every lot was exited counts once its close is at or before the last recorded frame); sets + exited + held must equal the
backtest's own per-event nets (printed as a reconciliation check, DOES NOT RECONCILE if not).
The parent is replayed on the SAME window with the same accounting (labels 'PARENT ...'), so the comparison is like for like;
the parent note's numbers (3 settled close days, window to 12-30 02:44Z) are quoted in the note, not re-derived here."""
import argparse
import collections
import datetime as dt
import hashlib
import importlib.util
import io
import contextlib
import json
import multiprocessing
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
_spec = importlib.util.spec_from_file_location("bt", str(ROOT / "scripts" / "backtest.py"))
bt = importlib.util.module_from_spec(_spec)
sys.modules["bt"] = bt
_spec.loader.exec_module(bt)

MUT = "strategies/p4_fuel/p4_aaa_pair_maker_m1.py"
PAR = "strategies/p4_fuel/p4_aaa_pair_maker.py"
DATA = str(ROOT / "data")
CFG = json.load(open(ROOT / "config" / "fund.json"))
SERIES = ("KXAAAGASD", "KXDIESELD")
PV_START = dt.datetime(2026, 12, 29, 19, 0, tzinfo=dt.timezone.utc).timestamp()   # frames carry `pv` rows from here
LOCK_MIN = 0.02

# label, file, params json, perp-lag, prints modes. Base = the file's defaults (not a variant); V1-V3 are the three pre-declared variants.
MATRIX = [
    ("m1 base lag0", MUT, None, 0, ("volume", "strict")),
    ("m1 base lag1", MUT, None, 1, ("volume", "strict")),
    ("m1 V1 lock_min 0.01", MUT, '{"lock_min": 0.01}', 0, ("volume", "strict")),
    ("m1 V2 stale_min 10", MUT, '{"stale_min": 10}', 0, ("volume", "strict")),
    ("m1 V3 stale_min 40", MUT, '{"stale_min": 40}', 0, ("volume", "strict")),
    ("PARENT lag0", PAR, None, 0, ("volume", "strict")),
    ("PARENT lag1", PAR, None, 1, ("volume", "strict")),
]

_MODS = {f: bt._load(f) for f in (MUT, PAR)}
_cap = []
_orig_fine_events = bt.fine_events


def _fine_events(fills, open_pos, meta):
    _cap.append((fills, open_pos, meta))
    return _orig_fine_events(fills, open_pos, meta)


bt.fine_events = _fine_events

from engine import broker as _broker  # noqa: E402
_posts = []
_rejects = collections.Counter()
_orig_rest = _broker.Broker._rest


def _rest(self, acct, tok, m, bside, side, qty, limit, order):
    n0, r0 = len(acct["orders"]), acct.get("rej", 0)
    out = _orig_rest(self, acct, tok, m, bside, side, qty, limit, order)
    if len(acct["orders"]) > n0:
        _posts.append((self.now, tok, round(limit, 4), acct["orders"][-1]["qty"], (order.get("tag") or "")[:8]))
    elif acct.get("rej", 0) > r0:
        _rejects[(acct.get("last_reject") or "")[:70]] += 1
    return out


_broker.Broker._rest = _rest


def utc(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%m-%d %H:%MZ")


def cli(file, series, prints, lag, params):
    s = f"python3 scripts/backtest.py {file} --mode fine --series {series} --prints {prints}"
    if lag:
        s += f" --perp-lag {lag}"
    if params:
        s += f" --params '{params}'"
    return s


def replay(file, series, prints, lag, params):
    modname, cls = _MODS[file]
    del _cap[:]
    del _posts[:]
    _rejects.clear()
    rr = bt.run_fine(modname, cls.POD, cls.CADENCE, DATA, CFG, days=bt.FINE_DAYS, series=[series], clock=None,
                     params=json.loads(params) if params else None, split=0.5, idle_rule_off=True, cull_off=True,
                     perp_lag=lag, prints=prints)
    fills, open_pos, meta = _cap[0]
    rr["_posts"] = list(_posts)
    rr["_rejects"] = dict(_rejects)
    return rr, fills, open_pos, meta


# ------------------------------------------------------------------------------------------------------------- accounting
def lots_drop(lots, skip, x):
    """Remove x contracts from lots [ts, q, px, fee] oldest first, leaving the first `skip` contracts (the paired ones) alone.
    Returns (new lots, removed [(q, px, fee_share)])."""
    out, removed, seen, left = [], [], 0.0, x
    for ts, q, px, fee in lots:
        inside = max(0.0, min(q, skip - seen))
        seen += q
        cut = min(q - inside, left)
        left -= cut
        if cut > 1e-9:
            removed.append((cut, px, fee * cut / q if q else 0.0))
        keep = q - cut
        if keep > 1e-9:
            out.append([ts, keep, px, fee * keep / q if q else 0.0])
    if left > 1e-9:                                   # more sold than unmatched: take it from the paired part too
        out2, removed2 = [], []
        left2 = left
        for ts, q, px, fee in out:
            cut = min(q, left2)
            left2 -= cut
            if cut > 1e-9:
                removed2.append((cut, px, fee * cut / q if q else 0.0))
            if q - cut > 1e-9:
                out2.append([ts, q - cut, px, fee * (q - cut) / q if q else 0.0])
        out, removed = out2, removed + removed2
    return out, removed


def match_rung(lots_y, lots_n):
    """FIFO match YES lots with NO lots. Returns (sets, locked $, naked [(side, q, px, fee)], rows [(gap s, q, lock per set before fees)])."""
    y = [list(x) for x in sorted(lots_y)]
    n = [list(x) for x in sorted(lots_n)]
    sets, locked, rows = 0.0, 0.0, []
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


def account(fills, open_pos, meta, last_ts):
    buys = [f for f in fills if f.get("side") == "buy" and f.get("maker") and not f.get("perp")]
    sells = [f for f in fills if f.get("side") == "sell" and not f.get("perp")]
    settles = {f["inst"]: f for f in fills if f.get("side") == "settle"}
    open_toks = set(open_pos or {})
    by_rung = collections.defaultdict(list)
    for f in buys:
        by_rung[f["inst"].rsplit(":", 1)[0]].append((f["ts"], 0, f))
    for f in sells:
        by_rung[f["inst"].rsplit(":", 1)[0]].append((f["ts"], 1, f))
    ev_of = {mid: (meta.get(mid) or (mid, None, None)) for mid in by_rung}
    events = {}
    for mid in by_rung:
        ev = ev_of[mid][0]
        if ev not in events:
            close = ev_of[mid][2]
            events[ev] = {"series": ev_of[mid][1], "close": close, "day": dt.datetime.fromtimestamp(close, dt.timezone.utc).strftime("%m-%d"),
                          "settled": True, "rungs": 0, "sets": 0.0, "locked": 0.0, "pair_rows": [], "exit_q": 0.0, "exit_pnl": 0.0,
                          "held": [], "held_pnl": 0.0, "fills": 0, "contracts": 0.0, "cost": 0.0, "net_calc": 0.0, "first_q": 0.0,
                          "lock_q": 0.0, "kinds": collections.Counter(), "exit_fills": 0}
    for mid, rows in by_rung.items():
        e = events[ev_of[mid][0]]
        e["rungs"] += 1
        lots = {"Y": [], "N": []}
        exit_pnl = exit_q = 0.0
        proceeds = 0.0
        for _ts, _k, f in sorted(rows, key=lambda r: (r[0], r[1])):
            side = f["inst"].rsplit(":", 1)[1]
            fee = f.get("fee") or 0.0
            if f["side"] == "buy":
                lots[side].append([f["ts"], f["qty"], f["px"], fee])
                e["fills"] += 1
                e["contracts"] += f["qty"]
                e["cost"] += f["qty"] * f["px"] + fee
                tg = f.get("tag") or ""
                if tg.startswith("first"):
                    e["first_q"] += f["qty"]
                elif tg.startswith("lock"):
                    e["lock_q"] += f["qty"]
            else:
                o = "N" if side == "Y" else "Y"
                ts_, to_ = sum(l[1] for l in lots[side]), sum(l[1] for l in lots[o])
                lots[side], removed = lots_drop(lots[side], to_ if ts_ > to_ + 1e-9 else 0.0, f["qty"])
                got = sum(q for q, _p, _f in removed)
                exit_q += got
                exit_pnl += sum(q * (f["px"] - px) - bf for q, px, bf in removed) - fee
                proceeds += f["qty"] * f["px"] - fee
                e["exit_fills"] += 1
        sets, locked, naked, prow = match_rung(lots["Y"], lots["N"])
        e["pair_rows"].extend(prow)
        e["sets"] += sets
        e["locked"] += locked
        e["exit_q"] += exit_q
        e["exit_pnl"] += exit_pnl
        e["kinds"]["both" if any(f["inst"].endswith(":Y") and f["side"] == "buy" for _t, _k, f in rows)
                   and any(f["inst"].endswith(":N") and f["side"] == "buy" for _t, _k, f in rows) else "one side"] += 1
        for side, q, px, fee in naked:
            tok = mid + ":" + side
            if tok in settles and tok not in open_toks:
                pay = settles[tok]["px"]
                e["held_pnl"] += q * (pay - px) - fee
                e["held"].append((mid.rsplit("-", 1)[-1], side, q, px, pay))
            else:
                e["settled"] = False
                e["held"].append((mid.rsplit("-", 1)[-1], side, q, px, None))
        for side in ("Y", "N"):
            tok = mid + ":" + side
            if tok in settles and tok not in open_toks:
                e["net_calc"] += settles[tok]["qty"] * settles[tok]["px"]
        e["net_calc"] += proceeds
        if not any(l[1] > 1e-9 for s_ in ("Y", "N") for l in lots[s_]) and e["close"] > last_ts:
            e["settled"] = False                      # everything exited but the event has not closed in the replay window
    for e in events.values():
        e["net_calc"] = e["net_calc"] - e["cost"]
    return {"events": events, "buys": buys, "sells": sells, "settles": settles}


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


def report(a, rr, meta, last_ts):
    """Print one run's accounting; return its numbers."""
    posts = rr.get("_posts") or []
    rej = rr.get("_rejects") or {}
    tags = collections.Counter(p[4].strip() for p in posts)
    print(f"  (0) post-only orders accepted by the broker: {len(posts)} on {len({p[1].rsplit(':', 1)[0] for p in posts})} rungs "
          f"(by tag: {', '.join(f'{k or '-'} {v}' for k, v in sorted(tags.items()))}); rejected: {sum(rej.values())}"
          + (f" ({'; '.join(f'{k} x{v}' for k, v in sorted(rej.items()))})" if rej else "")
          + f"; taker orders that found nothing to take (misses): {rr.get('misses', 0)}")
    ev, buys, sells = a["events"], a["buys"], a["sells"]
    contracts = sum(f["qty"] for f in buys)
    yes_c = sum(f["qty"] for f in buys if f["inst"].endswith(":Y"))
    far = sum(1 for f in buys if meta[f["inst"].rsplit(":", 1)[0]][2] - f["ts"] > 3 * 3600 and f["ts"] < PV_START)
    print(f"  (1) maker fills {len(buys)}, contracts {contracts:g} (YES {yes_c:g}, NO {contracts - yes_c:g}); taker exit fills {len(sells)} "
          f"({sum(f['qty'] for f in sells):g} contracts); maker fills in the trade-through-only regime (before 12-29 19Z and over 3 h from the close) {far}; "
          f"events with fills {len(ev)} ({sum(1 for e in ev.values() if e['settled'])} settled, {sum(1 for e in ev.values() if not e['settled'])} open)")
    settled = {k: e for k, e in ev.items() if e["settled"]}
    days = sorted({e["day"] for e in settled.values()})
    subj = sorted({subject_of(k, meta) for k in settled})
    print(f"      settled close days with fills: {len(days)} {days}; subject groups with fills: {len(subj)}")
    sets = sum(e["sets"] for e in settled.values())
    locked = sum(e["locked"] for e in settled.values())
    prow = [r for e in settled.values() for r in e["pair_rows"]]
    print(f"  (2) SETS (settled events): {sets:g}, locked ${locked:+.2f}" + (f" = {100.0 * locked / sets:+.2f}c a set" if sets else " (no completed set)"))
    mn = min((l for _g, _q, l in prow), default=None)
    if prow:
        edges = [(0, 600, "<= 10 min apart"), (600, 1200, "10-20 min"), (1200, 3600, "20-60 min"), (3600, 6 * 3600, "1-6 h"), (6 * 3600, 1e12, "> 6 h")]
        parts = []
        for lo, hi, name in edges:
            rr_ = [(q, l) for g, q, l in prow if lo <= g < hi or (lo == 0 and g == 0)]
            if rr_:
                qs = sum(q for q, _ in rr_)
                parts.append(f"{name}: {qs:g} at {100.0 * sum(q * l for q, l in rr_) / qs:+.2f}c")
        print("      sets by the time between their two fills: " + "; ".join(parts)
              + f"   |  lowest lock of any set {100 * mn:+.2f}c (lock_min in the file {100 * LOCK_MIN:.0f}c by default); sets locking > 0: "
              f"{sum(q for g, q, l in prow if l > 1e-9):g}, <= 0: {sum(q for g, q, l in prow if l <= 1e-9):g}")
    ex_q = sum(e["exit_q"] for e in settled.values())
    ex_p = sum(e["exit_pnl"] for e in settled.values())
    print(f"  (3) EXITED by the stale taker exit (settled events): {ex_q:g} contracts, P&L ${ex_p:+.2f}" + (f" = {100.0 * ex_p / ex_q:+.2f}c a contract" if ex_q else ""))
    hd_q = sum(x[2] for e in settled.values() for x in e["held"])
    hd_p = sum(e["held_pnl"] for e in settled.values())
    print(f"  (4) HELD to the print (the parent's naked remainder; settled events): {hd_q:g} contracts, P&L ${hd_p:+.2f}" + (f" = {100.0 * hd_p / hd_q:+.2f}c a contract" if hd_q else ""))
    net_total = sum(e["net_calc"] for e in settled.values())
    bt_rows = (rr.get("by_event") or {}).get("rows") or []
    bt_net = sum(r["net"] for r in bt_rows if r["event"] in settled)
    ok = abs(bt_net - net_total) < 0.015 and abs(net_total - locked - ex_p - hd_p) < 0.015
    print(f"      total settled ${net_total:+.2f} = sets ${locked:+.2f} + exited ${ex_p:+.2f} + held ${hd_p:+.2f} (= ${locked + ex_p + hd_p:+.2f}; "
          f"backtest by-event nets of the same events ${bt_net:+.2f}{'' if ok else '  <-- DOES NOT RECONCILE'})")
    fq, lq = sum(e["first_q"] for e in settled.values()), sum(e["lock_q"] for e in settled.values())
    legs = sets + ex_q + hd_q
    if legs:
        print(f"      first legs that ended in a set: {sets:g} of {legs:g} contracts that opened a position = {100.0 * sets / legs:.0f}% "
              f"(each set uses one earlier leg; the rest were exited {ex_q:g} or held {hd_q:g}); by fill tag: first-leg fills {fq:g} contracts, lock-price fills {lq:g}")
    print("      by event (close day, series): fills / contracts / sets / locked $ / exited c / exit $ / held c / held $ / total $ / AAA print")
    pr = prints_of_events()
    for k, e in sorted(ev.items(), key=lambda kv: (kv[1]["close"], kv[0])):
        if e["settled"]:
            hc = sum(x[2] for x in e["held"])
            print(f"        {k[2:]:<22} {e['day']}  fills {e['fills']:>3}  contracts {e['contracts']:>4g}  sets {e['sets']:>4g}  locked {e['locked']:+6.2f}  "
                  f"exited {e['exit_q']:>3g} c ${e['exit_pnl']:+6.2f}  held {hc:>3g} c ${e['held_pnl']:+6.2f}  total ${e['net_calc']:+7.2f}  print {pr.get(k)}")
        else:
            print(f"        {k[2:]:<22} {e['day']}  fills {e['fills']:>3}  contracts {e['contracts']:>4g}  sets {e['sets']:>4g}  OPEN (not scored; resolves after the replay's last frame)")
    by_day = collections.defaultdict(lambda: [0.0, 0.0, 0.0, 0.0])
    for e in settled.values():
        d = by_day[e["day"]]
        d[0] += e["locked"]
        d[1] += e["exit_pnl"]
        d[2] += e["held_pnl"]
        d[3] += e["net_calc"]
    if by_day:
        print("      by close day (sets $ / exited $ / held $ / total $): " + "; ".join(f"{d}: {v[0]:+.2f} / {v[1]:+.2f} / {v[2]:+.2f} / {v[3]:+.2f}" for d, v in sorted(by_day.items())))
    return {"fills": len(buys), "contracts": contracts, "sets": sets, "locked": locked, "ex_q": ex_q, "ex_p": ex_p, "hd_q": hd_q, "hd_p": hd_p,
            "net": net_total, "days": {d: v[3] for d, v in by_day.items()}, "n_days": len(by_day), "minlock": mn, "ok": ok,
            "exit_fills": len(sells)}


def run_one(task):
    label, file, series, prints, lag, params = task
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        print("=" * 118)
        print(f"[{label}] {series} --prints {prints}")
        print("  command: " + cli(file, series, prints, lag, params))
        rr, fills, open_pos, meta = replay(file, series, prints, lag, params)
        if "skipped" in rr:
            print("  skipped:", rr["skipped"])
            return task, buf.getvalue(), None
        last_ts = float((rr.get("fine") or {}).get("last") or 0.0)
        lines = bt.fine_lines(rr)
        for ln in lines:
            t = ln.strip()
            if t.startswith("prints:") or t.startswith("verdict") or t.startswith("perp clock"):
                print("  " + t)
        a = account(fills, open_pos, meta, last_ts)
        out = report(a, rr, meta, last_ts)
    return task, buf.getvalue(), out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default=None)
    ap.add_argument("--procs", type=int, default=2)
    a = ap.parse_args()
    from engine import fine as fine_mod
    cov = fine_mod.coverage(DATA)
    print("P4 AAA daily pair maker m1 (MAKER-825) against its parent: sets / exited / held on the recorded two-minute books")
    for f in (MUT, PAR):
        print(f"file {f} (sha256 {hashlib.sha256((ROOT / f).read_bytes()).hexdigest()[:16]})")
    print(f"near-close coverage: {cov.get('days')} days, first {cov.get('first')} last {cov.get('last')}; "
          f"frames carry `pv` rows (book before each trade, for markets outside their last 3 h) only from {utc(PV_START)}")
    tasks = []
    for label, file, params, lag, modes in MATRIX:
        if a.only and a.only not in label:
            continue
        for series in SERIES:
            for prints in modes:
                tasks.append((label, file, series, prints, lag, params))
    with multiprocessing.get_context("fork").Pool(max(1, a.procs)) as pool:
        done = pool.map(run_one, tasks, chunksize=1)
    results = {}
    for task, text, out in done:
        print(text, end="")
        results[(task[0], task[2], task[3])] = out
    # ---- pooled across the two series, one line per run ---------------------------------------------------------------
    print("=" * 118)
    print("POOLED (gas + diesel daily), settled events only: one line per run. The close day is the unit, not the fill.")
    print(f"{'run':<22}{'prints':<8}{'fills':>6}{'sets':>6}{'locked$':>9}{'c/set':>7}{'exit c':>7}{'exit$':>8}{'held c':>7}{'held$':>8}{'total$':>9}  {'days':>4}  total $ by close day")
    pooled = {}
    for label, _f, _p, _l, modes in MATRIX:
        for prints in modes:
            parts = [results.get((label, s, prints)) for s in SERIES]
            if not any(parts):
                continue
            parts = [p for p in parts if p]
            days = collections.defaultdict(float)
            for p in parts:
                for d, v in p["days"].items():
                    days[d] += v
            row = {k: sum(p[k] for p in parts) for k in ("fills", "sets", "locked", "ex_q", "ex_p", "hd_q", "hd_p", "net", "exit_fills")}
            row["days"] = dict(days)
            row["minlock"] = min((p["minlock"] for p in parts if p["minlock"] is not None), default=None)
            row["ok"] = all(p["ok"] for p in parts)
            pooled[(label, prints)] = row
            print(f"{label:<22}{prints:<8}{row['fills']:>6}{row['sets']:>6g}{row['locked']:>9.2f}{(100 * row['locked'] / row['sets'] if row['sets'] else float('nan')):>7.2f}"
                  f"{row['ex_q']:>7g}{row['ex_p']:>8.2f}{row['hd_q']:>7g}{row['hd_p']:>8.2f}{row['net']:>9.2f}  {len(days):>4}  "
                  + ", ".join(f"{d} {v:+.2f}" for d, v in sorted(days.items())) + ("" if row["ok"] else "  <-- DOES NOT RECONCILE"))
    # ---- the pre-declared kill rule (MAKER-825), evaluated mechanically -----------------------------------------------
    print("=" * 118)
    print("KILL RULE of MAKER-825 (declared before any run), evaluated on the m1 BASE runs (settled events, gas + diesel pooled):")
    base = [(lab, pr) for lab in ("m1 base lag0", "m1 base lag1") for pr in ("volume", "strict") if (lab, pr) in pooled]
    if len(base) == 4:
        nets = {k: pooled[k]["net"] for k in base}
        k1 = any(v <= 0 for v in nets.values()) or len({v > 0 for v in nets.values()}) > 1
        print("  K1 total (sets + exited + held) at or below 0 in any of the four base runs, or the two prints modes disagree on the sign: "
              + "; ".join(f"{lab} {pr} ${v:+.2f}" for (lab, pr), v in nets.items()) + f"  ->  {'FIRES' if k1 else 'does not fire'}")
        b0 = pooled[("m1 base lag0", "volume")]
        k2 = min(pooled[k]["sets"] for k in base) < 10
        print("  K2 fewer than 10 completed sets pooled in the base run: sets " + ", ".join(f"{lab} {pr} {pooled[(lab, pr)]['sets']:g}" for lab, pr in base) + f"  ->  {'FIRES' if k2 else 'does not fire'}")
        k3 = any(pooled[k]["ex_p"] < 0 and -pooled[k]["ex_p"] > pooled[k]["locked"] for k in base)
        print("  K3 realised stale-exit losses exceed the locked gain on the sets: " + "; ".join(f"{lab} {pr} exits ${pooled[(lab, pr)]['ex_p']:+.2f} vs locked ${pooled[(lab, pr)]['locked']:+.2f}" for lab, pr in base)
              + f"  ->  {'FIRES' if k3 else 'does not fire'}")
        print(f"  K4 the gate said REWORK twice: no (one REWORK in a --quick run, SHIP on the full run of the final hash; see the note)")
        print(f"  VERDICT on the pre-declared rule: {'KILLED' if (k1 or k2 or k3) else 'SURVIVES as a lead only'}; close days behind it: {b0 and len(b0['days'])} (gate 20: a lead or a warning, never evidence)")
    print("=" * 118)
    print("WINDOW: recorded days only; the replay covers the near-close coverage printed at the top. Frames before " + utc(PV_START) + " hold no `pv` book for a market outside")
    print("its last 3 h, so far-from-close resting fills before that hour are seen every 30 minutes and only on a trade-through, and the bot itself acts every 30 minutes there")
    print("(a stale exit is evaluated at the next tick it runs: up to 30 minutes late far from a close, 2 minutes inside the last 3 h).")


if __name__ == "__main__":
    main()
