"""Ladder-fit maker on the gold and WTI daily ladders. m3 replaces m1's realised-vol fair with the ladder's own
self-consistent fit: centre and sigma of P(S>K) by least squares on the nearest event's two-sided mid-zone rungs,
each rung priced leave-one-out, quoted only between anchors, posted only when the edge beats twice the running
held-out error. The perp is a sanity bound on the fitted centre, and quotes are pulled before a perp close and
the Sunday reopen."""
import math

from engine.sdk import Strategy, norm_cdf, norm_ppf


class PerpLadderMaker(Strategy):
    NAME = "Ladder-fit LOO maker m3"
    POD = "P8"
    CADENCE = "slow"
    THESIS = ("Posts post-only YES and NO bids at the best bid on interior rungs of the gold and WTI daily ladders, "
              "priced by the ladder's own fit (centre and sigma by least squares on the other mid-zone rungs of the "
              "nearest close, leave-one-out), and only when that fair beats the bid by twice the running held-out "
              "error and at least 2c; the other side is an impatient taker who crosses a rung that sits off its own "
              "curve. Quotes are pulled before a perp close and the Sunday reopen. Wrong if, after 150 maker fills "
              "or 14 days, the next-tick bid-marked markout against the fit is below zero, realised P&L per filled "
              "contract is negative, or the edge test passes almost never (a ladder priced to the cent leaves no "
              "stale rung to quote).")
    PARAMS = {
        "series": {"KXGOLDD": "KXGOLDPERP", "KXWTI": "KXWTIFUTURE"},
        "excluded": ["KXBRENTD"],        # ladder/perp basis unexplained: never quoted (counted and logged each tick)
        "sanity_bp": {"KXGOLDD": 60.0, "KXWTI": 60.0},   # skip the ladder if the fitted centre is further than this from the perp
        "mid_lo": 0.10, "mid_hi": 0.90,  # two-sided mid-zone rungs that anchor the fit
        "min_anchors": 5,                # fit and leave-one-out need at least this many anchors
        "min_span": 0.30,                # anchors' mids must span at least this much, or sigma is not identified
        "mae_mult": 2.0,                 # post only when edge >= mae_mult x running leave-one-out MAE ...
        "edge_floor": 0.02,              # ... and at least this many dollars per contract
        "mae_alpha": 0.10,               # EMA weight of this tick's interior held-out MAE
        "min_frames": 3,                 # a rung must have been on the board this many slow ticks (anchors older than the rung)
        "adv_cap": 0.04,                 # learned adverse-selection add-on (markout of our own fills), 0 until a fill
        "skew": 0.03,                    # edge added to the held side's threshold at full inventory
        "notional": 300.0,               # dollars per quote
        "rung_cap_usd": 900.0,           # max net inventory per rung
        "series_cap_usd": 2400.0,        # max gross inventory per ladder
        "delta_cap": 40.0,               # dollars of ladder P&L per 1% move in the underlying we are willing to carry
        "rungs": 4,                      # rungs quoted per ladder (nearest the money)
        "p_lo": 0.12, "p_hi": 0.88,
        "max_gap": 0.12,                 # skip a rung whose leave-one-out fair is this far from the mid (model error)
        "stop_min": 45.0,                # stop quoting this many minutes before the ladder close
        "max_hours": 30.0,
        "ttl": 4, "refresh": 3,          # ticks
        "max_eta": 12.0,                 # skip if queue ahead / print flow exceeds this many ticks (when flow is known)
        "pull_s": 2100.0,                # one slow tick plus the fetch window: pull if a close or the reopen falls inside it
        "closed_min": {                  # weekly perp closed windows, minutes from Monday 00:00 UTC (energy: daily break, weekend)
            "KXGOLDD": [],
            "KXWTI": [[1320, 1380], [2760, 2820], [4200, 4260], [5640, 5700], [7080, 10020]]},
        "reopen_min": 10020.0,           # Sunday 23:00 UTC in minutes from Monday 00:00
        "reopen_buf_s": 3600.0,          # no quotes from the reopen until this long after it
    }
    BANDS = {"edge_floor": [0.02, 0.06], "mae_mult": [2.0, 4.0], "notional": [0.0, 600.0], "skew": [0.0, 0.06]}

    # EVOLVE-BLOCK-START
    def ladder_fit(self, pts):
        """Least squares of mids on Phi((c - K) / w) over [(K, mid)]: probit regression start, damped Gauss-Newton."""
        n = len(pts)
        if n < 3:
            return None
        ks = [k for k, _ in pts]
        zs = [norm_ppf(min(0.995, max(0.005, mid))) for _, mid in pts]
        kb, zb = sum(ks) / n, sum(zs) / n
        sxx = sum((k - kb) ** 2 for k in ks)
        if sxx <= 0:
            return None
        b = sum((k - kb) * (z - zb) for k, z in zip(ks, zs)) / sxx
        if b >= 0:
            return None
        w = -1.0 / b
        c = kb + zb * w                       # z = (c - K) / w  ->  c = K + z w at the means

        def sse(cc, ww):
            return sum((mid - norm_cdf((cc - k) / ww)) ** 2 for k, mid in pts)

        cur, lam = sse(c, w), 1e-3
        for _ in range(40):
            a00 = a01 = a11 = g0 = g1 = 0.0
            for k, mid in pts:
                z = (c - k) / w
                f = math.exp(-0.5 * z * z) / 2.5066282746310002
                j0, j1 = f / w, -f * z / w
                r = mid - norm_cdf(z)
                a00 += j0 * j0
                a01 += j0 * j1
                a11 += j1 * j1
                g0 += j0 * r
                g1 += j1 * r
            moved = False
            for _ in range(12):
                d00, d11 = a00 * (1.0 + lam), a11 * (1.0 + lam)
                det = d00 * d11 - a01 * a01
                if det <= 1e-24:
                    lam *= 10.0
                    continue
                dc = (d11 * g0 - a01 * g1) / det
                dw = (-a01 * g0 + d00 * g1) / det
                if w + dw <= 0:
                    lam *= 10.0
                    continue
                s2 = sse(c + dc, w + dw)
                if s2 <= cur:
                    c, w, cur, moved = c + dc, w + dw, s2, True
                    lam = max(lam / 3.0, 1e-9)
                    break
                lam *= 10.0
            if not moved or (abs(dc) < 1e-7 * w and abs(dw) < 1e-7 * w):
                break
        return (c, w) if (w > 0 and math.isfinite(c) and math.isfinite(w)) else None

    def sow(self, t):
        """Seconds since Monday 00:00 UTC (the epoch day 0 is a Thursday)."""
        return ((t // 86400.0 + 3.0) % 7.0) * 86400.0 + (t % 86400.0)

    def hits(self, now, span, wins):
        """True if [now, now + span] overlaps any weekly window [a, b) given in minutes from Monday 00:00 UTC."""
        s0 = self.sow(now)
        for a, b in wins:
            for sh in (-604800.0, 0.0, 604800.0):
                if a * 60.0 + sh <= s0 + span and b * 60.0 + sh > s0:
                    return True
        return False

    def on_tick(self, ctx):
        p, mem = self.p, ctx.memory
        adv = mem.setdefault("adv", {})
        mae = mem.setdefault("mae", {})        # series -> [EMA of interior held-out |mid - fair|, ticks]
        qd = mem.setdefault("q", {})           # tok -> [limit, tick posted]
        qf = mem.setdefault("qf", {})          # tok -> side fair when posted
        pos0 = mem.setdefault("pos0", {})
        flow = mem.setdefault("flow", {})      # market id -> [yes-bid hit ema, no-bid hit ema, obs]
        seen = mem.setdefault("seen", {})      # market id -> slow tick it first appeared
        lim = ctx.limits
        mult = float(lim.get("size_mult") or 1.0) if lim.get("size_mult") is not None else 1.0
        if lim.get("blocked") or mult <= 0:
            return
        cur = {o.inst: o for o in ctx.resting}
        now = ctx.now

        def drop(tok):
            if tok in cur:
                ctx.cancel(cur[tok].id)
                qd.pop(tok, None)

        nex = {}
        live_ids = set()
        for m in ctx.markets:
            if m.series in p.excluded:
                nex[m.series] = nex.get(m.series, 0) + 1
            elif m.series in p.series:
                live_ids.add(m.id)
                seen.setdefault(m.id, ctx.tick)      # first slow tick this rung was on the board (ctx.hist is empty in backtests)
        for k in [k for k in seen if k not in live_ids]:
            del seen[k]
        ctx.log("excl " + (",".join(f"{k}:{v}" for k, v in nex.items()) if nex else "none live"))
        for ser, perp in p.series.items():
            q = ctx.perp(perp)
            ms = [m for m in ctx.markets if m.series == ser and m.yb is not None and m.ya is not None
                  and m.get("strike") and m.close]
            # ---- the schedule: pull everything on this series if the perp is closed or closes / reopens inside one tick
            why = None
            if q is None:
                why = "noperp"
            elif not q.get("open"):
                why = "perpclosed"
            elif self.hits(now, p.pull_s, p.closed_min.get(ser, [])):
                why = "closesoon"
            elif self.hits(now, p.pull_s, [[p.reopen_min, p.reopen_min + p.reopen_buf_s / 60.0]]):
                why = "reopen"
            S = None
            if q is not None:
                S = (q.get("ref") / (q.get("cs") or 1.0)) if q.get("ref") else ctx.perp_mid(perp, und=True)
            F = {"win": 0, "anc": 0, "int": 0, "yng": 0, "gap": 0, "pass": 0, "rank": 0, "blk": 0, "kept": 0, "post": 0}
            ok = [m for m in ms if (m.close - now) > p.stop_min * 60.0]
            ms_q = []
            if ok:
                c0 = min(m.close for m in ok)
                ms_q = [m for m in ok if m.close == c0]
            quotable = bool(ms_q) and (ms_q[0].close - now) <= p.max_hours * 3600.0
            # ---- the ladder's own fit: anchors = two-sided mid-zone rungs of the nearest close, sorted by strike
            anc = []
            if quotable:
                for m in ms_q:
                    s = m.get("strike") or {}
                    mid = (m.yb + m.ya) / 2.0
                    if s.get("type") in ("greater", "greater_or_equal") and s.get("floor") is not None \
                            and p.mid_lo <= mid <= p.mid_hi:
                        anc.append((float(s["floor"]), mid, m))
                anc.sort(key=lambda r: r[0])
            F["win"] = len(anc)
            fit = None
            if len(anc) >= p.min_anchors and abs(anc[0][1] - anc[-1][1]) >= p.min_span:
                fit = self.ladder_fit([(k, mid) for k, mid, _ in anc])
            bp = None
            if fit is not None and not S:
                why = why or "nolevel"            # no perp level to check the fitted centre against: fail closed
                fit = None
            elif fit is not None:
                bp = (fit[0] / S - 1.0) * 1e4
                if abs(bp) > p.sanity_bp.get(ser, 0.0):
                    why = why or "basis"
                    fit = None
            if fit is None and why is None and quotable:
                why = "nofit"
            if fit is not None:
                F["anc"] = len(anc)
            # ---- leave-one-out fair for each interior anchor (not the lowest or highest strike)
            fl, errs = {}, []
            if fit is not None:
                for j in range(1, len(anc) - 1):
                    rest = [(k, mid) for i, (k, mid, _) in enumerate(anc) if i != j]
                    if len(rest) < p.min_anchors - 1 or abs(rest[0][1] - rest[-1][1]) < p.min_span:
                        continue
                    r = self.ladder_fit(rest)
                    if r is None:
                        continue
                    f = min(0.995, max(0.005, norm_cdf((r[0] - anc[j][0]) / r[1])))
                    fl[anc[j][2].id] = f
                    errs.append(abs(f - anc[j][1]))
            F["int"] = len(fl)
            if errs:
                e = mae.setdefault(ser, [None, 0])
                t_mae = sum(errs) / len(errs)
                e[0] = t_mae if e[0] is None else (1.0 - p.mae_alpha) * e[0] + p.mae_alpha * t_mae
                e[1] += 1
            mv = (mae.get(ser) or [None])[0]
            thr0 = max(p.mae_mult * mv, p.edge_floor) if mv is not None else None
            a_margin = min(p.adv_cap, max(0.0, adv.get(ser, 0.0)))
            # net ladder delta in dollars per +1% move of the underlying, from the fitted curve
            dP, D = {}, 0.0
            if fit is not None:
                for k, mid, m in anc:
                    z = (fit[0] - k) / fit[1]
                    dP[m.id] = math.exp(-0.5 * z * z) / 2.5066282746310002 / fit[1] * fit[0] * 0.01
                    D += (ctx.pos(m.token("Y")) - ctx.pos(m.token("N"))) * dP[m.id]
            # adverse-selection markout on last tick's fills (fair change since the quote, our side)
            for m in ms:
                for side in ("Y", "N"):
                    tok = m.token(side)
                    q_now = ctx.pos(tok)
                    if q_now > pos0.get(tok, 0.0) + 1e-9 and tok in qf and m.id in fl:
                        s_ = qf[tok] - (fl[m.id] if side == "Y" else 1.0 - fl[m.id])
                        adv[ser] = 0.8 * adv.get(ser, 0.0) + 0.2 * s_
                    pos0[tok] = q_now
            # ---- candidates: interior, old enough, inside the fair band, no model-error gap; both sides tested
            cand = []
            for k, mid, m in anc:
                f = fl.get(m.id)
                if f is None or not (p.p_lo <= f <= p.p_hi):
                    continue
                if ctx.tick - seen.get(m.id, ctx.tick) < int(p.min_frames) - 1:
                    F["yng"] += 1
                    continue
                if abs(f - mid) > p.max_gap:
                    F["gap"] += 1
                    continue
                sides = []
                for side in ("Y", "N"):
                    bid_m = m.yb if side == "Y" else m.nb
                    if not bid_m or bid_m >= 0.99:
                        continue
                    fs = f if side == "Y" else 1.0 - f
                    edge = fs - ctx.cost_per(m.id, bid_m, True)       # fair minus price, after any maker fee
                    net = ctx.pos(m.token("Y")) - ctx.pos(m.token("N"))
                    held_net = net if side == "Y" else -net
                    cap_q = max(1.0, (p.rung_cap_usd * mult) / max(fs, 0.05))
                    skew = p.skew * max(0.0, min(1.0, held_net / cap_q))
                    add_d = dP.get(m.id, 0.0) * (1.0 if side == "Y" else -1.0)
                    if D * add_d > 0:
                        skew = max(skew, p.skew * min(1.0, abs(D) / p.delta_cap))
                    if thr0 is not None and edge >= thr0 + skew + a_margin:
                        sides.append((side, bid_m, fs, edge, held_net, cap_q, add_d))
                        F["pass"] += 1
                cand.append((abs(f - 0.5), m, f, sides))
            cand.sort(key=lambda r: r[0])
            top = cand[: int(p.rungs)]
            F["rank"] = sum(len(sd) for _, _, _, sd in cand[int(p.rungs):])    # passed, but not among the rungs nearest the money
            keep = {m.id for _, m, _, sd in top if sd}
            if fit is not None:
                ctx.watch(*[m.id for _, m, _, _ in top])
            # ---- exits: taker out where the bid beats our fair for the held side by the same evidence standard
            if why is None and thr0 is not None:
                for k, mid, m in anc:
                    f = fl.get(m.id)
                    if f is None:
                        continue
                    for side, bid in (("Y", m.yb), ("N", m.nb)):
                        tok = m.token(side)
                        q_now = ctx.pos(tok)
                        if q_now > 0 and bid and bid >= (f if side == "Y" else 1.0 - f) + thr0 and (m.close - now) > 600.0:
                            ctx.sell(tok, q_now, fair=f, tag="take profit: bid above ladder fit")
            line = (f"{ser} win{F['win']} anc{F['anc']} int{F['int']} yng{F['yng']} gap{F['gap']} pass{F['pass']} "
                    f"mae{(mv or 0.0) * 100:.2f}c thr{(thr0 or 0.0) * 100:.1f}c")
            if bp is not None:
                line += f" bp{bp:.0f}"
            # ---- pulled: cancel every resting quote on the series and post nothing
            if why is not None or fit is None or thr0 is None:
                for tok in list(cur):
                    mk = ctx.get(tok)
                    if mk is not None and mk.series == ser:
                        drop(tok)
                ctx.log(line + f" rank{F['rank']} blk0 kept0 post0 {why or 'nothr'}")
                continue
            for m in ms_q:
                if m.id not in keep:
                    for side in ("Y", "N"):
                        drop(m.token(side))
            gross = sum(ctx.pos(m.token(sd)) * 0.5 for m in ms_q for sd in ("Y", "N"))   # dollars at risk, ~0.5 per contract
            for _, m, f, sides in top:
                tk = float(m.tick or 0.01)
                fo = flow.setdefault(m.id, [0.0, 0.0, 0])
                pr = ctx.trades(m.id)
                hit_y = sum(t.get("n", 0) for t in pr if t.get("side") == "no")
                hit_n = sum(t.get("n", 0) for t in pr if t.get("side") == "yes")
                if pr or fo[2]:
                    fo[0] = 0.7 * fo[0] + 0.3 * hit_y
                    fo[1] = 0.7 * fo[1] + 0.3 * hit_n
                    fo[2] = min(fo[2] + 1, 50)
                live = {sd[0]: sd for sd in sides}
                for side in ("Y", "N"):
                    tok = m.token(side)
                    if side not in live:
                        drop(tok)
                        continue
                    _, px, fs, edge, held_net, cap_q, add_d = live[side]
                    other = "N" if side == "Y" else "Y"
                    held_other = ctx.pos(m.token(other))
                    if (D * add_d > 0 and abs(D) >= p.delta_cap) or held_net >= cap_q or gross >= p.series_cap_usd * mult:
                        drop(tok)
                        F["blk"] += 1                 # passed the edge test, stopped by the delta or inventory cap
                        continue
                    lv = ctx.book(m.id).get("yes" if side == "Y" else "no", [])
                    ahead = sum(s for pxl, s in lv if pxl >= px - 1e-9)
                    rate = fo[0] if side == "Y" else fo[1]
                    if fo[2] >= 3 and rate > 0 and ahead / rate > p.max_eta:
                        drop(tok)
                        F["blk"] += 1                 # passed the edge test, queue ahead too long for the observed flow
                        continue
                    qty = int(max(1.0, p.notional * mult / max(px, 0.05)))
                    prev = qd.get(tok)
                    if held_other > 0:
                        # unwind the opposite token: selling it at 1 - px is the same quote
                        sell_px = round(1.0 - px, 4)
                        otok = m.token(other)
                        if otok in cur and prev and prev[0] == sell_px and ctx.tick - prev[1] < p.refresh:
                            F["kept"] += 1
                            continue
                        drop(otok)
                        ctx.sell(otok, min(held_other, qty), limit=sell_px, post_only=True, ttl=int(p.ttl),
                                 fair=f, tag="maker exit")
                        qd[tok] = [sell_px, ctx.tick]
                        F["post"] += 1
                        continue
                    if tok in cur and prev and abs(prev[0] - px) < 1e-9 and ctx.tick - prev[1] < p.refresh:
                        F["kept"] += 1
                        continue
                    drop(tok)
                    ctx.buy(tok, qty, fair=f, limit=px, post_only=True, ttl=int(p.ttl), tag="maker bid")
                    qd[tok] = [px, ctx.tick]
                    qf[tok] = fs
                    F["post"] += 1
            ctx.log(line + f" rank{F['rank']} blk{F['blk']} kept{F['kept']} post{F['post']}")
    # EVOLVE-BLOCK-END
