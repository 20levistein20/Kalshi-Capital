# A seat far from its size card is one PM job, and every desk job prints the card

Fable improvement run, 2027-01-02 06:45Z (Head of Engineering). Backlog 1 of the 00:45Z run, whose condition was
"if not by the next run".

## Goal and why (audit evidence)
The fund has one result that held out of sample, HO-FUND-005, worth about $91 to $169 a week for the whole fund at
the card's sizes, and it is staked by feel. Six hours after `scripts/size.py` wrote ten cards:
- `pods/*/allocations.json` are unchanged (P4-07, P4-08, P6-06 all at $2,500, holding $1,250 as Rookies).
- P4-07 stakes $100 an event against a card of $37: 270%, and the card puts 54% of paths at a halved bot inside 20
  bet days although the cell pays. P4-08 stakes $75 on a PROBE ONLY card of $20 (375%). P6-06 stakes $10 against
  $33 (30%) and its BANDS stop at $12.
- The three PM shifts since the cards (verdicts on the REJECTED HO-FUND-006) each quoted a card ("size card PROBE
  ONLY, not taken"), so a card that is put in front of a PM is read. No job puts these three in front of one.
- The next closes are Mon 01-04; P4-07's Rookie week ends 01-02 20:36Z, which doubles its capital and changes its
  card. A decision made this weekend is in force for the first closes of the week.

## Exact behaviour
`ops/dispatch.py` reads the TEXT of `research/size/*.md` (never a strategy file, never a hold-out rung):
1. `parse_size_card(text)`: header `# Size card: <LOOK> on <series> for <POD>`, the bold card line (`The card: $X an
   event on a bot holding $Y` or `PROBE ONLY: $X an event`), and the seat sentence (`<BOT> is seated at $C an event on
   $K (...): N% of the card; at that stake M% of paths halve it ...`). Anything else is not a card (None, no raise).
2. `read_size_cards(root, data)`: every card with the seat AS IT STANDS: on the roster, not retired, account active;
   the cap in force (roster `params.event_cap_usd`, then the trader's `pods/<POD>/overrides.json`, else the card's
   own figure); the account's `alloc`. `old` when the cap or the capital differs from what the card was printed for.
3. `seat_share(card)`: cap / stake; when the capital moved, a CONFIRMED card's stake is scaled by the capital (exact
   while the bot ladder binds) and the figure is marked "about". A probe's stake does not scale.
4. `size_units` / `size_jobs`: a unit when the share is over 150% of any card or under 50% of a CONFIRMED card (a
   probe smaller than its card is nobody's problem). ONE job a desk (`size`, role PM, priority 1, after the verdict
   jobs, before `research_daily` and the desk streams). The unit key is the seat's state
   (`<BOT>~<LOOK>~<cap>on<capital>`); a finished or live-claimed size job covers each of its units for good
   (`size_done_units`), so a PM who holds in writing is asked again only when the cap or the capital moves.
5. `desk_size_lines(pod, cards)`: one SIZE line per card of the desk under every desk job (PM, quant, trader).
6. `roles/PM.md`: what a `size` job asks for (re-run the card, one line in `decisions.jsonl`, holding is a decision).

## Contracts
No engine, fund, scripts, strategy, data, roster, allocation or locked value changes. The dispatcher changes no
size: it names the gap and the PM decides. `plan()` stays a pure function (`size_cards=` is passed in). Nothing
raises on a missing folder, a broken card or a bot that is gone.

## Plan
Regexes and the five functions beside `_context()`; `plan(size_cards=None)`; `_context()` reads the cards; `main()`
prints the SIZE lines; tests in `tests/test_dispatch.py`; the role text; the live queue read with `status --no-push`.

## Edge cases
A card with no seat (a pool, a desk card): a line, never a job. A retired bot or a non-active account: nothing. A
seat on a dead desk: no job (`plan` filters on live pods). Two cards for one desk: one job, numbered. A Rookie whose
week ends: the share is recomputed on the new capital, "about", and the line says the card is old. A cap cut to the
card: no job. The same seat state after a finished job: no job.

## Acceptance
- `python3 -m pytest -q tests`, `python3 scripts/validate.py --strict`, `python3 scripts/drill.py` pass.
- On the live repo `python3 ops/dispatch.py status --no-push` starts with exactly two size jobs: P4 (P4-07 at 270%,
  P4-08 at 375% of a probe) and P6 (P6-06 at 30%); P1-04 and P3-05 (100% of their probe cards) are lines, not jobs.
