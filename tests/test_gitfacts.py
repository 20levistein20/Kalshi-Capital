"""scripts/gitfacts.py: what git can truthfully say in a shallow clone, and the checks that rest on it.

The regression: on 2026-12-31 23:49Z CI turned red for good. Every bell session and CI work in a clone of 50
commits; once a forward registration was more than 50 commits old, git named the clone's EDGE as the commit that
added it, and validate read that as a registration made 7 h before it was filed. These tests build real git
repositories (a full one and a shallow clone of it) so the checks are exercised against git itself."""
import json
import os
import pathlib
import subprocess
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import forward as FW  # noqa: E402
import gitfacts  # noqa: E402
import holdout  # noqa: E402
import test_forward as TFW  # noqa: E402  (the board's repo and registration helpers)

NOW, CFG = TFW.NOW, TFW.CFG
HOUR, DAY = 3600.0, 86400.0
HCFG = {"history": {"holdout_before": "2026-08-22", "holdout_looks_per_pod": 2, "holdout_looks_fund": 3}}


def git(root, *args, at=None):
    env = dict(os.environ)
    if at is not None:
        stamp = f"{int(at)} +0000"
        env.update(GIT_COMMITTER_DATE=stamp, GIT_AUTHOR_DATE=stamp)
    return subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", "-c",
                           "commit.gpgsign=false", *args], check=True, capture_output=True, text=True, env=env).stdout


def commit(root, msg, at):
    git(root, "add", "-A")
    git(root, "commit", "-q", "--allow-empty", "-m", msg, at=at)


def shallow(src, dst, depth=1):
    subprocess.run(["git", "clone", "-q", "--depth", str(depth), f"file://{src}", str(dst)], check=True, capture_output=True)
    return dst


@pytest.fixture
def board(tmp_path):
    """A git repository with one forward registration made at NOW and committed an hour later."""
    root = TFW.repo(tmp_path)
    git(root, "init", "-q")
    commit(root, "init", NOW - DAY)
    TFW.reg(root)
    commit(root, "register FW-P3-001", NOW + HOUR)
    return root


# ------------------------------------------------------------------------------------------------- added
def test_added_is_the_adding_commit_in_a_full_clone_and_stays_it_after_later_commits(board):
    rel = "research/forward/reg/FW-P3-001.json"
    assert gitfacts.added(board, rel) == NOW + HOUR
    (board / "note.md").write_text("x\n")
    commit(board, "later", NOW + 3 * DAY)
    assert gitfacts.added(board, rel) == NOW + HOUR
    assert gitfacts.edge(board) == set()


def test_added_is_none_when_the_clone_was_cut_after_the_adding_commit(board, tmp_path):
    (board / "note.md").write_text("x\n")
    commit(board, "much later", NOW + 3 * DAY)
    clone = shallow(board, tmp_path / "clone")
    rel = "research/forward/reg/FW-P3-001.json"
    assert len(gitfacts.edge(clone)) == 1
    # git itself names the edge as the "adding" commit, three days after the registration: the answer that broke CI
    raw = git(clone, "log", "--diff-filter=A", "--format=%ct", "--", rel).split()
    assert float(raw[-1]) == NOW + 3 * DAY
    assert gitfacts.added(clone, rel) is None
    # a file added inside the clone's own history is still a fact
    (clone / "new.md").write_text("y\n")
    commit(clone, "new file", NOW + 4 * DAY)
    assert gitfacts.added(clone, "new.md") == NOW + 4 * DAY


def test_no_git_and_untracked_files_are_none_not_errors(tmp_path):
    (tmp_path / "f.jsonl").write_text("a\n")
    for fn in (gitfacts.added, gitfacts.oldest, gitfacts.append_only, gitfacts.unchanged):
        assert fn(tmp_path, "f.jsonl") is None
    assert gitfacts.edge(tmp_path) == set()
    git(tmp_path, "init", "-q")
    for fn in (gitfacts.added, gitfacts.oldest, gitfacts.append_only, gitfacts.unchanged):
        assert fn(tmp_path, "f.jsonl") is None              # a repository, but the file was never committed


# ------------------------------------------------------------------------------------------------- the board
def test_the_ci_failure_of_2026_12_31_an_old_registration_in_a_shallow_clone_is_valid(board, tmp_path):
    assert FW.repo_checks(board, CFG, now=NOW + 2 * HOUR) == ([], [])
    (board / "note.md").write_text("x\n")
    commit(board, "fifty commits on", NOW + 3 * DAY)
    clone = shallow(board, tmp_path / "clone")
    assert FW.repo_checks(clone, CFG, now=NOW + 4 * DAY) == ([], [])


def test_a_registration_backdated_before_its_commit_still_fails_where_git_can_see_the_commit(tmp_path):
    root = TFW.repo(tmp_path)
    git(root, "init", "-q")
    commit(root, "init", NOW - DAY)
    TFW.reg(root)                                           # `registered` NOW
    commit(root, "filed two days after the instant it claims", NOW + 2 * DAY)
    errs = FW.repo_checks(root, CFG, now=NOW + 3 * DAY)[0]
    assert len(errs) == 1 and "before the commit that added it" in errs[0]


def test_a_shallow_clone_that_holds_the_adding_commit_and_its_parent_still_catches_the_backdate(tmp_path):
    root = TFW.repo(tmp_path)
    git(root, "init", "-q")
    commit(root, "init", NOW - DAY)
    (root / "a.md").write_text("a\n")
    commit(root, "a", NOW - HOUR)
    TFW.reg(root)
    commit(root, "filed two days late", NOW + 2 * DAY)
    clone = shallow(root, tmp_path / "clone", depth=2)      # holds [a (the edge), the registration]
    assert gitfacts.added(clone, "research/forward/reg/FW-P3-001.json") == NOW + 2 * DAY
    assert any("before the commit that added it" in e for e in FW.repo_checks(clone, CFG, now=NOW + 3 * DAY)[0])


