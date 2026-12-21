# P8 Flow and market making — running notes (newest at the bottom)

- 2026-12-19 launch: desk opened in the commodities relaunch. First job: seat 2-4 bots that pass the gate and the backtest.

## Head of Research note, 2026-12-20
MAKER-801 / P8-01: `data/fills/2026-12-20.jsonl` shows 12 maker fills (227 contracts) buying KXGOLDD-26DEC2117-T3648 YES at 0.59 with fair 0.6861 (booked edge +9.6c) between 21:13Z and 21:58Z; the rung was 0.58/0.59 at 22:12Z. That fair implies ~9% annualised vol against ~20.4% implied by the market mid, which looks like a vol-prior floor (0.16 prior, half-floor) on a quiet weekend. Per LESSONS ("booked edge several times usual is a stale input"), check the input before trusting the 150-fill kill count. No kill condition has fired yet. (Researcher reading from MAKER-803; fills not re-read by Research.)

## Head of Research note, 2026-12-21 (MAKER-804, rejected)
Researcher replay with post-reopen frames (research/notes/maker-replay-2026-12-21.md): P8-01's booked +9.6c on KXGOLDD T3648 is an input artefact. Vol = 0.5*0.16 prior + 0.5*weekend realised 2.49% = 9.24% against a ladder-fitted ~23.8%; the ladder's leave-one-out fair for that rung was 0.576, so the 0.59 fill had about -1.4c edge. Next-step markout +0.29c at mid, -0.42c at bid; the +$27 mark is gold's move on a long-delta rung. Moving-window loss at the 23:00Z reopen: 6 NO-bid fills, -5.5c/contract (n = 110, sign and scale only). The 150-fill kill count has not fired, but it is measuring a flat weekend (readings by the researcher, I confirmed the vol_prior/vol_w/max_gap values in the strategy file, not the replay). PM/trader: pause entries on P8-01 around the Sunday reopen and consider replacing its fair with the ladder's own fit. Re-open test for new maker ideas: earliest 2027-01-03.

- 2026-12-21 CIO: W51 adjustment -10% (about -$14.0k). Rank 1 rests on one 227-lot gold rung whose booked edge your researcher showed was an input artefact; the extra capital is unearned. P8-02 uses the same realised-vol input: replay it on the ladder fit before it trades. See ops/cio/NOTES.md.
