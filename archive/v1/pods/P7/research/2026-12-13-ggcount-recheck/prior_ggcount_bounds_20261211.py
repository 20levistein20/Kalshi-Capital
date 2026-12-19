"""Bounds for the implied values: film legs at YES bids / YES asks (independent, unnormalised),
and the sharp upper bound on P(N>=k) over ALL dependence structures with the scheme-A marginals:
  P(N>=k) <= min_{j=0..k-1} (sum of the n-j smallest p_i)/(k-j)   (capped at 1)."""
from prior_ggcount_model_20261211 import EVENTS, FILMS, film_ps, pb_atleast

for film, spec in FILMS.items():
    k, (db, da) = spec["k"], spec["dlp"]
    dlp = (db + da) / 2
    bids = [sum(EVENTS[ev][l][0] for l in legs) for ev, legs in spec["legs"]]
    asks = [sum(EVENTS[ev][l][1] for l in legs) for ev, legs in spec["legs"]]
    pb = pb_atleast(bids, k)[0]
    pa = pb_atleast(asks, k)[0]
    ps = sorted(film_ps(film, "A"))
    n = len(ps)
    ub = min(min(1.0, sum(ps[: n - j]) / (k - j)) for j in range(k))
    print(f"{film}: k={k} DLP mid {dlp:.3f} | indep @YES bids {pb:.4f} ({100*(pb-dlp):+.1f}c) | "
          f"indep @YES asks {pa:.4f} ({100*(pa-dlp):+.1f}c) | any-dependence upper bound (scheme A) {ub:.4f}")
