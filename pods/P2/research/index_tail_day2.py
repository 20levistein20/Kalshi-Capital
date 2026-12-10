"""Index-tail day-by-day seat test (pre-registered 12-10 01:55Z, decisions.jsonl:19). READ-ONLY.

  python3 pods/P2/research/replay_p2_index_tail.py --quiet --results <merged.json> > out.txt
  python3 pods/P2/research/index_tail_day2.py out.txt

Reads the replay's section-C quote rows (fresh run) and scores settlement markout per contract
(favourite payout - our bid, cents) by day, event-clustered (each event = one index close = one outcome).
Filters:  R1 = no KXINXU/KXNASDAQ100U H1600 quote after 15:00 ET, no quote with tau < 1 h.
          R2 = quote only if neither independent value exceeds the price we sell (max(gauss, nbr) <= y);
               fair = max(y, gauss, nbr) literally leaves edge <= 0, so this is its quotable reading.
          Prints = the replay's printed_at_or_through (last print at/through our price with volume by the next snap).
"""
import collections, json, statistics, sys

rows = [json.loads(l.strip()) for l in open(sys.argv[1]) if l.strip().startswith('{"snap": ')]


def hr(r):
    h, m = r["et"][:2], r["et"][3:5]
    return int(h) + int(m) / 60


def r1(r):
    return not (("H1600" in r["id"] and hr(r) >= 15.0) or r["tau_h"] < 1.0)


def r2(r):
    v = [x for x in (r.get("v_gauss"), r.get("v_nbr")) if x is not None]
    return all(x <= r["y"] + 1e-9 for x in v)


def mk(r):
    pay = r["result"] if r["side"] == "Y" else 1 - r["result"]
    return round((pay - r["bid"]) * 100, 2)


def table(name, sel):
    print(f"\n== {name}")
    print("   day    quotes events losers  mean c/ct  event-mean c (min..max)   events>0  prints@/thru")
    for day in sorted({r["snap"][:5] for r in rows}):
        q = [r for r in rows if r["snap"].startswith(day) and r["result"] is not None and sel(r)]
        if not q:
            print(f"   {day}  0"); continue
        ev = collections.defaultdict(list)
        for r in q:
            ev[r["id"].rsplit("-T", 1)[0]].append(mk(r))
        em = {e: statistics.mean(v) for e, v in ev.items()}
        los = sum(1 for r in q if mk(r) < 0)
        print(f"   {day}  {len(q):6d} {len(ev):6d} {los:6d}  {statistics.mean(mk(r) for r in q):+9.2f}  "
              f"{statistics.mean(em.values()):+8.2f} ({min(em.values()):+.1f}..{max(em.values()):+.1f})"
              f"   {sum(1 for v in em.values() if v > 0)}/{len(em)}    {sum(1 for r in q if r['printed_at_or_through'])}")
        for e in sorted(em):
            if em[e] < 0:
                bad = [r for r in q if r["id"].startswith(e + "-T") and mk(r) < 0]
                print(f"      loser event {e}: {len(bad)} quotes, " + ", ".join(
                    f"{r['snap'][6:]} {r['et']} T{r['id'].rsplit('-T',1)[1][:7]} {r['side']}@{r['bid']} tau {r['tau_h']}h "
                    f"y {r['y']} g {r['v_gauss']} n {r['v_nbr']} -> {mk(r):+.0f}c" for r in bad))


table("all quotes (fresh run)", lambda r: True)
table("R1 (no H1600 after 15:00 ET, no tau < 1 h)", r1)
table("R1 + R2 (max(gauss, nbr) <= y)", lambda r: r1(r) and r2(r))


print("\n== adverse selection: settle markout split by whether the next snapshot printed at/through our price (R1)")
for day in sorted({r["snap"][:5] for r in rows}):
    for p in (True, False):
        q = [r for r in rows if r["snap"].startswith(day) and r["result"] is not None and r1(r) and r["printed_at_or_through"] == p]
        if q:
            print(f"   {day} printed={p!s:5}  n {len(q):3d}  losers {sum(1 for r in q if mk(r) < 0)}  "
                  f"mean {statistics.mean(mk(r) for r in q):+7.2f}c  contract-weighted-by-qty {sum(mk(r)*r['qty'] for r in q)/max(1,sum(r['qty'] for r in q)):+7.2f}c")
print("\n== opening-hour exclusion (R1 + no quote before 10:30 ET), the only further cut the two days suggest (post hoc: NOT a test)")
q = [r for r in rows if r["result"] is not None and r1(r) and hr(r) >= 10.5]
for day in sorted({r["snap"][:5] for r in q}):
    d = [r for r in q if r["snap"].startswith(day)]
    print(f"   {day} n {len(d)} losers {sum(1 for r in d if mk(r) < 0)} mean {statistics.mean(mk(r) for r in d):+.2f}c")
