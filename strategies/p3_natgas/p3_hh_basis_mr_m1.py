"""Henry Hub perp basis reversion, m1: price the basis cleanly (open bars only, funding as the engine charges it).

Parent: fade the perp's premium or discount to its reference index when it is wider than its own rolling
centre by more than round-trip costs plus expected funding; close on convergence; flat before the weekend.

m1 changes ONE thing: how the basis is priced. The two edits below are one fix, because the basis estimate and
its carry cost were found wrong in one finding (the live trade's post-mortem) and share one cause: the bot read
the engine's bar history as if every bar were a market observation.
  (a) The centre and the standard deviation are built from OPEN bars only. `perp_hist(res='bars')` keeps
      appending bars while the book is closed, with the quote frozen at the last open one and the open flag
      dropped, so a weekend of identical rows (basis constant, sd zero) filled nearly half of the 96-bar window,
      dragged the centre toward the closed-book constant and shrank the sd, and every reading right after the
      reopen looked like a large z. The open flag is not exposed, so a bar is dropped when its (mid, ref,
      spread) row is identical to its neighbour's (a frozen quote carries no information, whatever the flag
      says); 96 OPEN bars are then taken from a deeper raw window so the weekend does not empty the sample, and
      `min_bars` now counts OPEN bars. Entry also needs the perp open and the last two bars live.
  (b) Funding is priced as the paper engine charges it: at each 8-hour instant the position pays
      position x price x rate, where rate is the published rate or else the premium of mid over the reference
      (zero inside a 1 bp deadband, capped), longs paying a positive rate and shorts a negative one. Expected
      funding = the number of instants inside max_hold_h x the CURRENT premium in the paying direction, never
      credited. It replaces the flat 2 bp, which was about an order of magnitude too low on a discounted perp.
Entry gate: dev_bps >= round-trip cost + that funding + margin. Not changed: the hedge (it is still an
unhedged bet on the gas level), exits, sizing, HDD tilt and the weekend flat rule.
"""
import datetime
import math

from engine.sdk import Strategy, mean, stdev


