"""P4 daily-anchor error vs usable-rung count (desk P4, 2026-12-25). PAPER, read-only on data/, measurement only, no edge claimed.

Run: python3 -I research/notes/p4-anchor-rungcount-2026-12-25.py > research/notes/p4-anchor-rungcount-2026-12-25.out.txt
Deterministic (no randomness, no clock, no network). Reads only engine.panel frames, engine.panel.outcomes and data/meta/settle_values.json.

Definitions (all from the frame's own quotes; the only later data is the settlement print used as the SCORE, never as an input):
  frame       every engine.panel frame with ok=True and ts >= 2026-12-20 00:00Z (analysis frames). Frames from 2026-12-19 are loaded too, ONLY so a
              12-20 frame can find its prior-day same-wall-clock partner and so an event's first listing frame is known; they are never scored.
  event frame an (analysis frame, KXAAAGASD event) pair with ts < the event's close (an event is read only while open).
  usable      rungs of that event in the frame for which strategies/p4_fuel/p4_gas_ladder_drift.rung_value returns a value (mid if two-sided, else a
              bid >= 0.5), built exactly as the bot's open_events() builds its rows (strike floor, type greater/greater_or_equal, sorted by strike).
  bid100      rungs of the event in the frame with a bid (yb not None) and ybs >= 100 lots (counted over all rungs in the frame, usable or not).
  minutes since first listing = (frame ts - ts of the first frame the event appears in, over the whole panel) / 60. D-20 was listed 12-19 13:00Z
              but the ledger's first frame is 12-19 23:36Z, so its minutes are CENSORED (not known); it is dropped from the time tables
              and shown in a separate variant using the market's own `open` field.
  crossing    strategies.p4_fuel.p4_gas_ladder_drift.crossing(rows)['x'] (probit-linear, adjacent in the full list), imported unchanged. A frame with no
              crossing has no error; it is counted ('nocross') and left out of the error statistics.
  actual      settle_values.json `v` of the event when present; otherwise the tightest bracket from settled results (highest rung paid, lowest rung
              unpaid): then the error is 0 inside the bracket and the signed distance to the nearest edge outside it. The source of each event is printed.
  error       (crossing - actual), in cents, signed.
  DoD jump    this event's crossing minus the PRIOR calendar day's event crossing, read at the same wall-clock: the prior event's frame nearest to
              (ts - 86400 s), within +-900 s, with a crossing. Jump error = jump - (v_this - v_prior) (the realised day-to-day change in the print);
              only defined when both events have a v. The rung count used is the THIS frame's usable count (the only thing a rule on this frame
              may see); a second table buckets by min(this frame, prior frame).
  buckets     usable <=5, 6-10, 11+ ; minutes since first listing <30, 30-120, >120. Nothing else was tried.
  LARGE       |error| >= 1.10c (the flag the dod note used for 'a big move'; fixed before looking, not tuned).
  UNDERPOWERED label: a bucket backed by fewer than 5 independent EVENTS. Frames of one event are serially dependent; n_ev counts events."""
import sys, re, time, json, types, collections, statistics as st, pathlib
sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engine import panel                                                   # noqa: E402
from engine.model import Market                                            # noqa: E402
import strategies.p4_fuel.p4_gas_ladder_drift as G                         # noqa: E402  (read only)

DATA = str(ROOT / "data")
T_LOAD = 1797638400.0     # 2026-12-19 00:00Z (loaded for partners / first-listing only)
T_ANA = 1797724800.0      # 2026-12-20 00:00Z (first analysis frame)
LARGE = 0.011
Z = lambda t: time.strftime("%m-%d %H:%MZ", time.gmtime(t))
probe = G.GasLadderDrift({})


def mk(m):
    m = dict(m)
    if "nas" not in m:
        m["nas"] = m.get("ybs", 0.0) if m.get("na") is not None else 0.0
    if "nbs" not in m:
        m["nbs"] = m.get("yas", 0.0) if m.get("nb") is not None else 0.0
    return Market(m)


# ------------------------------------------------------------------------------------------------ read every frame
FR = [fr for fr in panel.frames(DATA, start=T_LOAD)]
n_all = len(FR)
FR = [fr for fr in FR if fr.get("ok")]
print(f"frames loaded {n_all}, ok {len(FR)}: {Z(FR[0]['ts'])} -> {Z(FR[-1]['ts'])}; analysis frames (ts >= 12-20 00:00Z): {sum(1 for f in FR if f['ts'] >= T_ANA)}")
SV = json.load(open(ROOT / "data/meta/settle_values.json"))
OUT = panel.outcomes(DATA)

