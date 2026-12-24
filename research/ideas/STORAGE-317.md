---
id: STORAGE-317
title: Census of every Kalshi series in the engine's universe that settles on a scheduled release or inventory number - every one of the 25 series is already owned by a STORAGE/INVENTORY/CRACK/CROSSTENOR/OVERREACT/MAKER idea, the ledger holds 0 settled rungs of any EIA/Baker Hughes/BLS/ERCOT/PortWatch series (only 25 AAA/diesel rungs), and no ladder-structure inconsistency survives the 1.5-3.4c fee wall on the touch (REJECTED, no new angle; reopen only on a new series or 15 settled weekly events)
family: storage
desk: P1, P3, P4, P7
mandate: P1, P3, P4, P7
author: researcher (Head of Research, storage direction)
status: rejected
claimed_by: null
created: 2026-12-24
---

## Hypothesis
**None is claimed.** The brief was to find the single best unexplored scheduled-release ladder with a measurable, fee-surviving inconsistency. After enumerating the universe from `data/snaps` and `data/meta/rules.json` (below) and reading every idea that names each series, I found no series that is both uncovered and testable. The honest finding is that the storage/release surface is saturated: the remaining question for each series is a forward scorer already pre-registered in another file, not a new idea. I write this so the next researcher does not repeat the census.

## Mechanism (who is on the other side) - why no edge survives here
The recurring counterparty on these ladders is a resting seed or a retail one-way flow, not an informed trader reacting to a release (STORAGE-307: the KXEIACRUDEW seed sits at centre 422.0 with 1c spreads and open interest 109; INVENTORY-715: the 12-30 seed is 10c wide, 200 lots a side; INVENTORY-712: one 692-lot flow on one SPR rung). That is a real mechanism, but every file that found it also found that the fund cannot yet prove it: n_eff is one subject per week. Nothing I can add changes that, and I will not claim edge from a mechanism I cannot measure.

## Markets and data (census, `research/notes/storage_316_census.py`, output `storage_316_census.out.txt`, `python3 -I . ` from the repo root)
Ledger: 209 snapshot frames, 2026-12-19 to 2026-12-24; `data/meta/settled.json` holds **55 settled rungs in 7 series, all price-index ladders (KXAAAGASD, KXDIESELD, KXDIESELW, KXBRENTD, KXCOPPERD, KXGOLDD, KXWTI) and 0 rungs of any release-keyed series below**. So a settled-outcome test of any release ladder cannot be run from the ledger; only frame-level tests can, over 5-6 days.

| Series | Settles on (scheduled number) | Frames / max rungs / two-sided / median spread / max vol24 | Owner (already done or pre-registered) |
|---|---|---|---|
| KXEIACRUDEW | EIA WPSR weekly commercial crude, Wed 10:30 ET | 184 / 11 / 99% / 3c / 6,124 | STORAGE-307 (API pass-through), -311 (post-print reversion, parity), -312 (calendar), INVENTORY-715 (year-end draw), -705 |
| KXSPRLVL | EIA WPSR SPR level, same release | 134 / 5 / 15% / 10c / 697 | INVENTORY-704, -712, STORAGE-314 (date ladder) |
| KXEIAGASINVM | EIA monthly total gasoline stocks, first print | 85 / 1 / 100% / 8c / 200 | INVENTORY-716 (weekly-to-monthly gap), -705 |
| KXOILRIGS | Baker Hughes oil rigs (AOGR table), end of 2026 | 168 / 11 / 47% / 1c / 800 | INVENTORY-706, -707 |
| KXBARRELS | EIA US oil production | 207 / 3 / 100% / 4c / 1,641 | INVENTORY-708 |
| KXNGASMAX/MIN | EIA Henry Hub spot, year max/min | 209 / 6 / 62% / 5c / 1,069 | STORAGE-315 (rejected), CROSSTENOR-612 |
| KXUSGASCPI | BLS/FRED gasoline CPI, Jan 13 | 127 / 2 / 100% / 12c / 156 | CRACK-206 |
| KXERCOTHOUM | ERCOT Houston Hub RT average, Dec | 158 / 3 / 97% / 6c / 1,560 | INVENTORY-716 (data blocked), INVENTORY-713 note |
| KXHORMUZWEEKLY/PEAK/MAX/AVG/NORM/ZERO, KXMAXSHIPSHORMUZ | IMF PortWatch, Tuesday weekly | 209 / 36 / 91% / 2c / 176,113 (NORM) | CROSSTENOR-607, -617, -618, OVERREACT-822, MAKER-809, BARRIER-507 |
| KXAAAGASW/D/M, KXDIESELD/W/MON/YE, KXAAAGASCD<state>, KXAAAGASEOYNJ | AAA daily national/state average | 25-72% two-sided, 1c spread, vol24 up to 178,539 | PASSTHROUGH-401..407, CRACK-207/208/210, STORAGE-310, OVERREACT-828/842, MAKER-813, SPREADMR-209, CROSSTENOR-611/612 |
| Gas storage (Bcf), distillate/gasoline weekly stocks, Cushing, refinery runs, OPEC, STEO ladders, COMEX/LME stocks | no ladder in the engine's snapshots | 0 | STORAGE-305/308/309/313 (gas via the HH ladders), INVENTORY-709/710/711 (state/STEO ladders, not in current snaps) |

