# P1 resting-order release-timing audit — 2026-12-09 17:30 UTC (PM, bell B)

Question (P1-01 lesson): can any resting P1 bid be filled *by the event itself*? The paper broker fills a resting
bid on any print through it, so a bid that rests across a release/tip/announcement is filled exactly when it loses.

| Bot | Market(s) | Kalshi close (UTC) | Event (UTC) | Bot pull | Verdict |
|---|---|---|---|---|---|
| P1-04 | KXCPIYOY-26NOV-T3.8:N @96c ×26 (its FIRST order) | Dec 10 13:29 | CPI 13:30 | cancels at close−12 h = 01:29 Dec 10 (cand filter `no_entry_h` → resting order not in cands → cancel) | safe, ~8 h of overnight flow only |
| P1-03 | KXJOBLESSCLAIMS-26DEC10-190000:Y @77c | Dec 10 13:29 | claims 13:30 | close−2 h (`min_hours`) | safe |
| P1-03 | KXECONSTATCORECPIYOY-26NOV-T3.0:N @82c | Dec 10 13:29 | CPI 13:30 | close−2 h | safe |
| P1-03 | KXCBDSWISS-26DEC10 H25:N + HOLD:Y @87c | Dec 10 08:29 | SNB 08:30 | close−2 h | safe (still one bet twice; kept 08:50) |
| P1-05 | 6 COST/ORCL/CIEN mention NO | months out | calls Dec 10 | 00:00 ET call date | safe (checked 06:20) |
| P1-07 | 9 college ML NO | tip+48 h | tip | tip−45 min | safe (game-timing audit) |

All three Kalshi release ladders close 1 minute before the print, so the broker cannot see a release print on them.

## P1-04 first quote, by hand
Book at 17:28 (connector): T3.8 NO bids 91c 531 / 93c 1,202 / 94c 200 / 95c 279 / **96c 240**; YES bids 1c 23,120 / 2c 3,691
→ market 2/4c YES. Ladder T3.9–T5.0 all YES 1c ask, no YES bid. Bot joins the 96c NO queue (q_ahead 500 > 240 real:
conservative). fair P(YES) = 0.04 × (1 − 0.20) = 0.032; edge = 0.968 − 0.96 − fee(~0.0008) − haircut 0.004 ≈ 0.0032
vs min_edge 0.003. **Passes by 0.02c**: EV ≈ $0.08 if all 26 fill. Correct by the bot's design, economically trivial;
at the 4c end of the band P1-04 is a coin-flip on fees. Not changed (no settled data; the FLB slope is the thesis).

## Watch item — P1-03 NVDA 10-Q fill
P1-03 holds 15 × KXNVDA10Q-Q32027-10DEC26:YES @82c (mark 79c; book 71/79 at 17:29; 6,226 of 6,368 lifetime contracts
in the last 24 h; listed Dec 8 22:00). Rules: YES if the original Q3 FY2027 10-Q is on EDGAR before Dec 10. NVIDIA's
Q3 FY2027 ended Oct 25 2026 and results were released Nov 17 2026 (press release); the large-accelerated 40-day
deadline was ~Dec 4. A favourite at 75c on a question that is a public EDGAR lookup is not a longshot-bias market:
the other side can simply look. Not verified on EDGAR this shift. If it settles NO, the next mutant of P1-03 should
skip corporate filing-deadline series (KX*10Q / 10K) as lookup markets, not FLB markets. Risk is $12.30.
Follow-up search (17:31): sec-api.io's Nov 18 analysis is built on the Nov 17 8-K and states "The Q3 FY2027 Form 10-Q was
not filed on 17 Nov 2026". No later filing date found; status on EDGAR remains UNVERIFIED. Sources:
https://nvidianews.nvidia.com/news/nvidia-announces-financial-results-for-third-quarter-fiscal-2027 ,
https://sec-api.io/insights/nvidia-nvda-q3-fy2027-earnings-revenue-115-8bn-data-center-107-6bn-q4-outlook-130-0bn-sec-filing-analysis
