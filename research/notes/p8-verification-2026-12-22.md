# P8 verification of three 12-22 notes (lead-lag, reopen gap, pre-registered settlement harness) — 2026-12-22

Verifier: Sonnet research session, desk P8. Findings only: no note, script or `.out.txt` was edited, nothing under `data/ engine/ fund/ config/ scripts/ tests/` was touched, no Kalshi tool was called, no commit. Every number below was printed by a script I ran; scratch outputs are in `/tmp/p8verify/` (not committed).

## Verdict table

| # | Note | Verdict | Headline numbers: mine vs the note's |
|---|---|---|---|
| 1 | `p8-leadlag-2026-12-22` | **REPRODUCED** (all headline and table numbers, once the ledger is cut back to the 96 frames the note used). §6 tape numbers: **PARTLY** (the tape has since rolled) | R3 slope +0.984 / +0.972, R² 0.858 / 0.859 (live / clean): same. R1 +0.115 (SE 0.094, R² 0.0125, n=213) / +0.113 (0.108, 0.0114, n=192): same. h=1 follow trades net -3.82c (n=31) / -4.10c (n=30): same. h=2 +2.55c (n=24) / +3.45c (n=23): same. "NOT ESTABLISHED" is supported; one sentence over-reads (below). |
| 2 | `p8-reopen-gap-2026-12-22` | **REPRODUCED** (numbers). **PARTLY** on wording: "2.3c per resting rung" is the FLAG energy/copper/natgas figure, not gold/silver; "perp trades all weekend" is false for silver | M1 FLAG -3.54c (1/5/0), M2 FLAG -11.07c (0/6/0), n=6 clusters / 37 rungs: same. Gold 11 of 12 asks lifted (6.18c), silver 9 of 9 (14.11c): same. 2.31c per resting rung: same number, but it is the 6 FLAG clusters; gold is -5.67c and silver -14.11c per resting rung. |
| 3 | `p8-prereg-settle-2026-12-22` | **INTACT; no look-ahead or hard-coded 12-22 outcome found.** (a) hash MATCHES, (b) refusal CONFIRMED, (d) dry run REPRODUCED. Four design gaps, none an integrity breach (3c) | sha256 `d02cc3f46287f4fa5454fbeaeb0ee3318abcc65245af9c7c1e798f38bde7b380` = the md's (d02cc3f4…b7de7b380). Normal run: `NOT YET SETTLED`, exit code 2. Dry run: Brent CONFIRMED; WTI, gold, copper UNDECIDED; silver, natgas NOT YET SETTLED: same as the note. |

Nothing alarming for the pre-registration's integrity. What to know (3c): the hash check is self-reported, the brackets depend on which rungs bots held, and Brent's 12-21 CONFIRMED rests on an unsettled interior rung.

## 0. A caveat for all three: the ledger has moved

