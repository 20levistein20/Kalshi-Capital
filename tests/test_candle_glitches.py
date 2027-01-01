"""Corrupt hourly perp candles (ops/requests/P5-perp-candle-spikes.md, 2027-01-01): the venue served KXWTIFUTURE a high of
1.9999 on a 0.79-0.81 hour and KXTTFFUTURE a low and close of 0.1 on a 0.70 hour. engine.adapters.perps.clean_candles
clamps the wick / drops the row at intake (fetch_candles) and on every read (panel.perp_candles, PerpHistory)."""
import json

from engine import panel, perptape
from engine.adapters.perps import clean_candles, fetch_candles
from kc_helpers import cfg

H = 3600.0
T0 = 1798700000.0


def _rows(closes):
    return [[T0 + i * H, c, c * 1.002, c * 0.998, c, 1000.0] for i, c in enumerate(closes)]


def test_a_spiked_high_is_clamped_to_the_body():
    rows = _rows([0.79, 0.7921, 0.8072, 0.81])
    rows[2][2] = 1.9999
    out, k, d = clean_candles(rows)
    assert (k, d) == (1, 0) and out[2][2] == max(out[2][1], out[2][4]) and len(out) == 4


def test_a_spiked_low_and_close_drops_the_row():
    rows = _rows([0.70, 0.6967, 0.1, 0.70, 0.71])
    rows[2][2], rows[2][3] = 0.6998, 0.1
    out, k, d = clean_candles(rows)
    assert d == 1 and len(out) == 4 and all(r[4] > 0.6 for r in out)


def test_a_real_move_confirmed_by_the_next_hour_is_kept():
    rows = _rows([0.70, 0.70, 0.40, 0.41, 0.42])      # a 43% gap that stays: not a glitch
    out, k, d = clean_candles(rows)
    assert (k, d) == (0, 0) and out == rows


def test_a_normal_wick_and_edges_and_garbage_are_untouched_and_it_is_idempotent():
    rows = _rows([0.70, 0.71, 0.72])
    rows[1][2] = 0.80                                   # an 11% wick
    assert clean_candles(rows) == (rows, 0, 0)
    assert clean_candles(rows[:1]) == (rows[:1], 0, 0)
    assert clean_candles([]) == ([], 0, 0) and clean_candles(None) == ([], 0, 0)
    junk = [[T0, None, None, None, None, 0], "x", [T0 + H]]
    assert clean_candles(junk)[0] == junk
    bad = _rows([0.79, 0.8, 0.81]); bad[1][2] = 1.9999
    once = clean_candles(bad)[0]
    assert clean_candles(once) == (once, 0, 0)


def test_fetch_candles_cleans_at_intake():
    body = {"candlesticks": [{"end_period_ts": T0 + i * H, "price": {"open": c, "high": h, "low": c, "close": c}, "volume": 1}
                             for i, (c, h) in enumerate([(0.79, 0.8), (0.8, 1.9999), (0.81, 0.82)])]}
    got = fetch_candles(cfg(), "KXWTIFUTURE", T0, T0 + 5 * H, 60, lambda *a, **k: body)
    assert len(got) == 3 and max(r[2] for r in got) < 0.9


def test_readers_clean_rows_already_filed(tmp_path):
    bad = _rows([0.79, 0.80, 0.81]); bad[1][2] = 1.9999
    (tmp_path / "cache").mkdir()
    (tmp_path / "cache" / "perp_candles.json").write_text(json.dumps({"ts": T0, "candles": {"KXWTIFUTURE": bad}, "err": {}}))
    assert max(r[2] for r in panel.perp_candles(tmp_path)["KXWTIFUTURE"]) < 0.9
    assert perptape.candle_glitches({"candles": {"KXWTIFUTURE": bad, "OK": _rows([1, 1, 1])}}) == {"KXWTIFUTURE": [1, 0]}
    ph = perptape.PerpHistory({}, {}, {"candles": {"KXWTIFUTURE": bad}}, now=T0 + 9 * H)
    assert max(r[2] for r in ph.candles["KXWTIFUTURE"]) < 0.9
