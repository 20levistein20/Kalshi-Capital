# P6 gate-count audit: patient, blind or broken? (2026-12-11, P6 researcher)

**Why.** The newest LESSONS rule (from the P4-04 post-mortem) says the PM must tell a patient zero-order bot from a blind one by
what its gates let through, not by its order count. P6-02/03/04/06 are taker arb scanners and only `ctx.log` when they fire
(p6_game_ladder_sweep.py:211, p6_game_line_coherence.py:206, p6_moneyline_basket.py:189, p6_prop_ladder_pair.py:200).

**Method.** `p6_gate_count_audit.py` replays all 110 ok snapshots (12-09 01:36Z to 12-11 09:04Z; there are no Dec 1-2 snaps
under data/snaps) through each bot's own code. It builds the real `engine.sdk.Context` from `engine.runner.build_view` with a
stub $2,500 account, captures `on_tick` orders without executing them, and carries `mem` between snaps. Window and parse gates
call the bots' own functions (`collect`, `games`, `events`/`tradeable`, `ladders`). Candidate loops are re-implemented only so
that sub-threshold margins can be counted (line numbers are in the script header). On every snap the bot's own
`sweep`/`baskets`/`no_basket`/`yes_basket`/`best_pair` agrees with the re-implementation: 0 mismatches. Net margin uses the
bot's own formula and `ctx.fee`, at its displayed size q = floor(0.5 × ask size). Margins are in cents per contract.

| bot | in-window med / min / max | groups (med) | candidates (med/snap) | gross>0 | net>0 | sized net >-1c / >-2c | per-snap best net, median | best net (gross), where, when | orders | crashes |
|---|---|---|---|---|---|---|---|---|---|---|
| P6-02 ladder sweep | 90 / 48 / 145 events | 103 ladders | 53,894 (474) | 1 | 0 | 0 / 15 | -2.8 | -1.0 (+3.0) KXNCAAMBSPREAD-26DEC10BLUEVMI VMI2 YES@.35 + VMI7 NO@.62, 12-10 02:34Z, ask size <2 lots | 0 | 0 |
| P6-03 ML vs spread | 225 / 195 / 246 games | 47 with ML+spread | 180,720 (1,472) | 0 | 0 | 0 / 48 | -3.9 | -2.0 (-1.0) KXNFLGAME-26DEC13CHIMIA CHI NO@.08 + SPREAD MIA2 NO@.93, 12-10 18:21Z | 0 | 0 |
| P6-04 ML basket | 184 / 145 / 204 events | 51 events with <2 legs listed | 30,728 (281) | 118 | 0 | 46 / 838 | -1.3 | -0.4 (0.0) KXNCAAMBGAME-26DEC09JACUSF NO x2 @.03/.97, 12-09 10:17Z | 0 | 0 |
| P6-06 prop pair | 12 / 0 / 65 prop events | 32 player ladders | 49,149 (48) | 0 | 0 | 0 / 0 | -10.2 | -3.8 (-3.0) KXNFLRECYDS-26DEC10MINNE NERDOUBS87 70 YES@.08 + 80 NO@.95, 12-10 23:25Z | 0 | 0 |

No in-window market failed to parse for any bot (`ladder_of`, `team_line`, `rung_line`/`subject_key`). The only parse misses are
the 9-letter game codes in defect 1.

**Harness self-test.** In a copy of the 12-10 00:32Z snap I planted one 6c violation per bot. Each bot's own `on_tick` then
emitted both legs (x25; logged net 4.1c, 3.0c, 3.2c and 3.0c). So the replay does see trades when they exist, and the zero
orders on the real snaps are not a wiring artefact.

## Positive control: P6-04, KXNBAGAME-26DEC10UTALAL (live fill 12-10 01:00:14Z, LAL YES 8 @0.70 + UTA YES 8 @0.24)
No snapshot shows the basket at or above zero. YES-basket by snap: 00:32Z (-28 min) LAL ask .78 + UTA ask .25, gross -3.0c,
net -5.6c. 01:02Z (+2 min, the next slow tick) LAL .66 + UTA .34, gross 0.0c, net -3.3c. From 23:00Z to 02:34Z the best gross
is 0.0c and the best net -3.0c, and the bot fires on none of these snaps. Between the two snaps LAL's ask fell 12c and UTA's ask rose 9c. The fill's 0.94 sum
pairs a mid-move LAL ask with a pre-move UTA ask, which no single snapshot contains. This agrees with the CRO print audit
("UTALAL set also fails"): it was a book-vintage lock, not a coherent-book violation. Planting the fill's own asks (.70/.24)
into the 00:32Z snap makes the bot fire at a logged 3.2c net, so the replay would have caught a real 6c gap.

