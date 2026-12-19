# Census: BTC/ETH price series outside the P3 universe, tail-NO queue (P3 research)

**Question.** Does Kalshi list BTC or ETH price series outside KXBTC / KXBTCD / KXETH / KXETHD whose far tails have
thinner or wider books than the KXBTC ladders and still trade? Candidates: weekly or monthly ranges, max/min ladders,
end-of-period closes, 15-min up/down, or anything else. If so, a P3-06-style post-only tail-NO maker would sit near
the front of the queue.

**Method.** Only the Kalshi connector's public read tools: `search_markets`, `get_event_odds`, `get_market` and
`get_market_orderbook`. I ran 20 searches, including the 10 suggested queries plus "Bitcoin weekly high one touch",
"Bitcoin up or down hourly", "Bitcoin price end of January 2027", "... after economic events" and "Bitcoin at 9:30am
ET US PPI". For each range or threshold series I took the nearest open event closing more than 12 h out and pulled
`get_event_odds`. I then pulled books for the 2 markets nearest the money and the 3 farthest on each side.
Comparison: one KXBTC event (see §6 for why it is not 12–48 h out).

**Time window of calls.** 2026-12-13 16:51:31.14Z to 16:55:48.64Z. Every `fetched_at` below falls in that window.
`get_market_orderbook` responses carry **no `fetched_at`**, so each book group is bracketed by the stamped calls just
before and after it:
- A, KXBTCY books: 16:52:15.68Z to 16:52:52.31Z
- B, KXETHY books: 16:52:52.31Z to 16:53:03.31Z
- C, KXBTCEVENT-15DEC books: 16:53:13.01Z to 16:53:22.17Z
- D, KXBTCEVENT-18DEC books: 16:53:22.17Z to 16:53:38.47Z
- E, KXETHEVENT books: 16:53:43.12Z to 16:53:54.28Z
- F, KXBTC books: 16:55:31.57Z to 16:55:44.16Z

**Spot references.** KXBTC15M target $47,574.49 and KXETH15M target $1,467.06 (search results, 16:51:31Z).

**Conventions.**
- "yes bid / ask x size" are the touch quotes from `get_event_odds` or `get_market` (the time is given per table).
- "NO 97–99c" is the sum of NO bids priced 0.970–0.990 inclusive. "NO >99c" covers 0.991–0.999.
- The tool returns at most 10 levels per side, sorted ascending and ending at the best level. Where the lowest level
  shown is above 0.970, levels below it are invisible, so the 97–99c figure is marked "≥" (a lower bound).
- KXBTCY and KXETHY quote in **0.1c ticks**. KXBTC and the EVENT series quote in 1c ticks.
- v24 is 24 h volume and OI is open interest, both in contracts.
- Books and touch quotes were taken up to about 30 s apart, so touch sizes can differ slightly between them.

---

## 1. Series census (BTC/ETH price series not in KXBTC/KXBTCD/KXETH/KXETHD)

| Series | Cadence | Structure | Open events seen | Settlement (from rules) |
|---|---|---|---|---|
| **KXBTCY** | annual (year-end close) | range: $5k brackets, T20000 (<$20k) … T149999.99 (≥$150k), mutually exclusive, MECNET | 1 (27JAN0100, close 2027-01-01T05:00Z) | 60 s simple average of CF BRTI before 12 AM EST |
| **KXETHY** | annual | range: $250 brackets, T1000.00 (<$1,000) … T4999.99 (≥$5,000), MECNET | 1 (27JAN0100) | 60 s average of CF ETHUSD_RTI |
| **KXBTCEVENT** | event-timed (macro releases, Deribit expiries) | thresholds "above $X", $500 step, DIRECNET, not mutually exclusive | ≥6 seen: 15DEC260930, 18DEC260330, 01JAN270330, 20JAN270300, 29JAN270330, 04FEB270915 | 60 s average of BRTI before the stated time. Missing data resolves **No** |
| **KXETHEVENT** | event-timed | thresholds, $25 step, DIRECNET | ≥3 seen: 15DEC260930, 18DEC260330, 07JAN270930 | 60 s average of ETHUSD_RTI. Missing data resolves No |
| KXBTC15M / KXETH15M | every 15 min | single up/down (end 60 s avg ≥ start 60 s avg) | 1 each (close 17:00Z). **None >12 h out**, so not sampled | BRTI / ETHUSDRTI |
| KXBTCMAXMON / KXBTCMINMON / KXETHMAXMON / KXETHMINMON | monthly | one-touch ladders ("above/below $X any time in Dec") | 1 each (DEC31) | touch on the **trimmed mean** of minute-by-minute BRTI (top/bottom 20 % removed), not a 60 s close |
| KXBTCMAXY / KXBTCMINY / KXETHMAXY / KXETHMINY | yearly | one-touch ladders | 1 each | not read |
| KXBTCPRICE ("when will BTC cross $130k", by-date ladder), KXBTCMAX150, KXBTCMAX100, KXBTC2026200, KXBTCHIT60K/85K/90K/95K, KXBTCHITBY, KXETHABOVE2500BY/2750BY/3000BY | various | single touch binaries or by-date touch ladders | 1 each | not read |
| Not price ladders | | KXCRYPTOLEAD15M (coin race), KXBTCRESERVE, KXSATOSHIBTCYEAR | | |

