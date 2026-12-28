"""LOCKED RISK NUMBERS. Only the owner may change these values.

v2 (2026-12-19, owner in chat): commodities relaunch. The loss ladder and sizing limits are unchanged; the
competition knobs (capital to the winner, death by ranking, comp, compute) were made harsher at the owner's
request ("the best survive and the best get all the rewards").

tests/test_locked_risk.py asserts every value below, so CI fails if any is changed. Agents (including
the Head of Engineering) must never edit this file's values; code elsewhere imports them from here.
See FUND.md §5 and RISK.md.
"""

# ---- pod ladder (loss from pod HWM, as a fraction of capital at the HWM) -------------------------
POD_AMBER = 0.025          # new orders at half size; PM files a recovery note
POD_RED = 0.05             # half the pod's capital back to the reserve; 14-day probation
POD_BLACK = 0.075          # pod dead: flattened, bots to graveyard, PM fired
AMBER_SIZE_MULT = 0.5
RED_CAPITAL_CUT = 0.5
PROBATION_DAYS = 14
SECOND_RED_WINDOW_DAYS = 30

# ---- death by ranking ----------------------------------------------------------------------------
BOTTOM_WEEKS_TO_DIE = 2
MIN_AGE_DAYS_TO_DIE = 14         # owner 2026-12-19: faster selection (was 21)

# ---- bot ladder ------------------------------------------------------------------------------------
BOT_HALVE = 0.10           # allocation halved, no new entries for 24 h, PM decides keep/retire
BOT_FREEZE_HOURS = 24
BOT_RETIRE = 0.15          # referee retires the bot
QUANT_IDLE_DAYS = 5
FORECASTER_IDLE_BRIEFS = 6
MAX_CONSECUTIVE_ERRORS = 6
WEEKLY_CULL_MIN_AGE_DAYS = 7
WEEKLY_CULL_MIN_FILLS = 10
BRIER_MIN_RESOLVED = 30

# ---- pre-trade sizing (worst-case loss = what it costs if it settles against you) -----------------
MAX_MARKET_LOSS_FRAC = 0.005     # of pod capital, per market
MAX_SUBJECT_LOSS_FRAC = 0.015    # of pod capital, per subject
SUBJECT_ROOM_FRAC = 0.30         # and at most this share of the room left before the next line
FUND_SUBJECT_LOSS_FRAC = 0.03    # of fund AUM, per subject across all pods
NO_AVERAGE_DOWN_MOVE = 0.10      # dollars per contract against you
FORECAST_TTL_HOURS = 6

# ---- capital and allocations ---------------------------------------------------------------------
FUND_AUM = 1_000_000.0
POD_START_CAPITAL = 100_000.0
N_PODS = 8
RESERVE_START = 200_000.0
RESERVE_FLOOR = 50_000.0
POD_CAPITAL_MIN = 25_000.0
POD_CAPITAL_MAX = 250_000.0
BOT_START_ALLOC = 10_000.0
BOT_ALLOC_MIN = 2_500.0
BOT_ALLOC_MAX = 30_000.0
MAX_BOTS_PER_POD = 10
LAUNCH_BOTS_PER_POD = 6
ROOKIE_DAYS = 7
ROOKIE_ALLOC_MULT = 0.5
NEW_PM_MAX_CAPITAL = 100_000.0

# ---- weekly allocator (rank -> change of pod capital) ----------------------------------------------
RANK_CHANGES = {1: 0.40, 2: 0.15}   # owner 2026-12-19: winner takes most (was 25/15/10)
BOTTOM_CHANGE = -0.35       # owner 2026-12-19 (was -0.25)
CIO_ADJUST_MAX = 0.10
MATURITY_DAYS = 21          # score shrink: min(1, age_days / 21)
MIN_DD_FLOOR = 0.01         # score denominator floor
BOT_MIN_FILLS_TO_RANK = 20
KINGS_TRADERS_MIN_FILLS = 30
PAPER_BONUS_RATE = 0.20      # owner 2026-12-19 (was 0.15)

# ---- graduation (the paper bar) ----------------------------------------------------------------
GRAD_MIN_DAYS = 30
GRAD_MIN_SETTLED = 50
GRAD_MIN_SHARPE = 1.5
GRAD_MIN_DSR = 0.95
GRAD_MAX_DD = 0.05

# ---- dispatcher compute rewards (shift weight, max subagents per shift) ---------------------------
SHIFT_WEIGHTS = {"king": (4.0, 3), "top3": (2.0, 2), "other": (1.0, 1), "probation": (0.5, 0)}   # owner 2026-12-28: use less usage (subagents were 8/4/2/1)
PM_MIN_SHIFT_EVERY_HOURS = 24      # owner 2026-12-28: use less usage (was 8)

LOCKED = {k: v for k, v in dict(globals()).items() if k.isupper()}
