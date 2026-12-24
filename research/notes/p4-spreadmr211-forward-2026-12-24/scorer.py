"""SPREADMR-211 forward scorer (desk P4, quant subagent, 2026-12-24). MEASUREMENT ONLY: no edge claim, nothing traded, nothing seated.

Re-run (from anywhere; stdlib only; read-only on data/ and the repo; writes ONLY results_table.md / results_table.csv beside itself):
    python3 -I research/notes/p4-spreadmr211-forward-2026-12-24/scorer.py > research/notes/p4-spreadmr211-forward-2026-12-24/scorer.txt
(after `git pull` + `bash scripts/sync_data.sh`, so data/snaps and data/meta/settled.json hold the new frames and prints).

WHAT IT DOES
  * Reads every ledger frame data/snaps/*/*.json.gz, finds every KXAAAGASD-* / KXDIESELD-* event, and applies the RULE FROZEN IN
    research/ideas/SPREADMR-211.md + research/notes/spreadmr-211-rule-replay.py, unchanged:
      first frame (by time) with lead >= 12 h to the event's close, frame time >= 09:30Z of d-1, a daily fit (>=3 two-sided rungs, spread <= 0.04
      by float compare, mid in (0.04, 0.96), probit-linear 0.5 crossing) AND a fit of the NEXT weekly (KXAAAGASW / KXDIESELW, earliest event dated
      after d that has not closed; same fit);  S0 = last print dated before d;  n = days from S0 to the weekly date;
      Wint = S0 + (cW - S0)/n ;  gap = Wint - cD ;  fire iff |gap| >= 0.30c ;  rung = two-sided rung (bid and ask both quoted) with mid nearest 0.5 ;
      gap > 0 -> YES at the ask ; gap < 0 -> NO at 1 - bid ; lot 25, hold to settlement, taker fee = ceil(0.07*C*p*(1-p) to the cent)/C per contract
      (engine/fees.py, series flag ['k', 1.0, 0]).
  * No look-ahead: a decision uses only that frame's quotes and prints dated before the event date. The event's own print is read ONLY after the
    decision is made, to score it. A row whose S0 print is not on file is reported NO_S0 and is not decided.
  * Prints: data/meta/settled.json (ledger result per rung -> bracket (max YES floor, min NO floor]) first, then the repo CSVs
    research/notes/p4-aaa-history-*/{gas,diesel}_prints.csv (later folder name wins on a conflict, conflicts are printed), then
    prints_forward.csv in this folder (the next shift APPENDS finalized brackets there; see its header). Source of every print is a column.
  * Placebos (the idea's own, defined in spreadmr-211-rule-replay.py): (a) sign from the last print (S0 - cD), (b) opposite of the rule. Added by
    this scorer, exact: (c) all 2^n side assignments over the fired+scored trades, (d) all 2^k assignments over date clusters (one cluster flips
    gas and diesel of the same date together).
  * Writes the per-event table and prints counts of INDEPENDENT date clusters, break-even hit rate and the power table.
"""
import sys
sys.dont_write_bytecode = True
import os, csv, gzip, glob, json, math, re, datetime, itertools, importlib.util
from statistics import NormalDist, mean, median
N = NormalDist()
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
UTC = datetime.timezone.utc

# ---------------------------------------------------------------- constants (all from the frozen idea; see header)
THRESH_C = 0.30           # |gap| >= 0.30c fires
LEAD_MIN_H = 12.0         # first frame with lead >= 12 h
LOT = 25                  # one lot of 25 contracts
FUELS = {'gas': ('KXAAAGASD', 'KXAAAGASW'), 'diesel': ('KXDIESELD', 'KXDIESELW')}
# Sample classes. The idea's kill-condition sample = events LISTED from 2026-12-24 13:00Z onward ("D-25 onward"); 12-21..12-23 are in-sample
# (the author scored them); D-24's frame preceded the idea's data cut (01:57Z 12-24) but its print did not exist when the idea was written.
FROZEN_CUTOFF = datetime.datetime(2026, 12, 24, 13, 0, tzinfo=UTC).timestamp()
IDEA_DATA_END = datetime.datetime(2026, 12, 24, 1, 57, tzinfo=UTC).timestamp()      # idea text: "193 frames ... to 12-24T01:57Z"
IDEA_FILE_MTIME = datetime.datetime(2026, 12, 24, 15, 37, 54, tzinfo=UTC).timestamp()   # os.stat of the checked-out file (see provenance.txt)
IDEA_GIT_COMMIT = datetime.datetime(2026, 12, 24, 19, 9, 39, tzinfo=UTC).timestamp()    # git log, 735161b1 (see provenance.txt)
AUTHOR_SAW_PRINTS_UP_TO = datetime.date(2026, 12, 23)   # the idea's replay used the 12-22 and 12-23 prints ("12-21..12-23 replays are in-sample")

# ---------------------------------------------------------------- fees: reimplemented, asserted equal to engine/fees.py (loaded read-only, no .pyc)
def fee_lot(p, C=LOT, mult=1.0):
    raw = 0.07 * mult * C * p * (1.0 - p)
    return math.ceil(raw * 100.0 - 1e-9) / 100.0 if raw > 0 else 0.0
