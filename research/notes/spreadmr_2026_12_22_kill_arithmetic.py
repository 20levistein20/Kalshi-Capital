"""Kill-condition arithmetic for P2-01..P2-04 from the ledger (read-only). python3 -B -I <file> from repo root.
Inputs typed from the saved outputs: spreadmr_2026_12_22_candle_firing.out.txt (episodes, fit-hours) and
spreadmr_2026_12_22_engine_bars.out.txt (ticks between the first fit and the idle retire)."""
import json, math, datetime as dt
U = dt.timezone.utc
T = lambda x: dt.datetime.fromtimestamp(x, U).strftime('%a %m-%d %H:%MZ')
acc = {b: json.load(open('data/accounts/%s.json' % b)) for b in ('P2-01', 'P2-02', 'P2-03', 'P2-04')}
fills = {b: 0 for b in acc}
import glob
for f in glob.glob('data/fills/*.jsonl'):
    for ln in open(f):
        r = json.loads(ln)
        if r.get('bot') in fills: fills[r['bot']] += 1
for b, a in acc.items():
    print(b, a['status'], "born", T(a['born']), "died", (T(a['died']) if a.get('died') else None), "n_fills(account)", a['n_fills'], "n_closed", a['n_closed'], "fills in data/fills", fills[b], "pos", a['pos'], "real $%.2f fees $%.2f" % (a['real'], a['fees']))
    if a['status'] == 'active':
        idle_at = a['born'] + 5 * 86400
        nxt_day = (int(idle_at // 86400) + 1) * 86400            # the Referee's daily check runs on the first tick of a UTC day (engine/runner.py:491-509)
        print("   idle rule: age>=5d at", T(idle_at), "-> first daily check after that", T(nxt_day), "(fund/referee.py:47: no fills, no pos, no orders)")
    else:
        print("   retired after %.1f h with 0 fills: the 5-day idle clause of SPREADMR-201/CRACK-202 never ran out (age %.2f d)" % ((a['died'] - a['born']) / 3600, (a['died'] - a['born']) / 86400))
print("\nExpected entries before the idle retire (upper bound: the hourly proxy sd is ~2x the native 30-min sd that gates the cost test)")
# (label, 30-min ticks with a fit before 12-27 00:00Z [88 Christmas-out, 128 Friday rule, 178 none], episodes, usable-fit hourly bars)
for lab, ticks, ep, fb in (("P2-03 z_in 2.0, m2 fit, print in window", 128, 1, 369), ("P2-03 z_in 2.0, print removed", 128, 3, 424),
                           ("P2-03 z_in 2.0, print removed, no Fri rule", 178, 3, 424), ("P2-03 z_in 2.3 (committee line), print removed", 128, 2, 424),
                           ("P2-03 z_in 2.0, print removed, Fri 12-25 out", 88, 3, 424)):
    lam = (ticks / 2.0) * ep / fb
    print("  %-52s ticks %3d (= %.0f h)  episodes %d / %d fit-hours -> expected entries %.2f, P(>=1) %.2f" % (lab, ticks, ticks / 2, ep, fb, lam, 1 - math.exp(-lam)))
print("  P2-04: 0 episodes in 98 (RBOB) and 77 (diesel) usable-fit hours, max|z| 1.47/1.52; RBOB native half-life 0.9-3.0 bars < hl_min 4 on every prefix")
for nm, fh in (("RBOB", 98), ("diesel", 77)):
    print("    %s rule-of-three 95%% upper rate %.3f per fit-hour -> <= %.2f entries in 64 h (this is the data's resolution, not an estimate)" % (nm, 3 / fh, 64 * 3 / fh))
# m3 (SPREADMR-204) holiday guard: first fit Wed 12-23 01:00Z, no entries from Wed 21:00Z (18 h before the 15:00Z Thu flatten) -> usable entry ticks
ticks = int((21 - 1) * 2)
lam = (ticks / 2.0) * 3 / 424
print("\nIf m3 replaced P2-03 (its entry window before the run-up block is Wed 12-23 01:00-21:00Z = %d ticks = %d h): expected entries %.2f, P(>=1) %.2f (same proxy upper bound, 3 episodes / 424 fit-hours)" % (ticks, ticks / 2, lam, 1 - math.exp(-lam)))