RD = []            # one dict per (frame, event)
first_ts, open_of, close_of = {}, {}, {}
dropped_after_close = 0
for fr in FR:
    ms = [m for m in fr.get("markets") or [] if m.get("series") == "KXAAAGASD"]
    if not ms:
        continue
    shim = types.SimpleNamespace(markets=[mk(m) for m in ms])
    evs = probe.open_events(shim, {})
    raw = collections.defaultdict(list)
    for m in ms:
        raw[m["event"]].append(m)
    for e, info in evs.items():
        first_ts.setdefault(e, fr["ts"])
        open_of[e], close_of[e] = min(m.get("open") or 1e18 for m in raw[e]), info["close"]
        if fr["ts"] >= info["close"]:
            dropped_after_close += 1
            continue
        rows = info["rows"]
        cx = G.crossing(rows)
        RD.append(dict(ts=fr["ts"], ev=e, nrows=len(rows), usable=sum(1 for _k, v, _m in rows if v is not None),
                       bid100=sum(1 for m in raw[e] if m.get("yb") is not None and float(m.get("ybs") or 0.0) >= 100.0),
                       x=None if cx is None else cx["x"]))
print(f"event frames (frame x open daily event) {len(RD)}, of which analysis frames {sum(1 for r in RD if r['ts'] >= T_ANA)}; "
      f"event frames at/after the event's close, dropped: {dropped_after_close}")
EVENTS = sorted({r["ev"] for r in RD})
by_ev = {e: sorted((r for r in RD if r["ev"] == e), key=lambda r: r["ts"]) for e in EVENTS}

# ------------------------------------------------------------------------------------------------ actual per event
BR = {}
for e in EVENTS:
    pay = sorted((float(k.rsplit("-", 1)[1]), v[0]) for k, v in OUT.items() if k.startswith(e + "-"))
    lo = max([k for k, p in pay if p >= 0.5], default=None)
    hi = min([k for k, p in pay if p < 0.5], default=None)
    BR[e] = (lo, hi, len(pay))
V = {e: (SV.get(e) or {}).get("v") for e in EVENTS}
print("\n== 0. ACTUAL per event (v = settle_values.json print; bracket = highest rung paid / lowest rung unpaid from panel.outcomes)")
for e in EVENTS:
    lo, hi, n = BR[e]
    src = "v" if V[e] is not None else ("bracket" if lo is not None and hi is not None else "NONE (event still open / unsettled): excluded from every error table")
    chk = ""
    if V[e] is not None and lo is not None and hi is not None:
        chk = f" v inside bracket: {'yes' if lo <= V[e] <= hi else 'NO'}"
    cens = first_ts[e] - open_of[e] > 3600
    print(f"  {e[-7:]} v={V[e]} bracket=({lo},{hi}] rungs settled {n}; source: {src};{chk} first recorded frame {Z(first_ts[e])}, market open {Z(open_of[e])}"
          f"{'  -> first-listing CENSORED (ledger starts after the listing)' if cens else ''}")
CENS = {e for e in EVENTS if first_ts[e] - open_of[e] > 3600}


def err_of(e, x):
    """signed error (x - actual) in $; None when the event has no actual."""
    if V[e] is not None:
        return x - V[e]
    lo, hi, _n = BR[e]
    if lo is None or hi is None:
        return None
    return 0.0 if lo <= x <= hi else (x - lo if x < lo else x - hi)


for r in RD:
    r["mins"] = (r["ts"] - first_ts[r["ev"]]) / 60.0
    r["mins_open"] = (r["ts"] - open_of[r["ev"]]) / 60.0
    r["err"] = None if r["x"] is None else err_of(r["ev"], r["x"])
    r["ana"] = r["ts"] >= T_ANA

# ------------------------------------------------------------------------------------------------ day-over-day jump
idx = {e: [r["ts"] for r in by_ev[e]] for e in EVENTS}


def prev_event(e):
    m = re.match(r"^(K:KXAAAGASD-)(\d{2})([A-Z]{3})(\d{2})$", e)
    if not m:
        return None
    pe = f"{m.group(1)}{m.group(2)}{m.group(3)}{int(m.group(4)) - 1:02d}"
    return pe if pe in by_ev else None


