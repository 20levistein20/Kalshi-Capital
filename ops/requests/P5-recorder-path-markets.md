# P5 request (remaining): recorder reserve for the non-reserved P5 series (gated)

Requests 1 (frame keep rule) and 2 (retention 14 d) were done by Engineering 2026-12-25 bell F (`recorder.frame_keep_series`, 30 series, `frame_keep_days` 10, `engine/recorder.py frame_keeps`, tests in tests/test_recorder_frames.py; retention was already 14).

Open, optional, only after `python3 scripts/recorder_gate.py` PASS (NOT YET, 2 of 8 slow ticks at 2026-12-25 bell F): add the 18 non-reserved P5 series to `recorder.reserve_extra` (12 two-sided in-band rungs closing before 01-03, 11 of them not in an episode step in 48 h). It rides on the P8 raise (reserve_max ~175, max_markets ~200), one commit with it, so it does not compete with it. Evidence: `research/notes/p5-recorder-path-coverage-2026-12-25.md`.
