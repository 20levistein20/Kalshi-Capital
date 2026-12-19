"""Replay p2_index_tail_no (benched, never seated) on every engine snapshot. READ-ONLY: never writes data/.

  python3 pods/P2/research/replay_p2_index_tail.py [--equity 5000] [--results FILE] [--quiet]

The bot's own class runs on Market objects built from data/snaps/<date>/*.json.gz, the way diag_p201.py does:
one Context per snapshot, positions empty (no fills are simulated), limits empty (pod lines not binding).
Two runs:
  FRESH    new memory on every snapshot (tick 0): no carried holds, i.e. the most the bot could quote.
  CHAINED  memory carried from snapshot to snapshot within a date, ctx.tick += 1 per snapshot (each snapshot is
           one slow tick, ~30.6 min), prints since the previous snapshot from data/episodes/<date>/steps.jsonl.gz
           (recorded only for the ~150 most-traded markets, so fades on prints are under-fired).
Live, the jump guard runs on every FAST tick (~2 min) while ctx.tick only advances on SLOW ticks (runner.py:130),
so a 30-min replay cannot see 2-min jumps; section B infers the per-fast-tick rate from the ladder's own implied
sigma (Brownian scaling) and measures the level estimator's sensitivity to one anchor rung (jackknife).

Independent value per quoted strike (cheap-side probability):
  gauss  probit fit P(above K) = Phi(a + b K) on the event's anchor rungs (spread <= 4c, 5% <= P <= 95%) with the
         strike itself left out; level mu = -a/b, sigma = -1/b. A Gaussian extrapolation UNDERSTATES fat tails.
  nbr    the bot's own tail_interp (log-linear between the nearest tight neighbours, strike left out).
Settlement: --results FILE is a JSON {market id: 1.0/0.0 YES payout} (default pods/P2/research/index_tail_results.json
if present; filled from Kalshi's public get_market `result`), plus data/meta/settled.json.
"""
import argparse, collections, glob, gzip, json, math, os, statistics, sys

ROOT = "/home/claude/kalshi-capital"
sys.path.insert(0, ROOT)
from engine.sdk import Context, norm_cdf  # noqa: E402
from engine.model import Market  # noqa: E402
from strategies.p2_maker import p2_index_tail_no as T  # noqa: E402

CFG = json.load(open(os.path.join(ROOT, "config", "fund.json")))
P = T.IndexTailNoMaker.PARAMS
SER = set(P["series"])


def et(ts):
    wd, hr = T.eastern(ts)
    return f"{int(hr):02d}:{int(round(hr % 1 * 60)) % 60:02d}ET"


def probit(p):
    lo, hi = -9.0, 9.0
    for _ in range(70):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if norm_cdf(mid) < p else (lo, mid)
    return (lo + hi) / 2


def gauss_fit(pts, skip=None):
    xs, ys = [], []
    for k, pa in pts:
        if skip is not None and abs(k - skip) < 1e-9:
            continue
        if 0.05 <= pa <= 0.95:
            xs.append(k); ys.append(probit(pa))
    if len(xs) < 3:
        return None
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx <= 0:
        return None
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    a = my - b * mx
    if b >= 0:
        return None
    return a, b, -a / b, -1.0 / b, len(xs)          # a, b, mu, sigma, n


