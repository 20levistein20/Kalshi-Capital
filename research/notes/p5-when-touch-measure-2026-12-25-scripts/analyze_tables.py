import sys, json
import pandas as pd, numpy as np
df = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "rows.csv")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.float_format", lambda x: "%.4f" % x)
print("row-frames", len(df), "frames", df.fi.nunique(), "ids", df.id.nunique())
print("ya null", int(df.ya.isna().sum()), "yb null", int(df.yb.isna().sum()), "na null", int(df.na.isna().sum()))
g = df.groupby(["series", "dl"])
def med(c): return g[c].median()
for W in (14, 30):
    print("\n==== window %dd ====" % W)
    t = pd.DataFrame({"rows": g.size(), "frames": g.fi.nunique(), "S": med("S"), "vol": med("vol%d" % W),
        "P_lo": med("P%d_lo" % W), "P_c": med("P%d_c" % W), "P_hi": med("P%d_hi" % W), "mid": med("mid"), "ya": med("ya"), "na": med("na"),
        "ey_worst": med("ey%d_worst" % W), "ey_best": med("ey%d_best" % W), "en_worst": med("en%d_worst" % W), "en_best": med("en%d_best" % W)})
    print(t)
    # last-frame values
    last = df.sort_values("ts").groupby(["series", "dl"]).tail(1).set_index(["series", "dl"])
    print(last[["ts", "S", "vol%d" % W, "P%d_lo" % W, "P%d_c" % W, "P%d_hi" % W, "mid", "ya", "na", "ey%d_worst" % W, "ey%d_best" % W, "en%d_worst" % W, "en%d_best" % W]])
    for X in (0.04, 0.06, 0.08):
        cy = df["ey%d_worst" % W] >= X
        cn = df["en%d_worst" % W] >= X
        both = cy | cn
        po = df.perp_open == 1
        print("worst-case net >= %.0fc: YES-ask %d, NO-ask %d, either %d row-frames (frames %d); perp-open only: either %d; best case (opt) >= X: YES %d NO %d" % (
            X * 100, cy.sum(), cn.sum(), both.sum(), df[both].fi.nunique(), (both & po).sum(),
            (df["ey%d_best" % W] >= X).sum(), (df["en%d_best" % W] >= X).sum()))
        if both.sum():
            print(df[both].groupby(["series", "dl"]).size().to_dict())
    # centre-vol (no bracket) edges for reference
    for X in (0.0, 0.04, 0.06, 0.08):
        print("centre-vol net >= %.0fc: YES %d NO %d" % (X * 100, (df["ey%d_c" % W] >= X).sum(), (df["en%d_c" % W] >= X).sum()))
    # best row
    for side in ("ey", "en"):
        c = side + "%d_worst" % W
        i = df[c].idxmax()
        print("max worst-case", c, df.loc[i, c], df.loc[i, ["fi", "ts", "id", "S", "T", "mid", "ya", "na", "yb", "ybs", "yas", "vol%d" % W, "P%d_lo" % W, "P%d_c" % W, "P%d_hi" % W, "perp_open"]].to_dict())
