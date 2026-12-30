"""KXWTIVSBRENT final-day check (P2 PM, 2026-12-30 ~17:50Z). Inputs: connector quotes 17:50:34Z, perp refs from the
17:48Z status (WTI 76.76, Brent 84.93 $/bbl; perp x100), Jan-2 reference settles from the 12-21 note (unverified)."""
import math
W, B = 76.76, 84.93
refs = {"news settles 57.32/60.75": (57.32, 60.75), "57.42/60.85": (57.42, 60.85),
        "wide 57.0/61.2": (57.0, 61.2), "wide 58.0/60.5": (58.0, 60.5), "extreme 55/63": (55.0, 63.0)}
print("spot WTI %.2f Brent %.2f spread %.2f" % (W, B, B - W))
for k, (w0, b0) in refs.items():
    rw, rb = W / w0 - 1, B / b0 - 1
    # spread the Brent leg must fall to (WTI fixed) for WTI to win: W/w0 > B'/b0 -> B' < W*b0/w0
    bneeded = W * b0 / w0
    print("%-26s WTI %+.1f%% Brent %+.1f%% gap %.1f pts; Brent must fall to %.2f (-%.2f $/bbl, %.1f%%)" % (
        k, rw * 100, rb * 100, (rb - rw) * 100, bneeded, B - bneeded, (B / bneeded - 1) * 100))
# one-day relative move of the spread, from hourly perp candles' 24h spread-change sd (12-21 note: ~0.87 per 72h)
sd1 = 0.87 / math.sqrt(3)
for need in (1.76, 2.8, 3.0):
    z = need / sd1
    print("need spread -%.2f in 1 day: z=%.1f, gaussian tail %.2e" % (need, z, 0.5 * math.erfc(z / math.sqrt(2))))
# Brent YES: ask 0.99 (5 lots shown), bid 0.94; fee 0.07*p*(1-p)
p = 0.99
print("Brent YES at 0.99: fee %.3fc, max gross +1.00c a contract if it wins" % (7 * p * (1 - p)))
