"""scripts/funding_whatif.py --energy: the once-a-day 14:30 ET energy rule in contract dollars (read-only measurement)."""
import importlib.util
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("funding_whatif", ROOT / "scripts" / "funding_whatif.py")
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)

# Monday 2026-12-21 00:00 UTC; the 14:30 ET instants (EST, UTC-5) are 19:30 UTC on weekdays
MON = 1797811200.0 - 0.0


def _bars(prem, ref=2.40, start=None, n=60, step=1800.0):
    t0 = (start if start is not None else MON)
    return [(t0 + i * step, prem, ref) for i in range(n)]


def test_terms_are_dollars_per_contract_and_diesel_is_the_flagged_assumption():
    assert set(W.ENERGY) == {"KXWTIFUTURE", "KXBRENTFUTURE", "KXHHGASFUTURE", "KXRBOBFUTURE", "KXDIESELFUTURE"}
    assert W.ENERGY["KXRBOBFUTURE"] == (0.0001, 0.05)       # $0.0001/gal and $0.05/gal, contract = 1 gal
    assert W.ENERGY["KXWTIFUTURE"] == (0.0001, 0.01)        # $0.01/bbl and $1.00/bbl, contract = 0.01 bbl
    assert W.ENERGY["KXHHGASFUTURE"] == (0.0001, 0.01)      # $0.001 and $0.10 per MMBtu, contract = 0.1 MMBtu
    assert (W.ENERGY_HOUR_ET, W.ENERGY_MIN_ET) == (14, 30)


def test_mean_premium_over_reference_one_charge_per_weekday():
    bars = _bars(0.0050, ref=2.50, n=300)
    out = W.new_rule_energy(bars, MON + 2 * 86400.0, MON + 5 * 86400.0, 0.0001, 0.05)
    assert out and all(abs(v - 0.0050 / 2.50) < 1e-12 for v in out.values())


def test_deadband_zeroes_and_cap_clamps_in_dollars():
    inside = W.new_rule_energy(_bars(0.00005, n=300), MON + 2 * 86400.0, MON + 5 * 86400.0, 0.0001, 0.05)
    assert inside and all(v == 0.0 for v in inside.values())
    big = W.new_rule_energy(_bars(0.90, n=300), MON + 2 * 86400.0, MON + 5 * 86400.0, 0.0001, 0.05)
    assert all(abs(v - 0.05 / 2.40) < 1e-12 for v in big.values())
    neg = W.new_rule_energy(_bars(-0.90, n=300), MON + 2 * 86400.0, MON + 5 * 86400.0, 0.0001, 0.05)
    assert all(abs(v + 0.05 / 2.40) < 1e-12 for v in neg.values())


def test_no_weekend_charge_and_empty_window_is_zero():
    out = W.new_rule_energy(_bars(0.01, n=600), MON, MON + 12 * 86400.0, 0.0001, 0.05)
    for d in out:                                                   # ET dates are Mon-Fri only
        import datetime
        assert datetime.date.fromisoformat(d).weekday() < 5
    gap = W.new_rule_energy([], MON, MON + 4 * 86400.0, 0.0001, 0.05)
    assert all(v == 0.0 for v in gap.values())