def ladders_of(markets, now):
    """{event: (rows, und, close, gap)} exactly as on_tick builds them (session test excluded)."""
    lad = {}
    for m in markets:
        pt = T.up_strike(m)
        if m.series in SER and m.und and m.event and m.close and pt:
            lad.setdefault(m.event, []).append((pt[0], pt[1], m))
    out = {}
    for ev, rows in lad.items():
        rows = sorted(rows, key=lambda r: (r[0], r[2].id))
        ks = sorted({r[0] for r in rows})
        gaps = sorted(b - a for a, b in zip(ks, ks[1:]) if b > a)
        out[ev] = (rows, rows[0][2].und, rows[0][2].close, gaps[len(gaps) // 2] if gaps else None)
    return out


def cheap_of(m):
    """The bot's cheap side and price (tail(), lines 174-179)."""
    if m.yb is None or m.ya is None:
        return None
    if m.ya <= P["y_hi"] + 1e-9:
        return "Y", m.ya
    if 1.0 - m.yb <= P["y_hi"] + 1e-9:
        return "N", 1.0 - m.yb
    return None


def rung_reason(ctx_now, m, k, sgn, lvl, gap, pts, held=False):
    """First failing test of tail() for a rung, in code order (fresh memory unless held)."""
    if (m.fee or [0, 0, 0])[2]:
        return "fee"
    if m.status not in (None, "active"):
        return "status"
    if m.yb is None or m.ya is None:
        return "one_sided"
    if m.ya - m.yb > P["max_spread"] + 1e-9:
        return "spread>2c"
    if not (m.vol or 0) > 0:
        return "no_vol"
    c = cheap_of(m)
    if c is None:
        return "cheap>12c"
    cheap, y = c
    above = (sgn > 0) == (cheap == "Y")
    dist = (k - lvl) if above else (lvl - k)
    if dist < P["min_spacings"] * gap:
        return "dist<3sp"
    tk = m.tick or 0.01
    y = y + (tk if held else 0.0)
    if y < P["y_lo"] - 1e-9 or y > P["y_hi"] + tk + 1e-9:
        return "band"
    pa = T.tail_interp(pts, k, above)
    if pa is not None and pa > y:
        return "nbr_veto"
    edge = (1.0 - y * (1.0 - P["m"])) - (1.0 - y) - P["haircut"]       # maker-free: cost = bid
    if edge < P["min_edge"]:
        return "edge<0.3c"
    return "PASS"


def load_snaps():
    out = []
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "snaps", "*", "*.json.gz"))):
        s = json.load(gzip.open(f))
        date = f.split(os.sep)[-2]
        out.append((date, os.path.basename(f)[:4], s["ts"], [Market(m) for m in s["markets"] if m.get("series") in SER]))
    return out


def load_steps(date):
    p = os.path.join(ROOT, "data", "episodes", date, "steps.jsonl.gz")
    if not os.path.exists(p):
        return {}
    out = {}
    with gzip.open(p, "rt") as fh:
        for ln in fh:
            s = json.loads(ln)
            tr = {"_rec": set(s.get("books") or {})}
            for x in s.get("trades") or []:
                if x["t"].split("-")[0][2:] in SER:
                    tr.setdefault(x["t"], []).append({"ts": x["ts"], "yp": x["yp"], "n": x["n"], "side": x["side"]})
            out[round(s["ts"])] = tr
    return out


def run_bot(markets, now, tick, mem, equity, trades=None):
    by_id = {m.id: m for m in markets}
    view = {"markets": markets, "by_id": by_id, "trades": trades or {}, "ext": {}, "settled": {}, "ok": True}
    acct = {"mem": mem, "pos": {}, "orders": [], "cash": equity, "watch": []}
    ctx = Context(now=now, tick=tick, bot="P2-XX", pod="P2", cfg=CFG, acct=acct, equity=equity, view=view,
                  history=None, limits={})
    strat = T.IndexTailNoMaker()
    seen = []
    orig = strat.tail

    def rec(ctx_, m, k, sgn, lvl, gap, pts, prev, hold, mt, mn, _o=orig):
        c = _o(ctx_, m, k, sgn, lvl, gap, pts, prev, hold, mt, mn)
        seen.append((m.id, c, lvl, gap, k, sgn, pts))
        return c
    strat.tail = rec
    strat.on_tick(ctx)
    return ctx, seen


