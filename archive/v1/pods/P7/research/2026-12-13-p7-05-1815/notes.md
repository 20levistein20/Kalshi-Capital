# P7-05 forecast refresh, 2026-12-13 ~18:15Z

## URLs tried
| URL | Result |
|---|---|
| https://nextbestpicture.com/the-2026-san-francisco-bay-area-film-critics-circle-sfbafcc-nominations/ | OPENED (stored copy 14:43Z). SFBAFCC noms Dec 10, winners "December 13"; page lists nominations only, no winners. Director slate excludes Lee. |
| https://en.wikipedia.org/wiki/San_Francisco_Bay_Area_Film_Critics_Circle_Awards_2026 | FAILED (url_not_found) |
| https://awardswatch.com/whos-won-what-the-2026-2027-critics-awards-leaders/ | OPENED (stored copy 06:36Z; page updated Dec 11 04:26Z). No SFBAFCC winners. POS: LAFCA Picture; Intl at AAFCA, AFCC, CFCA. ALL: LAFCA Director (Hamaguchi); Intl at NYFCC, WAFCA. YCSE: Picture CFCA/KCFCC/NYFCC; Doc AFCC/CFCA/KCFCC/LAFCA. LBN: no critics wins. |
| https://www.goldderby.com/film/2026/los-angeles-film-critics-association-2026-winners/ | FAILED (client_error) |
| https://en.wikipedia.org/wiki/The_Black_Ball_(film) | OPENED (stored copy Dec 7). Accolades: no entries dated Dec 11-13; no new info. Not cited. |
| https://www.ecartelera.com/noticias/nominaciones-critics-choice-awards-2027-84143/ | OPENED. CCA noms (Dec 6): LBN 11 incl. Picture, Director, FLF; POS 3; Director slate excludes Lee. |
| https://www.kuow.org/npr-news/2026-12-07/2027-golden-globe-nominations-the-full-list | OPENED (stored copy 11:48Z). GG noms: LBN 7, ALL 5 (earlier notes said 3: corrected), POS 4, FJO 4, FAT 2, MIN 1, ODY 9, YCSE 1, OBS 3. LBN is the only NEL nominee with a Director nom; Lee not in Director slate. |
| https://en.wikipedia.org/wiki/83rd_Golden_Globe_Awards | FAILED (permission request timed out) |
| https://en.wikipedia.org/wiki/Golden_Globe_Award_for_Best_Non-English_Language_Film | OPENED (stored copy Oct 26). NEL winners 77th-83rd: Parasite, Minari, Drive My Car, Argentina 1985, Anatomy of a Fall, Emilia Perez, The Secret Agent. No nom counts on page. |

Searches (6): SFBAFCC 2026 winners (x2), "La Bola Negra" award Dec 2026 (football noise), LBN Globos de Oro noticias, LBN Goya 2027, GG 2027 full nominations list, film critics winners Dec 12 2026, GG NEL winners list. None returned SFBAFCC winners or any LBN/POS news dated Dec 12-13 (the Dec 12 El Confidencial Digital item is an Ian Gibson interview, not an award).

## Live books (Kalshi public reads, fetched 18:10-18:12Z)
- KXGGWINNER-NEL27-LAB: YES bids .63x5.65, .62x200, .57x60, .55x4.85, .54x90; NO bids .31x100, .30x179.5, .29x200 (YES ask .69x100). Last .68, vol24 1073, OI 1708.
- NEL27 field: POS .16x200/.20x5 (vol24 0), ALL .01/.08, FJO .01/.07, MIN .01/.06, FAT .01/.06, TIE -/.03.
- KXGGWINNER-DRA27: BOL .50x41.7/.53x25.7 (vol24 450, OI 13.1k), ODY .40/.42 (vol24 5244), POS .06/.07, ALL .02/.03, CLU -/.02.
- KXGGWINNER-BOX27-YOU: YES bids .49x5, .48x200, .30x80; NO bids .43x5, .42x200 (YES ask .57x5, .58x200). Last .57, vol24 50, OI 526. Field ODY .15/.23, OBS .10/.19, rest .01/.05-.08.
- KXOSCARNOMDIR-27-LEE: YES bids .37x1, .36x4.45, .35x6.2, .34x150; NO bids .51x1, .50x5, .48x12, .43x47 (YES ask .49x1). Last .44, vol24 100, OI 3681. Context: NAT .77/.79, ALE .21/.27, JES .07/.12.

## LAB move
No news, no precursor. Best explanation: coherence with DRA27-BOL. On Dec 11 LAB (.45/.48) sat at or below P(Drama) x P(NEL|Drama) (~.50 x .9 = .45), which ignored the "loses Drama, still wins NEL" branch. At .66 the market implies P(NEL|loses Drama) ~.42 if P(NEL|Drama) = .9. My a = .875, b = .38 give .63, so the move looks like a repair, not information. DRA27-BOL itself is flat.

## New markets
None. KXGGWINNER-DRA27-BOL (.50/.53, progress ~18%) passes the filter but is the same film subject as LAB, and the Drama base rate (does the most-nominated Drama nominee win?) is from memory only. NEL27-POS mid .18 is below band.
