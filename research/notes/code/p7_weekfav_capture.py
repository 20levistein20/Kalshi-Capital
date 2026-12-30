#!/usr/bin/env python3
"""P7 WEEKFAV-701 freeze capture and scorer.  READ-ONLY on the ledger; writes ONE new JSON file (the capture) and only when asked.

  python3 -I research/notes/code/p7_weekfav_capture.py                          # capture the closes of 2026-12-31 (UTC date of the close); writes research/notes/p7-weekfav-capture-2026-12-31.json
  python3 -I research/notes/code/p7_weekfav_capture.py --day 2026-12-24 --out /path/x.json     # dry run on a past close day (any --out; --out - prints only)
  (a capture is written only when the ledger's last frame is past close-2h of the last close in range, or with --allow-partial; an existing file is not overwritten without --force)
  python3 -I research/notes/code/p7_weekfav_capture.py --from 2027-01-04T00:00Z --to 2027-01-04T12:00Z   # an explicit close window
  python3 -I research/notes/code/p7_weekfav_capture.py --score research/notes/p7-weekfav-capture-2026-12-31.json [more captures ...]   # after settlement

PRE-REGISTERED RULE (research/notes/p7-weekly-favourite-late-2026-12-30.md, "Fixed rule" and "Pre-registered next step"; research/ideas/WEEKFAV-701.md):
  series: the eight weekly ladders KXCOPPERW, KXWTIW, KXBRENTW, KXNATGASW, KXGOLDW, KXSILVERW, KXAAAGASW, KXDIESELW (p7_weekly_favourite_pooled.py's list W;
          KXCOPPERW is P7's, the other seven are other desks' series: recorded for the pool, no claim filed on them).
  frame:  "the frame nearest to 3 h before the close" of each (series, close), among recorded frames 2 <= h < 6 before it (30-minute frames and near-close
          frames alike; a near-close frame is partial but carries the displayed size).  `--pick last` takes the last frame of the window instead (the
          12-30 note's backtest convention) and is NOT the pre-registered pick.
  cell:   rungs with YES mid 75-90c (75 <= mid < 90, the band convention of the 12-30 scripts), two-sided, spread <= 5c ("Fixed rule": "two-sided, spread <= 5c").
          Rungs in the band with a wider spread are listed under `excluded_wide` and are NOT bets.
  record: ask, displayed size at the ask (and the bid size), spread, hours to close.  One bet = one (series, event); its rungs are averaged ("Count by (series, close)").
  fee:    taker; the evidence scripts' rule ceil(0.07*100*p*(1-p)) cents per contract (primary, the stricter) and the engine's lot-of-100 rounding (secondary).
Nothing here edits a frozen file, an order, a bot or a threshold.  No network, no account tool, no random numbers.
"""
import datetime as dt
import hashlib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p7_scorekit_common as C  # noqa: E402
from engine import fees as ENG_FEES  # noqa: E402

panel = C.panel
D = str(C.DATA)
ROOT = C.ROOT
NOTE = "research/notes/p7-weekly-favourite-late-2026-12-30.md"
IDEA = "research/ideas/WEEKFAV-701.md"
SERIES = ["KXCOPPERW", "KXWTIW", "KXBRENTW", "KXNATGASW", "KXGOLDW", "KXSILVERW", "KXAAAGASW", "KXDIESELW"]
BAND = (75.0, 90.0)                 # YES mid in cents, lower bound inclusive, upper exclusive
MAX_SPREAD = 0.05
WINDOW_H = (2.0, 6.0)
TARGET_H = 3.0
DEFAULT_DAY = "2026-12-31"
SIZE_FLOOR = 10
N_FLIP = 20
MEAN_FLIP_C = 3.0
DEADLINE = "2027-02-15"

# Verbatim rule texts (whitespace-normalised on comparison with the files, which wrap lines).
FLIP_VERBATIM = ("The cell flips to a LEAD only if, after >= 20 weekly closes with the displayed size (not the candle) at the quote taken and at least one losing bet in the pool, "
                 "the mean stays > +3c with a one-sided 95% bound on the loss rate below the break-even rate; it dies at the first week in which two or more series lose a favourite "
                 "or the displayed size at the ask is under 10 contracts in half of the bets. Until then: no bot, no seat.")
