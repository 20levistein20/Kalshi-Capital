"""scripts/perp_markout.py: the taker-signed markout of recorded perp prints against the quote tape. Synthetic prints and
tapes only (the real recorder has only just started): look-ahead guard, a hand-computed three-print example, side None,
the empty-tape message, the fixed verdict, slot clustering, the open-only rule and an end-to-end run on files in the
engine's own layout."""
import gzip
import json
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import perp_markout as M  # noqa: E402
from engine import panel, perptape  # noqa: E402

T0 = 1_800_000_000.0                      # 2027-01-15 08:00:00 UTC, an exact multiple of 1800 s (a slot start)
assert T0 % 1800 == 0 and T0 % 86400 != 0


def tape(mid_at, lo, hi, step=120.0, half=0.05):
    """Tape rows [ts, bid, ask, last, ref] every `step` s from T0 + lo to T0 + hi (inclusive), mid from mid_at(rel_ts)."""
    out, t = [], lo
    while t <= hi:
        m = mid_at(t)
        out.append([T0 + t, round(m - half, 6), round(m + half, 6), m, m])
        t += step
    return out


def pr(rel, px, n, side, i=None):
    return {"t": "KX", "ts": T0 + rel, "px": px, "n": n, "side": side, "id": i}


def run(prints, rows, hs=(15,), bars=None, **kw):
    return M.analyse(prints, rows, bars, horizons=hs, **kw)


# ------------------------------------------------------------------------------------------------ (1) look-ahead

def test_a_tape_row_stamped_at_the_prints_own_ts_is_never_the_mid_before():
    # mid is 10.00 until the row at rel 1200, which jumps to 11.00; the print is stamped exactly 1200
    rows = tape(lambda t: 10.0 if t < 1200 else 11.0, 0, 3000)
    r = run([pr(1200, 10.0, 1, "buy")], rows, hs=(5,))
    k = r["horizons"][5]
    # mid0 = the row at 1080 (10.00); mid at +5 min = the row at 1440 (11.00): +1000 bps, not the 0 a look-ahead gives
    assert k["taker"]["mean_cw"] == pytest.approx(1000.0)
    assert k["capture"]["mean_cw"] == pytest.approx(0.0)
    # and a row AFTER the print never serves as mid0: with the only rows at or after the print, the print is excluded
    r2 = run([pr(1200, 10.0, 1, "buy")], [row for row in rows if row[0] >= T0 + 1200], hs=(5,))
    assert r2["no_mid_before"] == 1 and r2["horizons"][5]["net_ex"]["n"] == 0


def test_mid_before_older_than_ten_minutes_is_excluded_and_counted():
    rows = tape(lambda t: 10.0, 0, 360) + tape(lambda t: 10.0, 2000, 4000)     # newest row before the prints: rel 360
    r = run([pr(961, 10.0, 1, "buy"), pr(1500, 10.0, 1, "sell")], rows, hs=(5,))
    assert r["no_mid_before"] == 2 and r["signed"] == 0          # 601 s and 1140 s old
    ok = run([pr(960, 10.0, 1, "buy")], rows, hs=(5,))
    assert ok["no_mid_before"] == 0 and ok["signed"] == 1        # exactly 600 s old still counts


def test_horizon_not_yet_in_the_tape_and_a_stale_mid_at_plus_h_are_excluded_and_counted():
    rows = tape(lambda t: 10.0, 0, 1000)                # tape ends at rel 1000
    r = run([pr(600, 10.0, 1, "buy")], rows, hs=(5, 15))
    assert r["horizons"][5]["tape_not_reached"] == 0 and r["horizons"][5]["net_ex"]["n"] == 1    # 600 + 300 = 900 <= 1000
    assert r["horizons"][15]["tape_not_reached"] == 1 and r["horizons"][15]["net_ex"]["n"] == 0   # 600 + 900 = 1500 > 1000
    # a tape that reaches +h but whose last usable row is 20 minutes older than +h (the market was closed): no fresh mid
    closed = tape(lambda t: 10.0, 0, 600) + [[T0 + t, None, None, 10.0, 10.0] for t in range(720, 3000, 120)]
    r2 = run([pr(600, 10.0, 1, "buy")], closed, hs=(15,))
    assert r2["horizons"][15]["no_fresh_mid_at_h"] == 1 and r2["horizons"][15]["net_ex"]["n"] == 0


