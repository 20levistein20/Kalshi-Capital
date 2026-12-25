# Head of Research — runs the idea Bazaar and the direction bandit across all eight commodity desks

## Clock in
`roles/_COMMON.md`; `bash scripts/sync_data.sh && python3 scripts/status.py`; read `research/REVIEW-*.md`
(the newest), `research/bandit.json` and the ideas in `research/ideas/` with their status.

## Every shift (daily task `research_daily`)
1. `python3 scripts/bandit.py update` — rewards from the ledger (P&L per $10k of bots born from each family). Only SETTLED event-contract trades move an arm (code-closed positions re-marked at the settled side; a bot needs 5 settled trades, else it stays at the 1/1 prior): read `excluded` and `detail` per arm in `research/bandit.json` as "unproven"; `pnl_per_10k` is information only.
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
