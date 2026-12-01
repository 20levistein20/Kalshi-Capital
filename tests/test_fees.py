from engine.fees import fee, kalshi_fee

from kc_helpers import cfg, mkt


def test_taker_fee_published_example():
    assert kalshi_fee(0.50, 100) == 1.75


def test_maker_fee_published_example_only_where_charged():
    assert kalshi_fee(0.50, 100, maker=True, maker_applies=True) == 0.44
    assert kalshi_fee(0.50, 100, maker=True, maker_applies=False) == 0.0


def test_fee_rounds_up_to_cent_and_uses_multiplier():
    assert kalshi_fee(0.10, 1) == 0.01          # 0.0063 -> 1c
    assert kalshi_fee(0.50, 100, mult=2.0) == 3.5
    m = mkt("KXX-26DEC01-A", fee=["k", 0.5, 1])
    assert fee(cfg(), m, 0.50, 100) == 0.88    # 0.875 -> 88c
    assert fee(cfg(), m, 0.50, 100, maker=True) == 0.22


def test_fee_zero_for_nothing():
    assert kalshi_fee(0.5, 0) == 0.0 and kalshi_fee(None, 10) == 0.0


