# P7: can a "cleared favourite" cell ever pass the hold-out or the forward board? (Quant P7, 2026-12-31, bell A)

Paper only. Arithmetic and a seeded Monte Carlo; no ledger data read, no hold-out look spent, no account tool.
Code `research/notes/code/p7_favourite_power.py` (output `p7_favourite_power.out.txt`, md5 identical on 2 runs).

**Question.** I drafted `HO-P7-001` (KXCOPPERD YES 90-100c, 0.5-1.5 h, the cell behind FW-P7-002) and `holdout.py check` accepted it: in sample 55 close days, 0 losing, hold-out 83 events. Before committing it (a look is for good: 4 a desk) I asked whether the registration could ever return CONFIRMED. The bar is t 3.02 on close days, 20+ days, a positive mean AND at least one losing day.

**Result: it cannot, and neither can the forward-board file.** A favourite pays a small win g and loses about 1 - g on the rare loss L. With exactly one loss in n days, t = (n g - L)/L approximately, so t clears the bar only at n ~ 4.02 L / g. Taker fee 0.07 p (1-p), p solved so a win pays the in-sample mean-per-win (0 losses there, so the mean IS the win):

| cell | ask p | win | loss | break-even loss rate | t with 1 loss in the vault's n | days needed for t 3.02 with 1 loss | P(CONFIRMED) at true loss rate 0.5% / 1% / 2% |
|---|---|---|---|---|---|---|---|
| KXCOPPERD last-hour YES 90-100c (FW-P7-002), vault 83 events | 0.981 | +1.76c | -98.2c | 1.76% | +0.46 | 229 | 0.000 / 0.000 / 0.000 |
| KXHORMUZWEEKLY 24 h YES 85-97c (FW-P7-001), vault 16 weeks | 0.935 | +6.12c | -93.9c | 6.12% | -0.02 | 66 | 0.000 / 0.000 / 0.000 |
| weekly favourites pooled 75-90c (WEEKFAV-701; HO-FUND-002), vault 18-35 weeks | 0.847 | +14.44c | -85.6c | 14.44% | +4.05 | 28 | 0.151 / 0.251 / 0.351 |

Reading it: with zero losses the "at least one losing day" rule fails the look; with one loss the t collapses (+0.46 for copper at 83 events); the copper cell would need about 229 close days with a single loss, the Hormuz cell 66 weeks (about 15 months of weekly closes; the vault has 16). The same holds for the forward board's t 3.12 bar, so FW-P7-001/002 can reach a verdict only by being KILLED (a loss, or size under 10) or by 40+ days of no loss, which their own kill rules already name; the board will never print a "holds" for them. Only the pooled weekly cell (+14c a win) has a real chance, and that look (HO-FUND-002) is already registered for the fund.

**What I did.** Deleted the uncommitted `HO-P7-001.json`; spent no look (P7 has used 0 of 4). I did not seat or build anything on the favourites: the 12-30/31 notes ("no loss yet") stand, and the loss-rate bound is the only honest reading (0 of 55 copper days bounds the loss rate below 5.3% against a 1.76% break-even; 0 of 14 Hormuz weeks below 19.3% against 6.1%).

**What it means for P7's next builds.**
1. Stop building "no loss yet" favourite cells: a short-tail cell with a 2c win cannot be proven in this fund's horizon; each costs a bell and returns TOO FEW DAYS.
2. A confirmable edge needs a payoff that is not a short tail: at mid 35-65c the per-day sd is about 50c, so a 5c edge needs about 900 close days and a 10c edge about 230. Daily ladders give a day a rung-cluster, so only a 10c-class cell on a daily ladder is provable in a few months. Anything smaller has to ride on a LIVE seat's record or a structural identity (a fee-covering arbitrage), not a hold-out.
3. The copper last-hour file stays on the board as the loss-rate monitor it is: its single useful output is the first lost favourite, or the displayed size at the ask.

Limits: continuous fee (the venue rounds up, so every cell is a little worse); one ask per cell (the real cells mix rungs; the gain per win is the in-sample average); loss rate is a free parameter in the Monte Carlo, not an estimate; the pooled row uses the largest vault among the series pooled, so 0.15-0.35 is an upper range.
