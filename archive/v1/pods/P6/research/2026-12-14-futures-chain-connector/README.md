# P6 — season-futures subset chains on the live connector (2026-12-14 23:30Z)

**Question.** The LESSONS 12-14 rule (P3-03 post-mortem) says identity breaks live across series with
*different quoters*, not inside one ladder. P6's 12-11 futures screen saw only CLE/CIN/DAL in the ledger. This
read covers the whole team-keyed futures complex on the public connector: NFL (playoffs, #1 seed, 8 divisions,
AFC/NFC champion, Super Bowl, SB matchup page 1), NBA (champion, East/West, playoffs) and NHL (champion,
East/West, playoffs, 4 divisions). 600 markets in all, read 23:29:52Z–23:33:26Z by four Opus researchers
(raw_A..raw_D.json, README_A..D.md for the rules caveats).

**Lock.** Sub-event S ⊂ super-event P for one team: YES P @ ask + NO S @ (1 − bid S) pays ≥ $1 in every outcome.
Gross = bid(S) − ask(P); net subtracts two taker fees. Pairs that do not nest are left out: NBA division winner
⇏ playoffs (play-in), and the NBA play-in series. Finalized legs are known outcomes, not quotes.

**Result (`python3 screen.py`, planted control fires): 175 pairs, gross > 0 = 0, gross = 0 = 0, net > 0 = 0.**
The best is −1c gross / −3c net (the 0.01-bid/0.02-ask tail pairs: NHL ANA champ vs East, NFL NE SB vs AFC, NFL
DAL NFC East vs playoffs). I re-read NE SB and NE AFC myself at 23:35Z: both 0.01/0.02, the same −1c.

**Why.** Every futures book is 1 tick wide. Subset and superset meet only in the tails, where both sit at the
0.01 floor and two fees cost 2c. Away from the tails the nesting gap (e.g. SF NFC champ 0.43 vs playoffs settled
YES) is the real probability of the extra rounds, not slack. Even a 1c net lock would lock capital until
January (NFL) or June–July 2027 (NBA/NHL).

**Caveats.** Legs are up to ~3 min apart (no quote timestamps). SB matchups: only page 1 of 169 pairs (cursors
expire); the liquid BUF/KC/CIN/DEN pairs are missing, so that family is not screened. Settlement timing differs
across series (SF's NFC West settled YES 95 min before its playoffs market), which is a settle-lag mechanism
(P8's mandate), not ours.

**Decision.** No idea, no bot. Futures subset chains join the closed list.