def test_a_registration_whose_settings_were_edited_after_filing_fails_even_with_sha_and_instant_intact(board):
    p = FW.reg_path("FW-P3-001", board)
    r = json.loads(p.read_text())
    p.write_text(json.dumps(dict(r, series=["KXNATGASD"], prints="volume"), indent=1) + "\n")
    errs = FW.repo_checks(board, CFG, now=NOW + 2 * HOUR)[0]
    assert len(errs) == 1 and "never edited, its settings included" in errs[0]
    commit(board, "the edit, committed", NOW + 3 * HOUR)    # committing it does not make it valid
    assert any("never edited, its settings included" in e for e in FW.repo_checks(board, CFG, now=NOW + 4 * HOUR)[0])
    p.write_text(json.dumps(r, indent=1) + "\n")
    assert FW.repo_checks(board, CFG, now=NOW + 4 * HOUR) == ([], [])


def test_the_register_takes_new_lines_and_a_close_but_not_a_rewrite(board):
    TFW.reg(board, pid="FW-P3-002", name="probe2", now=NOW + 2 * HOUR)
    FW.do_close("FW-P3-001", "seated", root=board, now=NOW + 2 * HOUR)
    assert FW.repo_checks(board, CFG, now=NOW + 3 * HOUR) == ([], [])
    commit(board, "second registration and a close", NOW + 3 * HOUR)
    assert FW.repo_checks(board, CFG, now=NOW + 3 * HOUR) == ([], [])
    reg_file = board / "research" / "forward" / "REGISTER.jsonl"
    lines = reg_file.read_text().splitlines()
    first = json.loads(lines[0])
    reg_file.write_text("\n".join([json.dumps(dict(first, registered=first["registered"] - DAY))] + lines[1:]) + "\n")
    p = FW.reg_path("FW-P3-001", board)
    p.write_text(json.dumps(dict(json.loads(p.read_text()), registered=first["registered"] - DAY), indent=1) + "\n")
    errs = FW.repo_checks(board, CFG, now=NOW + 3 * HOUR)[0]      # file and line agree with each other: git does not
    assert any("REGISTER.jsonl: line 1" in e and "changed" in e for e in errs)
    assert any("FW-P3-001.json: it differs from the version at commit" in e for e in errs)


# ------------------------------------------------------------------------------------------------- the vault
def test_a_look_cannot_be_taken_back_out_of_the_ledger(tmp_path):
    root = tmp_path / "repo"
    (root / "fund").mkdir(parents=True)
    (root / "fund" / "pods.json").write_text(json.dumps({"pods": {"P3": {}}}))
    hd = root / "research" / "holdout"
    (hd / "prereg").mkdir(parents=True)
    (hd / "results").mkdir()
    reg = {"id": "HO-P3-001", "pod": "P3", "author": "Quant P3", "tool": "cell",
           "args": {"series": ["KXA"], "band": [10, 25], "side": "no", "h": [0.5, 1.5], "max_spread": 5.0},
           "hypothesis": "h", "in_sample": "x", "kill": "k"}
    (hd / "prereg" / "HO-P3-001.json").write_text(json.dumps(reg))
    look = {"id": "HO-P3-001", "pod": "P3", "spec": holdout.spec_hash(reg), "verdict": "REJECTED: -1.00"}
    (hd / "LOOKS.jsonl").write_text(json.dumps(look) + "\n")
    (hd / "results" / "HO-P3-001.md").write_text("REJECTED\n")
    git(root, "init", "-q")
    commit(root, "the look", NOW)
    assert holdout.repo_checks(root, HCFG)[0] == []
    (hd / "LOOKS.jsonl").write_text("")                       # the look and its result quietly removed: budget back
    (hd / "results" / "HO-P3-001.md").unlink()
    errs = holdout.repo_checks(root, HCFG)[0]
    assert len(errs) == 1 and "LOOKS.jsonl: line 1" in errs[0] and "nobody gets one back" in errs[0]
    commit(root, "the removal, committed", NOW + HOUR)
    assert any("nobody gets one back" in e for e in holdout.repo_checks(root, HCFG)[0])
    (hd / "LOOKS.jsonl").unlink()
    assert any("the file is gone" in e for e in holdout.repo_checks(root, HCFG)[0])
    (hd / "LOOKS.jsonl").write_text(json.dumps(look) + "\n" + json.dumps(dict(look, id="HO-P3-002")) + "\n")
    assert gitfacts.append_only(root, "research/holdout/LOOKS.jsonl") is None      # the old line back, one more after it


def test_append_only_ignores_blank_lines_and_trailing_space_and_names_the_first_bad_line(tmp_path):
    git(tmp_path, "init", "-q")
    f = tmp_path / "L.jsonl"
    f.write_text('{"a": 1}\n{"b": 2}\n')
    commit(tmp_path, "two lines", NOW)
    f.write_text('{"a": 1}  \n\n{"b": 2}\n{"c": 3}\n')
    assert gitfacts.append_only(tmp_path, "L.jsonl") is None
    f.write_text('{"a": 1}\n{"c": 3}\n{"b": 2}\n')
    assert "line 2" in gitfacts.append_only(tmp_path, "L.jsonl") and "changed" in gitfacts.append_only(tmp_path, "L.jsonl")
    f.write_text('{"a": 1}\n')
    assert "line 2" in gitfacts.append_only(tmp_path, "L.jsonl") and "gone" in gitfacts.append_only(tmp_path, "L.jsonl")
    assert gitfacts.unchanged(tmp_path, "L.jsonl").startswith("it differs from the version at commit")