def q3(xs):
    xs = sorted(xs)
    if not xs:
        return []
    if len(xs) < 10:
        return [round(x, 3) for x in xs]
    qs = statistics.quantiles(xs, n=10)
    return [round(qs[0], 3), round(statistics.median(xs), 3), round(qs[8], 3)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--equity", type=float, default=5000.0, help="bot equity (rookie: half of a $10k allocation)")
    ap.add_argument("--results", default=os.path.join(ROOT, "pods", "P2", "research", "index_tail_results.json"))
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()
    snaps = load_snaps()
    results = {k: v[0] for k, v in (json.load(open(os.path.join(ROOT, "data", "meta", "settled.json"))) or {}).items()}
    if os.path.exists(a.results):
        results.update({k: float(v) for k, v in json.load(open(a.results)).items() if not k.startswith("_")})
    tk = [json.loads(x) for x in open(os.path.join(ROOT, "data", "ticks.jsonl"))]
    slow = [t["ts"] for t in tk if t["slow"]]
    sgaps = [b - c for c, b in zip(slow, slow[1:]) if b - c < 3600]
    slow_s = statistics.median(sgaps)
    fast_per_slow = statistics.median(collections.Counter(t["n"] for t in tk[-200:]).values())
    print(f"snapshots: {len(snaps)} ({', '.join(sorted({d for d, *_ in snaps}))}); equity ${a.equity:,.0f}; "
          f"slow tick median {slow_s:.0f}s, fast ticks per slow tick {fast_per_slow:.0f}")
    print(f"PARAMS used: {json.dumps({k: P[k] for k in ('y_lo', 'y_hi', 'm', 'haircut', 'min_edge', 'max_spread', 'anchor_spread', 'min_spacings', 'open_et', 'close_et', 'stop_min', 'max_hours', 'max_closes', 'jump_spacings', 'move_frac', 'pull_ticks', 'fade_ticks', 'fade_move', 'qty', 'ttl')})}")

    # ======================================================= A. pre-registered rule, every snapshot
    print("\n== A. pre-registered rule: >= 2 anchor rungs (two-sided, spread <= 4c) AND >= 3 traded tail rungs (bot's tail:"
          " cheap side 3-12c, >= 3 spacings beyond the ladder level on the cheap side, vol > 0) at spread <= 2c, per event")
    print("   snap        ET      sess event                     tau_h  rungs anchors lvl        gap  tails(any sprd) tails<=2c  PASS")
    rule_rows = []
    for date, hm, now, mk in snaps:
        wd, hr = T.eastern(now)
        sess = wd < 5 and P["open_et"] <= hr < P["close_et"]
        for ev, (rows, und, close, gap) in sorted(ladders_of(mk, now).items(), key=lambda x: (x[1][2], x[0])):
            tau = (close - now) / 3600
            if tau <= 0:
                continue
            lvl, pts = T.ladder_level(rows, P["anchor_spread"])
            tails_any = tails2 = 0
            if lvl is not None and gap:
                for k, sgn, m in rows:
                    c = cheap_of(m)
                    if c is None or not (m.vol or 0) > 0 or c[1] < P["y_lo"] - 1e-9:
                        continue
                    above = (sgn > 0) == (c[0] == "Y")
                    dist = (k - lvl) if above else (lvl - k)
                    if dist < P["min_spacings"] * gap:
                        continue
                    tails_any += 1
                    tails2 += m.ya - m.yb <= P["max_spread"] + 1e-9
            ok = len(pts) >= 2 and tails2 >= 3
            elig = sess and P["stop_min"] * 60 <= close - now <= P["max_hours"] * 3600
            rule_rows.append((date, hm, sess, elig, ev, ok, len(pts), tails2))
            if sess or not a.quiet:
                print(f"   {date[5:]} {hm} {et(now)} {'Y' if sess else '-'}    {ev[2:]:<26}{tau:5.2f} {len(rows):5d} {len(pts):6d}  "
                      f"{('%.1f' % lvl) if lvl else 'none':<10} {gap if gap else '-':<4} {tails_any:6d}         {tails2:6d}    {'PASS' if ok else '-'}")
    cash = [r for r in rule_rows if r[2]]
    print(f"   cash-hours event-reads: {len(cash)}, pass: {sum(r[5] for r in cash)} -> "
          f"{sorted({(r[1], r[4][2:]) for r in cash if r[5]})}")
    print(f"   cash-hours reads in the bot's window (15 min..7 h to close): {sum(r[3] for r in cash)}, pass {sum(r[5] for r in cash if r[3])}")
    print(f"   all-hours event-reads: {len(rule_rows)}, pass: {sum(r[5] for r in rule_rows)}")
    per = collections.defaultdict(list)
    for r in cash:
        per[(r[0], r[1], r[4].split("-")[0][2:])].append(r)
    print("   per cash-hours read and index (pass if any close passes; anchors/tails<=2c of the best close):")
    for key, rs in sorted(per.items()):
        best = max(rs, key=lambda r: (r[5], r[7], r[6]))
        print(f"     {key[0][5:]} {key[1]} {key[2]:<13} {'PASS' if any(r[5] for r in rs) else 'fail'}  best {best[4][2:]} "
              f"anchors {best[6]} tails<=2c {best[7]}")

    # ======================================================= B. guards, per snapshot and index (fresh memory)
    print("\n== B1. which filter binds (fresh memory: no carried holds), cash-hours snapshots; per event, rung counts by "
          "first failing test of tail() in code order")
    fresh_quotes = []
    for date, hm, now, mk in snaps:
        wd, hr = T.eastern(now)
        sess = wd < 5 and P["open_et"] <= hr < P["close_et"]
        ctx, seen = run_bot(mk, now, 0, {}, a.equity)
        if not sess:
            assert not seen and not ctx.orders, "bot quoted outside the session"
            continue
        seen_by = {s[0]: s for s in seen}
        und_closes = collections.Counter()
        for ev, (rows, und, close, gap) in sorted(ladders_of(mk, now).items(), key=lambda x: (x[1][2], x[0])):
            tau = close - now
            if tau <= 0:
                continue
            if not (P["stop_min"] * 60 <= tau <= P["max_hours"] * 3600):
                why = "stop_min" if tau < P["stop_min"] * 60 else "max_hours"
                print(f"   {date[5:]} {hm} {ev[2:]:<26} tau {tau / 3600:5.2f}h  event skipped: {why}")
                continue
            lvl, pts = T.ladder_level(rows, P["anchor_spread"])
            if not gap or lvl is None:
                print(f"   {date[5:]} {hm} {ev[2:]:<26} tau {tau / 3600:5.2f}h  event skipped: no ladder level ({len(pts)} anchors)")
                continue
            if und_closes[und] >= P["max_closes"]:
                print(f"   {date[5:]} {hm} {ev[2:]:<26} tau {tau / 3600:5.2f}h  event skipped: max_closes ({P['max_closes']}) for {und}")
                continue
            und_closes[und] += 1
            cnt = collections.Counter()
            for k, sgn, m in rows:
                r = rung_reason(now, m, k, sgn, lvl, gap, pts)
                cnt[r] += 1
                got = seen_by.get(m.id)
                assert got is not None, m.id
                assert (r == "PASS") == bool(got[1]), (m.id, r, got[1])   # classifier == the bot's own tail()
            print(f"   {date[5:]} {hm} {ev[2:]:<26} tau {tau / 3600:5.2f}h  lvl {lvl:.1f} gap {gap:g}: {dict(cnt)}")
        posted = ctx.memory.get("posted") or {}
        for o in ctx.orders:
            fresh_quotes.append((date, hm, now, o, posted))
        print(f"   {date[5:]} {hm} -> {len(ctx.orders)} orders; logs {ctx._logs}")

    # ----------------------------------------------------- B2. level-jump guard
    print("\n== B2. level-jump guard (line 135): pulls the WHOLE index for pull_ticks=%d slow ticks when |dlvl| >= %g x spacing"
          " x sqrt(max(1, dt/120 s))" % (P["pull_ticks"], P["jump_spacings"]))
    hold_lo, hold_hi = (P["pull_ticks"] - 1) * slow_s / 3600, P["pull_ticks"] * slow_s / 3600
    print(f"   wall clock: a hold to tick+{P['pull_ticks']} lasts {hold_lo:.1f}-{hold_hi:.1f} h (ticks advance every {slow_s:.0f}s);"
          f" fade_ticks {P['fade_ticks']} = {(P['fade_ticks'] - 1) * slow_s / 3600:.1f}-{P['fade_ticks'] * slow_s / 3600:.1f} h;"
          f" fill_window {P['fill_window']} = {P['fill_window'] * slow_s / 3600:.1f} h. Cash session = 6.1 h.")
    lv = collections.defaultdict(list)       # event -> [(ts, lvl, gap, sigma_tau, tau)]
    for date, hm, now, mk in snaps:
        wd, hr = T.eastern(now)
        if not (wd < 5 and P["open_et"] <= hr < P["close_et"]):
            continue
        for ev, (rows, und, close, gap) in ladders_of(mk, now).items():
            tau = close - now
            if tau <= 0 or not gap:
                continue
            lvl, pts = T.ladder_level(rows, P["anchor_spread"])
            if lvl is None:
                continue
            g = gauss_fit(pts)
            jack = []
            for i in range(len(pts)):
                sub = pts[:i] + pts[i + 1:]
                for (k0, p0), (k1, p1) in zip(sub, sub[1:]):
                    if p0 >= 0.5 > p1:
                        jack.append(abs(k0 + (k1 - k0) * (p0 - 0.5) / (p0 - p1) - lvl))
                        break
            s2 = g[3] * math.sqrt(120.0 / tau) if g else None          # 2-min sd of the level implied by the ladder
            th = P["jump_spacings"] * gap
            pf = 2 * (1 - norm_cdf(th / s2)) if s2 else None
            n = fast_per_slow
            print(f"   {date[5:]} {hm} {ev[2:]:<26} tau {tau / 3600:4.2f}h lvl {lvl:9.1f} gap {gap:g} anchors {len(pts):3d}"
                  f" | ladder sigma(tau) {g[3] if g else float('nan'):7.1f} -> 2-min sd {s2 if s2 else float('nan'):6.2f}"
                  f" vs threshold {th:g}: P(trigger)/fast tick {pf if pf is not None else float('nan'):.3f},"
                  f" per slow tick {1 - (1 - pf) ** n if pf is not None else float('nan'):.3f}"
                  f" | jackknife |dlvl| max {max(jack) / gap if jack else float('nan'):.2f} sp")
            lv[ev].append((now, lvl, gap, g, tau))
    print("   observed 30-min level moves (same event, consecutive cash-hours snaps), in spacings, vs the guard at that dt:")
    for ev, xs in sorted(lv.items()):
        for (t0, l0, g0, *_), (t1, l1, *_r) in zip(xs, xs[1:]):
            th = P["jump_spacings"] * g0 * math.sqrt(max(1.0, (t1 - t0) / 120.0))
            print(f"     {ev[2:]:<26} {et(t0)}->{et(t1)} dlvl {l1 - l0:+8.1f} ({(l1 - l0) / g0:+6.1f} sp); 30-min threshold "
                  f"{th:.1f} ({th / g0:.1f} sp) {'TRIGGER' if abs(l1 - l0) >= th else 'no'}; as 2-min-equivalent "
                  f"|dlvl|/sqrt(dt/120) = {abs(l1 - l0) / math.sqrt((t1 - t0) / 120) / g0:.2f} sp")

    emp = collections.defaultdict(list)
    for ev, xs in lv.items():
        for (t0, l0, g0, *_), (t1, l1, *_r) in zip(xs, xs[1:]):
            emp[ev.split("-")[0][2:]].append(((l1 - l0) / math.sqrt((t1 - t0) / 120.0), g0))
    print("   per-fast-tick trigger probability p and wall-clock time on the book (Monte Carlo, 20,000 sessions of 182 fast")
    print("   ticks = 09:45-15:50 ET, a slow tick every 15 fast ticks, no check on the first tick of the session, every trigger")
    print("   (also while held) sets hold = tick + pull_ticks; ONE ladder checked per tick: more ladders only add triggers):")
    import random
    rng = random.Random(7)

    def duty(pf, n=20000, nf=182, per=int(fast_per_slow)):
        on, first = 0, []
        for _ in range(n):
            until, f0 = -1, None
            for i in range(nf):
                st_ = i // per
                if i > 0 and rng.random() < pf:
                    until = st_ + P["pull_ticks"]
                    f0 = i if f0 is None else f0
                if st_ >= until:
                    on += 1
            first.append(f0 if f0 is not None else nf)
        return on / (n * nf), statistics.median(first) * 2.0
    sd_real = {}
    for und, pairs in sorted(emp.items()):
        g0 = pairs[0][1]
        sd_emp = math.sqrt(sum(x * x for x, _ in pairs) / len(pairs))
        sd_real[und] = sd_emp
        sd_lad = statistics.median([e[3][3] * math.sqrt(120.0 / e[4]) for evn, xs in lv.items() if evn.split("-")[0][2:] == und
                                    for e in xs if e[3]])
        for name, sd in (("observed 30-min moves", sd_emp), ("ladder-implied sigma", sd_lad)):
            pf = 2 * (1 - norm_cdf(P["jump_spacings"] * g0 / sd))
            d, f = duty(pf)
            print(f"     {und:<13} {name:<22} 2-min sd {sd:6.2f} pts (n={len(pairs) if name[0] == 'o' else 'median'}), threshold "
                  f"{P['jump_spacings'] * g0:g}: p/fast tick {pf:.4f}, P(>=1 per slow tick) {1 - (1 - pf) ** fast_per_slow:.3f};"
                  f" on book {100 * d:5.1f}% of the session ({d * 365:.0f} of 365 min), median first pull {f:.0f} min after open")

    # ----------------------------------------------------- B4. counterfactual: max_closes not counting empty closes
    print("\n== B4. counterfactual (fresh): max_closes 99 (line 171-173 counts every close with a level, even one with no quotable rung)")
    for date, hm, now, mk in snaps:
        wd, hr = T.eastern(now)
        if not (wd < 5 and P["open_et"] <= hr < P["close_et"]):
            continue
        T.IndexTailNoMaker.PARAMS = dict(P, max_closes=99)
        try:
            ctx, _ = run_bot(mk, now, 0, {}, a.equity)
        finally:
            T.IndexTailNoMaker.PARAMS = P
        print(f"   {date[5:]} {hm}: {len(ctx.orders)} orders {dict(collections.Counter(o['inst'].split('-')[0][2:] + '-' + o['inst'].split('-')[2] for o in ctx.orders))}")

    # ----------------------------------------------------- B3. chained run (holds carried, 1 snapshot = 1 slow tick)
    print("\n== B3. chained replay (memory carried, tick += 1 per snapshot, prints from episode steps)")
    chained = []
    for date in sorted({d for d, *_ in snaps}):
        steps = load_steps(date)
        mem, tick = {}, 0
        for d2, hm, now, mk in snaps:
            if d2 != date:
                continue
            tick += 1
            tr = {k: v for k, v in steps.get(round(now), {}).items() if k != "_rec"}
            ctx, seen = run_bot(mk, now, tick, mem, a.equity, tr)
            mem = ctx.memory
            hold = {k: v for k, v in (mem.get("hold") or {}).items()}
            wd, hr = T.eastern(now)
            sess = wd < 5 and P["open_et"] <= hr < P["close_et"]
            if sess or hold:
                print(f"   {date[5:]} {hm} tick {tick}: orders {len(ctx.orders)}, holds {hold}, logs {ctx._logs}")
            for o in ctx.orders:
                chained.append((date, hm, now, o))
    print(f"   chained orders total {len(chained)} vs fresh {len(fresh_quotes)}")

    # ======================================================= C. every quote vs independent value
    print("\n== C. every quote (fresh run). side = token we bid; y = cheap-side price we sell; values are cheap-side probabilities")
    by_snap = {(d, hm): (now, mk) for d, hm, now, mk in snaps}
    order_snaps = [(d, hm) for d, hm, *_ in snaps]
    rows = []
    for date, hm, now, o, posted in fresh_quotes:
        mid = o["inst"][:-2]
        _, mk = by_snap[(date, hm)]
        m = next(x for x in mk if x.id == mid)
        ev = ladders_of(mk, now)[m.event]
        lvl, pts = T.ladder_level(ev[0], P["anchor_spread"])
        k, sgn = T.up_strike(m)
        cheap, y = posted[mid]
        above = (sgn > 0) == (cheap == "Y")
        g = gauss_fit(pts, skip=k)
        if g:
            pa = norm_cdf(g[0] + g[1] * k)
            v_g = pa if above else 1 - pa
        else:
            v_g = None
        v_n = T.tail_interp(pts, k, above)
        sdr = sd_real.get(m.series)
        v_rv = None
        if sdr:
            z = (k - lvl) / (sdr * math.sqrt((m.close - now) / 120.0))
            v_rv = (1 - norm_cdf(z)) if above else norm_cdf(z)
        fair_cheap = o["fair"] if cheap == "Y" else 1 - o["fair"]
        # next snapshot: print evidence + markout
        i = order_snaps.index((date, hm))
        nxt = None
        if i + 1 < len(order_snaps) and order_snaps[i + 1][0] == date:
            nnow, nmk = by_snap[order_snaps[i + 1]]
            nxt = next((x for x in nmk if x.id == mid), None)
        dvol = (nxt.vol or 0) - (m.vol or 0) if nxt else None
        lastc = None if not nxt or nxt.last is None else (nxt.last if cheap == "Y" else 1 - nxt.last)
        printed_at = bool(nxt and dvol and dvol > 1e-9 and lastc is not None and lastc >= y - 1e-9)
        nmid = None
        if nxt and nxt.yb is not None and nxt.ya is not None:
            nmid = (nxt.yb + nxt.ya) / 2 if cheap == "Y" else 1 - (nxt.yb + nxt.ya) / 2
        steps = load_steps(date)
        nts = round(by_snap[order_snaps[i + 1]][0]) if nxt else None
        recorded = bool(nts and mid in steps.get(nts, {}).get("_rec", ()))
        tape = [p for p in (steps.get(nts, {}) if nts else {}).get(mid, [])
                if p["side"] == ("yes" if cheap == "Y" else "no")]
        tape_through = sum(p["n"] for p in tape if (p["yp"] if cheap == "Y" else 1 - p["yp"]) >= y - 1e-9)
        res = results.get(mid)
        cheap_won = None if res is None else (res >= 0.5) == (cheap == "Y")
        rows.append(dict(snap=f"{date[5:]} {hm}", et=et(now), id=mid[2:], side=o["inst"][-1], bid=o["limit"], qty=o["qty"],
                         y=y, fair_cheap=round(fair_cheap, 4), dist_sp=round(((k - lvl) if above else (lvl - k)) / ev[3], 1),
                         tau_h=round((m.close - now) / 3600, 2), v_gauss=None if v_g is None else round(v_g, 4),
                         v_nbr=None if v_n is None else round(v_n, 4),
                         v_realised=None if v_rv is None else round(v_rv, 5), spread=round(m.ya - m.yb, 2), vol=m.vol,
                         last=m.last, q_ahead=(m.yas if cheap == "Y" else m.ybs), dvol_next=dvol, last_next=nxt.last if nxt else None,
                         printed_at_or_through=printed_at, tape_recorded=recorded, tape_next_cheap_buys=sum(p["n"] for p in tape),
                         tape_next_at_through=tape_through, cheap_mid_next=None if nmid is None else round(nmid, 3),
                         markout_next_c=None if nmid is None else round(100 * (y - nmid), 1),
                         result=res, cheap_won=cheap_won))
    for r in rows:
        print("   ", json.dumps(r))
    if rows:
        print(f"   quotes {len(rows)} on {len({r['id'] for r in rows})} markets; by snap {dict(collections.Counter(r['snap'] for r in rows))}")
        gg = [r["y"] - r["v_gauss"] for r in rows if r["v_gauss"] is not None]
        nn = [r["y"] - r["v_nbr"] for r in rows if r["v_nbr"] is not None]
        print(f"   y - gauss value (c) p10/p50/p90 {[round(100 * x, 1) for x in q3(gg)]}; >=10c away: {sum(1 for x in gg if abs(x) >= 0.10)}/{len(gg)}")
        print(f"   y - neighbour value (c) p10/p50/p90 {[round(100 * x, 1) for x in q3(nn)]}; >=10c away: {sum(1 for x in nn if abs(x) >= 0.10)}/{len(nn)}")
        rr = [r["y"] - r["v_realised"] for r in rows if r["v_realised"] is not None]
        print(f"   y - realised-vol normal value (c) p10/p50/p90 {[round(100 * x, 1) for x in q3(rr)]}; >=10c away: "
              f"{sum(1 for x in rr if abs(x) >= 0.10)}/{len(rr)} (2-min sd from B2's observed moves, n<=5: weak)")
        print(f"   y - bot fair (c): {sorted({round(100 * (r['y'] - r['fair_cheap']), 1) for r in rows})} (fair = 0.8 y: circular)")
        print(f"   dist in spacings p10/p50/p90 {q3([r['dist_sp'] for r in rows])}; tau_h {q3([r['tau_h'] for r in rows])}")
        print("\n== D. fills and markouts")
        nx = [r for r in rows if r["dvol_next"] is not None]
        print(f"   quotes with a next snapshot: {len(nx)}; volume rose: {sum(1 for r in nx if r['dvol_next'] > 1e-9)}; "
              f"last print at/through y with volume: {sum(r['printed_at_or_through'] for r in nx)}; "
              f"on the episode tape: {sum(r['tape_recorded'] for r in nx)}, with cheap-side buys at/through y: "
              f"{sum(1 for r in nx if r['tape_next_at_through'] > 0)}")
        print(f"   queue ahead at our price p10/p50/p90 {q3([r['q_ahead'] for r in rows])}; vs next-snap volume added "
              f"{q3([r['dvol_next'] for r in nx])} (maker fill needs prints at our price > 2 x queue, broker 50% rule)")
        mo = [r["markout_next_c"] for r in rows if r["markout_next_c"] is not None]
        print(f"   markout at next snap (y - cheap mid, + = good for us) c: p10/p50/p90 {q3(mo)} n={len(mo)}")
        st = [r for r in rows if r["cheap_won"] is not None]
        fav_pnl = [((0.0 if r["cheap_won"] else 1.0) - r["bid"]) * 100 for r in st]
        print(f"   settlement markout per contract if filled (favourite payout - bid, c): {sorted(round(x, 1) for x in fav_pnl)}")
        print(f"   settled: {len(st)} quotes / {len({r['id'] for r in st})} markets; cheap side finished in the money: "
              f"{sum(r['cheap_won'] for r in st)} ({sorted({r['id'] for r in st if r['cheap_won']})})")
        miss = sorted({r["id"] for r in rows if r["result"] is None})
        print(f"   no result yet for {len(miss)} markets: {miss}")
    else:
        print("   (no quotes)")


if __name__ == "__main__":
    main()
