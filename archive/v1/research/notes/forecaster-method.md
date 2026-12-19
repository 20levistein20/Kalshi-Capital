# Forecaster method (P7 Events pod)

Status: v1, 2026-12-01. Written for the Opus agent that writes `forecasts/<BOT>.json`.
Scope: politics, policy and culture markets on Kalshi. Paper trading only.

The evidence below says three things. LLM forecasters are only competitive against Kalshi
prices early in a market's life and when the market is uncertain. They are weakest in
politics. In real trading, losses come mainly from being wrong on the first call, not from
doing too little research. Every rule here follows from one of those findings. Section 7
lists the sources.

---

## 1. Evidence the rules rest on

| Finding | Number | Source |
|---|---|---|
| LLMs beat the market only early in the lifecycle | Claude Opus 4.5 BSS vs market: +0.167 at Open+1, +0.059 at 25%, -0.136 at 50%, -0.165 at 75%, -0.829 at Close-1. Every model was negative at Close-1. | TimeSeek, 150 Kalshi markets, 15,000 forecasts |
| LLMs beat the market only on uncertain markets | Claude BSS by market-price tier: toss-up (\|p_m-0.5\|<=0.1) +0.301, hard (0.1-0.2) +0.074, medium -0.188, easy (>0.4) -0.692. All 10 models were negative on easy markets. | TimeSeek |
| Large disagreements only pay off on toss-ups | When Claude disagreed with the market by more than 20 points: correct side 80.9% of the time on toss-ups (n=68, BSS +0.476) and 19.8% on easy markets (n=81, BSS -0.720) | TimeSeek |
| Politics is the weakest category | Claude's politics BSS was -0.379, and every model was negative in politics. Web search helped politics for only 3 of 10 models (average ΔBSS -0.08). GPT-5.2's politics BSS fell from -0.005 to -0.484 with search. | TimeSeek |
| More searching is not better | Claude BSS by number of searches: 1-3 searches -0.811, 4-7 +0.109, 8-12 +0.007, 13+ -0.115 | TimeSeek |
| Being right on the first call is what matters in live trading | Six frontier models lost 16.0-30.8% on Kalshi over 57 days. The authors found initial prediction accuracy "highly correlated" with results. Research volume, token use and trade count showed no correlation. | Prediction Arena |
| Too many trades without accuracy speeds up losses | gemini-3-pro made 664 trades and lost 30.5%. grok-4-1-fast made 129 trades but concentrated 97% in one category and lost 30.8%. | Prediction Arena |
| Early exits lost money | Most models had negative average P&L on early exits. Models that held to settlement more often earned more per trade. | Prediction Arena |
| Averaging with the crowd beats both | Retrieval system Brier 0.179, crowd 0.149, their average 0.146. On questions where the crowd was uncertain (0.3-0.7), the system scored 0.238 vs the crowd's 0.240. | Halawi et al. 2024 |
| Averaging beats letting the model see the crowd and update | Once shown the human median, GPT-4 improved from 0.17 to 0.14 and Claude 2 from 0.22 to 0.15. A simple average of the model and the median did better still (about 0.13 and 0.14). | Schoenegger et al. 2024 |
| LLMs lean towards "yes" | Mean LLM forecast was 57.35%, but only 45% of questions resolved yes | Schoenegger et al. 2024 |
| An ensemble helps, but does not flip the sign | The best pair (Claude + Kimi-k2.5) cut pooled BSS from -0.068 to -0.041. No pair beat the market overall. | TimeSeek |
| Comparison classes work | Superforecaster rationales tagged "comparison classes" averaged Brier 0.17, vs 0.26 for the next-best tag | AI Impacts summary of GJP |
| Capping extreme forecasts helps | Capping correlated with score among winning bots (r=+0.48). Platt recalibration improved bot Brier by 0.016. | LessWrong review of 11 analyses (Metaculus AIB) |
| Bots sometimes treat open questions as already resolved | Reported failure mode: near-certain forecasts on questions that are still open | same review |
| Kalshi prices are already fairly accurate | Error falls as close approaches. Contracts under 10c lose over 60% for buyers. | Bürgi, Deng & Whelan (UCD WP25/19) |

