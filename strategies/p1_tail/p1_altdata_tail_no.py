"""P1 Tail - LONGSHOT-001's mechanism on a new, disjoint subject set: maker NO on the 3-12c tail rungs of
Kalshi's monthly Carbon Arc alt-data ladders (app downloads KX<APP>APP, foot traffic KX<BRAND>FT, category
download/visit indices KX<CATEGORY>ARRAY).

Each ladder is "will <metric> for <month> be above K?" for one app, one chain or one category: dozens of
unrelated subjects that settle once a month (~the 8th), all in Kalshi's Financials category, where
Burgi/Deng/Whelan find a significant favourite-longshot slope (buyers of <=10c contracts lose >60% on
average). Fans and lottery-minded takers lift the far rungs ("ChatGPT downloads above 600", "Starbucks
traffic above 110"); we rest post-only NO bids at the best NO bid (one tick better only behind a deep
queue on a wide book), so we only trade when such a taker lifts the YES ask, and hold to Kalshi's result.

Fair (P(YES)) = y * (1 - flb_m), y the YES price we sell at, minus nothing else: the edge must clear the
maker fee (none on these series today; cost_per prices it if that changes) plus a 0.5c haircut.

Guards
* Exact series list (no prefix: KXLOWFT is not KXLOW, KXOPENAILEADLEFT is not foot traffic); when Kalshi's
  rules text is known it must name Carbon Arc, otherwise the market is skipped.
* Ladder coherence: a rung is quoted only if no rung further out in the same event is priced above it
  (P(above K) must fall with K); an incoherent ladder is a stale or broken book, not an edge.
* Late flow is informed (the month is over before the value is recorded, and data vendors see it):
  no new quotes and every quote pulled within no_new_h of the market's close (the recording time; live
  ladders close at 23:59 ET on the 7th and settle about a week later), and only when settlement (exp,
  else close) is within max_days.
* Adverse flow: heavy YES prints or a 3c rise in a rung we quote freezes that release for freeze_h.
* Sizing: one release (event) is one subject, its rungs one bet, sized on the exact worst case
  (nested NO rungs all lose together) with resting bids counted; <= mkt_frac per rung.

Distinct from the rest of the fund: P1 p1_fav_maker may buy the 75-87c favourite side of these ladders
(a rung whose YES is 13-25c), never a 3-12c rung; p1_bucket_tail_no skips the finance category; P5 trades
macro releases only (KXGASARRAY is left out so gas stays P5's); P7 and P8 makers quote exact series lists
that contain none of these.
"""
from engine.sdk import Strategy, worst_loss

APPS = ["KXAIAPPARRAY", "KXCARTAPP", "KXCLAUDEAPP", "KXDASHAPP", "KXDISNEYAPP", "KXDKNGAPP", "KXESPNAPP",
        "KXFACEBOOKAPP", "KXFANDUELAPP", "KXGEMINIAPP", "KXGPTAPP", "KXGROKAPP", "KXGRUBHUBAPP", "KXHULUAPP",
        "KXINSTAGRAMAPP", "KXLYFTAPP", "KXMAXAPP", "KXNFLXAPP", "KXPARAMOUNTAPP", "KXPEACOCKAPP", "KXTWITTERAPP",
        "KXUBERAPP", "KXUBEREAPP", "KXWHATSAPPAPP"]
TRAFFIC = ["KXAMCFT", "KXBJFT", "KXBKFT", "KXBROSFT", "KXCANESFT", "KXCAVAFT", "KXCFILFT", "KXCMGFT", "KXCNKFT",
           "KXCOSTFT", "KXCULVERSFT", "KXDDSFT", "KXDGFT", "KXDLTRFT", "KXDPZFT", "KXFIVEFT", "KXFIVEGUYSFT", "KXHDFT",
           "KXINNOUTFT", "KXKFCFT", "KXLOWFT", "KXMCDFT", "KXNORDSTROMFT", "KXPOPEYESFT", "KXREGALFT", "KXSBUXFT",
           "KXSGFT", "KXSHAKFT", "KXTGTFT", "KXWMTFT", "KXYUMPHFT", "KXYUMTBFT"]
