"""RATIOMR-607 step 1: what does the ledger really hold for a multi-day gold/silver ratio test?
Read-only on data/. Run from the repo root:  python3 -I research/notes/ratiomr_607_inventory.py
Prints (a) frame counts, (b) hourly-candle history length, (c) the paper broker's funding charge for a
dollar-neutral gold/silver pair, replicated from engine/perps.py funding_rate() (premium of mid over ref per 8h interval,
zero inside a 1 bp deadband, cap 2%), because a multi-day hold pays it and the 12 bps fee does not include it."""
import json, gzip, glob, math, collections, statistics as st

def load(f):
    return json.load(gzip.open(f))

fs = sorted(glob.glob('data/snaps/*/*.json.gz'))
byday = collections.Counter(f.split('/')[2] for f in fs)
print("snap frames:", len(fs), dict(byday))
t0 = load(fs[0])['ts']; t1 = load(fs[-1])['ts']
print("first/last ts (UTC epoch):", t0, t1, "span days %.2f" % ((t1 - t0) / 86400))

# ladders on gold/silver per frame
lad = collections.Counter()
rows = []   # (ts, gold bid, ask, ref, silver bid, ask, ref)
nfr = collections.Counter()
for f in fs:
    d = load(f)
    ids = [m.get('id', '') for m in d['markets']]
    fam = collections.Counter(i.split('-')[0] for i in ids if i.startswith('K:KXGOLD') or i.startswith('K:KXSILVER'))
    for k, v in fam.items():
        lad[k] += v
        nfr[k] += 1
    p = d.get('perps') or {}
    g = p.get('P:KXGOLDPERP'); s = p.get('P:KXSILVERPERP')
    if g and s and g.get('bid') and g.get('ask') and g.get('ref') and s.get('bid') and s.get('ask') and s.get('ref'):
        rows.append((d['ts'], g['bid'], g['ask'], g['ref'], s['bid'], s['ask'], s['ref'], g.get('open'), s.get('open')))
print("gold/silver perp frames with both books and refs:", len(rows))
print("ladder families (market-rows over all frames, frames present):")
for k in sorted(lad):
    print("  %-18s rows %6d  frames %4d" % (k, lad[k], nfr[k]))

# candles
c = json.load(open('data/cache/perp_candles.json'))['candles']
for k in ('KXGOLDPERP', 'KXSILVERPERP', 'KXPLATINUMPERP', 'KXPALLADIUMPERP', 'KXCOPPERPERP'):
    r = c[k]
    print("candles %-16s rows %4d  %s -> %s" % (k, len(r), r[0][0], r[-1][0]), " days %.1f" % ((r[-1][0] - r[0][0]) / 86400))

# funding replicate
DEAD = 0.0001; CAP = 0.02
def rate(bid, ask, ref):
    prem = ((bid + ask) / 2 - ref) / ref
    if abs(prem) <= DEAD:
        return 0.0
    return max(-CAP, min(CAP, prem))

pg = []; ps = []; pair = []
for r in rows:
    if r[7] != 1 or r[8] != 1:
        continue
    rg = rate(r[1], r[2], r[3]); rs = rate(r[4], r[5], r[6])
    pg.append(((r[1] + r[2]) / 2 - r[3]) / r[3]); ps.append(((r[4] + r[5]) / 2 - r[6]) / r[6])
    pair.append((rg, rs))
def q(a, p):
    a = sorted(a); return a[min(len(a) - 1, int(p * len(a)))]
for nm, a in (("gold", pg), ("silver", ps)):
    print("%s open-book premium mid/ref-1 (bps): n=%d mean %.2f median %.2f p10 %.2f p90 %.2f ; share outside +-1bp deadband %.1f%%" % (
        nm, len(a), 1e4 * st.mean(a), 1e4 * st.median(a), 1e4 * q(a, .1), 1e4 * q(a, .9),
        100 * sum(abs(x) > DEAD for x in a) / len(a)))
mg = st.mean(x[0] for x in pair); ms = st.mean(x[1] for x in pair)
print("engine-rule mean funding rate per 8h interval: gold %.2f bps, silver %.2f bps" % (1e4 * mg, 1e4 * ms))
# pair: long silver short gold pays rs, receives rg on equal notionals: per interval cost = rs - rg (>0 cost)
for lab, a, b in (("long silver / short gold", ms, mg), ("long gold / short silver", mg, ms)):
    per = a - b     # longs pay +rate, shorts receive +rate
    print("%s: net funding paid per 8h interval %.2f bps -> 3/day %.1f bps/day -> 30 d %.0f bps -> 90 d %.0f bps -> 180 d %.0f bps (of one leg's notional)" % (
        lab, 1e4 * per, 3e4 * per, 90e4 * per, 270e4 * per, 540e4 * per))


# ---- REAL funding rule (Kalshi help "How funding works", read by BASISMR-303; metals once a day at 10:00 ET = 15:00Z in EST):
# premium = [max(0, bid-ref) - max(0, ref-ask)]/ref averaged over the window; positive: longs pay shorts. Touch prices, so an
# UPPER bound on |premium|. Frames are ~30 min apart; open-book frames only; spread <= max(4 x median, 15 bps) as in BASISMR-303.
import datetime as dt
def z(d, h): return dt.datetime(2026, 12, d, h, 0, tzinfo=dt.timezone.utc).timestamp()
def iso(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%m-%d %H:%MZ")
spr = {}
for nm, (ib, ia, ir) in (("gold", (1, 2, 3)), ("silver", (4, 5, 6))):
    spr[nm] = [(r[ia] - r[ib]) / r[ir] * 1e4 for r in rows if r[7] == 1 and r[8] == 1]
    print("%s median open-book touch spread (bps, 30-min snaps): %.2f" % (nm, st.median(spr[nm])))
med = {k: st.median(v) for k, v in spr.items()}
def prem_row(r, nm):
    ib, ia, ir = (1, 2, 3) if nm == "gold" else (4, 5, 6)
    sp = (r[ia] - r[ib]) / r[ir] * 1e4
    if r[7] != 1 or r[8] != 1 or sp > max(4 * med[nm], 15):
        return None
    return (max(0, r[ib] - r[ir]) - max(0, r[ir] - r[ia])) / r[ir] * 1e4
print("\nREAL-rule daily premium windows ending 15:00Z (bps/day; positive: longs pay). n = valid frames in window")
wins = []
for d in (20, 21, 22, 23):
    lo, hi = z(d - 1, 15), z(d, 15)
    out = {}
    for nm in ("gold", "silver"):
        v = [prem_row(r, nm) for r in rows if lo < r[0] <= hi]
        v = [x for x in v if x is not None]
        out[nm] = (st.mean(v) if v else float('nan'), len(v))
    wins.append(out)
    print("  window ending %s: gold %+.2f (n %d)  silver %+.2f (n %d)  -> long silver/short gold receives %+.2f bps/day" % (
        iso(hi), out['gold'][0], out['gold'][1], out['silver'][0], out['silver'][1], out['gold'][0] - out['silver'][0]))
full = [w for w in wins if w['gold'][1] >= 40 and w['silver'][1] >= 40]
rec = [w['gold'][0] - w['silver'][0] for w in full]
print("windows with >= 40 valid frames: %d ; mean carry to long-silver/short-gold %+.2f bps/day, min %+.2f, max %+.2f" % (len(full), st.mean(rec), min(rec), max(rec)))
print("(sample: %d full daily windows; the sign of both premia is set by the book sitting on one side of ref; no funding rate field is published, see BASISMR-303)" % len(full))
