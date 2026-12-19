# Committee memo: p7_ggcount_coherence (EVENTS-006, "GG win-count vs winner legs")

Gate: SHIP, hash d81f4997639b033d (recomputed with `scripts/admit.py file_hash`: matches), clock slow. Smoke and replay:
0 fills, warning "never traded in three synthetic worlds". No replay episode holds a KXGGCOUNT market, so that 0 is
empty (LESSONS P4-01), not evidence either way.

## Can the bot see its markets? (checked in code: the 12-13 seat report's "blocker" is wrong)
- Slow ticks always run the full `kalshi.fetch` (engine/fetch.py:48-51). Every market of each series in the scan order
  goes into `priority` (engine/adapters/kalshi.py:373-376). `_finish` applies `min_vol24` 25 and `max_spread` only to
  non-priority markets (:293-297), and `max_markets` 900 only to that tier (:302-305).
- `prefix_series` on data/cache (16,406 open events, sweep complete) returns 200 series. The cap binds (231 open
  candidates), but KXGGCOUNT is 9th and KXGGWINNER 13th, because the KXGG group is reached early via P8, which sits
  ahead of P7 in `pod_priority`.
- The seat script's "engine frame" was `data/snaps/2026-12-13/1803.json.gz`. runner.py:477-481 compacts that file to
  markets with vol24 > 0 or held/resting/watched, so this is LESSONS P7-04 again ("not in data/snaps ≠ not in the
  frame"). The 20-ticker watch cap limits depth, not visibility. `ops/requests/P7-ggcount-universe.md` can be withdrawn.
- **Residual gaps.** All of these fail closed: the film is skipped, and none produces a wrong fair.
  - (a) Markets with neither a bid nor an ask are dropped (kalshi.py:291).
    - A dropped leg adds 0 mass anyway.
    - A dropped declared nominee leg makes `found != declared`.
    - A dropped strike leaves rules.json at the next prune (runner.py:488; the file holds 15,266 entries against the
      3,000 limit), so the ladder-length check fails.
  - (b) An HttpError on the KXGGWINNER request drops the whole series for that scan (kalshi.py:369-371).
  - (c) The hourly event sweep `break`s on an HttpError and caches what it has. `prefix_series` then treats a partial
    sweep as complete and can omit both GG series for up to 1 h. If the sweep returns nothing, the fallback
    `sorted(all_series)[:200]` (fetch.py:42) puts KXGGCOUNT 238th and KXGGWINNER 289th of 497, so both are excluded.
  - `fetch_light` does not matter here: this bot runs on slow ticks only, and the light path re-quotes the whole
    carried universe anyway.
- **Depth.** Without `lv`, `ctx.book` and the broker see top of book only. The first passing tick sizes off level 1.
  Near-miss strikes are watched, so the next slow tick carries 5 levels.

## Live books, 2026-12-13 ~22:00Z (public reads)
- **ODY-3:**
  - YES bids .60×200, .59×5, then .30×5. NO bids .36×1, .35×100, .34×200, .31×200, then .16×49.
  - That gives YES .60/.64 and a NO ask of .40×200.
  - The DLP moved 2c toward a richer YES since 18:22Z (it was .59×5/.58×200).
- **WHN-2:**
  - YES bids .53×5, .52×200, then .11. NO bids .39×1, .38×200, then .19×49.
  - That gives YES .53/.61 and NO asks of .47×5 and .48×200.
- **DIR27:** Nolan .67/.68 (vol24 1,078; it was .71/.72 on 12-11), McDonagh .01/.02. Sum of mids about .99.
- **CACTO27:** Malkovich .83/.84. Sum of mids 1.03, so normalised .811, unchanged from 18:20Z.
- **Edge now**, with the other legs held at their 18:20Z values (not re-pulled):

  | Strike | Indep / comonotone | NO ask | Edge after fee | With every leg at its YES ask (12-13 11Z) |
  |---|---|---|---|---|
  | ODY-3 | .427 / .399 | .40 | **+15.6c** | still +4.1c |
  | WHN-2 | .433 / .370 | .48 | **+6.9c** | +0.3c |

## Bull
1. **A liquid anchor and a mechanism.**
   - The count is a deterministic function of the film's category results ("an individual award for work on that
     project counts").
   - The legs trade: Nolan's leg has vol24 1,078 and OI 16.6k. The ladder is one 200-lot DLP with vol24 0 that
     re-centres only when lifted.
   - The only bracketed GGCOUNT prints were cross-book lifts toward leg value. WHN-1 sat 6.5c under its legs before a
     200-lot lift re-centred it 8c. Informed ladder flow trades toward the legs, which is this bot's side.
2. **Three checks over 55 h, same sign.** The ODY-3 gap was 14.5c, then about 13c, and is now about 15c. WHN-2 went from
   11.7c to about 7c. The pre-seat kill rule was never met.
3. **Dependence is handled honestly.**
   - It trades only where the independent and comonotone fairs agree, and it uses the worse of the two.
   - For both live strikes the expected count sits below the strike (2.33 vs 3; 1.42 vs 2). The fair is therefore
     driven by the leg sum, not by the copula.
   - ODY-3 survives every leg priced at its YES ask.
4. **It fails closed.**
   - The mapping checks out 29/29 and the ladder lengths 11/11.
   - A missing, wide or incomplete leg, or a disagreement between rules and strike, skips the film.
   - Entries stop Jan 9 15Z.
5. **It is in the frame, small and partly hedged.**
   - ODY and WHN compete for Director and Supporting Actor, so the two NO positions partly offset.
   - Positions held to settlement keep it clear of the idle rule.
6. **A cheap test of a portable idea.** The Grammys (KXGRAMMYCOUNT, Feb 7) are the out-of-sample repeat.

## Bear
1. **The mark can retire it before the ceremony.**
   - Marks use the best bid (broker.py:63-73). A new NO marks at −4c on ODY, where the bid is a 1-lot, and at −9c on
     WHN.
   - Behind the DLP the NO bids are .16 and .19. The DLP has pulled before: on 12-10 between 08:41 and 09:42Z every
     strike was 50-70c wide.
   - At the coded caps ($150 per strike, a re-lift on any 2c fair move), a DLP pull marks these two strikes about $180
     down: −15% of a $1,250 Rookie, so the Referee retires the bot and flattens at .16-.19.
2. **A 15c gap visible for 55 h is also evidence against the fair** (P4-09). WHN-1 and LBN-2 were lifted; nobody
   took ODY-3's $100+ claimed edge. ODY-3 got 2c richer today while Nolan was flat.
3. **The derived fair has no measured error** (P5-01, P7-02 LOO).
   - The 3c margin sits against legs up to 12c wide. WHN-2 is +0.3c with legs at their asks.
   - Legs can be as stale as the ladder (SCORE27-THE .52/.61; BOX27 .16/.24).
4. **Paper flatters it.** The broker fills half of the DLP level with no impact and resets every tick, while a real lift
   re-centres the DLP 7-8c. After a 2c fair move, the paper bot re-lifts a quote that live trading would already have
   moved.
5. **Correlation outside the gate.**
   - `fund/subjects` keys E:KXGGCOUNT-…ODY apart from E:KXGGWINNER-DIR27, so caps never join a ladder to its legs.
   - Nor do they join this bot to P7-05's KXGGWINNER book (NEL27-LAB moved .45→.66 with no news and feeds the LBN
     fair).
   - One ceremony night is one P7 bet.
