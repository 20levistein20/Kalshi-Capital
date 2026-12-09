---
id: MACRO-002
title: CPI combo (KXCPICOMBO) maker quotes anchored to the liquid headline and core MoM ladders
family: macro
mandate: P5
author: senior researcher (P5/P6 seeding)
status: seated
claimed_by: null
created: 2026-12-01
---

## Hypothesis
KXCPICOMBO-<mon> lists 16 mutually exclusive buckets: headline MoM {<=0.1, 0.2, 0.3, >=0.4} x
core MoM {<=0.1, 0.2, 0.3, >=0.4}. They are thin, with 7-10c spreads. The marginals are priced
with 1c spreads in KXCPI-<mon> and KXCPICORE-<mon>. Summing the combo over headline gives a
core bucket, which must equal the core ladder difference (for example, core exactly 0.2 =
P(core > 0.1) - P(core > 0.2)). When one headline bucket is nearly certain, which is the case
for Nov 2026, each combo cell is about the core marginal times P(headline bucket). Resting
maker quotes around that fair value, inside the combo spread, earn spread from takers without
any forecast of the release.

## Mechanism (why the edge exists and who is on the other side)
Takers in the combo want joint exposure ("soft headline but sticky core") and pay a wide
spread, because few market makers maintain 16 thin books. The fair value can be read off two
liquid ladders, so the maker's information cost is near zero. The counterparty is the
retail combo taker crossing a wide spread. Bürgi/Deng/Whelan report makers averaging -12%
against -31% for takers across Kalshi, which is consistent with spread capture by passive
liquidity.

Snapshot 2026-12-01 22:40Z (mids, cents). Core ladder: P(>0.1)=86.5, P(>0.2)=46.5,
P(>0.3)=9.5, which gives core buckets <=0.1: 13.5, =0.2: 40, =0.3: 37, >=0.4: 9.5. Headline
ladder P(>0.1)=1.5, so headline <=0.1 is about 98.5. Combo row "headline <=0.1":
0101B 5/14 (mid 9.5), 0102E 29/38 (mid 33.5), 0103E 32/39 (mid 35.5), 0104A 1/11 (mid 6). The combo
mids sit 1.5-6c away from the ladder-implied fair (about 13.3, 39.4, 36.4, 9.4), and their spreads
are 7-10c wide.

## Markets and data
- Kalshi series: KXCPICOMBO-<YYMON>-<hh><cc><E|A|B> (e.g. KXCPICOMBO-26NOV-0102E = headline
  <=0.1 and core exactly 0.2; event mutually_exclusive=true, MECNET, closes 13:25Z on release day).
  Anchors: KXCPI-<YYMON>-T<x.x> (headline "above x%", closes 13:29Z) and KXCPICORE-<YYMON>-T<x.x>
  (closes 13:25Z). Both are single-decimal BLS values.
- Data: both ladders' top-of-book every tick; combo top-5 depth and prints (for the queue fill
  model); fee field per series; the BLS release calendar (ICS) to stop quoting before the close.
- Clock: slow (30 min) for quoting, plus a fast-tick check that cancels if any anchor mid moves
  >= 3c within 2 min.

## Expected edge net of fees and spread, and capacity
- Fees: KXCPICOMBO and KXCPICORE do not appear on the schedule's maker-fee list (KXCPI and
  KXCPIYOY do), so maker fills in the combo are expected to be fee-free. The engine's `fee`
  field (maker flag) must confirm this before the first quote, and the idea is void if a maker
  fee applies. If one applies at 0.0175, a fill at 0.40 for C=100 costs
  ceil(0.0175*100*0.4*0.6)=ceil(0.42)=$0.42, or 0.42c/contract, which is still small.
- Quote rule: fair_cell = P(core bucket) x P(headline bucket) from ladder mids. For Nov 2026 this
  is about fair = 0.985 x core bucket. Post a bid at fair - 3c and an ask at fair + 3c, inside the
  existing combo spread only and never through it.
- Per fill: about +3c edge to fair, less adverse selection. A taker crossing a 7-10c spread
  rarely has better information than two liquid ladders.
