"""Due check CROSSTENOR-613 (dated check after the Dec-24 prints): do the D and W twins of ONE close agree with a single settlement value?
Inputs are EXTERNAL: finalized `result` fields read with the public Kalshi connector get_market on 2026-12-25 00:14-00:15Z (not in data/settled.json
except KXGOLDD T3624, KXCOPPERW T5.35/5.38/5.41/5.44, all YES). Format: (ticker, strike K, 'yes'|'no'); rule 'above K', strict.
A single S exists iff max(K of YES rungs) < S <= min(K of NO rungs) for the union of D and W rungs of that close.
Run: python3 -I research/notes/spreadmr-metals-20261225-due613-twin-settle.py"""
R = {
 "gold   (close 12-24 18:45Z)": [("KXGOLDD-26DEC2413-T3624", 3624, "yes"), ("KXGOLDD-26DEC2413-T3634", 3634, "yes"),
                                 ("KXGOLDW-26DEC2413-T3622.99", 3622.99, "yes"), ("KXGOLDW-26DEC2413-T3642.99", 3642.99, "no")],
 "copper (close 12-24 18:45Z)": [("KXCOPPERD-26DEC2413-T5.50", 5.50, "yes"), ("KXCOPPERD-26DEC2413-T5.52", 5.52, "no"),
                                 ("KXCOPPERW-26DEC2413-T5.50", 5.50, "yes"), ("KXCOPPERW-26DEC2413-T5.53", 5.53, "no"),
                                 ("KXCOPPERW-26DEC2413-T5.44", 5.44, "yes")],
 "silver D only (W not read)": [("KXSILVERD-26DEC2413-T42.50", 42.50, "yes"), ("KXSILVERD-26DEC2413-T42.75", 42.75, "no")],
}
for k, rows in R.items():
    lo = max(K for _, K, r in rows if r == "yes"); hi = min(K for _, K, r in rows if r == "no")
    print(f"{k}: lower bound (YES rungs) S > {lo}, upper bound (NO rungs) S <= {hi}; consistent single settlement value: {lo < hi}; width {hi-lo:.4g}")
print("CROSSTENOR-613 premise ('D and W are one random variable') survives on gold and copper; silver W not read (not tested).")
print("Copper: S in [5.505, 5.525) after the 2-dp rounding rule; gold: S in (3634, 3642.99].")