**Not found.** No weekly or monthly *range* or *close* ladder for BTC/ETH other than the in-universe KXBTC/KXETH
Friday 5pm events (e.g. KXBTC-26DEC1817). No end-of-month close ladder (the year-end KXBTCY/KXETHY coincides with
December month-end). No weekly max/min ladder. Searches are relevance-ordered and capped. Every page-2 cursor
failed ("invalid or expired"), so the event counts above are lower bounds.

Touch series (MAXMON/MINMON/MAXY/MINY and the single touch binaries) were recorded only, not sampled. For
reference, KXBTCMAXMON-BTC-26DEC31-6500000 (get_market 16:55:48.56Z): yes 0.04 x 26.16 / 0.05 x 8214.33, v24
29,258.01, OI 261,112.77.

---

## 2. KXBTCY-27JAN0100: BTC year-end range (close 2027-01-01T05:00Z, about 18.5 days out)
Event odds fetched 16:52:15.68Z. Page 1 returned 12 markets, `more_available: true`, and the page-2 cursor failed.
B22500 and B102500 were read by get_market at 16:52:35Z, and B47500, B27500, B142500 and B147500 at 16:52:47Z.
Books are group A.

| Market | Role | yes bid x size | yes ask x size | NO 97–99c | NO >99c | Best NO levels (best first) | v24 | OI |
|---|---|---|---|---|---|---|---|---|
| B47500 ($45k–49,999.99) | near money | 0.329 x 477.08 | 0.331 x 13.02 | 0 | 0 | 0.669:13.02, 0.668:482.47, 0.667:436.51 | 60,485.88 | 561,535.16 |
| B52500 ($50k–54,999.99) | near money | 0.220 x 11.69 | 0.221 x 578.52 | 0 | 0 | 0.779:578.52, 0.773:402.28, 0.772:497.45 | 28,027.13 | 604,911.22 |
| T149999.99 (≥$150k) | far high | none | 0.001 x 13,244.18 | ≥3,772.97 | 199,713.77 | 0.999:13,244.18, 0.998:110,310, 0.997:66,638.59 | 10.09 | 680,339.74 |
| B147500 | far high | none | 0.001 x 35,832.16 | ≥12,435.16 | 58,406.64 | 0.999:35,832.16, 0.998:1,121.72, 0.997:5,322 | 0.00 | 514,967.47 |
| B142500 | far high | none | 0.001 x 52,224.39 | ≥5,539.82 | 77,246.77 | 0.999:52,224.39, 0.998:5,293.44, 0.997:5,331.58 | 0.00 | 512,377.05 |
| T20000.00 (<$20k) | far low | 0.009 x 3,295.84 | 0.012 x 632 | 1,683.97 | 0 | 0.989:578, 0.986:64.41, 0.985:7.34 | 5,866.85 | 886,534.78 |
| B22500 | far low | 0.005 x 678.60 | 0.006 x 458 | 4,282.31 | 2,808 | 0.994:458, 0.993:1,124, 0.992:1,226 | 9,979.96 | 726,240.68 |
| B27500 | far low | 0.010 x 3,000 | 0.011 x 0.68 | 5,523.08 | 0 | 0.989:0.68, 0.988:229.32, 0.987:633.17 (0.983:3,278.76) | 27,191.54 | 689,541.23 |
| B97500 (extra, mid-high) | mid high | 0.001 x 95.47 | 0.002 x 916 | ≥930.16 | 5,407.53 | 0.998:916, 0.997:406.25, 0.996:426.09 | 7,256.46 | 714,487.23 |
| B92500 (extra, mid-high) | mid high | none | 0.001 x 4,963.25 | ≥16,648.67 | 28,256.66 | 0.999:4,963.25, 0.998:200, 0.996:913 (0.988:15,000.59) | 1,898.09 | 680,115.04 |

