"""P3 Ranges - CRYPTOVOL-003: stale thin-bracket quotes after a Coinbase spot jump, lifted as taker and
priced off the KXBTCD/KXETHD sibling. Shadow first: it measures whether such quotes exist at our
latency, and goes live only when its own measurement says they do.

Trigger (per underlying, between two consecutive fast ticks): |Coinbase move| >= max(0.16% of spot,
2.5 x the 2-minute sigma from the bot's own recent spot samples). Staleness: the bracket's best quote
on the side we would take (price AND size) is identical to the previous frame. Fair: the sibling
thresholds of the same instant, fair = mid(T_lo) - mid(T_hi), only when both sibling spreads are <= 2c
(otherwise the sibling may be the stale one). Qualifying event: fair - ask - taker fee >= 3c (YES), or
the mirror for NO.
Shadow gate (the idea's pre-declared test, measured in ctx.memory): after 4 days (inside the locked
5-day idle rule), live only if the last 7 days held >= 10 qualifying events AND in >= 50% of them a stale
quote was still displayed at the next fast tick (i.e. we could really have filled). An event is one
underlying on one tick, however many brackets went stale after that jump; persistence is counted the
same way. Otherwise it keeps measuring and never trades.
Bolt-on to CRYPTOVOL-001: capacity is the stale size; several brackets lifted after one jump are one
bet on spot, sized as one subject.
Idea: research/ideas/CRYPTOVOL-003.md.
"""
import bisect
import math

from engine.sdk import Strategy

FEEDS = {"BTC": "coinbase_btc", "ETH": "coinbase_eth"}


def spot_of(ctx, und, max_age):
    feed = ctx.ext.get(FEEDS.get(und, "")) or {}
    try:
        px = float(((feed.get("data") or {}).get("price")))
    except (TypeError, ValueError):
        return None, None
    ts = feed.get("ts")
    ts = ctx.now if ts is None else float(ts)
    if px <= 0 or ctx.now - ts > max_age:
        return None, None
    return px, ts


def sigma_rate(samples):
    """Variance of log returns per second from [[ts, px], ...] (None if too few)."""
    acc, span = 0.0, 0.0
    for (t0, a), (t1, b) in zip(samples, samples[1:]):
        if t1 > t0 and a > 0 and b > 0:
            acc += math.log(b / a) ** 2
            span += t1 - t0
    return acc / span if span > 0 and len(samples) >= 6 else None


