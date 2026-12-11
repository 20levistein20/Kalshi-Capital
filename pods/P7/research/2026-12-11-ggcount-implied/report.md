# KXGGCOUNT vs KXGGWINNER implied value: AAS-1, ODY-3, WHN-2 (P7, for p7_deadline_ladder_maker_m1)

Researcher run 2026-12-11, 15:10:13Z to 15:12:57Z. Paper only. Public Kalshi read tools only (get_event_odds,
get_market, get_market_orderbook, search_markets). No account tools were called. No repo files were edited.
Code: `ggcount_model.py` and `ggcount_bounds.py` in this scratchpad. Raw output: `ggcount_model_out.txt` and `ggcount_bounds_out.txt`.

## Bottom line

| Strike | GGCOUNT DLP (YES bid/ask) | DLP mid | KXGGWINNER-implied (indep., normalised mids) | Diff | 2c test |
|---|---|---|---|---|---|
| KXGGCOUNT-10JAN27AAS-1 (All of a Sudden ≥1) | 0.36 / 0.46 | 0.410 | **0.360** | **−5.0c** | **FAIL** |
| KXGGCOUNT-10JAN27ODY-3 (The Odyssey ≥3) | 0.58 / 0.68 | 0.630 | **0.485** | **−14.5c** | **FAIL** |
| KXGGCOUNT-10JAN27WHN-2 (Wild Horse Nine ≥2) | 0.55 / 0.65 | 0.600 | **0.483** | **−11.7c** | **FAIL** |

- All three DLP mids sit above what the per-category winner markets imply.
- A positive within-film correlation, the obvious direction, only lowers all three implied values further (see §3).
- ODY-3 and WHN-2 still fail when every one of the film's legs is priced at its YES ask, the most favourable price a buyer could pay (0.576 and 0.563, against DLP mids of 0.63 and 0.60).
- AAS-1 crosses the DLP mid only at the all-YES-ask extreme (0.450). That happens because its legs are wide: NEL27-ALL 3/12, SCR27-ALL 2/9.
- Under the committee rule, none of the three films may be quoted.

## 1. GGCOUNT rules: what counts as a win

The film names come from the event records (`sub_title`): AAS = **All of a Sudden**, ODY = **The Odyssey**, WHN = **Wild Horse Nine**. All three are `KXGGCOUNT-10JAN27<FILM>`, series KXGGCOUNT, `mutually_exclusive: false`. Expected expiration is 2027-01-10T15:00Z and close is 2027-01-17T15:00Z.

Rule text, verbatim from `get_market KXGGCOUNT-10JAN27AAS-1`. ODY-3 and WHN-2 are identical apart from the film name and N.

> rules_primary: "If All of a Sudden has had at least 1 wins in nominated categories at the 84th Golden Globe Awards, then the market resolves to Yes."
>
> rules_secondary: "When the nominee is a project, an individual award for work on that project counts as a win for the project. Kalshi is not affiliated, associated, authorized, endorsed by, or in any way officially connected with the Golden Globes. …"

Settlement sources (event record): Deadline, Variety, The Hollywood Reporter, Billboard, Golden Globes.

How I read the rules:
- **Individual awards count.** Acting, director, screenplay, score and song awarded for work on the film each count as a win for the film ("an individual award for work on that project counts as a win for the project").
- **The unit is a category** ("wins in nominated categories"). The ladders agree with this: ODY's ladder runs to "at least 8", which is its 8 categories, although it has 9 nominations because Hathaway and Morton are both nominated in Supporting Actress. AAS and WHN each run to 5, matching their 5 categories.
- **Ties are not addressed in the GGCOUNT text.** I assume that a tie in which the film's nominee is a co-winner counts as a win. Every KXGGWINNER category also has a separate "Tie" leg. I treat that leg as not a win for the film (scheme A), which is conservative. Scheme B drops it instead. The two differ by less than 1c (§3).

## 2. Nominations and KXGGWINNER legs used