KILL_VERBATIM = ("Dead at the first week in which two or more weekly series lose a 75-90c favourite in the window, or when the displayed size at the ask is under 10 contracts in half of 12 recorded "
                 "bets, or by 2027-02-15 if fewer than 20 weekly closes have been scored on recorded books. No seat before 20 closes and one observed loss.")
COUNT_VERBATIM = "Score each bet at the settle. Count by (series, close)."
RECORD_VERBATIM = ("For every weekly series in the recorded universe take the frame nearest to 3 h before the close and record: rungs with YES mid 75-90c, ask and displayed size, spread.")
NOT_CAPTURED_INFO = ["KXEIACRUDEW", "KXHORMUZWEEKLY", "KXTTFW"]      # weekly-named series in the recorded universe that are not among the eight


def norm(t):
    return re.sub(r"\s+", " ", t).strip()


def verbatim_check(rel, text):
    p = ROOT / rel
    ok = p.exists() and norm(text) in norm(p.read_text())
    return ok


# ----------------------------------------------------------------------------------------------------------- fees and statistics
def fee_rule_c(p):
    """The evidence scripts' fee: 0.07*100*p*(1-p) cents rounded UP to a whole cent PER CONTRACT (conservative against a lot of 100)."""
    return math.ceil(0.07 * 100 * p * (1 - p) - 1e-9)


def fee_lot_c(p, mult=1.0):
    """The engine's rule over a lot of 100 contracts (engine/fees.py), in cents per contract."""
    return ENG_FEES.kalshi_fee(p, 100, mult) / 100.0 * 100.0


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(0, k + 1))


def cp_upper(k, n, alpha):
    """Clopper-Pearson upper limit with tail mass alpha: the p with P(X <= k | p) = alpha."""
    if n == 0:
        return float("nan")
    if k >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if binom_cdf(k, n, mid) > alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def cp_lower(k, n, alpha):
    """Clopper-Pearson lower limit with tail mass alpha: the p with P(X >= k | p) = alpha."""
    if n == 0:
        return float("nan")
    if k <= 0:
        return 0.0
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if 1 - binom_cdf(k - 1, n, mid) < alpha:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def week_key(close_ts):
    """The venue's weekly cycle: the ISO week of (close - 5 h) so a Monday 04:59Z close (AAA gasoline, diesel) falls in the week it closes."""
    d = dt.datetime.fromtimestamp(close_ts - 5 * 3600, dt.timezone.utc).isocalendar()
    return f"{d[0]}-W{d[1]:02d}"


# ----------------------------------------------------------------------------------------------------------- capture
def parse_window(argv):
    def iso(s):
        s = s.replace("Z", "+00:00")
        d = dt.datetime.fromisoformat(s)
        return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).timestamp()
    if "--from" in argv:
        return iso(argv[argv.index("--from") + 1]), iso(argv[argv.index("--to") + 1]) if "--to" in argv else None
    day = argv[argv.index("--day") + 1] if "--day" in argv else DEFAULT_DAY
    t0 = dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp()
    return t0, t0 + 86400


