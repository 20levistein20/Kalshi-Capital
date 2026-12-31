"""Can a 'cleared favourite' cell ever pass the fund's bars (hold-out t 3.02 / board t 3.12, 20+ days, >=1 losing day)?

Pure arithmetic and a seeded Monte Carlo; reads no ledger data. A taker buys YES at ask p (dollars) and holds to
settlement: win +(1-p)-fee, loss -(p+fee), fee = 0.07 p (1-p) (continuous; the venue rounds up, so this is generous).
For each cell: p is solved so a win pays the in-sample mean-per-win quoted in the desk's notes (0 losses there, so the
mean IS the gain per win). Outputs: break-even loss rate; the t of n days with exactly ONE loss; the smallest n at which
one loss still leaves t over the bar; Monte Carlo P(pass) at the true loss rate q for the vault's n.
"""
import math, random, sys

def solve_p(gain):                      # win payoff as a function of ask -> ask that pays `gain` dollars a win
    lo, hi = 0.5, 0.999
    for _ in range(80):
        p = (lo + hi) / 2
        g = (1 - p) - 0.07 * p * (1 - p)
        lo, hi = (p, hi) if g > gain else (lo, p)
    return p

def pay(p):
    f = 0.07 * p * (1 - p)
    return (1 - p) - f, -(p + f)

def t_stat(xs):
    n = len(xs); m = sum(xs) / n
    v = sum((x - m) ** 2 for x in xs) / (n - 1)
    return m / math.sqrt(v / n) if v > 0 else float("inf")

def one_loss_t(n, g, L):
    return t_stat([g] * (n - 1) + [L])

def n_needed(g, L, bar):
    n = 4
    while one_loss_t(n, g, L) < bar:
        n += 1
        if n > 5000: return None
    return n

def mc(n, q, g, L, bar, trials=20000, seed=7):
    rnd = random.Random(seed); ok = 0
    for _ in range(trials):
        xs = [L if rnd.random() < q else g for _ in range(n)]
        if any(x == L for x in xs) and sum(xs) > 0 and t_stat(xs) >= bar:
            ok += 1
    return ok / trials

CELLS = [  # name, in-sample gain per win (dollars), days the vault / board can supply, bar
    ("KXCOPPERD last-hour YES 90-100c (FW-P7-002)  vault 83 events", 0.0176, 83, 3.02),
    ("KXHORMUZWEEKLY 24h YES 85-97c (FW-P7-001)    vault 16 weeks ", 0.0612, 16, 3.02),
    ("weekly favourites pooled 75-90c (WEEKFAV-701) vault 18-35 wk", 0.1444, 35, 3.02),
]
print("cell | ask p | win | loss | break-even q | t with 1 loss in n=vault | n for t>=bar with 1 loss | P(pass) at q=0.5%,1%,2%")
for name, gain, nvault, bar in CELLS:
    p = solve_p(gain); g, L = pay(p)
    be = g / (g - L)
    nn = n_needed(g, L, bar)
    row = [mc(nvault, q, g, L, bar) for q in (0.005, 0.01, 0.02)]
    print(f"{name} | p {p:.3f} | win {g*100:+.2f}c | loss {L*100:+.1f}c | be {be*100:.2f}% | "
          f"t1 {one_loss_t(nvault, g, L):+.2f} | n1 {nn} | " + " ".join(f"{r:.3f}" for r in row))
