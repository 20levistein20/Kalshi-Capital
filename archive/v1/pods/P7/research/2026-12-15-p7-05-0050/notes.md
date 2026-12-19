# P7-05 forecast refresh, 2026-12-15 ~00:50Z

## Headline
- **Academy shortlists are NOT out at 00:50Z.** The shortlists are due Tue Dec 15 (US time). The Academy has not announced a release time (Nacionale, Dec 14 07:35Z).
  - Confirmed categories: International 15, Documentary 15, Cinematography 20.
  - The POS shortlist question is still open. The POS Oscar-International-nom leg trades at .89/.94 (last .95), consistent with inclusion being priced in.
- **Two critics groups are new to the model.** Both were published Dec 14, before the 22:15Z refresh, but were not in it.
  - **Seattle FCS** (NextBestPicture, 17:09Z):
    - Picture, Documentary and Editing: You Can See Everything.
    - Director: Nolan (The Odyssey).
    - International: All of a Sudden, over nominees LBN and POS.
  - **NYFCO** (Awards Watch, 17:38Z):
    - Best Film and Documentary: YCSE.
    - Director: Nolan, with **Lee Chang-dong among the Director nominees**. The 12-14 note said Lee had no Director nomination anywhere; this corrects it.
    - International and Screenplay: Possible Love.
    - LBN won nothing.
- **Awards Watch tally:** still the stored copy of Dec 14 05:55Z, unchanged. It does not yet include SFCS or NYFCO.
- **Unexplained moves:**
  - KXOSCARNOMDIR-27-LEE went from .37/.45 at 22:12Z to .48/.57. The .54x200 and .55x14 NO bids were lifted, and a 1,751-lot YES bid now sits at .46. Vol24 went 311 -> 509 and OI 3955 -> 4204.
  - The LAB 4,200-lot .69 bid wall is unchanged.
  - I found no news for either move.
- **New markets: none.**
  - KXOSCARNOMINTERFILM-27-POS (.89/.94) is above band.
  - DRA27-BOL is the same subject as LAB.
  - Hamaguchi (KXOSCARNOMDIR-27-RYU, .25/.26) is in band, but it fails the progress filter like LEE: the event was already live on Dec 1 per the beat file, and its open time is not visible. It sits in the same 5-slot event, and I have no sourced RC for it. I skipped it.

## KXGGWINNER-NEL27-LAB: p 0.63, conf 0.25 (12-14: .63 c.25)
- **Book (00:49:58Z): unchanged since 22:12Z.**
  - YES bids .69x4200.88, .63x27.93, .62x200, .58x37, .57x60.
  - NO bids .29x27.68, .28x200 (YES ask .71x27.68).
  - Last .69, vol24 854, OI 2464.
- **Field:** POS .15/.24 (vol24 0); ALL, FJO, MIN and FAT .01/.06-.08; TIE -/.03.
- **DRA27-BOL:** .52/.54 (mid .53), vol24 1871, OI 13.9k.
- **Facts:**
  - SFCS International went to ALL, and NYFCO International to POS.
  - LBN has still not won an International prize anywhere. Critics International tally: POS 5, ALL 4, LBN 0.
- **Model:** b goes .36 -> .35. .53 x .875 + .47 x .35 = .628, so p stays .63.
- **Trade:** fair NO .37 vs NO ask .31 is ~4.5c after fee, but at conf .25 the forecast is exit-only, and the bot is flat.

## KXGGWINNER-BOX27-YOU: p 0.51, conf 0.25 (12-14: .50 c.25)
- **Book (00:49:58Z):**
  - YES bids .54x7, .53x211, .30x80.
  - NO bids .39x5, .37x200 (YES ask .61x5 / .63x200).
  - Last .53, vol24 269, OI 720.
- **Facts:**
  - SFCS gave YCSE Picture, Documentary and Editing. NYFCO gave it Best Film and Documentary.
  - Picture tally 6 -> 8.
  - The Odyssey won Director at both and had the most NYFCO wins.
- **Model:** +0.08 logit (weaker groups) gives ~.52, shaded to .51 for the yes-lean.
- **Trade:** mid .575 vs .51 is inside the spread, so no entry.

