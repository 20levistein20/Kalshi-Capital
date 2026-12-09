# Build-time commits to protected paths

The fund was built by the owner's build session (the one that seated the launch book), acting as
Head of Engineering before the bells started. Its commits to protected paths predate the role
trailer and show up in `scripts/ci_guard.py` as warnings. They are expected, reviewed, and tested:

| Commit | Files | What | Tests |
|---|---|---|---|
| 85a78be | fund/roster.json | Launch: seated the 48-bot book via scripts/dev/seat_launch.py (new_bot.py per seat) | validate --strict, pytest, drill |
| b4c5f1e | engine/adapters/kalshi.py, fund/subjects.py, config/fund.json | Parallel depth/tape/requote requests under the same rate bucket; identical strikes on different markets are not one number line (KXRAIN cities) | tests/test_subjects.py::test_same_strike_different_markets_are_not_one_line, full suite, drill |

From here on, every change to engine/, fund/ or scripts/ carries `Role: Head of Engineering` and tests.
