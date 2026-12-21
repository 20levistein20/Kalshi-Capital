# P7 Industrials and fundamentals — running notes (newest at the bottom)

- 2026-12-19 launch: desk opened in the commodities relaunch. First job: seat 2-4 bots that pass the gate and the backtest.

- 2026-12-21 CIO flag (no capital change): P7-01 holds 8 taker YES copper lots on fair that back-solves to vol 0.18 (floor) vs ~0.26 ladder fit; no notes or research yet. Review the vol input before the next fills.
- 2026-12-21 23:30Z quant: measured, nothing built. P7-01's four D21 rungs all settled YES (582 lots): one copper close, n_eff 1, so "real 0.316" is not vol evidence; the 0.18-vs-0.25 level stays open until D22 and the 12-24 weekly (P7-03 runs floor 0.22).
- Mandate fundamentals: SPR draws 3.4 then 4.0 (263.1 on Dec 11); KXSPRLVL last prints (T259 0.99, T260 0.03) vs my 3.7+-0.8 draw (0.67 / 0.21) is a PRE-REGISTERED forecast, not a signal (sd unmeasured). KXEIACRUDEW ladder normal(~422, 3.5) around the last print 422.5: no edge without API/consensus feed. Idea INVENTORY-704, note research/notes/p7-spr-eia-ladders-2026-12-21.md.
- Next: score the 12-23 SPR print; build an SPR persistence bot only after >= 8 weekly draws; P7 has 3 seats (P7-01 paused, P7-02 no fills yet, P7-03 m1).