# ------------------------------------------------------------------------------------------------ (2) hand-computed

def three_prints():
    # mid schedule (rel seconds), bid/ask = mid -/+ 0.05:   10.00 until 1200, 10.10 until 2400, 10.00 until 3600,
    #                                                       9.90 until 4800, 10.00 until 5400, 10.05 after
    def mid(t):
        return (10.0 if t < 1200 else 10.1 if t < 2400 else 10.0 if t < 3600 else 9.9 if t < 4800 else 10.0 if t < 5400 else 10.05)
    rows = tape(mid, 0, 7200)
    prints = [pr(1000, 10.05, 3, "buy"), pr(3000, 9.98, 1, "sell"), pr(5000, 10.02, 4, "buy")]
    return prints, rows


def test_three_prints_match_the_hand_computation_exactly():
    # h = 15 min = 900 s, maker fee 5 bp.  The row before each print and the row at or before ts + 900:
    #  P1 buy  3 @ 10.05, ts 1000: mid0 = row 960 = 10.00; mid_h = row 1800 = 10.10
    #        taker = +1 x (10.10 - 10.00) / 10.00 x 1e4 = +100 bp;  capture = +1 x (10.05 - 10.00) / 10.00 x 1e4 = +50 bp
    #  P2 sell 1 @ 9.98,  ts 3000: mid0 = row 2880 = 10.00; mid_h = row 3840 = 9.90
    #        taker = -1 x (9.90 - 10.00) / 10.00 x 1e4 = +100 bp; capture = -1 x (9.98 - 10.00) / 10.00 x 1e4 = +20 bp
    #  P3 buy  4 @ 10.02, ts 5000: mid0 = row 4920 = 10.00; mid_h = row 5880 = 10.05
    #        taker = +1 x (10.05 - 10.00) / 10.00 x 1e4 = +50 bp;  capture = +1 x (10.02 - 10.00) / 10.00 x 1e4 = +20 bp
    #  taker markout   count-weighted (100 + 100 + 50) / 3 = 83.3333;  size-weighted (3x100 + 1x100 + 4x50) / 8 = 75
    #  maker -markout  -83.3333 / -75;   net of 5 bp (ex-spread)  -88.3333 / -80
    #  capture         count (50 + 20 + 20) / 3 = 30;  size (3x50 + 1x20 + 4x20) / 8 = 31.25
    #  all-in net      per print -100+50-5 = -55, -100+20-5 = -85, -50+20-5 = -35:
    #                  count -175 / 3 = -58.3333;  size (3x-55 + -85 + 4x-35) / 8 = -390 / 8 = -48.75
    #  three prints in three different 30-minute slots (rel 1000, 3000, 5000 -> slots 0, 1, 2), one UTC day.
    #  t of the ex-spread net on the slot means [-105, -105, -55]: mean -88.3333, var (2 x 16.667^2 + 33.333^2) / 2 = 833.33,
    #        se = sqrt(833.33 / 3) = 16.6667, t = -88.3333 / 16.6667 = -5.30
    prints, rows = three_prints()
    k = run(prints, rows)["horizons"][15]
    assert (k["net_ex"]["n"], k["net_ex"]["days"], k["net_ex"]["slots"]) == (3, 1, 3)
    assert k["taker"]["mean_cw"] == pytest.approx(250.0 / 3)
    assert k["taker"]["mean_sw"] == pytest.approx(75.0)
    assert k["adverse"]["mean_cw"] == pytest.approx(-250.0 / 3) and k["adverse"]["mean_sw"] == pytest.approx(-75.0)
    assert k["net_ex"]["mean_cw"] == pytest.approx(-265.0 / 3) and k["net_ex"]["mean_sw"] == pytest.approx(-80.0)
    assert k["capture"]["mean_cw"] == pytest.approx(30.0) and k["capture"]["mean_sw"] == pytest.approx(31.25)
    assert k["net_all"]["mean_cw"] == pytest.approx(-175.0 / 3) and k["net_all"]["mean_sw"] == pytest.approx(-48.75)
    assert k["net_ex"]["slot_mean"] == pytest.approx(-265.0 / 3)
    assert k["net_ex"]["t"] == pytest.approx(-5.3, abs=1e-9)
    # the fee is the parameter, not a constant
    k0 = run(prints, rows, maker_bps=0.0)["horizons"][15]
    assert k0["net_ex"]["mean_cw"] == pytest.approx(-250.0 / 3)
    # quoted half-spread: (10.05 - 9.95) / 2 / 10.00 = 50 bp on every print
    assert k["quoted_half_spread"] == pytest.approx(50.0)
    assert k["same_quote_share"] == 0.0


