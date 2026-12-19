"""Pre-trade risk gate (§5.3). The broker asks it how much of a buy may go through; violations are
rejected. Everything here is mechanical and identical for every bot.

Limits on a NEW buy (worst-case loss = what the book loses if everything settles against you):
  per market   pod's worst-case loss in that market        <= 0.5% x pod capital
  per subject  pod's worst-case loss on that subject       <= min(1.5% x capital, 0.30 x room)
  fund-wide    all pods' worst-case loss on that subject   <= 3% x fund AUM
room = dollars left before the pod's next ladder line (Red line while Green/Amber, Black line while
Red or on probation), so sizes shrink automatically near a line. Resting buy orders count as filled.
Amber pods trade at half size. A frozen bot (bot ladder -10%) or a bot that still owes capital back
opens nothing. HALT stops every new order. No averaging down: a bot may not add to a subject that has
moved 10c or more against it unless its fair for that subject was refreshed after the move.

Perps (max_perp): the same three limits, with worst-case loss measured by stress (engine/perps.py):
  per market   the pod's net position in that perp x its idiosyncratic shock  <= 0.5% x pod capital
  per subject  the pod's perps in one group (CRUDE, NATGAS, ...) under the worst +-group/+-idio
               combination                                                   <= min(1.5% x capital, 0.30 x room)
  fund-wide    every pod's perps in that group, same stress                  <= 3% x fund AUM
A trade that lowers the stress loss is always allowed (hedges and closes are never blocked by size).
"""
from __future__ import annotations

import math

from engine import perps as PERP
from engine.fees import fee as calc_fee
from engine.model import split_token

from . import risk as R
from .subjects import subject_key, worst_loss


def market_meta(m):
    """The compact market description kept on every position and resting order."""
    out = {"id": m["id"], "event": m.get("event"), "close": m.get("close")}
    for k in ("strike", "mx", "und", "series"):
        if m.get(k) is not None:
            out[k] = m[k]
    return out


