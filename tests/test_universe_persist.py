"""A new loop process (every loop.run_minutes, 27) must not start with an empty scan clock (universe.persist_universe).

2026-12-26 bell F: scripts/loop.py hands over to a fresh process every 27 min, so `carry` was empty and the first tick of
each run ran the full ~200-GET scan (76-103 s). When that tick was a slow one it ate the recorder's 85 s trade deadline
(deadline_skipped 81 at ts 1798268586) and recorder_gate could not PASS. The ids and the time of the last full scan are
now filed after each scan and restored on a cold start; want_full_scan's age rule still decides whether to scan."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from kc_helpers import NOW, cfg as load_cfg, mkt    # noqa: E402

from engine import fetch as F                       # noqa: E402
from engine.store import read_json, write_json      # noqa: E402

IDS = ["K:KXWTI-26DEC30-T70", "K:KXGOLDD-26DEC30-T4500"]


def _run(monkeypatch, tmp_path, is_slow, carry, persist=True, now=NOW):
    calls = {"full": 0, "light": [], }
    mk = [mkt("KXWTI-26DEC30-T70")]

    def fake_fetch(cfg, now_, must, series_meta, http, far, mx):
        calls["full"] += 1
        return {"ok": True, "markets": mk, "resolved": {}, "rules": {}, "stats": {}, "err": None, "ms": 1}

    def fake_light(cfg, now_, universe, must, series_meta, http, mx):
        calls["light"].append([m["id"] for m in universe])
        return {"ok": True, "markets": mk, "resolved": {}, "rules": {}, "stats": {"light": 1}, "err": None, "ms": 1}

    monkeypatch.setattr(F.kalshi, "fetch", fake_fetch)
    monkeypatch.setattr(F.kalshi, "fetch_light", fake_light)
    monkeypatch.setattr(F.kalshi, "fetch_orderbooks", lambda *a, **k: ({}, 0))
    monkeypatch.setattr(F, "_cached", lambda path, now, ttl, fn, default: default)
    monkeypatch.setattr(F, "fetch_trade_prints", lambda cfg, targets, *a, **k: [([], {"pages": 1}) for _ in targets])
    monkeypatch.setattr(F.ext_mod, "fetch", lambda *a, **k: {})
    monkeypatch.setattr(F, "fetch_perp_prints", lambda *a, **k: [])
    c = load_cfg()
    c["perps"] = {}
    if persist:
        c["universe"]["persist_universe"] = True
    else:
        c["universe"].pop("persist_universe", None)
    snap = F.live_snapshot(c, now, tmp_path, carry, is_slow=is_slow, http=lambda *a, **k: {})
    return snap, calls


def test_the_shipped_config_turns_it_on():
    assert load_cfg()["universe"].get("persist_universe") is True


def test_a_full_scan_files_ids_and_the_scan_time(monkeypatch, tmp_path):
    carry = {}
    _, calls = _run(monkeypatch, tmp_path, True, carry)
    assert calls["full"] == 1
    f = read_json(tmp_path / "cache" / F.UNIVERSE_IDS, None)
    assert f["ts"] == NOW and f["ids"] == ["K:KXWTI-26DEC30-T70"]


def test_a_cold_slow_tick_requotes_when_the_filed_scan_is_young(monkeypatch, tmp_path):
    write_json(tmp_path / "cache" / F.UNIVERSE_IDS, {"ts": NOW - 400, "ids": IDS})
    carry = {}                                   # what a new loop process starts with
    snap, calls = _run(monkeypatch, tmp_path, True, carry)
    assert snap["ok"] and calls["full"] == 0 and calls["light"] == [IDS]
    assert carry["full_ts"] == NOW - 400         # a light tick never refreshes the scan clock


def test_a_cold_tick_scans_when_the_filed_scan_is_old_missing_or_from_the_future(monkeypatch, tmp_path):
    for body in ({"ts": NOW - 5000, "ids": IDS}, {"ts": NOW + 9999, "ids": IDS}, {"ts": NOW - 10, "ids": []},
                 {"ids": IDS}, {"ts": NOW - 10, "ids": ["bad", 5]}, "junk"):
        write_json(tmp_path / "cache" / F.UNIVERSE_IDS, body)
        _, calls = _run(monkeypatch, tmp_path, True, {})
        assert calls["full"] == 1 and calls["light"] == [], body
    (tmp_path / "cache" / F.UNIVERSE_IDS).unlink()
    _, calls = _run(monkeypatch, tmp_path, True, {})
    assert calls["full"] == 1


def test_a_cold_fast_tick_keeps_the_900_s_rule(monkeypatch, tmp_path):
    write_json(tmp_path / "cache" / F.UNIVERSE_IDS, {"ts": NOW - 899, "ids": IDS})
    _, calls = _run(monkeypatch, tmp_path, False, {})
    assert calls["full"] == 0 and len(calls["light"]) == 1
    write_json(tmp_path / "cache" / F.UNIVERSE_IDS, {"ts": NOW - 901, "ids": IDS})
    _, calls = _run(monkeypatch, tmp_path, False, {})
    assert calls["full"] == 1


def test_a_warm_carry_is_never_overwritten_by_the_file(monkeypatch, tmp_path):
    write_json(tmp_path / "cache" / F.UNIVERSE_IDS, {"ts": NOW - 10, "ids": IDS})
    carry = {"universe": [mkt("KXWTI-26DEC30-T70")], "full_ts": NOW - 800}
    _, calls = _run(monkeypatch, tmp_path, True, carry)
    assert calls["full"] == 0 and carry["full_ts"] == NOW - 800


def test_without_the_key_nothing_is_read_or_written(monkeypatch, tmp_path):
    write_json(tmp_path / "cache" / F.UNIVERSE_IDS, {"ts": NOW - 10, "ids": IDS})
    before = (tmp_path / "cache" / F.UNIVERSE_IDS).read_text()
    _, calls = _run(monkeypatch, tmp_path, True, {}, persist=False)
    assert calls["full"] == 1                                         # the old behaviour: empty carry scans
    assert (tmp_path / "cache" / F.UNIVERSE_IDS).read_text() == before   # and the file is left alone


def test_stale_ids_are_not_filed(monkeypatch, tmp_path):
    carry = {"universe": [{"id": "K:A"}, {"id": "K:B", "stale": 1}], "full_ts": NOW}
    F.save_universe(tmp_path / "cache", {"persist_universe": True}, carry)
    assert read_json(tmp_path / "cache" / F.UNIVERSE_IDS, None)["ids"] == ["K:A"]