def fee_pc(p, C=LOT): return fee_lot(p, C) / C
def check_fees():
    spec = importlib.util.spec_from_file_location('kfees', os.path.join(ROOT, 'engine', 'fees.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    for p in [i / 100 for i in range(1, 100)]:
        for C in (1, 25, 100):
            assert abs(m.kalshi_fee(p, C, 1.0) - fee_lot(p, C)) < 1e-12, (p, C)
    return 'fee formula == engine/fees.py kalshi_fee over p=0.01..0.99, C in (1,25,100): OK'

# ---------------------------------------------------------------- the idea's fit (spreadmr-211-listing-convergence.py, verbatim logic)
def fit(rows, minn=3, maxsp=0.04):
    pts = [(k, (b + a) / 2) for k, b, a in rows if b is not None and a is not None and a - b <= maxsp and 0.04 < (b + a) / 2 < 0.96]
    if len(pts) < minn: return None
    xs = [N.inv_cdf(1 - m) for k, m in pts]; ys = [k for k, m in pts]
    mx = sum(xs) / len(xs); my = sum(ys) / len(ys); sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0: return None
    s = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return (my - s * mx) * 100, abs(s) * 100, len(pts)
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def evdate(e):
    t = e.split('-')[-1]                       # '26DEC24' = yy MON dd (works past the year end)
    return datetime.date(2000 + int(t[:2]), MON[t[2:5]], int(t[5:7]))
def iso(ts): return datetime.datetime.fromtimestamp(ts, UTC).strftime('%Y-%m-%dT%H:%M:%SZ')
U = lambda v: int(round(v * 10000))            # dollars -> 0.01c integer units (exact comparisons)

# ---------------------------------------------------------------- ticks (tick number of a frame)
def settle_ts_map():
    """(series, 'yyMONdd') -> earliest ledger timestamp at which the engine recorded a rung result of that event (data/meta/settled.json)."""
    out = {}; sj = os.path.join(ROOT, 'data', 'meta', 'settled.json')
    if os.path.exists(sj):
        for tid, v in json.load(open(sj)).items():
            s_ = split_tid(tid)
            if s_ and s_[0] in ('KXAAAGASD', 'KXDIESELD'): out[(s_[0], s_[1])] = min(out.get((s_[0], s_[1]), 1e18), v[1])
    return out
def load_ticks():
    out = {}
    p = os.path.join(ROOT, 'data', 'ticks.jsonl')
    if os.path.exists(p):
        for l in open(p):
            try: r = json.loads(l)
            except Exception: continue
            out[int(r['ts'])] = r
    return out

# ---------------------------------------------------------------- prints
class Print:
    def __init__(self, lo, hi, src): self.lo, self.hi, self.src = lo, hi, src      # dollars; settled bracket (lo, hi] or exact (lo == hi)
    @property
    def mid_c(self): return (self.lo + self.hi) / 2 * 100
    @property
    def width(self): return self.hi - self.lo
    def yes(self, strike):
        """True/False/None: does 'above strike' settle YES. Bracket (lo,hi] with strikes on 0.5c edges; exact value strictly greater."""
        k = U(strike); lo, hi = U(self.lo), U(self.hi)
        if lo == hi: return lo > k
        if lo >= k: return True
        if hi <= k: return False
        return None
def split_tid(tid):
    m = re.match(r'K:(KX[A-Z]+D)-(\d\d[A-Z]{3}\d\d)-T?([0-9.]+)$', tid)
    return (m.group(1), m.group(2), float(m.group(3))) if m else None
def load_prints():
    P = {'gas': {}, 'diesel': {}}; notes = []
    def put(fu, d, pr, force=False):
        old = P[fu].get(d)
        if old and (U(old.lo), U(old.hi)) != (U(pr.lo), U(pr.hi)):
            notes.append('CONFLICT %s %s: %s (%.4f,%.4f] vs %s (%.4f,%.4f] -> keeping the later source' % (fu, d, old.src, old.lo, old.hi, pr.src, pr.lo, pr.hi))
        if old is None or True: P[fu][d] = pr
    # 1) repo CSVs, older folder first so the later folder wins
    for fu in P:
        for f in sorted(glob.glob(os.path.join(ROOT, 'research', 'notes', 'p4-aaa-history-*', fu + '_prints.csv'))):
            tag = os.path.relpath(f, os.path.join(ROOT, 'research', 'notes'))
            for r in csv.DictReader(l for l in open(f) if not l.startswith('#')):
                put(fu, datetime.date.fromisoformat(r['date']), Print(float(r['lo']), float(r['hi']), tag))
    # 2) ledger settled.json (rung results from the engine) -> bracket per event; wins over the CSVs
    sj = os.path.join(ROOT, 'data', 'meta', 'settled.json')
    ev = {}
    if os.path.exists(sj):
        for tid, v in json.load(open(sj)).items():
            s = split_tid(tid)
            if s and s[0] in ('KXAAAGASD', 'KXDIESELD'): ev.setdefault((s[0], s[1]), []).append((s[2], v[0]))
    for (se, e), rr in sorted(ev.items()):
        fu = 'gas' if se == 'KXAAAGASD' else 'diesel'
        ys = [k for k, r in rr if r == 1.0]; ns = [k for k, r in rr if r == 0.0]
        if not ys or not ns or max(ys) >= min(ns): continue          # need a bracket with both edges, consistent
        pr = Print(max(ys), min(ns), 'data/meta/settled.json')
        if U(pr.hi) - U(pr.lo) > 150: continue                       # wider than 1.5c: not a bin, do not use as a print
        put(fu, evdate(e), pr)
    # 3) forward file in this folder (appended by the next shift from the connector's finalized result)
    pf = os.path.join(HERE, 'prints_forward.csv')
    if os.path.exists(pf):
        for r in csv.DictReader(l for l in open(pf) if l.strip() and not l.startswith('#')):
            put(r['fuel'], datetime.date.fromisoformat(r['date']), Print(float(r['lo']), float(r['hi']), 'prints_forward.csv:' + r.get('source', '')))
    return P, notes

# ---------------------------------------------------------------- frames
def load_frames():
    frames = []
    for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'snaps', '*', '*.json.gz'))):
        d = json.load(gzip.open(f, 'rt'))
        by = {}
        for m in d['markets']:
            for fu, (sd, sw) in FUELS.items():
                if m['series'] in (sd, sw) and m.get('strike') and m['strike'].get('floor') is not None:
                    k = (fu, m['series'], m['event'])
                    if k not in by: by[k] = {'rows': [], 'close': m['close'], 'mk': []}
                    by[k]['rows'].append((m['strike']['floor'], m.get('yb'), m.get('ya')))
                    by[k]['mk'].append(m)
        frames.append((d['ts'], os.path.relpath(f, ROOT), by))
    return frames

def last_print_before(P, fu, d):
    ds = [x for x in P[fu] if x < d]
    return (max(ds), P[fu][max(ds)]) if ds else (None, None)

