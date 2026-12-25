"""The perp tape archive (ops/requests/P8-perp-tape-archive.md): rows kept past the rolling 24 h window, verbatim,
idempotent, compressed by day, pruned by age, and read back stitched with the live tape and the recovered stretch."""
import gzip
import json
import pathlib

from engine import perptape
from engine.model import Obj
from engine.perptape import archive_tick, archive_update, coverage, load_archive, stitch, update
from kc_helpers import cfg

D0 = 1798156800          # 2026-12-25T00:00:00Z, a UTC midnight
T = "KXWTIFUTURE"
U = "KXGOLDPERP"


def _cfg(days=120, hours=24):
    c = cfg()
    c["perps"] = dict(c["perps"], tape_archive_days=days, tape_hours=hours)
    return c


def _q(i, base=70.0):
    return Obj({"bid": base + i * 0.01, "ask": base + i * 0.01 + 0.02, "last": base + i * 0.01 + 0.01,
                "ref": base + 0.005, "open": True})


def _upd(data, quotes, now, c):
    """What the runner does on the live ledger: update the tape, then archive it."""
    tape, bars = update(data, quotes, now, c)
    archive_tick(data, tape, now, c)
    return tape, bars


def _ticks(data, n, t0=D0, step=120, c=None):
    c = c or _cfg()
    for i in range(n):
        _upd(data, {"P:" + T: _q(i), "P:" + U: _q(i, 4000.0)}, t0 + i * step, c)


def _arch(data):
    return sorted(p.name for p in (data / "meta" / "perp_tape_archive").iterdir())


def test_archive_is_written_and_matches_the_live_tape_exactly(tmp_path):
    _ticks(tmp_path, 30)
    tape = json.load(open(tmp_path / "meta" / "perp_tape.json"))
    got = load_archive(tmp_path)
    assert set(got) == {T, U}
    for t in (T, U):
        assert got[t] == tape[t]                    # verbatim, in order, nothing extra
    assert _arch(tmp_path) == ["2026-12-25.jsonl", "_last.json"]


def test_rows_survive_the_24h_window(tmp_path):
    c = _cfg(hours=1)                                # a 1 h live window: the tape forgets, the archive must not
    _ticks(tmp_path, 100, c=c)                       # 200 min of ticks
    live = json.load(open(tmp_path / "meta" / "perp_tape.json"))[T]
    assert len(live) < 40
    arch = load_archive(tmp_path)[T]
    assert len(arch) == 100 and arch[0][0] == D0 and arch[-1][0] == D0 + 99 * 120
    assert stitch(tmp_path)[T] == arch               # live rows are a subset: nothing doubled


def test_idempotent_and_no_duplicate_lines(tmp_path):
    _ticks(tmp_path, 10)
    tape = json.load(open(tmp_path / "meta" / "perp_tape.json"))
    before = (tmp_path / "meta" / "perp_tape_archive" / "2026-12-25.jsonl").read_text()
    assert archive_update(tmp_path, tape, D0 + 9 * 120, 120) == 0
    assert (tmp_path / "meta" / "perp_tape_archive" / "2026-12-25.jsonl").read_text() == before


def test_seeds_the_existing_tape_on_first_run(tmp_path):
    _ticks(tmp_path, 20, c=_cfg(days=0))             # archive off: nothing written
    assert not (tmp_path / "meta" / "perp_tape_archive").exists()
    tape = json.load(open(tmp_path / "meta" / "perp_tape.json"))
    assert archive_update(tmp_path, tape, D0 + 20 * 120, 120) == 20
    assert load_archive(tmp_path)[T] == tape[T]


def test_day_rollover_compresses_and_a_day_is_read_back(tmp_path):
    t0 = D0 + 86400 - 600                            # 10 min before midnight
    _ticks(tmp_path, 12, t0=t0)                      # crosses into 12-26
    names = _arch(tmp_path)
    assert "2026-12-25.jsonl.gz" in names and "2026-12-25.jsonl" not in names and "2026-12-26.jsonl" in names
    with gzip.open(tmp_path / "meta" / "perp_tape_archive" / "2026-12-25.jsonl.gz", "rt") as f:
        assert len(f.read().strip().splitlines()) == 5      # rows 0..4 are before midnight
    rows = load_archive(tmp_path)[T]
    assert [r[0] for r in rows] == [t0 + i * 120 for i in range(12)]
    # window arguments are inclusive and honoured
    assert [r[0] for r in load_archive(tmp_path, start=D0 + 86400, end=D0 + 86400 + 120)[T]] == [D0 + 86400, D0 + 86400 + 120]
    assert set(load_archive(tmp_path, tickers={U})) == {U}


def test_prune_drops_old_days_only(tmp_path):
    c = _cfg(days=2)
    for day in range(5):                              # one tick a day for 5 days
        _upd(tmp_path, {"P:" + T: _q(day)}, D0 + day * 86400 + 60, c)
    names = [n for n in _arch(tmp_path) if n != "_last.json"]
    assert names == ["2026-12-27.jsonl.gz", "2026-12-28.jsonl.gz", "2026-12-29.jsonl"]


def test_state_file_loss_only_duplicates_and_loading_dedupes(tmp_path):
    _ticks(tmp_path, 8)
    (tmp_path / "meta" / "perp_tape_archive" / "_last.json").unlink()
    tape = json.load(open(tmp_path / "meta" / "perp_tape.json"))
    archive_update(tmp_path, tape, D0 + 8 * 120, 120)          # re-appends the whole 24 h window
    rows = load_archive(tmp_path)[T]
    assert [r[0] for r in rows] == [D0 + i * 120 for i in range(8)]


