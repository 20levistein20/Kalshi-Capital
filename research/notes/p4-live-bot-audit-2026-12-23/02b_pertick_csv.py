"""Per-tick table of P4-06 (from 02_replay_p406.json): gate, daily anchor, model centre, W-28 ladder crossing, shift, need; summary by regime."""
import json, csv, statistics as st
rows = json.load(open("02_replay_p406.json"))["rows"]
w = csv.writer(open("02b_pertick.csv", "w")); w.writerow(["t_utc", "gate", "margin_used", "daily_anchor", "model_centre_W28", "ladder_centre_W28", "shift_c", "need_c", "n_cand", "days_from_anchor", "n_held_tokens"])
for r in rows:
    l = r["last"].get("SW-26DEC28")
    w.writerow([r["t"], r["gate"], r["margin_used"], r["anchor"]] + ([l[0], l[1], round(100 * l[2], 2), round(100 * l[3], 2), l[4], l[5]] if l else ["", "", "", "", "", ""]) + [len(r["held"])])
def summ(name, sel):
    s = [r["last"]["SW-26DEC28"] for r in rows if sel(r) and "SW-26DEC28" in r["last"]]
    if not s: return
    sh = [100 * x[2] for x in s]; nd = [100 * x[3] for x in s]; mu = [x[0] for x in s]; cx = [x[1] for x in s]
    print(f"{name}: n={len(s)} model centre {min(mu):.4f}..{max(mu):.4f} (mean {st.mean(mu):.4f}); ladder centre {min(cx):.4f}..{max(cx):.4f} (mean {st.mean(cx):.4f}); shift {min(sh):+.2f}..{max(sh):+.2f}c mean {st.mean(sh):+.2f}c; need {min(nd):.2f}..{max(nd):.2f}c")
summ("12-21 23:50..12-22 04:57, margin 0.75 (D anchored)", lambda r: r["margin_used"] == 0.75)
summ("12-22 13:08..12-23 04:31, margin 0.93 (D anchored, NO book held)", lambda r: r["margin_used"] > 0.9 and r["t"] < "12-23 05")
summ("12-23 13:11..16:14, margin 0.93 (D-24 anchored, flip + YES book)", lambda r: r["t"] >= "12-23 13")