## 2. Which markets to forecast (selection comes first)

Forecast a market only if all of the following hold, checked against the engine frame at
`asof`:

1. **Early lifecycle.** `progress = (now - open_time) / (close_time - open_time) <= 0.25`.
   Allow up to 0.50 only for a toss-up with a documented base rate. Never forecast past 0.50.
2. **Uncertain market.** The mid is between 0.25 and 0.75. That is TimeSeek's toss-up and
   hard tiers, plus a margin, because tiers there were defined on market price.
3. **No strong consensus.** Skip the market if either is true:
   - (a) mid < 0.10 or > 0.90;
   - (b) the mid has moved more than 15c toward an extreme in the last 24h on more than 5x the
     average 24h volume. This means news has already been absorbed. You are late; do not
     forecast.
4. **Near resolution is excluded.** Skip a market closing within 72h. Also skip any market whose
   `expected_expiration_time` is within 72h, even if its close is later.
5. **Rules are read and parsed.** Before forecasting, write in one line:
   - which outcome resolves YES;
   - whether the event is mutually exclusive (`mutually_exclusive` / `MECNET`);
   - whether more than one outcome can resolve YES (for example, KXTIME allows several people to
     win);
   - what happens if the event does not occur (for example, KXSTOPGAPLEN counts "no CR before
     Jan 1" as 0 days).
6. **It is in your beat.** A bot forecasts only inside its beat (see the EVENTS-00x ideas). Off-beat
   forecasts are where Prediction Arena's largest single losses came from (grok-4-20's
   $927.64 loss on an off-category bet).

When a frame has more eligible markets than your budget, rank them by:

1. lowest lifecycle progress;
2. then mid closest to 0.5;
3. then 24h volume, preferring markets with volume over empty books, because a forecast you
   cannot fill is wasted.

## 3. How to set `p`

1. **Outside view first.** Name a reference class and give its base rate with a source in
   `src`. Examples:
   - CR duration: FY1999-FY2012 had 86 CRs, median 8 days, and 60% were shorter than 14 days
     (CRS RL32614). Condition on "first CR of the fiscal year" vs "follow-on CR".
   - The designator's own history (past Words of the Year, past Persons of the Year).
   - How often a scheduled vote or deadline slips.

   If you cannot name a reference class, do not forecast.
2. **Inside view second.** Adjust the base rate using case evidence: official calendars
   (congress.gov, federalregister.gov, agency schedules), stated positions, and vote counts.
   Write the adjustment in log-odds terms in `why`, for example "base 0.30, +0.4 logit for X,
   -0.2 for Y".
3. **Search budget.** Run 4-7 searches per market. That range was the only positive band in
   TimeSeek. In politics, stop searching once you have the calendar facts and the base rate.
   Search made politics worse on average.
4. **Blend with the market.** The value you publish as `p` is your own estimate, and the engine
   or quant bot (EVENTS-003) does the market blending. Do not anchor on the market price
   before step 1 is written down. The Schoenegger result says seeing the crowd first leads
   to herding, while averaging afterwards is better.
5. **Correct the yes-lean.** Ask yourself whether you would give the NO side the same number
   if the question were phrased in reverse. LLMs lean towards yes.
6. **Clamp p** to [0.03, 0.97]. Never publish 0 or 1. One high-confidence error erases a
   season's gains.
7. **Check whether it has already happened.** If you believe the outcome is already known,
   do not forecast. Report it as a SETTLELAG candidate instead (P8 handles it). Bots treating
   open questions as resolved is a documented failure mode.

## 4. How to set `conf`

`conf` is in [0, 1]. It is your estimate of how much of your disagreement with the market
should survive. The engine uses it to scale fractional Kelly.

| Situation | conf |
|---|---|
| Base rate from a sourced reference class with n >= 20 cases, an official calendar confirms timing, toss-up market, progress <= 0.25 | 0.6-0.8 |
| Base rate from n < 20 cases, or one important fact is uncertain | 0.3-0.5 |
| Disagreement with the market comes mainly from inside-view reasoning, or the category is politics with no hard calendar anchor | <= 0.3 |
| Disagreement is over 20 points and the market is outside 0.3-0.7 | do not forecast (TimeSeek easy-tier contrarian hit rate was 19.8%) |

