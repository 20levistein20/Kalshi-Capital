"""p3-natgasw-pooled-scorer-2026-12-26: ONE pre-registered scorer for the KXNATGASW "NO on the 10-25c rungs, 23.5-24.5 h before the close" cell,
pooling Kalshi's hourly candle closes with the engine's recorded frames (each event from exactly ONE source, recorded preferred).

Pre-registered in p3-natgasw-pooled-scorer-2026-12-26.prereg.txt (written before this script existed). It makes no claim of edge: it counts
close days, nets each rung after the taker fee exactly as scripts/cell.py does, and prints the verdict the pre-registration fixes.

  python3 -I research/notes/p3-natgasw-pooled-scorer-2026-12-26.py --tried 50 [--data DIR]

Without --tried N (N >= 50, the looks already spent on this cell) it prints every number and REFUSES to print a verdict.
Read-only on data/ (through `engine.panel` only), no network, writes nothing, exit 0 (also when a source has zero events).
"""
import argparse
import hashlib
import math
import pathlib
import random
import statistics
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                      # noqa: E402
from engine.fees import kalshi_fee            # noqa: E402

# ----------------------------------------------------------------------------------------------- the pre-registered cell
SERIES = "KXNATGASW"
SIDE = "no"
BAND = (10.0, 25.0)            # YES mid in cents, lower inclusive
WINDOW = (23.5, 24.5)          # hours to the close, inclusive
MAX_SPREAD = 5.0               # cents
PLACEBO = ("KXWTI", "KXWTIW")
LOT = 100                      # the taker fee is the 100-lot average, as cell.py
LOOKS_SPENT = 50               # 48 grid + 2 reruns (see the prereg, section 5)
MIN_DAYS = 20
MEAN_BAR = 3.0                 # cents per contract
MIRROR_MIN_DAYS = 10
MIRROR_RATIO = 0.5
ALPHA = 0.05                   # one-sided 95%
BOOT_N, BOOT_SEED = 10000, 20261226
PREREG = pathlib.Path(__file__).with_name("p3-natgasw-pooled-scorer-2026-12-26.prereg.txt")


# ----------------------------------------------------------------------------------------------- small helpers
def iso(ts):
    return "n/a" if ts is None else time.strftime("%Y-%m-%d %a %H:%MZ", time.gmtime(ts))


def day_of(ts):
    return time.strftime("%Y-%m-%d", time.gmtime(ts))


def c2(x):
    return "n/a" if x is None else f"{x:+.2f}c"


def f3(x):
    return "n/a" if x is None else f"{x:.3f}"


def fee_per_contract(px, mult=1.0):
    """Taker fee per contract on a 100 lot, in dollars: identical to scripts/cell.py's fee_per_contract (asserted in the self-test)."""
    return kalshi_fee(px, LOT, mult) / LOT


def binary(outcomes):
    """{market id: 0.0 or 1.0}: only results that are exactly binary, as cell.py."""
    out = {}
    for mid, v in (outcomes or {}).items():
        if isinstance(v, (list, tuple)) and len(v) >= 1 and v[0] in (0.0, 1.0):
            out[mid] = float(v[0])
    return out


# ----------------------------------------------------------------------------------------------- statistics (stdlib)
def binom_cdf(k, n, p):
    """P(X <= k), X ~ Binomial(n, p)."""
    if k >= n:
        return 1.0
    if p <= 0.0:
        return 1.0
    if p >= 1.0:
        return 0.0
    return math.fsum(math.comb(n, i) * p ** i * (1.0 - p) ** (n - i) for i in range(0, k + 1))


