# P8 pre-registration: the 12-22 ladder settlements vs "the ladder centre, not the perp ref/cs, is the settlement level" (registered 2026-12-22, research, read-only)

**Registered:** 2026-12-22 (the machine's UTC clock read 04:01Z at the last check; the session header said 2026-12-21, the file name and every rule use 2026-12-22). Every rule, threshold and decision below was fixed in `p8-prereg-settle-2026-12-22.py` **before any 12-22 settlement existed**. State of the repo at registration, printed by the script: `data/meta/settled.json` holds 17 ids, **0** containing `26DEC22` or `12-22`; last snapshot frame 12-22 03:26:14Z; perp tape to 12-22 03:46:15Z. (Frames up to 03:26Z of the 12-22 events are in the repo and will be read at run time; only their *outcomes* do not exist.)
Author: researcher, desk P8 (flow and market making). A measurement protocol, not a trading claim. Nothing in `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/` or `strategies/` was touched; the script reads `data/snaps`, `data/meta/{settled,rules,perp_tape}.json` only, writes nothing outside stdout, uses no network and no Kalshi tool.
Numbers: every number below is printed by the script (`.out.txt` for the dry run, `.notyet.out.txt` for the normal-mode refusal) except those tagged *[read]* (taken from the 12-21 audit notes) or *INFERENCE*.

## 1. Purpose

Every P8 bot (all `strategies/p8_flow` fade and maker files, `S = ref / cs` *[read, basis audit §4a]*) rests on one claim: *the ladder centre, not the perp ref/cs, is the right settlement-level estimate; the perp ref carries a series-specific basis (Brent about -0.6 to -0.7 dollars, natgas about -0.09 to -0.11, others about 0).* The 12-21 audit could test it on four instrument-days only (Brent two-sided; WTI two-sided; gold and copper one-sided; silver and natgas not at all) *[read]*. The 12-22 ladders (Brent, gold, silver, copper, natgas close 22:00Z; WTI 23:30Z) are the first chance to test it again, out of sample, with rules written down first. This file is that protocol and its harness.

## 2. The fixed rules (all in the harness, section 0 of its output)

| Item | Rule (fixed 2026-12-22) |
|---|---|
| Outcome bracket | per event, from `settled.json` ids of the event: "above K" is YES iff settle > K. lo = highest YES strike, hi = lowest NO strike; settle in (lo, hi]. One-sided if only YES or only NO rungs settled. Only rungs next to the settle need to be present. Non-binary payout or a NO below a YES is flagged and the series is not scored. Strike = id suffix, cross-checked against snapshot `strike.floor` and the rules text (a mismatch aborts the run). |
| **P0** | perp `ref/cs` from the last **open** tape row at or before the close (tape has no open flag: open row = spread < 60 bps), at most 15 min before the close. Close = the event `close` field (22:00Z; **WTI 23:30Z**). Not an outcome. |
| **P1** | P0 + median of the last **8** fitted offsets (ladder centre minus ref/cs) of the **same event**, from open-ok perp frames stamped in [20:00Z - 8 h, **20:00Z**) on the event day. Fewer than 8 offsets: P1 unavailable, so no CONFIRMED or REFUTED is possible. |
| **P2** | ladder centre fitted at the last frame stamped <= close - 10 min and no more than 3 h before the close (>= 5 qualifying rungs). Else unavailable (a stale fit up to 8 h is shown as info, never scored). P2 is the market's own price: the benchmark, not a rival. |
| Fit / gates | copied from the basis audit: two-sided `greater` rungs, mid in [0.03, 0.97], spread <= 5c, >= 5 rungs, least squares of mid on Phi((c-K)/w); open-ok perp = `open==1`, spread < 60 bps, abs(mid-ref)/ref < 1%. |
| Score | hit = lo < level <= hi; signed distance = level minus the nearest bracket edge (negative = below); converted to cents of P(YES) at the money as 100 x (Phi(abs(d)/w) - 0.5), w = fitted width of the newest offset fit. |
| Thresholds ("P0 misses by at least", dollars of the underlying) | **Brent 0.30, natgas 0.04, copper 0.003, WTI 0.08, gold 1.2, silver 0.04.** Basis series: about half the audit's measured offset *[read]*. Null series: about the audit's sd of the frame-to-frame offset change (WTI 0.0826, gold 1.2188, silver 0.0417 *[read]*), so a miss inside a series' own offset noise is never read as a basis. |
| **Decision per series** | **CONFIRMED** = P1 hits AND P0 misses by >= threshold. **REFUTED** = P0 hits AND P1 misses by >= threshold. Otherwise **UNDECIDED** (both hit, both miss, a miss under the threshold, P0 or P1 unavailable). *Deviation from the brief's wording, fixed in advance:* REFUTED also needs P1's miss to reach the same threshold, so a sub-threshold miss cannot refute on one day. |
| Reading | Brent, natgas, copper (claim: basis): CONFIRMED is consistent with the claim, REFUTED contradicts it. WTI, gold, silver (claim: about 0): the reading is reversed (REFUTED is consistent with ~0, CONFIRMED would contradict it). |
| Pooled (Brent + natgas + copper, series-days over 12-21 and 12-22) | C confirmed, R refuted, U undecided, X not testable. **SUPPORTED** if C >= 3 and R = 0; **REFUTED** if R >= 2 and R > C; else **MIXED/UNDECIDED**. The 12-21 row comes from the audit *[read]*: Brent CONFIRMED (settle in (88, 89], ref 89.32 outside by 0.32, corrected centre inside), copper UNDECIDED (both inside the one-sided bracket), natgas not testable (no rung settled). The harness also re-scores 12-21 under these exact rules and prints both counts. |
| Brier | forecasts P0, P1, P2 and the ladder mid M for every settled rung with a two-sided quote at 12, 6, 3 and 1 h before close (last frame within 40 min before that time). P1's offsets come from frames before min(frame, 20:00Z). Width w = the fit at the frame (group A: all four forecasts) or the newest earlier fit (group B: P0, P1, M only). WTI frames at or after the assumed 19:30Z print are flagged LEAK-RISK and left out of pooled lines. **No verdict depends on the Brier.** |
| Clusters | one ladder event per series per day. Counts of rungs, series and clusters are printed on every line; no p-value or interval is produced. |
| Determinism | seed 20261222 (synthetic fit check), sorted iteration, no clock read. |

**Two settlement days are still two clusters per series.** Brent will have 2 clusters (12-21, 12-22), copper 2, natgas 1 (12-21 has no settled natgas rung), WTI and gold 2, silver 1. Rungs of one event share one outcome path, and a pooled count over Brent, natgas and copper adds series, not independent days. SUPPORTED means "not contradicted on every day tested", not "proven".

## 3. The command (run once, after 23:40Z on 12-22)

```
cd /home/claude/kalshi-capital && bash scripts/sync_data.sh && python3 -I research/notes/p8-prereg-settle-2026-12-22.py
```
The sync is the shift's normal read of the data branch (never edit `data/`). WTI closes 23:30Z and the engine writes `settled.json` about 2 minutes later (it was 23:36Z for WTI on 12-21 *[read]*), hence 23:40Z. About 10 s, deterministic. Do not edit the `.py` once settlements land: it prints its own sha256, which must equal

`d02cc3f46287f4fa5454fbeaeb0ee3318abcc65245af9c7c1e798f38bde7b380`

A different hash means the file was changed after registration; say so in any note that quotes it. A bug found afterwards goes in a new erratum file, with both outputs kept.

## 4. How to read the verdict

1. **`NOT YET SETTLED` and exit code 2** (what it prints today, `.notyet.out.txt`): no six-series 12-22 ladder id is in `settled.json`. No verdict is printed; it lists the missing ids by event. Non-ladder 12-22 ids do not count: the script printed that `KXAAAGASD-26DEC22` and `KXDIESELD-26DEC22` close 12-22 04:59:00Z and can reach `settled.json` hours before the ladders. Re-sync and re-run.
2. A series prints `NOT YET SETTLED` on its own if only some events landed (e.g. WTI at 23:30Z). The pooled block carries `[INCOMPLETE ... do not quote as the pooled result]` until Brent, natgas and copper each have a bracket, P0 and P1.
3. **`WARNING: the perp tape ends more than 15 min before the close`** or `P0 UNAVAILABLE` / `P1 UNAVAILABLE` means the data were not synced or the ladder had too few fits. The verdict then reads `UNDECIDED (P0 unavailable)`; that is a data fault, not a scientific UNDECIDED. Re-sync; do not quote it.
4. Per series, read in this order: the bracket (lines `bracket [...]`), then the three levels with HIT/MISS and the signed distance, then `VERDICT`. The last block of section 6 repeats one `VERDICT 26DEC22 <series>: ...` line per settled series; section 7 holds the pooled count under both 12-21 rows (audit and re-score).
5. One-sided brackets (gold, copper in 12-21) can only reject a level from below: a HIT there says nothing about a basis above the ref.
6. P2 is usually unavailable inside the last 3 h (the dry run: P2 available for gold only, unavailable for Brent, WTI and copper; the audit already found ladders under 5 rungs in the last two hours for five of six series *[read]*). When it is available it is a benchmark, never a vote.
7. The Brier tables are descriptive (n rungs, series count). P2 and M are in-sample in group A because the fit uses the same quotes.

## 5. What each outcome means for the desk (pre-declared decisions, not measurements)

| Outcome on 12-22 | What P8 may do | What is dropped |
|---|---|---|
| **CONFIRMED** for a basis series (Brent, natgas, copper) | A **basis-corrected fair** (S = ref/cs + trailing median of 8 ladder-fit offsets = the P1 rule; no fair when fewer than 8 offsets) may be built by a quant shift as a *new* variant of the fade and maker families for **that series only**, through the normal gate, backtest and Rookie seating. Evidence level is stated in the note: Brent two clusters, natgas **one**, copper two (at most). No capital argument is made from it. | Nothing yet; the existing `S = ref/cs` bots stay as they are. |
| **REFUTED** for a series | No basis-corrected fair for that series: the "basis-aware fair" next-job item for it is closed. If Brent is REFUTED, the P8-02 audit's reading that Brent entry edges were offset artefacts *[read]* is withdrawn for Brent and must be re-examined. | The claim "ref/cs carries a basis" for that series; any bot or request that assumes it. |
| **UNDECIDED** | Nothing is built or dropped on this claim. The offset stays what the audit called it, a measurement not a proven constant. A later settlement day needs a **new** registration (copy this harness, change the day token and cutoff, keep every rule); this file is not edited. | Nothing. |
| Null series (WTI, gold, silver) CONFIRMED | The "others ~0" part of the claim fails for that series; treat it as a basis series for the next job. | The "~0" assumption for it. |
| **POOLED: SUPPORTED** | The per-series CONFIRMED builds above are all justified; still two clusters at best. | Nothing. |
| **POOLED: REFUTED** | The basis claim is withdrawn desk-wide: no basis-corrected bot; the P8 NOTES line "only a basis-aware fair is worth building, Brent and natgas first" *[read]* is closed. | The claim that justified it; P8 stays with ref/cs and the measured-null maker and fade results *[read]*. |
| **POOLED: MIXED/UNDECIDED** | Per-series rows only; no pooled statement is made. | Nothing. |

## 6. Dry run (`--dry-run`: 12-21 outcomes, NOT the 12-22 test)

`.out.txt` is the stdout of `python3 -I research/notes/p8-prereg-settle-2026-12-22.py --dry-run`; a second run (and a run from `/`) is byte-identical (checked with `cmp`). It uses the 12-21 events with 12-21 frames before 20:00Z. **It will not match the audit's numbers exactly**, because the cutoff is 20:00Z, P0 is the last *open* tape row, P1 needs 8 offsets, and the fit needs 5 rungs (the audit used the last frame with at least 4 rungs and the 22:00:00Z tape row regardless of its spread). All outcomes used were already known on 12-21, so nothing here is evidence for 12-22.

Self-checks printed: synthetic fit recovery 124 fits, 0 failures, max centre error 3.11e-09 of the width; 6 bracket cases, 8 decision-rule cases and the pooled labels pass; 14 settled 12-21 ids checked against snapshot `strike.floor` and rules text, 0 mismatches.

| 12-21 (dry run) | bracket | P0 (hit?, distance) | P1 (hit?, distance) | P2 | verdict |
|---|---|---|---|---|---|
| Brent | (88, 89] | 89.3200 (miss, +0.3200) | 88.7498 (hit) | unavailable (stale fit 88.0800, 3.8 h before close) | **CONFIRMED** (P0 misses by 0.3200 >= 0.3) |
| WTI (close 23:30Z) | (81.49, 81.99] | 81.7500 (hit) | 81.8434 (hit) | unavailable | UNDECIDED (both hit) |
| Gold | > 3618 | 3618.8000 (hit) | 3619.2008 (hit) | 3621.7206 (hit) | UNDECIDED (both hit) |
| Copper | > 5.48 | 5.4986 (hit) | 5.4947 (hit) | unavailable | UNDECIDED (both hit) |
| Silver, natgas | no rung settled | | | | NOT YET SETTLED |

What reproduced and what did not (offsets are the printed medians of the last 8 open-ok offsets before 20:00Z): Brent -0.5702, WTI +0.0934, gold +0.4008, copper -0.0039; the offset-persistence note lists the same four "E1 last-8 median" values *[read]*, so the harness's P1 construction reproduces that note's. Brent's P0 (89.3200) equals the audit's 22:00:00Z ref although the harness takes the 21:58:00Z row (the 22:00:00Z row's book was already 117.0 bps wide). WTI's sensitivity at the assumed 19:30Z print gives P0 81.6800, the audit's 19:28:42Z row *[read]*. Brent's corrected centre is 88.7498 here versus 88.7057 in the persistence note *[read]* (K = 8 and 20:00Z cutoff versus 12 offsets); both are inside (88, 89]. **Did not reproduce / differs:** the audit's P2-like hindsight centres (frames 79-198 min before the source time with 4 rungs *[read]*) are not reproduced because P2 here needs 5 rungs within 3 h; P2 was available for gold only. The dry-run Brier is thin by construction (two to four settled rungs per series) and mixed: pooled group A (14 rungs, 4 series) at 12 h P0 0.1178, P1 0.1386, P2 0.1388, M 0.1434 with P1 better than P0 in 1 of 4 series, at 6 h P0 0.1411, P1 0.1295, P2 0.1129, M 0.1115 with P1 better in 3 of 4. It does not show that P1 is a better probability forecast than P0, and no verdict uses it.

## 7. What this cannot show (limits, fixed now)

- One event per series per day: two clusters at best. Natgas has no 12-21 settlement, so 12-22 is its first.
- A bracket is as wide as the gap between the highest YES and lowest NO settled rung (Brent 12-21: $1.00 *[read]*); it can rule a level out, not pin the basis. One-sided brackets only test from below.
- WTI's settlement source time is not in the repo (the audit assumed 19:30Z *[read]*). The harness scores P0 at the 23:30Z close (the registered rule) and prints the assumed-print level only as a sensitivity; if the true source is 19:30Z, the WTI row tests a different time. INFERENCE, not measurable here.
- The ladder-centre fit is the median of a normal CDF through rung mids, not a settlement forecast; the offset is stamped at the frame while ladder quotes arrive some 85-160 s later *[read]*.
- P1's offsets can be hours old at the close (Brent's newest 12-21 offset was 3.8 h before close in the dry run) because the ladders lose rungs near the close; a drift in the offset (Brent about +0.01 $/h *[read]*) is not corrected.
- Thresholds were set from the 12-21 audit numbers, which were measured on the 12-21 outcomes; they are fixed before 12-22, not independent of 12-21.
- Nothing here is a P&L claim: a CONFIRMED verdict licenses building and testing a bot, not trusting it.

## 8. Files and integrity

- `research/notes/p8-prereg-settle-2026-12-22.py`: the harness, sha256 `d02cc3f46287f4fa5454fbeaeb0ee3318abcc65245af9c7c1e798f38bde7b380`.
- `research/notes/p8-prereg-settle-2026-12-22.out.txt`: dry-run stdout (two runs byte-identical).
- `research/notes/p8-prereg-settle-2026-12-22.notyet.out.txt`: normal-mode stdout today (`NOT YET SETTLED`, exit code 2, 108 missing ids across 6 events; byte-identical on a second run).
- This note.
