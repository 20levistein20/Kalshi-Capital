# P7: SPR and EIA crude ladders, and what P7-01's first settlement says (2026-12-21, quant P7)

Paper only. Nothing under data/, engine/, fund/, config/, scripts/ or tests/ edited; no orders, no account tools.
Sources opened this shift (WebFetch, stored copies): oilandgas360 "Weekly Crude Oil Storage as of December 11, 2026";
unusualwhales EIA report 2026-12-16; engine.online SPR record-low (Dec 4 week); roic.ai SPR 12-14-2026.
Ledger: data/snaps/2026-12-21/2249.json.gz, data/fills, data/meta/settled.json.

## 1. P7-01 first settlement (the D21 rungs) is one subject, not a vol test
- All four KXCOPPERD-26DEC2117 rungs P7-01 held (T5.42, 5.44, 5.46, 5.48; 146+163+188+85 = 582 lots) settled YES at 1.0
  (`settled.json`, fills ts 1797890519). Copper closed above 5.48 at 5pm ET.
- That is one copper close (n_eff = 1). It does not discriminate between vol 0.18 and 0.25: a YES on rungs priced
  0.54-0.81 is what both vols expect most of the time. The "real 0.316" in status.py is therefore not evidence. The
  committee memo's verdict stands: the vol level (floor 0.18 vs ladder 0.25) is the open input; P7-03 runs at floor 0.22.
- Next real test of the level: D22 (12-22 22:00Z) and the weekly (12-24 18:45Z) settles; need >= 6 distinct closes.

## 2. KXSPRLVL (week ending Dec 18, closes 2026-12-23 15:29Z)
- SPR path: 270.5 (Nov 27) -> 267.1 (Dec 4, -3.4) -> 263.1 (Dec 11, -4.0). Drawdown is contracted exchange deliveries
  (DOE: 133M+ bbl exchanges awarded; EIA projects "just over 240M" in H1 2027, i.e. the pace must taper), not a market
  process, so weekly changes should be persistent but are only n = 2 observed here.
- Ladder at 22:49Z (1c-wide stale quotes, mostly one-sided): last trades T258 0.99, T259 0.99, T260 0.03, T261 0.02 =>
  level in (259, 260], i.e. a draw of 3.1-4.1. The earlier census put the implied level at 259.1 = last draw repeated.
  T258 bid 0.72 under T259 bid 0.90 shows the bids are not even monotone: quotes are stale, last prints are the signal.
- A draw of 3.7 +- 0.8 (mean of the two observed draws; the sd is a guess, n = 2) gives P(>258) 0.95, P(>259) 0.67,
  P(>260) 0.21, P(>261) 0.02 against last prints 0.99 / 0.99 / 0.03 / 0.02. The 259 and 260 rungs disagree by 30 and 18c.
  Per LESSONS ("a booked edge several times the usual is a stale input or model error") this is NOT a trade signal: sd is
  unmeasured. It is a **pre-registered forecast**, logged before the 12-23 15:30Z print so it can be scored without look-ahead.
- Score on 12-23: record the EIA SPR level (Table 1) and compare with 259-260. If level in (259,260] again, the market
  (persistence) wins and the idea is rejected; if 259.0 or below / above 260, the market's confidence was the error.

## 3. KXEIACRUDEW (week ending Dec 18)
- Last print 422.5 (-2.074 vs consensus +2.17, API +1.43: a 4.2M miss). Ladder at 22:49Z: >417 0.92-0.93, >418 0.84-0.89,
  >419 0.81-0.82, >420 0.71-0.73, >424 0.28-0.29: median about 422, sd about 3.5 (matches the census's normal(421.98, 3.40)).
- Weekly commercial change sd vs consensus is about 3-4M historically; ladder sd 3.4-3.5 is in that range and centred on the
  last level. No mispricing visible; no model advantage without the API print (Tue 12-22 ~21:30Z) and a consensus feed,
  neither of which the engine's ctx carries. Rejected as a bot for now (same as STORAGE-305 sibling (b)).

## 4. What is next
1. 12-23: score the SPR pre-registration above and append the result to this note.
2. Record the SPR weekly series (EIA Table 1) for >= 8 weeks; if draws are persistent (|d_t - d_{t-1}| < 0.8 in most),
   build a persistence-fair SPR ladder bot reading last week's settled KXSPRLVL via ctx.watch (the P4 lesson: live ids
   and the watch filter must be proven on recorded frames before seating).
3. Recorder gap (already requested by two notes): rungs with vol24 = 0 are dropped, so no inventory ladder median is
   measurable from the ledger; the SPR snapshot above is from the 2249 frame only.