def cp_upper(k, n, alpha=ALPHA):
    """One-sided (1 - alpha) Clopper-Pearson upper bound on the rate, k events in n: the p with P(X <= k | n, p) = alpha. 1.0 if k = n; None if n = 0."""
    if n <= 0:
        return None
    if k >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if binom_cdf(k, n, mid) > alpha:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def boot_mean(values, n_boot=BOOT_N, seed=BOOT_SEED):
    """(standard error, 5th pct, 95th pct) of the mean by resampling the values with replacement; fixed seed. None under 2 values."""
    n = len(values)
    if n < 2:
        return None
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(values, k=n)) for _ in range(n_boot))
    return statistics.pstdev(means), means[int(0.05 * (n_boot - 1))], means[int(0.95 * (n_boot - 1))]


def tstat(values):
    n = len(values)
    if n < 3:
        return None
    sd = statistics.stdev(values)
    return statistics.fmean(values) / (sd / math.sqrt(n)) if sd > 0 else None


# ----------------------------------------------------------------------------------------------- observation (frames only; no outcome is read here)
def collect(frames, series, window=WINDOW):
    """One pass over `frames` (history or recorded). Returns (picked, seen):
      picked[(series, event)] = {"ts", "close", "rows"}: the NEWEST frame whose hours to the market's close is inside `window` and that carries a qualifying
        rung of the event (strike type "greater", 0 < yb < ya < 1); rows = that frame's qualifying rungs. Nothing later than the window's end is used.
      seen[(series, event)] = close: every event of the series that appears in any frame (a qualifying rung or not is not asked).
    No outcome is consulted: the observation never depends on a result."""
    series = set(series)
    lo, hi = window
    picked, seen = {}, {}
    for fr in frames:
        if not fr.get("ok", True) or fr.get("ts") is None:
            continue
        ts = fr["ts"]
        per = {}
        for m in fr.get("markets") or []:
            s = m.get("series")
            if s not in series:
                continue
            close = m.get("close")
            if not close:
                continue
            seen.setdefault((s, m.get("event")), close)
            if close <= ts:
                continue
            if ((m.get("strike") or {}).get("type")) != "greater":
                continue
            yb, ya = m.get("yb"), m.get("ya")
            if yb is None or ya is None or not 0.0 < yb < ya < 1.0:
                continue
            f = m.get("fee") or []
            per.setdefault((s, m.get("event"), close), []).append(
                {"id": m["id"], "yb": yb, "ya": ya, "mult": f[1] if len(f) > 1 and f[1] is not None else 1.0,
                 "ybs": m.get("ybs") or 0.0, "yas": m.get("yas") or 0.0})
        for (s, ev, close), rows in per.items():
            h = (close - ts) / 3600.0
            if lo <= h <= hi:
                cur = picked.get((s, ev))
                if cur is None or ts > cur["ts"]:
                    picked[(s, ev)] = {"ts": ts, "close": close, "rows": rows}
    return picked, seen


def assign(rec_picked, hist_picked):
    """Each event from EXACTLY ONE source, recorded preferred. Presence is decided on the frames alone (an observation frame in the window),
    never on whether the cell fires or on an outcome. Returns ({key: (source, obs)}, [keys present in both])."""
    out = {k: ("candle", v) for k, v in hist_picked.items()}
    both = []
    for k, v in rec_picked.items():
        if k in out:
            both.append(k)
        out[k] = ("recorded", v)
    return out, sorted(both)


# ----------------------------------------------------------------------------------------------- scoring (outcomes attach here, and only here)
def rung_net(row, side, result):
    """(net cents per contract after the 100-lot taker fee, displayed size at the quote, price paid, all-in cost in cents)."""
    if side == "no":
        px, win, size = 1.0 - row["yb"], 1.0 - result, row["ybs"]
    else:
        px, win, size = row["ya"], result, row["yas"]
    fee = fee_per_contract(px, row["mult"])
    return (win - px - fee) * 100.0, size, px, (px + fee) * 100.0


