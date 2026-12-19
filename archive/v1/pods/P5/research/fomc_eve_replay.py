# FOMC-eve maker fill-feasibility replay, Dec 9 2026 meeting (P5 shortlist idea 2, flow census 2026-12-09 §4).
# Read-only on data/. Usage from the repo root:  python3 pods/P5/research/fomc_eve_replay.py [--books] [--q 25]
#
# Data: every slow-tick snapshot in data/snaps/2026-12-09 and 2026-12-10 (top of book only: yb/ybs/ya/yas, last,
# lifetime vol). The combos and individual-dissent markets close 18:55Z and the decision/dissent-count books 18:59Z,
# so the last snapshot holding a combo is 18:26Z (DC0 and decision: 18:56Z). The window from the last snapshot to
# the close is closed with the FINAL record from the public get_market tool (volume_fp, last_price_dollars, result),
# fetched 2026-12-10 19:51Z and copied into FINAL below.
#
# Pre-declared fair (one, fixed before looking at fills):
#   h  = mid(KXFEDDECISION-26DEC-H25), d0 = mid(KXFOMCDISSENTCOUNT-26DEC-0)
#   fair(25H-0)  = h * d0          fair(25H-T0) = h * (1 - d0)        (combo = decision x dissent structure)
#   fair(DC0)    = mid(25H-0) / h  (complementary book: the dissent-0 probability implied by the hike combo)
#   decision buckets: 1 - sum(other bucket mids); KXFED T4.00 = H25+H26, T4.25 = H26; KXFEDHIKE-2 = H25+H26
#   KXFEDDISSENT (named dissenters): no identity, only the bound P(name) <= 1 - d0 -> never quoted (flow reported).
#   A mid needs both sides; a book with one side has no mid and its dependants are not quoted that window.
#
# Maker rule (per snapshot t, per market, per side, Q lots, post-only):
#   bid: the highest p in {yb, yb+1c} with p < ya and p <= fair - 2c - maker_fee/contract. q_ahead = ybs if p == yb,
#        else 0 (improving). No yb -> not quoted (no touch to rest at).
#   ask (= NO bid at 1-p): the lowest p in {ya-1c, ya} with p > yb and p >= fair + 2c + fee. q_ahead = yas if p == ya.
#   The quote lives one window (t -> next snapshot) and is re-posted from scratch each window (queue resets: conservative).
#   Fill: dv = vol(t+1) - vol(t). The window "reached" the bid only if last(t+1) <= p (ask: last(t+1) >= p).
#         Then fill = min(Q, floor(0.5*dv - q_ahead)) if positive (0.5 = config maker_print_fraction; every contract of
#         the window is assumed to have printed on our side, the queue ahead is consumed first even for through-prints).
#   This credits all window volume to the side of the final print (optimistic) but ignores prints that were not last
#   (pessimistic); the engine instead uses real taker-side prints, which these markets do not have (no episode tape).
# Outputs: fills with price, side, fair, edge, settlement P&L net of fee, 60-min markout vs the snapshot mid nearest
# to window end + 60 min (n/a if the market had closed: then only settlement counts).
import glob, gzip, json, math, sys
from datetime import datetime, timezone

sys.path.insert(0, '.')
from engine.fees import fee as kfee  # noqa: E402

CFG = json.load(open('config/fund.json'))
Q = int(sys.argv[sys.argv.index('--q') + 1]) if '--q' in sys.argv else 25
EDGE = 0.02
FAIR = sys.argv[sys.argv.index('--fair') + 1] if '--fair' in sys.argv else 'declared'   # 'sister' = sensitivity
# outcome if dissents had been > 0 (decision unchanged): flips every dissent-dependent market (exposure check)
FLIP = {'KXFEDCOMBO-26DEC-25H-0': 0, 'KXFEDCOMBO-26DEC-25H-T0': 1, 'KXFOMCDISSENTCOUNT-26DEC-0': 0}
STATEMENT = datetime(2026, 12, 9, 19, 0, tzinfo=timezone.utc).timestamp()

