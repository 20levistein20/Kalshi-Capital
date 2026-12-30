"""P7 KXSPRLVL history study, parts (1) forecast error of the 3 pre-registered rules and (4) regime changes.
Deterministic, stdlib, read-only. Usage: python3 p7_spr_hist_forecast.py [csv|bracket]
Pre-registration: research/notes/p7-spr-history-2026-12-30.md."""
import sys
import p7_spr_hist_lib as lib

fill = sys.argv[1] if len(sys.argv) > 1 else "csv"
print(f"== P7 SPR history, forecast errors, print fill = {fill} ==")
ok = lib.check_prereg()
S = lib.Study(fill=fill)
print(f"csv vs panel agreement within 0.05 on every common week (pre-reg condition i): {S.csv_vs_panel_ok}")
bad = [(str(w), p, c) for w, p, c in S.audit if c is not None and abs(c - p) > 0.0501]
print("  weeks outside 0.05:", bad if bad else "none",
      "| max |diff| on the others:", max(abs(c - p) for w, p, c in S.audit if c is not None and abs(c - p) <= 0.0501))
print("fill log (events with no panel print): event, week, csv, bracket lo(yes) .. hi(no), inside, used, src")
for f in S.fill_log:
    print("  ", f[0][-7:], f[1], f[2], f[3], f[4], f[5], f[6], f[7])
print("first quoted close used:", lib.utc(min(S.close[e] for e in S.events_q)),
      "| weeks with quotes:", len(S.events_q), "| first week", S.events_q[0][-7:], "last", S.events_q[-1][-7:])

print("\n-- Q sample, per week: print and rule forecasts at k=1 (L_hat) -----------------------------")
print("week event   print   | R1 L_hat  err | R2 L_hat  err | R3 L_hat  err | s(R2,k=1) | draw d_t")
Qidx = [S.idx[S.we_of[e]] for e in S.events_q]
for e, i in zip(S.events_q, Qidx):
    row = f"{S.we_of[e]} {e[-7:]} {S.L[i]:7.3f} |"
    for r in lib.RULES:
        f = S.fc(r, i - 1, 1)
        row += f" {f:8.3f} {S.L[i]-f:+6.3f} |"
    row += f" {S.sd_known('R2', i-1, 1):6.3f}    | {S.draw(i):6.3f}"
    print(row)

for k in (1, 2):
    print(f"\n-- Q sample (19 quoted weeks), k={k} step(s) ahead, error = print - L_hat -------------------")
    for r in lib.RULES:
        es = [S.err(r, i, k) for i in Qidx]
        es = [x for x in es if x is not None]
        print(f"  {r}: {lib.sstat(es)}")
    half = len(Qidx) // 2
    for r in lib.RULES:
        a = [S.err(r, i, k) for i in Qidx[:half]]
        b = [S.err(r, i, k) for i in Qidx[half:]]
        print(f"  {r} first half {lib.sstat([x for x in a if x is not None])}")
        print(f"  {r} second half {lib.sstat([x for x in b if x is not None])}")

print("\n-- P sample: every week of the 52-week series with 4 prior draws (descriptive; prints partly csv) ---")
Pidx = list(range(5, len(S.L)))
for k in (1, 2):
    for r in lib.RULES:
        es = [S.err(r, j, k) for j in Pidx]
        es = [x for x in es if x is not None]
        print(f"  k={k} {r}: {lib.sstat(es)}")
print("  P sample since 2026-08-21 (the quoted window plus 12-25):")
sinceidx = [j for j in Pidx if str(S.series[j][0]) >= "2026-08-21"]
for k in (1, 2):
    for r in lib.RULES:
        es = [S.err(r, j, k) for j in sinceidx]
        print(f"  k={k} {r}: {lib.sstat([x for x in es if x is not None])}")