for r in RD:
    r["jump"] = r["jerr"] = r["pusable"] = None
    pe = prev_event(r["ev"])
    if pe is None or r["x"] is None:
        continue
    cand = [q for q in by_ev[pe] if q["x"] is not None and abs(q["ts"] - (r["ts"] - 86400.0)) <= 900.0]
    if not cand:
        continue
    q = min(cand, key=lambda q: abs(q["ts"] - (r["ts"] - 86400.0)))
    r["jump"], r["pusable"], r["pts"] = r["x"] - q["x"], q["usable"], q["ts"]
    if V[r["ev"]] is not None and V[pe] is not None:
        r["jerr"] = r["jump"] - (V[r["ev"]] - V[pe])

# ------------------------------------------------------------------------------------------------ helpers
RB = (("<=5", lambda n: n <= 5), ("6-10", lambda n: 6 <= n <= 10), ("11+", lambda n: n >= 11))
TB = (("<30", lambda m: m < 30), ("30-120", lambda m: 30 <= m <= 120), (">120", lambda m: m > 120))
c2 = lambda x: "   --  " if x is None else f"{x * 100:+7.2f}"
ca = lambda x: "  --  " if x is None else f"{x * 100:6.2f}"


def stats(rs, key, ctag="err"):
    """rs = list of event frames; stats over frames where r[key] is not None."""
    g = [r for r in rs if r[key] is not None]
    evs = {r["ev"] for r in g}
    if not g:
        return dict(nf=0, ne=0, mean=None, mabs=None, mx=None, evmabs=None, nlarge=0, nlarge_ev=0, nocross=sum(1 for r in rs if r["x"] is None), allf=len(rs))
    v = [r[key] for r in g]
    mx = max(v, key=abs)
    per = [st.mean(abs(r[key]) for r in g if r["ev"] == e) for e in sorted(evs)]
    lg = [r for r in g if abs(r[key]) >= LARGE]
    return dict(nf=len(g), ne=len(evs), mean=st.mean(v), mabs=st.mean(abs(x) for x in v), mx=mx, evmabs=st.mean(per),
                nlarge=len(lg), nlarge_ev=len({r["ev"] for r in lg}), nocross=sum(1 for r in rs if r["x"] is None), allf=len(rs))


def line(lab, s):
    up = "  UNDERPOWERED (<5 events)" if s["ne"] < 5 else ""
    if s["nf"] == 0:
        return f"  {lab:<8s} n_frames 0 n_ev 0 (no scored frame; frames in bucket {s['allf']}, no crossing {s['nocross']}){up}"
    return (f"  {lab:<8s} {s['nf']:4d} {s['ne']:4d} | {c2(s['mean'])} {ca(s['mabs'])} {c2(s['mx'])} | {ca(s['evmabs'])} | "
            f"{s['nlarge']:3d} {s['nlarge_ev']:3d} | {s['nocross']:3d}{up}")


HDR = f"  {'bucket':<8s} {'n_fr':>4s} {'n_ev':>4s} | {'mean_c':>7s} {'mean|e|':>6s} {'max_c':>7s} | {'ev-wtd|e|':>9s} | {'>=1.10c':>3s} {'ev':>3s} | nocross"
NOTE = "  (cents; mean = signed mean of crossing - actual; max = the signed value with the largest |.|; ev-wtd|e| = mean over events of each event's own mean |e| in the bucket; >=1.10c = frames/events with |e| >= 1.10c)"
ANA = [r for r in RD if r["ana"]]
SC = [r for r in ANA if r["err"] is not None]

# ------------------------------------------------------------------------------------------------ 1. every frame
print("\n== 1. EVERY EVENT FRAME (analysis frames): usable rungs / rungs listed in frame / rungs with a bid of 100+ lots / minutes since first listing / crossing / error vs actual / DoD jump")
print(f"{'event':7s} {'time(Z)':11s} {'use':>3s} {'row':>3s} {'b100':>4s} {'min':>5s} {'crossing':>8s} {'err_c':>7s} {'jump_c':>7s} {'jerr_c':>7s} {'prior(use)':>11s}")
for r in ANA:
    print(f"{r["ev"][-7:]:7s} {Z(r["ts"]):11s} {r['usable']:3d} {r['nrows']:3d} {r['bid100']:4d} {r['mins']:5.0f}{'*' if r['ev'] in CENS else ' '} "
          f"{('%8.4f' % r['x']) if r['x'] is not None else '    none'} {c2(r['err'])} {c2(r['jump'])} {c2(r['jerr'])} "
          f"{(Z(r['pts'])[6:] + '(' + str(r['pusable']) + ')') if r['jump'] is not None else '':>11s}")
