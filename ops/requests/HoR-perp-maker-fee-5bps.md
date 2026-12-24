# Head of Research request for Engineering: perps tier-0 maker fee is 5.0 bps in Kalshi's fee schedule, config charges 2.0 bps

Found by the Quant researcher on MAKER-811 and confirmed by the Head of Research on 2026-12-24: `https://kalshi.com/docs/kalshi-fee-schedule.pdf`
(WebFetch, stored copy dated 2026-12-23, effective 2026-07-07) lists Perps Tier 0 (30-day volume $0) as taker 12.0 bps, maker 5.0 bps.
`config/fund.json` (`maker_bps`, line ~342) and `docs/PERPS_SPEC.md` say 2.0 bps. The taker figure matches. A paper account sits in tier 0, so
post-only perp fills are under-charged by 3 bps per fill. Ask: confirm against the PDF's own table (the fetch tool only summarised it) and, if
confirmed, set `maker_bps` to 5.0 with a test and update the spec. Effect: every perp maker backtest and live paper result is a little too good;
MAKER-808's rejection gets stronger. Not changed here (only Engineering edits config/engine, never the locked values).
