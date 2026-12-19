# Scheduled US macro releases on crypto hourly ladders (P3, 2026-12-10 13:55 UTC, PM Ilse Varga)

**Question.** Does Kalshi's BTC/ETH hourly book price the hours that hold a scheduled release (FOMC statement
Wed 12-09 19:00Z; CPI Thu 12-10 13:30Z), and does P3-04 (bracket sibling maker) lose in them?
**Script:** `pods/P3/research/macro_hour_width.py` (PM wrote and ran; `macro_hour_width.out.txt`). Probit fit of
each KXBTCD/KXETHD threshold ladder (two-sided rungs, spread <= 10c, 3-97c) at every snapshot <= 75 min before
close; annualised book vol = sigma / sqrt(tau). Hour keys are ET (26DEC0915 = 15:00 ET = 20:00Z close).

**1. The book prices the events.** Book vol 30-75 min before close, other hours: BTC median 62% (p10 52%, p90
107%, n 28), ETH 54%. CPI close 26DEC1009, 13:16Z snap (14 min before the release): BTC 110% (93rd pct), ETH 97%
(88th); the same clock hour on 12-09 was 88% / 79%, so the release premium over seasonality is ~1.25x. FOMC close
26DEC0915 at 19:27Z (statement out, press conference on): BTC 144%, ETH 122% (96th/100th pct). No sign that the
book forgets the calendar. A "buy event-hour tails" taker has no mispricing to stand on (and its z: +0.69/+0.90).

**2. Realised tails are fat in ordinary hours.** z = (ln S - ln m)/sigma at the last fit 30-75 min out, 26
settled closes: sd 1.29, |z| > 2 in 15.4% (Gaussian 4.6%). BTC and ETH share hours, so ~13 independent draws.
The book's CORE width under-covers moves; its tail mids may not (Brier still favours the book: dvol-width.md).

**3. P3-04's loss sits in the FOMC afternoon.** P3-04 buys held to settlement (locks included), by close:
closes 26DEC0913-0915 (18-20Z, the hour before, at and after the statement) **-$144.79**; the other 28 settled
closes **+$125.13** (mean +$4.47, sd $16.75). 0915 alone -$38.83: 40 NO at 0.93 on B49950 settled YES (S in
[49900, 50000]). **Selected after looking (n = 1 event), so this is a hypothesis, not a finding.** 0913 was the
12-09 rally hour, one hour BEFORE the statement; calling it "FOMC" is generous.

**Pre-registered (decisions.jsonl, before the CPI closes settled).** Macro closes = for each scheduled US 08:30 ET
release (CPI, PPI, Employment, PCE, retail sales, GDP) and FOMC statement 14:00 ET, the close containing the release
and the next one. The 12-09 FOMC block is excluded (it generated the hypothesis). Test after >= 4 releases with P3-04
fills: P3-04 settle P&L per macro close vs per other close (Welch, closes as the unit). If the macro mean is below the
other mean by > 2 SE, a one-change mutant (no new quotes from 30 min before to 60 min after a release, calendar from
the public BLS/Fed schedules, never from outcomes) goes to the next evolution gate. Otherwise drop it. First
out-of-sample data: CPI closes 26DEC1009 (P3-04: 6 quote buys / 129 lots and 3 exits from 13:14 to 13:39Z, 5 of the 9 fills inside 13:29-13:39Z; held into settlement NO B48550 40, NO B48450 7, NO B48150 41, ETH NO B1467 1) and 26DEC1010. Moot if P3-04 is retired by its 400-quote-fill test.

## Addendum 2026-12-10 16:15Z (PM P3) — scoring corrected; first OOS release (CPI)
- The test is now scored on P3-04's **realised ledger cash flows per close** (`pods/P3/research/macro_release_score.py`):
  buys, offer sells and settlement rows net of fees, only for closes whose contracts are all closed. The earlier
  "buys held to settlement × settled.json" view mis-scored round trips and dropped markets absent from settled.json.
- Corrected baseline: FOMC block 26DEC0913–0915 **−$64.53** (not −$144.79); 28 other final closes +$87.54 (mean +3.13, sd 15.57).
- CPI 12-10 (first out-of-sample release): 26DEC1009 −$31.19, 26DEC1010 +$26.61 → window −$4.58. One release of the
  four the test needs. Nothing to act on.