INDICES = ["KXBEERARRAY", "KXBIGBOXARRAY", "KXCELEBTTSARRAY", "KXCOFFEEARRAY", "KXDELIVARRAY", "KXENERGYARRAY",
           "KXFASTARRAY", "KXNICOTINEARRAY", "KXRIDEARRAY", "KXSODAARRAY", "KXSTREAMARRAY", "KXTEENARRAY"]


def threshold(m):
    """Strike K of an 'above K' rung, None for anything else."""
    s = m.strike or {}
    if s.get("type") in ("greater", "greater_or_equal") and s.get("cap") is None:
        try:
            return float(s.get("floor"))
        except (TypeError, ValueError):
            return None
    return None


class AltDataTailNo(Strategy):
    NAME = "Alt-data ladder tail NO"
    POD = "P1"
    CADENCE = "slow"
    THESIS = ("Kalshi's monthly Carbon Arc alt-data ladders (app downloads, foot traffic, category indices) are "
              "Financials markets, where the favourite-longshot slope is significant (BDW: buyers at <=10c lose >60%). "
              "Fans and lottery-minded takers lift the far 'above K' rungs; we sit on the other side with post-only "
              "NO bids on 3-12c rungs of coherent ladders, off the book in the last day before the release. Wrong "
              "if, after >=300 settled fills over >=40 releases, realised YES frequency is at or above our mean "
              "fill YES price (z<0), or cumulative net P&L < -3% of capital.")
    # EVOLVE-BLOCK-START
    PARAMS = {
        "series": sorted(APPS + TRAFFIC + INDICES),
        "lo": 0.03, "hi": 0.12,            # YES price we sell at
        "flb_m": 0.25,                     # planning overpricing of the tail (fraction of price)
        "haircut": 0.005, "min_edge": 0.004,
        "deep_queue": 300,                 # step one tick inside only behind a queue this deep
        "no_new_h": 24.0,                  # hours before exp/close: pull everything, post nothing
        "max_days": 16.0,                  # live: close on the 7th, expected expiration ~the 15th
        "mkt_frac": 0.005, "subj_frac": 0.015,
        "min_qty": 5, "max_qty": 200, "ttl": 4, "max_new": 10,
        "fade_move": 0.03, "fade_n": 300, "freeze_h": 12.0,
    }

    def committed(self, ctx, subj, mid):
        """Exact worst-case loss already committed on the subject and on one market (resting bids count)."""
        on_s, on_m = [], []
        for tok, pos in sorted(ctx.positions.items()):
            leg = (pos.mm or {}, tok[-1], pos.q, pos.q * pos.avg + (pos.fee or 0.0))
            on_s += [leg] if pos.subj == subj else []
            on_m += [leg] if (pos.mm or {}).get("id") == mid else []
        for o in ctx.resting:
            if o.side != "buy":
                continue
            leg = (o.mm or {}, o.inst[-1], o.qty, o.qty * o.limit + (o.fee_est or 0.0))
            on_s += [leg] if o.subj == subj else []
            on_m += [leg] if (o.mm or {}).get("id") == mid else []
        return (worst_loss(on_s) if on_s else 0.0), (worst_loss(on_m) if on_m else 0.0)

    def no_bid(self, m):
        """NO bid we post (join, or one tick inside behind a deep queue on a wide book) or None."""
        if m.ya is None:
            return None
        tick = m.tick or 0.01
        q = m.nb if m.nb is not None else round(1.0 - m.ya, 4)
        if (m.nbs or 0) > self.p.deep_queue and m.yb is not None and m.ya - m.yb >= 2 * tick - 1e-9:
            q = round(q + tick, 4)
        if m.na is not None and q >= m.na - 1e-9:
            return None                                   # would cross: post-only refuses
        return q

    def on_tick(self, ctx):
        p, now, mem = self.p, ctx.now, ctx.memory
        frz = {k: v for k, v in (mem.get("frz") or {}).items() if v > now}
        ref = mem.get("ref") or {}
        scope = set(p.series)
        events = {}
        for m in ctx.markets:
            if m.series in scope and not m.und and threshold(m) is not None:
                events.setdefault(m.event, []).append(m)
        # ---- adverse flow on rungs we quote: off the release for freeze_h
        for o in ctx.resting:
            m = ctx.get(o.inst)
            if m is None or o.side != "buy":
                continue
            flow = sum(t.get("n", 0) for t in ctx.trades(m.id) if t.get("side") == "yes")
            r = ref.get(m.id)
            if flow >= p.fade_n or (r is not None and m.mid is not None and m.mid - r >= p.fade_move):
                frz[o.subj] = now + p.freeze_h * 3600.0
                ctx.log(f"fade {o.subj}: YES flow {flow:.0f}")
        # ---- candidates
        want = {}
        for ev in sorted(k for k in events if k):
            rungs = sorted(events[ev], key=lambda x: (threshold(x), x.id))
            res = rungs[0].exp or rungs[0].close          # settlement (live: a week after close)
            stop = min(t for t in (rungs[0].close, res) if t is not None) if res is not None else None
            if stop is None or stop - now < p.no_new_h * 3600.0 or res - now > p.max_days * 86400.0:
                continue                                  # the value is recorded at close: last day is informed
            text = ctx.rules(rungs[0].id) or ""
            if text and "CARBON ARC" not in text.upper():
                continue
            subj = ctx.subject(rungs[0])
            if subj in frz:
                continue
            for i, m in enumerate(rungs):
                q = self.no_bid(m)
                if q is None:
                    continue
                y = round(1.0 - q, 4)
                if not (p.lo <= y <= p.hi):
                    continue
                outer = [x.mid for x in rungs[i + 1:] if x.mid is not None]
                if m.mid is None or any(x > m.mid + 1e-9 for x in outer):
                    continue                                  # P(above K) must fall with K
                fair = y * (1.0 - p.flb_m)
                edge = (1.0 - fair) - ctx.cost_per(m.id, q, maker=True) - p.haircut
                if edge >= p.min_edge:
                    want[m.token("N")] = (edge, m, q, fair, subj)
        # ---- keep resting bids that still match, cancel the rest
        live = set()
        for o in ctx.resting:
            if o.side != "buy":
                continue
            w = want.get(o.inst)
            if w is None or abs(w[2] - o.limit) > 1e-6:
                ctx.cancel(o.id)
            else:
                live.add(o.inst)
        lim = ctx.limits
        if lim.blocked:
            mem["frz"], mem["ref"] = frz, {k: v for k, v in ref.items() if ctx.get(k) is not None}
            return
        cap_m = min(p.mkt_frac * ctx.equity, lim.market_loss if lim.market_loss is not None else 1e9)
        cap_s = min(p.subj_frac * ctx.equity, lim.subject_loss if lim.subject_loss is not None else 1e9)
        added, n_new = {}, 0
        for tok, (edge, m, q, fair, subj) in sorted(want.items(), key=lambda kv: (-kv[1][0], kv[0])):
            if tok in live or n_new >= p.max_new:
                continue
            on_s, on_m = self.committed(ctx, subj, m.id)
            unit = ctx.cost_per(m.id, q, maker=True)          # all-in cost per contract (price + fee)
            room = min(cap_s - on_s - added.get(subj, 0.0), cap_m - on_m)
            qty = min(int(p.max_qty), int(max(0.0, room) / max(unit, 1e-9)))
            if qty < p.min_qty:
                continue
            ctx.buy(tok, qty, fair, limit=q, post_only=True, ttl=int(p.ttl), tag="alt-data tail NO")
            added[subj] = added.get(subj, 0.0) + qty * unit
            ref[m.id] = m.mid
            n_new += 1
        mem["frz"] = frz
        mem["ref"] = {k: v for k, v in ref.items() if ctx.get(k) is not None}
    # EVOLVE-BLOCK-END
