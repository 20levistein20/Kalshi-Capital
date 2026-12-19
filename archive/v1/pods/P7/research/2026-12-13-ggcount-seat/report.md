# EVENTS-006 seat prep (2026-12-13 ~18:15-18:30Z, P7 developer subagent; PM-checked)

**Verdict:** gate **SHIP**, new hash **d81f4997639b033d** (was 651968e927e3e7e6). Pytest: 78 passed. **Not seated:** the engine frame lacks the ladders and legs (see §4).

## 1. Sources
| Source | Opened |
|---|---|
| ABC7 nominee list (cited in the docstring) | no: the fetch permission prompt timed out |
| Variety AU nominations story | no: same reason |
| KUOW/NPR "2027 Golden Globe nominations: the full list" (https://www.kuow.org/npr-news/2026-12-07/2027-golden-globe-nominations-the-full-list) | yes: a stored copy from 11:48Z, restructured by the fetch tool, so not verbatim |
| Kalshi get_event_odds rules_primary for 13 KXGGWINNER film events, plus the KXGGCOUNT-10JAN27ODY ladder | yes, 18:15-18:17Z |
| Kalshi get_market_orderbook for ODY-3, WHN-2 and AAS-1 | yes, ~18:20Z. The PM re-pulled ODY-3 at ~18:22Z (YES .59x5/.58x200, NO .36x1/.35x100): matches |

## 2. Mapping check
- **Table entries.** All 29 NOMINEE_FILM entries were run through the strategy's own WIN_RE and norm over the engine rules cache.
  - Each resolves to exactly one live leg, and none is ambiguous.
  - Each is attributed to the same film in the KUOW list.
  - The live rules_primary matches the cache string for string.
- **Category count vs ladder length** (film-named legs + table legs):

  | Film | Mapped | Ladder |
  |---|---|---|
  | The Odyssey | 8 | 8 |
  | Wild Horse Nine | 5 | 5 |
  | All of a Sudden | 5 | 5 |
  | The Invite | 7 | 7 |
  | La Bola Negra | 7 | 7 |
  | The Debut | 6 | 6 |
  | Possible Love | 4 | 4 |
  | Toy Story 5 | 3 | 3 |
  | Project Hail Mary | 3 | 3 |
  | Obsession | 3 | 3 |
  | Artificial | 3 | 3 |

- **Out of scope.** Six films have ladders but no table rows: Behemoth!, Fjord, Digger, Fatherland, I Play Rocky and Wildwood. The code skips them by design (it fails closed). The developer did not add them; that would widen scope and needs a committee.
- **Table changes:** none.

## 3. Diff (inside the EVOLVE-BLOCK only)
- New PARAMS: `min_qty: 10` and `min_usd: 5.0`.
- The entry skip now also applies when the final quantity is below min_qty, or when its cost plus fee is below min_usd.
- Nothing else changed.

## 4. What it would trade, and the blocker
Live at ~18:20Z, run by the strategy's own on_tick through engine.sdk.Context (`would_trade_now.py`, output in `would_trade_now_out.txt`):

| Strike | Side | Qty | Limit | ind / com | fair_cons | Edge after fee |
|---|---|---|---|---|---|---|
| ODY-3 | NO | 102 | .42 | .427 / .399 | .4267 | +13.6c |
| WHN-2 | NO | 102 | .48 | .433 / .370 | .4333 | +6.9c |
| AAS-1 | none | | | | | the new guard removes the 2-lot |

- Five strikes are skipped because the two dependence models disagree on the sign of the edge (e.g. ODY-4 NO is +12.8c independent but −1.1c comonotone).
- **Blocker.** Run on the engine's actual 18:03Z frame, it prices 0 of 3 films:
  - ODY, WHN and AAS strikes have been absent from the frame since 12-11;
  - required legs are missing (SACTR27-SMOR, DACTO27-MDAM, BOX27-THE, DACTR27-VEIF);
  - the scan drops vol24 < 25, and these strikes show 0;
  - the 20-ticker watch cap cannot cover the ladders plus the legs.
- If seated now, the bot would sit idle until the idle rule retires it. Engineering request: `ops/requests/P7-ggcount-universe.md`.
