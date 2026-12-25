"""Snaps-mode replay: recorded rows carry ybs/yas but not nbs/nas, so NO-side takers must still fill."""
import copy
import gzip
import json

import backtest as BT
from engine.broker import Broker
from engine.model import Market, new_account

from kc_helpers import NOW, cfg

FIELDS = ("id", "title", "event", "series", "cat", "close", "open", "yb", "ya", "ybs", "yas", "nb", "na", "last",
          "vol", "vol24", "oi", "fee", "tick", "status")      # what engine/runner._compact records (no nbs / nas)


def recorded_row(t="KXSIM-26DEC09-A", yb=0.40, ya=0.42, ybs=500.0, yas=300.0, **kw):
    m = {"id": "K:" + t, "title": t, "event": "K:KXSIM-26DEC09", "series": "KXSIM", "cat": "commodities",
         "close": NOW + 5 * 86400, "open": NOW - 86400, "yb": yb, "ya": ya, "ybs": ybs, "yas": yas,
         "nb": None if ya is None else round(1 - ya, 6), "na": None if yb is None else round(1 - yb, 6),
         "last": 0.41, "vol": 1000.0, "vol24": 500.0, "oi": 100.0, "fee": ["k", 1.0, 0], "tick": 0.01, "status": "active"}
    m.update(kw)
    return {k: v for k, v in m.items() if v is not None}     # _compact drops None


def write_snaps(data, frames):
    for i, markets in enumerate(frames):
        ts = NOW + i * 1800
        d = data / "snaps" / "2026-12-01"
        d.mkdir(parents=True, exist_ok=True)
        with gzip.open(d / f"{1207 + 30 * i:04d}.json.gz", "wt") as f:
            json.dump({"ts": ts, "ok": True, "markets": copy.deepcopy(markets)}, f)


def test_recorded_rows_really_lack_the_no_side_sizes():
    row = recorded_row()
    assert "nbs" not in row and "nas" not in row
    m = Market(copy.deepcopy(row))
    assert m.ask_size("N") == 0.0                              # the bug: a NO ask of size 0 never fills


def test_ledger_snaps_derives_nas_and_nbs_when_missing(tmp_path):
    write_snaps(tmp_path, [[recorded_row(), recorded_row("KXSIM-26DEC09-B", yb=None, ybs=0.0),
                            recorded_row("KXSIM-26DEC09-C", ya=None, yas=0.0, nas=77.0)]])
    a, b, c = BT.ledger_snaps(tmp_path, 14)[0]["markets"]
    assert a["nas"] == 500.0 and a["nbs"] == 300.0                 # nas = ybs (na quoted), nbs = yas (nb quoted)
    assert "nas" not in b and b["nbs"] == 300.0                    # no yes bid => no na => no NO ask size invented
    assert "nbs" not in c and c["nas"] == 77.0                     # no yes ask => no nb; an existing size is kept


def test_no_taker_buy_fills_up_to_the_allowed_share_of_ybs_at_one_minus_yb(tmp_path):
    write_snaps(tmp_path, [[recorded_row()]])
    raw = Market(recorded_row())
    row = Market(BT.ledger_snaps(tmp_path, 14)[0]["markets"][0])
    order = {"inst": row["id"] + ":N", "side": "buy", "qty": 1000, "fair": 0.7}
    # before: the recorded row as it is on disk -> nothing to take
    a0 = new_account("P1-01", "P1", 10000, NOW)
    assert Broker(cfg(), NOW, 1, {raw["id"]: raw}).execute(a0, dict(order)) == [] and a0["n_fills"] == 0
    # after ledger_snaps: fills fill_fraction (50%) of ybs at 1 - yb = 0.60
    a = new_account("P1-01", "P1", 10000, NOW)
    fills = Broker(cfg(), NOW, 1, {row["id"]: row}).execute(a, dict(order))
    assert len(fills) == 1 and fills[0]["qty"] == 250 and fills[0]["px"] == 0.60 and fills[0]["inst"].endswith(":N")
    assert a["pos"][row["id"] + ":N"]["q"] == 250
    # a limit below 1 - yb still blocks it
    a2 = new_account("P1-01", "P1", 10000, NOW)
    assert Broker(cfg(), NOW, 1, {row["id"]: row}).execute(a2, dict(order, limit=0.59)) == []


def test_yes_side_fills_are_unchanged_by_the_derivation(tmp_path):
    write_snaps(tmp_path, [[recorded_row()]])
    row = Market(BT.ledger_snaps(tmp_path, 14)[0]["markets"][0])
    a = new_account("P1-01", "P1", 10000, NOW)
    f = Broker(cfg(), NOW, 1, {row["id"]: row}).execute(a, {"inst": row["id"] + ":Y", "side": "buy", "qty": 1000, "fair": 0.7})
    assert f[0]["qty"] == 150 and f[0]["px"] == 0.42          # 50% of yas 300


def test_snaps_backtest_end_to_end_fills_a_no_taker(tmp_path):
    # the real runner + broker through backtest._run, bot = strategies/_test/longshot_demo.py (taker NO at na)
    mk = lambda: recorded_row("KXSIM-26DEC09-A", yb=0.06, ya=0.08, ybs=50.0, yas=50.0)
    write_snaps(tmp_path, [[mk()], [mk()]])
    snaps = BT.ledger_snaps(tmp_path, 14)
    fixed = BT._run("strategies._test.longshot_demo", "P1", snaps, None, None)
    raw = [{**s, "markets": [recorded_row("KXSIM-26DEC09-A", yb=0.06, ya=0.08, ybs=50.0, yas=50.0)]} for s in snaps]
    before = BT._run("strategies._test.longshot_demo", "P1", raw, None, None)
    assert fixed["all"]["fills"] >= 1 and before["all"]["fills"] == 0
