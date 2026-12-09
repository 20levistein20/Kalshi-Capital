from fund.subjects import subject_key, worst_loss

from kc_helpers import mkt


def test_props_event_has_a_ladder_per_player():
    ev = "KXNBAPTS-26DEC01TORHOU"
    a = mkt(ev + "-HOUKDURANT7-25", event=ev)
    b = mkt(ev + "-HOUKDURANT7-30", event=ev)
    c = mkt(ev + "-TORSBARNES4-25", event=ev)
    assert subject_key(a) == subject_key(b) != subject_key(c)


def test_game_lines_share_the_game_subject():
    s = {subject_key(mkt("KXNBASPREAD-26DEC01TORHOU-TOR2", event="KXNBASPREAD-26DEC01TORHOU")),
         subject_key(mkt("KXNBATOTAL-26DEC01TORHOU-239", event="KXNBATOTAL-26DEC01TORHOU")),
         subject_key(mkt("KXNBAGAME-26DEC01TORHOU-TOR", event="KXNBAGAME-26DEC01TORHOU"))}
    assert s == {"G:26DEC01TORHOU"}


def test_crypto_brackets_and_thresholds_at_one_instant_are_one_number():
    a = mkt("KXBTCD-26DEC0217-T95000", und="BTC", strike={"type": "greater", "floor": 95000, "cap": None})
    b = mkt("KXBTC-26DEC0217-B95250", und="BTC", strike={"type": "between", "floor": 95000, "cap": 95499.99})
    assert subject_key(a) == subject_key(b)


def _strike(t, typ, lo=None, hi=None):
    return mkt(t, event="KXHIGHNY-26DEC02", strike={"type": typ, "floor": lo, "cap": hi})


def test_worst_loss_hedged_ladder_counts_true_risk():
    above40 = _strike("KXHIGHNY-26DEC02-T40", "greater", 40)
    above45 = _strike("KXHIGHNY-26DEC02-T45", "greater", 45)
    # long YES >40 and NO >45: if 40 < x <= 45 both pay; worst is x <= 40 (NO pays) or x > 45 (YES pays)
    legs = [(above40, "Y", 10, 6.0), (above45, "N", 10, 7.0)]
    assert abs(worst_loss(legs) - 3.0) < 1e-9          # cost 13, always at least 10 back
    assert worst_loss([(above40, "Y", 10, 6.0)]) == 6.0


def test_worst_loss_mutually_exclusive_buckets():
    legs = [(mkt(f"KXAWARD-26DEC31-{x}", event="KXAWARD-26DEC31", mx=1), "Y", 10, 3.0) for x in ("A", "B", "C")]
    assert abs(worst_loss(legs) - 9.0) < 1e-9          # if none wins: lose all 9
    no_legs = [(mkt(f"KXAWARD-26DEC31-{x}", event="KXAWARD-26DEC31", mx=1), "N", 10, 7.0) for x in ("A", "B", "C")]
    assert abs(worst_loss(no_legs) - 1.0) < 1e-9       # at most one loses: 21 cost, >= 20 back


def test_worst_loss_yes_and_no_same_market_is_hedged():
    m = mkt("KXSIM-26DEC05-X")
    assert abs(worst_loss([(m, "Y", 10, 4.0), (m, "N", 10, 5.5)]) + 0.5) < 1e-9


def test_different_stats_of_one_player_are_not_one_number_line():
    ev = "KXNBAPTS-26DEC01TORHOU"
    pts = mkt(ev + "-HOUKDURANT7-20", event=ev, series="KXNBAPTS", strike={"type": "greater", "floor": 19.5, "cap": None})
    reb = mkt("KXNBAREB-26DEC01TORHOU-HOUKDURANT7-25", event="KXNBAREB-26DEC01TORHOU", series="KXNBAREB",
              strike={"type": "greater", "floor": 24.5, "cap": None})
    assert subject_key(pts) == subject_key(reb)              # still one player for the caps
    assert abs(worst_loss([(pts, "Y", 10, 5.0), (reb, "N", 10, 9.0)]) - 14.0) < 1e-9   # both can lose


def test_both_teams_spreads_are_not_one_number_line():
    ev = "KXNBASPREAD-26DEC01TORHOU"
    tor = mkt(ev + "-TOR3", event=ev, series="KXNBASPREAD", strike={"type": "greater", "floor": 3, "cap": None})
    hou = mkt(ev + "-HOU3", event=ev, series="KXNBASPREAD", strike={"type": "greater", "floor": 3, "cap": None})
    assert subject_key(tor) == subject_key(hou)
    # YES TOR by 3+ and NO HOU by 3+ can BOTH lose (HOU wins by 4): full cost at risk
    assert abs(worst_loss([(tor, "Y", 10, 4.0), (hou, "N", 10, 7.0)]) - 11.0) < 1e-9


def test_path_dependent_series_have_no_underlying():
    from engine.adapters.kalshi import _und
    assert _und("KXBTCD") == "BTC" and _und("KXBTC") == "BTC" and _und("KXINXU") == "SPX"
    assert _und("KXBTCMAXMON") is None and _und("KXINXMAXY") is None


def test_same_strike_different_markets_are_not_one_line():
    """KXRAIN-<date> lists one market per city with the same strike (>0): YES WPB + NO AUS is not a hedge."""
    from fund.subjects import min_payout
    st = {"type": "greater", "floor": 0.0, "cap": None}
    wpb = {"id": "K:KXRAIN-26DEC08-WPB", "event": "K:KXRAIN-26DEC08", "series": "KXRAIN", "strike": dict(st), "mx": 0}
    aus = {"id": "K:KXRAIN-26DEC08-AUS", "event": "K:KXRAIN-26DEC08", "series": "KXRAIN", "strike": dict(st), "mx": 0}
    legs = [(wpb, "Y", 1.0, 0.05), (aus, "N", 1.0, 0.79)]
    assert min_payout(legs) == 0.0           # both can lose: WPB dry and Austin wet
