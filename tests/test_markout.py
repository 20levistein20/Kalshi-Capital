"""scripts/markout.py: the side rule, the six books, the marks, the unit and the verdict, on frames written by hand."""
import math
import pathlib
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import markout as M  # noqa: E402

T0 = 1798329600.0                      # 2026-12-27 00:00:00Z
DAY = 86400.0


def row(mid="K:KXGOLDD-E1-A", yb=0.40, ya=0.44, vol=0.0, last=None, close=T0 + 5 * 3600, pv=None, **kw):
    m = {"id": mid, "event": "K:KXGOLDD-E1", "series": "KXGOLDD", "und": "GOLD", "close": close, "yb": yb, "ya": ya,
         "ybs": 50, "yas": 30, "vol": vol, "last": last, "tick": 0.01, "fee": ["k", 1.0, 0]}
    if pv is not None:
        m["pv"] = pv
    m.update(kw)
    return m


def fr(ts, *rows):
    return {"ts": ts, "ok": True, "markets": list(rows)}


def fee_c(px):
    """The taker fee in cents a contract on a lot of 100 (ceil to the cent on the lot)."""
    return math.ceil(0.07 * 100 * px * (1 - px) * 100 - 1e-9) / 100.0


def test_side_is_read_from_last_against_the_book_before():
    frames = [fr(T0, row(vol=100)),
              fr(T0 + 120, row(vol=130, last=0.40, yb=0.39, ya=0.43)),        # at the old bid: a taker sold
              fr(T0 + 240, row(vol=150, last=0.43, yb=0.40, ya=0.44)),        # at the old ask: a taker bought
              fr(T0 + 360, row(vol=160, last=0.42, yb=0.40, ya=0.44)),        # inside the old spread
              fr(T0 + 480, row(vol=160, last=0.42)),                          # no step
              fr(T0 + 1000, row(vol=170, last=0.40)),                         # the book before is 520 s old
              fr(T0 + 1120, row(vol=175, last=None)),                         # no last price
              fr(T0 + 1240, row(vol=180, last=1.0))]                          # a last price that is no price
    steps, drops = M.collect(frames, horizons=())
    assert [(s["s"], s["n"], s["p"]) for s in steps] == [(-1, 30.0, 0.40), (1, 20.0, 0.43)]
    assert steps[0]["q0"] == 50 and steps[1]["q0"] == 30                      # the queue at the touch that was hit
    assert (steps[0]["yb0"], steps[0]["ya0"], steps[0]["yb"], steps[0]["ya"]) == (0.40, 0.44, 0.39, 0.43)
    assert drops == {"old_book": 1, "no_last": 2, "inside": 1, "one_sided": 0, "duplicate": 0}


def test_a_step_row_uses_its_own_pv_and_an_old_pv_is_refused():
    pv = [T0 + 1680, 500, 0.60, 0.62, 40, 25, 0.61]
    frames = [fr(T0, row(vol=100)),                                           # a full frame, 30 minutes before
              fr(T0 + 1800, row(vol=520, last=0.62, yb=0.61, ya=0.63, pv=pv))]
    steps, drops = M.collect(frames, horizons=())
    assert len(steps) == 1 and steps[0]["far"] and steps[0]["n"] == 20 and steps[0]["s"] == 1 and steps[0]["q0"] == 25
    old = [T0, 500, 0.60, 0.62, 40, 25, 0.61]                                 # a memory carried across a restart
    steps, drops = M.collect([fr(T0 + 1800, row(vol=520, last=0.62, pv=old))], horizons=())
    assert steps == [] and drops["old_book"] == 1


def test_the_same_tick_in_a_full_and_a_fine_frame_is_one_step_and_one_sided_books_take_their_side_only():
    pv = [T0 + 1680, 500, 0.60, 0.62, 40, 25, 0.61]
    frames = [fr(T0 + 1800, row(vol=520, last=0.62, yb=0.61, ya=0.63)),       # the full frame first: no fresh book
              fr(T0 + 1800.4, row(vol=520, last=0.62, yb=0.61, ya=0.63, pv=pv))]
    steps, drops = M.collect(frames, horizons=())
    assert len(steps) == 1 and drops["old_book"] == 0
    steps, drops = M.collect(list(reversed(frames))[:1] + [fr(T0 + 1801, row(vol=520, last=0.62))], horizons=())
    assert len(steps) == 1
    one = [fr(T0, row(vol=10, yb=0.99, ya=None)), fr(T0 + 120, row(vol=20, last=0.98, yb=0.99, ya=None)),
           fr(T0 + 240, row(vol=30, last=0.995, yb=0.99, ya=None))]
    steps, drops = M.collect(one, horizons=())
    assert [s["s"] for s in steps] == [-1] and drops["one_sided"] == 1