The KXGGWINNER person legs (director, acting) do not name the film, so I mapped each person to a film using the published nominee list: NPR via KUOW, "2027 Golden Globe nominations: the full list" (https://www.kuow.org/npr-news/2026-12-07/2027-golden-globe-nominations-the-full-list). Variety AU's headline independently gives The Odyssey 9 nods (https://au.variety.com/2026/film/news/golden-globes-nominations-2027-the-odyssey-beef-43338/).

- **All of a Sudden (5):** Drama Picture; Non-English Picture; Actress Drama (Virginie Efira); Supporting Actress (Tao Okamoto); Screenplay (Ryusuke Hamaguchi).
- **The Odyssey (9 nominations, 8 categories):** Drama Picture; Cinematic & Box Office; Actor Drama (Matt Damon); Supporting Actress (Anne Hathaway, Samantha Morton); Supporting Actor (John Leguizamo); Director (Christopher Nolan); Score (Ludwig Göransson); Song ("When I'm Home").
- **Wild Horse Nine (5):** Musical/Comedy Picture; Actor MC (John Malkovich); Supporting Actor (Sam Rockwell); Director (Martin McDonagh); Screenplay (Martin McDonagh).

Quotes were taken from get_event_odds between 15:10:38Z and 15:11:28Z. Mid = (YES bid + YES ask)/2. Where a leg has no YES bid I enter the bid as 0.00.

| Film | Leg ticker | YES bid | YES ask | mid | norm (A) |
|---|---|---|---|---|---|
| AAS | KXGGWINNER-DRA27-ALL | 0.02 | 0.03 | 0.0250 | 0.0246 |
| AAS | KXGGWINNER-NEL27-ALL | 0.03 | 0.12 | 0.0750 | 0.0735 |
| AAS | KXGGWINNER-DACTR27-VEIF | 0.06 | 0.08 | 0.0700 | 0.0660 |
| AAS | KXGGWINNER-SACTR27-TOKA | 0.17 | 0.23 | 0.2000 | 0.1970 |
| AAS | KXGGWINNER-SCR27-ALL | 0.02 | 0.09 | 0.0550 | 0.0550 |
| ODY | KXGGWINNER-DRA27-ODY | 0.39 | 0.40 | 0.3950 | 0.3892 |
| ODY | KXGGWINNER-BOX27-THE | 0.16 | 0.24 | 0.2000 | 0.1818 |
| ODY | KXGGWINNER-DACTO27-MDAM | 0.18 | 0.21 | 0.1950 | 0.1857 |
| ODY | KXGGWINNER-SACTR27-AHAT + -SMOR | 0.22 + 0.05 | 0.27 + 0.12 | 0.2450 + 0.0850 = 0.3300 | 0.3251 |
| ODY | KXGGWINNER-SACTO27-JLEG | 0.10 | 0.13 | 0.1150 | 0.1144 |
| ODY | KXGGWINNER-DIR27-CNOL | 0.71 | 0.72 | 0.7150 | 0.7079 |
| ODY | KXGGWINNER-SCORE27-THE | 0.52 | 0.61 | 0.5650 | 0.5594 |
| ODY | KXGGWINNER-SONG27-WHE | 0.01 | 0.06 | 0.0350 | 0.0333 |
| WHN | KXGGWINNER-COM27-WIL | 0.35 | 0.40 | 0.3750 | 0.3571 |
| WHN | KXGGWINNER-CACTO27-JMAL | 0.84 | 0.87 | 0.8550 | 0.7880 |
| WHN | KXGGWINNER-SACTO27-SROC | 0.02 | 0.07 | 0.0450 | 0.0448 |
| WHN | KXGGWINNER-DIR27-MMCD | 0.01 | 0.02 | 0.0150 | 0.0149 |
| WHN | KXGGWINNER-SCR27-WIL | 0.29 | 0.31 | 0.3000 | 0.3000 |

Hathaway and Morton are mutually exclusive in one category, so ODY's Supporting Actress leg is the sum of their two probabilities. Every other leg of each of the 13 category events, Tie included, is entered in `ggcount_model.py` so that the normaliser is computed, not assumed.

**Normalisation.** Scheme A is the primary scheme:
- Within each category event I take the mid of every leg, Tie included.
- If the mids sum to more than 1, I divide every leg by that sum. If they sum to 1 or less, I leave them unchanged.
- The Tie leg's mass is never credited to the film.

Scheme B is the same but with Tie legs dropped before normalising. Scheme C uses raw mids with no normalisation.

Sum of mids per event, Tie included: DRA27 1.015, COM27 1.050, DIR27 1.010, SCR27 1.000, DACTR27 1.060, DACTO27 1.050, CACTO27 1.085, SACTR27 1.015, SACTO27 1.005, NEL27 1.020, BOX27 1.100, SCORE27 1.010, SONG27 1.050.

## 3. Poisson-binomial results, and dependence

Independence across categories. Output of `python3 ggcount_model.py`, summarised:

| Film (k) | E[wins] (A) | P(≥k) A | P(≥k) B | P(≥k) C (raw) | DLP mid | Diff (A) |
|---|---|---|---|---|---|---|
| AAS (k=1) | 0.416 | 0.3596 | 0.3633 | 0.3659 | 0.410 | −5.04c |
| ODY (k=3) | 2.497 | 0.4848 | 0.4935 | 0.5036 | 0.630 | −14.52c |
| WHN (k=2) | 1.505 | 0.4826 | 0.4870 | 0.5234 | 0.600 | −11.74c |

Full count distributions (A):
- AAS [0.6404, 0.3067, 0.0493, 0.0035, 0.0001, 0]
- ODY [0.0303, 0.1642, 0.3207, 0.2972, 0.1444, 0.0378, 0.0052, 0.0003, 0]
- WHN [0.0898, 0.4276, 0.3760, 0.1014, 0.0052, 0.0001]

**Direction of dependence.** One film's wins are positively correlated on the night: a picture win goes with director, screenplay and acting wins. I modelled this in two ways that both keep every category marginal exactly.

The first is a mixture. With weight w the night is "comonotone": one latent draw decides every category, so a film that wins a less likely category also wins every more likely one. With weight 1 − w the categories are independent. The second is a one-factor Gaussian copula with equicorrelation ρ. **w and ρ are assumptions. I have no data to estimate them.**

| Film | indep | w=0.10 | w=0.25 | w=0.50 | w=1 (comonotone) | ρ=0.1 | ρ=0.2 | ρ=0.3 | ρ=0.5 |
|---|---|---|---|---|---|---|---|---|---|
| AAS ≥1 | 0.360 | 0.343 | 0.319 | 0.278 | 0.197 | 0.344 | 0.328 | 0.311 | 0.276 |
| ODY ≥3 | 0.485 | 0.475 | 0.461 | 0.437 | 0.389 | 0.476 | 0.468 | 0.460 | 0.445 |
| WHN ≥2 | 0.483 | 0.470 | 0.451 | 0.420 | 0.357 | 0.477 | 0.471 | 0.465 | 0.452 |

- For all three strikes, positive dependence lowers P(≥k), so the gap to the DLP mid widens.
- No w in [0,1] and no ρ in [0,0.95] reconciles any film with its DLP mid. The solver returned None for all three.
- Only negative dependence could close the gap, meaning the film's wins crowd each other out. That is implausible here.
- For reference, the sharp upper bound over every possible dependence structure with the scheme-A marginals is AAS 0.416, ODY 0.832 and WHN 0.717.

**Spread sensitivity.** These are independent calculations with the film's legs priced at their YES bids and at their YES asks (`ggcount_bounds.py`):

| Film | @YES bids | @YES asks | DLP mid |
|---|---|---|---|
| AAS ≥1 | 0.273 (−13.7c) | 0.450 (+4.0c) | 0.410 |
| ODY ≥3 | 0.428 (−20.2c) | 0.576 (−5.4c) | 0.630 |
| WHN ≥2 | 0.482 (−11.8c) | 0.563 (−3.7c) | 0.600 |

- ODY-3's DLP **YES bid** (0.58) is above the all-asks implied value (0.576). WHN-2's DLP YES bid (0.55) is about 1c below its all-asks value (0.563).
- This is not a replicating arbitrage: the count is not a linear function of the legs. Still, it places both DLP books at the rich end of anything the winner markets support.

## 4. GGCOUNT orderbook snapshots

Data is from get_market_orderbook. The implied YES ask is 1 − best NO bid. Each side returned up to 10 levels with `more_available: true`; top of book agrees with get_event_odds and get_market.

| Strike | Start (15:10:17–15:10:26Z) | End (15:12:55–15:12:57Z) | Next resting interest behind the DLP | Inside the DLP spread? |
|---|---|---|---|---|
| AAS-1 | YES 0.36 ×200 / NO 0.54 ×200 → 0.36/0.46 | identical | YES 0.35 ×5, 0.11 ×13; NO 0.28 ×7, 0.27 ×53, 0.26 ×274 | **No** |
| ODY-3 | YES 0.58 ×200 / NO 0.32 ×200 → 0.58/0.68 | identical | YES 0.19 ×37, 0.18 ×54, 0.16 ×392; NO 0.16 ×34, 0.15 ×47 | **No** |
| WHN-2 | YES 0.55 ×200 / NO 0.35 ×200 → 0.55/0.65 | identical | YES 0.13 ×47, 0.12 ×100; NO 0.17 ×51, 0.16 ×44 | **No** |

Changes since the poll log:
- ODY-3's YES 0.26 and WHN-2's YES 0.20 resting orders are gone. The next YES bids are now 0.19 and 0.13.
- AAS-1 has a new NO 0.28 ×7.
- WHN-2 shows volume_24h 38.10 and open interest 38.10 (get_event_odds), so something printed there in the last 24 h. The yes_bid/no_bid fields alone cannot tell me which side.

The start and end snapshots are only about 2.7 minutes apart. This is not the ≥1 h, ≤5-minute series that the P6-08 rule asks for.

## 5. Verdict per film

- **AAS-1: implied 0.360 vs DLP mid 0.410, −5.0c. FAIL.** Robustness: B −4.7c, C −4.4c, w=0.25 −9.1c. It passes only when every leg is priced at its YES ask (+4.0c). The legs are wide (NEL27-ALL 3/12, SCR27-ALL 2/9, TOKA 17/23), so this is the least certain of the three, but the point estimate is 2.5× the threshold.
- **ODY-3: implied 0.485 vs 0.630, −14.5c. FAIL.** It fails under every scheme, every dependence assumption and even all-asks (−5.4c).
- **WHN-2: implied 0.483 vs 0.600, −11.7c. FAIL.** It fails under every scheme, every dependence assumption and all-asks (−3.7c).

Implications for the PM:
- **The committee's condition is not met for any of the three films**, so under the memo none of them may be quoted.
- The bot's fair is the DLP mid, and these ladders are already monotone, so its isotonic fair equals the mid. Its YES bids, for example ODY-3 at 0.60 on the 20:54Z frame, would sit roughly 10–15c above the cross-market value. That is exactly the cross-book adverse selection in bear 1.
- Memo bull point 3 says P7-05 found all 10 GGCOUNT legs "consistent" with KXGGWINNER (decisions.jsonl:15). I did not read that file. Today's numbers contradict it for these three strikes, so the method or timestamp of that check should be reconciled.

## Caveats

- The KXGGWINNER legs are a 50-second snapshot. Several are wide or have no YES bid (mid then = ask/2): SONG27-WHE, NEL27-ALL, SCR27-ALL, SACTR27-SMOR and the BOX27 longshots. Legs below 3c barely affect the totals.
- The person-to-film mapping comes from one press list (NPR/KUOW), not from the Kalshi records. It agrees with every leg name and with the ladder lengths (8/5/5).
- The independence and copula results are model outputs. The bounds table is the model-light check.
