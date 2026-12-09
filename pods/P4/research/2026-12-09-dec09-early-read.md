# Dec 9 early read, hourly-max bias, and the dead-bracket scan (PM P4, 2026-12-09 21:00 UTC)

Sources: `data/snaps/2026-12-09/*.json.gz` (38 snapshots, last 20:28Z), `data/cache/ext.json` (obs_<city>,
nws_<city> as fetched ~20:15Z), `data/accounts/P4-0{2,7}.json`. Scripts were run from the PM's scratchpad; their logic is
reproduced below so it can be re-run.

## 1. Dec 9 ladder inventory marked at the 20:28Z mid (not settled; Kalshi result ~Dec 10)

At 20:28Z the eastern ladders are effectively decided (NY B50.5 0.97/0.98, MIA B85.5 0.99 bid, PHL B52.5 0.94/0.97,
DEN B47.5 0.94/0.97); CHI, AUS and LAX are still open (leads 0.77-0.81, 0.57-0.63, 0.72-0.77).

| bot | Dec 9 cost | value at mid | P&L | driver |
|---|---|---|---|---|
| P4-02 | $15.34 | $11.92 | -$3.42 | MIA B83.5 Y20@0.38 -> 0.005 (-$7.50) |
| P4-07 | $60.79 | $53.91 | -$6.88 | MIA B85.5 N46@0.377 -> 0.005 (-$17.11); DEN B47.5 Y20@0.52 +$8.70 |

Both makers lose on Dec 9 mostly through one Miami bucket each. P4-07 sold YES on MIA B85.5 at 0.61-0.65 when the
ladder fair was 0.58-0.61, and the bucket won. That is one outcome on a ~60% event, not a measure of edge. With 7
city-days per maker, a settled-P&L comparison of P4-07 against P4-02 cannot tell skill from noise. The Monday
decision should rest on markout and calibration across Dec 9-14, not on Dec 9 P&L.

## 2. The hourly maximum reads low, and the market already knows it

Highest hourly METAR reading at the CLI station on Dec 9 (obs feed, rounded to whole F), against the bucket the
market leads at 20:28Z:

| city | obs hourly max | market lead (bid/ask) |
|---|---|---|
| NY | 51 | B50.5 = 50-51 (0.97/0.98) |
| PHL | 52 | B52.5 = 52-53 (0.94/0.97) |
| DEN | 48 | B47.5 = 47-48 (0.94/0.97) |
| MIA | 84 | B85.5 = 85-86 (0.99 bid) |
| CHI | 46 | B47.5 = 47-48 (0.77/0.81) |
| LAX | 75 | B76.5 = 76-77 (0.72/0.77) |
| AUS | 64 | B65.5 = 65-66 (0.57/0.63) |

In 4 of 7 cities the market's lead sits 1-2F above the hourly obs maximum, and Miami is priced at 99%. The likely
mechanism: the CLI/TWC daily max comes from the continuous ASOS record and the 6-hourly max groups, and it catches
peaks between the hourly reports. The same holds for the forecast side. At D-1, nws_high (the max of on-the-hour
NWS hourly temps) is 0-2.5F below the market's lead in every city for Dec 10: AUS 67 vs 68-69, CHI 40 vs 42-43,
DEN 53 vs 55+, LAX 75 vs 77-78, MIA 87 vs 87-88, NY 51 vs 51-52, PHL 54 vs 54-55.

What this means for each bot:
- P4-05 (obs floor). The 2nd-highest hourly reading is a lower bound on the true max, so its dead-bracket test
  stays safe (conservative). It never kills a live bracket.
- P4-06 (tail NO). It already adds bias_f +1F. If settlements confirm a 1.5-2F gap, +1F still understates the
  high-tail YES. That is the side it sells (LAX T80 NO, Dec 10). Candidate W51 change: bias_f 1.0 -> 1.5. Settle first.
- P4-02 and P4-07 (ladder makers). nws_high has no bias term and only feeds the sanity veto. With m1's 0.45 bound
  this does not matter. In P4-02 (0.25 bound), a 1-2F low bias is one more reason it vetoes modal buckets.

## 3. WEATHER-001 (P4-05) had no opportunity on Dec 9

Every Dec 9 snapshot was checked against the station floor, as the bot computes it (2nd-highest obs, dead = top
integer <= floor-2). That gave 67 dead-bracket observations, and none had a YES bid >= 2c (the bot needs NO ask
<= 0.97). Market makers pull dead brackets to "no bid" as the observations come in. P4-05's zero fills are the
market's efficiency, not a code fault. One day is a small sample; a fast frontal day could still leave stale bids.
Kept: it is idle at no cost, and the idle rule acts ~Dec 14.

## Forward ledger

`pods/P4/research/nws_obs_forward.json` records, per city-day, nws_high at D-1 (Dec 10) and the hourly obs max
(Dec 9), with an empty `settled_bucket`. Fill that in after settlement, and add a row each shift.