6. **n=1.** At most about 10 strikes settle on Jan 10: no Sharpe, no graduation, and the Grammy repeat needs new
   regexes.

## Committee view
**SEAT WITH CONDITIONS.** The engine can see the ladders and legs: the blocker was the compacted snapshot, not the
frame. ODY-3 shows about 15c of edge that survives every leg at its ask, which is enough to pay for a capped n=1 test.
WHN-2 is inside the legs' spread error. As coded, though, the book a DLP gap can mark down is larger than the −15% line
at minimum allocation. Seat only after a re-gate with one PARAMS change: `strike_usd` = `clip_usd` = 60 (one clip per
strike, no re-lift) and `film_usd` 120. With that cap the worst DLP-pull mark on ODY-3 plus WHN-2 is about $55 (4-5% of
$1,250). The seat decision must also record that this bot and P7-05's KXGGWINNER positions are one ceremony bet that
the subject caps do not join, and P7-05's GG legs must be reviewed alongside this bot's book.

## Kill conditions (pre-declared)
1. **Frame.** If the bot logs "films priced 0" on 4 consecutive slow ticks while public reads show the ODY/WHN ladders
   and legs two-sided, retire it while flat, if it is, and file the case with Engineering.
2. **Informed other side.** If two GGCOUNT prints on a film the bot holds re-centre the DLP 5c or more *away* from leg
   value while that film's legs move less than 2c, retire the bot (P7-01 m1 bear 1 come true).
3. **Outcome.** If net realised P&L is below 0 after the Jan 10-11 settlement, there is no Grammy port without the
   legs-at-ask fair. A second negative ceremony kills EVENTS-006.
