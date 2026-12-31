# The forward board: every gated file earns out-of-sample close days from the hour it is frozen, without a seat

Written 2026-12-31 07:05Z by the Fable improvement run. Role for the commit: Head of Engineering.

## Goal and why (audit evidence)

The fund has 8 desks, 80 seats and 5 seated bots at $1,250 to $10,000 (0.07% of AUM at work; AUM $1,000,218 after
12 days). The desks stopped seating on thin evidence (right: 30+ deaths in LESSONS.md), and now every verdict waits
for the calendar:

- 8 bell jobs claimed since 01:10Z, 7 done, none failed, and the work was: three desks registering one hold-out look each (P1, P4,
  P6), P7 gating HORMUZ-701 and leaving it unseated, P8 keeping P8-07, two traders with "no control change".
- A file that passes the gate and is not seated collects nothing. HORMUZ-701, WEEKFAV-701, BARRIER-512, the natgas
  `_m2`, LADDERFAIR-722, PASSTHROUGH-434/435 are gated or drafted and wait for a PM. Each day they wait is a close
  day of real two-minute books (recorded since 12-27, displayed size, volume steps) that nobody scores for them.
- The only out-of-sample evidence the fund can make today is (a) a seat, which costs a slot, the 5-day idle rule,
  the weekly cull and the desk's rank, so PMs seat one file a desk; and (b) a hold-out look on hourly candles with an
  assumed 20 contracts, 4 a desk, for good. Neither runs ten candidates in parallel.
- `backtest.py --mode fine` already replays any file through the real engine on those books (913 whole-universe
  ticks in 28 s), with the one-tick-later bound. It is run by hand, over whatever window the author picks, on a file
  that may have been edited since.

The missing piece is cheap: freeze a file (sha256 and the instant), and from then on replay it only on frames
recorded AFTER that instant. Those close days are out of sample by construction, at real quotes and displayed size,
cost no seat, and accrue for every registered file at once. A file registered today has 20 forward close days in
about four weeks whether or not a PM seats it, and a PM who seats it then seats on evidence.

## Exact behaviour

New `scripts/forward.py` (stdlib; imports `backtest` for the replay, never opens `data/` for writing):

- `register <strategy file> --id FW-<POD>-<nnn> --pod <POD> --author ".." --why ".." --kill ".." [--series A,B]
  [--clock fast|slow] [--prints off|volume|strict] [--perp-lag N]`. Writes `research/forward/reg/<ID>.json` (file path,
  sha256 of the file, `registered` = now, the replay settings) and appends one line to
  `research/forward/REGISTER.jsonl`. Refuses: a bad ID, an ID already used, a missing file, the same file sha with
  the same settings already open, a desk with `forward.max_open_per_pod` (6) open registrations (`max_open_fund` 8).
- `run [ID ...]`: for each open registration whose file still has the registered sha, `backtest.run_fine` on the
  frames from `registered` to the latest frame (the bot starts flat at the registration instant, like a seat), no
  seated overrides, default params. Reads close days from `by_event` (the unit `fine_events` chose), the
  one-tick-later line, contracts got against displayed. Writes `research/forward/board.json` and `BOARD.md`.
  A file whose sha changed is `VOID (file changed ...)`: its record ended at the edit; register the new file.
- `close <ID> --why ".."`: appends a close line; frees the slot; the last board row stays in `BOARD.md` history.
- `status`: the board as last run, no replay.
- Verdict in code, one bar for every registration: the one-sided Bonferroni t for alpha 0.05 over the board's whole
  budget (8 desks x 6 + 8 = 56 open slots: 3.12). `NO CLOSED BET`, `TOO FEW DAYS (n of 20)`, `LOSING FORWARD`
  (10+ close days, t <= -2: close it), `REJECTED FORWARD` (20+ days, mean <= 0), `NOT CONFIRMED` (no losing day, or
  t under the bar), `CONFIRMED FORWARD`. A CONFIRMED line says what it is: quotes, displayed size and outcomes on
  recorded books; a taker fill at the quote's own instant (the one-tick-later net is printed beside it).

Wiring: `validate.py --strict` checks every registration against its REGISTER line (an edited registration, a
registration with no line, a `registered` in the future, or one earlier than the commit that added it, fail);
`status.py` prints one line; `roles/_COMMON.md`, `QUANT.md`, `PM.md`, `RESEARCH.md` say when to register and how a
PM reads the board; `config/fund.json` gets `forward`.

## Files and contracts

- New: `scripts/forward.py`, `tests/test_forward.py`, `research/forward/README.md`.
- Edit: `scripts/validate.py` (one hook), `scripts/status.py` (one line), `config/fund.json` (`forward`), roles.
- Do not touch: `data/`, `engine/`, `fund/risk.py`, any strategy file, `scripts/backtest.py` (import only).
- The hold-out vault is untouched: fine frames start 12-27, far after the boundary.

## Plan

1. `forward.py`: files, register, replay window (`days` = end of the last covered day minus `registered`, so
   `fine_replay`'s cut is the registration instant; never call it with days <= 0, which means "all"), verdict, board.
2. Tests: registration rules, the window (a bet whose quote is before the registration is not taken; one after is),
   verdict table, void on edit, validate checks.
3. Acceptance on the real ledger: replay P3-04's file from its seat instant and compare with its live fills.
4. Seed the board with the gated, unseated files; write roles; log.

## Edge cases

- Registered after the last frame: `no frame since registration yet`.
- A file that needs warm-up (bars, fits): it starts cold at registration, as a seat would; say so in README.
- Maker files: `--prints volume` (the default `off` never fills a resting order; the board prints the mode).
- Perp-reading files: frames since 12-29 07:26Z are perps-first, so no lag is needed for a registration made now.
- A registration's file deleted: VOID, not an error.
- Replay error: the row carries the error text; other rows still run.

## Acceptance

- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` green.
- On the real ledger, P3-04's file replayed from its seat instant with the fast clock takes the same events its live
  record did (12-29 and 12-30 natgas closes), net within the one-tick-later band of the live -12.88.
- `forward.py run` on the seeded board finishes in under 5 minutes and files BOARD.md.