def test_a_second_row_of_the_same_tick_is_not_a_second_step():
    """P8 request 2026-12-30: a far market that traded on two consecutive ticks has a book from the row before, so the
    full frame gives a step (far=False) and the same tick's fine volume-step row gives it again (far=True)."""
    pv = [T0 + 1680, 500, 0.60, 0.62, 40, 25, 0.61]
    first = row(vol=500, yb=0.60, ya=0.62)
    full = row(vol=520, last=0.62, yb=0.61, ya=0.63)
    fine = row(vol=520, last=0.62, yb=0.61, ya=0.63, pv=pv)
    frames = [fr(T0 + 1680, first), fr(T0 + 1800, full), fr(T0 + 1800, fine)]
    steps, drops = M.collect(frames, horizons=(120,))
    assert len(steps) == 1 and steps[0]["far"] is False and steps[0]["n"] == 20 and drops["duplicate"] == 1
    assert len(M.collect(frames, horizons=(120,))[0]) == 1
    # the fine frame's own timestamp a fraction of a second later is the same tick; two minutes later is not
    steps, drops = M.collect([fr(T0 + 1680, first), fr(T0 + 1800, full), fr(T0 + 1800.4, fine)], horizons=())
    assert len(steps) == 1 and drops["duplicate"] == 1
    later = row(vol=540, last=0.63, yb=0.62, ya=0.64, pv=[T0 + 1800, 520, 0.61, 0.63, 40, 25, 0.62])
    steps, drops = M.collect(frames + [fr(T0 + 1920, later)], horizons=())
    assert len(steps) == 2 and drops["duplicate"] == 1 and steps[1]["n"] == 20 and steps[1]["far"] is True
    # a step is kept once for its marks too: one mark, not two
    mark = fr(T0 + 1800 + 130, row(vol=520, yb=0.62, ya=0.64))
    steps, _ = M.collect(frames + [mark], horizons=(120,))
    assert len(steps) == 1 and list(steps[0]["marks"]) == [120]


def test_a_drop_is_counted_once_per_tick_and_a_later_row_can_still_make_the_step():
    pv = [T0 + 1680, 500, 0.60, 0.62, 40, 25, 0.61]
    old_first = row(vol=500, yb=0.60, ya=0.62)
    # the full frame's own book is 1,700 s old (a slow tick before), the fine row carries the tick before's book
    frames = [fr(T0, old_first), fr(T0 + 1800, row(vol=520, last=0.62, yb=0.61, ya=0.63)),
              fr(T0 + 1800, row(vol=520, last=0.62, yb=0.61, ya=0.63, pv=pv))]
    steps, drops = M.collect(frames, horizons=())
    assert len(steps) == 1 and steps[0]["far"] is True and drops["old_book"] == 0 and drops["duplicate"] == 0
    # the full row is a drop (old book) and the fine row a different drop (inside): one drop, the exact book's
    pv_in = [T0 + 1680, 500, 0.60, 0.64, 40, 25, 0.61]
    frames = [fr(T0, row(vol=500, yb=0.60, ya=0.64)),
              fr(T0 + 1800, row(vol=520, last=0.62, yb=0.61, ya=0.63)),
              fr(T0 + 1800, row(vol=520, last=0.62, yb=0.61, ya=0.63, pv=pv_in))]
    steps, drops = M.collect(frames, horizons=())
    assert steps == [] and drops["old_book"] == 0 and drops["inside"] == 1 and drops["duplicate"] == 0   # the exact book wins


