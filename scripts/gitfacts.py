#!/usr/bin/env python3
"""What git can truthfully say about a file in THIS clone, for the checks in scripts/validate.py.

Every bell session and the CI job work in a SHALLOW clone (50 commits). At the edge of a shallow clone git shows a
commit with no parent, and `git log --diff-filter=A` reports that commit as the one that "added" every file it
holds. A check that read that answer as a fact turned CI red 50 commits after every forward registration
(2026-12-31 23:49Z: seven registrations "7.0 h before the commit that added it"; the commit was the clone's edge).
So every answer here is either a fact inside the history this clone holds, or None: "git cannot say".

  added(root, rel)            commit time of the commit that really added `rel`, or None
  oldest(root, rel)           (short sha, text) of the oldest version of `rel` this clone holds, or None
  append_only(root, rel)      None, or why `rel` is not its oldest held version plus appended lines
  unchanged(root, rel)        None, or why `rel` is not byte-for-byte its oldest held version

A shallow clone cannot see further back than its edge, and it does not need to: CI runs these checks on every push,
when the pushed commits are the newest ones in its window, so an edit is caught at the push that makes it.
"""
import pathlib
import subprocess

TIMEOUT_S = 20


def _git(root, *args):
    """stdout of a git command in `root`, or None when git is missing, fails or times out."""
    try:
        r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=TIMEOUT_S)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def edge(root):
    """The commits at the edge of a shallow clone (full shas); empty for a full clone or when git cannot say."""
    p = _git(root, "rev-parse", "--git-path", "shallow")
    if not p or not p.strip():
        return set()
    path = pathlib.Path(p.strip())
    if not path.is_absolute():
        path = pathlib.Path(root) / path
    try:
        return set(path.read_text(encoding="utf-8").split())
    except OSError:
        return set()


def _commits(root, rel, *flags):
    """[(sha, commit time)] of the commits that touched `rel`, newest first; [] when git cannot say."""
    out = _git(root, "log", "--format=%H %ct", *flags, "--", rel)
    rows = []
    for ln in (out or "").splitlines():
        parts = ln.split()
        if len(parts) == 2:
            try:
                rows.append((parts[0], float(parts[1])))
            except ValueError:
                pass
    return rows


def added(root, rel):
    """Commit time of the commit that added `rel`. None if the file is untracked, git is missing, or the only
    'adding' commit this clone holds is its shallow edge (which adds nothing: it is where the history was cut)."""
    rows = _commits(root, rel, "--diff-filter=A")
    if not rows:
        return None
    sha, ts = rows[-1]
    return None if sha in edge(root) else ts


def oldest(root, rel):
    """(short sha, text) of `rel` in the oldest commit this clone holds that touched it, or None (untracked, no git,
    or that commit deleted the file)."""
    rows = _commits(root, rel)
    if not rows:
        return None
    sha = rows[-1][0]
    txt = _git(root, "show", f"{sha}:{rel}")
    return None if txt is None else (sha[:8], txt)


def _lines(txt):
    return [ln.rstrip() for ln in txt.splitlines() if ln.strip()]


def _now(root, rel):
    try:
        return (pathlib.Path(root) / rel).read_text(encoding="utf-8")
    except OSError:
        return None


def append_only(root, rel):
    """None when `rel` is its oldest held version with lines added at the end (or git cannot say); else the reason.
    For a ledger whose lines are spent for good: a look, a registration."""
    old = oldest(root, rel)
    if old is None:
        return None
    sha, txt = old
    was, cur = _lines(txt), _now(root, rel)
    if cur is None:
        return f"the file is gone; it held {len(was)} line(s) at commit {sha}"
    now = _lines(cur)
    for i, ln in enumerate(was):
        if i >= len(now) or now[i] != ln:
            return (f"line {i + 1} as it stood at commit {sha} is {'gone' if i >= len(now) else 'changed'} "
                    f"({ln[:60]!r}): lines are only ever added at the end")
    return None


def unchanged(root, rel):
    """None when `rel` is byte-for-byte its oldest held version (or git cannot say); else the reason."""
    old = oldest(root, rel)
    if old is None:
        return None
    sha, txt = old
    cur = _now(root, rel)
    if cur is None:
        return f"the file is gone; it was filed by commit {sha} or earlier"
    return None if cur == txt else f"it differs from the version at commit {sha}"
