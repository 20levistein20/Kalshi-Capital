# P7-05 forecast refresh, 2026-12-15 ~03:35Z

## Headline
- **The Academy shortlists are NOT out at 03:35Z.**
  - oscars.org key dates lists "Oscars Shortlists Announcement: Tuesday, December 15, 2026". It is still Dec 14 evening in Los Angeles.
  - The page gives no time of day. The 98th shortlists press release (Dec 16, 2025) gives none either.
  - No search returned a 99th shortlist.
  - The POS Oscar-International-nom leg is .89/.94 (vol24 21), so inclusion is priced in.
- **One critics group is new to the model: San Diego FCS** (NextBestPicture, published Dec 14 21:34Z, modified 21:48Z). It came out before both earlier refreshes but was in neither.
  - **Foreign Language Film: La Bola Negra**, with Possible Love runner-up and All of a Sudden a nominee. This is LBN's first critics International win.
  - Picture, Documentary and Editing: You Can See Everything. Director runner-up: Oppenheim/Fielder (YCSE).
  - Director winner: Olivia Wilde. Nominees: Farrelly, McDonagh, Nolan. **Lee was not nominated.**
  - The Odyssey won Adapted Screenplay, Cinematography, Production Design and VFX, and was a Picture nominee.
- **The LAB .69 wall now has a plausible explanation.**
  - The PM saw LAB at .64/.70 at ~21:55Z Dec 14 (NOTES.md). The 4,200-lot .69 YES bid was up by 22:12Z.
  - SDFCS posted LBN's Foreign Language win at 21:34Z (modified 21:48Z).
  - The timing fits; it is not proven.
- **The LEE move is still unexplained.**
  - Since 00:50Z it printed .57: ~25.5 lots of the .43 NO bid were lifted, and OI rose by 25.6.
  - The .48 and .47 YES bids shrank (19 -> 6, 161 -> 66). The 1,751 .46 bid is intact.
  - The only new fact, SDFCS, is mildly negative for Lee. Korean press (Herald Dec 11, iMBC Dec 5) reports no Director prize for him.
- **New markets: none.**
  - KXOSCARNOMINTERFILM-27-POS (.89/.94) is above band and its shortlist lands within hours.
  - DRA27-BOL is the same subject as LAB.
  - KXOSCARNOMDIR-27-NAT (.75/.78) and -ALE (.18/.23) are in the LEE event (same subject) and have no sourced RC.
- **Flag for the PM:** `submit_forecast.py` truncates `why` to 400 characters. The stored 00:50Z whys lost their model and RC lines. This file puts p, model and key fact in the first ~400 characters (before " | "); the detail follows.

## KXGGWINNER-NEL27-LAB: p 0.64, conf 0.25 (00:50Z: .63 c.25)
- **Book (03:29:01Z): unchanged since 22:12Z.**
  - YES bids .69x4200.88, .63x27.93, .62x200, .58x37, .57x60, .55x2.56, .54x90.
  - NO bids .29x27.68, .28x200 (YES ask .71x27.68).
  - Last .69, vol24 854, OI 2464.
- **Field:** POS .15/.24 (vol24 0), ALL .01/.08, FJO/MIN/FAT .01/.06, TIE -/.03.
- **DRA27-BOL:** .52/.54 (mid .53), last .55, vol24 1864, OI 13.9k.
- **Progress:** ~0.20.
- **Facts:**
  - SDFCS Foreign Language went to LBN over POS. LBN's critics International tally goes 0 -> 1, against POS 5 and ALL 4.
  - CFCA International went to POS over LBN (Herald, Dec 11). NYFCO went to POS. LAFCA went to La Gradiva.
- **Model:** b .35 -> .37 (+0.08 logit). .53 x .875 + .47 x .37 = .638, giving .64. The market at mid .70 implies b ~.50.
- **Trade:** fair NO .36 vs NO ask .31 is ~3.5c after fee. At conf .25 the forecast is exit-only, and the bot is flat on LAB, so no action.

## KXGGWINNER-BOX27-YOU: p 0.52, conf 0.25 (00:50Z: .51 c.25)
- **Book (03:29:01Z):**
  - YES bids .54x7, .53x211, .30x80, .21x20, .20x467.
  - NO bids .39x5, .37x200 (YES asks .61x5 / .63x200).
  - Last .53, vol24 269, OI 720. Unchanged.
- **Field:** ODY .13/.21, OBS .10/.18, rest .01/.05-.08.
- **Facts:**
  - SDFCS gave YCSE Picture, Documentary and Editing; Picture tally 8 -> 9.
  - The Odyssey took four craft and Screenplay wins there.
- **Model:** +0.04 logit gives raw ~.53, shaded to .52 for the yes-lean.
- **Trade:** mid .575 vs .52 is inside the 7c spread; no entry.