def test_the_six_books_on_one_step_by_hand():
    # the book before 0.40 / 0.44 (50 at the bid), a taker sells 80 at 0.40, the row shows 0.38 / 0.42, 10 minutes
    # later 0.35 / 0.37, and the market settles NO
    frames = [fr(T0, row(vol=100)),
              fr(T0 + 120, row(vol=180, last=0.40, yb=0.38, ya=0.42)),
              fr(T0 + 720, row(vol=180, last=0.40, yb=0.35, ya=0.37))]
    steps, _ = M.collect(frames, horizons=(600,))
    st = steps[0]
    assert st["marks"][600.0] == (600.0, 0.35, 0.37)
    r = M.pnl(st, {st["id"]: [0.0, T0 + 6 * 3600]}, None, (600,))
    assert r["lag"] == {"+0": 0.0, "+600": 600.0}
    at0, at600, res = r["+0"], r["+600"], r["settle"]
    assert at0["aggr"] == pytest.approx(100 * (0.40 - 0.40) - fee_c(0.40))            # sold at 0.40, mid 0.40
    assert at600["aggr"] == pytest.approx(100 * (0.40 - 0.36) - fee_c(0.40))          # sold at 0.40, mid 0.36
    assert at600["mk@touch"] == pytest.approx(100 * (0.36 - 0.40))                    # bought at the old bid, no maker fee
    assert at600["join"] == at600["mk@touch"]
    assert at600["mk+1"] == pytest.approx(100 * (0.36 - 0.41))                        # bought one tick inside
    assert at600["mk+1 exit"] == pytest.approx(100 * (0.35 - 0.41))                   # the long is sold at the bid
    assert at600["follow"] == pytest.approx(100 * (0.38 - 0.36) - fee_c(0.38))        # sells YES at the row's bid
    assert at600["fade"] == pytest.approx(100 * (0.36 - 0.42) - fee_c(0.42))          # buys YES at the row's ask
    assert res["aggr"] == pytest.approx(100 * 0.40 - fee_c(0.40)) and res["mk+1"] == pytest.approx(-41.0)
    assert res["fade"] == pytest.approx(-42.0 - fee_c(0.42)) and "mk+1 exit" not in res
    assert M.weight(st, "aggr", 100) == 80 and M.weight(st, "join", 100) == 30        # 80 traded, 50 were ahead
    assert M.weight(st, "join", 20) == 20 and M.weight(st, "aggr", 0) == 80
    st2 = dict(st, n=40.0)
    assert M.weight(st2, "join", 100) == 0                                            # the step did not clear the queue


def test_a_one_tick_spread_has_no_improved_quote_and_a_taker_buy_mirrors_the_books():
    frames = [fr(T0, row(vol=100, yb=0.50, ya=0.51)),
              fr(T0 + 120, row(vol=110, last=0.51, yb=0.51, ya=0.52))]
    steps, _ = M.collect(frames, horizons=())
    e = M.entries(steps[0])
    assert "mk+1" not in e and e["mk@touch"][:2] == (0.51, -1) and e["aggr"][:2] == (0.51, 1)
    assert e["follow"][:2] == (0.52, 1) and e["fade"][:2] == (0.51, -1)
    wide = [fr(T0, row(vol=100, yb=0.50, ya=0.54)), fr(T0 + 120, row(vol=110, last=0.54, yb=0.52, ya=0.56))]
    steps, _ = M.collect(wide, horizons=())
    assert M.entries(steps[0])["mk+1"][:2] == (pytest.approx(0.53), -1)               # an offer one tick under the ask


def test_a_horizon_mark_is_the_first_row_at_or_after_it_and_never_one_too_late_or_one_sided():
    base = [fr(T0, row(vol=100)), fr(T0 + 120, row(vol=110, last=0.44, yb=0.42, ya=0.46))]
    late = base + [fr(T0 + 120 + 300, row(vol=110, yb=0.43, ya=0.47)),                # before +600: not the mark
                   fr(T0 + 120 + 900, row(vol=110, yb=0.50, ya=0.54)),
                   fr(T0 + 120 + 1000, row(vol=110, yb=0.60, ya=0.64))]
    st = M.collect(late, horizons=(600,))[0][0]
    assert st["marks"] == {600.0: (900.0, 0.50, 0.54)}
    far = base + [fr(T0 + 120 + 600 + M.MARK_WAIT_S + 5, row(vol=110, yb=0.50, ya=0.54))]
    assert M.collect(far, horizons=(600,))[0][0]["marks"] == {}
    blank = base + [fr(T0 + 120 + 700, row(vol=110, yb=0.50, ya=None)), fr(T0 + 120 + 820, row(vol=110, yb=0.5, ya=0.6))]
    assert M.collect(blank, horizons=(600,))[0][0]["marks"] == {}                     # no waiting for a better row
    assert "+600" not in M.pnl(M.collect(blank, horizons=(600,))[0][0], {}, None, (600,))


