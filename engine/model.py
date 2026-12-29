"""Normalised Kalshi markets and bot accounts.

Everything is a plain dict on disk. In memory the same dicts are wrapped in thin classes that add
attribute access, so strategy code reads naturally (m.ya, m.mid) and a missing field is None.

Ids
  market   K:<kalshi ticker>
  token    K:<ticker>:Y  or  K:<ticker>:N        (what a bot actually holds)
"""
from __future__ import annotations


class Obj(dict):
    """dict with attribute access; a missing key reads as None."""

    __slots__ = ()

    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        return self.get(k)

    def __setattr__(self, k, v):
        self[k] = v


class Market(Obj):
    """A Kalshi binary market.

    Fields (None when unknown):
      id, title, event, series, cat, open, close (unix s), status,
      yb, ya (yes bid/ask, dollars 0-1), ybs, yas (sizes), nb, na, nbs, nas (no side),
      last, vol, vol24, oi, fee ['k', multiplier, maker_fee 0/1], tick, min,
      strike {type, floor, cap} (only when Kalshi publishes strike_type), und ('BTC'...),
      mx (1 if its event is mutually exclusive), new (1 if listed in the last 24 h),
      lv {'yes': [[px, sz]...], 'no': [[px, sz]...]}  top-5 resting bids per side when fetched.
    """

    __slots__ = ()

    @property
    def mid(self):
        if self.get("yb") is not None and self.get("ya") is not None:
            return (self["yb"] + self["ya"]) / 2.0
        return self.get("last")

    @property
    def spread(self):
        if self.get("yb") is not None and self.get("ya") is not None:
            return self["ya"] - self["yb"]
        return None

    def bid(self, side="Y"):
        return self.get("yb") if side == "Y" else self.get("nb")

    def ask(self, side="Y"):
        return self.get("ya") if side == "Y" else self.get("na")

    def bid_size(self, side="Y"):
        return (self.get("ybs") if side == "Y" else self.get("nbs")) or 0.0

    def ask_size(self, side="Y"):
        return (self.get("yas") if side == "Y" else self.get("nas")) or 0.0

    def token(self, side="Y"):
        return f"{self['id']}:{side}"

    def hours_left(self, now):
        c = self.get("close")
        return None if c is None else (c - now) / 3600.0

    def hours_to_settle(self, now):
        """Hours until the outcome is fixed: `st` (stamped for series that settle before their stated close, e.g. the
        KXWTI daily, ICE print 19:30Z, close 23:30Z) else the close. `hours_left` is unchanged."""
        c = self.get("st") or self.get("close")
        return None if c is None else (c - now) / 3600.0


def wrap(d):
    return d if isinstance(d, Market) else Market(d)


def split_token(tok):
    """'K:ABC:Y' -> ('K:ABC', 'Y'); a market id passes through as (id, None)."""
    if isinstance(tok, str) and (tok.endswith(":Y") or tok.endswith(":N")):
        return tok[:-2], tok[-1]
    return tok, None


def new_account(bot_id, pod, cash, now):
    return Obj(
        bot=bot_id, pod=pod, cash=float(cash), start=float(cash), born=now,
        pos={}, orders=[], real=0.0, fees=0.0,
        n_fills=0, n_closed=0, n_wins=0, n_settled=0, last_fill=None,
        alloc=float(cash), hwm=float(cash), base=float(cash), wd=0.0, owed=0.0, flows=float(cash),
        ladder="green", frozen_until=0.0, pm_decide=False,
        mem={}, errs=0, rej=0, oid=0, last_error=None, last_reject=None, notes=[], watch=[],
        subj={}, edge_n=0, edge_sum=0.0, brier=[], fc_log=[], fc_n=0, fc_at_fill=0,
    )