def score_events(assigned, results, band=BAND, side=SIDE, max_spread=MAX_SPREAD, mirror=False, only=None):
    """Per event of `assigned` ({(series, event): (source, obs)}): a dict with status "scored" | "pending" | "norung".
    With `mirror` the band is reflected through 50c and the side flipped (cell.py mirror=True): the same distance from the centre on the other side."""
    lo, hi = band
    s_side = side if not mirror else ("yes" if side == "no" else "no")
    out = []
    for (s, ev), (src, rec) in assigned.items():
        if only is not None and s not in only:
            continue
        keep = []
        for r in rec["rows"]:
            if round((r["ya"] - r["yb"]) * 100.0, 6) > max_spread + 1e-9:
                continue
            mid = (r["yb"] + r["ya"]) * 50.0
            key = 100.0 - mid if mirror else mid
            if not lo - 1e-9 <= key < hi - 1e-9:
                continue
            keep.append((r, mid))
        base = {"series": s, "event": ev, "close": rec["close"], "day": day_of(rec["close"]), "source": src, "ts": rec["ts"],
                "h": (rec["close"] - rec["ts"]) / 3600.0}
        if not keep:
            out.append(dict(base, status="norung", rungs=0))
            continue
        if any(r["id"] not in results for r, _ in keep):
            out.append(dict(base, status="pending", rungs=len(keep)))
            continue
        nets, sizes, costs, mids, hits = [], [], [], [], []
        for r, mid in keep:
            n, sz, _px, cost = rung_net(r, s_side, results[r["id"]])
            nets.append(n)
            sizes.append(sz)
            costs.append(cost)
            mids.append(mid)
            hits.append(results[r["id"]])
        out.append(dict(base, status="scored", rungs=len(nets), net_sum=sum(nets), net=statistics.fmean(nets), costs=costs, sizes=sizes,
                        mid=statistics.fmean(mids), hit=statistics.fmean(hits)))
    return sorted(out, key=lambda e: (e["close"], e["series"], e["event"]))


def by_day(events):
    """Scored events grouped by UTC close day; a day's net is the mean of its events' nets (cell.py by_day). Day source is 'recorded' only if all its
    events are recorded, 'candle' only if all are candle, else 'mixed'."""
    days = {}
    for e in events:
        if e["status"] == "scored":
            days.setdefault(e["day"], []).append(e)
    out = []
    for d, es in sorted(days.items()):
        srcs = {e["source"] for e in es}
        out.append({"day": d, "net": statistics.fmean([e["net"] for e in es]), "events": len(es), "rungs": sum(e["rungs"] for e in es),
                    "costs": [c for e in es for c in e["costs"]], "source": srcs.pop() if len(srcs) == 1 else "mixed"})
    return out


def summarize(days):
    """Pool of close days: n, mean, t, losing days (net < 0), worst, wins, mean win, mean |loss|, entry cost, bound, break-even, bootstrap."""
    v = [d["net"] for d in days]
    n = len(v)
    wins = [x for x in v if x > 0]
    losses = [x for x in v if x < 0]
    costs = [c for d in days for c in d["costs"]]
    st = {"n": n, "mean": statistics.fmean(v) if v else None, "t": tstat(v), "lost": len(losses), "wins": len(wins),
          "flat": n - len(wins) - len(losses), "worst": min(v) if v else None, "best": max(v) if v else None,
          "wbar": statistics.fmean(wins) if wins else None, "lbar_obs": statistics.fmean([-x for x in losses]) if losses else None,
          "cost": statistics.fmean(costs) if costs else None, "boot": boot_mean(v), "values": v}
    st["upper"] = cp_upper(st["lost"], n)
    st["lbar"], st["lbar_assumed"], st["breakeven"] = break_even(st)
    return st


def break_even(st):
    """q* = Wbar / (Wbar + Lbar): the loss rate at which (1 - q) * Wbar - q * Lbar = 0. With no losing day Lbar is the mean entry cost (cents) and
    the flag is True. No winning day (or no data): (None, False, None)."""
    if st["wbar"] is None:
        return None, False, None
    if st["lbar_obs"] is not None:
        lbar, assumed = st["lbar_obs"], False
    elif st["cost"] is not None:
        lbar, assumed = st["cost"], True
    else:
        return None, False, None
    return lbar, assumed, st["wbar"] / (st["wbar"] + lbar)


