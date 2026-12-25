# P2: Brent-WTI and gas/crude on 4 months of daily settlement prints (2026-12-25, quant bell D)

**Verdict: NULL, and for the decision cell UNTESTABLE as pre-registered. No bot, nothing seated.** Pre-registration (committed before any number): `p2-daily-print-spread-2026-12-25.prereg.txt`. Data: `panel.prints` (Kalshi's own history filed 12-25), 68 paired Mon-Thu dates 2026-08-24..12-24 (2.3x the 30 days of the earlier hourly-candle studies, but daily, so the independent-episode count is still small).

## 1. Brent-WTI, literal prereg grid (s = 1e4 ln(Brent/WTI), bp; capture c, week-clustered SE)
Mine and a blind replication (own code, read only the prereg) agree to the decimal on every cell.
| k | h | n | week clusters | mean c | SE | mean - 1.28 SE |
|---|---|---|---|---|---|---|
| 1 | 1 | 17 | 6 | +0.4 | 36.1 | -45.8 |
| 1 | 3 | 3 | 3 | +138.1 | 133.3 | -32.4 |
| 1.5 | 1 | 8 | 4 | +27.8 | 37.4 | -20.0 |
| 1.5 | 3 | 2 | 2 | +209.0 | 180.1 | -21.5 |
| 2 | 1 | 4 | 2 | +45.8 | 64.8 | -37.0 |
| **2** | **3** | **2** | **2** | **+209.0** | **180.1** | **-21.5** |
All h=5 cells are empty. Decision rule (lower bound >= 30 bp, >= 8 clusters, both halves positive): FAILS on all three. AR(1) on levels: phi 0.873 (se 0.061), half-life 5.1 paired days. Slope of f on dev: h=1 -0.075 (se 0.074), h=3 -0.285 (n=11): reversion sign, not significant. Roll test: mean |ds| 94 bp on roll days vs 115 on others (ratio 0.81, bar 3x): no probe.

## 2. Why the cell is empty (a design defect of my prereg, found by both replications)
`KXBRENTD` and `KXNATGASD` have **no Friday events** (Fridays are in `KXBRENTW`/`KXNATGASW`, identical prints where both exist), so paired days are Mon-Thu and "h paired days ahead, drop if gap > 5 calendar days" keeps 100% of h=1, 22% of h=3 and 0% of h=5. Adding the Friday prints (EXPLORATORY, 85 dates): phi 0.904, half-life 6.8; k=2,h=3: n=6, 4 clusters, mean +139, lower bound -43; the grid's best lower bound anywhere is still negative. A subagent's looser-gap variants showed h=5 cells with lower bound +69 to +79 bp on 4 to 6 clusters: a lead, not evidence (not pre-registered, and the first half is stronger than the second).

## 3. Gas/crude (r = 1e4 ln(NATGASD / (WTI/5.8)); own prereg `...gas-prereg.txt`, written before computing; subagent run, not re-run by me)
Same defect: k=2,h=3 n=2, 2 clusters, mean -240 bp, lower bound -536 vs a 60 bp bar. AR(1) phi 0.944, half-life 12.1 days (unit root not rejected). Daily sd of r is 460 bp against a 48-148 bp wall; roll test ratio 0.69, signs mixed. NULL, untestable at h=3/5.

## 4. Data findings other desks should know (audit subagent; mine unverified except where marked)
- The daily Brent/gas prints are 1-minute candle closes at 17:00 ET; WTI is a settle at 14:30 ET. The 2.5 h stamp gap puts timing noise in any Brent-WTI daily spread: the spread has daily |ds| of 100-115 bp, over twice the taker wall.
- **KXWTI daily event ids for 12-18 and 12-21..12-24 end in `18` and carry `close` 23:30Z; before that they were `14` / 18:30-19:30Z.** The prints equal the weekly (14:30 ET) prints, so the value is still the 14:30 settle, but `close` is four hours late. Anything that times a WTI daily rung off `close` (P1) is affected; reported, not mine to fix.
- 11-03 has two KXWTI keys (`26NOV03`, `26NOV0314`) with the same print 96.09: dedupe by date.
- Basis, print minus perp: WTI +0.35 USD (std 0.27) at 19:30Z, Brent -0.31 (std 0.47) at 22:00Z over 11-26..12-17; 12-21..12-23 Brent -0.4 to -0.65.
- Roll steps: no relative Brent-WTI step on expiry/roll days (2 of 19 flagged steps fall on a roll day, 1.8 expected). The Sep 15-17 spread went to -2.75 USD, then +2.17: a timing artefact more than a market move.

## 5. What would be needed
A new pre-registration with trading-day horizons that bridge weekends (use the weekly series for Fridays) and, ideally, intraday perp data aligned to one clock. Do not run it before the 12-31/01-02 roll window adds data. Candidates stay as in the dated calendar in `pods/P2/NOTES.md`.

Files: `.prereg.txt`, `.blind-replication.py`, `.gas-ratio.py`, `.gas-prereg.txt` (scripts run with `python3 -I`; they read `data/` only).