def test_sell_sign_is_the_opposite_of_buy():
    rows = tape(lambda t: 10.0 if t < 1200 else 9.9, 0, 3000)
    buy = run([pr(1000, 10.0, 1, "buy")], rows)["horizons"][15]["taker"]["mean_cw"]
    sell = run([pr(1000, 10.0, 1, "sell")], rows)["horizons"][15]["taker"]["mean_cw"]
    assert buy == pytest.approx(-100.0) and sell == pytest.approx(100.0)


# ------------------------------------------------------------------------------------------------ (3) side None

def test_side_none_is_excluded_from_the_signed_markout_and_counted():
    prints, rows = three_prints()
    extra = prints + [pr(1500, 10.0, 7, None), pr(1600, 10.0, 7, "weird")]
    r = run(extra, rows)
    assert r["side_none"] == 2 and r["signed"] == 3 and r["n_prints"] == 5
    assert r["horizons"][15]["net_ex"]["n"] == 3
    assert r["horizons"][15]["taker"]["mean_sw"] == pytest.approx(75.0)      # the size-7 prints did not move it
    assert r["contracts"] == pytest.approx(8 + 14)                            # but they are in the flow


def test_malformed_prints_are_counted_not_scored():
    rows = tape(lambda t: 10.0, 0, 3000)
    r = run([pr(1000, 0.0, 1, "buy"), pr(1000, 10.0, 0, "buy"), pr(1000, 10.0, 1, "buy")], rows)
    assert r["malformed"] == 2 and r["horizons"][15]["net_ex"]["n"] == 1


# ------------------------------------------------------------------------------------------------ (4) empty tape

def test_empty_message_names_the_recorder_start(tmp_path, capsys):
    assert M.empty_message(T0) == "no prints recorded yet (recorder started 2027-01-15 08:00:00Z)"
    assert M.empty_message(None).startswith("no prints recorded yet (recorder started unknown")
    st = M.main(["--data", str(tmp_path)])                       # no recorder files at all: must not fail
    out = capsys.readouterr().out
    assert "no prints recorded yet (recorder started" in out and "Traceback" not in out
    assert st["results"] == {}


def test_empty_tape_with_recorder_files_and_out_is_not_written(tmp_path, capsys):
    d = tmp_path / "meta" / "panel" / "perp_prints"
    d.mkdir(parents=True)
    (d / "_state.json").write_text("{}")
    note = tmp_path / "note.md"
    M.main(["--data", str(tmp_path), "--out", str(note)])
    out = capsys.readouterr().out
    assert "no prints recorded yet (recorder started" in out and "oldest recorder file" in out
    assert not note.exists()


def test_ticker_with_no_prints_and_no_tape_does_not_fail():
    r = run([], [])
    assert r["n_prints"] == 0 and r["verdict"] == M.NO_EDGE
    assert M.render_ticker("KX", r)[2] == "no prints recorded for KX."


