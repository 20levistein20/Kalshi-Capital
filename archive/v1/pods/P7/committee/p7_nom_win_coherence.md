# Committee memo: p7_nom_win_coherence (EVENTS-002 rules parsing, "Nominee-winner coherence")

Gate: SHIP, hash d974119108f3616f (matches), clock fast. Smoke, replay and churn: 0 fills; warning "never traded". The 23:08Z book produced 0 pairs.

## Bull
- **An exact identity.** Only a nominee can win, so YES nominee + NO winner pays at least $1 in every outcome (:8-11).
- **The rules regexes match live text.**
  - KXGGNOM-DIR26-DVIL: "If Denis Villeneuve is on the list of nominees for Best Director at the 84th Golden Globe Awards, then ..."
  - KXGGWINNER-DIR27-DVIL: "If Denis Villeneuve wins a Golden Globe for Best Director at the 84th Golden Globe Awards, then ..."
  - Both parse to the same (name, award) key (:28-31, :87-99), and ambiguous keys are never paired (:98).
  - All 54 listed series exist on GET /series.
- **The lock is tested properly.**
  - At the final size, with both taker fees (:150-162).
  - Position-cap pre-check (:163-166).
  - One-sided flatten (:121-123).
  - No entry into a leg 10c against us (:130).
- **The window is open now.** KXGGNOM expects expiration Dec 9 15:00Z (nominations Dec 7), inside max_days 14 (:67, :138-140).

What would have to be true: winner books go stale against nominee books by more than the fees. How fast: any pair locks within a week of the nominations, and the thesis asks for 5 pairs by 2027-03-15.

## Bear
1. **The engine cannot see these markets.**
   - They are reachable only through P7 and P8's award prefixes (config/fund.json:187), and those get 0 of the 180-series budget (:213): P4 and P6 prefixes take 175 and P2 the last 5.
   - Discovery (the top 400 by vol24 ≥ 150) brings 14 award markets. One is a nominee, KXOSCARNOMPIC-27-POS, with no winner partner. No KXGGNOM or KXGGWINNER market appears.
2. **The idle rule.** A taker with nothing resting retires after 5 days without a fill, long before :47's test. The Oscar nominee window (exp Jan 21) opens only on Jan 7.
3. **Must-fix exit (:117-119).** When the nominee settles NO, the NO-winner leg is sold at whatever bid shows. The lock assumed $1 from that leg, so a 0.95 bid realises less than cost, which is the thesis's own hard stop. Fix: after a NO nominee result, sell only at a limit at least the pair's cost per contract; otherwise hold to settlement.
4. **Rarity.** It needs a winner YES bid above the nominee YES ask, both at 3c or more (:151). GG Director today: nominee 73/80, winner 1/3. No violation was seen.

Committee view: DO NOT SEAT — the markets it trades are outside the engine's scan (config/fund.json:187-213) and it cannot survive the idle rule; reconsider after Engineering adds the KXGGNOM/KXGGWINNER and KXOSCARNOM*/KXOSCAR* series as exact P7 series (config/fund.json:154) and the :117-119 exit is fixed, timed for the Oscar nomination window (opens Jan 7).
