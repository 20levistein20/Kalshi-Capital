# P7-05 forecast refresh, 2026-12-15 ~05:30Z

## Headline
- **The Academy shortlists are NOT out at ~05:35Z.** It is ~21:35 PT on Mon Dec 14 in Los Angeles, so the listed date (Tue Dec 15) has not started there.
  - oscars.org key dates still lists "Oscars Shortlists Announcement: Tuesday, December 15, 2026", with no time of day. The fetch returned a stored copy from Dec 14 21:42Z.
  - Wikipedia's 99th Academy Awards page (stored copy, Dec 14 03:41Z) lists no shortlists.
  - press.oscars.org/news could not be opened (the permission request timed out).
  - Three searches returned no 99th shortlist list or press release: shortlists announced, POS shortlisted, and the press.oscars.org domain.
  - OBC (Dec 14 23:33 KST) says 15 International films will be shortlisted on Dec 15 and that shortlist voting closed Dec 11. This is secondary and not checked against the Academy.
  - The POS Oscar-International-nom leg is still .89/.94 (vol24 21), so inclusion is priced in. LBN's leg has a .94 YES bid and no ask.
- **One critics group is new to the model: the Southeastern Film Critics Association (SEFCA)**, published Dec 14. FanBolt has it at 17:00Z; NextBestPicture at 19:31Z, modified 19:58Z. It came out before the 22:15Z, 00:50Z and 03:35Z refreshes but was in none of them.
  - **Foreign Language Film: La Bola Negra**, runner-up Possible Love. This is the same order as San Diego. LBN now has 2 critics International wins (SDFCS, SEFCA), against POS 5 and ALL 4.
  - **Top ten:** #1 The Odyssey, #2 You Can See Everything (FanBolt: Odyssey "by 25 points"), #3 Wild Horse Nine ... #9 Possible Love.
  - **Director:** Nolan won, Fielder/Oppenheim (YCSE) runner-up. **Lee is not named.**
  - **Documentary:** YCSE won (runner-up Once Upon a Time in Harlem). Supporting Actress: Seyfried (YCSE).
- **There are no other new Dec 14-15 critics results** for the three legs in my searches. Korean press from Dec 14 (Special Times 09:14 KST, OBC 23:33 KST) counts 12 US critics wins for Possible Love. Neither reports any Director prize for Lee beyond the LAFCA runner-up. The Boston (BSFC) Non-English win for POS was re-confirmed via FN News and was already in the model.
- **The LEE move is still unexplained. There have been no prints since 03:29Z.** Last is .57, vol24 535 -> 525 (rolling off), and OI is unchanged at 4229.58.
  - The resting book changed:
    - the .47 YES bid grew 65.92 -> 100.27;
    - the .20x44 and .19x1345 YES bids are gone;
    - .16x15, .15x45, .14x1847 and .12x500 YES bids now show;
    - the NO bids shifted down a cent at .33/.32 -> .32/.31.
  - The 1,751-lot .46 YES bid is intact.
  - I found no news and offer no explanation.
- **Book changes in LAB and BOX-YOU: re-quotes only, no prints.**
  - LAB: top unchanged (.69x4200.88 / .71x27.68). New small deep YES bids (.40x2, .33x132.9, .32x47) were not in the 03:29Z listing.
  - BOX-YOU: the .53x211 YES bid became .52x200 and the .54 bid grew 7 -> 18. The .37x200 NO bid became .38x200, so the YES ask is now .61x5 / .62x200.
- **New legs: none.**
  - The candidates fail on subject or filter: DRA27-BOL is the LAB subject; POS/BLA Intl noms are above band; RYU (.25/.26) and ALE (.18/.23) fail the progress filter, as LEE does, and have no sourced RC.
  - BOX27-THE (.15/.22) and OBS (.10/.18) are out of band.
- **Citation discipline:** `src` lists only URLs opened this session. Facts from SDFCS, NYFCO, LAFCA, CFCA, Seattle and KUOW are carried from earlier notes. They are labelled "carried, not reopened" in the whys and are not in `src`.

## KXGGWINNER-NEL27-LAB: p 0.65, conf 0.25 (03:35Z: .64 c.25)
- **Rules (re-read 05:28Z):**
  - MECNET, mutually exclusive, 6 nominees + Tie; the 84th Globes are Jan 10 (exp 2027-01-11 04:59Z).
  - YES iff LBN wins Best Motion Picture - Non-English Language. LBN is also a Drama nominee.
