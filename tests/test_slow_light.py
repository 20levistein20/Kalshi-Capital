"""A slow tick re-quotes the known universe instead of re-scanning ~150 series (universe.slow_full_scan_max_age_s).

2026-12-26 bell A: the slow tick's series scan cost 41-60 s of Kalshi's ~3-4 accepted GETs/s and left the recorder's
per-market trade GETs 17-31 s of the 85 s deadline (deadline_skipped 34-102 on every slow tick, recorder_gate NOT YET).
The fast ticks keep the full scan every full_scan_every_s; only the slow tick's choice changes, and only when the key
is set (no key = the old rule, every slow tick scans)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from kc_helpers import NOW, cfg as load_cfg, mkt    # noqa: E402

from engine import fetch as F                       # noqa: E402

U = [mkt("KXWTI-26DEC30-T70")]


def test_legacy_rule_without_the_key_every_slow_tick_scans():
    u = {"full_scan_every_s": 900}
    assert F.want_full_scan(u, True, U, NOW, NOW - 10) is True        # slow, scanned 10 s ago: still scans (old rule)
    assert F.want_full_scan(u, False, U, NOW, NOW - 10) is False      # fast, young: light
    assert F.want_full_scan(u, False, U, NOW, NOW - 900) is True      # fast, 900 s: scans
    assert F.want_full_scan(u, False, U, NOW, NOW - 899) is False
    assert F.want_full_scan(u, True, None, NOW, 0) is True            # no universe: always


def test_slow_tick_requotes_while_the_last_scan_is_young():
    u = {"full_scan_every_s": 900, "slow_full_scan_max_age_s": 1800}
    assert F.want_full_scan(u, True, U, NOW, NOW - 120) is False
    assert F.want_full_scan(u, True, U, NOW, NOW - 1000) is False     # older than a fast scan interval, still young enough
    assert F.want_full_scan(u, True, U, NOW, NOW - 1800) is True      # the fast ticks failed for 30 min: scan
    assert F.want_full_scan(u, True, None, NOW, NOW - 5) is True      # a cold start has no universe to re-quote
    assert F.want_full_scan(u, True, U, NOW, 0) is True               # never scanned
    assert F.want_full_scan(u, False, U, NOW, NOW - 900) is True      # the fast tick's rule is untouched
    assert F.want_full_scan(u, False, U, NOW, NOW - 899) is False


def test_the_shipped_config_sets_it_below_the_fast_scan_gap_times_two():
    u = load_cfg()["universe"]
    assert u["slow_full_scan_max_age_s"] >= u["full_scan_every_s"]    # else a slow tick would scan right after a fast scan
    assert u["slow_full_scan_max_age_s"] <= 4 * u["full_scan_every_s"]


def _snapshot(monkeypatch, tmp_path, is_slow, full_ts, light_ok=True, uni=None):
    calls = {"full": 0, "light": 0}
    mk = [mkt("KXWTI-26DEC30-T70")]

    def fake_fetch(cfg, now, must, series_meta, http, far, mx):
        calls["full"] += 1
        return {"ok": True, "markets": mk, "resolved": {}, "rules": {}, "stats": {}, "err": None, "ms": 1}

    def fake_light(cfg, now, universe, must, series_meta, http, mx):
        calls["light"] += 1
        return {"ok": light_ok, "markets": mk if light_ok else [], "resolved": {}, "rules": {}, "stats": {"light": 1},
                "err": None if light_ok else "light re-quote failed", "ms": 1}

    monkeypatch.setattr(F.kalshi, "fetch", fake_fetch)
    monkeypatch.setattr(F.kalshi, "fetch_light", fake_light)
    monkeypatch.setattr(F.kalshi, "fetch_orderbooks", lambda *a, **k: ({}, 0))
    monkeypatch.setattr(F, "_cached", lambda path, now, ttl, fn, default: default)
    monkeypatch.setattr(F, "fetch_trade_prints", lambda cfg, targets, *a, **k: [([], {"pages": 1}) for _ in targets])
    monkeypatch.setattr(F.ext_mod, "fetch", lambda *a, **k: {})
    monkeypatch.setattr(F, "fetch_perp_prints", lambda *a, **k: [])
    c = load_cfg()
    c["perps"] = {}
    carry = {"universe": uni if uni is not None else mk, "full_ts": full_ts}
    snap = F.live_snapshot(c, NOW, tmp_path, carry, is_slow=is_slow, http=lambda *a, **k: {})
    return snap, calls, carry


def test_live_slow_tick_uses_the_light_path_when_the_scan_is_young(monkeypatch, tmp_path):
    snap, calls, carry = _snapshot(monkeypatch, tmp_path, True, NOW - 800)
    assert snap["ok"] and calls == {"full": 0, "light": 1}
    assert carry["full_ts"] == NOW - 800            # a light tick never refreshes the scan clock


def test_live_slow_tick_scans_when_the_scan_is_old_or_missing(monkeypatch, tmp_path):
    snap, calls, carry = _snapshot(monkeypatch, tmp_path, True, NOW - 5000)
    assert calls == {"full": 1, "light": 0} and carry["full_ts"] == NOW
    snap, calls, carry = _snapshot(monkeypatch, tmp_path, True, 0)
    assert calls["full"] == 1


def test_live_slow_tick_falls_back_to_a_full_scan_if_the_light_requote_fails(monkeypatch, tmp_path):
    snap, calls, carry = _snapshot(monkeypatch, tmp_path, True, NOW - 800, light_ok=False)
    assert calls == {"full": 1, "light": 1} and snap["ok"] and carry["full_ts"] == NOW


def test_live_fast_tick_is_unchanged(monkeypatch, tmp_path):
    snap, calls, _ = _snapshot(monkeypatch, tmp_path, False, NOW - 800)
    assert calls == {"full": 0, "light": 1}
    snap, calls, _ = _snapshot(monkeypatch, tmp_path, False, NOW - 901)
    assert calls == {"full": 1, "light": 0}