def _days(n, move, settle=None, close_in=5 * 3600):
    """n trade days, one step a day: a taker sells 20 at the old bid 0.40 (queue 5), and 10 minutes later the mid has
    moved by `move[i]`. Returns (frames, outcomes)."""
    frames, out = [], {}
    for i in range(n):
        t, mid = T0 + i * DAY, f"K:KXGOLDD-E{i}-A"
        kw = dict(mid=mid, close=t + close_in, event=f"K:KXGOLDD-E{i}", ybs=5)
        frames += [fr(t, row(vol=100, **kw)), fr(t + 120, row(vol=120, last=0.40, yb=0.40, ya=0.44, **kw)),
                   fr(t + 720, row(vol=120, yb=0.40 + move[i], ya=0.44 + move[i], **kw))]
        if settle is not None:
            out[mid] = [settle[i], t + close_in + 60]
    return frames, out


def test_the_unit_is_the_day_and_the_cap_weighs_a_step():
    move = [0.02, 0.04, 0.03]
    frames, out = _days(3, move, settle=[1.0, 1.0, 0.0])
    big = fr(T0 + 240, row(mid="K:KXGOLDD-E0-B", vol=0, close=T0 + 5 * 3600))
    frames = sorted(frames + [big, fr(T0 + 360, row(mid="K:KXGOLDD-E0-B", vol=1000, last=0.40, yb=0.40, ya=0.44,
                                                    close=T0 + 5 * 3600)),
                              fr(T0 + 960, row(mid="K:KXGOLDD-E0-B", vol=1000, yb=0.50, ya=0.54, close=T0 + 5 * 3600))],
                    key=lambda f: f["ts"])
    steps, _ = M.collect(frames, horizons=(600,))
    cs = M.cells(steps, out, None, "series", None, 100.0, (600,))
    c = cs[("KXGOLDD", None)]
    assert c["steps"] == 4 and c["days"] == 3 and c["contracts"] == 1060
    r = c["marks"]["+600"]["mk@touch"]
    day0 = (20 * 4.0 + 100 * 12.0) / 120.0            # day 0: 20 lots at +4c (mid 0.44 against 0.40), 1,000 capped to 100 at +12c
    assert r["days"] == 3 and r["pos"] == 3 and r["mean"] == pytest.approx((day0 + 6.0 + 5.0) / 3.0)
    xs = [day0, 6.0, 5.0]
    sd = (sum((x - sum(xs) / 3) ** 2 for x in xs) / 2) ** 0.5
    assert r["t"] == pytest.approx((sum(xs) / 3) / (sd / 3 ** 0.5))
    uncapped = M.cells(steps, out, None, "series", None, 0, (600,))[("KXGOLDD", None)]["marks"]["+600"]["mk@touch"]
    assert uncapped["mean"] == pytest.approx(((20 * 4.0 + 1000 * 12.0) / 1020.0 + 6.0 + 5.0) / 3.0)
    s = c["marks"]["settle"]["mk@touch"]              # by close day: +60c, +60c, -40c
    assert s["days"] == 3 and s["pos"] == 2 and s["mean"] == pytest.approx((60 + 60 - 40) / 3.0)
    j = c["marks"]["+600"]["join"]                    # 15 of each small step is left after the queue of 5
    assert j["days"] == 3 and j["w"] == pytest.approx(15 * 3 + 100)
    by_dir = M.cells(steps, out, None, "all", "dir", 100.0, (600,))
    assert list(by_dir) == [("all", "taker sold YES")]


