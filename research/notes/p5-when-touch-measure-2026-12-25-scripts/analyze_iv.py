import sys
import pandas as pd, numpy as np
df = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else "rows.csv")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 60); pd.set_option("display.float_format", lambda x: "%.4f" % x)
g = df.groupby(["series", "dl"])
cols = ["T", "vol14", "vol30", "iv_mid", "iv_yb", "iv_ya", "iv_atm_dir", "iv_atm_short", "dir_iv", "dir_mid", "dir_T", "ratio_mkt", "dir_model_ratio_v14", "dir_model_ratio_iv", "mid", "touch_at_dir_iv", "touch_at_atm_dir_iv"]
print("MEDIANS"); print(g[cols].median())
print("counts"); print(g[["iv_mid", "iv_atm_dir", "iv_atm_short", "dir_iv", "ratio_mkt", "touch_at_dir_iv", "touch_at_atm_dir_iv"]].count())
print("MIN"); print(g[["iv_mid", "iv_atm_dir", "iv_atm_short", "dir_iv", "ratio_mkt"]].min())
print("MAX"); print(g[["iv_mid", "iv_atm_dir", "iv_atm_short", "dir_iv", "ratio_mkt"]].max())
d = df.copy()
d["ivmid_over_v14"] = d.iv_mid / d.vol14; d["ivmid_over_v30"] = d.iv_mid / d.vol30
d["ivmid_over_atmdir"] = d.iv_mid / d.iv_atm_dir; d["ivmid_over_atmshort"] = d.iv_mid / d.iv_atm_short
d["touch_dir_minus_mid"] = d.touch_at_dir_iv - d.mid; d["touch_atm_minus_mid"] = d.touch_at_atm_dir_iv - d.mid
print(d.groupby(["series", "dl"])[["ivmid_over_v14", "ivmid_over_v30", "ivmid_over_atmdir", "ivmid_over_atmshort", "touch_dir_minus_mid", "touch_atm_minus_mid"]].median())
print(d.groupby(["series", "dl"])[["ivmid_over_v14"]].agg(["min", "max"]))
# by perp open
print(d.groupby(["series", "dl", "perp_open"])[["iv_mid", "vol14", "iv_atm_dir", "ratio_mkt"]].median())