def find_trades(frames, P, ticks, tol=0.0):
    SETTLE = settle_ts_map()
    """One record per D event in the ledger. Decision uses only frame data + prints dated before d."""
    events = {}
    for ts, fn, by in frames:
        for (fu, se, e), v in by.items():
            if se == FUELS[fu][0] and (fu, e) not in events: events[(fu, e)] = {'first_seen': ts, 'close': v['close'], 'first_file': fn}
    out = []
    for (fu, e), ev in sorted(events.items(), key=lambda kv: (evdate(kv[0][1]), kv[0][0])):
        d = evdate(e); sd, sw = FUELS[fu]
        rec = {'fuel': fu, 'event': e.split(':')[-1], 'date': d, 'first_seen_ts': ev['first_seen'], 'close_ts': ev['close']}
        # sample class by LISTING time (the idea's frozen sample = events listed from 2026-12-24 13:00Z)
        if ev['first_seen'] >= FROZEN_CUTOFF: rec['class'] = 'FORWARD_FROZEN'
        elif d > AUTHOR_SAW_PRINTS_UP_TO: rec['class'] = 'PRE_CUTOFF_OUTCOME_BLIND'
        else: rec['class'] = 'IN_SAMPLE'
        s0d, s0p = last_print_before(P, fu, d)
        if s0d is not None and s0d != d - datetime.timedelta(1): s0p = None      # the rule's S0 is the d-1 print; never silently substitute an older one
        rec['s0_date'] = s0d; rec['s0_src'] = s0p.src if s0p else ''
        chosen = None; why = ''
        nframes = 0; nodfit = 0; nowfit = 0; early = 0
        for ts, fn, by in frames:
            k = (fu, sd, e)
            if k not in by: continue
            lead = (ev['close'] - ts) / 3600
            if lead < LEAD_MIN_H: break
            nframes += 1
            prev = d - datetime.timedelta(1)
            if datetime.datetime.fromtimestamp(ts, UTC) < datetime.datetime.combine(prev, datetime.time(9, 30), UTC): early += 1; continue
            r = fit(by[k]['rows'], maxsp=0.04 + tol)
            if not r: nodfit += 1; continue
            best = None
            for (f3, s3, e3), v3 in by.items():
                if f3 == fu and s3 == sw and evdate(e3) > d and v3['close'] > ts:
                    if best is None or evdate(e3) < evdate(best[0]): best = (e3, v3)
            wr = fit(best[1]['rows'], maxsp=0.04 + tol) if best else None
            if not wr: nowfit += 1; continue
            chosen = (ts, fn, by, lead, r, best, wr); break
        if chosen is None:
            if s0p is None: why = 'NO_S0 (no print dated before the event on file)'
            elif nframes == 0: why = 'NOT_USABLE: the ledger first holds the event %.1f h before its close (no frame with lead >= 12 h)' % ((ev['close'] - ev['first_seen']) / 3600)
            else:
                first_lead = (ev['close'] - ev['first_seen']) / 3600
                why = 'NOT_USABLE: first frame lead %.1fh; frames>=12h before close: %d (before 09:30Z d-1: %d, no daily fit: %d, no next-weekly fit: %d)' % (first_lead, nframes, early, nodfit, nowfit)
            rec.update(status='NOT_USABLE', why=why); out.append(rec); continue
        ts, fn, by, lead, r, best, wr = chosen
        rec.update(frame_ts=ts, frame_file=fn, lead_h=lead, cD=r[0], sdD=r[1], nD=r[2], cW=wr[0], sdW=wr[1], nWr=wr[2], w_event=best[0].split(':')[-1])
        rec['tick_n'] = (ticks.get(int(ts)) or {}).get('n')
        rec['tick_exact'] = int(ts) in ticks
        rec['usable_delay_min'] = (ts - ev['first_seen']) / 60
        if s0p is None:
            rec.update(status='NO_S0', why='no print dated before the event on file'); out.append(rec); continue
        S0 = s0p.mid_c; wd = evdate(best[0]); n = (wd - s0d).days
        rec.update(S0=S0, n=n, Wint=S0 + (wr[0] - S0) / n)
        tok = '%02d%s%02d' % (s0d.year % 100, list(MON)[s0d.month - 1], s0d.day)
        st_ = SETTLE.get((sd, tok))
        rec['s0_settle_ts'] = st_
        rec['s0_in_ledger_at_frame'] = None if st_ is None else (st_ <= ts)
        rec['gap'] = rec['Wint'] - r[0]
        # decision: rung nearest mid 0.5 among two-sided rungs of THIS frame
        rg = [m for m in by[(fu, sd, e)]['mk'] if m.get('yb') is not None and m.get('ya') is not None and m['strike'].get('floor') is not None]
        m = min(rg, key=lambda m: abs((m['yb'] + m['ya']) / 2 - 0.5))
        rec.update(rung=m['strike']['floor'], bid=m['yb'], ask=m['ya'], bid_sz=m['ybs'], ask_sz=m['yas'], spread_c=100 * (m['ya'] - m['yb']), rung_id=m['id'])
        g = rec['gap']
        rec['fires'] = abs(g) >= THRESH_C
        rec['side'] = ('YES' if g > 0 else 'NO') if rec['fires'] else ''
        px_yes, px_no = m['ya'], 1 - m['yb']
        rec['px_yes'], rec['px_no'] = px_yes, px_no
        if rec['fires']:
            px = px_yes if g > 0 else px_no
            rec.update(px=px, fee_pc=fee_pc(px), touch_size=(m['yas'] if g > 0 else m['ybs']))
            rec['lot_fills'] = rec['touch_size'] >= LOT
        # S0 robustness (informational): S0 = print of d-2 and n+1
        d2 = d - datetime.timedelta(2); P2 = P[fu].get(d2)
        if P2 is not None and s0d == d - datetime.timedelta(1):
            cWv = wr[0]; rec['gap_s0d2'] = P2.mid_c + (cWv - P2.mid_c) / (n + 1) - r[0]
        # tolerant-fit information (float edge 0.14-0.10 > 0.04): informational only, never used for the decision
        rt = fit(by[(fu, sd, e)]['rows'], maxsp=0.04 + 1e-9); wrt = fit(best[1]['rows'], maxsp=0.04 + 1e-9)
        rec['tolerant_fit_differs'] = bool(rt and wrt and (abs(rt[0] - r[0]) > 1e-9 or abs(wrt[0] - wr[0]) > 1e-9))
        if rec['tolerant_fit_differs']:
            rec['gap_tol'] = S0 + (wrt[0] - S0) / n - rt[0]
        # ---- scoring: read the event's own print only now
        pr = P[fu].get(d)
        rec.update(status='DECIDED', why='')
        rec['print_src'] = pr.src if pr else ''
        if pr is None:
            rec['status'] = 'PENDING (no print on file)'; out.append(rec); continue
        rec.update(print_lo=pr.lo, print_hi=pr.hi, print_mid=pr.mid_c, print_minus_cD=pr.mid_c - r[0])
        yes = pr.yes(m['strike']['floor'])
        if yes is None: rec['status'] = 'UNSCORABLE (print bracket straddles the rung)'; out.append(rec); continue
        rec['outcome'] = 'YES' if yes else 'NO'
        o = 1.0 if yes else 0.0
        pnl_yes = o - px_yes - fee_pc(px_yes); pnl_no = (1 - o) - px_no - fee_pc(px_no)
        rec['pnl_yes_c'], rec['pnl_no_c'] = 100 * pnl_yes, 100 * pnl_no
        rec['print_minus_Wint'] = pr.mid_c - rec['Wint']; rec['print_minus_S0'] = pr.mid_c - S0
        rec['side_gap_ok'] = ((pr.mid_c - r[0]) > 0) == (g > 0) if (pr.mid_c - r[0]) != 0 else None   # "print on the Wint side of cD" (rung-free)
        rec['status'] = 'SCORED'
        if rec['fires']:
            rec['side_right'] = (rec['side'] == rec['outcome'])
            rec['net_c'] = rec['pnl_yes_c'] if g > 0 else rec['pnl_no_c']
            lp = 1 if (S0 - r[0]) > 0 else -1                 # replay convention: tie -> NO
            rec['lastprint_side'] = 'YES' if lp > 0 else 'NO'
            rec['lastprint_right'] = (rec['lastprint_side'] == rec['outcome'])
            rec['lastprint_net_c'] = rec['pnl_yes_c'] if lp > 0 else rec['pnl_no_c']
            rec['opp_side'] = 'NO' if g > 0 else 'YES'
            rec['opp_net_c'] = rec['pnl_no_c'] if g > 0 else rec['pnl_yes_c']
        out.append(rec)
    return out

