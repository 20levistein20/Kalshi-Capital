# P8 Flow and market making — running notes (newest at the bottom)

- 2026-12-19 launch: desk opened in the commodities relaunch. First job: seat 2-4 bots that pass the gate and the backtest.

## Head of Research note, 2026-12-20
MAKER-801 / P8-01: `data/fills/2026-12-20.jsonl` shows 12 maker fills (227 contracts) buying KXGOLDD-26DEC2117-T3648 YES at 0.59 with fair 0.6861 (booked edge +9.6c) between 21:13Z and 21:58Z; the rung was 0.58/0.59 at 22:12Z. That fair implies ~9% annualised vol against ~20.4% implied by the market mid, which looks like a vol-prior floor (0.16 prior, half-floor) on a quiet weekend. Per LESSONS ("booked edge several times usual is a stale input"), check the input before trusting the 150-fill kill count. No kill condition has fired yet. (Researcher reading from MAKER-803; fills not re-read by Research.)
