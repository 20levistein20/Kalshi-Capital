# Tests for claims_shadow_log.py. Run: python3 -m pytest -q pods/P5/research/test_claims_shadow_log.py
# Synthetic frames in a temp dir (never data/); one optional check against the real archive, skipped if absent.
import gzip, json, os, sys
from datetime import datetime, timezone

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import claims_shadow_log as csl  # noqa: E402

EV = 'KXJOBLESSCLAIMS-26DEC17'
T24 = '2026-12-16T13:30:00Z'
T1 = '2026-12-17T12:30:00Z'
NOW = '2026-12-17T16:00:00Z'


def ts(s):
    return csl.parse_iso(s)


def mk(k, yb, ya, ev=EV):
    return {'id': f'K:{ev}-{k * 1000}', 'event': f'K:{ev}', 'series': 'KXJOBLESSCLAIMS', 'yb': yb, 'ya': ya,
            'ybs': 10.0, 'yas': 20.0, 'vol': 100.0, 'vol24': 5.0, 'oi': 50.0, 'fee': ['k', 1.0, 0],
            'strike': {'type': 'greater_or_equal', 'floor': float(k * 1000), 'cap': None}}


LADDER = {170: (0.97, 0.99), 175: (0.90, 0.94), 180: (0.78, 0.82), 185: (0.60, 0.64), 190: (0.40, 0.44),
          195: (0.20, 0.24), 200: (0.08, 0.12), 205: (0.02, 0.05)}


def write_frame(d, iso_ts, strikes=LADDER, ev=EV, drop=()):
    t = ts(iso_ts)
    dt = datetime.fromtimestamp(t, timezone.utc)
    p = d / dt.strftime('%Y-%m-%d')
    p.mkdir(parents=True, exist_ok=True)
    ms = [mk(k, *q, ev=ev) for k, q in strikes.items() if k not in drop]
    with gzip.open(p / dt.strftime('%H%M.json.gz'), 'wt') as f:
        json.dump({'ts': t, 'ok': True, 'markets': ms}, f)


def run(tmp_path, *extra, now=NOW):
    argv = ['--event', EV, '--week', '2', '--fair', 'N(177.3,7.3)', '--last-print', '193',
            '--snaps-dir', str(tmp_path / 'snaps'), '--rules', str(tmp_path / 'none.json'), '--now', now] + list(extra)
    return csl.main(argv)


