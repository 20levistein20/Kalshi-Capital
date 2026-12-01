"""Execution for FORECASTER bots (P7 Events mainly).

A forecaster bot is an Opus agent with a beat. During its pod's shifts it researches its markets and
writes forecasts/<BOT>.json:
    {"asof": unix_s, "forecasts": [{"id": "K:<ticker>", "p": 0.37, "conf": 0.7,
                                     "expires": unix_s, "why": "...", "src": ["url", ...]}]}
This fixed engine is the only part that trades, identically for every forecaster, so the scoreboard
compares forecasting skill and nothing else. Forecast hygiene (lessons KA-014, TimeSeek):
  * every forecast expires 6 h after `asof` at the latest: an expired view stops buying and is HELD (early
    exits lost money in Prediction Arena); a fresh forecast is needed to buy again, and exits come only from a
    fresh forecast that no longer sees an edge, or that flips;
  * it buys toward the target ONCE per forecast (a fresh `asof` is needed to buy again);
  * it never adds into an adverse move (the engine also blocks averaging down 10c without a refresh);
  * it skips near-resolution and strong-consensus markets, where LLM forecasters are weakest;
  * fee-aware fractional Kelly; per-subject caps are enforced by the risk gate.
"""
from __future__ import annotations

from fund import risk as R

from .sdk import Strategy, kelly_binary


class ForecastTrader(Strategy):
    NAME = "Forecast trader"
    POD = ""
    THESIS = ("Trades an Opus forecaster's probabilities against the market, fractional Kelly net of fees, once per "
              "forecast. Wrong if the forecaster's Brier score is not better than the market's at forecast time.")
    PARAMS = {
        "kelly_mult": 0.25,
        "min_edge": 0.05,          # required edge per contract after fees, at conf = 1
        "max_stake_frac": 0.05,    # of bot equity per market (the gate's limits still apply)
        "max_new_per_tick": 4,
        "exit_edge": -0.01,
        "min_conf": 0.3,
        "min_hours_left": 24,      # never chase near-resolution prices
        "consensus_band": 0.08,    # skip markets priced below 8c or above 92c (strong consensus)
    }

    def on_tick(self, ctx):
        fc = ctx.forecast or {}
        asof = float(fc.get("asof") or 0)
        ttl = R.FORECAST_TTL_HOURS * 3600.0
        live = {}
        for it in fc.get("forecasts") or []:
            try:
                p = float(it.get("p"))
            except (TypeError, ValueError):
                continue
            if not (0.0 < p < 1.0) or not isinstance(it.get("id"), str):
                continue
            exp = min(float(it.get("expires") or asof + ttl), asof + ttl)
            if ctx.now <= exp:
                live[it["id"]] = dict(it, p=p, expires=exp)
        done = ctx.memory.setdefault("bought", {})
        for k in [k for k, v in done.items() if v != asof]:
            del done[k]
        # ---- exits first: expired or no longer an edge
        for tok, pos in ctx.positions.items():
            mid, side = tok[:-2], tok[-1]
            m = ctx.get(mid)
            if m is None or m.bid(side) is None:
                continue
            it = live.get(mid)
            if it is None:
                continue                                   # expired: hold, never add (no fresh view, no action)
            ps = it["p"] if side == "Y" else 1.0 - it["p"]
            bid = m.bid(side)
            if ps - bid < self.p.exit_edge:
                ctx.sell(tok, pos.q, tag="edge gone")
        # ---- entries: once per forecast
        ranked = []
        for mid, it in live.items():
            if done.get(mid) == asof:
                continue
            m = ctx.get(mid)
            end = (m.exp or m.close) if m is not None else None   # when the outcome is known (awards close much later)
            if m is None or end is None or (end - ctx.now) / 3600.0 < self.p.min_hours_left:
                continue
            mid_px = m.mid
            if mid_px is None or mid_px < self.p.consensus_band or mid_px > 1 - self.p.consensus_band:
                continue
            conf = max(0.0, min(1.0, float(it.get("conf", 0.6) or 0.6)))
            if conf < self.p.min_conf:
                continue
            for side, ps in (("Y", it["p"]), ("N", 1.0 - it["p"])):
                ask = m.ask(side)
                if ask is None or ask <= 0.02 or ask >= 0.98:
                    continue
                cost = ctx.cost_per(mid, ask)
                edge = ps - cost
                if edge >= self.p.min_edge / max(conf, 0.3):
                    ranked.append((edge * conf, mid, side, ps, cost, ask, conf, it["p"]))
        ranked.sort(reverse=True)
        opened = 0
        for _, mid, side, ps, cost, ask, conf, p in ranked:
            if opened >= self.p.max_new_per_tick:
                break
            tok = f"{mid}:{side}"
            other = f"{mid}:{'N' if side == 'Y' else 'Y'}"
            if ctx.pos(other) > 0:
                ctx.sell(other, ctx.pos(other), tag="view flipped")
                continue
            f = kelly_binary(ps, cost) * self.p.kelly_mult * conf
            want = int(min(max(0.0, f), self.p.max_stake_frac) * ctx.equity / cost)
            add = want - int(ctx.pos(tok))
            if add >= 1:
                ctx.orders.append({"inst": tok, "side": "buy", "qty": add, "limit": ask, "post_only": False,
                                   "tag": "forecast", "fair": p, "fair_ts": asof})
                done[mid] = asof
                opened += 1
