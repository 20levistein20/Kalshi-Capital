import drill


def test_forced_loss_drill_passes_every_check():
    ok, checks = drill.run(verbose=False)
    failed = [c for c in checks if not c["ok"]]
    assert ok, failed
    assert len(checks) >= 15