- **Model:** P(NEL) = P(Drama) x .875 + P(no Drama) x b.
  - DRA27-BOL is .52/.54, mid .53, last .55 (vol24 1885, OI 13.9k). ODY is .37/.38.
  - b goes .37 -> .39 (+0.08 logit) for SEFCA.
  - .53 x .875 + .47 x .39 = .647, giving .65.
- **Why only +2pts on b:** critics are not GG voters, and both LBN wins come from Southern regional groups. The larger groups went to POS (CFCA, NYFCO, BSFC) or ALL (NYFCC, SFBAFCC, WAFCA; carried). The market at mid .70 implies b ~.50.
- **Trade:** fair NO .35 vs NO ask .31 is ~2c after fee. The forecast is exit-only at conf .25, and the bot is flat, so no action.
- **Slot check:** the only published leg in the event is .65, which is <= 1.

## KXGGWINNER-BOX27-YOU: p 0.51, conf 0.25 (03:35Z: .52 c.25)
- **Rules (re-read 05:34Z):**
  - MECNET, mutually exclusive, 8 nominees + Tie; Jan 10.
  - YES iff YCSE wins Cinematic and Box Office Achievement.
- **Facts:** SEFCA gave YCSE Documentary, Supporting Actress and Director runner-up. In the group's overall ranking, The Odyssey beat YCSE for #1 by 25 points. The Odyssey is the main BOX rival, at .15/.22 with last .21.
- **Model:** -0.04 logit takes raw .53 to .52, shaded to .51 for the yes-lean. The SDFCS Picture win (+0.04) is offset by this head-to-head loss.
- **Trade:** mid .575 vs .51; the gap is inside the 7c spread. No entry (conf .25 cannot enter anyway).
- **Slot check:** .51 <= 1.

## KXOSCARNOMDIR-27-LEE: p 0.29, conf 0.25, hold fair (03:35Z: .30 c.25)
- **Rules (re-read 05:28Z):** not mutually exclusive, 5 slots; YES iff Lee is nominated for Best Director at the 99th Oscars. Exp 2027-01-21 15:00Z. The leg fails the early-lifecycle filter, so this is an exit-only hold forecast.
- **Model:** start from .296 (03:35Z). -0.04 logit for SEFCA (Director Nolan, runner-up Fielder/Oppenheim, no Lee) gives ~.288, so .29.
  - The Korean press tally of 12 wins has no Director prize. This is consistent with the base, so there is no further change.
- **Shortlist:** the shortlists do not include Director. The POS International shortlist is the read-through:
  - POS omitted -> cut LEE to ~.10-.15;
  - POS included -> no change (priced at .89/.94).
- **Position:** fair NO .71 vs NO bid .43, so keep the 15 NO. An exit needs NO p < .42, i.e. YES p > .58.
- **Slot check:** one published leg (.29) <= 5.
- **Market gap:** the market (mid .525) is ~23c above my fair. My RC is memory-based (conf .25). Every new precursor since the move has been neutral or negative for Lee.

## Book snapshots (Kalshi public reads)
- **KXGGWINNER-NEL27-LAB** (orderbook + get_market, fetched 2026-12-15T05:28:52Z):
  - YES bids: .69x4200.88, .63x27.93, .62x200, .58x37, .57x60, .55x2.56, .54x90, .40x2, .33x132.9, .32x47.
  - NO bids: .29x27.68, .28x200, .18x33, .17x19.96, .16x74, .15x64.97, .14x318, .13x37.52, .12x596, .08x93.
  - YES ask .71x27.68. Last .69, vol24 854.45, OI 2463.72.
  - Event field (05:28:52Z): POS .15/.24 last .29 (vol24 0), ALL .01/.08, MIN/FJO/FAT .01/.06, TIE -/.03.
- **KXGGWINNER-DRA27** (event odds, 05:28:52Z):
  - BOL .52/.54, last .55, vol24 1884.75, OI 13913.81.
  - ODY .37/.38 last .37 (vol24 337), POS .06/.07, ALL .02/.03, CLU -/.02, FJO -/.01, TIE -/.01.
