"""The hourly perp candles are cleaned on first read and once per content (engine.perptape.cleaned_candles), not on
every tick for every perp. Until 2027-01-02 PerpHistory.__init__ ran clean_candles over the whole candle history of
every perp on each tick: 79% of a fine replay. What must hold: the rows a bot reads are exactly clean_candles(rows)[0],
nothing is shared between two histories, and the look-ahead cut is as it was."""
import json
import marshal

import pytest

from engine import perptape
from engine.adapters import perps as A
from engine.perptape import PerpHistory, cleaned_candles

T, U = "KXWTIFUTURE", "KXTTFFUTURE"
T0 = 1797800400.0


def _rows(n=40, t0=T0, px=0.80):
    """Hourly rows with the venue's two glitches in them: a wick nobody confirms and a close nobody confirms."""
    rows = [[t0 + 3600.0 * i, px, px + 0.01, px - 0.01, px + 0.001 * (i % 5), 10.0 + i] for i in range(n)]
    rows[7][2] = 1.9999                 # a high on a 0.80 hour: clamped
    if n > 22:
        rows[15][3] = rows[15][4] = 0.1     # a low and close of 0.1: the row is dropped
        rows[22][4] = None                  # a candle without a close: passed through
    return rows


@pytest.fixture(autouse=True)
def _fresh_memo():
    perptape._CLEAN_MEMO.clear()
    yield
    perptape._CLEAN_MEMO.clear()


@pytest.fixture
def calls(monkeypatch):
    """Counts the real clean_candles calls made through engine.adapters.perps."""
    seen, real = [], A.clean_candles

    def counted(rows, *a, **k):
        seen.append(len(rows or []))
        return real(rows, *a, **k)

    monkeypatch.setattr(A, "clean_candles", counted)
    return seen


def test_candles_are_exactly_the_old_eager_dict():
    raw = {T: _rows(), U: _rows(12, px=0.70), "EMPTY": [], "JUNK": ["x", None, {"a": 1}, [1, 2]]}
    old = {t: A.clean_candles(r)[0] for t, r in raw.items()}
    assert old[T] != raw[T] and len(old[T]) == len(raw[T]) - 1          # the fixture really has something to clean
    h = PerpHistory({}, {}, {"candles": json.loads(json.dumps(raw))})
    assert dict(h.candles) == old and dict(h.candles.items()) == old
    assert list(h.candles) == list(raw) and len(h.candles) == 4 and T in h.candles and "NOPE" not in h.candles
    assert h.candles.get("NOPE", []) == [] and h.candles.get(T) == old[T]
    with pytest.raises(KeyError):
        h.candles["NOPE"]
    for t in raw:                                                       # same types all the way down, not only ==
        assert marshal.dumps(h.candles[t], 2) == marshal.dumps(old[t], 2)
    for empty in (None, {}, {"candles": None}, {"candles": {}}):
        assert dict(PerpHistory({}, {}, empty).candles) == {}


def test_equal_content_is_cleaned_once_and_changed_content_again(calls):
    raw = {T: _rows(), U: _rows(12, px=0.70)}
    first = PerpHistory({}, {}, {"candles": json.loads(json.dumps(raw))})
    a = first.candles[T]
    assert calls == [40]
    assert first.candles[T] is a and calls == [40]                      # a second read in the same tick: nothing
    for _ in range(5):                                                  # five more ticks: new objects, same content
        h = PerpHistory({}, {}, {"candles": json.loads(json.dumps(raw))})
        assert h.candles[T] == a and h.series(T, res="hourly") == first.series(T, res="hourly")
    assert calls == [40]
    more = json.loads(json.dumps(raw))
    more[T].append([T0 + 3600.0 * 40, 0.8, 0.81, 0.79, 0.8, 1.0])       # the daily refresh added an hour
    assert PerpHistory({}, {}, {"candles": more}).candles[T] == A.clean_candles(more[T])[0]
    assert calls[:2] == [40, 41]
    ints = [[1, 1, 1, 1, 1, 1], [2, 1, 1, 1, 1, 1]]                     # 1 == 1.0 == True, but they are not the same rows
    flts = [[1.0, 1.0, 1.0, 1.0, 1.0, 1.0], [2.0, 1.0, 1.0, 1.0, 1.0, 1.0]]
    n = len(calls)
    ci, cf = cleaned_candles(ints), cleaned_candles(flts)
    assert len(calls) == n + 2
    assert all(type(x) is int for r in ci for x in r) and all(type(x) is float for r in cf for x in r)


