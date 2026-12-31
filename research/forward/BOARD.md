# The forward board

Run 2026-12-31T10:50:12Z. 8 open registrations of 8 ever made. Every file below was frozen (sha256) and is replayed only on books recorded after its registration: `python3 scripts/forward.py run`. One bar for all: t 3.12. Dollars are per unit (close day, or close time for markets that close many times a day) at the file's default params; 'late' is the same orders one recorded row later.

| ID | file | since | units | net $ | mean | t | lost | worst | late net | got / shown | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| FW-P1-001 | `p1_brent_last_hour_shoulder.py` | 2026-12-31T06:53 | 0 | - | - | - | - | - | - | - | NO CLOSED BET since registration |
| FW-P3-001 | `p3_natgas_shoulder_sell_m1.py` | 2026-12-31T06:53 | 0 | - | - | - | - | - | - | - | NO CLOSED BET since registration |
| FW-P3-002 | `p3_natgas_shoulder_sell_m2.py` | 2026-12-31T06:53 | 0 | - | - | - | - | - | - | - | NO CLOSED BET since registration |
| FW-P4-001 | `p4_aaa_lasthour_shoulder.py` | 2026-12-31T06:53 | 0 | - | - | - | - | - | - | - | NO CLOSED BET since registration |
| FW-P6-001 | `p6_gold_silver_shoulder_no.py` | 2026-12-31T06:53 | 0 | - | - | - | - | - | - | - | NO CLOSED BET since registration |
| FW-P7-001 | `p7_hormuz_week_fav.py` | 2026-12-31T06:53 | 0 | - | - | - | - | - | - | - | NO CLOSED BET since registration |
| FW-P7-002 | `p7_copper_lasthour_fav.py` | 2026-12-31T10:05 | 0 | - | - | - | - | - | - | - | NO CLOSED BET since registration |
| FW-P8-001 | `p8_brent_lasthour_maker.py` | 2026-12-31T06:53 | 0 | - | - | - | - | - | - | - | NO CLOSED BET since registration |

What each file claims:
- **FW-P1-001** (P1; {"series": ["KXBRENTD"], "clock": null, "prints": "off", "perp_lag": 0}): Unseated: the Brent daily last-hour shoulder NO (in sample p 0.08 against a calibrated null; HO-P1-001 registered). 4 of 18 recent events had a rung in the cell, so expect few bets.
- **FW-P3-001** (P3; {"series": ["KXNATGASD"], "clock": null, "prints": "off", "perp_lag": 0}): The seated P3-03 file: NO on 10-25c natgas daily rungs in the last 1.25 h collects a premium (in sample +10.85c, t 4.98, 49 close days). On the board to give it close days at default size beside its live record, and to check the replay against the ledger.
- **FW-P3-002** (P3; {"series": ["KXNATGASD"], "clock": null, "prints": "off", "perp_lag": 0}): The seated P3-04 file: the same shoulder cell on the fast clock (every two-minute book in the window).
- **FW-P4-001** (P4; {"series": ["KXAAAGASD"], "clock": null, "prints": "off", "perp_lag": 0}): The seated P4-07 file: NO on the AAA daily shoulder rungs in the last hour (HO-P4-001 asks the same of the hold-out).
- **FW-P6-001** (P6; {"series": ["KXGOLDD", "KXSILVERD"], "clock": null, "prints": "off", "perp_lag": 0}): Unseated: gold and silver daily last-hour shoulder NO (in sample t 1.46; HO-P6-001 registered).
- **FW-P7-001** (P7; {"series": ["KXHORMUZ"], "clock": null, "prints": "off", "perp_lag": 0}): Unseated HORMUZ-701: the Hormuz weekly favourite (in sample +6.1c, 0 lost, UNPROVEN; hold-out too small at 16 events). One close a week: this record is slow by nature.
- **FW-P7-002** (P7; {"series": ["KXCOPPERD"], "clock": "slow", "prints": "off", "perp_lag": 0}): Unseated COPPERFAV-701: KXCOPPERD last-hour (0.5-1.5 h) cleared favourite, YES mid 90-100c, one rung a close. Candle cell +1.76c on 55 close days, 0 lost = UNPROVEN; this file's history replay 54 of 54 won (+0.23 a close, assumed size). The board gives it close days on recorded books and displayed size. Hold-out cannot test it: pooled in HO-FUND-003.
- **FW-P8-001** (P8; {"series": ["KXBRENTD"], "clock": "fast", "prints": "volume", "perp_lag": 0}): Unseated: a post-only maker on the Brent daily in its last hour, resting orders filled from recorded volume steps behind the displayed queue.