class Gate:
    def __init__(self, cfg, now, accounts, pods, aum, halt=False):
        self.cfg = cfg
        self.now = now
        self.accounts = accounts        # bot id -> account (all active bots, every pod)
        self.pods = pods                # pod id -> {"capital", "room", "size_mult", "open": bool}
        self.aum = float(aum)
        self.halt = bool(halt)

    # ---------------------------------------------------------------- legs
    def _legs(self, subj=None, market=None, pod=None):
        legs = []
        for a in self.accounts.values():
            if pod is not None and a.get("pod") != pod:
                continue
            for tok, p in a["pos"].items():
                if p["q"] <= 0:
                    continue
                if subj is not None and p.get("subj") != subj:
                    continue
                if market is not None and p["mm"]["id"] != market:
                    continue
                legs.append((p["mm"], split_token(tok)[1], p["q"], p["q"] * p["avg"] + p.get("fee", 0.0)))
            for o in a["orders"]:
                if o["side"] != "buy":
                    continue
                if subj is not None and o.get("subj") != subj:
                    continue
                if market is not None and o["mm"]["id"] != market:
                    continue
                legs.append((o["mm"], split_token(o["inst"])[1], o["qty"], o["qty"] * o["limit"] + o.get("fee_est", 0.0)))
        return legs

    # ---------------------------------------------------------------- checks
    def blocked(self, acct):
        """Reason this bot may open nothing right now, or None."""
        if self.halt:
            return "HALT: fund-wide stop on new orders"
        pod = self.pods.get(acct.get("pod")) or {}
        if not pod.get("open", True):
            return "pod closed"
        if acct.get("frozen_until", 0) > self.now:
            return "bot frozen after a 10% loss (24 h)"
        if acct.get("owed", 0) > 1e-6:
            return "bot owes capital back to its pod"
        if pod.get("owed", 0) > 1e-6:
            return "pod is returning capital to the reserve"
        return None

    def average_down_blocked(self, acct, subj):
        s = (acct.get("subj") or {}).get(subj) or {}
        adv = s.get("adv_ts")
        return bool(adv) and not (s.get("fair_ts") or 0) > adv

    def max_buy(self, acct, m, side, px, qty, maker=False):
        """(allowed qty, reason). qty already reflects the strategy's request."""
        why = self.blocked(acct)
        if why:
            return 0, why
        subj = subject_key(m)
        if self.average_down_blocked(acct, subj):
            return 0, f"no averaging down on {subj}: price moved 10c+ against you since your last fair"
        pod_id = acct.get("pod")
        pod = self.pods.get(pod_id) or {}
        cap = float(pod.get("capital") or 0.0)
        room = float(pod.get("room") or 0.0)
        qty = math.floor(qty * float(pod.get("size_mult", 1.0)) + 1e-9)
        if qty < 1:
            return 0, "size below one contract after the Amber half-size rule"
        lim_mkt = R.MAX_MARKET_LOSS_FRAC * cap
        lim_subj = min(R.MAX_SUBJECT_LOSS_FRAC * cap, R.SUBJECT_ROOM_FRAC * max(0.0, room))
        lim_fund = R.FUND_SUBJECT_LOSS_FRAC * self.aum
        mm = market_meta(m)
        base_mkt = self._legs(market=m["id"], pod=pod_id)
        base_subj = self._legs(subj=subj, pod=pod_id)
        base_fund = self._legs(subj=subj)

        def ok(q):
            c = q * px + calc_fee(self.cfg, m, px, q, maker)
            leg = (mm, side, q, c)
            return (worst_loss(base_mkt + [leg]) <= lim_mkt + 1e-9
                    and worst_loss(base_subj + [leg]) <= lim_subj + 1e-9
                    and worst_loss(base_fund + [leg]) <= lim_fund + 1e-9)

        if ok(qty):
            return qty, None
        lo, hi = 0, qty
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if ok(mid):
                lo = mid
            else:
                hi = mid
        if lo < 1:
            w_m, w_s = worst_loss(base_mkt), worst_loss(base_subj)
            return 0, (f"sizing: market {w_m:.0f}/{lim_mkt:.0f}, subject {w_s:.0f}/{lim_subj:.0f} "
                       f"(room {room:.0f}), fund subject cap {lim_fund:.0f}")
        return lo, None

    # ---------------------------------------------------------------- perps
    def _perp_legs(self, grp, pod=None, ticker=None):
        legs = []
        for a in self.accounts.values():
            if pod is not None and a.get("pod") != pod:
                continue
            for t, p in (a.get("perp") or {}).items():
                if ticker is not None and t != ticker:
                    continue
                if grp is not None and PERP.stress_params(self.cfg, t)[0] != grp:
                    continue
                legs.append((t, p["q"], p.get("mk") or p["avg"]))
        return legs

    def max_perp(self, acct, ticker, dq, px, minq=0.01):
        """(allowed |qty| of the signed increase dq at price px, reason)."""
        why = self.blocked(acct)
        if why:
            return 0.0, why
        pod_id = acct.get("pod")
        pod = self.pods.get(pod_id) or {}
        cap = float(pod.get("capital") or 0.0)
        room = float(pod.get("room") or 0.0)
        sgn = 1.0 if dq > 0 else -1.0
        qty = math.floor(abs(dq) * float(pod.get("size_mult", 1.0)) / minq + 1e-9) * minq
        if qty < minq:
            return 0.0, "size below the minimum after the Amber half-size rule"
        grp = PERP.stress_params(self.cfg, ticker)[0]
        lim_mkt = R.MAX_MARKET_LOSS_FRAC * cap
        lim_subj = min(R.MAX_SUBJECT_LOSS_FRAC * cap, R.SUBJECT_ROOM_FRAC * max(0.0, room))
        lim_fund = R.FUND_SUBJECT_LOSS_FRAC * self.aum
        base_subj = self._perp_legs(grp, pod=pod_id)
        base_fund = self._perp_legs(grp)
        net_mkt = sum(q for _t, q, _p in self._perp_legs(grp, pod=pod_id, ticker=ticker))
        w_subj0 = PERP.worst_loss(base_subj, self.cfg)
        w_fund0 = PERP.worst_loss(base_fund, self.cfg)
        w_mkt0 = PERP.idio_loss(net_mkt, px, self.cfg, ticker)

        def ok(q):
            leg = (ticker, sgn * q, px)
            ws = PERP.worst_loss(base_subj + [leg], self.cfg)
            wf = PERP.worst_loss(base_fund + [leg], self.cfg)
            wm = PERP.idio_loss(net_mkt + sgn * q, px, self.cfg, ticker)
            return ((ws <= lim_subj + 1e-9 or ws <= w_subj0 + 1e-9)
                    and (wf <= lim_fund + 1e-9 or wf <= w_fund0 + 1e-9)
                    and (wm <= lim_mkt + 1e-9 or wm <= w_mkt0 + 1e-9))

        if ok(qty):
            return qty, None
        lo, hi = 0, int(round(qty / minq))
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if ok(mid * minq):
                lo = mid
            else:
                hi = mid
        if lo < 1:
            return 0.0, (f"perp sizing ({grp}): pod stress {w_subj0:.0f}/{lim_subj:.0f}, market idio {w_mkt0:.0f}/"
                         f"{lim_mkt:.0f}, fund {w_fund0:.0f}/{lim_fund:.0f}")
        return lo * minq, None

    def limits_for(self, acct):
        pod = self.pods.get(acct.get("pod")) or {}
        cap, room = float(pod.get("capital") or 0.0), float(pod.get("room") or 0.0)
        return {"market_loss": R.MAX_MARKET_LOSS_FRAC * cap,
                "subject_loss": min(R.MAX_SUBJECT_LOSS_FRAC * cap, R.SUBJECT_ROOM_FRAC * max(0.0, room)),
                "fund_subject_loss": R.FUND_SUBJECT_LOSS_FRAC * self.aum, "room": room,
                "size_mult": pod.get("size_mult", 1.0), "state": pod.get("state"),
                "blocked": self.blocked(acct)}