def test_a_ticker_nobody_reads_is_never_cleaned(calls):
    h = PerpHistory({}, {}, {"candles": {T: _rows(), U: _rows(12)}}, now=T0 + 3600.0 * 100)
    assert h.series(T, res="tape") == [] and h.series(T, res="bars") == [] and T in h.candles and len(h.candles) == 2
    assert calls == []
    h.series(U, res="hourly")
    assert calls == [12]


def test_nothing_is_shared_between_two_histories_or_with_the_input(calls):
    raw = {T: _rows()}
    want = A.clean_candles(_rows())[0]
    h1 = PerpHistory({}, {}, {"candles": raw})
    got = h1.candles[T]
    got[0][4] = 99.0                    # a reader scribbles on its rows,
    got.pop()
    raw[T][1][4] = 77.0                 # and the caller on the rows it passed in
    h2 = PerpHistory({}, {}, {"candles": {T: _rows()}})
    assert h2.candles[T] == want and h2.candles[T] is not got
    h3 = PerpHistory({}, {}, {"candles": {T: _rows()}})
    assert h3.candles[T] == want and h3.candles[T] is not h2.candles[T]
    assert all(a is not b for a, b in zip(h3.candles[T], h2.candles[T]))


def test_rows_marshal_cannot_encode_are_cleaned_directly(calls):
    class Odd(float):
        pass
    rows = [[T0, 1.0, 1.0, 1.0, Odd(1.0), 1.0], [T0 + 3600, 1.0, 1.0, 1.0, 1.0, 1.0]]
    assert cleaned_candles(rows) == A.clean_candles(rows)[0]
    assert cleaned_candles(rows) == A.clean_candles(rows)[0]
    assert len(calls) == 4 and not perptape._CLEAN_MEMO                 # two here, two for the reference: no memo


def test_the_memo_is_bounded():
    for i in range(perptape.CLEAN_MEMO_MAX + 30):
        cleaned_candles([[T0 + i, 1.0, 1.0, 1.0, 1.0, float(i)]])
    assert len(perptape._CLEAN_MEMO) == perptape.CLEAN_MEMO_MAX
    newest = marshal.dumps([[T0 + perptape.CLEAN_MEMO_MAX + 29, 1.0, 1.0, 1.0, 1.0, float(perptape.CLEAN_MEMO_MAX + 29)]], 2)
    oldest = marshal.dumps([[T0, 1.0, 1.0, 1.0, 1.0, 0.0]], 2)
    assert newest in perptape._CLEAN_MEMO and oldest not in perptape._CLEAN_MEMO


def _eager_hourly(candles, bars, ticker, field, now, open_only=False):
    """series(res='hourly') as it was before the change: every ticker cleaned up front, then cut at now."""
    cleaned = {t: A.clean_candles(r)[0] for t, r in candles.items()}
    col = {"open": 1, "high": 2, "low": 3}.get(field, 4)
    out, last = [], 0
    for row in [r for r in cleaned.get(ticker, []) if r[0] <= now]:
        if row[4] is None:
            continue
        last = row[0]
        if row[col] is not None:
            out.append((row[0], row[col]))
    rows = [r for r in bars.get(ticker, []) if r[0] <= now]
    for row, (op, stale) in zip(rows, perptape.bar_flags(rows)):
        if row[0] > last + 3500 and row[1] is not None and int(row[0]) % 3600 == 0:
            if open_only and (not op or stale):
                continue
            mid, ref = row[1], row[2]
            v = (max(mid, ref) if ref is not None else mid) if field == "high" else \
                (min(mid, ref) if ref is not None else mid) if field == "low" else mid
            out.append((row[0], v))
    return out


def test_hourly_series_and_the_look_ahead_cut_are_as_before():
    candles = {T: _rows(), U: _rows(12, px=0.70)}
    end = T0 + 3600.0 * 39
    bars = {T: [[end + 1800.0 * k, 0.80 + 0.001 * k, 0.80, 0.002, 1] for k in range(1, 13)]}
    for now in (T0 - 1.0, T0, T0 + 3600.0 * 6.5, T0 + 3600.0 * 15, T0 + 3600.0 * 22, end, end + 3600.0 * 3, end + 1e6):
        h = PerpHistory({}, json.loads(json.dumps(bars)), {"candles": json.loads(json.dumps(candles))}, now=now)
        for t in (T, U, "NOPE"):
            for field in ("mid", "open", "high", "low"):
                for oo in (False, True):
                    got = h.series(t, field, "hourly", open_only=oo)
                    assert got == _eager_hourly(candles, bars, t, field, now, oo), (now, t, field, oo)
                    assert all(ts <= now for ts, _ in got)
                    assert h.series(t, field, "hourly", n=3, open_only=oo) == got[-3:]