`data/` was synced after the notes were written. It now holds **105 frames to 12-22 04:57Z** (the notes used 96 frames to 00:21Z for note 1 and 102 frames to 03:26Z for notes 2 and 3), and the perp tape is a rolling 24 h window that now starts **12-21 05:08Z** (note 1's tape began 12-21 00:46Z). I ran each script on the current ledger and, where the numbers moved, on a scratch copy cut back to the note's last frame (copies of the `data/snaps` files stamped at or before the cut, plus a cut copy of `perp_tape.json`, under `/tmp/p8verify/ll` and `/tmp/p8verify/ro`; the script copy resolves its root to that directory; `data/` itself was never modified). The scripts are deterministic (note 1 run twice: byte-identical).

## 1. `p8-leadlag-2026-12-22` — REPRODUCED

Commands:
```
cd /home/claude/kalshi-capital
python3 -I research/notes/p8-leadlag-2026-12-22.py > /tmp/p8verify/leadlag.out.txt         # current ledger, 105 frames, 17 s, rc 0, deterministic
# scratch root /tmp/p8verify/ll: script copy + data/snaps cut at 12-22 00:30Z (96 frames) + tape cut at 00:45Z
cd /tmp/p8verify/ll && python3 -I research/notes/p8-leadlag-2026-12-22.py > /tmp/p8verify/leadlag_trunc.out.txt    # rc 0
```
There is no committed `.out.txt` for this note, so I compared the note's numbers to the printed output one by one.

**On the 96-frame window every number I checked matches the note:** 96 frames, 12-19 23:36Z to 12-22 00:21Z, per day 1/47/47/1, one spacing above 35 min (46.6); fits gold 91, WTI 38, Brent 39, silver 85, natgas 49, copper 40, 0 rejected, median rms 1.68/1.36/1.39/1.38/0.96/1.34c; R3 +0.976 (0.050, R² 0.847, n=322) BASE, +0.984 (0.054, 0.858, 230) LIVE, +0.972 (0.057, 0.859, 204) CLEAN; R1 +0.122 (0.092, 304) / +0.115 (0.094, 213) / +0.113 (0.108, 192); R2 +0.642 / +0.577 / +0.595; distributed lag b1 +0.058 / +0.057 / +0.050, b2 -0.020 / -0.018 / -0.016; shift-test p 0.395 (live), 0.300 (clean); sign agreement 37/75 = 49.3%, 21/38 = 55.3% (naive p 0.627), 20/37 = 54.1% (p 0.743); trades h=1 BASE 57 at -3.81c, LIVE 31 at -3.82c [4h-block -5.89, -2.37], CLEAN 30 at -4.10c [-6.93, -2.37]; h=2 BASE 47 at +1.64c, LIVE 24 at +2.55c [event -2.34, +7.57], CLEAN 23 at +3.45c [event -1.38, +8.38]; without the +37.80c trade +0.85 / +1.01 / +1.89c; cost 5.30c (spread 1.87 + fees 3.43), break-even catch-up 0.45 / 0.47, gamma 3.6 / 3.3 SE below it, 4.7 / 5.1 full days to confirm gamma, 1,375 / 1,310 trades for a +1c h=2 effect, 90% gamma interval [-0.068, +0.297] / [-0.116, +0.343].

**Not reproducible exactly: §6, the tape profile.** The 24 h tape has rolled, so the first 4.4 h of the note's tape (12-21 00:46Z to 05:08Z) is gone. On the tape that remains (12-21 05:08Z to 12-22 00:44Z; 162 live / 150 clean pairs instead of 204 / 192) I get ladder-interval perp return +0.932 (SE 0.074) live, 30-minutes-before coefficient **+0.092 (SE 0.035)** live and +0.085 (0.036) clean, six windows +0.73 +0.88 +1.13 +0.10 +0.13 -0.04. The note says +0.962 (0.052), **+0.073 (0.041)**, +0.77 +0.92 +1.11 +0.11 +0.08 -0.03. Same shape, different digits; the note's 1.8 SE for the 30-minute coefficient is **2.6 SE** on the data that can still be re-run. Tape-row match check on the cut data: 228 of 228 (note: 276 of 276 on its longer tape).

**What the ledger says now (new frames, not in the note).** On the current 105 frames (10 more frames on 12-22) the same script gives R1 live **-0.014** (SE 0.134, n=266), distributed-lag b1 +0.023, sign agreement 29/60 = 48.3%, h=1 net **-5.69c (n=43)**, h=2 net **-1.02c (n=34)**; the 12-22 trades alone are n=12 at -10.53c (h=1) and n=10 at -9.57c (h=2). The one item the note flagged for re-measurement (h=2 +2.55c / +3.45c) is negative out of sample. This supports the conclusion; it also shows the committed numbers are a snapshot of a moving ledger.

**Audit of the logic.**
- No look-ahead in the signal path: the 1-sd threshold uses earlier pairs only (`thr()` takes `j < i`, at least 12 pairs); the rung and entry ask are frame t; exits are later frames. The `full` threshold and the tape retiming are labelled diagnostics.
- Sample selection uses the future: a LIVE/CLEAN trade is kept only if frames t-1..t+h are all venue-live and outside the ±90 min zones, and the zones come from flag flips found anywhere in the sample. The exchange calendar is knowable in advance, so this is defensible, but it is selection on the exit frame. It cannot create a loss; it could flatter h=2.
- No survivorship: "rung absent at exit" dropped 0 trades and one-sided exit books are 0; a missing exit bid is marked at 0.00 (conservative).
- The fee is unrounded 0.07 p(1-p); cent-rounded single-lot fees are higher, so the h=1 losses are if anything understated (the note says this).
- Inference is thin and the note says so: G = 1 UTC day on CLEAN, 4 to 7 four-hour blocks. A t(G-1) reading of the distance to break-even (0.45) is wider than the normal-SE "3.3 to 3.6 SE" but still excludes it (3.56 SE on 6 df; 3.3 SE on 4 df).

**Sentences the data do not fully support.**
1. §0 / §6 "a short lag of a few minutes, not 30" and "about 23% of the last ten minutes' move is not yet in the quotes": the profile 0.77 / 0.92 / 1.11 is not a clean lag (the oldest third exceeds 1), it depends on the +48 s ladder-fetch offset carried from an earlier note, and the 30-minute-before coefficient is 2.6 SE on the re-runnable tape. Suggestive only; "not measured" is accurate.
2. §0 "a lag of that size cannot pay for the round trip" is right for h=1 (net -3.8 to -4.1c; -5.7c with the 12-22 frames) but is a calculation (gamma x move - cost), not a measurement at the scale a maker acts on.
3. "All six series are positive" in R1 is six estimates sharing two drivers (WTI/Brent, gold/silver) on one day; the note says this, but it should not be read as six confirmations.
4. h=2 "+2.55c / +3.45c net" needs the note's own caveats every time (one day, one +37.80c trade, WTI carries the sign); with the 12-22 frames the h=2 trades are -9.57c.

**What I would change.** (i) Freeze the run: add a frame-cutoff constant (12-22 00:21Z) or commit the output; the script silently gives different numbers as the ledger grows (R1 live +0.115 → -0.014). (ii) Commit `p8-leadlag-2026-12-22.out.txt` (the other two notes have one). (iii) Save the tape rows §6 used, since the tape rolls. (iv) Reword the "few minutes" sentence. (v) Print t(G-1) intervals beside the normal-SE ones.

## 2. `p8-reopen-gap-2026-12-22` — REPRODUCED (numbers); three wording problems

Commands:
```
cd /home/claude/kalshi-capital
python3 -I research/notes/p8-reopen-gap-2026-12-22.py > /tmp/p8verify/reopen_cur.out.txt     # 22 s, rc 0
diff research/notes/p8-reopen-gap-2026-12-22.out.txt /tmp/p8verify/reopen_cur.out.txt        # 28 diff lines, all header counts
# scratch root /tmp/p8verify/ro: script copy + snaps cut at 12-22 03:30Z (102 frames) + tape cut at 03:46Z
cd /tmp/p8verify/ro && python3 -I research/notes/p8-reopen-gap-2026-12-22.py > /tmp/p8verify/reopen_trunc.out.txt
diff research/notes/p8-reopen-gap-2026-12-22.out.txt /tmp/p8verify/reopen_trunc.out.txt      # 2 changed lines
```
On the current ledger the only differing lines are the header counts ("frames 102" → 105, tape range) and the per-perp "frames with open=0: n of 102" lines; **every table, every M0 to M3 cell and every section 4 count is identical**. On the 102-frame cut the only differences are the `repo root` line and the tape row range (705 rows from 05:08Z instead of 747 from 03:47Z; the 12-21 daily-break tape check sits inside both). The note's md5 52042e53… is the md5 of the committed `.out.txt` (I get that md5 for it); byte-identical output holds only on the ledger as it was.

Numbers I checked against the note's verdict paragraph: |G|/w 0.18, 0.07, 0.13, 0.53, 0.00, 0.04; z_cal rms 0.18 (FLAG), 0.65 (CAL), 0.46 (all), |z| < 1 in 10 of 11, max 1.09; P1 FLAG at F1 M1 -3.51 rung / **-3.54 cluster** [1/5/0], M2 -10.31 / **-11.07** [0/6/0]; ALL M1 -3.60 [3/8], M2 -8.12 [2/9]; at Fe FLAG M1 -1.32 [2/4/0], ALL -2.39 [4/7]; oracle O2 FLAG at Fe +3.53 [4/2], at F1 -0.98 [3/3]; maker FLAG 10 bids + 12 asks of 37, 3.89c per crossed quote, max 9.50c, **2.31c per resting rung**; STRICT 2 bids + 6 asks at 4.31c; gold 11 of 12 asks lifted at 6.18c, silver 9 of 9 at 14.11c; daily breaks 0.07c (Brent) and 0.08c (WTI). All match.

My own arithmetic on the note's printed 3c cluster table (python3 -I): FLAG M1 cluster mean -3.54 (sd 3.17, n=6, t = -2.73); M2 -11.07 (sd 10.89, t = -2.49); **M2 without the copper cluster (-32.48c) is -6.79c**; M1 weekend clusters -3.50 vs daily -3.62; M2 weekend -14.44 vs daily -4.33. Descriptive only: n=6 is 2 dates and 4 series.

**Findings.**
1. **The "-11c at bid" is mostly the width of the first post-reopen book, not a loss a taker would book.** The note says so in §3 (20 of 37 FLAG rungs wider than 5c at F1; copper spread 54.4c) but the headline sentence leads with it. At Fe, where books are 1.0 to 1.7c, FLAG M2 is -1.97c and M1 -1.32c. Likewise "-3.5c at mid" is about the entry cost: the note's own anatomy has 2.56c to cross (half spread plus fee) against M0 gross -0.60c. The finding is that P1 carries no direction information (M0 about zero), not that it "lost 3.5c".
2. **"About 2.3c per resting rung" is not a gold/silver number.** It is the mean over the 37 FLAG rungs (Brent, WTI, copper, natgas, weekend plus two daily breaks). Per resting rung gold is -5.67c, silver -14.11c, CAL pooled -5.44c. The note's sentence sits next to "gold 11 of 12 at 6.18c, silver 9 of 9 at 14.11c", and the pairing is easy to get wrong (the task brief did).
3. **"22 of 37 FLAG rungs had a mid beyond our quote at F1" is an upper bound.** With 13c to 54c wide books at F1 the mid jumps when one side is missing. The STRICT count (whole new book crossed) is 8 of 37 for FLAG. For gold and silver the STRICT count is 10 of 12 and 9 of 9, so the gold/silver conclusion is robust and the energy/copper/natgas one is not.
4. **Silver is not a "perp trades all weekend" case.** The silver perp `open` flag is 1 in every frame, but its ref is **4.2895 in all of frames 0 to 45 (12-19 23:36Z to 12-20 22:29Z)** and first moves at frame 46 (4.2942, 22:59:37Z), which is the note's L frame. Gold's ref ticks all weekend (31 distinct values in frames 0 to 45). The reopen note's §4 "gold and silver, where the perp trades all weekend, the ladder tracks it" and its CAL silver row therefore describe a frozen ref, and L for silver is already a post-move frame. The lead-lag note found this (its surprise 3); the reopen note does not cite it. The desk advice "do not rest quotes across the Sunday 23:00Z reopen" survives (silver picked off 9 of 9, STRICT too), but silver is a stale-ref case, and its -17.38c P1 cluster (the biggest CAL drag) uses a frozen ref in c_L - ref_L.
5. **The clusters are not independent.** 4 weekend FLAG clusters come from one reopen and 2 daily clusters from one date; "n = 6" is about 2 dates. The note says so and makes no significance claim; keep it that way (t = -2.7 on 6 correlated clusters is not evidence).
6. The ladder fetch lag (85 to 160 s after the stamp) is carried "[read]" from an earlier note and not re-verified; for CAL rows stamped 22:59:37Z that puts the ladder read after 23:00Z. The note handles it with one inspection of gold's centre.
7. Rule T1 (the pre-declared rule) is not implemented, as the note says. Not checked.

**What I would change.** Lead the verdict with the Fe numbers (FLAG M1 -1.32c, M2 -1.97c) and the STRICT counts; give 2.31c as the FLAG figure with gold -5.67c / silver -14.11c beside it; say silver's ref is frozen over the weekend; qualify the md5 / byte-identical claim as true on the 102-frame ledger; add a frame cutoff so the script is frozen.

## 3. `p8-prereg-settle-2026-12-22` — pre-registration INTACT

### (a) Hash — MATCH
```
sha256sum research/notes/p8-prereg-settle-2026-12-22.py
d02cc3f46287f4fa5454fbeaeb0ee3318abcc65245af9c7c1e798f38bde7b380
```
The md records `d02cc3f46287f4fa5454fbeaeb0ee3318abcc65245af9c7c1e798f38bde7b380` (beginning d02cc3f4, ending b7de7b380): **identical, character for character.** Also: the blob in commit `446e612` (2026-12-21 23:08:41 -0500 = 12-22 04:08Z, the only commit touching the `.py` or `.md`) and the blob on `origin/main` both hash to the same value; `git status` shows the file unmodified; the same commit's md holds the same hash. The harness's printed hash on my runs is the same.

### (b) Refusal before settlement — CONFIRMED
```
python3 -I research/notes/p8-prereg-settle-2026-12-22.py > /tmp/p8verify/prereg_normal.out.txt     # exit code 2
diff research/notes/p8-prereg-settle-2026-12-22.notyet.out.txt /tmp/p8verify/prereg_normal.out.txt
```
The output ends `NOT YET SETTLED: no ladder id of the day 26DEC22 is in data/meta/settled.json. No verdict is printed.`, exit code 2, with no P0, P1, P2, bracket or verdict line. `data/meta/settled.json` holds 17 ids, **0 containing 26DEC22 or 12-22** (read directly). The diff against the committed `.notyet.out.txt` is limited to ledger growth: file count 102 → 105, last frame 03:26Z → 04:57Z, tape end 03:46Z → 05:07Z, gold and natgas listed rungs (22 → 24, 16 → 17) and the missing-id list (108 → 111). The refusal text, rules block and self-check block are identical. The machine clock read 12-22 05:14Z when I ran it, so no 12-22 ladder can have settled (they close 22:00Z, WTI 23:30Z). Non-ladder 12-22 ids (`KXAAAGASD`, `KXDIESELD`, close 04:59Z) cannot trip the gate: the id regex accepts only the six ladder series.

### (c) Look-ahead, hard-coding, post-hoc alterability — none found; four gaps
I read all 858 lines.
- **No clock read, no network, no writes** (grep for `time.time`, `datetime.now`, `subprocess`, `requests`, `urllib`, `socket`, `.write(`: none; the only `open(` calls read the snapshots, three meta files and the script itself). Randomness is seeded and used only for the synthetic fit check. No imports from `engine/ strategies/ fund/`.
- **No hard-coded 12-22 outcome.** Outcomes come only from `settled.json` via `settled_by_event()`. The one hard-coded block is `AUDIT_1221` (Brent CONFIRMED, copper UNDECIDED, natgas None): 12-21 verdicts copied from the audit and used only in the "TWO-DAY COUNT using the audit row"; the script also re-scores 12-21 itself.
- **Inputs are time-guarded by hard assertions**: P0's tape row `<= close` and at most 15 min stale; every P1 offset stamped `< 20:00Z` and within 8 h before it; P2's frame `<= close - 10 min`; the Brier P1 uses `min(frame, cutoff)`. Reading 12-22 frames and tape rows between 20:00Z and the close for P0 and P2 is intended (pre-close, not outcomes). The context-only `p0_win` print reads tape rows to close+5 min; it is not scored.
- **Rules and thresholds are constants** (`MISS_MIN`, `K_OFFSETS`, `CUTOFF_UTC`, `POOL_*`); the only CLI flag is `--dry-run`; `decide()` and `pooled_label()` are asserted on 8 + 5 synthetic cases at every run. Nothing an operator can pass changes a rule.

Gaps (design, not breaches):
1. **The hash check is self-reported.** The script prints the sha256 of its own bytes; an edited script prints its new hash, and the md holding the "correct" hash is in the same repo and could be edited in the same commit. The real anchor is the git commit (`446e612`, on `origin/main`). The runner should compare with `git show 446e612:research/notes/p8-prereg-settle-2026-12-22.py | sha256sum` and require a clean `git status`, not rely on the printed line.
2. **Brackets are endogenous to what the bots held.** `settled.json` is built from the engine's `snap["resolved"]`, and the fetch covers only markets a bot holds, rests an order on or watches (`engine/runner.py` lines 207 to 227 and 536). On 12-21 it holds 4 Brent rungs (of 18 listed), 4 copper rungs (all YES), 2 gold rungs (both YES), 4 WTI rungs, and none for silver or natgas. Bracket width, one-sidedness and testability therefore depend on bot positions, which for P8 are priced off the same `ref/cs` the test judges. Expect many UNDECIDED on 12-22 for structural reasons; UNDECIDED is not evidence about the basis.
3. **`interior_unsettled` is printed but not enforced.** The dry-run Brent bracket is (88, 89] with `listed rungs strictly inside not in settled.json: [88.5]`; P1 88.7498 is a hit only if 88.5 resolved YES (if it resolved NO, P1 misses too and the verdict is UNDECIDED "both miss"). Market evidence only, not an outcome: the last frame before the 12-21 close (21:47Z) quotes T88.50 YES at 0.98/0.99, so YES is very likely and Brent CONFIRMED probably stands. It is still a CONFIRMED resting on an unsettled rung. A rule that blocks CONFIRMED/REFUTED when an interior listed rung is unsettled would be safer.
4. **Thresholds were set from 12-21 outcomes** (the md says so in §7), and `settled.json` lands up to 10 min late for some series (12-21: Brent 22:01:59Z, gold 22:11:59Z, WTI 23:36:00Z). The 23:40Z run time suits WTI, but a partial run is possible; the script labels the pooled block INCOMPLETE then.

The decision logic cannot be changed by 12-22 data except by editing the file, which the git hash would reveal.

### (d) Dry run — REPRODUCED
```
python3 -I research/notes/p8-prereg-settle-2026-12-22.py --dry-run > /tmp/p8verify/prereg_dry.out.txt    # rc 0
diff research/notes/p8-prereg-settle-2026-12-22.out.txt /tmp/p8verify/prereg_dry.out.txt
```
Only two header lines differ (file/frame counts 102 → 105; last snapshot and tape end). Verdicts: **Brent CONFIRMED** (bracket (88, 89], P0 89.3200 misses by 0.3200 ≥ 0.30, P1 88.7498 hits), **WTI UNDECIDED** (both hit; bracket (81.49, 81.99], P0 81.75, P1 81.8434), **gold UNDECIDED** (both hit; settle > 3618; P0 3618.80, P1 3619.2008), **copper UNDECIDED** (both hit; settle > 5.48; P0 5.4986, P1 5.4947); silver and natgas NOT YET SETTLED (no settled rung). This matches the note's "Brent CONFIRMED, WTI/gold/copper UNDECIDED". Self-checks (fit recovery 124 fits, 0 failures; 6 bracket and 8 decision cases) pass.

**What I would change for the next registration (not this one: do not edit this file).** Check the hash against the git blob and a recorded commit sha; downgrade CONFIRMED/REFUTED when `interior_unsettled` is non-empty; drop the hard-coded `AUDIT_1221` in favour of the re-score; say in the md that brackets depend on bot holdings and most series are likely UNDECIDED.

## 4. What to fix, by priority
1. Note 3: have the runner verify against commit `446e612` and `git status`, not the printed hash; add the unsettled-interior-rung rule to the next registration.
2. Note 2: rewrite the headline around Fe and STRICT; separate the 2.31c (FLAG) from gold/silver; correct the silver "perp trades all weekend" claim.
3. Note 1: freeze or commit the output; reword the "few minutes" lag sentence; keep the h=2 flag and add that the 12-22 frames now read -9.57c.
