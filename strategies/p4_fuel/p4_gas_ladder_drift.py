"""AAA regular gasoline: the live ladder sets today's level, the desk's calibrated pass-through sets the drift.

The nearest-closing daily ladder already prices the AAA level (its 0.5 crossing, interpolated between rung mids). This
bot does not forecast that level. It carries it forward to every LATER daily or weekly event with the calibrated
partial-adjustment of retail toward lagged RBOB (index, not book mid) plus a long-window margin, and trades the
later ladder only where its own crossing sits off that centre by more than fee, half spread and the margin's
uncertainty. Settled rungs (watched ones only) become AAA prints that cross-check the margin; they never gate entry."""
import bisect
import datetime
import math
import re
from engine.sdk import Strategy, norm_cdf, norm_ppf

# EVOLVE-BLOCK-START
GAS_ID = re.compile(r"^(?:K:)?(KXAAAGAS[DW])-(\d{2})([A-Z]{3})(\d{2})\d*-T?(\d+(?:\.\d+)?)$")
MONTHS = "JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC"
DAILY, WEEKLY, WHOLESALE = "KXAAAGASD", "KXAAAGASW", "KXRBOBFUTURE"
EPOCH_DAY = datetime.date(1970, 1, 1).toordinal()
STAGE = ("no_bars", "no_anchor", "margin_off", "no_events_beyond", "no_cross", "close_soon", "shift_small",
         "gap_too_big", "held", "blocked", "edge_small", "no_size", "sized_ok")


