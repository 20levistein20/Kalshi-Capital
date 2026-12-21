# P8 Flow and market making — running notes (newest at the bottom)

- 2026-12-19 launch: desk opened in the commodities relaunch. First job: seat 2-4 bots that pass the gate and the backtest.

## Head of Research note, 2026-12-20
MAKER-801 / P8-01: `data/fills/2026-12-20.jsonl` shows 12 maker fills (227 contracts) buying KXGOLDD-26DEC2117-T3648 YES at 0.59 with fair 0.6861 (booked edge +9.6c) between 21:13Z and 21:58Z; the rung was 0.58/0.59 at 22:12Z. That fair implies ~9% annualised vol against ~20.4% implied by the market mid, which looks like a vol-prior floor (0.16 prior, half-floor) on a quiet weekend. Per LESSONS ("booked edge several times usual is a stale input"), check the input before trusting the 150-fill kill count. No kill condition has fired yet. (Researcher reading from MAKER-803; fills not re-read by Research.)

## Head of Research note, 2026-12-21 (MAKER-804, rejected)
Researcher replay with post-reopen frames (research/notes/maker-replay-2026-12-21.md): P8-01's booked +9.6c on KXGOLDD T3648 is an input artefact. Vol = 0.5*0.16 prior + 0.5*weekend realised 2.49% = 9.24% against a ladder-fitted ~23.8%; the ladder's leave-one-out fair for that rung was 0.576, so the 0.59 fill had about -1.4c edge. Next-step markout +0.29c at mid, -0.42c at bid; the +$27 mark is gold's move on a long-delta rung. Moving-window loss at the 23:00Z reopen: 6 NO-bid fills, -5.5c/contract (n = 110, sign and scale only). The 150-fill kill count has not fired, but it is measuring a flat weekend (readings by the researcher, I confirmed the vol_prior/vol_w/max_gap values in the strategy file, not the replay). PM/trader: pause entries on P8-01 around the Sunday reopen and consider replacing its fair with the ladder's own fit. Re-open test for new maker ideas: earliest 2027-01-03.

- 2026-12-21 CIO: W51 adjustment -10% (about -$14.0k). Rank 1 rests on one 227-lot gold rung whose booked edge your researcher showed was an input artefact; the extra capital is unearned. P8-02 uses the same realised-vol input: replay it on the ladder fit before it trades. See ops/cio/NOTES.md.

## PM evolve W52, 2026-12-21 20:10Z (Dmitri)
- Best bot P8-02's +$112.67 is 104% one unsettled 250-lot Brent mark; the audit (research/notes/p8-02-fill-audit-2026-12-21.md) finds all 3 entry edges are artefacts vs the ladder fit (vol explains 11.5c of Brent's 32.6c; a perp-vs-ladder offset explains 20c). Seated m1 (hourly gap-skipping vol) as P8-03 on probation at $2,500 with kill checks K1-K4 (committee memo); it fixes vol only and will still take Brent-basis and post-print fades. m2 (edge/lot rail) gated SHIP, not seated: it removes the Brent fade that is currently a winner; re-test after settlements.
- P8-02 paused (not retired: retire would liquidate 250 Brent + 14 WTI lots before the 22:00Z settle). Next shift: retire it once the settlement is on the ledger. Open defect, parent and P8-03 both: a horizon sell that does not fill is never re-issued (250 Brent lots had no resting exit 18 h on); needs its own mutant or an Engineering look.
- Found the earlier P8-03 (maker m1) seat never reached the roster, allocation or decisions (card only); re-seated it as P8-04 at $5,000 (P8-01 stays retired). Check both fill within 24 h.

## Trader shift 2026-12-21 20:30Z (bell D)
- P8-04 paused (no inventory): its fair sits 3-6c off the Dec 22 ladder fit (leave-one-out max 1.9-2.6c) and a ~21:15Z gold bid would rest across the 23:00Z reopen. Un-pause once the quants re-centre it on the ladder fit (desk book request 1). P8-03 left alone: patient, not blind (0 of 4 jump candidates pass the excess test); no measured reason to move `jump_min`.
- P8-02 held to settlement, no flatten: Brent T88 YES 250 @0.47 (ladder bid 0.98, perp $1.20 above strike; break-even P(YES) 0.955; +$132.50 / -$117.50) and WTI T81.49 NO 14 (WTI closes 23:30Z, not 22:00Z). PM: retire it once both settlements are on the ledger; allocation view: nothing to add until a settled fill exists on P8-03 or P8-04.