Other brackets from event odds: B102500 v24 800.09, B87500 7,524.44, B82500 7,364.60, B77500 13,104.16,
B72500 13,619.91, B67500 10,773.83, B62500 27,807.96 and B57500 20,350.79. On B72500–B87500 the YES ask is
0.002–0.004 and the YES bid 0.001–0.002.

## 3. KXETHY-27JAN0100: ETH year-end range (close 2027-01-01T05:00Z)
Event odds fetched 16:52:52.31Z (12 markets, page 1). B1375, B1625 and B1125 were read by get_market at
16:53:00.40Z–16:53:00.83Z. Books are group B. Only two markets sit below the near-money pair: B1125, then T1000.00.

| Market | Role | yes bid x size | yes ask x size | NO 97–99c | NO >99c | Best NO levels | v24 | OI |
|---|---|---|---|---|---|---|---|---|
| B1375 ($1,250–1,499.99) | near money | 0.394 x 511.52 | 0.401 x 405.07 | 0 | 0 | 0.601:400.36, 0.600:500 | 165.12 | 37,253.79 |
| B1625 ($1,500–1,749.99) | near money | 0.336 x 5.00 | 0.337 x 0.01 | 0 | 0 | 0.663:0.01, 0.662:0.01, 0.661:0.01, 0.660:11.57 | 679.06 | 43,766.23 |
| T4999.99 (≥$5,000) | far high | none | 0.004 x 441.01 | ≥3,363.88 | 3,715.23 | 0.996:441.01, 0.995:44.17, 0.994:500.01 | 0.00 | 114,255.99 |
| B4875 | far high | none | 0.001 x 520.01 | 3,096.88 | 1,523.48 | 0.999:520.01, 0.998:228.36, 0.994:775.10 | 0.00 | 29,302.47 |
| B4625 | far high | none | 0.001 x 368.02 | ≥1,422.20 | 3,836.05 | 0.999:368.02, 0.998:118.52, 0.997:83.12 | 0.00 | 26,349.36 |
| T1000.00 (<$1,000) | far low | 0.048 x 58.57 | 0.049 x 1.00 | 0 | 0 | 0.951:1.00, 0.950:12.50, 0.944:8.60 | 112.77 | 40,913.24 |
| B1125 ($1,000–1,249.99) | far low (adjacent) | 0.098 x 670.10 | 0.099 x 4.00 | 0 | 0 | 0.901:4.00, 0.896:4.00, 0.890:748 | 859.93 | 46,491.72 |

B3875–B4375 (event odds): YES ask 0.001 x 144–404, no YES bid, v24 0.00 each.

## 4. KXBTCEVENT-15DEC260930: "Bitcoin at 9:30am ET · US PPI" (close 2026-12-15T14:30Z, about 45.6 h out)
This is the nearest open event more than 12 h out; KXBTCEVENT-14DEC260930 returned HTTP 404. Event odds were
fetched 16:53:03.31Z and the event was last updated 2026-12-03. **The ladder sits wholly above spot.** The lowest
listed strike is $55,000; probes of T5450000 and T4750000 returned HTTP 404. Page 1 covers T5750000–T6300000.
Books are group C.