# ------------------------------------------------------------------------------------------------ (5) the verdict

def slot_sample(n_slots, drifts, side="buy"):
    """One print per 30-minute slot at rel k x 1800 + 610. The tape sits at 100.00 until the print, then every row up to the
    slot's end is 100 x (1 + d_k / 1e4): the taker markout of a buy is exactly d_k bp at every horizon up to 15 min."""
    prints, rows = [], []
    for k in range(n_slots):
        base = k * 1800.0
        d = drifts[k % len(drifts)]
        for off in range(0, 1800, 120):
            m = 100.0 if off <= 610 else 100.0 * (1 + d / 1e4)
            rows.append([T0 + base + off, m - 0.01, m + 0.01, m, m])
        prints.append(pr(base + 610, 100.0, 1, side))
    return prints, rows


def test_verdict_is_fixed_in_code():
    assert M.verdict(None, None) == M.NO_EDGE
    assert M.verdict(29, 50.0) == M.NO_EDGE                       # t is huge, slots are 29
    assert M.verdict(30, 2.99) == M.NO_EDGE and M.verdict(30, -2.99) == M.NO_EDGE
    assert M.verdict(30, 3.0) == "MAKER EDGE POSITIVE"
    assert M.verdict(30, -3.0) == "MAKER EDGE NEGATIVE"
    assert M.verdict(100, 0.5) == M.NO_EDGE
    assert M.verdict(100, None) == M.NO_EDGE


def test_verdict_on_a_tiny_sample_and_flips_only_when_slots_and_t_both_hold():
    drift = [-24, -22, -20, -18, -16]                             # price falls 16-24 bp after a taker buy: maker earns 11-19 net
    tiny = slot_sample(3, drift)
    r = run(*tiny)
    assert r["verdict"] == M.NO_EDGE                              # 3 slots

    p29, r29 = slot_sample(29, drift)
    k29 = run(p29, r29)["horizons"][15]["net_ex"]
    assert k29["slots"] == 29 and abs(k29["t"]) > 3 and run(p29, r29)["verdict"] == M.NO_EDGE      # t passes, slots do not

    p30, r30 = slot_sample(30, drift)
    res = run(p30, r30)
    k30 = res["horizons"][15]["net_ex"]
    assert k30["slots"] == 30 and k30["t"] >= 3.0
    assert k30["mean_cw"] == pytest.approx(20.0 - 5.0, abs=0.5)    # +20 bp adverse in the maker's favour, less the 5 bp fee
    assert res["verdict"] == "MAKER EDGE POSITIVE"

    pn, rn = slot_sample(40, [24, 22, 20, 18, 16])                # price rises after buys: the maker is run over
    assert run(pn, rn)["verdict"] == "MAKER EDGE NEGATIVE"

    pz, rz = slot_sample(40, [20, -20])                           # zero-mean noise: net -5, se 20/sqrt(40): t about -1.6
    z = run(pz, rz)
    assert abs(z["horizons"][15]["net_ex"]["t"]) < 3 and z["verdict"] == M.NO_EDGE

    pc, rc = slot_sample(40, [-20])                               # identical slot means: sd 0, t undefined, never a pass
    c = run(pc, rc)
    assert c["horizons"][15]["net_ex"]["t"] is None and c["verdict"] == M.NO_EDGE


def test_verdict_needs_the_15_minute_horizon_and_the_rendered_line_carries_it():
    p, r = slot_sample(40, [-24, -22, -20, -18, -16])
    res = run(p, r, hs=(5,))
    assert res["verdict"].startswith(M.NO_EDGE) and "15 minute" in res["verdict"]
    full = run(p, r, hs=(1, 5, 15, 30, 60))
    assert full["verdict"] == "MAKER EDGE POSITIVE"
    line = [x for x in M.render_ticker("KX", full) if x.startswith("VERDICT KX")][0]
    assert line.endswith("MAKER EDGE POSITIVE")


# ------------------------------------------------------------------------------------------------ (6) clustering

