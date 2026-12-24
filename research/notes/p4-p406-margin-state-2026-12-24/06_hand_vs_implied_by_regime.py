"""Hand-set margin vs implied, by the hand value in force; plus the two flips against what each reading did in the 3 frames around them."""
import json, statistics as st, collections
rows = json.load(open("02_implied_margin_per_frame.json"))["rows"]
print("hand value in force | n anchored frames | |hand-I1|>0.1 | |hand-S93|>0.1 | |hand-S75|>0.1 | I1 min/med/max | I_W min/med/max | W-28 shift under hand c: median")
for hv in (0.75, 0.93):
    rs = [r for r in rows if r["hand_m"] == hv]
    g = lambda k: sum(1 for r in rs if abs(r["hand_m"] - (r[k] if not isinstance(r[k], dict) else r[k]["m"])) > 0.1)
    i1 = [r["I1_m"] for r in rs]; iw = [r["I_W"] for r in rs]
    print(hv, len(rs), g("I1_m"), g("S93"), g("S75"), f"{min(i1):.3f}/{st.median(i1):.3f}/{max(i1):.3f}", f"{min(iw):.3f}/{st.median(iw):.3f}/{max(iw):.3f}", f"{st.median(r['hand']['shift_c'] for r in rs):+.2f}")
print("\nthe two hand flips, the frames either side: t | hand | I1 | I_W | W-28 crossing | shift under hand")
for r in rows:
    if "12-22 05:" <= r["t"] <= "12-22 14:30" and r["t"].startswith("12-22") or ("12-23 15:" <= r["t"][:9] <= "12-23 20:" and r["t"].startswith("12-23")):
        print(r["t"], r["hand_m"], f"{r['I1_m']:.3f}", r["I_W"], r["cxW"], r["hand"].get("shift_c"))
print("\nchange in the readings across flip 2 (12-23 14:12 -> 18:48): I1", [round(r['I1_m'], 3) for r in rows if r['t'] in ('12-23 14:12', '12-23 18:48')], " I_W", [r['I_W'] for r in rows if r['t'] in ('12-23 14:12', '12-23 18:48')], " W-28 crossing", [r['cxW'] for r in rows if r['t'] in ('12-23 14:12', '12-23 18:48')])