## 5. Hygiene (the engine enforces these; the forecaster must not work around them)

- Every forecast has `expires = asof + 6h`. After expiry the engine stops trading it. A
  refresh must be a new forecast with a new `why`, not a copy.
- Buy toward target only once per forecast. No adding to a position after an adverse move
  without a fresh forecast. No averaging down 10c without a refreshed fair value.
- There is a cap per subject. Correlated markets (the same CR, the same award) count as one
  subject.
- Prefer holding to settlement. Do not issue a forecast whose only purpose is to exit
  early. Early exits lost money on average in Prediction Arena.
- Retirement: after 30 or more resolved forecasts, a bot is retired if its Brier score is worse
  than the market's Brier at forecast time. With only 30 forecasts this test is noisy, so the
  ideas file also pre-registers a P&L kill.

## 6. `forecasts/<BOT>.json` entry template

```json
{"id": "K:KXSTOPGAPLEN-27JAN01-AL110", "p": 0.41, "conf": 0.4,
 "expires": "<asof+6h ISO>",
 "why": "RC: first FY CR durations FY1999-2012 (CRS RL32614); base 0.35; +0.1 logit: ...; mkt mid 0.48; progress 0.18",
 "src": ["https://www.everycrsreport.com/files/20120119_RL32614_2e3067abf543ee18a682f1ce4cf8119408f75758.html", "..."]}
```

The numbers in this example are illustrative. They are not a forecast.

## 7. Sources (each opened 2026-12-01)

- TimeSeek: Temporal Reliability of Agentic Forecasters (arXiv 2604.04220), https://arxiv.org/html/2604.04220.
  Gives the BSS by lifecycle, tier, category and search count quoted above.
- Prediction Arena (arXiv 2604.07355), https://arxiv.org/pdf/2604.07355. Gives the 57-day live Kalshi
  returns (-16.0% to -30.8%) and the drivers of loss.
- Halawi et al., Approaching Human-Level Forecasting with Language Models, https://arxiv.org/html/2402.18563v1.
  Gives Brier 0.179 for the system vs 0.149 for the crowd and 0.146 for their average, plus the selective-setting results.
- ForecastBench (Karger et al.), https://arxiv.org/html/2409.19839v5. Superforecasters scored 0.096 overall, the public
  0.121 and Claude-3.5-Sonnet 0.122. The best LLMs on market questions had access to the crowd forecast.
- Schoenegger et al., Wisdom of the Silicon Crowd, https://arxiv.org/html/2402.19379v6. A 12-LLM ensemble scored 0.20 vs
  the crowd's 0.19. Shows the acquiescence bias and that averaging beats updating.
- LessWrong, "AI forecasting in 2026: what 11 analyses say", https://www.lesswrong.com/posts/a82q6yd8zKpYk56cF/ai-forecasting-in-2026-what-11-analyses-say.
  Gives the capping correlation, Platt scaling result and premature-resolution failure.
- Good Judgment, Tetlock's 10 commandments, https://goodjudgment.com/philip-tetlocks-10-commandments-of-superforecasting/.
  Covers question triage, base rates and incremental updating.
- AI Impacts, Evidence on good forecasting practices from GJP, https://aiimpacts.org/evidence-on-good-forecasting-practices-from-the-good-judgment-project/.
  Gives the comparison-class Brier of 0.17 vs 0.26 and the value of frequent updating.
- Bürgi, Deng & Whelan, Makers and Takers (UCD WP2025/19), https://www.ucd.ie/economics/t4media/WP2025_19.pdf.
  Covers the favourite-longshot bias, the -31.46% taker vs -11.99% maker returns, and the politics price
  coefficient (0.022, not significant).
- CRS RL32614, Duration of Continuing Resolutions in Recent Years (2012), https://www.everycrsreport.com/files/20120119_RL32614_2e3067abf543ee18a682f1ce4cf8119408f75758.html.
  Source for the CR base rates.