def test_new_tickers_and_a_missing_quote_are_archived_per_ticker(tmp_path):
    c = _cfg()
    _upd(tmp_path, {"P:" + T: _q(0)}, D0, c)
    _upd(tmp_path, {"P:" + T: _q(1), "P:" + U: _q(1, 4000.0)}, D0 + 120, c)
    got = load_archive(tmp_path)
    assert [r[0] for r in got[T]] == [D0, D0 + 120] and [r[0] for r in got[U]] == [D0 + 120]


def test_extra_sources_the_recovered_file_and_stitch_dedupe(tmp_path):
    ex = tmp_path / "rec"
    ex.mkdir()
    old = {T: [[D0 - 600, 1, 2, 1.5, 1.4], [D0 - 480, 1, 2, 1.5, 1.4], [D0, 9, 9, 9, 9]]}
    with gzip.open(ex / "old.json.gz", "wt") as f:
        json.dump(old, f)
    (ex / "README.md").write_text("ignored")
    data = tmp_path / "d"
    _ticks(data, 5)                                   # archive rows start at D0 and overlap the recovered file's last row
    rows = load_archive(data, extra=[ex])[T]
    assert [r[0] for r in rows] == [D0 - 600, D0 - 480] + [D0 + i * 120 for i in range(5)]
    assert rows[2][1] != 9                            # the engine's own archive is read first, so on a duplicate ts the
                                                      # recovered copy (bid 9) is the one dropped
    assert stitch(data, extra=[ex])[T] == rows


def test_coverage_reports_gaps():
    rows = [[0, 1, 1, 1, 1], [120, 1, 1, 1, 1], [240, 1, 1, 1, 1], [5000, 1, 1, 1, 1]]
    assert coverage(rows) == (0, 5000, 4, [(240, 5000)])
    assert coverage([]) == (None, None, 0, [])


def test_archive_failure_never_costs_the_tick(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(perptape, "archive_update", boom)
    tape, bars = _upd(tmp_path, {"P:" + T: _q(0)}, D0, _cfg())
    assert tape[T] and bars[T]                        # the tick's own tape and bars were still written


def test_the_recovered_dataset_in_the_repo_is_sound():
    p = pathlib.Path(__file__).resolve().parent.parent / "research" / "perp_tape" / "recovered-20261219-20261225.json.gz"
    with gzip.open(p, "rt") as f:
        rec = json.load(f)
    assert len(rec) == 11
    for t, rows in rec.items():
        ts = [r[0] for r in rows]
        assert ts == sorted(set(ts)) and len(rows) > 3000 and all(len(r) == 5 for r in rows)
        assert max(b - a for a, b in zip(ts, ts[1:])) < 3600            # the longest hole is under an hour


def test_update_itself_never_writes_the_archive(tmp_path):
    """Replays and sandboxes call update(); only the runner's archive_tick (live ledger) writes the archive."""
    update(tmp_path, {"P:" + T: _q(0)}, D0, _cfg())
    assert not (tmp_path / "meta" / "perp_tape_archive").exists()
    bad = _cfg()
    bad["perps"]["tape_archive_days"] = "120d"                      # a typo costs nothing
    assert archive_tick(tmp_path, {T: [[D0, 1, 2, 3, 4]]}, D0, bad) == 0


def test_stitch_honours_the_window_for_the_live_tape(tmp_path):
    _ticks(tmp_path, 30)
    rows = stitch(tmp_path, start=D0, end=D0 + 240, tickers={T})[T]
    assert [r[0] for r in rows] == [D0, D0 + 120, D0 + 240]
    (tmp_path / "meta" / "perp_tape_archive" / "_last.json").unlink()      # live-only rows must be cut too
    for p in (tmp_path / "meta" / "perp_tape_archive").glob("*.jsonl"):
        p.unlink()
    assert [r[0] for r in stitch(tmp_path, start=D0 + 3000, tickers={T})[T]] == [D0 + i * 120 for i in range(25, 30)]


def test_torn_and_truncated_files_do_not_break_reading_or_appending(tmp_path):
    _ticks(tmp_path, 5)
    day = tmp_path / "meta" / "perp_tape_archive" / "2026-12-25.jsonl"
    with open(day, "a") as f:
        f.write('[1798157100,{"KXWTIFUTURE":[70.1,70.')                   # a run killed mid-line
    assert [r[0] for r in load_archive(tmp_path)[T]] == [D0 + i * 120 for i in range(5)]
    _ticks(tmp_path, 3, t0=D0 + 1000)                                      # later ticks start on a clean line
    assert len(load_archive(tmp_path)[T]) == 8
    gz = tmp_path / "meta" / "perp_tape_archive" / "2026-12-20.jsonl.gz"
    with gzip.open(gz, "wt") as f:
        f.write('[1,{"%s":[1,2,3,4]}]\n' % T * 50)
    gz.write_bytes(gz.read_bytes()[:-10])                                  # a truncated member
    load_archive(tmp_path)                                                 # does not raise


def test_a_foreign_json_in_an_extra_dir_is_skipped(tmp_path):
    ex = tmp_path / "rec"
    ex.mkdir()
    (ex / "notes.json").write_text("[1, 2, 3]")
    (ex / "odd.json").write_text('{"a": [1, 2, 3]}')
    (ex / "broken.json").write_text("{")
    assert load_archive(tmp_path, extra=str(ex)) == {}