def test_100_prints_in_one_30_minute_slot_are_one_slot_for_the_t_statistic():
    rows = tape(lambda t: 10.0 if t < 700 else 10.01, 0, 5400)
    prints = [pr(710 + i * 5, 10.0, 1, "buy") for i in range(100)]           # all inside slot 0 (rel 710 .. 1205 < 1800)
    k = run(prints, rows, hs=(5,))["horizons"][5]["net_ex"]
    assert k["n"] == 100 and k["slots"] == 1 and k["days"] == 1
    assert k["t"] is None                                                    # n = 1 slot: no t, whatever the 100 prints say
    assert run(prints, rows, hs=(5, 15))["verdict"] == M.NO_EDGE
    # the t is the t of the slot means, n = slots: 100 prints at +10 in one slot and one print at +20 in another
    items = [(T0 + i, 10.0, 1.0) for i in range(100)] + [(T0 + 1800.0, 20.0, 1.0)]
    s = M.slot_stats(items)
    assert (s["n"], s["slots"]) == (101, 2)
    assert s["slot_mean"] == pytest.approx(15.0)
    assert s["mean_cw"] == pytest.approx((1000 + 20) / 101)                  # the count-weighted mean is a different number
    assert s["t"] == pytest.approx(3.0)                                      # 15 / (sd 7.0711 / sqrt 2) = 3, not 101 prints' t


# ------------------------------------------------------------------------------------------------ open rule, through, flow

def test_only_two_sided_open_quotes_count():
    rows = tape(lambda t: 10.0, 0, 1200)
    rows[3] = [rows[3][0], None, rows[3][2], 10.0, 10.0]                     # a missing bid
    rows[4] = [rows[4][0], rows[4][1], None, 10.0, 10.0]                     # a missing ask
    rows[5] = [rows[5][0], 10.2, 10.1, 10.0, 10.0]                           # crossed
    got = M.usable_quotes(rows)
    assert len(got) == len(rows) - 3 and all(g[1] < g[2] for g in got)
    # a print whose only recent quotes are one-sided has no mid before it
    one = [[T0 + t, None, 10.0, 10.0, 10.0] for t in range(0, 1200, 120)]
    assert run([pr(1000, 10.0, 1, "buy")], one)["no_mid_before"] == 1


