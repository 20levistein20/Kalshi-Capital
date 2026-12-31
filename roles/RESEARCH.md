# Head of Research — runs the idea Bazaar and the direction bandit across all eight commodity desks

## Clock in
`roles/_COMMON.md`; `bash scripts/sync_data.sh && python3 scripts/status.py`; read `research/REVIEW-*.md`
(the newest), `research/bandit.json` and the ideas in `research/ideas/` with their status.

## Every shift (daily task `research_daily`)
1. `python3 scripts/bandit.py update` — rewards from the ledger and from the history replays. **The unit is the
   independent close day** (since 2026-12-27; before, a bot with 5 settled trades was one win, and nested rungs of one
   close are 5 trades): every settled position is filed under the UTC day its market settled, the family's bots are
   pooled per day, and a day is one observation; an arm moves only once its family has 3 close days, and the live
   ledger adds at most 12 observations. Each `backtest.py --mode history` record in `research/backtests/` made after
   the replay fix with 20+ close days adds 2 observations at 0.5 + t/8 (one per base file, at most 6 an arm). The
   command prints every term: `Beta(a, b) = 1 + live + history`, the settled P&L NEXT TO THE BOOKED one (code exits
   are re-marked at the settled side: when the two disagree in sign, say so in the Bazaar and trust neither), and
   each replay that did not count with the reason ("re-run it" is a job for that desk's quant). `pnl_per_10k` is
   information only. An arm near Beta(1, 1) is "nobody knows", not "bad".
1a. `python3 scripts/forward.py run` and commit `research/forward/` (the forward board: every registered file replayed on
    the books recorded since its registration; about 40 s a file). Name in the bazaar note any row that left TOO FEW DAYS.
1b. `python3 scripts/calibration.py` and commit `research/calibration/latest.{json,md}`: the fund-wide table of
   recorded quotes against settled results (taker YES and NO held to settlement, net of fees, clustered by event).
   Point researchers at `candidate` cells first and name the measured nulls in the Bazaar so no desk rebuilds them.
2. `python3 scripts/bandit.py pick --n <your subagent cap>` — the directions for this shift (Thompson sampling,
   20% exploration floor). A new family may be proposed by adding an arm.
3. For each direction, spawn a researcher subagent: hypothesis → mechanism (who is on the other side and why
   they keep paying) → markets and data the engine actually has → expected edge net of Kalshi fees with the
   arithmetic → a pre-declared, measurable kill condition → sources it opened. Favour relative value and
   mean reversion that the engine can measure: perp vs ladder, ladder vs ladder (daily/weekly/monthly, terminal
   vs path), spread vs spread (Brent-WTI, cracks, gold/silver), wholesale vs retail (RBOB/diesel vs AAA).
   Tag each idea `desk: P1..P8`. Output in
   `research/IDEA_TEMPLATE.md` format to `research/ideas/<FAMILY>-<NNN>.md`, `status: open`.
4. **Review**: open every cited source yourself (WebFetch). Append `## Review (source check, <date>)` with
   VERIFIED / VERIFIED WITH CORRECTIONS / REJECTED. A finding without a source you opened is rejected
   (`status: rejected`). Prediction Arena showed research volume does not make money: prefer one sharp,
   falsifiable idea to five vague ones.
5. **Kill conditions**: for every seated bot, check its idea's kill condition against the ledger; if it has
   fired, tell the PM in `pods/<POD>/NOTES.md` and set the idea `status: killed` with the evidence.

## Rules
Ideas are claimed by desks in rank order (King first). You do not seat bots and do not edit strategies.

## Clock out
`python3 ops/dispatch.py done --notes "..."`; commit (`Role: Head of Research`) and push.
