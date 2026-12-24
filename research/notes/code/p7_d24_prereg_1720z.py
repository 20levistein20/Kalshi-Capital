"""P7 quant 2026-12-24 17:20Z: frozen pre-settlement forecast for the 12-24 18:45Z copper close (D and W twins).
Inputs are the public reads taken at 17:19:52Z (perp ref 5.5167, mid 5.5151; rung quotes below). Model = the desk's
ladder-fair rule: lognormal around ref, rung effective strike K+0.005 (settlement rounds to 2 dp), vol grid fixed in
advance {0.20, 0.26, 0.33} (3 values, no tuning). Scored after 18:45Z by p7_d24_prereg_1720z.py --score <settle>."""
import math, sys
REF, T_H = 5.5167, (1798137900 - 1798132792) / 3600.0
Q = {  # rung: (yes_bid, yes_ask) from get_market at 17:19:52Z
    "D T5.50": (5.50, 0.86, 0.88), "D T5.52": (5.52, 0.17, 0.19), "W T5.53": (5.53, 0.04, 0.06)}
def Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
def p_yes(K, vol): return 1 - Phi(math.log((K + 0.005) / REF) / (vol * math.sqrt(T_H / 8760)))
def implied(K, p):
    itm = (K + 0.005) < REF          # ITM: P falls as vol rises; OTM: P rises with vol
    lo, hi = 0.01, 3.0
    for _ in range(80):
        mid = (lo + hi) / 2
        too_high = p_yes(K, mid) > p
        if too_high == itm: lo = mid   # ITM and model too high -> raise vol; OTM and too high -> lower vol
        else: hi = mid
    return (lo + hi) / 2
if __name__ == "__main__":
    print(f"hours to close {T_H:.3f}, ref {REF}")
    for name, (K, b, a) in Q.items():
        mid = (b + a) / 2
        row = " ".join(f"v{v:.2f}:{p_yes(K, v):.3f}" for v in (0.20, 0.26, 0.33))
        print(f"{name} bid/ask {b:.2f}/{a:.2f} mid {mid:.3f} | model {row} | mid-implied vol {implied(K, mid):.3f}")
    if len(sys.argv) > 2 and sys.argv[1] == "--score":
        s = float(sys.argv[2])
        for name, (K, b, a) in Q.items():
            y = 1.0 if round(s, 2) > K else 0.0
            print(name, "YES" if y else "NO", "market brier", round(((b + a) / 2 - y) ** 2, 4),
                  *[f"v{v:.2f} {round((p_yes(K, v) - y) ** 2, 4)}" for v in (0.20, 0.26, 0.33)])