# ----------------------------------------------------------------------------------------------- the pre-registered decision rule
def decide(cell, mirror, tried):
    """cell, mirror: summarize() dicts. Returns {"line": the one verdict line or None when refused, "refused": bool, "checks": {...}}.
    (A) n >= 20 days; (B) mean > +3c; (C) CP 95% upper bound on the losing-day rate < q*; (D) mirror readable (>= 10 days) and its mean < half the cell's."""
    chk = {}
    chk["A"] = cell["n"] >= MIN_DAYS
    chk["B"] = cell["mean"] is not None and cell["mean"] > MEAN_BAR
    chk["C"] = cell["upper"] is not None and cell["breakeven"] is not None and cell["upper"] < cell["breakeven"]
    chk["D"] = (mirror["n"] >= MIRROR_MIN_DAYS and mirror["mean"] is not None and cell["mean"] is not None
                and mirror["mean"] < MIRROR_RATIO * cell["mean"])
    if tried is None or tried < LOOKS_SPENT:
        return {"refused": True, "checks": chk,
                "line": None,
                "why": (f"VERDICT REFUSED: --tried {tried} is below the {LOOKS_SPENT} looks this cell has already cost "
                        f"(re-run with --tried N, N >= {LOOKS_SPENT}, N counting every band, window, side or filter you looked at)")}
    if not chk["A"]:
        line = f"Verdict: not evidence yet: {cell['n']} close days, {MIN_DAYS} needed"
    elif all(chk.values()):
        line = (f"Verdict: SUPPORTS a capped Rookie probe: {cell['n']} close days, {c2(cell['mean'])} a contract after fees, {cell['lost']} losing days, "
                f"CP95 upper bound on the losing-day rate {f3(cell['upper'])} < break-even {f3(cell['breakeven'])}, mirror {c2(mirror['mean'])} over {mirror['n']} days "
                f"(not as positive). A capped probe, not proof: the in-sample days are the days the lead was found on")
    else:
        failed = "".join(k for k in "ABCD" if not chk[k])
        why = []
        if not chk["B"]:
            why.append(f"B mean {c2(cell['mean'])} is not above {MEAN_BAR:+.2f}c")
        if not chk["C"]:
            if cell["breakeven"] is None:
                why.append("C no break-even (no winning day)")
            else:
                why.append(f"C CP95 upper bound {f3(cell['upper'])} is not below break-even {f3(cell['breakeven'])} ({cell['lost']} losing of {cell['n']})")
        if not chk["D"]:
            if mirror["n"] < MIRROR_MIN_DAYS:
                why.append(f"D mirror unreadable ({mirror['n']} days, {MIRROR_MIN_DAYS} needed)")
            else:
                why.append(f"D mirror {c2(mirror['mean'])} is not below {MIRROR_RATIO:g} x the cell's {c2(cell['mean'])}")
        line = f"Verdict: does NOT support a capped Rookie probe: failed {failed}: " + "; ".join(why)
    return {"refused": False, "checks": chk, "line": line}


# ----------------------------------------------------------------------------------------------- the study (pure given a data directory or fixtures)
def study(hist_frames, rec_frames, results, hist_listed=None):
    names = [SERIES] + list(PLACEBO)
    hp, hseen = collect(hist_frames, names)
    rp, rseen = collect(rec_frames, names)
    assigned, both = assign(rp, hp)
    res = {"hist_seen": hseen, "rec_seen": rseen, "hist_picked": hp, "rec_picked": rp, "both": both, "assigned": assigned, "hist_listed": hist_listed or {}}
    res["events"] = score_events(assigned, results, only={SERIES})
    res["mirror_events"] = score_events(assigned, results, mirror=True, only={SERIES})
    res["cell"] = summarize(by_day(res["events"]))
    res["mirror"] = summarize(by_day(res["mirror_events"]))
    res["fwd"] = summarize([d for d in by_day(res["events"]) if d["source"] == "recorded"])
    res["ins"] = summarize([d for d in by_day(res["events"]) if d["source"] == "candle"])
    res["placebo"] = {}
    for p in PLACEBO:
        ev = score_events(assigned, results, only={p})
        res["placebo"][p] = {"events": ev, "pool": summarize(by_day(ev))}
    # the candle-only and recorded-only pools, for reconciliation with cell.py's two separate sections (never used by the rule)
    res["pending_open"] = sorted((k, c) for k, c in rseen.items() if k[0] == SERIES and k not in rp)
    return res