- Crossing the combo as a taker is not worth it. In the snapshot, 0102E ask 38 against fair 39.4
  is +1.4c gross, while the taker fee at 0.38 is 0.07 x 0.38 x 0.62 = 1.65c/contract. Net is
  negative, so this idea makes and never takes.
- Capacity is tiny. Combo lifetime volumes were 38-1,154 contracts per cell and 24h volume was 0
  at snapshot. Expect tens to low hundreds of fills per monthly release across all cells, so
  roughly $2-$10 per month per bot. It is a small, low-risk sleeve and a test of the queue fill
  model on thin books.
- Sizing: worst case per cell is the price paid (bid) or 1 - price (ask). Keep total resting
  plus held inventory per cell <= $50 worst case and per subject <= $150. The subjects are "Core
  CPI MoM <mon>" and "Headline CPI MoM <mon>"; a combo cell counts toward both.

## Kill condition (pre-declared)
- Kill if after 60 combo fills, or 3 monthly releases if sooner (last one Feb 2027), the
  average fill-to-settlement edge (settlement value minus fill price, signed by side) is below
  +1c/contract.
- Kill at once if the fee field shows a maker fee on KXCPICOMBO above 0.0175 x P(1-P).
- Kill if fewer than 15 fills in total across the Dec 2026 and Jan 2027 releases. There is not
  enough capacity to matter.

## Risks and failure modes
- Release-time adverse selection: a resting quote is picked off minutes before the 8:30 ET
  print. Mitigation: cancel all combo quotes 60 minutes before the release (13:25Z close, BLS
  release at 13:30Z). Never quote after the market's last 30-minute slow tick before close.
- Anchor staleness. If the ladders themselves are stale or one-sided (bids missing), fair is
  undefined, so do not quote that cell.
- Rule mismatch: the combo uses "first officially released value". The ladders use the
  single-decimal BLS value. These should be the same number, but this is checked from the rules
  text every tick.
- Shutdown delay: KXCPI rules extend expiry if BLS data are delayed by a shutdown. Hold, do not
  add.
- Lesson KA-014: no directional view and no adding into adverse moves. A filled cell is never
  re-quoted on the same side at a worse price until fair is refreshed from both ladders.

## Sources (each opened by the author; the reviewer opens them again)
- Kalshi public API via MCP get_event_odds: KXCPICOMBO-26NOV, KXCPICORE-26NOV and KXCPI-26NOV, fetched 2026-12-01 22:30-22:40Z - quotes, volumes and close times as above; combo rules say ALL components must occur and use the first official value.
- [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf?) - maker-fee list includes KXCPI and KXCPIYOY but not KXCPICORE or KXCPICOMBO; maker formula round-up of 0.0175 x C x P x (1-P).
- [Bürgi, Deng, Whelan - Makers and Takers (UCD WP25/19)](https://www.ucd.ie/economics/t4media/WP2025_19.pdf) - over 2021 to April 2025, makers averaged -11.99% and takers -31.46%; makers buying at 50c and above earned +1.9% after fees.
- [BLS December 2026 release schedule](https://www.bls.gov/schedule/2026/12_sched.htm) - CPI for November 2026 is released Thu Dec 10 at 8:30 AM ET; ICS feed available.

## Review (source check, 2026-12-01)
- verdict: VERIFIED WITH CORRECTIONS
- Kalshi KXCPICOMBO-26NOV-0102E (public get_market) — 0.29/0.38, lifetime volume 38, 24h volume 0, close 13:25Z; rules require ALL components and use first official value. Match. KXCPI/KXCPICORE ladders not re-pulled.
- https://kalshi.com/docs/kalshi-fee-schedule.pdf? — opened; KXCPI, KXCPIYOY listed; KXCPICORE, KXCPICOMBO not. Found.
- https://www.ucd.ie/economics/t4media/WP2025_19.pdf — opened. Makers −11.99%, takers −31.46%; ≥50c makers +1.9% after commission. Found.
- https://www.bls.gov/schedule/2026/12_sched.htm — opened; Nov CPI Thu Dec 10, 8:30 AM ET; ICS linked. Found.
- Correction (internal arithmetic): combo mids sit 0.9–5.9c from ladder-implied fair (0103E is only 0.9c off), not 1.5–6c.
- fee arithmetic: correct (maker 100@0.40 → $0.42; taker at 0.38 = 1.65c).