print("  * minutes censored (event listed before the ledger's first frame). err blank = no crossing or no actual yet (D-26 is open).")

# ------------------------------------------------------------------------------------------------ 2. per event
print("\n== 2. PER EVENT (independent units). first = the event's first recorded frame; first11 = first frame with usable >= 11 (rule applied frame by frame, no look-ahead)")
print(f"{'event':7s} {'frames':>6s} {'scored':>6s} {'usable min-max':>14s} {'first: use/err_c':>17s} {'first11: min/err_c':>19s} {'last: err_c':>11s} {'max|err| c (use, time)':>26s} {'large frames (use<=10 / 11+)':>29s}")
for e in EVENTS:
    rs = [r for r in ANA if r["ev"] == e]
    if not rs:
        continue
    sc = [r for r in rs if r["err"] is not None]
    f0 = rs[0]
    f11 = next((r for r in rs if r["usable"] >= 11), None)
    big = max(sc, key=lambda r: abs(r["err"])) if sc else None
    lg = [r for r in sc if abs(r["err"]) >= LARGE]
    print(f"{e[-7:]:7s} {len(rs):6d} {len(sc):6d} {min(r['usable'] for r in rs):6d}-{max(r['usable'] for r in rs):<7d} "
          f"{f0['usable']:3d} / {c2(f0['err'])}{'*' if e in CENS else ' '}   {('%5.0f / %s' % (f11['mins'], c2(f11['err']))) if f11 else '   never':>19s} {c2(sc[-1]['err']) if sc else '':>11s} "
          f"{(c2(big['err']) + ' (' + str(big['usable']) + ', ' + Z(big['ts'])[6:] + ')') if big else '':>26s} {sum(1 for r in lg if r['usable'] <= 10):>13d} / {sum(1 for r in lg if r['usable'] >= 11):<3d}")
print("  * first recorded frame is not the listing frame (D-20 censored).")

# ------------------------------------------------------------------------------------------------ 3. error by rung bucket / time bucket
print("\n== 3a. ERROR (crossing - actual) BY USABLE-RUNG COUNT, all scored analysis frames")
print(NOTE); print(HDR)
for lab, f in RB:
    print(line(lab, stats([r for r in ANA if f(r["usable"])], "err")))
print(line("ALL", stats(ANA, "err")))
print("\n== 3b. ERROR BY BID-100+ RUNG COUNT (same frames; same three cut points, applied to the b100 count; for reference only)")
print(HDR)
for lab, f in RB:
    print(line(lab, stats([r for r in ANA if f(r["bid100"])], "err")))

print("\n== 4a. ERROR BY MINUTES SINCE FIRST LISTING (events with an observed listing frame; D-20 left out: censored)")
print(HDR)
A4 = [r for r in ANA if r["ev"] not in CENS]
for lab, f in TB:
    print(line(lab, stats([r for r in A4 if f(r["mins"])], "err")))
print("== 4b. same, but D-20 (and any censored event) included with minutes since the market's own `open` field (its frames are all >120 min by that clock)")
print(HDR)
for lab, f in TB:
    rs = [dict(r, mins=r["mins"] if r["ev"] not in CENS else r["mins_open"]) for r in ANA]
    print(line(lab, stats([r for r in rs if f(r["mins"])], "err")))

print("\n== 5. CROSS-TAB (frames confound: a late frame has more rungs AND is nearer the close). cell = n_frames scored / n_events | mean|e| c")
print(f"  {'':8s}" + "".join(f"{tl:>26s}" for tl, _ in TB))
for rl, rf in RB:
    cells = []
    for tl, tf in TB:
        s = stats([r for r in A4 if rf(r["usable"]) and tf(r["mins"])], "err")
        cells.append(f"{s['nf']:4d}/{s['ne']} | {ca(s['mabs']) if s['nf'] else '  -- '}".rjust(26))
    print(f"  {rl:<8s}" + "".join(cells))

# ------------------------------------------------------------------------------------------------ 6. DoD jump
print("\n== 6a. DAY-OVER-DAY ANCHOR JUMP by usable-rung count of THIS frame. raw jump = x(this event) - x(prior event, same wall-clock); jump error = raw jump - (v_this - v_prior)")
print("   raw jump (its own size is what a 'the anchor moved' exit would see):"); print(HDR)
JR = [r for r in ANA if r["jump"] is not None]
for lab, f in RB:
    print(line(lab, stats([r for r in JR if f(r["usable"])], "jump")))
