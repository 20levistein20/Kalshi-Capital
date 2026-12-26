"""The 3,600-second observation floor on 30-minute bars (engine.perps.min_obs_for) and the what-if's bar stamping.

Inert in production: ENERGY.enabled is false and METALS has no floor (docs/PERPS_SPEC.md)."""
import importlib.util
import json
import pathlib

import pytest

from engine import perps as P

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("funding_whatif", ROOT / "scripts" / "funding_whatif.py")
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)

MON = 1797811200.0          # Monday 2026-12-21 00:00 UTC; the 14:30 ET (EST) instant is 19:30 UTC


def test_min_obs_for_rounds_seconds_up_to_bars_and_keeps_old_behaviour_without_it():
    assert P.min_obs_for({"min_obs": 1}) == 1
    assert P.min_obs_for({}) == 1
    assert P.min_obs_for({"min_obs": 3}) == 3
    assert P.min_obs_for({"min_obs": 1, "min_open_s": 3600}) == 2          # 3,600 s = 2 thirty-minute bars
    assert P.min_obs_for({"min_obs": 1, "min_open_s": 3601}) == 3          # rounded up
    assert P.min_obs_for({"min_obs": 5, "min_open_s": 3600}) == 5          # the larger wins
    assert P.min_obs_for({"min_open_s": 3600}, sample_s=120.0) == 30       # per-2-minute tape samples
    assert P.min_obs_for({"min_open_s": 0}) == 1


def test_config_floors_are_brent_hh_wti_only_and_energy_stays_off():
    cfg = json.loads((ROOT / "config" / "fund.json").read_text())["perps"]
    en = cfg["funding_commodity"]["ENERGY"]
    assert en["enabled"] is False
    assert "min_open_s" not in cfg["funding_commodity"]["METALS"]
    # WTI: the conflict is two products (2026-12-26 bell E: WTIFUTURE 60 qualifying seconds, WTIPERP 3,600); the engine's
    # KXWTIFUTURE is the future, 60 s rounds up to 1 bar = no floor; Brent and HH 3,600 s = 2 bars; RBOB none
    for tk, want in {"KXWTIFUTURE": 1, "KXBRENTFUTURE": 2, "KXHHGASFUTURE": 2, "KXRBOBFUTURE": 1, "KXDIESELFUTURE": 1}.items():
        assert P.min_obs_for(P.commodity_params(tk, cfg)) == want, tk
        assert W.energy_min_obs(tk, cfg) == want, tk


def _charge(tk, obs_n, cfg):
    inst = MON + 19.5 * 3600.0                    # Monday's 14:30 ET
    obs = [(inst - 600.0 * (i + 1), 0.05) for i in range(obs_n)]
    return P.commodity_charge(tk, 10.0, 2.4, inst - 60.0, inst + 60.0, 0.0, cfg, {tk: obs})


def test_charge_needs_two_open_bars_for_brent_but_one_for_rbob():
    cfg = json.loads((ROOT / "config" / "fund.json").read_text())["perps"]
    cfg = json.loads(json.dumps(cfg))
    cfg["funding_commodity"]["ENERGY"]["holidays_et"] = []
    assert _charge("KXBRENTFUTURE", 1, cfg) == 0.0                         # one open bar: under the floor
    assert _charge("KXBRENTFUTURE", 2, cfg) == pytest.approx(10.0 * 0.01)  # two: mean 0.05 clamped to the 0.01 cap
    assert _charge("KXRBOBFUTURE", 1, cfg) == pytest.approx(10.0 * 0.05)   # RBOB has no floor, cap 0.05


def test_whatif_stamps_bars_at_their_end_so_a_window_cannot_see_past_its_instant():
    inst = MON + 19.5 * 3600.0
    # a bar whose slot STARTS at the instant has its value only 30 minutes later: it must not enter that instant's window
    rows = [[inst - 3600.0, 2.50, 2.40, 0.0, 1], [inst, 9.99, 2.40, 0.0, 1]]
    ua = W.usable_bars_abs(rows)
    assert [round(b[0] - inst) for b in ua] == [-1800, 1800]
    in_window = [b for b in ua if inst - 86400.0 < b[0] <= inst]
    assert len(in_window) == 1 and in_window[0][1] == pytest.approx(0.10)
    # through the what-if rule itself: the bar that starts at the instant is not in that instant's window
    nxt = MON + 86400.0 + 19.5 * 3600.0
    bars = [(nxt - 600.0, 0.002, 2.4)]                     # one bar ending 10 min before the instant, premium 0.002
    one = W.new_rule_energy(bars, MON + 86400.0, nxt + 1, 0.0001, 0.05)
    assert one[W.et_date(nxt)] == pytest.approx(0.002 / 2.4)
    late = [(nxt + 1800.0, 9.0, 2.4)]                      # only a bar that ENDS after the instant: nothing to charge
    assert W.new_rule_energy(late, MON + 86400.0, nxt + 1, 0.0001, 0.05)[W.et_date(nxt)] == 0.0


def test_whatif_energy_floor_zeroes_a_one_bar_window_only_when_min_obs_is_two():
    nxt = MON + 86400.0 + 19.5 * 3600.0
    one_bar = [(nxt - 600.0, 0.05, 2.4)]
    assert W.new_rule_energy(one_bar, MON + 86400.0, nxt + 1, 0.0001, 0.05, min_obs=2)[W.et_date(nxt)] == 0.0
    assert W.new_rule_energy(one_bar, MON + 86400.0, nxt + 1, 0.0001, 0.05, min_obs=1)[W.et_date(nxt)] > 0.0
    two_bars = [(nxt - 2400.0, 0.05, 2.4), (nxt - 600.0, 0.05, 2.4)]
    assert W.new_rule_energy(two_bars, MON + 86400.0, nxt + 1, 0.0001, 0.05, min_obs=2)[W.et_date(nxt)] > 0.0


def test_whatif_old_rule_uses_only_bars_that_ended_by_the_instant():
    pc = {"funding_hours_et": [0, 8, 16], "funding_deadband": 0.0001, "funding_cap_frac": 0.02}
    t = P.funding_instants(MON, MON + 86400.0, pc)[0]
    ended = [(t - 600.0, 0.01)]                            # ended 10 min before
    assert W.old_rule(ended, t - 1.0, t + 1.0, pc)
    assert not W.old_rule([(t - 1801.0, 0.01)], t - 1.0, t + 1.0, pc)   # ended more than 30 min before: stale
    assert not W.old_rule([(t + 600.0, 0.01)], t - 1.0, t + 1.0, pc)    # ends after the instant: not known yet


def test_wti_future_floor_is_sixty_seconds_which_is_one_bar_and_good_friday_2027_is_a_holiday():
    """The WTI 60-vs-3,600 conflict is two filings for two products (ptc10072632195 WTIFUTURE: 60; ptc10202635057 WTIPERP:
    3,600); KXWTIFUTURE carries the future's 60 s, which is one 30-minute bar: byte-for-byte the old behaviour. Good Friday
    2027-03-26 (CME: 'No trading for Friday March 26th trade date'; ICE Europe: closed) is a no-transfer day for both classes."""
    cfg = json.loads((ROOT / "config" / "fund.json").read_text())["perps"]
    prm = P.commodity_params("KXWTIFUTURE", cfg)
    assert prm["min_open_s"] == 60 and P.min_obs_for(prm) == 1
    fc = cfg["funding_commodity"]
    assert "2027-03-26" in fc["ENERGY"]["holidays_et"] and "2027-03-26" in fc["METALS"]["holidays_et"]
    assert fc["ENERGY"]["enabled"] is False