- **KXGGWINNER-BOX27-YOU** (orderbook + get_market 05:28:47-52Z; event odds 05:34:54Z after two HTTP 429s):
  - YES bids: .54x18, .52x200, .31x49, .30x80, .25x20, .24x391, .12x500, .05x4, .04x204, .03x5000.
  - NO bids: .39x5, .38x200, .23x5, .17x11, .16x46, .15x33, .14x70, .13x205, .12x500, .05x5.
  - YES asks .61x5, .62x200. Last .53, vol24 269.27, OI 720.15.
  - Field: Odyssey (-THE) .15/.22 last .21 (vol24 5), Obsession .10/.18, Spider-Man .01/.08, Toy Story 5 / Michael .01/.06, Godzilla Minus Zero / Backrooms / Tie .01/.05.
- **KXOSCARNOMDIR-27-LEE** (orderbook + get_market, 05:28:47Z):
  - YES bids: .48x6, .47x100.27, .46x1751.43, .36x11.2, .33x100, .27x4, .16x15, .15x45, .14x1847, .12x500.
  - NO bids: .43x21.46, .32x5.45, .31x14, .27x25.6, .26x116, .25x12.15, .15x54, .14x342, .12x500, .08x2.18.
  - YES ask .57x21.46. Last .57, vol24 525.02, OI 4229.58.
  - Event page 1 (05:28:52Z): Fielder .75/.78, Inarritu .18/.23, Eisenberg .08/.12, Barker .02/.05 (vol24 1774), Leigh .03/.07. Hamaguchi (get_market 05:34:54Z): .25/.26.
- **KXOSCARNOMINTERFILM-27** (event odds page 1, 05:28:52Z):
  - POS .89/.94, last .95, vol24 20.98, OI 2632.55. BLA (La Bola Negra) .94 bid / no ask. Rose .10/.14.
  - All other page-1 legs .01/.04-.05.

## URLs
| URL | Result |
|---|---|
| https://www.oscars.org/99th-oscars-and-academy-key-dates | OPENED (stored copy Dec 14 21:42Z). Shortlists Tue Dec 15, no time; no shortlist link. Cited (LEE). |
| https://en.wikipedia.org/wiki/99th_Academy_Awards | OPENED (stored copy Dec 14 03:41Z). No shortlists listed. Not cited (stale copy). |
| https://press.oscars.org/news | FAILED (permission request timed out; not retried). |
| https://nextbestpicture.com/the-2026-southeastern-film-critics-association-sefca-winners/ | OPENED (stored copy Dec 14 21:14Z; published 19:31Z, modified 19:58Z). SEFCA winners. Cited (all three). |
| https://www.fanbolt.com/192926/2026-southeastern-film-critics-awards-winners/ | OPENED (published Dec 14 17:00Z). SEFCA winners; Odyssey over YCSE by 25 points. Cited (LAB, BOX-YOU). |
| https://en.fnnews.com/news/202612140931514628 | OPENED (stored copy; dated Dec 14 09:39 KST). BSFC Non-English to POS (already in model); Intl shortlist Dec 15, no time. Cited (LAB). |
| https://www.specialtimes.co.kr/news/articleView.html?idxno=497926 | OPENED (Dec 14 09:14 KST). 12 US critics wins for POS; no Director prize. Cited (LEE). |
| https://www.theonetv.kr/news/articleView.html?idxno=257594 | OPENED (Dec 14 23:33 KST). Win list; Lee only LAFCA Director runner-up; shortlist of 15 on Dec 15; vote closed Dec 11. Cited (LEE). |

**Searches (7):**
- 99th Oscars shortlists International Feature Film announced
- Academy announces shortlists 99th Academy Awards December 15 2026
- Oscar shortlist "Possible Love" international feature shortlisted
- press.oscars.org 99th Oscars shortlists (domains: press.oscars.org, oscars.org)
- film critics winners December 14 2026 "You Can See Everything" "La Bola Negra"
- critics association winners announced December 15 2026 Best Director Best International Film
- 이창동 가능한 사랑 감독상 12월 15일

**Kalshi (public reads only):**
- get_market_orderbook on LAB, BOX27-YOU and LEE.
- get_market on LEE, LAB, BOX27-YOU, KXOSCARNOMINTERFILM-27-POS, KXGGWINNER-DRA27-BOL and KXOSCARNOMDIR-27-RYU.
- get_event_odds on KXGGWINNER-NEL27, KXOSCARNOMDIR-27 (page 1), KXGGWINNER-DRA27 and KXOSCARNOMINTERFILM-27 (page 1).
- get_event_odds on KXGGWINNER-BOX27 (two HTTP 429s, then OK at 05:34:54Z).