## Expected edge net of fees and spread, and capacity
No edge is claimed. The cost wall every candidate would have to clear (taker `ceil(0.07*C*P*(1-P))`, series fee list `["k", 1.0, 0]` in the frames, maker 0): per contract at C = 100, 0.14c at P 0.02, 0.63c at 0.10, 1.32c at 0.25, 1.75c at 0.50 (census output). Add half the touch spread: 1.5c on KXEIACRUDEW (3c), 5c on KXSPRLVL (10c), 0.5c on KXAAAGASW/Hormuz-type 1c books. A hold-to-settlement trade therefore needs a measured edge of about 3.3c at the body of KXEIACRUDEW and 6.8c at the body of KXSPRLVL, and the only series with a ladder narrow enough to carry a lock (KXHORMUZ*, KXAAAGAS*) were already priced against that wall in CROSSTENOR-617/618 and CROSSTENOR-611/612 (CROSSTENOR-611: 0 of 4,754 exclusive-set frame-events net-positive).

The one live structure I measured that no file has (saved connector read, `research/notes/storage_316_kxsprlvl_26dec30_event.json`, 2026-12-24T10:31Z; script `storage_316_spr_dec30.py`): KXSPRLVL-26DEC30 (week ending Dec 25, close 15:29Z one minute before the 10:30 ET print) has four two-sided rungs, 254 .91/.98, 255 .77/.87, 256 .33/.43, 257 .02/.12, and **ask-only 5c rungs 259-265 with no bids**. Mids imply a median of 255.7 Mbbl. The no-trade band on the 256 rung (the knife-edge) is 0.315 to 0.447 in P(YES), 13.3c wide; on 255 it is 12.0c, on 257 10.9c. A seller of the 5c asks has nothing to hit (no bid), so the dead wing carries no capturable edge. Capacity: 100 lots a side per rung, about $43 at risk on the 256 rung; one subject a week. I could not open the Dec 23 SPR print (the EIA index page shows no figures; the third-party copy used in INVENTORY-712 was refused), so no persistence forecast of the 255.7 median is made here; INVENTORY-712's rule is the already-registered comparator.

## Kill condition (pre-declared; the idea is rejected, this is the reopen rule)
Reopen only if one of these dated events happens, and judge it by the other file's scorer, not a new rule:
1. **A series not in the matrix lists** (rerun `python3 -I research/notes/storage_316_census.py .` on 2027-01-15 after any new `data/snaps` series appears with `max_vol24` above 500); owner: Head of Research.
2. **15 settled weekly events of KXEIACRUDEW or KXSPRLVL are in the ledger** with at least one frame of 4 or more two-sided rungs inside the last 3 h before each close (earliest about 2027-03-31, per STORAGE-311) - then the shape test in STORAGE-311 and the persistence test in INVENTORY-712 become powered.
3. Engineering records every two-sided rung of release series regardless of vol24 (request already in INVENTORY-705/707/715). Until then the 12-30 SPR event, for example, has rungs 258-265 invisible to `data/snaps`.

