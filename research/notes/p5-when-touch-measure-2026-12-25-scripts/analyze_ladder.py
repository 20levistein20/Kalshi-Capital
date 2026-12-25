import sys
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import pandas as pd, numpy as np
import wlib
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.float_format", lambda x: "%.4f" % x)
df = pd.read_csv("rows.csv"); ld = pd.read_csv("ladder.csv")
perp = {s: p for s, p in wlib.PERP.items()}
df["perp"] = df.series.map(perp)
# preferred ladder sigma: DIRY fit (same frame) if present, else the nearest-expiry short-dated fit
pref = {}
for (fi, tk), g in ld.groupby(["fi", "perp"]):
    dr = g[g.series.str.endswith("DIRY")]
    pick = dr.iloc[0] if len(dr) else g.sort_values("T").iloc[0]
    pref[(fi, tk)] = (pick.sigma_free, pick.sigma_f0, pick.f_off, pick.series)
dsig = {(r.fi, r.perp): r.sigma_free for r in ld[ld.series.str.endswith("DIRY")].itertuples()}
ssig = {}
for (fi, tk), g in ld[~ld.series.str.endswith("DIRY")].groupby(["fi", "perp"]):
    ssig[(fi, tk)] = g.sort_values("T").iloc[0].sigma_free
df["sig_dir"] = [dsig.get((r.fi, r.perp), np.nan) for r in df.itertuples()]
df["sig_short"] = [ssig.get((r.fi, r.perp), np.nan) for r in df.itertuples()]
df["touch_dir_fit"] = [wlib.touch(r.S, r.B, r.T, r.sig_dir) if r.sig_dir == r.sig_dir else np.nan for r in df.itertuples()]
df["touch_dir_fit_minus_mid"] = df.touch_dir_fit - df.mid
df["iv_over_sigdir"] = df.iv_mid / df.sig_dir
sig = [pref.get((r.fi, r.perp)) for r in df.itertuples()]
df["lad_sig"] = [s[0] if s else np.nan for s in sig]; df["lad_sig_f0"] = [s[1] if s else np.nan for s in sig]
df["lad_f_off"] = [s[2] if s else np.nan for s in sig]; df["lad_src"] = [s[3] if s else None for s in sig]
df["touch_lad"] = [wlib.touch(r.S, r.B, r.T, r.lad_sig) if r.lad_sig == r.lad_sig else np.nan for r in df.itertuples()]
df["touch_lad_minus_mid"] = df.touch_lad - df.mid
df["iv_over_lad"] = df.iv_mid / df.lad_sig
df["iv_over_v14"] = df.iv_mid / df.vol14
df["lad_over_v14"] = df.lad_sig / df.vol14
# cross-horizon model ratio: touch(S,B,T_when,sigma_lad) / P(above B at the DIRY horizon, sigma_lad)
df["model_ratio_cross"] = [wlib.touch(r.S, r.B, r.T, r.lad_sig) / wlib.p_above(r.S, r.B, r.dir_T, r.lad_sig)
                           if r.lad_sig == r.lad_sig and r.dir_T == r.dir_T and wlib.p_above(r.S, r.B, r.dir_T, r.lad_sig) > 1e-6 else np.nan for r in df.itertuples()]
df["model_ratio_same_T"] = [wlib.touch(r.S, r.B, r.dir_T, r.lad_sig) / wlib.p_above(r.S, r.B, r.dir_T, r.lad_sig)
                           if r.lad_sig == r.lad_sig and r.dir_T == r.dir_T and wlib.p_above(r.S, r.B, r.dir_T, r.lad_sig) > 1e-6 else np.nan for r in df.itertuples()]
df.to_csv("rows_ladder.csv", index=False)
g = df.groupby(["series", "dl"])
cols = ["sig_dir","sig_short","touch_dir_fit","touch_dir_fit_minus_mid","iv_over_sigdir","T", "vol14", "vol30", "lad_sig", "lad_sig_f0", "lad_f_off", "iv_mid", "iv_over_v14", "iv_over_lad", "lad_over_v14", "mid", "touch_lad", "touch_lad_minus_mid",
        "dir_mid", "dir_T", "ratio_mkt", "model_ratio_same_T", "model_ratio_cross"]
print(g[cols].median()); print(g[["lad_sig", "touch_lad_minus_mid", "iv_over_lad", "ratio_mkt"]].agg(["min", "max", "count"]).T)
print(df.groupby(["series", "dl"]).lad_src.agg(lambda s: s.value_counts().to_dict()))
# hours between WTI Jan-1 deadline and the DIRY expiry
import json

print(g[["sig_dir","sig_short","touch_dir_fit_minus_mid","iv_over_sigdir"]].agg(["count","min","median","max"]).T)