class HHBasisMRM1(Strategy):
    NAME = "HH basis MR m1 (open bars, funding)"
    POD = "P3"
    CADENCE = "slow"
    THESIS = ("The Henry Hub perp drifts to a premium or discount to its reference index when one-sided flow "
              "takes the thin book; funding and arbitrageurs pull it back, and the other side is that "
              "impatient taker flow paying the spread. m1 prices the basis cleanly as one fix: the centre and "
              "sd come from open bars only (closed-book bars repeat a frozen quote) and the carry is the "
              "funding the engine charges, the premium per 8 h instant over the planned hold, never credited. "
              "Wrong if, after 40 round trips, net P&L after fees and funding is negative, or if on open bars "
              "the basis half-life exceeds 3 days, or if it enters fewer than once a week (no edge to show).")
    PARAMS = {"n": 96, "n_raw": 480, "z_in": 1.5, "z_out": 0.4, "z_stop": 4.0, "margin_bps": 8.0,
              "fund_dead_bps": 1.0, "fund_cap_bps": 200.0, "notional": 2500.0, "max_hold_h": 36.0,
              "hdd_tilt": 1.5, "hdd_days": 5, "fri_open_cut": 16.0, "fri_flat": 19.5, "min_bars": 24,
              "bar_s": 1800.0}
    BANDS = {"z_in": [1.0, 3.0], "margin_bps": [3.0, 25.0], "notional": [0.0, 4000.0]}

    # EVOLVE-BLOCK-START
    def hdd_anomaly(self, ctx):
        """Forecast HDD per day (NYC and Chicago, next hdd_days) vs its slow trailing mean. 0 if no data."""
        vals = []
        for key in ("nws_nyc", "nws_chi"):
            try:
                per = ((ctx.ext.get(key) or {}).get("data") or {}).get("properties", {}).get("periods") or []
                n = int(self.p.hdd_days * 24)
                tot, cnt = 0.0, 0
                for r in per[:n]:
                    t = r.get("temperature")
                    if t is None:
                        continue
                    if str(r.get("temperatureUnit", "F")).upper() == "C":
                        t = t * 1.8 + 32.0
                    tot += max(0.0, 65.0 - float(t)) / 24.0
                    cnt += 1
                if cnt >= 48:
                    vals.append(tot / (cnt / 24.0))
            except (AttributeError, TypeError, ValueError):
                continue
        if not vals:
            return 0.0
        x = sum(vals) / len(vals)
        ema = ctx.memory.get("hdd_ema")
        ema = x if ema is None else ema + (x - ema) / 336.0
        ctx.memory["hdd_ema"] = ema
        return (x - ema) / max(ema, 3.0)

    def open_basis(self, ctx, tkr):
        """(basis values of the last n OPEN bars, last two raw bars are live). A bar whose (mid, ref, spread)
        row equals a neighbour's is a frozen quote (closed book or stale) and is dropped, the whole run."""
        raw = ctx.perp_hist(tkr, "basis", res="bars", n=self.p.n_raw)
        mid = dict(ctx.perp_hist(tkr, "mid", res="bars", n=self.p.n_raw))
        ref = dict(ctx.perp_hist(tkr, "ref", res="bars", n=self.p.n_raw))
        spr = dict(ctx.perp_hist(tkr, "spread", res="bars", n=self.p.n_raw))
        keys = [(mid.get(t), ref.get(t), spr.get(t)) for t, _ in raw]
        frozen = [False] * len(raw)
        for i in range(1, len(raw)):
            if keys[i] == keys[i - 1]:
                frozen[i] = frozen[i - 1] = True
        vals = [v for (t, v), f in zip(raw, frozen) if not f and v is not None]
        live2 = (len(raw) >= 3 and not frozen[-1] and not frozen[-2]
                 and ctx.now - raw[-1][0] <= self.p.bar_s)
        return vals[-int(self.p.n):], live2

    def funding_instants(self, now, hold_h):
        """Number of 8 h funding instants in (now, now + hold_h]: 0, 8, 16 US Eastern = 05, 13, 21 UTC in
        winter and 04, 12, 20 UTC in summer (US DST: second Sunday of March 07 UTC to first Sunday of November 06 UTC)."""
        d = datetime.datetime.fromtimestamp(now, datetime.timezone.utc)

        def nth_sunday(month, k):
            first = datetime.datetime(d.year, month, 1, tzinfo=datetime.timezone.utc)
            return first + datetime.timedelta(days=(6 - first.weekday()) % 7 + 7 * (k - 1))
        start = nth_sunday(3, 2).replace(hour=7)
        end = nth_sunday(11, 1).replace(hour=6)
        phase = 4.0 if start <= d < end else 5.0
        step = 8.0 * 3600.0
        first_t = (math.floor((now - phase * 3600.0) / step) + 1) * step + phase * 3600.0
        last_t = now + hold_h * 3600.0
        return 0 if first_t > last_t else int((last_t - first_t) // step) + 1

    def funding_bps(self, ctx, q, prem, side):
        """Expected funding paid over max_hold_h in bps of price, never credited. side +1 long, -1 short."""
        cap = self.p.fund_cap_bps / 1e4
        if q.fr is not None:
            rate = float(q.fr)
        elif abs(prem) <= self.p.fund_dead_bps / 1e4:
            rate = 0.0
        else:
            rate = prem
        rate = max(-cap, min(cap, rate))
        pay = max(0.0, side * rate)                   # the position pays when side x rate > 0
        return self.funding_instants(ctx.now, self.p.max_hold_h) * pay * 1e4

    def on_tick(self, ctx):
        tkr = "KXHHGASFUTURE"
        q = ctx.perp(tkr)
        if not q or not q.open or not q.ref or not q.bid or not q.ask:
            return
        mid = (q.bid + q.ask) / 2.0
        b_now = (mid - q.ref) / q.ref
        hist, live2 = self.open_basis(ctx, tkr)
        pos = ctx.perp_pos(tkr)
        anom = self.hdd_anomaly(ctx)
        d = ctx.now / 86400.0
        wd, hr = int(d + 3) % 7, (ctx.now % 86400.0) / 3600.0      # Monday=0 ... Friday=4
        late_fri = (wd == 4 and hr >= self.p.fri_flat) or wd >= 5
        if len(hist) < self.p.min_bars:
            if pos and late_fri:
                ctx.perp_close(tkr, tag="weekend flat")
            return
        c, sd = mean(hist), stdev(hist)
        if sd <= 0:
            return
        z = (b_now - c) / sd
        fair = q.ref * (1.0 + c)                      # perp price where the basis sits at its centre
        mem = ctx.memory
        if pos:
            held_h = (ctx.now - mem.get("t_in", ctx.now)) / 3600.0
            side = 1 if pos > 0 else -1
            zs = z * side                              # >0: basis rich in the direction of our position
            if late_fri:
                why = "weekend flat"
            elif zs >= -self.p.z_out:
                why = "converged"
            elif zs <= -self.p.z_stop:
                why = "stop"
            elif held_h > self.p.max_hold_h:
                why = "time stop"
            else:
                return
            ctx.perp_close(tkr, tag=why)
            return
        if late_fri or (wd == 4 and hr >= self.p.fri_open_cut) or abs(z) < self.p.z_in:
            return
        if not live2:                                  # perp open and the last two bars live, or no entry
            return
        cost = ctx.perp_cost_bps(tkr)
        if cost is None:
            return
        dev_bps = abs(b_now - c) * 1e4
        side = -1 if z > 0 else 1                      # premium -> short, discount -> long
        fund_cost = self.funding_bps(ctx, q, b_now, side)
        if dev_bps < cost + fund_cost + self.p.margin_bps:
            return
        mult = max(0.0, min(1.5, 1.0 + side * self.p.hdd_tilt * anom))
        size = self.p.notional * mult * (ctx.limits.size_mult or 1.0)
        size = min(size, max(0.0, ctx.free_cash) * 0.9)
        px = q.ask if side > 0 else q.bid
        qty = round(size / px, 2)
        if qty < 0.01:
            return
        mem["t_in"] = ctx.now
        ctx.perp_order(tkr, side * qty, fair=fair, limit=None,
                       tag=f"z={z:.1f} dev={dev_bps:.0f}bp fund={fund_cost:.0f}bp hdd={anom:+.2f}")
    # EVOLVE-BLOCK-END
