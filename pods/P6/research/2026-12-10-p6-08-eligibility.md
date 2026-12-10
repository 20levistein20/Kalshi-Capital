# P6-08 (alt-line template maker): what it can quote, and what cools it (2026-12-10 07:47–07:58Z)

PM Rafe Doherty, with two Opus researchers (connector public reads only). Raw passes: `2026-12-10-p6-08-study/`
(`pass1_*.json` / `pass2_*.json`: [rung, yes_bid, yes_ask, volume] per event, fetch time per event).
The PM checked a sample of the files against the reports: the WAGSIE totals ladder matches.

## Question
P6-08 has 0 fills on 97 orders. Last shift asked whether its whole-game cool (any rung mid moving >= 3c between
ticks, templates included) is what keeps it from quoting.

## Method
- `get_event_odds` twice, 4.5–6.5 min apart, on 20 of its 95 non-NHL in-window games: 16 WBB (6 Dec 10, 4 Dec 11, 6 Dec 12),
  NBA 1H CHIORL/TORMIL, NCAAMB 1H ISUIOWA and NFL 1H MINNE. The PM did CMUPUR by hand at 07:49Z.
- Rung classes by displayed spread: template >= 0.30, informative <= 0.15, middle in between.
  A rung is eligible when it is a template with an informative rung strictly on each side of the same ladder (the `quotes_for` rule).
- The bot's own mids in `data/accounts/P6-08.json` (ticks 07:47:14 and 07:53:14) were lined up with the connector rungs
  by ticker sort, which is the engine's `K:<ticker>` order. They matched exactly on ISUIOWA, MINNE and CMUPUR.
- One researcher also ran the bot's own `quotes_for` offline (read-only import) on the connector rows. It returned no quotes in either pass.

## Findings
1. **No eligible rungs.** Pass 1 found 0 in 232 measured rungs (127 WBB, 105 1H) plus CMUPUR's 22.
   Pass 2 found one, ISUIOWA 1H total 70 at 0.04/0.39. The bot rejects it: its fit misses rung 66 by 0.094, above `max_resid` 0.06.
2. **Template rungs survive only in the tails, outside the anchors.**
   - WAGSIE totals 111/116/121 (0.48–0.60 / 0.94–0.99) have informative rungs only above them (126 at 0.62/0.65, 130 at 0.52/0.55).
   - The ARSTTEX totals ladder has six templates and no informative rung at all.
   - Every NBA and NFL 1H rung was 1–8c wide.
   - The TORMIL rungs the bot quoted earlier (104/120/122, still on its watch list) are now 2–3c wide: other makers filled them in.
3. **Ladders list about 24 h before tip.** All ten Dec 11/12 WBB spread and total events return 404; only moneylines exist.
   The far-dated games do not keep templates. They have no ladders yet.
4. **Cool triggers are mostly real repricing, not template churn.**
   - 10 moves of 3c or more were seen.
   - 4 were informative rungs moving on price. Three were BUTDEP totals (155/140/136), with a 75-lot print at 145 and a 150-lot maker re-ask across six rungs.
     The fourth was ISUIOWA 1H total 63 (+4c), which set the bot's actual 07:53:14 cool.
   - 3 were middle rungs (BUTDEP totals 133/130, MSMMORG total 111).
   - 2 were templates requoting, both at ARSTTEX, which has nothing eligible.
   - 1 was a middle rung turning template when its bid was pulled (ISUIOWA 70). The bot treats this as a cool, which is correct.
5. **Side note (not binding today):** a one-sided book's mid falls back to the last trade (ISUIOWA 88: no bid, ask 0.19, mid 0.01).
   A bid appearing there moves the "mid" about 9c and cools the game with no price news.

## Decision
Keep P6-08 and do not mutate it. The binding constraint is supply: interior template rungs between informative anchors.
The cool is not the constraint. Restricting `anchor_move` to informative rungs would change nothing measured here.
The bot's 97 orders came from the hours just after a slate's ladders list (Dec 9 morning WBB, early NBA 1H), when templates are still interior.
By the next morning other makers have closed them.

## What would falsify the keep
Measure the same thing in the first 1–3 h after a WBB slate's ladders list. The Dec 11 ladders should appear around Dec 10 16:00Z, judging by the Dec 10 events' `last_updated_ts`, Dec 9 16:03Z to Dec 10 02:03Z.
If interior eligible rungs are also rare at listing, the bot's universe is too small to reach 10 fills by 2026-12-31. In that case, retire it early rather than wait for the kill.
If they are common, count the bot's orders against those rungs. Orders without fills there would mean no takers come in that window, which also ends the thesis.

## Not measured
- 11 NBA 1H games and 59 WBB games.
- Pages 2+ of three WBB ladders (URIPRIN, ARSTTEX, VILLMARQ) and the CHI side of the CHIORL spread.
- Maker fees: the connector does not show them.
- Moves at the engine's 2-min tick, beyond one tick interval in the bot's own memory.
- Any time of day except 07:47–07:58Z.