# ---------------------------------------------------------------- stats helpers
def binom_tail(n, k, p):            # P(X >= k)
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))
def _pmf(n, p):
    lp, lq = math.log(p), math.log(1 - p)
    return [math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq) for i in range(n + 1)]
def _suffix(pm):
    out = [0.0] * (len(pm) + 1)
    for i in range(len(pm) - 1, -1, -1): out[i] = out[i + 1] + pm[i]
    return out
def wilson(k, n, z=1.6449):         # one-sided 95% lower bound
    if n == 0: return float('nan')
    ph = k / n; den = 1 + z * z / n
    return (ph + z * z / (2 * n) - z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n))) / den
def min_n(p1, p0=0.5, alpha=0.05, power=0.80, nmax=1500):
    """smallest n whose exact one-sided binomial test of p0 (reject if X >= c, c the smallest count with size <= alpha) has power >= `power` at true p1"""
    for n in range(1, nmax + 1):
        s0 = _suffix(_pmf(n, p0)); c = next((c for c in range(n + 1) if s0[c] <= alpha), None)
        if c is None: continue
        if _suffix(_pmf(n, p1))[c] >= power: return n, c
    return None, None
def perm_exact(pnl_pairs, labels=None):
    """pnl_pairs: list of (pnl_if_YES, pnl_if_NO, rule_side_is_yes). Enumerate all 2^n side assignments."""
    n = len(pnl_pairs); obs_hits = sum((y > 0 if s else no > 0) for y, no, s in pnl_pairs)
    obs_mean = mean((y if s else no) for y, no, s in pnl_pairs)
    cnt_h = cnt_m = 0; tot = 2 ** n
    for bits in itertools.product((0, 1), repeat=n):
        h = sum((pnl_pairs[i][0] > 0 if b else pnl_pairs[i][1] > 0) for i, b in enumerate(bits))
        mu = mean((pnl_pairs[i][0] if b else pnl_pairs[i][1]) for i, b in enumerate(bits))
        cnt_h += h >= obs_hits; cnt_m += mu >= obs_mean - 1e-9
    return obs_hits, n, cnt_h, cnt_m, tot

def fmt(v, f='%.2f'):
    return '' if v is None else (f % v if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v))

COLS = ['fuel', 'event', 'date', 'cluster', 'class', 'status', 'first_seen_utc', 'frame_utc', 'tick_n', 'snapshot_file', 'lead_h', 'usable_delay_min',
        'S0_c', 'S0_date', 'S0_ledger_settle_utc', 'S0_in_ledger_at_frame', 'cD_c', 'cW_c', 'weekly_event', 'n_days', 'Wint_c', 'gap_c', 'fires', 'side', 'rung', 'bid', 'ask', 'touch_size', 'lot25_fills',
        'spread_c', 'px', 'fee_per_contract_c', 'print_lo', 'print_hi', 'print_mid_c', 'print_source', 'outcome', 'side_right', 'net_c',
        'print_minus_cD_c', 'wint_side_ok(rung-free)', 'lastprint_side', 'lastprint_right', 'lastprint_net_c', 'opp_net_c', 'gap_if_S0_is_d-2_c', 'gap_tolerant_fit_c', 'note']
def row_of(r):
    g = r.get
    return [r['fuel'], r['event'], r['date'].isoformat(), r['date'].isoformat(), g('class', ''), r['status'],
            iso(r['first_seen_ts']), iso(g('frame_ts')) if g('frame_ts') else '', fmt(g('tick_n'), '%d'), g('frame_file', ''), fmt(g('lead_h'), '%.1f'), fmt(g('usable_delay_min'), '%.0f'),
            fmt(g('S0')), g('s0_date').isoformat() if g('s0_date') else '', iso(g('s0_settle_ts')) if g('s0_settle_ts') else '', '' if g('s0_in_ledger_at_frame') is None else ('Y' if g('s0_in_ledger_at_frame') else 'N'), fmt(g('cD')), fmt(g('cW')), g('w_event', ''), fmt(g('n'), '%d'), fmt(g('Wint')), fmt(g('gap'), '%+.2f'),
            '' if g('fires') is None else ('Y' if g('fires') else 'N'), g('side', ''), fmt(g('rung'), '%.4f'), fmt(g('bid')), fmt(g('ask')), fmt(g('touch_size'), '%.0f'),
            '' if g('lot_fills') is None else ('Y' if g('lot_fills') else 'N'), fmt(g('spread_c'), '%.0f'), fmt(g('px')),
            fmt(100 * g('fee_pc'), '%.3f') if g('fee_pc') is not None else '', fmt(g('print_lo'), '%.4f'), fmt(g('print_hi'), '%.4f'), fmt(g('print_mid'), '%.2f'), g('print_src', ''),
            g('outcome', ''), '' if g('side_right') is None else ('Y' if g('side_right') else 'N'), fmt(g('net_c'), '%+.1f'), fmt(g('print_minus_cD'), '%+.2f'),
            '' if g('side_gap_ok') is None else ('Y' if g('side_gap_ok') else 'N'), g('lastprint_side', ''),
            '' if g('lastprint_right') is None else ('Y' if g('lastprint_right') else 'N'), fmt(g('lastprint_net_c'), '%+.1f'), fmt(g('opp_net_c'), '%+.1f'),
            fmt(g('gap_s0d2'), '%+.2f'), fmt(g('gap_tol'), '%+.2f'), r.get('why', '')]

