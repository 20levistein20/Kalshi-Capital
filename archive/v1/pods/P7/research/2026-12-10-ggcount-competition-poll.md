# KXGGCOUNT competition poll (LESSONS P6-08 rule) for p7_deadline_ladder_maker_m1

Connector `get_market_orderbook`, public read only. Top of book (YES bid / NO bid, size). Started 2026-12-10 PM P7 shift.
The rule asks for >= 1 hour at <= 5 min spacing; this shift covers only the start. Continue next shift.

| UTC | AAS-1 | ODY-3 | WHN-2 | competitor inside DLP? |
|---|---|---|---|---|
| ~21:20 | Y 0.36 (200) / N 0.54 (200) -> 0.36/0.46 | Y 0.58 (200) / N 0.33 (1), 0.32 (200) -> 0.58/0.67 | Y 0.54 (200) / N 0.36 (192) -> 0.54/0.64 | no |
| 21:20:59 (committee subagent) | same | same | same | no |
| ~21:27 | unchanged | unchanged (NO 0.17 depth 168 -> 181) | unchanged (YES 0.20 depth 2 -> 41) | no |

Next resting interest behind the DLP: AAS-1 NO 0.27, ODY-3 YES 0.26, WHN-2 YES 0.20 (9c+ behind).
Still to do before seating: polls to >= 22:20Z-equivalent span (1 h), and the KXGGWINNER-implied value of each strike vs the DLP mid
(committee: do not quote a film whose implied value is >= 2c off the mid).

| 2026-12-11 ~10:42 | Y 0.36 (200) / N 0.54 (200) -> 0.36/0.46 (new YES 0.35 x5 behind) | Y 0.58 (200) / N 0.32 (200) -> 0.58/0.68 | Y 0.55 (200) / N 0.35 (200) -> 0.55/0.65 (DLP re-centred +1c) | no |

13.4 h after the first sample the DLP is still alone inside the spread on all three strikes, 10c wide, 200 a side.
This is spot checks, not the >= 1 h at <= 5 min series the rule asks for; that series is still owed.
| 2026-12-11 15:10-15:14 (researcher x2, PM x1 on ODY-3) | Y 0.36 (200) / N 0.54 (200) | Y 0.58 (200) / N 0.32 (200) | Y 0.55 (200) / N 0.35 (200) | no |

**Closed 2026-12-11 15Z: m1 rejected** on the committee's KXGGWINNER-implied test (all three strikes 5-15c below the DLP mid;
see pods/P7/research/2026-12-11-ggcount-implied/report.md). The one-hour series is no longer needed.