## Risks and failure modes
- **Census incompleteness:** the universe is the 427-market frame at 2026-12-24 10:07Z plus `rules.json` (2,666 ids); the recorder drops vol24 = 0 markets (LESSONS), so an illiquid release series (for example KXEIACRUDEXPM, KXPAGAS, KXNDKOIL, KXMARCELLUS in INVENTORY-705/709/710/711) may exist unseen. The matrix lists those by owner, not by frames.
- **Repeating a covered idea (LESSONS: "Print every direct market on the same number beside a derived fair"; "A ladder is one subject"):** the one measurement here is a description of a quoted book, not a model.
- **Not rejected on the merits of the owners' ideas:** I did not re-run their scripts; I only matched series to files by grep and by the titles and statuses read (rejected: STORAGE-308/309/310/311/315, INVENTORY-712; open: 305/306/307/312/313/314, INVENTORY-704..711, 715, 716).
- **Rule-text check on diesel (the one quirk I probed):** KXDIESELD/W/MON rules name no source ("If the Diesel Price on December 28, 2026 is above $5.22", `rules_secondary` empty, `get_market` 10:30Z), while KXDIESELYE and the MIN/MAX series name "AAA". The ledger's three settled KXDIESELD events bracket the value at (5.020, 5.025], (5.015, 5.020] and (5.000, 5.005] on three consecutive days, so the number is daily and cannot be EIA's Monday-only retail price; AAA is inferred by elimination, not read. Expected-expiration fields differ (diesel W/MON 2027-01-04/07 08:30Z, AAA gas W 12-28 15:00Z), which I did not explain. No trade follows from this; it is a settlement-risk note for P4.

## Sources (each opened by the author this session)
- Repo files read in full or in the cited sections: `FUND.md` section 1, `roles/_COMMON.md`, `roles/RESEARCH.md`, `research/IDEA_TEMPLATE.md`, `LESSONS.md`, `research/ideas/STORAGE-305..315` (titles, statuses, section lists; 307, 311, 312, 315 and 313 text), `research/ideas/INVENTORY-704..716` (titles; 712 and 715 text), `research/notes/inventory-weekly-census-2026-12-22.md`, and the titles of the CROSSTENOR, CRACK, OVERREACT, MAKER, PASSTHROUGH, SPREADMR files named in the matrix.
- Ledger: `data/snaps/*/*.json.gz` (209 frames), `data/meta/rules.json`, `data/meta/settled.json`, synced 2026-12-24T10:27:54Z (tick 209).
- [EIA Weekly Petroleum Status Report release schedule](https://www.eia.gov/petroleum/supply/weekly/schedule.php) - the page lists no exception row for December 2026 and one January 2027 row (week ending Jan 15 released Thursday Jan 21, 12:00 p.m., Martin Luther King Jr. Day); standard release is 10:30 a.m. ET Wednesday (WebFetch, stored copy, no retrieval stamp).
- [EIA WPSR index](https://www.eia.gov/petroleum/supply/weekly/) - opened; contains navigation only, no figures (no number is taken from it).
- Kalshi public connector, 2026-12-24: `get_event_odds KXSPRLVL-26DEC30` 10:31:26Z (twelve rungs, quotes above, settlement source EIA WPSR page, rule: Table 1 "Strategic Petroleum Reserve (SPR)" Current Week, released Wednesday morning, close 12-30 15:29Z), `get_market KXDIESELW-26DEC28-T5.22` and `KXDIESELMON-26DEC31-T4.60` 10:30:42Z (rules as quoted). `get_event_odds` for KXSPRLVL-26DEC23 and KXEIACRUDEW-26DEC23 returned HTTP 429 and was not retried.
- Not opened (blocked or refused, not relied on): eia.gov dnav tables (shell proxy 403), fedprimerate.com WPSR table (permission not answered).
- Scripts and outputs: `research/notes/storage_316_census.py` / `.out.txt`, `research/notes/storage_316_spr_dec30.py` / `.out.txt`, `research/notes/storage_316_kxsprlvl_26dec30_event.json`.

## Review (source check, 2026-12-24)
**VERIFIED.** Opened the EIA WPSR release schedule: standard Wednesday 10:30 a.m. ET, no December 2026 exception, one January 2027 exception (week ending 2027-01-15 released Thursday 2027-01-21 at 12:00 p.m. ET for MLK Day), exactly as cited. The census (every release series has an owner idea; no EIA, Baker Hughes, BLS, ERCOT or PortWatch series has a settled rung in `data/meta/settled.json`) matches the author's grep-based mapping and is an honest saturation finding; it did not re-run the other ideas' scripts and may miss vol24=0 series the recorder drops. The diesel rule-text note (KXDIESELD/W/MON name no source; AAA inferred) is a settlement-risk flag for P4, not an edge.