print(line("ALL", stats(JR, "jump")))
print("   jump error vs realised day-to-day change in the print:"); print(HDR)
for lab, f in RB:
    print(line(lab, stats([r for r in JR if f(r["usable"])], "jerr")))
print(line("ALL", stats(JR, "jerr")))
print("\n== 6b. same jump error, bucketed by min(usable this frame, usable prior-day frame)  (both reads must be fuller)")
print(HDR)
for r in JR:
    r["minu"] = min(r["usable"], r["pusable"])
for lab, f in RB:
    print(line(lab, stats([r for r in JR if f(r["minu"])], "jerr")))
print(f"  jump pairs: {len(JR)} frames with a prior-day partner; events: {sorted({r["ev"][-7:] for r in JR})}; frames without a partner or crossing: {len([r for r in ANA if r['jump'] is None])}")
print("  partner rule: the prior-day event's frame nearest ts-86400 s within +-900 s with a crossing; D-21 has no prior-day partner at its 13Z (the ledger starts 12-19 23:36Z).")

# ------------------------------------------------------------------------------------------------ 7. decision
print("\n== 7. RULE 'act on the anchor only when the frame has >= 11 usable rungs' vs the LARGE errors (|err| >= 1.10c; no tuning)")
big = [r for r in SC if abs(r["err"]) >= LARGE]
rem = [r for r in big if r["usable"] <= 10]
kept = [r for r in big if r["usable"] >= 11]
print(f"  scored frames {len(SC)} (events {len({r['ev'] for r in SC})}); frames with a LARGE error {len(big)} (events {len({r['ev'] for r in big})});")
print(f"    removed by the rule (usable <= 10): {len(rem)} frames, events {sorted(r["ev"][-7:] for r in {r['ev']: r for r in rem}.values())}")
print(f"    NOT removed (usable >= 11):        {len(kept)} frames, events {sorted(r["ev"][-7:] for r in {r['ev']: r for r in kept}.values())}")
print(f"  scored frames the rule keeps (11+): {sum(1 for r in SC if r['usable'] >= 11)} of {len(SC)} frames; events with at least one 11+ frame: "
      f"{len({r['ev'] for r in SC if r['usable'] >= 11})} of {len({r['ev'] for r in SC})}")
for e in sorted({r["ev"] for r in big}):
    rs = [r for r in big if r["ev"] == e]
    print(f"    {e[-7:]}: large frames {len(rs)}: use<=10 {sum(1 for r in rs if r['usable'] <= 10)}, use11+ {sum(1 for r in rs if r['usable'] >= 11)}; "
          f"{'; '.join(Z(r['ts'])[6:] + ' u' + str(r['usable']) + ' ' + ('%+.2f' % (r['err'] * 100)) + 'c' for r in rs[:6])}{' ...' if len(rs) > 6 else ''}")
print("  first-listing frame of each scored event (the 13:05-13:19Z read the PM asked about):")
for e in EVENTS:
    rs = [r for r in SC if r["ev"] == e]
    if rs and e not in CENS:
        r = rs[0] if rs[0]["ts"] == first_ts[e] else None
        if r is None:
            print(f"    {e[-7:]}: first frame has no crossing/actual; first scored {Z(rs[0]['ts'])} use {rs[0]['usable']} err {c2(rs[0]['err'])}c")
        else:
            print(f"    {e[-7:]} {Z(r['ts'])} usable {r['usable']:2d} err {c2(r['err'])}c -> rule {'ACT' if r['usable'] >= 11 else 'SKIP'}")
print("  jump errors, same split (by this frame's usable count):")
jb = [r for r in JR if r["jerr"] is not None and abs(r["jerr"]) >= LARGE]
print(f"    scored jump frames {sum(1 for r in JR if r['jerr'] is not None)}; LARGE jump errors {len(jb)} (events {sorted({r["ev"][-7:] for r in jb})}): "
      f"use<=10 {sum(1 for r in jb if r['usable'] <= 10)}, use11+ {sum(1 for r in jb if r['usable'] >= 11)}")
jr = [r for r in JR if abs(r["jump"]) >= LARGE]
print(f"    raw jumps >= 1.10c: {len(jr)} frames (events {sorted({r["ev"][-7:] for r in jr})}): use<=10 {sum(1 for r in jr if r['usable'] <= 10)}, use11+ {sum(1 for r in jr if r['usable'] >= 11)}")
print(f"\nSettled/closed events scored: {sorted(e[-7:] for e in {r['ev'] for r in SC})}; unscored (no actual yet): {sorted(e[-7:] for e in EVENTS if V[e] is None and BR[e][0] is None)}.")