def test_frame_selection_with_gap(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-16T12:05:00Z')        # 85 min before T-24h
    write_frame(s, '2026-12-16T13:10:00Z')        # 20 min before T-24h -> chosen
    write_frame(s, '2026-12-16T13:40:00Z')        # after the target -> never chosen
    frames = csl.load_frames(str(s), EV)
    fr, note = csl.pick_frame(frames, ts(T24), 60, ts(NOW))
    assert fr is not None and fr[0] == ts('2026-12-16T13:10:00Z')
    assert 'gap 20.0 min' in note


def test_frame_too_old_is_refused(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-17T11:25:00Z')        # 65 min before T-1h
    frames = csl.load_frames(str(s), EV)
    fr, note = csl.pick_frame(frames, ts(T1), 60, ts(NOW))
    assert fr is None and note.startswith('REFUSED') and '65.0 min older' in note
    out = run(tmp_path, '--t1', T1, '--print', '175')
    assert 'REFUSED' in out and 'T-1h record refused' in out and 'NOT EVALUABLE' in out


def test_future_target_refused(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-13T15:00:00Z')
    frames = csl.load_frames(str(s), EV)
    fr, note = csl.pick_frame(frames, ts(T24), 60, ts('2026-12-13T15:30:00Z'))
    assert fr is None and 'in the future' in note


def test_latest_frame_without_event_falls_back_within_window(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-17T12:00:00Z')
    write_frame(s, '2026-12-17T12:25:00Z', ev='KXJOBLESSCLAIMS-26DEC24')   # other event only
    frames = csl.load_frames(str(s), EV)
    fr, note = csl.pick_frame(frames, ts(T1), 60, ts(NOW))
    assert fr[0] == ts('2026-12-17T12:00:00Z') and 'used the next older' in note


def test_missing_strike_is_reported_not_invented(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-16T12:00:00Z')                          # full ladder: defines the strike set
    write_frame(s, '2026-12-16T13:20:00Z', drop=(185,))
    out = run(tmp_path, '--t24', T24)
    assert '**missing from frame: 185**' in out
    assert '| 185 | missing |' in out
    frames = csl.load_frames(str(s), EV)
    L = csl.ladder(frames[-1][2])
    assert L['n'] == 7
    # median interpolates across the 180-190 gap: S(180)=0.80, S(190)=0.42 -> 180 + 10*(0.30/0.38) - 0.5
    assert abs(L['median'] - (180 + 10 * 0.30 / 0.38 - 0.5)) < 1e-9


def test_no_print_mode(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-16T13:20:00Z')
    write_frame(s, '2026-12-17T12:20:00Z')
    tally = tmp_path / 'tally.json'
    out = run(tmp_path, '--t24', T24, '--t1', T1, '--tally', str(tally))
    assert 'No `--print` given' in out and 'Kill conditions' not in out
    assert not tally.exists()
    assert out.count('Frame selection: frame') == 2


def test_print_mode_kill_and_tally(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-17T12:20:00Z')
    tally = tmp_path / 'tally.json'
    L = csl.ladder(csl.load_frames(str(s), EV)[-1][2])
    out = run(tmp_path, '--t1', T1, '--print', '175', '--tally', str(tally))
    assert 'W+2 directional: SURVIVES' in out and 'PENDING** (1/4' in out
    assert json.load(open(tally))[EV]['print'] == 175.0
    out = run(tmp_path, '--t1', T1, '--print', str(round(L['median'] + 1)), '--tally', str(tally))
    assert 'W+2 directional: KILLED' in out
    t = json.load(open(tally))
    assert len(t) == 1 and t[EV]['print'] == round(L['median'] + 1)      # re-run replaces, not duplicates
    # three more releases -> the 4-release verdict is printed
    for i, ev in enumerate(('KXJOBLESSCLAIMS-26DEC24', 'KXJOBLESSCLAIMS-26DEC31', 'KXJOBLESSCLAIMS-27JAN07')):
        t[ev] = dict(t[EV], print=180 + i)
    json.dump(t, open(tally, 'w'))
    out = run(tmp_path, '--t1', T1, '--print', '175', '--tally', str(tally))
    assert 'over 4 releases' in out and ('KILLED' in out.split('Calendar fair:')[1] or 'SURVIVES' in out.split('Calendar fair:')[1])


def test_mechanics_never_writes_tally(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-17T12:20:00Z')
    tally = tmp_path / 'tally.json'
    out = run(tmp_path, '--t1', T1, '--print', '175', '--tally', str(tally), '--mode', 'mechanics')
    assert 'MECHANICS TEST, NOT EVIDENCE' in out and not tally.exists()


def test_brier_and_pit_values(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-17T12:20:00Z')
    out = run(tmp_path, '--t1', T1, '--print', '183')
    # ladder S at 183 (between thresholds 179.5 S=.80 and 184.5 S=.62): .80 - .18*3.5/5 = .674 -> PIT .326
    assert 'PIT under the T-1h ladder (linear S, interp 179.5-184.5): **0.326**' in out
    bl = sum((m - (1.0 if 183 >= k else 0.0)) ** 2 for k, m in ((k, (b + a) / 2) for k, (b, a) in LADDER.items()))
    assert f'**{bl:.4f}**' in out


def test_live_read_preferred_and_window(tmp_path):
    s = tmp_path / 'snaps'
    write_frame(s, '2026-12-17T12:20:00Z', drop=(170, 175))
    live = tmp_path / 'live.json'
    json.dump({'fetched_at': '2026-12-17T12:35:00Z', 'markets': [
        {'floor': k * 1000, 'yb': b, 'ya': a, 'ybs': 1, 'yas': 1, 'vol': 0, 'vol24': 0, 'oi': 0} for k, (b, a) in LADDER.items()]},
        open(live, 'w'))
    out = run(tmp_path, '--t1', T1, '--t1-live', str(live))
    assert 'LIVE get_event_odds read' in out and '5.0 min after the target' in out and 'none missing' in out
    json.dump(dict(json.load(open(live)), fetched_at='2026-12-17T13:00:00Z'), open(live, 'w'))
    out = run(tmp_path, '--t1', T1, '--t1-live', str(live))
    assert 'not used' in out and 'Fell back to the archive' in out and 'missing from frame: 170, 175' in out


def test_fee_rule_is_engine_rule():
    m = mk(190, 0.5, 0.5)
    assert csl.fee_pc({}, m, 0.50) == pytest.approx(0.0175)
    assert csl.fee_pc({}, m, 0.50, maker=True) == 0.0


def test_reproduces_claims_file_section5_on_real_archive():
    snaps = os.path.join(csl.REPO, 'data', 'snaps', '2026-12-10', '1215.json.gz')
    if not os.path.exists(snaps):
        pytest.skip('2026-12-10 frames pruned from data/snaps')
    frames = csl.load_frames(os.path.join(csl.REPO, 'data', 'snaps'), 'KXJOBLESSCLAIMS-26DEC10')
    fr, _ = csl.pick_frame(frames, ts('2026-12-10T12:30:00Z'), 60, ts(NOW))
    L = csl.ladder(fr[2])
    assert (round(L['median'], 1), round(L['probit_mu'], 1), round(L['probit_sd'], 1)) == (194.9, 194.3, 11.4)


def test_fair_parsing_and_generic_prior():
    assert csl.parse_fair('N(177.3, 7.3)') == (177.3, 7.3)
    with pytest.raises(ValueError):
        csl.parse_fair('177.3')
    a = csl.main.__globals__['argparse'].Namespace(fair=None, prior_mean=3.8, prior_sd=11.6, prior_n=9, last_print=180.0,
                                                   week=3)
    (mu, sd, _), apct = csl.build_fairs(a)
    assert mu == pytest.approx(183.8) and round(sd, 1) == 12.2 and apct is not None
    a = csl.main.__globals__['argparse'].Namespace(fair=None, prior_mean=None, prior_sd=None, prior_n=9, last_print=193.0,
                                                   week=2)
    (mu, sd, _), (mup, sdp, _) = csl.build_fairs(a)
    assert (round(mu, 1), round(sd, 1), round(mup, 1), round(sdp, 1)) == (177.3, 7.3, 180.3, 6.3)
