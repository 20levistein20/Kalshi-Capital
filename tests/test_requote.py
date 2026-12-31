"""One book per market per tick (engine/fetch.py::requote, 2026-12-31).

The scan reads every market's top of book; the depth books of the held, resting and watched markets are fetched
seconds later and the broker fills from them. A strategy used to decide on the scan quote and be filled on the newer
book: a taker whose limit was the scan ask took nothing when the book had moved one cent (P3-03, 12-29 20:45:58Z:
no fill, no reject), and a replay of the recorded frame, which keeps the scan quote, filled 182 lots there. These
tests pin that the depth book's top is the quote every reader sees, and that a taker that takes nothing is counted."""
from engine import fetch as F
from engine.broker import Broker
from engine.model import Market, new_account

from kc_helpers import NOW, cfg, mkt
import test_fetch_order as TFO


def _scan(yb=0.19, ya=0.22, ybs=500.0, yas=8.0):
    return {"id": "K:KXNATGASD-E1-T1", "yb": yb, "ya": ya, "ybs": ybs, "yas": yas,
            "nb": round(1 - ya, 6), "na": round(1 - yb, 6), "nbs": yas, "nas": ybs}


def test_the_depth_books_top_becomes_the_quote_with_mirrored_sizes():
    m = _scan()
    how = F.requote(m, {"yes": [[0.18, 300.0], [0.17, 50.0]], "no": [[0.79, 40.0], [0.70, 9.0]]})
    assert how == "moved"
    assert (m["yb"], m["ybs"], m["ya"], m["yas"]) == (0.18, 300.0, 0.21, 40.0)
    assert (m["nb"], m["nbs"], m["na"], m["nas"]) == (0.79, 40.0, 0.82, 300.0)       # na = 1 - yb, nas = ybs


def test_an_unchanged_book_is_same_and_only_sizes_refresh():
    m = _scan()
    assert F.requote(m, {"yes": [[0.19, 120.0]], "no": [[0.78, 8.0]]}) == "same"
    assert (m["yb"], m["ya"], m["ybs"], m["nas"]) == (0.19, 0.22, 120.0, 120.0)


def test_a_side_the_book_does_not_show_keeps_its_scan_quote():
    m = _scan()
    assert F.requote(m, {"yes": [], "no": [[0.77, 30.0]]}) == "moved"
    assert (m["yb"], m["ybs"], m["na"], m["nas"]) == (0.19, 500.0, 0.81, 500.0)     # the bid that marks a long is not wiped
    assert (m["ya"], m["yas"], m["nb"], m["nbs"]) == (0.23, 30.0, 0.77, 30.0)


def test_an_empty_or_garbled_book_changes_nothing():
    for lv in ({"yes": [], "no": []}, {}, None, {"yes": [["x", 1]], "no": [[1.2, 5], [0.5, 0]]}):
        m = _scan()
        assert F.requote(m, lv) == "kept" and m == _scan()


def test_a_fresh_side_that_would_cross_the_kept_side_leaves_the_market_as_scanned():
    m = _scan(yb=0.19, ya=0.22)
    assert F.requote(m, {"yes": [[0.24, 100.0]], "no": []}) == "kept"      # 0.24 bid against a 0.22 scan ask: no phantom lock
    assert m == _scan(yb=0.19, ya=0.22)


def test_a_market_the_scan_had_no_quote_for_is_quoted_from_its_book():
    m = {"id": "K:X", "yb": None, "ya": None, "ybs": 0.0, "yas": 0.0, "nb": None, "na": None, "nbs": 0.0, "nas": 0.0}
    assert F.requote(m, {"yes": [[0.30, 10.0]], "no": [[0.60, 20.0]]}) == "moved"
    assert (m["yb"], m["ya"], m["na"], m["nb"]) == (0.30, 0.40, 0.70, 0.60)


def test_the_snapshot_carries_the_requoted_market_and_counts_it(monkeypatch, tmp_path):
    calls = []
    TFO._stub(monkeypatch, calls)
    book = {"K:KXNATGASD-E1-T1": {"yes": [[0.38, 70.0]], "no": [[0.57, 90.0]]}}
    monkeypatch.setattr(F.kalshi, "fetch_orderbooks", lambda cfg, want, http: (book, 0))
    snap = F.live_snapshot(TFO._conf(), TFO.NOW, tmp_path, {}, held=["K:KXNATGASD-E1-T1"], is_slow=True,
                           http=lambda *a, **k: {})
    m = [x for x in snap["markets"] if x["id"] == "K:KXNATGASD-E1-T1"][0]
    assert (m["yb"], m["ya"], m["ybs"], m["yas"]) == (0.38, 0.43, 70.0, 90.0) and m["lv"] == book[m["id"]]
    assert snap["stats"]["requote"] == {"n": 1, "moved": 1, "kept": 0}


def test_a_taker_at_the_quote_it_read_is_filled_at_that_price():
    """The live case: scan NO ask 0.81, the book 6 s later 0.82. Re-quoted, the bot reads 0.82 and is filled at 0.82."""
    lv = {"yes": [[0.18, 400.0]], "no": [[0.78, 60.0]]}
    m = mkt("KXNATGASD-E1-T1", yb=0.19, ya=0.22, lv=lv)
    F.requote(m, lv)
    mk = Market(m)
    a = new_account("P3-03", "P3", 10000, NOW)
    limit = round(1.0 - mk.yb, 4)                                   # what the shoulder bot does: buy NO at 1 - yb
    fills = Broker(cfg(), NOW, 1, {m["id"]: mk}).execute(a, {"inst": m["id"] + ":N", "side": "buy", "qty": 50, "limit": limit, "fair": 0.1})
    assert limit == 0.82 and sum(f["qty"] for f in fills) == 50 and fills[0]["px"] == 0.82 and not a.get("miss")


def test_a_taker_that_takes_nothing_is_counted_not_silent():
    lv = {"yes": [[0.18, 400.0]], "no": [[0.78, 60.0]]}
    m = mkt("KXNATGASD-E1-T1", yb=0.19, ya=0.22, lv=lv)             # NOT re-quoted: the pre-fix live tick
    a = new_account("P3-03", "P3", 10000, NOW)
    b = Broker(cfg(), NOW, 1, {m["id"]: Market(m)})
    assert b.execute(a, {"inst": m["id"] + ":N", "side": "buy", "qty": 50, "limit": 0.81, "fair": 0.1}) == []
    assert a["miss"] == 1 and a["rej"] == 0 and "0.8200" in a["last_miss"] and a["n_fills"] == 0


def test_a_reject_and_a_sell_of_nothing_are_not_misses():
    m = mkt("KXNATGASD-E1-T1", yb=0.19, ya=0.22)
    a = new_account("P3-03", "P3", 10000, NOW)
    b = Broker(cfg(), NOW, 1, {m["id"]: Market(m)})
    b.execute(a, {"inst": m["id"] + ":N", "side": "buy", "qty": 5})                      # no fair: a reject
    b.execute(a, {"inst": m["id"] + ":Y", "side": "sell", "qty": 5})                     # holds nothing
    assert a["rej"] == 1 and not a.get("miss")
