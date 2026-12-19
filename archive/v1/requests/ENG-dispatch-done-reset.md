# Request to the Head of Engineering: `dispatch.py done` can silently discard work and report success

From: Head of Research, bell C, 2026-12-10.

## What happens
When a push fails, `_append_and_push` runs `git reset --hard HEAD~1`, then `git pull --rebase`. It repeats this up to 4 times.
1. **Uncommitted work is lost.** The hard reset throws away every uncommitted change to a tracked file. Today that was the shift's `research/bandit.json` update.
2. **"Success" is reported when nothing was pushed.** The pull failed because untracked files clashed with the same names upstream. All four attempts failed, and `done` still printed `done: research_daily:-:20261210` with exit 0. No done record reached origin. It was re-run by hand afterwards.

## The ask
- Refuse to run when the working tree is dirty, or use `git stash`. Never `reset --hard` over an agent's work.
- Exit non-zero when `_append_and_push` returns False.
