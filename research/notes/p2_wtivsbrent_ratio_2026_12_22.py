"""KXWTIVSBRENT: what Brent/WTI Jan-2-2026 reference ratio does the 5-8c YES price imply? Pure arithmetic, no data files.
Inputs are the numbers printed in research/notes/p2-wtivsbrent-ratio-2026-12-22.md (public connector reads, Reuters web pages)."""
import math
B_T, W_T = 90.32, 82.70          # Brent 1M / WTI 1M perp mids (underlying $/bbl), connector 2026-12-22T10:55Z
spread = B_T - W_T
SD = {"72h": 0.87, "120h": 1.16, "168h": 1.27}   # sd of spread change on 30d hourly candles (p2-wtivsbrent-2026-12-21.md)
def cdf(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))
print(f"spread now {spread:.2f}  (WTI beats Brent iff spread_T < (1-W0/B0)*B_T)")
refs = [("Reuters 0146Z Jan-2 quotes 57.56/60.99", 57.56 / 60.99), ("Reuters 0409Z Jan-2 quotes 57.76/61.20", 57.76 / 61.20),
        ("Jan-2 settles 57.32/60.75", 57.32 / 60.75), ("Brent +0.6 above front (hypothetical N6 premium)", 57.6 / 61.6),
        ("Brent +1.5 above front (hypothetical)", 57.6 / 62.5)]
print(f"{'reference':52s} ratio  thr   need_fall  P(YES) at sd 0.87/1.16/1.27")
for name, r in refs:
    thr = (1 - r) * B_T
    ps = [cdf((thr - spread) / s) for s in SD.values()]
    print(f"{name:52s} {r:.4f} {thr:5.2f}  {spread-thr:5.2f}      " + " / ".join(f"{100*p:4.1f}%" for p in ps))
# ratio implied by market YES mid 6.5c at sd 1.16
lo, hi = 0.85, 0.99
for _ in range(60):
    mid = (lo + hi) / 2
    p = cdf(((1 - mid) * B_T - spread) / 1.16)
    lo, hi = (lo, mid) if p < 0.065 else (mid, hi)
print(f"ratio at which P(YES)=6.5% (sd 1.16): {mid:.4f} -> Brent reference {57.6/mid:.2f} if W0 57.6")