def _count(seen, picked, series):
    f = [k for k in seen if k[0] == series]
    return len(f), len([k for k in picked if k[0] == series])


def render(res, tried):
    L = []
    P = L.append
    cell, mir = res["cell"], res["mirror"]
    P("P3 NATGAS WEEKLY (KXNATGASW) POOLED SCORER  2026-12-26   cell: NO on rungs with YES mid 10-25c, 23.5-24.5 h before the close, spread <= 5c")
    P(f"script sha256 {hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()}")
    if PREREG.exists():
        P(f"prereg sha256 {hashlib.sha256(PREREG.read_bytes()).hexdigest()}  ({PREREG.name})")
    P(f"LOOKS ALREADY SPENT ON THIS CELL: {LOOKS_SPENT} (48 grid + 2 reruns). --tried given: {tried}")
    P("Money: cents per contract after the 100-lot taker fee (as scripts/cell.py), held to settlement. Nested rungs of an event are one bet (mean of its rungs); an event is one close day.")
    P("Candle rows are HOURLY CLOSING quotes (one quote an hour, no depth: size shown as 0); recorded rows are the engine's own frames with displayed size.")
    P("")
    P("== 1. EVENTS FOUND PER SOURCE ==")
    for s in [SERIES] + list(PLACEBO):
        hs, hp = _count(res["hist_seen"], res["hist_picked"], s)
        rs, rp = _count(res["rec_seen"], res["rec_picked"], s)
        P(f"  {s:10s} candle: {res['hist_listed'].get(s, 0)} listed in history_markets, {hs} with candle frames, {hp} with a frame in the window | "
          f"recorded: {rs} seen in frames, {rp} with a frame in the window | in both: {len([k for k in res['both'] if k[0] == s])}")
    for k in res["both"]:
        P(f"  in BOTH sources, recorded kept, candle discarded: {k[1]}")
    for (k, close) in res["pending_open"]:
        P(f"  recorded, no window frame yet / not reached: {k[1]} closes {iso(close)}")
    ev = res["events"]
    P("")
    P("== 2. WHICH EVENTS ARE SCORED ==")
    P(f"  {SERIES} events with a window frame: {len(ev)}; scored: {sum(1 for e in ev if e['status'] == 'scored')}; "
      f"no rung in the cell: {sum(1 for e in ev if e['status'] == 'norung')}; pending (a result missing): {sum(1 for e in ev if e['status'] == 'pending')}")
    P("  event                          close (UTC)            source    obs h  rungs lots  sum(1 lot/rung)  mean/contract  W/L   min size  status")
    for e in ev:
        if e["status"] == "scored":
            sz = min(e["sizes"]) if e["source"] == "recorded" else 0
            wl = "WIN " if e["net"] > 0 else ("LOSE" if e["net"] < 0 else "flat")
            P(f"  {e['event']:30s} {iso(e['close'])}  {e['source']:9s} {e['h']:5.2f}  {e['rungs']:3d}   {e['rungs']:3d}  {e['net_sum']:+14.2f}c  {e['net']:+11.2f}c  {wl}  "
              f"{sz:8.0f}  scored")
        else:
            P(f"  {e['event']:30s} {iso(e['close'])}  {e['source']:9s} {e['h']:5.2f}  {e['rungs']:3d}   {'-':>3s}  {'-':>15s}  {'-':>12s}  -     {'-':>8s}  {e['status']}")
    P("")
    P("== 3. POOLED BY CLOSE DAY ==")
    _pool_lines(P, "cell  NO 10-25c", cell)
    P(f"  win/loss: {cell['wins']} winning, {cell['lost']} losing, {cell['flat']} flat; mean win {c2(cell['wbar'])}, mean |loss| "
      f"{c2(cell['lbar_obs']) if cell['lbar_obs'] is not None else 'n/a (none lost)'}; mean entry cost {('%.1fc' % cell['cost']) if cell['cost'] is not None else 'n/a'}")
    if cell["boot"]:
        P(f"  bootstrap of the mean (event-level, {BOOT_N} resamples, seed {BOOT_SEED}): SE {cell['boot'][0]:.2f}c, 5th-95th percentile [{cell['boot'][1]:+.2f}c, {cell['boot'][2]:+.2f}c]")
    else:
        P("  bootstrap of the mean: n/a (under 2 days)")
    P(f"  Clopper-Pearson one-sided 95% upper bound on the losing-day rate ({cell['lost']}/{cell['n']}): {f3(cell['upper'])}")
    if cell["breakeven"] is not None:
        how = ("Lbar ASSUMED from entry cost, no loser observed" if cell["lbar_assumed"] else "Lbar observed")
        P(f"  break-even loss rate q* = Wbar/(Wbar+Lbar) = {cell['wbar']:.2f}/({cell['wbar']:.2f}+{cell['lbar']:.2f}) = {cell['breakeven']:.3f}   [{how}]")
    else:
        P("  break-even loss rate: n/a (no winning day)")
    P("  in-sample days (candle: the days the lead was found on) vs forward days (recorded, after the scan), INFORMATION ONLY, not part of the rule:")
    _pool_lines(P, "   candle days", res["ins"], boot=False)
    _pool_lines(P, "   recorded days", res["fwd"], boot=False)
    P("")
    P("== 4. MIRROR (YES on rungs with YES mid 75-90c, the same window, spread, sources and pooling) ==")
    _pool_lines(P, "mirror YES 75-90c", mir)
    for e in res["mirror_events"]:
        if e["status"] == "scored":
            P(f"    {e['event']:30s} {e['source']:9s} rungs {e['rungs']:3d}  mean {e['net']:+8.2f}c  sum {e['net_sum']:+9.2f}c")
    P("  A width error pays on both sides; a one-sided result is a different claim.")
    P("")
    P("== 5. PLACEBO (never pooled with the cell: same band, side, window, filter and one-source rule) ==")
    for p in PLACEBO:
        pp = res["placebo"][p]
        P(f"  {p}: events with a window frame {len(pp['events'])}, scored {sum(1 for e in pp['events'] if e['status'] == 'scored')}, "
          f"from recorded {sum(1 for e in pp['events'] if e['status'] == 'scored' and e['source'] == 'recorded')}")
        _pool_lines(P, "   " + p, pp["pool"])
    P("")
    P("== 6. POWER NOTE ==")
    n_ev = len([e for e in ev])
    n_sc = sum(1 for e in ev if e["status"] == "scored")
    need = max(0, MIN_DAYS - cell["n"])
    rate = (n_sc / n_ev) if n_ev else None
    P(f"  close days with a rung in the cell: {cell['n']} of {n_ev} {SERIES} events that had a window frame ({('%.0f%%' % (100 * rate)) if rate is not None else 'n/a'}). Days still needed for {MIN_DAYS}: {need}.")
    if need and rate:
        weeks = math.ceil(need / rate)
        last = max((e["close"] for e in ev), default=None)
        P(f"  at that rate about {weeks} more weekly closes are needed (not the {need} a count of Fridays suggests); naive projection of the date: "
          f"{('~' + day_of(last + weeks * 7 * 86400)) if last else 'n/a'} (a rough guide, the true count depends on which Fridays quote a 10-25c rung).")
    P(f"  with {cell['lost']} losing day(s), the CP 95% upper bound on the losing-day rate for n = 19..30 (compare with q* above):")
    for k in (0, 1, 2):
        P(f"    k={k}: " + "  ".join(f"n{n}={cp_upper(k, n):.3f}" for n in (19, 20, 22, 25, 30)))
    if cell["breakeven"] is not None:
        qs = cell["breakeven"]
        parts = []
        for k in (0, 1, 2):
            nmin = next((n for n in range(max(k, 1), 400) if cp_upper(k, n) < qs), None)
            parts.append(f"k={k}: {nmin if nmin is not None else '>400'}")
        P(f"  smallest n at which the CP bound is below today's q* = {qs:.3f} (holding q* fixed; q* moves with every day added): " + "; ".join(parts) + ".")
        P(f"  Condition (A) needs {MIN_DAYS} days whatever these say; the bound is about a loss RATE and does not say the in-sample days were not selected by the scan ({LOOKS_SPENT} looks).")
    P("")
    P("== 7. THE PRE-REGISTERED RULE AND THE VERDICT ==")
    d = decide(cell, mir, tried)
    P("  rule: SUPPORTS a capped Rookie probe only if, with at least 20 pooled close days, net per contract is above +3c AND the Clopper-Pearson one-sided 95% upper bound on the")
    P("        losing-day rate is below the break-even loss rate q* = Wbar/(Wbar+Lbar) from the observed average win and loss in cents, AND the mirror is not as positive as the cell")
    P(f"        (mirror needs >= {MIRROR_MIN_DAYS} days and a mean below {MIRROR_RATIO:g} x the cell's; a width error is a different claim).")
    ck = d["checks"]
    P(f"  checks (information below {MIN_DAYS} days): A n>=20: {'PASS' if ck['A'] else 'fail'} ({cell['n']}) | B mean>+3c: {'PASS' if ck['B'] else 'fail'} ({c2(cell['mean'])}) | "
      f"C bound<q*: {'PASS' if ck['C'] else 'fail'} ({f3(cell['upper'])} vs {f3(cell['breakeven'])}) | D mirror: {'PASS' if ck['D'] else 'fail'} ({c2(mir['mean'])} over {mir['n']} days)")
    if d["refused"]:
        P("  " + d["why"])
    else:
        P("  " + d["line"])
    P("")
    P("Not shown by any line above: size a real book would give (candles carry none), a regime beyond Aug-Dec 2026, that the cell is not a scan artefact (best of 48 looks), a second kind of edge (same mechanism as P3-03).")
    return L