## Verdicts
- **P6-02: PATIENT.** In-window is never below 48 events, with about 100 ladders and about 470 rung comparisons per snap. It found 1
  gross violation in 110 snaps, and that one had a sub-2-lot ask. The median per-snap best is -2.8c.
- **P6-03: PATIENT, far from firing.** About 225 in-window games and 1,470 identities per snap, with 0 gross violations in
  180,720 evaluations. The best is -2.0c, on one thin NFL pair (CHIMIA).
- **P6-04: PATIENT, the closest to firing.** About 184 in-window events per snap. 118 candidate-snaps were gross-positive
  (93 at +1c, 23 at +2c and 2 at +3c; 73 of them sized), but the taker fees took every one below zero. 46 sized
  candidate-snaps came within 1c. The median per-snap best is -1.3c.
  **It has defect 1, which fails open.**
- **P6-06: PATIENT, not blind, but sparse.** It saw 0 in-window events on 12/110 snaps. Every gap is explained by what was listed:
  - 12-09 03:08 to 04:39Z and 18:56 to 19:57Z: no P6-06-series prop was listed for a pre-game slate. The Dec 10 NBA props first
    appear at 12-09 20:28Z.
  - 12-11 03:30 to 05:30Z: the Dec 10 slate was in play.
  - As of 09:04Z the one Dec 11 NBA game (SASBOS) shows only `KXNBAPTSCOMBINED`, which is not in its series. KXNBAPTS is a
    priority series, fetched whatever its volume, so this is "not listed (or unquoted)" rather than a fetch drop.

  Watch item: if KXNBAPTS-26DEC11SASBOS is still absent by about 20Z, check it with the public connector. The ladders are
  coherent by wide margins (median per-snap best -10.2c, nothing within 2c).
- **None is BROKEN:** across 440 bot-snaps there were 0 crashes and 0 in-window parse failures.

## Defects
1. **P6-04 skips its pre-game cutoff for game codes over 8 letters (fails open).**
   - Cause: `_GAME` allows only 4-8 team letters (p6_moneyline_basket.py:18). For KXNCAAMBGAME-26DEC08UTRGVTXST and
     -26DEC12STNHMASSL, `is_game` (:69-71) is False. The event is still admitted through the `mx` flag (:94), and `tradeable`
     returns True at :85 without the start check (:81-84).
   - Measured: UTRGVTXST was let through at 12-09 01:36, 02:07 and 02:37Z, 36-97 min after its estimated start of 01:00Z, so in
     play. Only the NO-basket applies there (`exhaustive` needs `is_game`). No order resulted.
   - Risk: this is the in-play phantom-lock path from the P8-10 post-mortem.
   - Fix (PM/dev): widen to `{4,10}`, or fail closed by making every `*GAME` series market that is not a game untradeable.
2. **P6-03 drops the same games without trace (fails closed).** The same regex is at p6_game_line_coherence.py:19 and :30. It
   dropped 64 market-snaps from 3 events (UTRGVTXST GAME/SPREAD, STNHMASSL).
3. **fund/subjects.py:33 has the same regex** (not a P6 file; this is for the Head of Engineering). For these games
   `subject_key` returns `E:<event>`, so a game's ML and spread become two subjects. P6-06 also drops such a game's prop ladders,
   because the subject has no `|`. Only these 2 NCAAMB events were measured.
4. **All four bots go against the 12-11 logging rule.** They log only on a fire. Suggestion: one `ctx.log` line per tick, e.g.
   `in-window 184, cands 281, gross>0 2, best -1.3c`. The numbers above are what that line would show.

## Limitations
- **Snapshot cadence.** The snaps are 30 min apart, while the live bots tick every 2 min, so they see about 15 times as many
  frames. Fast ticks also re-quote by ticker, so leg vintages differ, which is how the UTALAL fill arose. A clean snap result
  bounds coherent-book violations; it does not bound vintage locks.
- **Book depth.** Snaps hold top of book only (no `lv`), so P6-02's sweep walks one level.
- **Fields rebuilt or assumed.**
  - `nbs`/`nas` are not stored in the snaps; the script rebuilds them as engine/adapters/kalshi.py:107 does.
  - Limits are assumed ($500 per market, $750 per subject). They affect sizing only.
  - The replay holds no positions.
- **Markets missing from the snaps.** Markets with neither a bid nor an ask, and non-priority series with vol24 < 25 or a spread
  > 25c, are missing from the snaps. They are also missing from the bots' live view (it is the same fetch), so this is not a replay
  gap.
- **Thin books.** For a book under 2 lots, net is computed at q=1 and the candidate is not counted as sized.

**Rerun:** `python3 pods/P6/research/p6_gate_count_audit.py` (add `--per-snap` for per-snapshot rows, `--control` for every
UTALAL frame). Read-only on data/; runtime about 25 s.
