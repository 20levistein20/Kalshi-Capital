# P2 Brent-WTI mean anchor: 7-day vs 14-day vs blended (2026-12-21)

Desk P2 quant research, answering request 3 of `pods/P2/desk/2026-12-21.md`. Read-only on the repo: nothing under `data/`, `engine/`, `fund/`, `config/`, `scripts/`, `tests/`, `strategies/` or another desk was touched, no orders, no Kalshi tool of any kind was called, nothing committed. Every number below is printed by `research/notes/p2_anchor_replay.py`; raw output is `p2_anchor_replay_strict.out.txt` and `p2_anchor_replay_expanding.out.txt` (same directory, run as `python3 research/notes/p2_anchor_replay.py strict|expanding`).

## 0. Headline numbers

- **No evidence of edge, and not enough data to say either way.** On the full cache the 7-day anchor (the parent's) produces **18 hours with |z7| >= 2, all inside ONE episode (12-09 17:00Z to 12-10 13:00Z)**, 2 state-machine entries, both passing the cost gate, **both net-negative at 1, 6 and 24 h** (net -33 to -66 bps against a 58 bps round trip). The 14-day anchor produced **0** hours at |z14| >= 2 (max 1.98); the blended anchor **4** hours and 1 entry. Effective independent sample: **1 episode** (z7), 1 (blend), 0 (z14).
- **(a) Sign disagreement: 0 hours.** In no hour did z7 and z14 have opposite signs at |z| >= 2, or even at |z| >= 1 for both (0 of 280 hours; also 0 at 1.5). What differs is **magnitude**: in the 18 hours where |z7| >= 2, |z14| was only 0.45 to 0.89, and |z7| exceeded 2 by mean 0.52 / median 0.41 / max 1.26, while z14 never exceeded 2 at all.
- **The anchors differ, though.** The 7-day and 14-day fitted means differ by a median 0.37 $/bbl (strict set; 0.28 on the expanding set), max 0.57; they differ by more than one 7-day sd in **31.2%** (strict) / **26.4%** (expanding) of hours, never by more than 2 sd.
- **(c) The binding constraint is `z_in`, not the cost gate.** For z7, all 17 hours with |z| in [2,4) and a valid half-life pass the cost gate (17 of 17). The gate only demands a larger |z| than 2.0 in 11.1% of hours (those with a 7-day sd below about 0.32 $/bbl); the median |z| the gate requires is 1.44 for z7 and 1.21 for z14. The desk's worry that the margin test "will refuse most entries on the 7-day fit" is not supported by this sample.
- **Blended anchor vs 7-day on false entries: no usable evidence.** Blend triggers 1 entry where z7 triggers 2 (one common timestamp), and that one blend entry fails the cost gate by a hair (62 vs 64 bps). All entries of both variants lost net, so "fewer entries" removed nothing that won. One episode cannot separate the variants.

## 1. Data and method (what was actually computed)

**Series.** `data/cache/perp_candles.json`, hourly rows `[ts, o, h, l, c, v]`, `ts` = END of the period (so the close stamped T is known at T). Underlying = close / cs, cs 0.01 for both Brent (`KXBRENTFUTURE`) and WTI (`KXWTIFUTURE`). The cache now holds 449 Brent and 451 WTI candles, **11-23 00:00Z to 12-21 00:00Z** (not 11-20 as in the brief, and not the 470 joint bars of the 12-20 note): **449 joint bars**. Spread s = Brent - WTI in $/bbl; mean 7.77, range 6.70-9.10; leg mid price mean 85.4 $/bbl (78.8-91.7).

**Bad prints: MAD step filter** (not a hard-coded exclusion). Steps ds = s[t+1]-s[t]: median 0.000, MAD 0.100, so 6 x MAD = 0.60. Four steps exceed it (0.9% of 448). A "spike bar" is a flagged step immediately followed by a flagged step of opposite sign: exactly one, **11-24 22:00Z** (spread 7.82 before, -1.52 at, 7.13 after; steps -9.34 then +8.65). That is the known bad Brent print; it was dropped (448 joint bars remain). The other two flagged steps (12-01 09:00 -0.77, 12-08 09:00 -0.60) are single moves, not spikes, and were kept. Closed-book hours: the hourly candles have no rows for the weekend (4 steps of 24 h or more) and nothing else looked stale; the candles carry no book spread, so I did not apply the bot's 50 bps bar-spread filter. I did not test any other bad-print rule.

**Windows.** For each bar t the fit window is the last W joint bars **before** t plus the bar t itself (W+1 points, as the parent does with `n` history bars + `s_now`); a signal at t uses closes up to t only. W7 = 168, W14 = 336. **These are bar counts, as in the parent, and the weekend gap is one step, so the "7-day" window spans a median 9.6 calendar days (9.4-11.7) and the "14-day" window 21.0 days (18.8-21.1).** The first bar with 168 prior bars is 12-02 14:00Z (280 bars to 12-21 00:00Z); the first with 336 prior bars is 12-14 02:00Z (112 bars).

**Fit.** The parent's `fit_` (OLS ds = a + b s; phi = 1+b; mu = -a/b; stationary sd = sqrt(rv/(1-phi^2)); validity: b < 0, 0 < phi < 1, t <= -1.5, |mu - window mean| <= 2 x window sd), copied. Half-life is in hourly bars (= hours); the parent's bounds of 4 to 240 half-hour bars become **2 to 120 h** (fixed before looking, never varied). z7 = (s - mu7)/sd7; z14 = (s - mu14)/sd14; **blend = (s - (mu7+mu14)/2)/sd7**.

**Two windowing modes** (disclosed: the first run was strict only; it had zero entries, so I added the second because z14 needs 336 prior bars and the cache only has 112 such hours):
- *strict*: z14 only where 336 prior bars exist. Common set 112 bars (12-14 02:00Z to 12-21 00:00Z). z7 on that set is the same z7.
- *expanding*: for bars with 168 to 335 prior bars the "14-day" window is every bar available (z14 equals z7's window at the very first bar and diverges as history grows). Common set 280 bars (12-02 14:00Z to 12-21 00:00Z). This is a deviation from "trailing 336 h" and should be read as "z14 on all history so far (up to 336 bars)". z7 itself is unchanged between modes and is available on all 280 bars.

**Entry rule (ungated by cost, for (b)).** State machine with the parent's rules: flat, valid fit with half-life inside the bounds, |z| in [2,4), no entry Friday from 16:00Z, 8 h cooldown after a non-take-profit exit; exits at z crossing -0.3 (take profit), |z| > 4 against, 3 half-lives (time stop), or Friday 20:00Z. Entry and exit at the bar's mid close (no slippage); all costs enter through the flat 58 bps.

**Cost.** 12 bps taker fee per fill, 5 bps quoted full spread per leg, round trip per leg = 2 x 12 + 5 = 29 bps, two legs = **58 bps of notional** (the parent's `ctx.perp_cost_bps` sum). In $/bbl of spread: **0.493 at a leg price of 85 (0.496 at the sample mean 85.4)**; the parent gate (gain >= 1.1 x cost) needs 63.8 bps = **0.542 $/bbl**. Per entry, gross = signed spread change / mean leg price x 1e4 bps; net = gross - 58.

**Forward change** = s(t+h) - s(t) at the exact timestamp t+h (1, 6, 24 h), signed in the reversion direction (the sign opposite to z). If no bar exists at t+h (weekend, daily gap) it is missing, not interpolated.

## 2. (a) Do z7 and z14 disagree about an |z| >= 2 entry?

| | strict (112 bars) | expanding (280 bars) |
|---|---|---|
| hours with |z7| >= 2 or |z14| >= 2 | 0 | 18 |
| both >= 2, same sign | 0 | 0 |
| both >= 2, opposite sign | 0 | 0 |
| only z7 >= 2 | 0 | 18 |
| only z14 >= 2 | 0 | 0 |
| hours |zblend| >= 2 | 0 | 4 |
| opposite signs, both |z| >= 1 | 0 | 0 |
| hours with |z7 - z14| > 1 | 21 of 112 | 57 of 280 |
| max |z7| / |z14| / |zblend| | 1.95 / 1.98 / 1.92 | 3.26 / 1.98 / 2.53 |
| median \|mu7 - mu14\| ($/bbl) | 0.374 | 0.282 |
| hours \|mu7 - mu14\| > 1 sd7 | 31.2% | 26.4% |

Excess of |z| over 2 (expanding set): z7 n=18, mean 0.52, median 0.41, p90 1.14, max 1.26; z14 n=0; blend n=4, mean 0.43, median 0.47, max 0.53.

The 18 hours (all 12-09 17:00Z to 12-10 13:00Z; the printed list is in the expanding `.out.txt`): s 7.46 to 7.73, mu7 8.31 to 8.41, sd7 0.26 to 0.35, mu14 7.97 to 8.00, sd14 0.58 to 0.59, z7 -2.08 to -3.26, z14 -0.45 to -0.89. The same ~0.7 $/bbl dip below the mean read as 2.1 to 3.3 sd on the 7-day fit (sd7 0.26-0.35; the sample's sd7 has p10 0.305, median 0.466, p90 0.596) and as 0.5 to 0.9 sd on the 14-day fit. The 7-day half-life in these hours was 1.8 to 4.0 h (hour 17:00 at 1.8 h is below the 2 h bound, hence 17 not 18 valid signal hours).

So the disagreement is about **whether an entry exists at all, not which way**. The single dip that z7 flagged is, relative to the 14-day mean, ordinary noise.

## 3. (b) Entries and forward moves (per entry)

Entries by variant (expanding mode; strict mode has none): z7 2, z14 0, blend 1.

| variant | entry (bar end Z) | side | z | s | anchor mu | sd | fwd 1h | fwd 6h | fwd 24h | gross bps 1/6/24 | net bps 1/6/24 | parent gate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| z7 | 12-09 18:00 | long spread | -2.99 | 7.59 | 8.40 | 0.27 | -0.06 | +0.13 | +0.21 | -7 / +15 / +25 | -65 / -43 / -33 | PASS |
| z7 | 12-10 11:00 | long spread | -2.08 | 7.63 | 8.33 | 0.34 | -0.02 | +0.14 | -0.07 | -2 / +16 / -8 | -60 / -42 / -66 | PASS |
| blend | 12-09 18:00 | long spread | -2.25 | 7.59 | 8.20 | 0.27 | -0.06 | +0.13 | +0.21 | -7 / +15 / +25 | -65 / -43 / -33 | fail (62 < 64 bps) |
| z14 | none | | | | | | | | | | | |

Forward changes are in $/bbl of spread, reversion-signed; cost is 0.50 $/bbl at the entry leg price 85.4. Means over the two z7 entries: 1 h gross -4.7 / net -62.7 bps; 6 h gross +15.8 / net -42.2; 24 h gross +8.2 / net -49.8. Net > 0 in 0 of 2 at every horizon. The 6-hour forward move (+0.13 to +0.14 $/bbl) recovers about a quarter of the 0.50 $/bbl cost.

Simulated round trips with the parent's exit rules (secondary look): z7 12-09 18:00 to 12-10 01:00, time stop after 7.0 h, gross +10.5 / net -47.5 bps; z7 12-10 11:00 to 12-10 22:00, time stop after 11.0 h, gross +41.0 / net -17.0 bps; blend 12-09 18:00, same trade as the first, net -47.5. Take-profit exits: 0 of 3. The 12-10 11:00 trade is the same one the 12-20 replay already counted as a loser (long at z -2.08 against a fitted mean of 8.33), so this is **not independent confirmation**: both notes see the same single episode.

False entries (net <= 0 forward change): z7 2 of 2 at 1, 6 and 24 h (gross <= 0: 2/2 at 1 h, 0/2 at 6 h, 1/2 at 24 h); blend 1 of 1 (gross <= 0 only at 1 h); z14 no entries.

Overlap: z7 and blend share 1 entry timestamp (12-09 18:00); z14 shares none.

## 4. (c) Entry gate versus z_in

The parent's gate: `(1 - 0.3/|z|) x |s - mu| >= 1.1 x 58 bps` of notional, i.e. |z| >= 0.3 + 63.8 bps x px / sd, with px the mean leg price. At px 85 and |z| = 2 the gate passes only if sd >= **0.319 $/bbl** (0.321 at px 85.4).

| anchor (expanding, 280 hours) | hours \|z\| >= 2 | in [2,4) and half-life ok | of those, pass the cost gate | median / p10 / p90 required \|z\| | hours where the gate needs \|z\| > 2 | median sd ($/bbl) |
|---|---|---|---|---|---|---|
| z7 | 18 | 17 | **17** | 1.44 / 1.22 / 2.07 | 11.1% | 0.466 (p10 0.305, p90 0.596) |
| z14 | 0 | 0 | 0 | 1.21 / 1.17 / 1.25 | 0.0% | 0.595 (0.555-0.635) |
| blend | 4 | 4 | **3** | same as z7 (sd from 7-day fit) | 11.1% | 0.466 |

On the 112-hour strict set the required |z| medians are 1.41 (z7, blend) and 1.21 (z14), and no hour needs more than 2.0 for z14 (max 1.27) or more than 1.99 for z7. Nothing was ever "never fillable" (required |z| >= 4 in 0% of hours).

Reading: the cost gate is binding only when the 7-day sd is below about 0.32 $/bbl, and in that situation z is large anyway (the 12-09 hours had sd 0.27 to 0.29 and |z| 2.6 to 3.3 against a required |z| of about 2.3 by my arithmetic from the formula above). For the 14-day anchor the gate would let |z| = 1.2 through, so `z_in` = 2 is the constraint that stops z14 (max 1.98, sd 0.55-0.64 so a 2-sd entry means a 1.1 to 1.3 $/bbl dislocation, never seen). The blend's one gate failure was marginal (gain 62 bps vs 64 needed).

## 5. Effective sample size

Entries cluster in episodes (distinct episodes separated by >= 24 h between signal hours): **z7: 17 signal hours, 1 episode (12-09 18:00 to 12-10 13:00); its 2 entries fall in that one episode. Blend: 4 signal hours, 1 episode (12-09 18:00 to 21:00), 1 entry. z14: 0.** The gate-passing hours form the same single episode for z7 (17 hours) and blend (3 hours, 12-09 19:00 to 21:00). The evaluable window for z7 is 12-02 14:00Z to 12-21 00:00Z, roughly 18 calendar days (my arithmetic from the printed dates); the spread's weekly mean was 7.28 / 8.43 / 8.06 / 7.28 across W48-W51 (printed in the output), so the episode sits right after the high-mean week W49, which is exactly the drift-anchor situation the trader described.

## 6. Conclusions

1. **Is there any evidence of edge?** No. One episode, two z7 entries, all net-negative at every horizon; the gross reversion at 6 h (+0.13 to +0.14 $/bbl) is about a quarter of the 0.50 $/bbl cost. This agrees with the 12-20 replay and cannot be distinguished from it (same episode).
2. **Is the sample big enough?** No. 1 independent episode (z7), 1 (blend), 0 (z14). Nothing here supports a claim about the anchor in either direction, and 1 episode in about 18 days says a ranking of anchors needs a far longer history than the 30-day cache.
3. **Is blended better than 7-day on false entries?** Not demonstrable. It fired 1 entry instead of 2 and would have failed the cost gate, but every entry in the sample was false, so a variant that refuses entries looks "better" by construction. The blend keeps the 7-day sd, so it halves the mean gap but not the narrowness of sd7; at the 12-09 peak it moved z from -2.99 to -2.25, still above 2. The 14-day anchor refused the episode entirely (max |z14| 0.89 in those hours), which says it would have avoided both losers, but it would equally have refused any true dislocation: no winner exists in the sample to test that against.
4. **Entry gate vs z_in.** `z_in` binds, not the cost gate; widening `z_in` is the wrong lever on this evidence (the gate already demands |z| >= ~1.4 median on the 7-day fit). The more interesting number is that the 7-day sd falls to 0.26-0.35 in the hours that trigger entries, i.e. entries come from tight-sd windows following a calm week. A floor on sd (for example the gate's own break-even sd of about 0.32 $/bbl) is a hypothesis to test later, not a result.
5. **What would settle it**: more history (the 30-day cache grows by about a week of hourly bars per week), a count of distinct episodes of at least 10 to 20 before ranking anchors, and the live funnel counters (joint bars, fit validity, z, which gate rejected) requested in the desk book.

## 7. Multiple-comparison honesty: everything I looked at

- 3 anchors (z7 baseline, z14, blend) x 2 windowing modes (strict, expanding) = 6 configurations, of which exactly 2 anchor variants beyond the baseline (z14, blend) were examined. No sweep of `z_in`, `z_out`, `margin`, windows, or half-life bounds; hl bounds 2-120 h fixed before running.
- The expanding mode was added after the strict run showed zero entries. That is a post-hoc choice made because the cache is too short for strict z14; it is the only place any result exists.
- Per variant I examined: sign/magnitude agreement (6 counts), entries (state machine), forward moves at 3 horizons (gross and net), simulated exits (one per entry), cost-gate pass counts, required-|z| distribution, episode counts, false-entry counts: about 40 printed quantities across the 3 anchors, but all on **one** price episode, so the effective number of independent observations stays 1.
- Unreported alternatives: I did not try other blend weights, other windows, or other costs (58 bps only). A fit with the bar-spread filter (50 bps of mid, as the live bot uses) was not possible because hourly candles carry no spread.

## 8. Caveats

- Hourly candles are coarser than the bot's 30-minute open-book bars: half-lives here are in hours and about twice what the bot measures in bars; the fit windows hold 168 / 336 hourly bars versus the bot's 336 half-hour bars (about 7 trading days).
- Windows are counted in bars, so weekends do not widen them: "7-day" is 9.6 calendar days and "14-day" is 21.0.
- Mid-to-mid forward changes; entry at the signal bar's close; no slippage beyond the flat 5 bps spread, no funding. The 58 bps cost is an assumption the brief supplied; live quoted spreads were 1-17 bps in the trader's 12-21 read, so cost may be a little lower or higher.
- Fit validity is required for every window used; a variant is not "entering" in hours when its fit is invalid. On the strict common set the validity and half-life tests pass in all 112 hours for both anchors.
- The single episode (12-09/12-10) is also the one the 12-20 replay traded; it is not new information.

## 9. Files

- `research/notes/p2_anchor_replay.py` (script), `research/notes/p2_anchor_replay_strict.out.txt`, `research/notes/p2_anchor_replay_expanding.out.txt` (raw output, run in this session).
