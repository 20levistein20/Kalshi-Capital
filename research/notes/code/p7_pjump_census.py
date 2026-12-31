"""P7 perp-jump study, part 1: the census of 1 h / 2 h perp moves >= J and how many have a daily ladder quoted around them.
Run from the repo root:  python3 -I research/notes/code/p7_pjump_census.py > research/notes/p7-perp-jump-census.out.txt
No P&L and no settlement outcome is read here (panel.outcomes is not called).  Deterministic."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_pjump_lib as L  # noqa: E402

J_LIST = [0.015, 0.02, 0.03, 0.04]


def main():
    cand, flat = L.load_candles()
    ladders = L.load_ladders()
    print("PART 1  CENSUS of one-hour and two-hour perp moves (close to close, consecutive hourly candles only)")
    print(f"ladder events loaded (6 daily series, closes on/after 2026-08-22, default readers): {len(ladders)}; "
          f"with at least one two-sided hourly quote: {sum(1 for e in ladders.values() if e['q'])}")
    print("series -> events: " + ", ".join(f"{s} {sum(1 for e in ladders.values() if e['series'] == s)}"
                                            for s in sorted({e['series'] for e in ladders.values()})))
    print()
    print("candles after dropping flat (untraded) hours; holes = gaps in the hourly ts sequence")
    print("| perp | candles | first | last | flat hours dropped | holes (closures) | holes >= 24 h |")
    print("|---|---|---|---|---|---|---|")
    for t in L.ORDER:
        c = cand[t]
        ts = sorted(c)
        holes = [(b - a) / L.H1 - 1 for a, b in zip(ts, ts[1:]) if b - a > L.H1 + 1e-6]
        print(f"| {L.NAME[t]} | {len(ts)} | {L.utc(ts[0])} ({L.day_of(ts[0])[:4]}) | {L.utc(ts[-1])} | {flat[t]} | {len(holes)} | {sum(1 for h in holes if h >= 24)} |")
    print()
    # --- counts per underlying per J
    print("JUMPS: qualifying candle ends (|r1| >= J or |r2| >= J), independent jumps (single-linkage clusters, members <= 6 h apart = one), "
          "and reopen gaps >= J that were EXCLUDED (closure holes)")
    print("| perp | J | qualifying hours | independent jumps | up | down | median |move| of the first member | reopen gaps excluded |")
    print("|---|---|---|---|---|---|---|---|")
    for t in L.ORDER:
        for J in J_LIST:
            js = L.jumps(cand[t], J)
            cl = L.clusters(js)
            firsts = [c[0] for c in cl]
            ups = sum(1 for f in firsts if f[1] > 0)
            med = sorted(abs(f[1]) for f in firsts)[len(firsts) // 2] if firsts else float("nan")
            rg = L.reopen_gaps(cand[t], J)
            print(f"| {L.NAME[t]} | {J*100:.1f}% | {len(js)} | {len(cl)} | {ups} | {len(firsts) - ups} | {med*100:.2f}% | {len(rg)} |")
    print()
    # --- ladder coverage funnel at J = 1.5%
    J = 0.015
    print(f"LADDER FUNNEL at J = {J*100:.1f}% (independent jumps; entry frame = event hour + 1 h; base frame = the hour the move started)")
    print("| perp | independent jumps | next daily ladder on file and settling within 24 h of the jump | it has a two-sided quote at event+1h | >= 4 usable rungs at event+1h (centre fit) | and a centre at the base frame | event+1h before the ladder's settle |")
    print("|---|---|---|---|---|---|---|")
    tot = [0] * 6
    rows = []
    for t in L.ORDER:
        ser = L.PERP_LADDER[t]
        js = L.jumps(cand[t], J)
        cl = L.clusters(js)
        n_all = len(cl)
        n_lad = n_q = n_fit = n_base = n_before = 0
        for c in cl:
            T, mv, w = c[0]
            if not ser:
                continue
            nl = L.next_ladder(ladders, ser, T)
            if not nl:
                continue
            k, e = nl
            n_lad += 1
            H1 = T + L.H1
            if H1 >= e["st"]:
                continue
            n_before += 1
            if not e["q"].get(H1):
                continue
            n_q += 1
            if not L.centre(k, e, H1):
                continue
            n_fit += 1
            if L.centre(k, e, T - w * L.H1):
                n_base += 1
            rows.append((t, T, mv, w, k, e["st"]))
        if not ser:
            print(f"| {L.NAME[t]} | {n_all} | no daily ladder on file | - | - | - | - |")
        else:
            print(f"| {L.NAME[t]} | {n_all} | {n_lad} | {n_q} | {n_fit} | {n_base} | {n_before} |")
        for i, v in enumerate((n_all, n_lad, n_before, n_q, n_fit, n_base)):
            tot[i] += v
    print(f"| total | {tot[0]} | {tot[1]} | {tot[3]} | {tot[4]} | {tot[5]} | {tot[2]} |")
    print()
    print("INDEPENDENT JUMPS WITH A FITTED LADDER AT EVENT+1h (J = 1.5%): the list part 2 uses")
    print("| perp | event hour (candle end) | move | window h | next ladder | ladder settle |")
    print("|---|---|---|---|---|---|")
    for t, T, mv, w, k, st in sorted(rows, key=lambda r: r[1]):
        print(f"| {L.NAME[t]} | {L.utc(T)} | {mv*100:+.2f}% | {w} | {k.split('K:')[-1]} | {L.utc(st)} |")


if __name__ == "__main__":
    main()