def parse_id(mid):
    """(series, day number, strike) of a live D/W rung id, or None. The '-T' before the strike is optional."""
    mt = GAS_ID.match(mid or "")
    if mt is None:
        return None
    k = MONTHS.find(mt.group(3))
    if k < 0 or k % 3:
        return None
    try:
        day = datetime.date(2000 + int(mt.group(2)), k // 3 + 1, int(mt.group(4))).toordinal()
    except ValueError:
        return None
    return mt.group(1), day, float(mt.group(5))


def day_ts(day):
    return float((day - EPOCH_DAY) * 86400)


def rung_value(m):
    """YES value of a rung: mid when two-sided; the bid when only a bid >= 0.5 is posted; else unusable."""
    if m.yb is not None and m.ya is not None:
        return 0.5 * (m.yb + m.ya)
    if m.yb is not None and m.yb >= 0.5:
        return m.yb
    return None


def probit(p):
    return norm_ppf(min(0.99, max(0.01, p)))


def crossing(rows):
    """0.5 crossing of an event's YES curve (rows = [(strike, value|None, market)] by strike), probit-linear
    between the last rung at or above 0.5 and the next one, which must be adjacent in the FULL list."""
    for i, (kb, vb, mb) in enumerate(rows):
        if vb is None or vb >= 0.5:
            continue
        ka, va, ma = rows[i - 1] if i else (None, None, None)
        if va is None or va < 0.5:
            return None
        za, zb = probit(va), probit(vb)
        spreads = [m.ya - m.yb for m in (ma, mb) if m.yb is not None and m.ya is not None]
        return {"x": ka + (kb - ka) * za / (za - zb), "a": i - 1, "b": i, "dens": 0.3989423 * (za - zb) / (kb - ka),
                "hs": 0.5 * sum(spreads) / len(spreads) if spreads else 0.01}
    return None


def survival(rows):
    """K -> P(YES) from the usable rungs: probit-linear between rungs, flat beyond the ends, monotone."""
    ks, zs = [], []
    for k, v, _m in rows:
        if v is not None:
            ks.append(k)
            zs.append(min(probit(v), zs[-1]) if zs else probit(v))

    def f(x):
        if x <= ks[0]:
            return norm_cdf(zs[0])
        if x >= ks[-1]:
            return norm_cdf(zs[-1])
        j = bisect.bisect_right(ks, x)
        w = (x - ks[j - 1]) / (ks[j] - ks[j - 1])
        return norm_cdf(zs[j - 1] + w * (zs[j] - zs[j - 1]))
    return f


def wholesale_curve(ctx):
    """([ts], [$/gal]) ascending: hourly candle closes up to the first engine bar, then the engine's 30-min `ref`
    (the index, never the book mid), then the live ref. Candles are what carries a 6-day lag on a young store."""
    bars = ctx.perp_hist(WHOLESALE, field="ref", res="bars", und=True)
    t0 = bars[0][0] if bars else None
    pts = [(t, v) for t, v in ctx.perp_hist(WHOLESALE, res="hourly", und=True) if t0 is None or t < t0] + list(bars)
    q = ctx.perp(WHOLESALE)
    if q and q.ref and (not pts or ctx.now > pts[-1][0]):
        pts.append((ctx.now, q.ref / (q.cs or 1.0)))
    pts.sort()
    return [t for t, _v in pts], [v for _t, v in pts], len(bars)


def level_at(curve, ts):
    """Last value at or before ts (forward fill over closed weekends); None before the first point."""
    j = bisect.bisect_right(curve[0], ts) - 1
    return curve[1][j] if j >= 0 else None


def carry_forward(level, d0, d1, curve, p, margin):
    """Retail from day d0 to day d1: daily partial adjustment toward RBOB(day - lag) + margin, faster up than down.
    Returns (centre, sensitivity of the centre to the margin) or None if the lagged wholesale is not on file."""
    a, keep = level, 1.0
    for day in range(d0 + 1, d1 + 1):
        w = level_at(curve, day_ts(day) - p.lag_days * 86400.0)
        if w is None:
            return None
        tgt = w + margin
        k = p.k_up if tgt > a else p.k_down
        a += k * (tgt - a)
        keep *= 1.0 - k
    return a, 1.0 - keep


def fold_prints(settled, store):
    """Bracket each settled date from watched rungs (highest paid, lowest unpaid); keep the tightest, 45 dates."""
    seen = {}
    for mid, pay in settled.items():
        r = parse_id(mid)
        if r is not None:
            lo, hi = seen.get(r[1], (None, None))
            if pay is not None and float(pay) >= 0.5:
                lo = r[2] if lo is None else max(lo, r[2])
            else:
                hi = r[2] if hi is None else min(hi, r[2])
            seen[r[1]] = (lo, hi)
    for day, (lo, hi) in seen.items():
        old = store.get(str(day))
        if lo is not None and hi is not None and hi > lo and (old is None or hi - lo < old[1] - old[0]):
            store[str(day)] = [lo, hi]
    for key in sorted(store, key=int)[:-45]:
        del store[key]


def margin_view(store, curve, p):
    """(margin used, median margin seen on prints or None, n prints with wholesale on file). The prior is shrunk
    with weight prior_w (about 26 weeks of daily prints), so a short run of prints barely moves it."""
    obs = []
    for key, (lo, hi) in store.items():
        w = level_at(curve, day_ts(int(key)) - p.lag_days * 86400.0)
        if w is not None:
            obs.append(0.5 * (lo + hi) - w)
    obs.sort()
    n = len(obs)
    if not n:
        return p.margin, None, 0
    med = obs[n // 2] if n % 2 else 0.5 * (obs[n // 2 - 1] + obs[n // 2])
    return (n * med + p.prior_w * p.margin) / (n + p.prior_w), med, n


class GasLadderDrift(Strategy):
    NAME = "AAA gas ladder drift"
    POD = "P4"
    CADENCE = "slow"
    THESIS = ("The nearest-closing daily AAA ladder already prices today's retail level; later daily and weekly "
              "ladders are bought by retail-anchored traders who extend that level flat, while pump prices keep "
              "closing the gap to lagged RBOB plus a long-run margin (about 2% a day down, 5% up). We read the "
              "level off the live ladder, carry it to each later event with the calibrated speeds and lag, and "
              "trade only where that centre differs from the later ladder's own 0.5 crossing by more than fee, "
              "half spread and the margin's uncertainty. Wrong if, after 30 settled trades, realised edge at fill "
              "is below +1c per contract, net P&L is negative after fees, or the margin seen on prints sits more "
              "than 0.3 from the prior for 10 days.")
    PARAMS = {"lag_days": 6.0, "margin": 0.75, "k_up": 0.05, "k_down": 0.022, "prior_w": 120.0, "margin_sd": 0.10,
              "margin_z": 1.0, "trust": 0.5, "margin_tol": 0.30, "min_obs": 3, "min_shift": 0.005, "interp": 0.0015,
              "max_gap": 0.04, "max_days": 10, "min_close_h": 6.0, "fair_cap": 0.15, "edge_min": 0.04,
              "px_lo": 0.10, "px_hi": 0.90, "max_spread": 0.05, "max_rungs": 2, "notional": 150.0,
              "book_frac": 0.10, "ev_cap": 6, "watch_max": 16, "max_bar_age_h": 6.0}
    BANDS = {"lag_days": [4.0, 7.0], "margin": [0.65, 1.0], "margin_z": [0.5, 2.5], "trust": [0.25, 1.0],
             "max_gap": [0.025, 0.06], "edge_min": [0.03, 0.10], "fair_cap": [0.08, 0.25], "notional": [0.0, 400.0]}

    def open_events(self, ctx, mem):
        """{event: {ser, day, close, rows}} for open D/W ladders; every skipped id is counted, never silent."""
        evs, seen, bad = {}, 0, 0
        for m in ctx.markets:
            if m.series not in (DAILY, WEEKLY):
                continue
            seen += 1
            r = parse_id(m.id)
            if r is None or r[0] != m.series or not m.close:
                bad += 1
                continue
            e = evs.setdefault(m.event, {"ser": m.series, "day": r[1], "close": m.close, "ms": []})
            e["ms"].append(m)
        for e in evs.values():
            e["rows"] = [(k, v, m) for k, v, m in sorted(
                ((float(m.strike["floor"]), rung_value(m), m) for m in e["ms"]
                 if (m.strike or {}).get("floor") is not None and m.strike.get("type") in ("greater", "greater_or_equal")),
                key=lambda r: r[0])]
        mem["ids"] = [seen, bad]
        return evs

    def plan_watch(self, ctx, mem, evs):
        """Watch the full-list rungs a-1, a, b, b+1 around the 0.5 crossing of the nearest-closing D and W event. An event
        keeps its newest crossing ids first (ev_cap in all) until its results are in or 2 days after close; open events
        are watched before closed-unresolved ones; an id is re-added only if the engine's 20-slot list pushed it out."""
        need = mem.setdefault("need", {})
        for ser in (DAILY, WEEKLY):
            cand = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == ser)
            cx = crossing(evs[cand[0][1]]["rows"]) if cand else None
            if cx is not None:
                e = evs[cand[0][1]]
                ent = need.setdefault(cand[0][1], {"ids": [], "close": e["close"]})
                cur = [e["rows"][j][2].id for j in (cx["a"] - 1, cx["a"], cx["b"], cx["b"] + 1) if 0 <= j < len(e["rows"])]
                ent["ids"] = (cur + [i for i in ent["ids"] if i not in cur])[:int(self.p.ev_cap)]
        for ev in list(need):
            ent = need[ev]
            if ctx.now > ent["close"] + 2 * 86400.0 or (ctx.now > ent["close"] and all(i in ctx.settled for i in ent["ids"])):
                del need[ev]
        order = sorted((need[ev]["close"], ev) for ev in need if ev in evs) + sorted(
            ((-need[ev]["close"], ev) for ev in need if ev not in evs))
        want = []
        for _t, ev in order:
            want += [i for i in need[ev]["ids"] if i not in want]
        want = want[:int(self.p.watch_max)]
        mirror = mem.setdefault("wat", [])
        add = [i for i in want if i not in mirror]
        if add:
            ctx.watch(*add)
            mirror.extend(add)
            del mirror[:-20]
        mem["want"] = len(want)
        return len(mirror)

    def candidates(self, ctx, e, shift):
        """Rungs on the side of the shift whose fair clears ask plus fee by edge_min: [(edge, m, ask, fair, depth)]. The fair moves
        the market's own curve by trust x shift (the model is trusted for half the gap, not all of it) and is capped at
        fair_cap from the rung's mid."""
        p, f, up, c = self.p, survival(e["rows"]), shift > 0, []
        for k, v, m in e["rows"]:
            ask, bid = (m.ya, m.yb) if up else (m.na, m.nb)
            if v is None or ask is None or bid is None or not (p.px_lo <= ask <= p.px_hi) or ask - bid > p.max_spread:
                continue
            fair = min(v + p.fair_cap, max(v - p.fair_cap, f(k - p.trust * shift)))
            edge = (fair if up else 1.0 - fair) - ctx.cost_per(m.id, ask)
            if edge >= p.edge_min:
                c.append((edge, m, ask, fair, (m.yas if up else m.ybs) or 0.0))
        return sorted(c, key=lambda r: -r[0])

    def place(self, ctx, c, up):
        """Buy the best max_rungs of ONE ladder (one subject) inside the book cap, subject room and displayed depth."""
        p, lim = self.p, ctx.limits
        if not c:
            return "edge_small"
        c = c[:int(p.max_rungs)]
        mult = lim.size_mult if lim.size_mult is not None else 1.0
        spent = sum(q.q * (q.avg or 0.0) for q in ctx.positions.values() if str(q.subj).startswith("U:AAAGAS@"))
        room = min(p.book_frac * ctx.equity - spent, (lim.subject_loss or 1e9) * 0.5, ctx.cash * 0.9)
        budget = min(p.notional * mult, room)
        sent = 0
        for edge, m, ask, fair, depth in c:
            cost = ctx.cost_per(m.id, ask)
            qty = int(min(budget / len(c), (lim.market_loss or 1e9) * 0.8, 0.5 * depth * cost) / cost)
            if qty >= 1:
                ctx.buy(m.token("Y" if up else "N"), qty, fair=fair, limit=ask, tag="gas drift")
                sent += 1
        return "sized_ok" if sent else "no_size"

    def judge(self, ctx, mem, evs, anchor, curve, margin):
        p, out = self.p, {}
        held = {}
        for tok, q in ctx.positions.items():
            if q.q > 0:
                held.setdefault(q.subj, []).append(tok)
        for ev, e in sorted(evs.items(), key=lambda kv: kv[1]["close"]):
            if e["day"] <= anchor["day"] or e["day"] - anchor["day"] > p.max_days:
                continue
            cx = crossing(e["rows"])
            if cx is None:
                out[ev] = "no_cross"
                continue
            res = carry_forward(anchor["x"], anchor["day"], e["day"], curve, p, margin)
            if res is None:
                out[ev] = "no_bars"
                continue
            mu, sens = res
            shift = mu - cx["x"]
            fee = ctx.fee(e["rows"][cx["b"]][2].id, 0.5, 100) / 100.0
            need = max(p.min_shift, (fee + cx["hs"]) / cx["dens"] + p.margin_z * p.margin_sd * sens + p.interp)
            cand = self.candidates(ctx, e, shift)
            mem["last"][ev[-10:]] = [round(mu, 4), round(cx["x"], 4), round(shift, 4), round(need, 4), len(cand),
                                     e["day"] - anchor["day"]]
            mine = held.get(ctx.subject(e["rows"][0][2]), [])
            if mine and (shift <= -need) == any(t.endswith(":Y") for t in mine) and abs(shift) >= need:
                for t in mine:
                    ctx.close(t, tag="thesis flipped")
            if e["close"] - ctx.now < p.min_close_h * 3600.0:
                out[ev] = "close_soon"
            elif abs(shift) < need:
                out[ev] = "shift_small"
            elif abs(shift) > p.max_gap:
                out[ev] = "gap_too_big"
            elif mine:
                out[ev] = "held"
            elif ctx.limits.blocked:
                out[ev] = "blocked"
            else:
                out[ev] = self.place(ctx, cand, shift > 0)
        return out

    def on_tick(self, ctx):
        mem, p = ctx.memory, self.p
        mem["last"] = {}
        evs = self.open_events(ctx, mem)
        nwat = self.plan_watch(ctx, mem, evs)
        store = mem.setdefault("prt", {})
        fold_prints(ctx.settled, store)
        curve = wholesale_curve(ctx)
        gate, per_ev = "no_bars", {}
        margin, med, nobs = margin_view(store, curve, p)
        anchor = None
        if curve[0] and ctx.now - curve[0][-1] <= p.max_bar_age_h * 3600.0:
            gate = "no_anchor"
            dly = sorted((e["close"], ev) for ev, e in evs.items() if e["ser"] == DAILY and e["close"] > ctx.now)
            cx = crossing(evs[dly[0][1]]["rows"]) if dly else None
            why = mem.setdefault("why", {})
            if cx is None:
                k = "no_open_daily" if not dly else "daily_no_crossing"
                why[k] = why.get(k, 0) + 1
            if cx is not None:
                anchor = {"x": cx["x"], "day": evs[dly[0][1]]["day"]}
                gate = "margin_off"
                if nobs < p.min_obs or abs(med - p.margin) <= p.margin_tol:
                    per_ev = self.judge(ctx, mem, evs, anchor, curve, margin)
                    gate = max(per_ev.values(), key=STAGE.index) if per_ev else "no_events_beyond"
        fn = mem.setdefault("fn", {})
        fn[gate] = fn.get(gate, 0) + 1
        efn = mem.setdefault("efn", {})
        for g in per_ev.values():
            efn[g] = efn.get(g, 0) + 1
        mem["cnt"] = {"watched": nwat, "prints": len(store), "obs": nobs, "ids": mem["ids"], "bars": curve[2],
                      "gate": gate, "rbob": [len(curve[0]), round(curve[1][-1], 4) if curve[1] else None],
                      "anchor": None if anchor is None else round(anchor["x"], 4),
                      "margin": round(margin, 4), "ev": per_ev}
        ctx.log(f"gas {gate} anchor {mem['cnt']['anchor']} wat {nwat} prints {len(store)} obs {nobs} m {margin:.3f}")
        for ev, g in list(per_ev.items())[:4]:
            ctx.log(f"  {ev[-10:]} {g} {mem['last'].get(ev[-10:], '')}")
# EVOLVE-BLOCK-END