# get_market, fetched 2026-12-10T19:51Z: (result, final lifetime volume_fp, last_price_dollars)
FINAL = {
    'KXFEDCOMBO-26DEC-25H-0': ('yes', 129105.27, 0.37), 'KXFEDCOMBO-26DEC-25H-T0': ('no', 38221.46, 0.65),
    'KXFEDCOMBO-26DEC-0-0': ('no', 15446.83, 0.03), 'KXFEDCOMBO-26DEC-0-T0': ('no', 29250.66, 0.03),
    'KXFEDCOMBO-26DEC-25C-0': ('no', 27652.18, 0.01), 'KXFEDCOMBO-26DEC-25C-T0': ('no', 8507.93, 0.01),
    'KXFOMCDISSENTCOUNT-26DEC-0': ('yes', 68272.57, 0.58),
    'KXFEDDISSENT-26DEC-CHRI': ('no', 10538.98, 0.29), 'KXFEDDISSENT-26DEC-LORI': ('no', 5022.23, 0.15),
    'KXFEDDECISION-26DEC-H25': ('yes', 17864076.72, 0.98), 'KXFEDDECISION-26DEC-H0': ('no', 34035235.00, 0.01),
    'KXFEDDECISION-26DEC-H26': ('no', 19187751.12, 0.01),
    'KXFED-26DEC-T4.00': ('yes', 913381.73, 0.99), 'KXFED-26DEC-T4.25': ('no', 1365638.98, 0.02),
    'KXFEDHIKE-2-26DEC31': ('yes', 939911.09, 0.99),
}
# not fetched one by one: C25/C26 are NO by mutual exclusivity with H25 = yes (event mutually_exclusive=true)
FINAL_EXCL = {'KXFEDDECISION-26DEC-C25': 'no', 'KXFEDDECISION-26DEC-C26': 'no'}
# ladder strikes 2.75-3.75 sit at 99c with no ask (no YES ask to quote against) -> not quoted, YES by the 4.25 outcome


def want(mid, series):
    if series in ('KXFEDCOMBO', 'KXFOMCDISSENTCOUNT', 'KXFEDDISSENT', 'KXFEDHIKE'):
        return '26DEC' in mid
    return series in ('KXFED', 'KXFEDDECISION') and '-26DEC-' in mid


def load():
    snaps = []
    for f in sorted(glob.glob('data/snaps/2026-12-09/*.json.gz')) + sorted(glob.glob('data/snaps/2026-12-10/*.json.gz')):
        d = json.load(gzip.open(f))
        ms = {m['id'][2:]: m for m in d['markets'] if want(m['id'][2:], m.get('series'))}
        snaps.append((d['ts'], f[11:], ms))
    return snaps


def mid(m):
    if m is None or m.get('yb') is None or m.get('ya') is None:
        return None
    return (m['yb'] + m['ya']) / 2.0


