import pandas as pd, numpy as np
df = pd.read_csv("rows_ladder.csv")
def f(x, d=3):
    return "n/a" if x is None or x != x else ("%." + str(d) + "f") % x
order = [("KXWHENWTIHIT", "01JAN270000"), ("KXWHENWTIHIT", "01FEB270000"), ("KXWHENWTIHIT", "01MAR270000"), ("KXWHENWTIHIT", "01APR270000"), ("KXWHENGOLDHIT", "01APR270000"), ("KXWHENSILVERHIT", "01APR270000")]
for W in (14, 30):
    print("\n### window %dd (medians over the row-frames; edges = net of fee, per contract)\n" % W)
    print("| series | deadline | B | row-frames (frames) | S med | T (y) | vol | P at 0.75x / 1x / 1.25x | mid | ya | na | YES-ask edge: worst .. best (median) | NO-ask edge: worst .. best (median) | max worst-case YES / NO |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s, dl in order:
        g = df[(df.series == s) & (df.dl == dl)]
        print("| %s | %s | %g | %d (%d) | %s | %s | %s | %s / %s / %s | %s | %s | %s | %s .. %s | %s .. %s | %s / %s |" % (
            s, dl, g.B.iloc[0], len(g), g.fi.nunique(), f(g.S.median(), 2), f(g["T"].median()), f(g["vol%d" % W].median()),
            f(g["P%d_lo" % W].median()), f(g["P%d_c" % W].median()), f(g["P%d_hi" % W].median()), f(g.mid.median(), 3), f(g.ya.median(), 2), f(g.na.median(), 2),
            f(g["ey%d_worst" % W].median()), f(g["ey%d_best" % W].median()), f(g["en%d_worst" % W].median()), f(g["en%d_best" % W].median()),
            f(g["ey%d_worst" % W].max()), f(g["en%d_worst" % W].max())))
    for X in (0.04, 0.06, 0.08):
        cy = (df["ey%d_worst" % W] >= X).sum(); cn = (df["en%d_worst" % W] >= X).sum()
        print("\nworst-case net >= %dc: YES-ask %d, NO-ask %d of %d row-frames; centre-vol: YES %d NO %d; best-case end: YES %d NO %d" % (X * 100, cy, cn, len(df), (df["ey%d_c" % W] >= X).sum(), (df["en%d_c" % W] >= X).sum(), (df["ey%d_best" % W] >= X).sum(), (df["en%d_best" % W] >= X).sum()))
print("\n### implied vs realised vs ladder\n")
print("| series | deadline | n | mid-implied vol med (min..max) | realised 14d | realised 30d | iv/14d med | iv/30d med | ladder fit sigma (DIRY only) n, med | iv/DIRY-fit med | touch at DIRY-fit sigma minus mid, med | same-strike DIRY mid, T | WHEN mid / DIRY mid med (min..max) | reflection ratio at same T (model) |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for s, dl in order:
    g = df[(df.series == s) & (df.dl == dl)]
    print("| %s | %s | %d | %s (%s..%s) | %s | %s | %s | %s | %d, %s | %s | %s | %s, %s | %s (%s..%s) | %s |" % (
        s, dl, len(g), f(g.iv_mid.median()), f(g.iv_mid.min()), f(g.iv_mid.max()), f(g.vol14.median()), f(g.vol30.median()),
        f((g.iv_mid / g.vol14).median(), 2), f((g.iv_mid / g.vol30).median(), 2), g.sig_dir.count(), f(g.sig_dir.median()), f(g.iv_over_sigdir.median(), 2),
        f(g.touch_dir_fit_minus_mid.median()), f(g.dir_mid.median()), f(g.dir_T.median(), 4), f(g.ratio_mkt.median(), 2), f(g.ratio_mkt.min(), 2), f(g.ratio_mkt.max(), 2), f(g.model_ratio_same_T.median(), 2)))