def test_the_open_rule_is_the_engines_bar_flags_and_matches_perphistory_open_only():
    S = 1800.0
    bars = [[T0, 10.0, 10.0, 0.1, 1],                  # slot 0 open
            [T0 + S, 10.1, 10.0, 0.1, 0],              # slot 1 closed
            [T0 + 2 * S, 10.2, 10.0, 0.1, 1],          # slot 2 open
            [T0 + 3 * S, 10.2, 10.0, 0.1, 1]]          # slot 3 identical to slot 2: stale (perptape.bar_flags)
    rows = tape(lambda t: 10.0, 0, 5 * 1800 - 120)     # slots 0-4; slot 4 has no bar: kept
    got = {q[0] for q in M.usable_quotes(rows, bars, S)}
    want = {r[0] for r in rows if int((r[0] - T0) // S) in (0, 2, 4)}
    assert got == want
    ph = perptape.PerpHistory(tape={"KX": rows}, bars={"KX": bars}, bar_s=S)
    both = {ts for (ts, _) in ph.series("KX", "bid", "tape", open_only=True)}
    assert got == both                                  # the very rows perptape's own open_only keeps
    # and a print inside the closed slot has no usable mid before it only if nothing earlier is fresh
    r = run([pr(1800 + 1000, 10.0, 1, "buy")], rows, bars=bars, hs=(5,), bar_s=S)
    assert r["no_mid_before"] == 1                      # slot 0's last row is > 600 s before 2800


def test_through_the_quote_share_uses_the_row_before_the_print():
    rows = tape(lambda t: 10.0, 0, 3000, half=0.05)    # bid 9.95 ask 10.05
    prints = [pr(1000, 10.05, 1, "buy"),               # at the ask: not through
              pr(1100, 10.06, 1, "buy"),               # above the ask: through
              pr(1200, 9.94, 1, "sell"),               # below the bid: through
              pr(1300, 9.95, 1, "sell"),               # at the bid: not through
              pr(1400, 10.20, 1, None)]                # side None still counts for this measure
    r = run(prints, rows, hs=(5,))
    assert r["through"] == {"n": 5, "out": 3, "share": 0.6}
    assert r["side_none"] == 1 and r["signed"] == 4


def test_flow_per_hour_and_the_unit_warning():
    rows = tape(lambda t: 10.0, 0, 7200)               # two hours of 2-minute rows
    prints = [pr(600 + 600 * i, 10.0, 2, "buy") for i in range(10)]
    fl = run(prints, rows, hs=(5,), window=(T0, T0 + 7200))["flow"]
    assert fl["prints"] == 10 and fl["contracts"] == 20.0
    assert fl["elapsed_h"] == pytest.approx(2.0) and fl["open_h"] == pytest.approx(2.0)
    assert fl["prints_per_h"] == pytest.approx(5.0) and fl["contracts_per_h"] == pytest.approx(10.0)
    assert fl["prints_per_open_h"] == pytest.approx(5.0)
    # prints in other units than the tape (a x100 mismatch) raise the warning
    bad = run([pr(1000, 1000.0, 1, "buy")], rows, hs=(5,))
    assert bad["px_vs_mid_median_bps"] > M.UNIT_WARN_BPS
    assert "WARNING" in "\n".join(M.render_ticker("KX", bad))


# ------------------------------------------------------------------------------------------------ end to end

def _write_layout(data, prints, rows):
    """Prints in engine/perpprints.py's layout and the tape in perptape's archive layout, in a tmp data dir."""
    d = data / "meta" / "panel" / "perp_prints"
    d.mkdir(parents=True)
    by_day = {}
    for p in prints:
        by_day.setdefault(M.time.strftime("%Y-%m-%d", M.time.gmtime(p["ts"])), []).append(
            [p["t"], p["ts"], p["px"], p["n"], p["side"], p["id"]])
    for day, lines in by_day.items():
        (d / f"{day}.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines))
    a = data / "meta" / "perp_tape_archive"
    a.mkdir(parents=True)
    ad = {}
    for r in rows:
        ad.setdefault(M.time.strftime("%Y-%m-%d", M.time.gmtime(r[0])), []).append([r[0], {"KX": r[1:5]}])
    for day, lines in ad.items():
        with gzip.open(a / f"{day}.jsonl.gz", "wt") as g:
            g.write("".join(json.dumps(x) + "\n" for x in lines))


def test_end_to_end_on_files_in_the_engines_layout(tmp_path, capsys):
    prints, rows = three_prints()
    prints = [dict(p, id=f"id{i}") for i, p in enumerate(prints)]
    prints.append(dict(prints[0]))                                           # a repeated (ticker, id): the reader drops it
    _write_layout(tmp_path, prints, rows)
    assert len(panel.perp_prints(tmp_path)) == 3
    out_md = tmp_path / "out" / "n.md"
    st = M.main(["--data", str(tmp_path), "--ticker", "KX", "--h", "5,15", "--out", str(out_md)])
    out = capsys.readouterr().out
    r = st["results"]["KX"]
    assert r["n_prints"] == 3 and r["horizons"][15]["net_ex"]["n"] == 3
    assert r["horizons"][15]["taker"]["mean_cw"] == pytest.approx(250.0 / 3)
    assert "VERDICT KX (15 min" in out and M.NO_EDGE in out and "Honest limits" in out
    assert "no queue position" in out.lower() and "not a P&L" in out and "Rule used for quotes" in out
    assert out_md.read_text().strip() == out.strip()
    # a ticker with no prints in a data dir that has some
    st2 = M.main(["--data", str(tmp_path), "--ticker", "KXNONE"])
    capsys.readouterr()
    assert st2["results"]["KXNONE"]["n_prints"] == 0