def _pool_lines(P, label, st, boot=True):
    P(f"  {label:20s} close days {st['n']:3d}  mean {c2(st['mean'])}  t {('%.2f' % st['t']) if st['t'] is not None else 'n/a'}  losing days {st['lost']}  worst day {c2(st['worst'])}  best {c2(st['best'])}")


def listed_counts(data):
    """Events listed in panel.history_markets per series of interest (a count, no price or outcome)."""
    out = {}
    seen = set()
    for r in panel.history_markets(data).values():
        m = r["m"]
        s, ev = m.get("series"), m.get("event")
        if s in [SERIES] + list(PLACEBO) and (s, ev) not in seen:
            seen.add((s, ev))
            out[s] = out.get(s, 0) + 1
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pooled (candle + recorded) scorer for the KXNATGASW NO 10-25c / 23.5-24.5 h cell, pre-registered.")
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--tried", type=int, default=None,
                    help=f"looks you have spent on this cell, N >= {LOOKS_SPENT} (the {LOOKS_SPENT} already spent plus every variant you have looked at); without it no verdict is printed")
    a = ap.parse_args(argv)
    results = binary(panel.outcomes(a.data))
    hist = panel.history_frames(a.data)
    rec = panel.frames(a.data)
    res = study(hist, rec, results, hist_listed=listed_counts(a.data))
    for line in render(res, a.tried):
        print(line)
    return res


if __name__ == "__main__":
    main()