| Market | Role | yes bid x size | yes ask x size | NO ≥97c | Full NO book (best first) | v24 | OI |
|---|---|---|---|---|---|---|---|
| T5500000 (>$55k) | nearest strike (+$7.4k) | none | 0.25 x 13 (get_market 16:53:12.96Z) | 0 | 0.75:13, 0.70:6, 0.65:5, 0.62:4, 0.56:149, … (truncated) | 319.60 | 1,288.50 |
| T5550000 | 2nd nearest | **not fetched** (get_market HTTP 429) | not fetched | 0 | 0.63:7.93, 0.62:102, 0.13:45, 0.12:500, 0.03:2000, 0.01:30001 | n/a | n/a |
| T6300000 | far high | none | 0.08 x 0.12 | 0 | 0.92:0.12, 0.29:17.24, 0.28:225, 0.13:51, 0.12:500, 0.03:2000, 0.01:30001 | 0.00 | 0.00 |
| T6250000 | far high | none | 0.08 x 0.12 | 0 | 0.92:0.12, 0.44:11.36, 0.43:148, 0.13:47, 0.12:500, … | 0.00 | 0.00 |
| T6200000 | far high | none | 0.08 x 0.12 | 0 | 0.92:0.12, 0.54:9.25, 0.53:119, 0.13:48, 0.12:500, … | 0.00 | 0.00 |
| (low side) | far low | no strikes below $55k exist | | | | | |

None of the 15 markets read has a YES bid. T5750000–T6150000 show YES asks of 0.29–0.50 at sizes 1–10, with v24 and
OI of 0.00.

### 4b. Supplement: KXBTCEVENT-18DEC260330, "Bitcoin at 3:30am ET · Deribit weekly expiry" (close 2026-12-18T08:30Z, about 111.6 h)
This event was added because its strikes bracket spot. Event odds were fetched 16:53:13.01Z and the event was last
updated 2026-12-07. The ladder runs T4400000–T5200000; T4300000 and T5250000 returned HTTP 404. Books are group D.

| Market | Role | yes bid x size | yes ask x size | NO ≥97c | Best NO levels | v24 | OI |
|---|---|---|---|---|---|---|---|
| T4750000 | near money | 0.48 x 500 | 0.55 x 500 | 0 | 0.45:500, 0.16:24.49, 0.15:55 | 0.00 | 0.00 |
| T4800000 | near money | 0.41 x 2651 | 0.49 x 500 | 0 | 0.51:500, 0.17:22.95, 0.16:51 | 53.79 | 23,754.79 |
| T5200000 | far high | 0.06 x 500 | 0.13 x 440 | 0 | 0.86:444, 0.20:20.15, 0.19:53 | 0.00 | 0.00 |
| T5150000 | far high | 0.08 x 500 | 0.16 x 454 | 0 | 0.84:454, 0.40:9.75, 0.39:42 | 57.00 | 612.08 |
| T5100000 | far high | 0.11 x 500 | 0.19 x 470 | 0 | 0.81:470, 0.40:9.75, 0.39:52 | 0.00 | 0.00 |
| T4400000 | far low (get_market 16:53:22.17Z) | 0.81 x 465 | 0.89 x 6 | n/a (deep-ITM YES) | 0.11:6, 0.10:500 | 5.63 | 5.63 |
| T4450000 | far low (16:53:34.51Z) | 0.78 x 483 | 0.87 x 500 | n/a | 0.13:500, 0.04:1.66 | 0.00 | 0.00 |
| T4500000 | far low (16:53:34.51Z) | 0.74 x 2446 | 0.82 x 500 | n/a | 0.18:500, 0.12:32.25 | 0.00 | 3,945.00 (lifetime volume 11,621) |

## 5. KXETHEVENT-15DEC260930: "Ethereum at 9:30am ET · US PPI" (close 2026-12-15T14:30Z)
Event odds were fetched 16:53:38.47Z and the event was last updated 2026-12-03. The lowest strike is $1,450, and
T142500, T140000 and T135000 returned HTTP 404, so there is **no low tail**. The highest strike is $1,850 (T187500
returned 404). Books are group E.