def capture(argv):
    t0, t1 = parse_window(argv)
    t1 = t1 if t1 is not None else t0 + 86400
    pick = "last" if ("--pick" in argv and argv[argv.index("--pick") + 1] == "last") else "nearest3"
    out_path = argv[argv.index("--out") + 1] if "--out" in argv else f"research/notes/p7-weekfav-capture-{dt.datetime.fromtimestamp(t0, dt.timezone.utc):%Y-%m-%d}.json"
    C.banner(f"P7 WEEKFAV-701 CAPTURE: weekly closes in [{C.utc(t0)}, {C.utc(t1)})  pick={pick}  band YES mid {BAND[0]:g}-{BAND[1]:g}c, spread <= {MAX_SPREAD * 100:g}c")
    print("PRE-REGISTERED RULE (verbatim):")
    for rel, txt in ((NOTE, RECORD_VERBATIM), (NOTE, COUNT_VERBATIM)):
        print(f"  [{'verbatim, present in' if verbatim_check(rel, txt) else '!!! NOT FOUND in'} {rel}] {txt}")
    print(f"  note sha256 {C.sha256(NOTE)}\n  idea sha256 {C.sha256(IDEA)}")

    closes, frames = {}, defaultdict(dict)       # (series, event) -> close ; (series, event) -> {frame ts: (src, [rows])}
    last_ts = None
    for fr, src in panel.frames(D, start=t0 - 3 * 86400, fine=True, with_source=True):
        ts = fr.get("ts")
        if ts is None:
            continue
        last_ts = ts
        for m in fr["markets"]:
            s = m.get("series")
            if s not in SERIES or not (t0 <= m["close"] < t1):
                continue
            key = (s, m["event"])
            closes[key] = m["close"]
            h = (m["close"] - ts) / 3600
            if WINDOW_H[0] <= h < WINDOW_H[1]:
                frames[key].setdefault(ts, (src, []))[1].append(m)
    print(f"\n  ledger last frame {C.utc(last_ts)}; weekly series on the list: {', '.join(SERIES)}")
    print(f"  weekly-named series in the recorded universe NOT on the list (not captured): {', '.join(NOT_CAPTURED_INFO)}")
    found = {s for s, _ in closes}
    absent = [s for s in SERIES if s not in found]
    print(f"  series with a market closing in the window: {len(found)} of {len(SERIES)}" + (f"; NONE in the window: {', '.join(absent)}" if absent else ""))

    rungs, excluded, closes_out, notes = [], [], [], []
    print("\n  FRAME COUNT 2-6 h BEFORE EACH CLOSE (recorded frames only; two-sided = both sides quoted on at least one rung)")
    print(f"    {'series':<10} {'event':<26} {'close':<17} {'window 2-6 h before':<35} {'frames':>6} {'2-sided':>7} {'fine':>5} {'pick h':>7} {'rungs 2s':>8} {'in band':>8} {'qual':>5}")
    for (s, ev), cl in sorted(closes.items(), key=lambda x: (x[1], x[0][0])):
        fs = frames.get((s, ev), {})
        cand = []
        for ts, (src, ms) in fs.items():
            two = [m for m in ms if m.get("yb") is not None and m.get("ya") is not None and 0 < m["yb"] <= m["ya"] < 1]
            if two:
                cand.append((ts, src, ms, two))
        wtxt = f"{C.utc(cl - WINDOW_H[1] * 3600)}..{C.utc(cl - WINDOW_H[0] * 3600)}"
        if not cand:
            print(f"    {s:<10} {ev.split(':', 1)[1]:<26} {C.utc(cl):<17} {wtxt:<35} {len(fs):>6} {0:>7} {sum(1 for v in fs.values() if v[0] == 'fine'):>5} {'-':>7} {'-':>8} {'-':>8} {'-':>5}   NO USABLE FRAME YET"
                  + (" (window not yet reached at the ledger's last frame)" if last_ts is not None and last_ts < cl - WINDOW_H[1] * 3600 else ""))
            closes_out.append(dict(series=s, event=ev, close_ts=cl, close_utc=C.utc(cl), frames_in_window=len(fs), frames_two_sided=0, frame_ts=None, note="no usable frame"))
            continue
        if pick == "last":
            ts, src, ms, two = max(cand, key=lambda c: c[0])
        else:
            ts, src, ms, two = min(cand, key=lambda c: (abs((cl - c[0]) / 3600 - TARGET_H), 0 if c[1] != "fine" else 1, c[0]))
        hh = (cl - ts) / 3600
        inband, qual = 0, 0
        for m in two:
            yb, ya = m["yb"], m["ya"]
            mid = 100 * (yb + ya) / 2
            if not (BAND[0] - 1e-9 <= mid < BAND[1] - 1e-9):
                continue
            inband += 1
            rec = dict(series=s, event=ev, id=m["id"], strike=(m.get("strike") or {}).get("floor"), close_ts=cl, close_utc=C.utc(cl), frame_ts=ts, frame_utc=C.utc(ts),
                       frame_src=src, hours_to_close=round(hh, 4), yes_bid=yb, yes_ask=ya, mid_c=round(mid, 3), spread_c=round(100 * (ya - yb), 3),
                       ask_size=m.get("yas"), bid_size=m.get("ybs"), last=m.get("last"), vol=m.get("vol"), fee_mult=(m.get("fee") or ["k", 1.0])[1])
            if ya - yb <= MAX_SPREAD + 1e-9:
                qual += 1
                rungs.append(rec)
            else:
                excluded.append(rec)
        closes_out.append(dict(series=s, event=ev, close_ts=cl, close_utc=C.utc(cl), frames_in_window=len(fs), frames_two_sided=len(cand), frame_ts=ts, frame_utc=C.utc(ts),
                               frame_src=src, hours_to_close=round(hh, 4), rungs_two_sided=len(two), rungs_in_band=inband, rungs_qualifying=qual))
        print(f"    {s:<10} {ev.split(':', 1)[1]:<26} {C.utc(cl):<17} {wtxt:<35} {len(fs):>6} {len(cand):>7} {sum(1 for v in fs.values() if v[0] == 'fine'):>5} {hh:>7.2f} {len(two):>8} {inband:>8} {qual:>5}")
    n_frames = sum(1 for c in closes_out if c.get("frame_ts") is not None)
    print(f"\n  closes found {len(closes_out)}; with a usable frame {n_frames}; bets (series, close) with >= 1 qualifying rung {len({(r['series'], r['close_ts']) for r in rungs})}; qualifying rungs {len(rungs)}; in band but spread > 5c (excluded) {len(excluded)}")
    if rungs:
        print(f"\n  QUALIFYING RUNGS")
        print(f"    {'series':<10} {'rung id':<34} {'close':<17} {'frame':<17} {'h':>5} {'bid':>5} {'ask':>5} {'mid c':>6} {'spr c':>5} {'ask sz':>8} {'bid sz':>8} {'src':>5}")
        for r in sorted(rungs, key=lambda r: (r["close_ts"], r["series"], r["strike"] or 0)):
            print(f"    {r['series']:<10} {r['id'].split(':', 1)[1]:<34} {r['close_utc']:<17} {r['frame_utc']:<17} {r['hours_to_close']:>5.2f} {r['yes_bid']:>5.2f} {r['yes_ask']:>5.2f} {r['mid_c']:>6.1f} {r['spread_c']:>5.1f} {C.fmt(r['ask_size'], 1):>8} {C.fmt(r['bid_size'], 1):>8} {r['frame_src']:>5}")
    doc = dict(schema="p7-weekfav-capture/1", rule=dict(note=NOTE, note_sha256=C.sha256(NOTE), idea=IDEA, idea_sha256=C.sha256(IDEA), series=SERIES, band_yes_mid_c=list(BAND),
                                                        band_convention="75 <= mid < 90 (lower inclusive)", max_spread_c=MAX_SPREAD * 100, window_h=list(WINDOW_H), pick=pick, target_h=TARGET_H,
                                                        bet="one (series, event); rungs averaged; count by (series, close)"),
               close_window=dict(from_ts=t0, to_ts=t1, from_utc=C.utc(t0), to_utc=C.utc(t1)), ledger_last_frame_ts=last_ts, ledger_last_frame_utc=C.utc(last_ts),
               closes=closes_out, rungs=sorted(rungs, key=lambda r: (r["close_ts"], r["series"], r["strike"] or 0)), excluded_wide=excluded)
    complete = last_ts is not None and last_ts >= max([c["close_ts"] for c in closes_out], default=0) - WINDOW_H[0] * 3600
    if not complete:
        print(f"\n  !!! WINDOW NOT COMPLETE: the ledger's last frame ({C.utc(last_ts)}) is before the end of the 2 h window of the last close in range "
              f"({C.utc(max(c['close_ts'] for c in closes_out) - WINDOW_H[0] * 3600) if closes_out else 'n/a'}). Do not freeze this capture before then.")
    if out_path == "-":
        print("\n  --out - : nothing written")
        return
    p = Path(out_path)
    p = p if p.is_absolute() else ROOT / p
    if not complete and "--allow-partial" not in argv:
        print("\n  REFUSING TO WRITE an incomplete capture (the freeze must be taken after the 2 h mark of the last close; --allow-partial to override). Nothing written.")
        return
    if p.exists() and "--force" not in argv:
        print(f"\n  REFUSING TO OVERWRITE {p} (a freeze is written once; --force to override). Nothing written.")
        return
    p.parent.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(doc, indent=1, sort_keys=True)
    p.write_text(txt + "\n")
    print(f"\n  WROTE {p}  ({len(rungs)} qualifying rungs, {len(excluded)} excluded-wide)  sha256 {hashlib.sha256((txt + chr(10)).encode()).hexdigest()}"
          + ("" if complete else "   [WINDOW NOT COMPLETE: partial capture]"))


