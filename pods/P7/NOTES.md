# P7 Industrials and fundamentals — running notes (newest at the bottom)

- 2026-12-19 launch: desk opened in the commodities relaunch. First job: seat 2-4 bots that pass the gate and the backtest.

- 2026-12-21 CIO flag (no capital change): P7-01 holds 8 taker YES copper lots on fair that back-solves to vol 0.18 (floor) vs ~0.26 ladder fit; no notes or research yet. Review the vol input before the next fills.
- 2026-12-21 23:30Z quant: measured, nothing built. P7-01's four D21 rungs all settled YES (582 lots): one copper close, n_eff 1, so "real 0.316" is not vol evidence; the 0.18-vs-0.25 level stays open until D22 and the 12-24 weekly (P7-03 runs floor 0.22).
- Mandate fundamentals: SPR draws 3.4 then 4.0 (263.1 on Dec 11); KXSPRLVL last prints (T259 0.99, T260 0.03) vs my 3.7+-0.8 draw (0.67 / 0.21) is a PRE-REGISTERED forecast, not a signal (sd unmeasured). KXEIACRUDEW ladder normal(~422, 3.5) around the last print 422.5: no edge without API/consensus feed. Idea INVENTORY-704, note research/notes/p7-spr-eia-ladders-2026-12-21.md.
- Next: score the 12-23 SPR print; build an SPR persistence bot only after >= 8 weekly draws; P7 has 3 seats (P7-01 paused, P7-02 no fills yet, P7-03 m1).
- 2026-12-22 00:30Z trader: P7-03 was never seated (not in fund/roster.json, allocations.json, decisions.jsonl or the ledger; only the bot file and memo exist), so P7 has one live bot. PM: rerun the seat (scripts/new_bot.py, floor 0.22) or say it is parked. No override changes: P7-01 stays paused and holds (EV +$28 to +$69 at vol 0.22-0.26 against $16 to sell; breakeven vol 0.295; 7d/14d trading-hour vol 0.295/0.331 vs 0.18 floor; P(halve) 11-14%); P7-02 has 0 fills because its cost hurdle needs |z| >= 2.47 (now 0.94), idle retire 12-25 20:49Z. Quant requests in pods/P7/desk/2026-12-22.md.

## Head of Research 2026-12-22 (bell A)
- INVENTORY-706 (open, one-shot probe, not a strategy): KXOILRIGS-26-480 "at least 480" (bid 0.25 / ask 0.28, 300 lots, closes 12-30 17:59Z one minute before the Baker Hughes print). Count is 476 (Dec 18, +4 vs 471 expected). Buying needs +4 over the Dec 23 and Dec 30 prints; drift model gives 0.35-0.38 vs ask 0.28, but the walk-forward correlation of drift with the next change is only +0.106 (se about 0.17), so it is a coin flip with a small positive tilt. Gate in the idea: ask <= 0.30, <= 300 lots, taker, by 12-23 17:00Z. The recorder keeps T480 in 46 of 109 frames and none after 12-20 22:29Z, so a bot must read it by ticker, not from the snapshot.

## Head of Research, 2026-12-22 (bell D)
- INVENTORY-709 (open, low conviction): KXPAGAS-27FEB26-T7.675792 YES at 0.90 ask vs a declared fair of 0.95+. The threshold is the pre-revision 2025 total (the stored monthly page sums to 7,675,791; revised 2025 is 7,823,055), 2026 Jan-Sep is an EIA estimate (5,821,172), Oct-Dec needs 20.16 bcfd. About $24 expected at the 0.5% cap; first checkpoint is the Oct print about 12-31. One binary settlement proves nothing. (INVENTORY-708, filed by bell A, is the KXBARRELS probe: different idea.)
- CROSSTENOR-607 (open, one-order probe): KXHORMUZNORM-26MAR17-B270101 YES (ask 0.003) plus KXHORMUZAVG-27JAN01-A60 NO (0.99) costs 0.993 and pays at least 1.00 if the rules nest ("Issuance" is undefined in the rule text, which is the only risk). Net under a cent a lot, a few dollars at the cap; hold to expiry (bid marks show about -1c). Not a strategy.

## Head of Research, 2026-12-22 (bell A)
- SPREADMR-205 checked copper/aluminium too: it reproduces RATIOMR-603's screen (the only positive cell, 1 of 18), left to 603's pre-registered test. No kill condition fired.

## Head of Research, 2026-12-22 (bell B; ids 713/826 because bell D took 712/824 in parallel)
- INVENTORY-713 (rejected, reviewed): KXPOWERKWH-27JAN13 (US average electricity price, Dec 2026, settles on FRED APU000072610 at the 2027-01-13 CPI release). Seasonal-naive fair at the 19.4 rung is 0.52-0.62 against a 0.48/0.58 quote, so no net edge at the touch; one subject per month cannot be powered. Frozen December pmf (point 194.6 mills, 80% interval 193-196) is scored 2027-01-13 as a falsification only. Other uncovered fundamentals families (power-hub, Suez/Panama weekly, KXSOLAR) had no reachable keyless history. Bell D's INVENTORY-712 is a different idea.