def test_settle_is_clustered_by_the_close_day_not_the_trade_day():
    frames, out = _days(3, [0.01, 0.01, 0.01], settle=[1.0, 0.0, 1.0], close_in=40 * 3600)
    frames2, out2 = _days(2, [0.01, 0.01], settle=[1.0, 1.0], close_in=16 * 3600)     # these close a day earlier
    for f in frames2:
        for m in f["markets"]:
            m["id"] += "x"
    out.update({k + "x": v for k, v in out2.items()})
    steps, _ = M.collect(sorted(frames + frames2, key=lambda f: f["ts"]), horizons=(600,))
    c = M.cells(steps, out, None, "series", None, 100.0, (600,))[("KXGOLDD", None)]
    assert c["marks"]["+600"]["aggr"]["days"] == 3
    assert c["marks"]["settle"]["aggr"]["days"] == 4          # closes on 12-27 and 12-28 (x) and 12-28, 12-29, 12-30


def test_the_verdict_is_fixed_in_code():
    assert M.bar(1) == 3.0 and M.bar(400) > 3.0
    few, out = _days(4, [0.03, 0.04, 0.03, 0.05], settle=[1.0] * 4)
    c = M.cells(M.collect(few, horizons=(600,))[0], out, None, "series", None, 100.0, (600,))[("KXGOLDD", None)]
    assert M.verdict(c, 4).startswith("TOO FEW DAYS (4 of 6): count nothing")
    move = [0.03, 0.04, 0.03, 0.05, 0.04, 0.03, 0.04]
    good, out = _days(7, move, settle=[1.0] * 7)
    c = M.cells(M.collect(good, horizons=(600,))[0], out, None, "series", None, 100.0, (600,))[("KXGOLDD", None)]
    v = M.verdict(c, 4)
    assert "LEAD mk+1" in v and "LEAD join" in v and "needs the queue" in v and "CLOSED follow" in v
    assert "[4 looks, bar |t| 3.00" in v
    lost, out = _days(7, move, settle=[0.0] * 7)              # paid at the mark, lost held to the result
    c = M.cells(M.collect(lost, horizons=(600,))[0], out, None, "series", None, 100.0, (600,))[("KXGOLDD", None)]
    v = M.verdict(c, 4)
    assert "LEAD" not in v and "not a lead, mk+1" in v and "held to the result" in v
    noise, out = _days(7, [0.03, -0.04, 0.03, -0.05, 0.04, -0.03, 0.0], settle=[1.0, 0.0] * 3 + [1.0])
    c = M.cells(M.collect(noise, horizons=(600,))[0], out, None, "series", None, 100.0, (600,))[("KXGOLDD", None)]
    assert M.verdict(c, 4).startswith("CLOSED follow") or M.verdict(c, 4).startswith("not told apart from zero")
    assert "LEAD" not in M.verdict(c, 4)
    b = M.brief({("KXGOLDD", None): c}, 600)
    assert len(b) == 3 and b[1].startswith("KXGOLDD") and "looks" in b[2] and "[" not in b[1].split("verdict")[-1][-40:]
    lines = M.render({("KXGOLDD", None): c}, 600, (600,))
    assert lines[0].startswith("== KXGOLDD: 7 steps") and any("t" in ln and "+600" in ln for ln in lines)


def test_splits_and_the_cli_on_an_empty_ledger(tmp_path, capsys):
    st = {"ts": T0, "close": T0 + 2 * 3600, "p": 0.9, "yb0": 0.88, "ya0": 0.91, "tick": 0.01, "s": 1, "n": 250.0}
    assert [M.split_of(st, k) for k in M.SPLITS] == ["close in 0-3 h", "over 85c", "3+ ticks", "taker bought YES", "100+"]
    assert M.split_of(dict(st, close=T0 + 30 * 3600, p=0.1, ya0=0.89, n=3.0), "ttc") == "1-7 d"
    assert M.split_of(dict(st, ya0=None), "spread") == "one-sided"
    assert M.main(["--data", str(tmp_path)]) == 0
    assert "nothing to measure" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        M.main(["--data", str(tmp_path), "--h", "120,600", "--mark", "300"])
    assert time.strftime("%Y-%m-%d", time.gmtime(M._ts("2026-12-27T00:00"))) == "2026-12-27"