print("\n-- per horizon: which print is known at the frame (k) and the rules' errors on the weeks with a frame -----")
for h in lib.HORIZONS:
    ks, rows = [], []
    for e, i in zip(S.events_q, Qidx):
        fr = S.frame_at(e, h)
        if fr is None:
            continue
        m = S.last_known(i, fr[0])
        ks.append(i - m)
        rows.append((e, i, m, i - m))
    kc = {}
    for k in ks:
        kc[k] = kc.get(k, 0) + 1
    print(f"horizon {h:3d} h: weeks with a frame (<=3 h before target) {len(rows)} of {len(Qidx)}; k counts {kc}")
    for r in lib.RULES:
        es = [S.err(r, i, k) for e, i, m, k in rows]
        print(f"   {r}: {lib.sstat([x for x in es if x is not None])}")

print("\n== Part 4: regime of the weekly draw =========================================================")
d = [(S.series[j][0], S.draw(j)) for j in range(1, len(S.L))]
print("weekly draws (week ending: draw, positive = falling):")
print("  " + "; ".join(f"{str(w)[5:]} {x:.2f}" for w, x in d))
events = []
for j in range(2, len(S.L)):
    dj, dp = S.draw(j), S.draw(j - 1)
    step = abs(dj - dp) > 1.0
    stop = dj <= 0.1 and dp >= 1.0
    if step or stop:
        e1 = S.err("R1", j, 1)
        e2 = S.err("R2", j, 1)
        events.append((S.series[j][0], dp, dj, "step" if step else "", "stop" if stop else "", e1, e2))
print("regime-change weeks (|d_t - d_(t-1)| > 1.0 'step'; d_t <= 0.1 after d_(t-1) >= 1.0 'stop'):")
for w, dp, dj, a, b, e1, e2 in events:
    f = lambda x: "  n/a " if x is None else f"{x:+6.2f}"
    print(f"  {w}: draw {dp:5.2f} -> {dj:5.2f} {a} {b}  R1 err {f(e1)} R2 err {f(e2)}")
n_all = len(range(2, len(S.L)))
print(f"counts: {len(events)} regime-change weeks of {n_all} weeks with two draws (full series 2026-01 .. 12-25)")
qev = [x for x in events if str(x[0]) >= "2026-08-28"]
nq = len([j for j in range(2, len(S.L)) if str(S.series[j][0]) >= "2026-08-28"])
print(f"        {len(qev)} of {nq} weeks since 2026-08-28 (Q window)")
bigs = [(w, S.draw(S.idx[w])) for w, _, _, _, _, _, _ in events]
print("Q-window weeks with |change in draw| > 0.5:",
      [(str(S.series[j][0]), round(S.draw(j) - S.draw(j - 1), 2)) for j in range(2, len(S.L))
       if str(S.series[j][0]) >= "2026-08-28" and abs(S.draw(j) - S.draw(j - 1)) > 0.5])
qj = [j for j in range(2, len(S.L)) if str(S.series[j][0]) >= "2026-08-28"]
dd = [S.draw(j) - S.draw(j - 1) for j in qj]
import statistics as st
print(f"change of draw in the Q window: n {len(dd)} mean {st.mean(dd):+.3f} sd {st.stdev(dd):.3f} max|.| {max(abs(x) for x in dd):.3f}")
reg = [j for j in qj if str(S.series[j][0]) >= "2026-11-13"]
dr = [S.draw(j) - S.draw(j - 1) for j in reg]
print(f"since the 11-06 step (weeks 11-13..12-25): n {len(dr)} sd {st.stdev(dr):.3f} max|.| {max(abs(x) for x in dr):.3f}")
print("\nK2 check: P(|e|>1.0) at k=1 on Q for each rule must be <= 15%:")
for r in lib.RULES:
    es = [S.err(r, i, 1) for i in Qidx]
    es = [x for x in es if x is not None]
    p1 = sum(abs(x) > 1.0 for x in es) / len(es)
    print(f"  {r}: {p1*100:.1f}% ({sum(abs(x)>1.0 for x in es)} of {len(es)}) -> {'K2 FIRED' if p1 > 0.15 else 'K2 not fired'}")