# ----------------------------------------------------------------------------------------------------------- score
def mean(xs):
    return sum(xs) / len(xs) if xs else None


def score(argv):
    files = [a for a in argv[argv.index("--score") + 1:] if not a.startswith("--")]
    if not files:
        print("--score needs one or more capture files")
        return
    C.banner("P7 WEEKFAV-701 SCORE: bets, losses, loss rate with an exact Clopper-Pearson bound, net cents, and the pre-registered flip / die rules")
    for rel, txt, lab in ((NOTE, FLIP_VERBATIM, "FLIP + DIE (note, 'Pre-registered next step')"), (IDEA, KILL_VERBATIM, "KILL CONDITION (idea file, 'Kill condition (pre-declared)')"),
                          (NOTE, COUNT_VERBATIM, "COUNTING (note)")):
        print(f"{lab}\n  [{'verbatim, present in' if verbatim_check(rel, txt) else '!!! NOT FOUND in'} {rel}]\n  {txt}")
    print("  (the idea file carries only the kill condition and 'No seat before 20 closes and one observed loss'; the flip rule is the note's sentence above)")
    out = panel.outcomes(D)
    rungs, cap_last = {}, 0.0
    for f in files:
        p = Path(f)
        p = p if p.is_absolute() else ROOT / p
        doc = json.loads(p.read_text())
        cap_last = max(cap_last, doc.get("ledger_last_frame_ts") or 0)
        for r in doc["rungs"]:
            rungs[(r["id"], r["close_ts"])] = r
        print(f"  capture {p}: {len(doc['rungs'])} rungs, closes {len(doc['closes'])}, window {doc['close_window']['from_utc']}..{doc['close_window']['to_utc']}, pick {doc['rule']['pick']}, sha256 {hashlib.sha256(p.read_bytes()).hexdigest()}")
    bets = defaultdict(list)
    for r in rungs.values():
        bets[(r["series"], r["event"], r["close_ts"])].append(r)
    rows = []
    settle_ts = []
    for (s, ev, cl), rs in sorted(bets.items(), key=lambda x: (x[0][2], x[0][0])):
        res = []
        for r in rs:
            o = out.get(r["id"])
            y = int(round(o[0])) if (o is not None and o[0] in (0, 1, 0.0, 1.0)) else None
            if o is not None:
                settle_ts.append(o[1])
            res.append(y)
        nets_rule = [None if y is None else 100 * y - 100 * r["yes_ask"] - fee_rule_c(r["yes_ask"]) for y, r in zip(res, rs)]
        nets_lot = [None if y is None else 100 * y - 100 * r["yes_ask"] - fee_lot_c(r["yes_ask"], r.get("fee_mult") or 1.0) for y, r in zip(res, rs)]
        sizes = [r["ask_size"] for r in rs]
        settled = all(y is not None for y in res)
        rows.append(dict(series=s, event=ev, close=cl, week=week_key(cl), rungs=rs, res=res, settled=settled,
                         lost=sum(1 for y in res if y == 0), n=len(rs),
                         net_rule=mean(nets_rule) if settled else None, net_lot=mean(nets_lot) if settled else None,
                         size_min=min((x for x in sizes if x is not None), default=None) if all(x is not None for x in sizes) else None,
                         size_known=all((x or 0) > 0 for x in sizes), mid=mean([r["mid_c"] / 100 for r in rs]),
                         cost=mean([100 * r["yes_ask"] + fee_rule_c(r["yes_ask"]) for r in rs])))
    print(f"\n  BETS (series, close): {len(rows)} recorded, {sum(1 for r in rows if r['settled'])} settled, {sum(1 for r in rows if not r['settled'])} pending (no result for every rung yet)")
    print(f"    {'series':<10} {'close':<17} {'week':<9} {'rungs':>5} {'asks':<15} {'min ask sz':>10} {'result':<14} {'net c (rule fee)':>16} {'net c (lot fee)':>15}")
    for r in rows:
        asks = f"{min(x['yes_ask'] for x in r['rungs']):.2f}-{max(x['yes_ask'] for x in r['rungs']):.2f}"
        resl = f"{r['n'] - r['lost']} won/{r['lost']} lost" if r["settled"] else "PENDING"
        print(f"    {r['series']:<10} {C.utc(r['close']):<17} {r['week']:<9} {r['n']:>5} {asks:<15} {C.fmt(r['size_min'], 1):>10} {resl:<14} {C.fmt(r['net_rule'], 2) if r['settled'] else '-':>16} {C.fmt(r['net_lot'], 2) if r['settled'] else '-':>15}")
    sc = [r for r in rows if r["settled"]]
    N, L = len(sc), sum(1 for r in sc if r["lost"] > 0)
    rung_n, rung_l = sum(r["n"] for r in sc), sum(r["lost"] for r in sc)
    print(f"\n  SUMMARY (scored bets only; one bet = one (series, close), a bet is LOST if any of its rungs lost)")
    if not N:
        print("    no settled bet yet: bets 0, losses 0. Nothing to bound. VERDICT: UNDECIDED (no bet scored)")
        return
    rate = L / N
    up1, up2 = cp_upper(L, N, 0.05), cp_upper(L, N, 0.025)
    lo2 = cp_lower(L, N, 0.025)
    exp_loss = sum(1 - r["mid"] for r in sc)
    cost = mean([r["cost"] for r in sc])
    be = 1 - cost / 100.0
    print(f"    bets {N}   lost bets {L}   (rungs {rung_n}, rungs lost {rung_l})   distinct close instants {len({r['close'] for r in sc})}   distinct weeks {len({r['week'] for r in sc})}")
    print(f"    loss rate {L}/{N} = {rate * 100:.1f}%   Clopper-Pearson exact: two-sided 95% [{lo2 * 100:.1f}%, {up2 * 100:.1f}%]   one-sided 95% upper bound {up1 * 100:.1f}%")
    print(f"    expected lost bets at the captured mids {exp_loss:.2f}   P(this many or fewer | mids, independent) {binom_like(sc, L):.3g}")
    nets = [r["net_rule"] for r in sc]
    nets2 = [r["net_lot"] for r in sc]
    mu, mu2 = mean(nets), mean(nets2)
    sd = (sum((x - mu) ** 2 for x in nets) / (N - 1)) ** 0.5 if N > 1 else float("nan")
    t = mu / (sd / N ** 0.5) if N > 1 and sd > 0 else float("nan")
    print(f"    mean cents net of fee per bet: {mu:+.2f}c with the evidence scripts' per-contract-rounded fee (PRIMARY, stricter)   sd {sd:.2f}  t {t:.2f}")
    print(f"                                   {mu2:+.2f}c with the engine's lot-of-100 fee (secondary); mean cost per contract {cost:.1f}c incl. fee")
    print(f"    break-even loss rate at these asks: {be * 100:.1f}%  (win nets {100 - cost:.1f}c, a loss costs {cost:.1f}c)   bound {'BELOW' if up1 < be else 'NOT below'} break-even")

    # ---- flip / die
    print("\n  RULES APPLIED")
    weeks = defaultdict(lambda: defaultdict(int))
    for r in sc:
        weeks[r["week"]]
        if r["lost"] > 0:
            weeks[r["week"]][r["series"]] += 1
    d1 = [(w, sorted(v)) for w, v in sorted(weeks.items()) if len(v) >= 2]
    for w in sorted(weeks):
        print(f"    week {w}: bets {sum(1 for r in sc if r['week'] == w)}, series with a lost favourite: {sorted(weeks[w]) or 'none'}")
    print(f"    DIE 1 (two or more series lose a favourite in one week): " + (f"*** TRIGGERED in {d1}" if d1 else "not triggered"))
    first12 = sorted(rows, key=lambda r: (r["close"], r["series"]))[:12]
    n_small = sum(1 for r in first12 if r["size_min"] is not None and r["size_min"] < SIZE_FLOOR)
    n_unknown = sum(1 for r in first12 if r["size_min"] is None)
    rs_small = sum(1 for r in rungs.values() if r["ask_size"] is not None and r["ask_size"] < SIZE_FLOOR)
    d2 = n_small >= 6
    print(f"    DIE 2 (displayed ask size under {SIZE_FLOOR} in half of 12 recorded bets): first {len(first12)} recorded bets: {n_small} with the smallest rung's ask size under {SIZE_FLOOR}"
          f"{f', {n_unknown} with unknown size' if n_unknown else ''} (bet size = the smallest ask size among its rungs: all rungs must fill) -> "
          + ("*** TRIGGERED (6 or more of 12 already, the count cannot fall)" if d2 else (f"not triggered" + (f"; only {len(first12)} of 12 recorded, interim" if len(first12) < 12 else ""))))
    print(f"        other reading, rung level: {rs_small} of {len(rungs)} qualifying rungs have an ask size under {SIZE_FLOOR} ({100 * rs_small / len(rungs):.0f}%)")
    asof = max(settle_ts + [cap_last]) if (settle_ts or cap_last) else 0
    d3 = (dt.datetime.fromtimestamp(asof, dt.timezone.utc).strftime("%Y-%m-%d") > DEADLINE) and N < N_FLIP
    print(f"    DIE 3 (by {DEADLINE} fewer than {N_FLIP} weekly closes scored on recorded books): scored (series, close) bets {N}; latest settle/ledger time in these files {C.utc(asof)} -> "
          + ("*** TRIGGERED" if d3 else f"not triggered (deadline not reached or {N_FLIP} met)"))
    n_sz = sum(1 for r in sc if r["size_known"])
    conds = [(f">= {N_FLIP} weekly closes ((series, close) bets) with the displayed size recorded", n_sz >= N_FLIP, f"{n_sz} of {N_FLIP}"),
             ("at least one losing bet in the pool", L >= 1, f"{L} lost"),
             (f"mean stays > +{MEAN_FLIP_C:g}c", mu > MEAN_FLIP_C, f"{mu:+.2f}c (rule fee) / {mu2:+.2f}c (lot fee)"),
             ("one-sided 95% bound on the loss rate below the break-even rate", up1 < be, f"{up1 * 100:.1f}% vs {be * 100:.1f}%")]
    for lab, ok, val in conds:
        print(f"    FLIP condition: {lab}: {'MET' if ok else 'not met'} ({val})")
    print(f"    (the 20-closes condition read as 20 (series, close) bets, as 'Count by (series, close)' says; read as 20 distinct close instants it needs 20 weeks and cannot be met by {DEADLINE}: {len({r['close'] for r in sc})} so far)")
    dead = bool(d1) or d2 or d3
    flip = all(ok for _, ok, _ in conds)
    print("\n  VERDICT: " + ("DEAD by the pre-registered kill rule" + (" (die 1)" if d1 else "") + (" (die 2)" if d2 else "") + (" (die 3)" if d3 else "") + ": no bot, no seat, WEEKFAV-701 retired"
                            if dead else ("LEAD (every flip condition met, no die rule triggered): still no seat without the owner-side gates; n and regime caveats stand" if flip else
                                          "UNDECIDED: no die rule triggered, flip conditions not all met (" + "; ".join(lab for lab, ok, _ in conds if not ok) + "). No bot, no seat.")))


def binom_like(sc, L):
    """P(at most L lost bets) with each bet lost independently with probability 1 - mid (Poisson-binomial)."""
    pr = [0.0] * (len(sc) + 1)
    pr[0] = 1.0
    for r in sc:
        q = 1 - r["mid"]
        new = [0.0] * (len(sc) + 1)
        for k, v in enumerate(pr):
            new[k] += v * (1 - q)
            if k + 1 < len(new):
                new[k + 1] += v * q
        pr = new
    return sum(pr[:L + 1])


if __name__ == "__main__":
    if "--score" in sys.argv:
        score(sys.argv[1:])
    else:
        capture(sys.argv[1:])
