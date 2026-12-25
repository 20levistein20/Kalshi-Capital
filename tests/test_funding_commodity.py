"""Kalshi's commodity funding rule as pure functions (engine/perps.py) and the what-if script (scripts/funding_whatif.py).
Not wired into apply_funding: ops/requests/ENG-perp-funding-rule.md."""
import pathlib
import sys
from datetime import datetime, timezone

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

from engine import perps as P    # noqa: E402
import funding_whatif as W       # noqa: E402


def utc(y, mo, d, h=0, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=timezone.utc).timestamp()


def test_weekday_instants_are_10_et_monday_to_friday():
    # 2026-12-21 is a Monday; EST (UTC-5) in December, so 10:00 ET = 15:00 UTC
    got = P.weekday_instants(utc(2026, 12, 20), utc(2026, 12, 28, 23))
    want = [utc(2026, 12, d, 15) for d in (21, 22, 23, 24, 25, 28)]
    assert got == want                                                   # no Saturday 12-26, no Sunday 12-27
    assert P.weekday_instants(utc(2026, 12, 21, 15), utc(2026, 12, 22, 14)) == []     # (t0, t1]: t0 itself is excluded
    assert P.weekday_instants(utc(2026, 12, 21, 14, 59), utc(2026, 12, 21, 15)) == [utc(2026, 12, 21, 15)]


def test_weekday_instants_follow_daylight_saving():
    # 2026-07-01 is a Wednesday; EDT (UTC-4): 10:00 ET = 14:00 UTC
    assert P.weekday_instants(utc(2026, 6, 30, 23), utc(2026, 7, 1, 23)) == [utc(2026, 7, 1, 14)]
    # a 14:30 ET energy schedule is the same function with minutes
    assert P.weekday_instants(utc(2026, 12, 21), utc(2026, 12, 22), 14, 30) == [utc(2026, 12, 21, 19, 30)]


def test_monday_period_spans_the_weekend():
    ins = P.weekday_instants(utc(2026, 12, 18), utc(2026, 12, 22, 23))
    gaps = [b - a for a, b in zip(ins, ins[1:])]
    assert gaps[0] == 72 * 3600.0 and gaps[1] == 24 * 3600.0              # Fri 12-18 -> Mon 12-21 is 72 h, then 24 h


def test_commodity_rate_mean_deadband_cap():
    assert P.commodity_funding_rate([0.001, 0.003]) == 0.002              # equal-weight mean
    assert P.commodity_funding_rate([0.00001, 0.00002, 0.00003]) == 0.0   # 0.002% mean sits ON the deadband: zero
    assert P.commodity_funding_rate([0.000021]) == 0.000021               # just outside: the whole premium, no subtraction
    assert P.commodity_funding_rate([-0.05, -0.05]) == -0.02              # clamp
    assert P.commodity_funding_rate([0.5]) == 0.02
    assert P.commodity_funding_rate([]) == 0.0 and P.commodity_funding_rate([None]) == 0.0
    assert P.commodity_funding_rate([0.01] * 5, min_obs=3600) == 0.0      # WTI-style observation floor
    assert P.commodity_funding_rate([0.01, 0.0, 0.0]) == 0.01 / 3         # a spike counts once, not at its own instant


def test_whatif_counts_only_open_fresh_bars_and_charges_once_a_day():
    t_mon = utc(2026, 12, 21, 15)                                         # Monday 10:00 ET
    rows, ts = [], utc(2026, 12, 18, 15)
    i = 0
    while ts <= utc(2026, 12, 23, 15):
        mid = 100.0 + (i % 7) * 0.01                                      # never two identical bars in a row: none stale
        rows.append([ts, mid * 1.001, 100.0, 0.1, 1])                     # +10 bp premium wobble, open
        ts += 1800.0
        i += 1
    ub = W.usable_bars(rows)
    assert len(ub) == len(rows) and all(0.00099 <= p <= 0.0017 for _, p in ub)
    new = W.new_rule(ub, utc(2026, 12, 20), utc(2026, 12, 23, 15))
    assert sorted(new) == ["2026-12-21", "2026-12-22", "2026-12-23"]      # one value per weekday instant
    assert all(0.00099 < v < 0.0017 for v in new.values())           # 10 bp plus the wobble up to 6 bp
    old = W.old_rule(ub, utc(2026, 12, 20), utc(2026, 12, 23, 15), {"funding_deadband": 0.0001, "funding_cap_frac": 0.02})
    assert round(sum(old.values()) / len(old) / (sum(new.values()) / len(new)), 1) >= 2.5      # three charges vs one
    closed = [r[:4] + [0] for r in rows]
    assert W.usable_bars(closed) == [] and W.new_rule([], utc(2026, 12, 20), utc(2026, 12, 23, 15)) == \
        {k: 0.0 for k in new}                                             # a closed book accrues and pays nothing
    assert t_mon in P.weekday_instants(utc(2026, 12, 20), utc(2026, 12, 22))