## KXOSCARNOMDIR-27-LEE: p 0.32, conf 0.25, hold fair (12-14: .30 c.25)
- **Book (00:49:58Z, re-pulled 00:51Z, unchanged):**
  - YES bids .48x19, .47x161.26, .46x1751.43, .36x11.2, .33x100.
  - NO bids .43x47, .33x5.45 (YES ask .57x47).
  - Last .46, vol24 509, OI 4204. Mid .525 (12-14: .41).
- **Context:** Hamaguchi .25/.26, McDonagh .43/.48, Fielder .75/.78, Inarritu .18/.23.
- **Facts:**
  - NYFCO Director nomination for Lee (lost to Nolan). This is his first Director nomination found this season.
  - SFCS has no Director nomination for Lee.
  - POS won NYFCO International and Screenplay.
  - The shortlists are pending; they do not cover Director.
- **Model:** .30, +0.1 logit for one weak-group nomination, gives .32.
- **Market gap:** the market is 20c above me with no citable reason, and my RC is memory-based. I keep conf .25 and flag the gap to the PM.
- **Position:** fair NO .68 > NO bid .43, so keep the 15 NO.
- **Watch the Dec 15 shortlist.** POS omitted would be a strong negative for LEE. POS included is mostly priced already.

## URLs
| URL | Result |
|---|---|
| https://nextbestpicture.com/the-2026-seattle-film-critics-society-sfcs-winners/ | OPENED (stored copy 17:23Z Dec 14; published 17:09Z). SFCS winners. Cited. |
| https://awardswatch.com/2026-new-york-film-critics-online-nyfco-awards-the-odyssey-wins-the-most-you-can-see-everything-named-best-film/ | OPENED (stored copy 19:05Z Dec 14; published 17:38Z). NYFCO winners; Lee Director nominee. Cited. |
| https://awardswatch.com/whos-won-what-the-2026-2027-critics-awards-leaders/ | OPENED (stored copy 09:50Z Dec 14; modified 05:55Z). Tally unchanged. Cited. |
| https://www.nacionale.com/en/articles/when-are-oscar-shortlists-2027-announced-99th-oscars-categories-time | OPENED (stored copy 12:28Z Dec 14). Shortlists Dec 15, no time, no results. Cited (LEE). |
| https://asianews.network/accolades-are-piling-up-for-south-koreas-possible-love-is-an-oscar-possible/ | OPENED. Korea Herald Dec 7 reprint, background only. Not cited. |
| https://mbiz.heraldcorp.com/article/10966825 | OPENED. Dec 11 CFCA International for POS (already in model). Not cited. |
| https://mbiz.heraldcorp.com/article/10964970 | OPENED. Dec 10 AAFCA International for POS (already in model). Not cited. |
| https://enews.imbc.com/News/ViewAmp/518842 | OPENED. Sept 21 press conference, irrelevant. Not cited. |
| https://www.articulo14.es/temas/la-bola-negra/ | OPENED. Tag page; no LBN item dated Dec 13-15. Not cited. |
| https://variety.com/2026/film/news/oscars-shortlist-predictions-2027-odyssey-la-bola-negra-1236974028/ | FAILED (client_error via tollbit redirect). Not cited. |

Not reopened this session, so not cited: the 12-14 SFBAFCC sources (Awards Watch, NBP, Wikipedia), italymeetshollywood, the Awards Watch eligibility page and KUOW. Their facts carry over from the 12-13 and 12-14 notes.

Searches (6):
- Academy shortlists International 99th Dec 15
- Lee Chang-dong Possible Love Oscar Dec 2026
- critics winners Dec 14 POS/LBN/YCSE
- 가능한 사랑 이창동 감독상
- Oscar shortlists announced 99th
- La Bola Negra Globos de Oro noticias Dec 14

Kalshi (public reads only):
- get_market and get_market_orderbook on LAB, BOX-YOU and LEE (00:49:58Z), plus a second LEE orderbook read (00:51Z).
- get_market on DRA27-BOL, NOMINTERFILM-27-POS, NOMDIR-27-RYU and -MAR.
- get_event_odds on NOMDIR-27 (page 1; the page-2 cursor was rejected) and NEL27.