def fairs(ms):
    g = lambda t: mid(ms.get(t))
    h, d0 = g('KXFEDDECISION-26DEC-H25'), g('KXFOMCDISSENTCOUNT-26DEC-0')
    out = {}
    if h is not None and d0 is not None:
        out['KXFEDCOMBO-26DEC-25H-0'] = h * d0
        out['KXFEDCOMBO-26DEC-25H-T0'] = h * (1 - d0)
    if FAIR == 'sister' and h is not None:      # sensitivity only: 25H-0 + 25H-T0 = H25 (hard identity)
        for a, b in (('25H-0', '25H-T0'), ('25H-T0', '25H-0')):
            mb = g('KXFEDCOMBO-26DEC-' + b)
            if mb is not None:
                out['KXFEDCOMBO-26DEC-' + a] = h - mb
            else:
                out.pop('KXFEDCOMBO-26DEC-' + a, None)
    c = g('KXFEDCOMBO-26DEC-25H-0')
    if c is not None and h:
        out['KXFOMCDISSENTCOUNT-26DEC-0'] = min(1.0, c / h)
    # decision buckets / ladder / hike-by-year: need every bucket mid; one-sided 1c books have none -> fallback is
    # the bucket's ask/bid edge, which is generous to quoting (still 98/99 vs a <=97-98 fair)
    bk = ['H0', 'H25', 'H26', 'C25', 'C26']
    px = {}
    for b in bk:
        m = ms.get('KXFEDDECISION-26DEC-' + b)
        if m is None:
            px = None
            break
        px[b] = mid(m) if mid(m) is not None else ((m.get('ya') or 0.0) / 2.0 if m.get('yb') is None else (1 + m['yb']) / 2.0)
    if px:
        for b in bk:
            out['KXFEDDECISION-26DEC-' + b] = 1 - sum(v for k, v in px.items() if k != b)
        out['KXFED-26DEC-T4.00'] = px['H25'] + px['H26']
        out['KXFED-26DEC-T4.25'] = px['H26']
        out['KXFEDHIKE-2-26DEC31'] = px['H25'] + px['H26']
    return out


def outcome(t):
    r = FINAL.get(t, (FINAL_EXCL.get(t),))[0]
    return None if r is None else (1 if r == 'yes' else 0)


def quotes(m, fair):
    """[(side, p, q_ahead)] for one snapshot book."""
    out = []
    yb, ya = m.get('yb'), m.get('ya')
    fpc = lambda p: kfee(CFG, m, p, 100, True) / 100.0
    if yb is not None:
        for p in (round(yb + 0.01, 2), round(yb, 2)):
            if (ya is None or p < ya - 1e-9) and p <= fair - EDGE - fpc(p) + 1e-9 and 0 < p < 1:
                out.append(('bid', p, 0.0 if p > yb + 1e-9 else float(m.get('ybs') or 0)))
                break
    if ya is not None:
        for p in (round(ya - 0.01, 2), round(ya, 2)):
            if (yb is None or p > yb + 1e-9) and p >= fair + EDGE + fpc(p) - 1e-9 and 0 < p < 1:
                out.append(('ask', p, 0.0 if p < ya - 1e-9 else float(m.get('yas') or 0)))
                break
    return out


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).strftime('%m-%d %H:%MZ')


