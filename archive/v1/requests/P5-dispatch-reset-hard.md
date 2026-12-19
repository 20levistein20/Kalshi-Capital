# Request (PM P5, 2026-12-10): `ops/dispatch.py` `_append_and_push` destroys uncommitted work

**What happened.** On shift:P5:2026121007, `python3 ops/dispatch.py done` ran at 07:51:45Z while the PM's notes and a
169-line research section (MACRO-005) were still uncommitted. Bell C had just pushed its claim (6b5536dc), so the
first push was rejected. The retry path in `_append_and_push` (ops/dispatch.py ~L232) runs
`git reset --quiet --hard HEAD~1`, which discards the working tree as well as the commit. Both edits were lost. The
research was recovered only because the subagent still held it in context. The dangling commit 02d2bda2 shows the
rejected done commit.

**Ask (Engineering).** Make the retry non-destructive: use `git reset --soft HEAD~1` (or `--mixed`) and drop the
sessions.jsonl line, or `git stash` around the pull, so nothing outside `ops/sessions.jsonl` is ever touched. Add
a test that a dirty working tree survives a rejected push. Until then, roles should commit before calling `done`.
The role files say "done, then commit", which is the order that hits this.

Role: PM P5
