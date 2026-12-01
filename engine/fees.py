"""Kalshi fees (fee schedule last updated and effective 7 July 2026; re-verify monthly).

  trading (taker) fee = round_up_to_cent( M * 0.07   * C * P * (1-P) )
  maker fee           = round_up_to_cent( M * 0.0175 * C * P * (1-P) )   only where the series charges it

M is the series' fee_multiplier from GET /series (default 1). A market carries fee = ['k', M, maker01].
Check: 100 contracts at $0.50 -> taker $1.75, maker $0.44.
"""
from __future__ import annotations

import math

TAKER = 0.07
MAKER = 0.0175


def kalshi_fee(px, qty, mult=1.0, maker=False, maker_applies=False, cfg=None):
    if qty <= 0 or px is None:
        return 0.0
    rates = (cfg or {}).get("fees", {}).get("kalshi", {})
    if maker:
        if not maker_applies:
            return 0.0
        rate = rates.get("maker", MAKER)
    else:
        rate = rates.get("taker", TAKER)
    raw = rate * (mult if mult is not None else 1.0) * qty * max(0.0, px * (1.0 - px))
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0


def fee(cfg, market, px, qty, maker=False):
    f = (market or {}).get("fee") or ["k", 1.0, 0]
    mult = f[1] if len(f) > 1 and f[1] is not None else 1.0
    has_maker = bool(f[2]) if len(f) > 2 else False
    return kalshi_fee(px, qty, mult, maker, has_maker, cfg)


def fee_per_contract(cfg, market, px, maker=False, lot=100):
    """Average fee per contract on a lot of `lot` (rounding spreads over the lot)."""
    return fee(cfg, market, px, lot, maker) / float(lot)