def main():
    snaps = load()
    tickers = sorted({t for _, _, ms in snaps for t in ms})
    quotes_n, reached_n, fills, windows = {}, {}, [], {}
    flow = {}
    for i, (ts, name, ms) in enumerate(snaps):
        fz = fairs(ms)
        for t, m in ms.items():
            # next observation of this market: next snapshot holding it, else FINAL record at close
            nxt = None
            for ts2, _, ms2 in snaps[i + 1:i + 2]:
                if t in ms2:
                    nxt = (ts2, ms2[t]['vol'], ms2[t].get('last'), 'snap')
            if nxt is None and not any(t in ms2 for _, _, ms2 in snaps[i + 1:]) and t in FINAL:
                nxt = (min(m['close'], ts + 1800), FINAL[t][1], FINAL[t][2], 'final')
            if nxt is None:
                continue
            dv = max(0.0, nxt[1] - m['vol'])
            last = nxt[2]
            w = flow.setdefault(t, {'win': 0, 'win_vol': 0, 'vol': 0.0, 'vol_late': 0.0, 'spread': []})
            w['win'] += 1
            w['vol'] += dv
            w['win_vol'] += dv > 0
            if m['close'] - ts <= 3 * 3600 + 1:
                w['vol_late'] += dv
            if m.get('yb') is not None and m.get('ya') is not None:
                w['spread'].append(round(m['ya'] - m['yb'], 2))
            if t not in fz:
                continue
            for side, p, qa in quotes(m, fz[t]):
                key = (t, side)
                quotes_n[key] = quotes_n.get(key, 0) + 1
                reach = dv > 0 and last is not None and (last <= p + 1e-9 if side == 'bid' else last >= p - 1e-9)
                if not reach:
                    continue
                reached_n[key] = reached_n.get(key, 0) + 1
                n = min(Q, math.floor(0.5 * dv - qa + 1e-9))
                if n < 1:
                    fills.append(dict(t=t, side=side, p=p, fair=fz[t], qa=qa, dv=dv, n=0, ts=ts, end=nxt[0], src=nxt[3],
                                      last=last))
                    continue
                fee = kfee(CFG, m, p, n, True)
                o = outcome(t)
                pnl = None if o is None else ((o - p) if side == 'bid' else (p - o)) * n - fee
                # 60-min markout: snapshot mid nearest window end + 60 min (within 20 min), market still open
                mk = None
                for ts3, _, ms3 in snaps:
                    if abs(ts3 - (nxt[0] + 3600)) <= 1200 and t in ms3 and mid(ms3[t]) is not None and ts3 < ms3[t]['close']:
                        mk = mid(ms3[t])
                mo = None if mk is None else ((mk - p) if side == 'bid' else (p - mk))
                lastmid = None                       # mid in the last snapshot before close (if later than t)
                for ts3, _, ms3 in snaps:
                    if ts3 > ts and t in ms3 and mid(ms3[t]) is not None:
                        lastmid = (ts3, mid(ms3[t]))
                mcl = None if lastmid is None else (((lastmid[1] - p) if side == 'bid' else (p - lastmid[1])), lastmid[0])
                o2 = FLIP.get(t, o)
                cf = None if o2 is None else ((o2 - p) if side == 'bid' else (p - o2)) * n - fee
                fills.append(dict(t=t, side=side, p=p, fair=fz[t], qa=qa, dv=dv, n=n, fee=fee, pnl=pnl, mo=mo, ts=ts, mcl=mcl, cf=cf,
                                  end=nxt[0], src=nxt[3], last=last,
                                  late=(STATEMENT - ts) <= 3 * 3600 + 1))
    print(f'Q={Q} lots, edge {EDGE*100:.0f}c after maker fee, snapshots {snaps[0][1]} .. {snaps[-1][1]}')
    print('\n== flow per market (windows t->t+1 while listed; last window closed with get_market FINAL)')
    print('ticker | windows | windows with dv>0 | dv total | dv in last 3h before close | median spread | outcome')
    for t in tickers:
        w = flow.get(t)
        if not w:
            continue
        sp = sorted(w['spread'])
        med = sp[len(sp) // 2] if sp else None
        print(f"{t} | {w['win']} | {w['win_vol']} | {w['vol']:.0f} | {w['vol_late']:.0f} | {med} | {FINAL.get(t, (FINAL_EXCL.get(t, 'n/a'),))[0]}")
    print('\n== quotes per market/side (windows quoted, windows where last reached the price)')
    for k in sorted(quotes_n):
        print(k[0], k[1], quotes_n[k], reached_n.get(k, 0))
    print('\n== reached windows (n=0: queue ahead not cleared)')
    tot = {'early': [0, 0.0, 0.0, 0.0, 0.0], 'late': [0, 0.0, 0.0, 0.0, 0.0]}
    for f in sorted(fills, key=lambda x: x['ts']):
        if f['n'] == 0:
            print(f"{iso(f['ts'])}->{iso(f['end'])} {f['t']} {f['side']} @{f['p']:.2f} fair {f['fair']:.4f} q_ahead {f['qa']:.0f}"
                  f" dv {f['dv']:.1f} last {f['last']} -> 0 lots ({f['src']})")
            continue
        edge = (f['fair'] - f['p']) if f['side'] == 'bid' else (f['p'] - f['fair'])
        b = 'late' if f['late'] else 'early'
        tot[b][0] += f['n']
        tot[b][1] += f['pnl'] or 0.0
        tot[b][2] += (f['mo'] or 0.0) * f['n'] if f['mo'] is not None else 0.0
        tot[b][3] += f['cf'] or 0.0
        tot[b][4] += edge * f['n']
        mo = 'n/a' if f['mo'] is None else f"{f['mo']*100:+.1f}c"
        mcl = 'n/a' if f['mcl'] is None else f"{f['mcl'][0]*100:+.1f}c@{iso(f['mcl'][1])}"
        print(f"{iso(f['ts'])}->{iso(f['end'])} {b} {f['t']} {f['side']} {f['n']} @{f['p']:.2f} fair {f['fair']:.4f} edge "
              f"{edge*100:+.1f}c q_ahead {f['qa']:.0f} dv {f['dv']:.1f} last {f['last']} fee ${f['fee']:.2f} "
              f"settle P&L ${f['pnl']:+.2f} [if dissents>0: ${f['cf']:+.2f}] markout60 {mo} mk-to-last-mid {mcl} ({f['src']})")
    print('\n== totals: lots | settlement P&L net of fees | sum(markout60 x lots) where defined | P&L if dissents>0 | '
          'sum(edge at fill x lots)')
    for b, v in tot.items():
        print(b, v[0], f'${v[1]:+.2f}', f'{v[2]*100:+.1f}c-lots', f'${v[3]:+.2f}', f'${v[4]:+.2f}')
    if '--books' in sys.argv:
        # per snapshot: book (bid x size / ask x size), dv to the next observation, trade-through at the touch
        # (TT- = next last < this bid, TT+ = next last > this ask), declared fair; plus H25 mid and the sister sum
        keys = (('25H-0', 'KXFEDCOMBO-26DEC-25H-0'), ('25H-T0', 'KXFEDCOMBO-26DEC-25H-T0'),
                ('DC0', 'KXFOMCDISSENTCOUNT-26DEC-0'), ('CHRI', 'KXFEDDISSENT-26DEC-CHRI'))
        print('\n| snap | H25 mid | ' + ' | '.join(k for k, _ in keys) + ' | 25H-0+25H-T0 mids | h*d0 - mid(25H-0) |')
        for i, (ts, name, ms) in enumerate(snaps):
            if not any(t in ms for _, t in keys):
                continue
            fz = fairs(ms)
            cells = []
            for k, t in keys:
                m = ms.get(t)
                if m is None:
                    cells.append('-')
                    continue
                nv, nl = None, None
                if i + 1 < len(snaps) and t in snaps[i + 1][2]:
                    nv, nl = snaps[i + 1][2][t]['vol'], snaps[i + 1][2][t].get('last')
                elif t in FINAL:
                    nv, nl = FINAL[t][1], FINAL[t][2]
                dv = None if nv is None else nv - m['vol']
                tt = ''
                if dv and nl is not None:
                    if m.get('yb') is not None and nl < m['yb'] - 1e-9:
                        tt = ' TT-'
                    if m.get('ya') is not None and nl > m['ya'] + 1e-9:
                        tt = ' TT+'
                f = '' if t not in fz else f" f{fz[t]*100:.1f}"
                cells.append(f"{m.get('yb')}x{round(m.get('ybs') or 0)}/{m.get('ya')}x{round(m.get('yas') or 0)} "
                             f"dv{0 if dv is None else round(dv)}{tt}{f}")
            h = mid(ms.get('KXFEDDECISION-26DEC-H25'))
            a, b, d = (mid(ms.get(t)) for t in ('KXFEDCOMBO-26DEC-25H-0', 'KXFEDCOMBO-26DEC-25H-T0', 'KXFOMCDISSENTCOUNT-26DEC-0'))
            ss = '-' if a is None or b is None else f'{(a + b) * 100:.1f}'
            gp = '-' if None in (a, h, d) else f'{(h * d - a) * 100:+.1f}c'
            print(f"| {iso(ts)} | {'-' if h is None else round(h * 100, 1)} | " + ' | '.join(cells) + f' | {ss} | {gp} |')


if __name__ == '__main__':
    main()