def main():
    print('SPREADMR-211 forward scorer. repo root:', ROOT)
    print(check_fees())
    ticks = load_ticks(); P, notes = load_prints(); frames = load_frames()
    print('frames loaded: %d  (%s .. %s)' % (len(frames), iso(frames[0][0]), iso(frames[-1][0])))
    for fu in P:
        ds = sorted(P[fu]); print('prints %s: %d days, latest %s %s' % (fu, len(ds), ds[-1], P[fu][ds[-1]].src))
    for n_ in notes: print(n_)
    SETTLED_RAW = json.load(open(os.path.join(ROOT, 'data', 'meta', 'settled.json')))
    recs = find_trades(frames, P, ticks)

    # ------------- table
    with open(os.path.join(HERE, 'results_table.csv'), 'w', newline='') as fh:
        w = csv.writer(fh); w.writerow(COLS)
        for r in recs: w.writerow(row_of(r))
    with open(os.path.join(HERE, 'results_table.md'), 'w') as fh:
        fh.write('# SPREADMR-211 per-event table (generated by scorer.py; measurement only, no edge claim)\n\n')
        fh.write('Frozen rule: gap = Wint - cD at the first frame >= 12 h before close with a daily and a next-weekly fit; fire if |gap| >= 0.30c; YES at ask if gap>0, NO at 1-bid if gap<0, rung = two-sided rung with mid nearest 0.5; lot 25; fee ceil(0.07*C*p*(1-p))/C. Cents unless stated.\n\n')
        sel = ['fuel', 'event', 'class', 'status', 'frame_utc', 'tick_n', 'lead_h', 'S0_c', 'cD_c', 'cW_c', 'n_days', 'Wint_c', 'gap_c', 'side', 'rung', 'bid', 'ask', 'touch_size', 'px', 'fee_per_contract_c', 'print_mid_c', 'outcome', 'side_right', 'net_c', 'lastprint_net_c', 'opp_net_c', 'print_source', 'note']
        ix = [COLS.index(c) for c in sel]
        fh.write('| ' + ' | '.join(sel) + ' |\n|' + '---|' * len(sel) + '\n')
        for r in recs:
            rw = row_of(r); fh.write('| ' + ' | '.join((rw[i] or '-').replace('|', '/') for i in ix) + ' |\n')
        fh.write('\nNot usable / no decision rows carry their reason in results_table.csv column `note`.\n')

    print('\n== PER EVENT (D events found in the ledger) ==')
    for r in recs:
        if r['status'] in ('NOT_USABLE',) or 'frame_ts' not in r:
            print('%-6s %-10s %-26s %s' % (r['fuel'], r['event'], r['status'], r.get('why', ''))); continue
        line = '%-6s %-10s %-16s %-26s frame %s tick %s lead %.1fh S0 %.2f cD %.2f cW %.2f n %s Wint %.2f gap %+.2f' % (
            r['fuel'], r['event'], r['class'], r['status'], iso(r['frame_ts'])[5:16], r.get('tick_n'), r['lead_h'], r.get('S0', float('nan')), r['cD'], r['cW'], r.get('n'), r.get('Wint', float('nan')), r.get('gap', float('nan')))
        if r.get('fires'):
            line += ' | %s %.3f bid/ask %.2f/%.2f size %.0f px %.2f fee/c %.3f' % (r['side'], r['rung'], r['bid'], r['ask'], r['touch_size'], r['px'], 100 * r['fee_pc'])
            if 'net_c' in r: line += ' | print %.2f %s side_right=%s net %+.1fc | last-print %s %+.1fc | opposite %+.1fc' % (r['print_mid'], r['outcome'], r['side_right'], r['net_c'], r['lastprint_side'], r['lastprint_net_c'], r['opp_net_c'])
        elif 'gap' in r: line += ' | does not fire'
        print(line)

    # ------------- per-frame fit diagnostics for events with no decision (why the rule could not fire)
    def rungs_ok(rows, tol):
        return sum(1 for k, b, a in rows if b is not None and a is not None and a - b <= 0.04 + tol and 0.04 < (b + a) / 2 < 0.96)
    print('\n== FIT DIAGNOSTIC for events with NO decision: per frame with lead >= 12 h: usable rungs (>=3 needed) strict | with 1e-9 spread tolerance ==')
    for r in recs:
        if 'frame_ts' in r: continue
        fu, e = r['fuel'], 'K:' + r['event'] if not r['event'].startswith('K:') else r['event']
        sd, sw = FUELS[fu]; d = r['date']
        print(' %s %s' % (fu, r['event']))
        for ts, fn, by in frames:
            k = (fu, sd, e)
            if k not in by: continue
            lead = (r['close_ts'] - ts) / 3600
            if lead < LEAD_MIN_H: break
            best = None
            for (f3, s3, e3), v3 in by.items():
                if f3 == fu and s3 == sw and evdate(e3) > d and v3['close'] > ts:
                    if best is None or evdate(e3) < evdate(best[0]): best = (e3, v3)
            print('   %s lead %5.1fh daily rungs %d | %d   next weekly %s rungs %s | %s' % (iso(ts)[5:16], lead, rungs_ok(by[k]['rows'], 0), rungs_ok(by[k]['rows'], 1e-9), best[0].split(':')[-1] if best else '-',
                  rungs_ok(best[1]['rows'], 0) if best else '-', rungs_ok(best[1]['rows'], 1e-9) if best else '-'))
    # ------------- informational variant: same rule, spread filter with a 1e-9 float tolerance (NOT the frozen rule; never counted below)
    alt = find_trades(frames, P, ticks, tol=1e-9)
    print('\n== INFORMATIONAL VARIANT (not the frozen rule): spread <= 0.04 + 1e-9 (the registered float compare drops 4c-wide rungs such as 0.14-0.10) ==')
    for a in alt:
        b = next(q for q in recs if q['fuel'] == a['fuel'] and q['event'] == a['event'])
        same = ('frame_ts' in a) == ('frame_ts' in b) and ('frame_ts' not in a or (a['frame_ts'] == b['frame_ts'] and a.get('side') == b.get('side') and abs(a['gap'] - b['gap']) < 1e-9))
        if same: continue
        if 'frame_ts' not in a: print('  %s %s: variant also has no decision' % (a['fuel'], a['event'])); continue
        print('  %s %s DIFFERS: variant frame %s tick %s gap %s fires %s side %s rung %s bid/ask %s/%s px %s | strict: %s' % (a['fuel'], a['event'], iso(a['frame_ts']), a.get('tick_n'), fmt(a.get('gap'), '%+.2f'), a.get('fires'), a.get('side'),
              fmt(a.get('rung'), '%.4f'), fmt(a.get('bid')), fmt(a.get('ask')), fmt(a.get('px')), ('frame ' + iso(b['frame_ts']) + ' gap %+.2f' % b['gap']) if 'frame_ts' in b else b['status']))
        if a.get('net_c') is not None: print('      variant scored: print %.2f %s net %+.1fc' % (a['print_mid'], a['outcome'], a['net_c']))
    print('  (every event not listed above is identical under both spread filters)')

    # ------------- groups
    fired = [r for r in recs if r.get('fires')]
    scored = [r for r in fired if r['status'] == 'SCORED']
    def block(name, rs):
        print('\n== %s ==' % name)
        if not rs: print('  no scored fired trades'); return
        hits = sum(r['side_right'] for r in rs); lp = sum(r['lastprint_right'] for r in rs); opp = len(rs) - hits
        clusters = sorted({r['date'] for r in rs})
        print('  fired+scored trades %d | independent date clusters %d (%s)' % (len(rs), len(clusters), ', '.join(c.isoformat() for c in clusters)))
        print('  sides right (rule): %d/%d | mean net %+.1fc/contract | median %+.1fc' % (hits, len(rs), mean(r['net_c'] for r in rs), median(r['net_c'] for r in rs)))
        print('  placebo last-print sign: %d/%d mean net %+.1fc | opposite of rule: %d/%d mean net %+.1fc' % (lp, len(rs), mean(r['lastprint_net_c'] for r in rs), opp, len(rs), mean(r['opp_net_c'] for r in rs)))
        print('  one-sided binomial P(X>=%d | n=%d, p=.5) = %.4f (treats trades as independent; they are not: gas+diesel of a date share the AAA move)' % (hits, len(rs), binom_tail(len(rs), hits, 0.5)))
        pairs = [(r['pnl_yes_c'], r['pnl_no_c'], r['side'] == 'YES') for r in rs]
        oh, n_, ch, cm, tot = perm_exact(pairs)
        print('  exact side-shuffle over all 2^%d = %d assignments (same rungs, prices, fees): P(hits >= %d) = %d/%d = %.4f ; P(mean net >= observed) = %d/%d = %.4f' % (n_, tot, oh, ch, tot, ch / tot, cm, tot, cm / tot))
        # cluster-level: flip all sides of a date together
        byd = {}
        for r in rs: byd.setdefault(r['date'], []).append(r)
        ks = sorted(byd); obs_h = sum(r['side_right'] for r in rs); obs_m = mean(r['net_c'] for r in rs)
        ch2 = cm2 = 0
        for bits in itertools.product((0, 1), repeat=len(ks)):
            hh = 0; vals = []
            for b, k in zip(bits, ks):
                for r in byd[k]:
                    v = r['net_c'] if not b else (r['opp_net_c'])
                    vals.append(v); hh += (not r['side_right']) if b else r['side_right']
            ch2 += hh >= obs_h; cm2 += mean(vals) >= obs_m - 1e-9
        print('  exact cluster-level shuffle over 2^%d = %d assignments (all sides of a date flipped together): P(hits >= %d) = %d/%d = %.4f ; P(mean net >= observed) = %d/%d = %.4f' % (len(ks), 2 ** len(ks), obs_h, ch2, 2 ** len(ks), ch2 / 2 ** len(ks), cm2, 2 ** len(ks), cm2 / 2 ** len(ks)))
        # break-even
        pxs = [r['px'] for r in rs]; fees = [r['fee_pc'] for r in rs]; hs = [r['spread_c'] for r in rs]
        be = [p + f for p, f in zip(pxs, fees)]
        mids = [(r['bid'] + r['ask']) / 2 if r['side'] == 'YES' else 1 - (r['bid'] + r['ask']) / 2 for r in rs]
        print('  break-even hit rate after fee + touch spread (= price paid + fee, per trade): mean %.3f, median %.3f, range %.3f-%.3f' % (mean(be), median(be), min(be), max(be)))
        print('    decomposition (mean, cents): mid %.1f + half-spread %.1f + fee %.2f = %.1f  ; observed hit rate %.3f ; observed hit rate - break-even = %+.3f' % (100 * mean(mids), mean(100 * (p - m_) for p, m_ in zip(pxs, mids)), 100 * mean(fees), 100 * mean(be), hits / len(rs), hits / len(rs) - mean(be)))
        late = [r for r in rs if r.get('s0_in_ledger_at_frame') is False]; unk = [r for r in rs if r.get('s0_in_ledger_at_frame') is None]
        print('  S0 look-ahead flag: S0 event settlement recorded by the ledger AFTER the decision frame in %d of %d trades %s; not in settled.json (cannot tell) in %d' % (
            len(late), len(rs), [(r['fuel'], r['event'][-7:], iso(r['frame_ts'])[11:16] + ' < ' + iso(r['s0_settle_ts'])[11:16]) for r in late], len(unk)))
        sj_ = SETTLED_RAW
        xc = [(r['fuel'], r['event'][-7:], r['rung_id'] in sj_, (sj_[r['rung_id']][0] == 1.0) == (r['outcome'] == 'YES') if r['rung_id'] in sj_ else None) for r in rs]
        print('  outcome cross-check of the traded rung against data/meta/settled.json (rung present, agrees): %s' % xc)
        thin = [r for r in rs if not r['lot_fills']]
        print('  trades whose displayed touch size < the 25-lot: %d of %d %s' % (len(thin), len(rs), [(r['fuel'], r['event'], r['touch_size']) for r in thin]))
    insample = [r for r in scored if r['class'] == 'IN_SAMPLE']
    blind = [r for r in scored if r['class'] == 'PRE_CUTOFF_OUTCOME_BLIND']
    fwd = [r for r in scored if r['class'] == 'FORWARD_FROZEN']
    block('A. IN_SAMPLE (events the idea\'s author scored: 12-21..12-23)', insample)
    block('B. PRE_CUTOFF_OUTCOME_BLIND (D-24: frame before the idea\'s data cut, print unknown to the author; NOT in the frozen sample)', blind)
    block('C. FORWARD_FROZEN (events listed >= 2026-12-24 13:00Z: the idea\'s own kill-condition sample)', fwd)
    block('D. ALL scored fired trades in the ledger (A+B+C; the only honest one-line number is its cluster count)', scored)
    block('E. A+B, i.e. everything NOT in the frozen forward sample, in-sample rows included', insample + blind)
    dec = [r for r in recs if r['status'] == 'SCORED']
    if dec:
        print('\n== CLAIM-LEVEL, rung-free (all decided+scored events, whatever |gap|): does the print land on the Wint side of cD? ==')
        ok = [r for r in dec if r.get('side_gap_ok') is not None]
        print('  sign(print - cD) == sign(gap): %d/%d events on %d date clusters ; of those with |gap| >= 0.30: %d/%d' % (sum(r['side_gap_ok'] for r in ok), len(ok), len({r['date'] for r in ok}),
              sum(r['side_gap_ok'] for r in ok if r['fires']), len([r for r in ok if r['fires']])))
        print('  mean |print - cD| %.2fc | mean |print - Wint| %.2fc | mean |print - S0| %.2fc  (n=%d; cD = the listing ladder centre, Wint = the weekly-interpolated forecast, S0 = last print)' % (
            mean(abs(r['print_minus_cD']) for r in dec), mean(abs(r['print_minus_Wint']) for r in dec), mean(abs(r['print_minus_S0']) for r in dec), len(dec)))
        for r in dec: print('   %-6s %s gap %+.2f | print-cD %+.2f print-Wint %+.2f print-S0 %+.2f' % (r['fuel'], r['event'][-7:], r['gap'], r['print_minus_cD'], r['print_minus_Wint'], r['print_minus_S0']))
    pend = [r for r in recs if r['status'].startswith('PENDING') or r['status'] == 'NO_S0']
    print('\n== PENDING / UNSCORED (decided from frame data, no print on file yet) ==')
    for r in pend:
        print('  %s %s class %s frame %s tick %s gap %s fires %s side %s rung %s px %s' % (r['fuel'], r['event'], r.get('class'), iso(r['frame_ts']) if 'frame_ts' in r else '-', r.get('tick_n'), fmt(r.get('gap'), '%+.2f'), r.get('fires'), r.get('side'), fmt(r.get('rung'), '%.4f'), fmt(r.get('px'))))
    print('events in table: %d ; usable %d ; fired %d ; fired+scored %d ; fired+pending %d' % (len(recs), sum('frame_ts' in r for r in recs), len(fired), len(scored), len([r for r in fired if r['status'] != 'SCORED'])))

    # ------------- power
    rs = scored
    print('\n== POWER (independent date clusters needed). Sample is TINY: %d scored fired trades on %d date clusters ==' % (len(rs), len({r['date'] for r in rs})))
    if rs:
        k = sum(r['side_right'] for r in rs); n_ = len(rs); ncl = len({r['date'] for r in rs})
        be = mean(r['px'] + r['fee_pc'] for r in rs)
        print('observed: %d/%d sides right (rate %.3f), 95%% one-sided Wilson lower bound %.3f; mean break-even %.3f' % (k, n_, k / n_, wilson(k, n_), be))
        print('trades per cluster observed: %.2f' % (n_ / ncl))
        print('streak arithmetic: all-correct needs 5 independent clusters for one-sided p = 0.5^5 = %.4f < 0.05 (4 -> %.4f); one miss then needs 8 of 9 -> p=%.4f' % (0.5 ** 5, 0.5 ** 4, binom_tail(9, 8, .5)))
        print('exact one-sided binomial, alpha 0.05, power 0.80 -- smallest n INDEPENDENT trials (reject if X >= c):')
        print('   true hit rate | vs H0 p=0.50 : n (c) | vs H0 p=break-even %.3f : n (c)' % be)
        for p1 in sorted({0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.90, round(wilson(k, n_), 3), round(k / n_, 3)}):
            if p1 >= 1.0:
                a = (5, 5); nb = math.ceil(math.log(0.05) / math.log(be)); b = (nb, nb)
            else: a = min_n(p1, 0.5); b = min_n(p1, be) if p1 > be else (None, None)
            print('   %.3f         | %s | %s' % (p1, ('%d (%d)' % a) if a[0] else '> 1500', ('%d (%d)' % b) if b[0] else ('> 1500 (p1 barely above break-even)' if p1 > be else 'n/a (p1 <= break-even)')))
        print('   (p1 = 1.000 row: with a true hit rate of 1 five clusters suffice; real hit rates are below 1, so read the 0.70-0.80 rows. The observed %d/%d on %d clusters is' % (k, n_, ncl))
        print('    compatible with any true rate above about %.2f; it cannot distinguish 0.60 from 0.90.)' % wilson(k, n_, 1.6449))
        print('the idea\'s PASS rule (>= 15 of 20 sides): P(pass | true p) = ' + ', '.join('p=%.2f: %.3f' % (p, binom_tail(20, 15, p)) for p in (0.5, 0.6, 0.65, 0.7, 0.75, 0.8)))
        print('the idea\'s KILL rule (<= 12 of 20): P(kill | true p) = ' + ', '.join('p=%.2f: %.3f' % (p, 1 - binom_tail(20, 13, p)) for p in (0.5, 0.6, 0.65, 0.7, 0.75, 0.8)))
        first_usable = min(r['date'] for r in recs if 'frame_ts' in r)
        elig = [r for r in recs if r['date'] >= first_usable]      # fuel-events from the first date a next weekly existed
        fr = len(fired) / len(elig); cl_per_day = fr * 2 / (n_ / ncl)
        print('coverage: %d fuel-events dated %s or later (a next weekly was listed), %d decidable, %d fired -> fire rate %.2f per fuel-event, about %.2f trades and %.2f independent date clusters per calendar day' % (
            len(elig), first_usable, sum('frame_ts' in r for r in elig), len(fired), fr, 2 * fr, cl_per_day))
        print('  => about %.0f days to 20 fired trades (the idea\'s evaluation count), about %.0f days to 15 independent date clusters; the replay\'s rate, not a forecast of it' % (20 / (2 * fr), 15 / cl_per_day))

    # ------------- pre-registration record: events whose own print is not on file yet (decided from frame data only)
    print('\n== PRE-REGISTRATION RECORD: events whose own print is not on file (nothing below uses any print of the event itself) ==')
    for r in recs:
        fu = r['fuel']; d = r['date']
        if d in P[fu]: continue
        sd, sw = FUELS[fu]; e = r['event'] if r['event'].startswith('K:') else 'K:' + r['event']
        fr0 = next(x for x in frames if x[0] == r['first_seen_ts'])
        ts0, fn0, by0 = fr0
        s0d, s0p = last_print_before(P, fu, d)
        print('-- %s %s | listing frame (first frame holding the event) %s | tick n=%s (ticks.jsonl ts %d) | snapshot %s | lead %.2f h' % (fu, r['event'], iso(ts0), (ticks.get(int(ts0)) or {}).get('n'), int(ts0), fn0, (r['close_ts'] - ts0) / 3600))
        print('   S0 = last print dated before %s = %s (%s): %.4f-%.4f, bracket mid %.2fc, source %s' % (d, s0d, 'd-1' if s0d == d - datetime.timedelta(1) else 'NOT d-1', s0p.lo, s0p.hi, s0p.mid_c, s0p.src))
        sts = settle_ts_map().get((sd, '%02d%s%02d' % (s0d.year % 100, list(MON)[s0d.month - 1], s0d.day)))
        print('   ledger first recorded the settlement of the S0 event at %s -> %s the listing frame (%.0f min)' % (iso(sts) if sts else 'n/a', 'AFTER' if sts and sts > ts0 else 'before', ((sts - ts0) / 60) if sts else float('nan')))
        k = (fu, sd, e)
        rg = [m for m in by0[k]['mk'] if m.get('yb') is not None and m.get('ya') is not None]
        mm = min(rg, key=lambda m: abs((m['yb'] + m['ya']) / 2 - 0.5))
        print('   listing-frame rung nearest mid 0.5: %.4f bid/ask %.2f/%.2f sizes %.0f/%.0f (YES px %.2f, NO px %.2f)' % (mm['strike']['floor'], mm['yb'], mm['ya'], mm['ybs'], mm['yas'], mm['ya'], 1 - mm['yb']))
        for lab, tl in (('STRICT (frozen rule)', 0.0), ('1e-9 spread tolerance (informational)', 1e-9)):
            rd = fit(by0[k]['rows'], maxsp=0.04 + tl)
            best = None
            for (f3, s3, e3), v3 in by0.items():
                if f3 == fu and s3 == sw and evdate(e3) > d and v3['close'] > ts0:
                    if best is None or evdate(e3) < evdate(best[0]): best = (e3, v3)
            rw = fit(best[1]['rows'], maxsp=0.04 + tl) if best else None
            line = '   [%s] daily fit: %s | next weekly %s fit: %s' % (lab, ('cD %.2fc, %d rungs' % (rd[0], rd[2])) if rd else 'NONE (<3 usable rungs)', best[0].split(':')[-1] if best else '-', ('cW %.2fc, %d rungs' % (rw[0], rw[2])) if rw else 'NONE')
            if rd and rw:
                nn = (evdate(best[0]) - s0d).days; wint = s0p.mid_c + (rw[0] - s0p.mid_c) / nn; gp = wint - rd[0]
                line += ' | n %d Wint %.2f gap %+.2f -> %s' % (nn, wint, gp, ('FIRES: %s' % ('YES at ask %.2f' % mm['ya'] if gp > 0 else 'NO at %.2f' % (1 - mm['yb']))) if abs(gp) >= THRESH_C else 'no trade (|gap| < 0.30c)')
                p2 = P[fu].get(s0d - datetime.timedelta(1))
                if p2 is not None:
                    g2 = p2.mid_c + (rw[0] - p2.mid_c) / (nn + 1) - rd[0]
                    px2 = mm['ya'] if g2 > 0 else 1 - mm['yb']
                    line += '\n      sensitivity, S0 = the print before S0 (%.2fc, n+1): gap %+.2f -> %s' % (p2.mid_c, g2, ('would fire: %s at %.2f, fee/contract %.3fc (C=25); net if that side wins %+.1fc, if it loses %+.1fc' % ('YES' if g2 > 0 else 'NO', px2, 100 * fee_pc(px2), 100 * (1 - px2 - fee_pc(px2)), 100 * (-px2 - fee_pc(px2)))) if abs(g2) >= THRESH_C else 'no trade')
            print(line)
        dec = next((q for q in recs if q is r), r)
        if 'frame_ts' in r: print('   RULE DECISION (strict, first usable frame %s tick %s): gap %+.2f fires %s side %s' % (iso(r['frame_ts']), r.get('tick_n'), r['gap'], r['fires'], r['side'] or '-'))
        else: print('   RULE DECISION (strict): NO TRADE - no frame with lead >= 12 h (13:11Z..%s) had both a daily fit and a next-weekly fit; see the FIT DIAGNOSTIC table' % (iso(r['close_ts'] - 12 * 3600)[11:16] + 'Z'))
        a = next(q for q in alt if q['fuel'] == fu and q['event'] == r['event'])
        print('   informational variant decision (1e-9 tolerance): %s' % (('frame %s tick %s gap %+.2f fires %s' % (iso(a['frame_ts']), a.get('tick_n'), a['gap'], a['fires'])) if 'frame_ts' in a else 'no usable frame either'))

    # ------------- reproduction of the idea's first replay
    print('\n== REPRODUCTION of the idea\'s first replay (research/notes/spreadmr-211-rule-replay.out.txt) ==')
    rp = os.path.join(ROOT, 'research', 'notes', 'spreadmr-211-rule-replay.out.txt')
    exp = {}
    for l in open(rp):
        m = re.match(r'(gas|diesel) DEC(\d\d) touch size (\d+) contracts; lead ([\d.]+)h gap ([+-][\d.]+)c rung ([\d.]+) bid/ask ([\d.]+)/([\d.]+) side (YES|NO) px ([\d.]+) outcome\(print>k\)=(\d)\s+net ([+-][\d.]+)c', l)
        if m: exp[(m.group(1), 'DEC' + m.group(2))] = dict(size=int(m.group(3)), lead=float(m.group(4)), gap=float(m.group(5)), rung=float(m.group(6)), bid=float(m.group(7)), ask=float(m.group(8)), side=m.group(9), px=float(m.group(10)), o=int(m.group(11)), net=float(m.group(12)))
        m = re.match(r'(gas|diesel) DEC(\d\d) gap ([+-][\d.]+) c: rule does not fire', l)
        if m: exp[(m.group(1), 'DEC' + m.group(2))] = dict(nofire=True, gap=float(m.group(3)))
    bad = 0
    for (fu, e), x in sorted(exp.items()):
        r = next((q for q in recs if q['fuel'] == fu and q['event'].endswith(e) and 'frame_ts' in q), None)
        if r is None: print('  %s %s: NOT PRODUCED by scorer' % (fu, e)); bad += 1; continue
        if x.get('nofire'):
            ok = (not r['fires']) and abs(r['gap'] - x['gap']) < 0.006
            print('  %s %s idea: gap %+.2f no fire | scorer: gap %+.2f fires=%s -> %s' % (fu, e, x['gap'], r['gap'], r['fires'], 'MATCH' if ok else 'MISMATCH'))
        else:
            ok = (r['fires'] and r['side'] == x['side'] and abs(r['gap'] - x['gap']) < 0.006 and abs(r['rung'] - x['rung']) < 1e-9 and abs(r['px'] - x['px']) < 1e-9
                  and abs(r['net_c'] - x['net']) < 0.06 and int(r['touch_size']) == x['size'] and abs(r['lead_h'] - x['lead']) < 0.06 and (1 if r['outcome'] == 'YES' else 0) == x['o'])
            print('  %s %s idea: %s %.3f px %.2f gap %+.2f size %d net %+.1f | scorer: %s %.3f px %.2f gap %+.2f size %.0f net %+.1f -> %s' % (fu, e, x['side'], x['rung'], x['px'], x['gap'], x['size'], x['net'], r['side'], r['rung'], r['px'], r['gap'], r['touch_size'], r['net_c'], 'MATCH' if ok else 'MISMATCH'))
        bad += (not ok)
    print('  REPRODUCTION: %s (%d of %d idea lines matched)' % ('EXACT' if bad == 0 and exp else 'NOT EXACT', len(exp) - bad, len(exp)))

if __name__ == '__main__':
    main()
