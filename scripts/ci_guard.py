#!/usr/bin/env python3
"""Protected paths (FUND.md rule 2 and 4, §6.4).

  CI:  python3 scripts/ci_guard.py --range <before>..<after>
  CRO: python3 scripts/ci_guard.py --since "24 hours ago"      (report for the daily risk report)

Fails (exit 1) if any commit on main touches data/ (only the engine writes the data branch) or
changes a locked risk value without the owner's trailer. Flags every change to engine/, fund/,
scripts/admit.py, scripts/validate.py or ops/dispatch.py whose commit message lacks the trailer
"Role: Head of Engineering" (the only role allowed to edit them, and only with tests).
"""
import argparse
import subprocess
import sys

PROTECTED = ("engine/", "fund/", "scripts/admit.py", "scripts/validate.py", "ops/dispatch.py", ".github/")
DATA_ROLES = ("data/",)


def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--range", default=None)
    ap.add_argument("--since", default=None)
    a = ap.parse_args()
    if a.range and not a.range.startswith("0000000"):
        revs = git("rev-list", a.range).split()
    else:
        revs = git("rev-list", "--since", a.since or "24 hours ago", "HEAD").split()
    fail, flags = [], []
    for r in revs:
        files = git("diff-tree", "--no-commit-id", "--name-only", "-r", r).split()
        added = set(git("diff-tree", "--no-commit-id", "--name-only", "--diff-filter=A", "-r", r).split())
        msg = git("log", "-1", "--format=%B", r)
        for f in files:
            if f.startswith(DATA_ROLES):
                fail.append(f"{r[:8]} touches {f}: only the engine writes the ledger")
            if f == "fund/risk.py" and f not in added and "Owner-Approved-Risk-Change:" not in msg:
                diff = git("show", r, "--", "fund/risk.py")
                if any(ln.startswith(("+", "-")) and "=" in ln and ln[1:].strip()[:1].isupper() for ln in diff.splitlines()
                       if not ln.startswith(("+++", "---"))):
                    fail.append(f"{r[:8]} changes locked risk values in fund/risk.py without the owner")
            if f.startswith(PROTECTED) and "Role: Head of Engineering" not in msg:
                flags.append(f"{r[:8]} edits {f} without 'Role: Head of Engineering' — flag to the CRO")
    for x in flags:
        print("::warning::" + x)
    for x in fail:
        print("::error::" + x)
    if not fail and not flags:
        print(f"protected paths clean over {len(revs)} commit(s)")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
