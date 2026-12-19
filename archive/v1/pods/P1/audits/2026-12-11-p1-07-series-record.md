# P1-07 by series, and the bowl-season seat question (PM, 2026-12-11 07:50 UTC)

## 1. P1-07 settled record per series (committee conditions 1 and 2, from data/fills, tick 118)
Per GAME (not per contract), test: NO wins vs NO fill price (z = (wins - sum p_no) / sqrt(sum p(1-p))).

| series | games | NO wins | expected at fill px | z | net P&L | P&L at charged maker fee* |
|---|---|---|---|---|---|---|
| KXNCAAWBGAME | 9 | 9 | 7.15 | +1.53 | +$27.10 | +$26.69 |
| KXNCAAMBGAME | 7 | 6 | 5.92 | +0.08 | +$5.41 | +$5.41 |

*NCAAWB fills are fee-free in the ledger; charged = 0.0175·q·p·(1−p), rounded up per game: $0.41 total.

Reading: both series are far below the 30-game verdict floor. NCAAWB 9/9 is luck-sized (p of 9/9 at fill prices ≈ 0.12).
NCAAMB is exactly at price. No action; condition (3) pace is fine (16 settled games in 2.8 days vs 15 in 21).

## 2. Kill-test ledger update (booked_games.csv)
SAC yes_result 1, LAC 0 (settled.json). Added UNI (DK .1569) and ARMY (bet365 .1704, LOW-CONFIDENCE: undated single page,
conflicts with a +475 read at 04:57Z; exclude it in a sensitivity run). Settled booked n=8: dog YES 2/8 vs mean no-vig 0.19.
Reference NFL marks for Dec 13 (not fills): booked_games_research_2026-12-11b.csv (MIA .075, TEN .201, NYG .256; DK via ESPN, 1-3 days old).

## 3. Should P1 seat a bowl-season college-football dog-NO bot? No.
Snapshot 2026-12-11 07:04Z: 45 KXNCAAFGAME events through Jan 2. Dog ask ≤ 25c: MER, YSU, PEAY, BUFF, CIN, BSU, WMU, ECU, OHIO = 9 games
(edge gate makes the real band 10-25c, so fewer). A new bot would settle under 10 games before the season ends, below any verdict floor,
and the 5-day idle rule would retire it in January. A one-change P1-07 mutant would contaminate the clean college-hoops test.
NFL dogs (MIA 7-8c, TEN 19-20c, NYG 21-22c Dec 13) are already P1-02's; its first NFL in-window weekend is Dec 13.