| Market | Role | yes bid x size | yes ask x size | NO ≥97c | Full NO book (best first) | v24 | OI |
|---|---|---|---|---|---|---|---|
| T147500 | near money (get_market 16:53:43.07Z) | 0.41 x 500 | 0.49 x 500 | 0 | 0.51:500, 0.21:50, 0.20:626, 0.12:500, … | 0.00 | 7.80 |
| T145000 | near money / lowest strike (16:53:43.12Z) | 0.59 x 500 | 0.67 x 500 | 0 | 0.33:500, 0.13:53, 0.12:500, 0.06:1751, … | 0.70 | 0.14 |
| T185000 | far high | none | 0.04 x 403 | 0 | 0.96:400, 0.19:51, 0.18:1765, 0.12:500, 0.01:2001 | 0.00 | 0.00 |
| T182500 | far high | none | 0.04 x 403 | 0 | 0.96:400, 0.20:47, 0.19:1675, 0.12:500, … | 0.00 | 32.00 |
| T180000 | far high | none | 0.04 x 403 | 0 | 0.96:400, 0.14:50, 0.13:2448, 0.12:500, … | 0.00 | 0.00 |

All 12 markets on the event-odds page (T157500–T185000) show v24 0.00.

## 6. Comparison: KXBTC-26DEC1317, BTC 5pm daily range (close 2026-12-13T22:00Z, about 5.1 h out)
**I could not get a 12–48 h KXBTC event.** KXBTC-26DEC1409 (event odds 16:55:27.46Z) and KXBTC-26DEC1417
(16:53:54.29Z) both exist but returned **0 open outcomes**. The nearest KXBTC event with markets beyond 12 h is the
Friday KXBTC-26DEC1817, about 125 h out. I used today's 5pm daily instead, which falls inside P3-06's 4 h–2.5 d
window. Event odds fetched 16:55:31.57Z; brackets are $250 wide. Books are group F.

| Market | Role | yes bid x size | yes ask x size | NO 97–99c | Best NO levels | v24 | OI |
|---|---|---|---|---|---|---|---|
| B47625 ($47,500–47,749.99) | near money (get_market 16:55:36.67Z) | 0.22 x 3502 | 0.24 x 3110 | 0 | 0.76:3110, 0.75:1400.56, 0.74:161.75 | 1,711.90 | 1,379.47 |
| B47375 ($47,250–47,499.99) | near money (16:55:36.60Z) | 0.17 x 3110 | 0.18 x 0.10 | 0 | 0.82:3000.10, 0.81:1400, 0.80:491 | 4,496.99 | 3,694.78 |
| T57249.99 (≥$57,250) | far high | none | 0.01 x 3000 | 8,440 | 0.99:3000, 0.98:5340, 0.97:100 | 0.00 | 0.00 |
| B57125 | far high | none | 0.01 x 6770 | 12,110 | 0.99:6770, 0.98:5340, 0.95:350 | 0.00 | 0.00 |
| B56875 | far high | none | 0.01 x 6770 | 12,110 | 0.99:6770, 0.98:5340, 0.95:350 | 0.00 | 0.00 |
| T37750 (≤$37,749.99) | far low | none | 0.01 x 1700 | 7,140 | 0.99:1700, 0.98:5340, 0.97:100 | 0.00 | 0.00 |
| B37875 | far low (get_market 16:55:44.16Z) | none | 0.01 x 6700 | 12,040 | 0.99:6700, 0.98:5340, 0.95:350 | 0.00 | 0.00 |
| B38125 | far low | not on page 1 | not on page 1 | 12,040 | 0.99:6700, 0.98:5340, 0.95:350 | n/a | n/a |

KXBTC books show levels down to 0.43–0.70, so the whole 97–99c band is visible. Ticks are 1c.

---

## 7. Rules, close convention and fees (read via get_market / get_event_odds)
- **KXBTCY** (B47500, 16:52:47.23Z): "simple average of the sixty seconds of CF Benchmarks' BRTI before 12 AM EST" on
  Jan 1, 2027. close_time 05:00Z, expected_expiration 05:05Z. Settlement source CF Benchmarks. This is the same
  index and 60 s window as KXBTC; only the clock time differs (midnight ET rather than 5pm ET).