class StaleBracketPickoff(Strategy):
    NAME = "Stale bracket pickoff"
    POD = "P3"
    CADENCE = "fast"
    THESIS = ("CRYPTOVOL-003. When BTC/ETH spot jumps between two fast ticks, the deep KXBTCD/KXETHD threshold ladder "
              "reprices but some resting orders on thin KXBTC/KXETH brackets do not. Our counterparty is the set-and-forget "
              "bracket order (manual traders, static ladders) that no fast maker defends; we lift it only when its quote is "
              "unchanged frame to frame and the sibling-implied fair clears the taker fee plus 3c. The bot shadows first and "
              "trades only if its own count (4-day shadow) finds such jumps and they persist to the next tick. Wrong if the shadow "
              "finds fewer than 10 events a week or most vanish within one tick (shelve), or live after 50 fills the mean "
              "edge versus the later sibling mid is below +1c per contract, or net P&L is below zero after 21 days.")

    # EVOLVE-BLOCK-START
    PARAMS = {
        "bracket_series": ["KXBTC", "KXETH"],
        "threshold_series": ["KXBTCD", "KXETHD"],
        "jump_rel": 0.0016,            # ~$150 on BTC at $95k; same relative size for ETH
        "jump_k": 2.5,                 # x the 2-minute sigma from our own spot samples
        "max_gap_s": 420,              # only compare consecutive fast ticks
        "spot_max_age": 300,
        "n_samples": 61,
        "sib_max_spread": 0.02,
        "tol_frac": 0.05,
        "near_widths": 5,
        "net_min": 0.03,               # per contract after the taker fee
        "need_same_size": True,
        "min_minutes": 6, "max_hours": 30,
        "qty": 20, "mkt_frac": 0.3, "subj_frac": 0.2,
        "shadow_days": 4, "min_events_wk": 10, "min_persist": 0.5,
        "events_per_und": 2,           # nearest closes only (hourly events: the next one or two)
        "per_event": 8,                # brackets nearest spot tracked per event
    }

    def on_tick(self, ctx):
        p = self.p
        mem = ctx.memory
        mem.setdefault("t0", ctx.now)
        jumps = self.spot_jumps(ctx, mem)
        quotes_old = mem.get("q") or {}
        self.persistence(ctx, mem)
        evs = [t for t in mem.get("evs", []) if t > ctx.now - 7 * 86400]
        pers = mem.get("pers", [0, 0])
        live = (ctx.now - mem["t0"] >= p.shadow_days * 86400 and len(evs) >= p.min_events_wk
                and pers[0] > 0 and pers[1] / pers[0] >= p.min_persist)
        ladders, brackets = self.collect(ctx)
        quotes_new, chk, watch = {}, {}, []
        cap_m = p.mkt_frac * float(ctx.limits.market_loss or 0.0)
        cap_s = p.subj_frac * float(ctx.limits.subject_loss or 0.0)
        used = {}
        counted = set()                                             # one event per underlying per tick
        keys, per_und = [], {}
        for key in sorted(brackets, key=lambda k: (k[1], k[0])):
            if per_und.get(key[0], 0) < p.events_per_und:
                keys.append(key)
                per_und[key[0]] = per_und.get(key[0], 0) + 1
        for key in keys:
            ladder = ladders.get(key)
            spot = (mem.get("spot", {}).get(key[0]) or [[0, None]])[-1][1]
            if not ladder or spot is None:
                continue
            floors = [r[0] for r in ladder]
            near = []
            for b in brackets[key]:
                lo, hi = float(b.strike["floor"]), float(b.strike["cap"])
                if hi > lo and abs((lo + hi) / 2.0 - spot) <= p.near_widths * (hi - lo):
                    near.append((abs((lo + hi) / 2.0 - spot), b.id, b, lo, hi))
            near.sort(key=lambda r: (r[0], r[1]))
            for _, bid, b, lo, hi in near[: p.per_event]:
                cur = [b.ya, b.yas, b.na, b.nas]
                quotes_new[bid] = cur
                watch.append(bid)
                prev = quotes_old.get(bid)
                if not jumps.get(key[0]) or prev is None:
                    continue
                tol = p.tol_frac * (hi - lo)
                L, H = self.sibling(ladder, floors, lo, tol), self.sibling(ladder, floors, hi, tol)
                if L is None or H is None or L.id == H.id or not self.tight(L) or not self.tight(H):
                    continue
                fair = min(1.0, max(0.0, (L.yb + L.ya) / 2.0 - (H.yb + H.ya) / 2.0))
                for side, i, fs in (("Y", 0, fair), ("N", 2, 1.0 - fair)):
                    ask, size = cur[i], cur[i + 1]
                    if ask is None or not size or not (0.02 <= ask <= 0.98):
                        continue
                    if prev[i] != ask or (p.need_same_size and prev[i + 1] != size):
                        continue                                    # quote moved: not stale
                    if fs - ctx.cost_per(bid, ask) < p.net_min:
                        continue
                    if key[0] not in counted:
                        evs.append(ctx.now)
                        counted.add(key[0])
                    chk.setdefault(key[0], []).append([bid, i, ask, size])
                    ctx.log(f"stale {bid} {side} ask {ask} fair {fs:.3f}{' LIVE' if live else ' shadow'}")
                    if live and not ctx.limits.blocked:
                        subj = ctx.subject(b)
                        q = int(min(p.qty, math.floor(0.5 * size), (cap_m) / ask,
                                    max(0.0, cap_s - used.get(subj, 0.0)) / ask))
                        if q >= 1:
                            ctx.buy(b.token(side), q, fair=round(fair, 4), limit=ask, tag="pickoff")
                            used[subj] = used.get(subj, 0.0) + q * ask
                    break
        mem["q"] = quotes_new
        mem["chk"] = chk
        mem["evs"] = evs[-200:]
        if watch:
            ctx.watch(*watch[:20])

    def spot_jumps(self, ctx, mem):
        """Record Coinbase spot samples; {und: True} where this tick's move is a jump."""
        p = self.p
        hist = mem.setdefault("spot", {})
        out = {}
        for und in sorted(FEEDS):
            px, ts = spot_of(ctx, und, p.spot_max_age)
            if px is None:
                continue
            s = hist.setdefault(und, [])
            if s and ts <= s[-1][0]:
                continue                                            # feed not refreshed since last tick
            if s and ts - s[-1][0] <= p.max_gap_s:
                var = sigma_rate(s)
                thr = p.jump_rel
                if var is not None:
                    thr = max(thr, p.jump_k * math.sqrt(var * (ts - s[-1][0])))
                out[und] = abs(math.log(px / s[-1][1])) >= thr
            s.append([ts, px])
            del s[: -p.n_samples]
        return out

    def persistence(self, ctx, mem):
        """Was a stale quote from last tick's jump still displayed now? (the shadow's 'could we have
        filled'). One count per underlying-jump, not per bracket, so one jump cannot dominate the ratio."""
        pers = mem.setdefault("pers", [0, 0])
        chk = mem.get("chk") or {}
        for und in sorted(chk):
            rows = chk[und] if isinstance(chk[und], list) else []
            pers[0] += 1
            for row in rows:
                if not isinstance(row, list) or len(row) != 4:
                    continue
                bid, i, ask, size = row
                m = ctx.get(bid)
                if m is not None and m.close and m.close > ctx.now:
                    cur = [m.ya, m.yas, m.na, m.nas]
                    if cur[i] == ask and (not self.p.need_same_size or cur[i + 1] == size):
                        pers[1] += 1
                        break

    def collect(self, ctx):
        p = self.p
        bset, tset = set(p.bracket_series), set(p.threshold_series)
        lo_t, hi_t = ctx.now + 60.0 * p.min_minutes, ctx.now + 3600.0 * p.max_hours
        ths, brs = {}, {}
        for m in ctx.markets:
            s = m.get("series")
            if s not in bset and s not in tset:
                continue
            st, c = m.get("strike"), m.get("close")
            if not st or not m.get("und") or c is None or not (lo_t <= c <= hi_t):
                continue
            typ, fl, cp = st.get("type"), st.get("floor"), st.get("cap")
            if s in tset and typ in ("greater", "greater_or_equal") and fl is not None:
                ths.setdefault((m.get("und"), c), []).append((float(fl), m.get("id"), m))
            elif s in bset and typ == "between" and fl is not None and cp is not None:
                brs.setdefault((m.get("und"), c), []).append(m)
        for lad in ths.values():
            lad.sort(key=lambda r: (r[0], r[1]))
        return ths, brs

    @staticmethod
    def sibling(ladder, floors, x, tol):
        i = bisect.bisect_left(floors, x - tol)
        best = None
        while i < len(ladder) and floors[i] <= x + tol:
            if best is None or abs(floors[i] - x) < abs(best[0] - x):
                best = ladder[i]
            i += 1
        return None if best is None else best[2]

    def tight(self, m):
        return m.yb is not None and m.ya is not None and m.ya - m.yb <= self.p.sib_max_spread + 1e-9
    # EVOLVE-BLOCK-END