## KXOSCARNOMDIR-27-LEE: p 0.30, conf 0.25, hold fair (00:50Z: .32 c.25)
- **Book (03:29:01Z):**
  - YES bids .48x6, .47x65.92, .46x1751.43, .36x11.2, .33x100.
  - NO bids .43x21.46, .33x5.45, .32x14, .27x20, .26x116 (YES ask .57x21.46).
  - Last .57 (was .46), vol24 535 (509), OI 4229.58 (4204). Mid .525.
- **Context:** Fielder .75/.78, Iñárritu .18/.23, POS Intl nom .89/.94.
- **Facts:**
  - SDFCS Director slate: Wilde, Oppenheim/Fielder, Farrelly, McDonagh, Nolan. No Lee.
  - The NYFCO Director nomination (reopened) came from a 12-name slate, so it is weak evidence.
  - LAFCA Director runner-up (reopened) is already in the base.
  - The shortlists are due today US time and do not cover Director.
- **Model:** .30 base, +0.1 NYFCO (00:50Z), then -0.03 for the 12-name dilution and -0.08 for the SDFCS omission. That gives ~.296, so .30.
- **Position:** fair NO .70 vs NO bid .43, so keep the 15 NO. An exit needs fair NO below .42.
- **Watch the shortlist today.** POS omitted -> cut LEE hard (to ~.10-.15). POS included -> no change (priced in).

## URLs
| URL | Result |
|---|---|
| https://www.oscars.org/99th-oscars-and-academy-key-dates | OPENED (stored copy 21:42Z Dec 14). Shortlists Tue Dec 15; noms Jan 21; no time of day. Cited (LEE). |
| https://press.oscars.org/news/98th-oscarsr-shortlists-12-award-categories-announced | OPENED. 98th shortlists Dec 16, 2025, 15 International films, no time. Not cited (precedent only). |
| https://nextbestpicture.com/the-2026-san-diego-film-critics-society-sdfcs-winners/ | OPENED (stored copy 21:53Z Dec 14; published 21:34Z). SDFCS winners and nominees. Cited (all three). |
| https://awardswatch.com/2026-new-york-film-critics-online-nyfco-awards-the-odyssey-wins-the-most-you-can-see-everything-named-best-film/ | OPENED (stored copy 19:05Z Dec 14). NYFCO: 12 Director nominees incl. Lee; Intl POS; Film YCSE. Cited (all three). |
| https://www.screendaily.com/news/los-angeles-film-critics-name-possible-love-best-film/5223103.article | OPENED (no date on page). LAFCA: Dir Hamaguchi, Lee runner-up; NEL La Gradiva; Doc YCSE. Cited (all three). |
| https://mbiz.heraldcorp.com/article/10967313 | OPENED (Dec 11 23:38 KST). CFCA FLF to POS over LBN; no Director prize for Lee. Cited (LAB, LEE). |
| https://sports.khan.co.kr/en/article/202612111609007 | OPENED (Dec 11 16:09 KST). Shortlist "the 15th", background only. Not cited. |
| https://enews.imbc.com/News/ViewAmp/527157 | OPENED (Dec 5). Background, no Director prize. Not cited. |
| https://cineuropa.org/487086 | OPENED. 98th (2025) International shortlist, not 99th. Not cited. |
| https://awardswatch.com/whos-won-what-the-2026-2027-critics-awards-leaders/ | FAILED (permission request timed out; not retried). Not cited. |
| https://www.hollywoodreporter.com/lists/2027-oscars-international-feature-contenders/ | FAILED (client_error via tollbit redirect). Not cited. |

Not reopened this session, so not cited (facts carry over from the 00:50Z and earlier notes):
- the Seattle FCS NBP page;
- Nacionale;
- the GG NEL dual-eligibility RC;
- the cinemablend 83rd-Globes RC;
- KUOW GG nominee counts.

Searches (10 across 3 markets):
- 99th Oscars shortlists announced International Feature
- Lee Chang-dong Possible Love Oscar shortlist
- "99th Oscars" shortlists (trade and Academy domains)
- critics winners Dec 14 POS/LBN
- 이창동 가능한 사랑 아카데미 예비후보 12월 15일
- critics association winners Dec 14 Director/International
- critics winners YCSE/ALL (NBP, Awards Watch, Gold Derby, Awards Daily)
- La Bola Negra shortlist Dec 2026
- 이창동 감독상 후보 가능한 사랑 비평가협회
- "Possible Love" Lee Chang-dong Best Director Dec 14

Kalshi (public reads only, 03:29Z):
- get_market and get_market_orderbook on LAB, BOX27-YOU and LEE;
- get_event_odds on KXOSCARNOMDIR-27 (page 1), KXGGWINNER-NEL27 and KXGGWINNER-BOX27;
- get_market on KXOSCARNOMINTERFILM-27-POS and KXGGWINNER-DRA27-BOL.