- **KXETHY** (B1375, 16:53:00.40Z): the same convention on CF ETHUSD_RTI.
- **KXBTCEVENT** (T5500000, 16:53:12.96Z): 60 s simple average of BRTI "immediately before 9:30am EST on Dec 15";
  close = expected_expiration = 14:30Z. "If data are unavailable or incomplete at expiration, affected markets resolve
  to No." Collateral DIRECNET; mutually_exclusive false.
- **KXETHEVENT** (T147500, 16:53:43.07Z): the same on "CME CF Ether-Dollar Real Time Index (ETHUSD_RTI)".
- **KXBTC15M / KXETH15M** (16:55:48.61Z / 16:55:48.64Z): YES if the 60 s BRTI (ETHUSDRTI) average before the end time is
  at least the 60 s average before the start time. close 17:00Z, expiration 17:05Z. v24 1,067,092.96 / 42,613.97,
  OI 410,823.96 / 34,342.20.
- **KXBTCMAXMON** (6500000, 16:55:48.56Z): one-touch on a trimmed mean (top and bottom 20 % removed) of
  minute-by-minute CF BRTI, any minute from issuance to 11:59 PM ET Dec 31. This is **a different settlement
  construction** from the hourlies' 60 s close.
- **Fees:** none of the returned rule texts or fields mention fees. Fee data was **not available** from these tools.

## 8. Could not fetch / gaps
- Page 2 of every `get_event_odds` and `search_markets` call: the cursor failed every time with "invalid or
  expired". The middle KXBTCY brackets (B32500–B42500, B57500 book, B107500–B137500) were not read.
- KXBTCEVENT-15DEC260930-T5550000 touch quote (HTTP 429). I have its book only.
- KXBTC-26DEC1317-B38125: v24 and OI not read.
- No book was pulled for KXETHY T1000.00 beyond the 10 levels shown, nor for any touch series.
- I could not get a 12–48 h KXBTC comparison: no markets were listed for the Dec 14 events at fetch time.

## 9. What this shows
- Only two non-universe series have real tail volume: KXBTCY, and to a much smaller degree KXETHY. Both settle off the same CF RTI 60 s average as KXBTC, but only once a year (2027-01-01T05:00Z, about 18.5 days out), which is outside P3-06's 4 h–2.5 d window.
- KXBTCY far tails are not thin. At 99.7–99.9c the far-high brackets hold 13k–110k NO per level (T149999.99 has 199,714 above 99c). Visible NO depth at 97–99c is 1,684–5,523 on the low tails and at least 3,773–12,435 on the high tails, against KXBTC tails at 7,140–12,110.
- KXBTCY low tails trade: B27500 v24 27,192 at YES 1.0/1.1c; B22500 9,980 at 0.5/0.6c; T20000 5,867 at 0.9/1.2c. KXBTC far tails show v24 0. KXBTCY spreads are 0.1–0.3c because the tick is 0.1c, so a maker can step 0.1c ahead of a wall.
- KXETHY far-high tails are thinner (1,422–3,364 NO at 97–99c) but show v24 0.00. Its only low-side brackets are at 5c and 10c, not 97–99c. Near-money v24 is 165–679 against 28k–60k on KXBTCY.
- KXBTCEVENT and KXETHEVENT are not a lane at these prices. The 15-Dec ladders were listed on Dec 3 and sit wholly above spot (BTC strikes from $55k with spot $47.6k; ETH has no strike below $1,450). None of the markets read has a YES bid, and the visible tails show v24 0. The only "tail" NO bid is 0.92 x 0.12 (BTC) or 0.96 x 400 (ETH).
- The in-the-money KXBTCEVENT-18DEC ladder is quoted by what looks like one 500-lot maker at 7–9c spreads. Its tails sit at 6–19c YES, not 97–99c. Event v24 is 116 contracts across all markets read, against 6,209 on the two KXBTC near-money brackets alone.
- 15-min up/down (KXBTC15M v24 1.07M) and the monthly or yearly touch ladders do have volume. They are single-strike or touch products with different settlement maths (two 60 s averages; trimmed-mean touch), so a range-tail engine does not carry over.
- No weekly or monthly range or close ladder outside KXBTC/KXETH was found, and no KXBTC hourly or daily event 12–48 h out had markets listed at 16:53–16:55Z.
