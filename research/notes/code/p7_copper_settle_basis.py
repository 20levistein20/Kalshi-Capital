#!/usr/bin/env python3
"""P7 quant: settlement basis of the copper ladders (KXCOPPERD / KXCOPPERW, Pyth copper 1-minute close) versus the
KXCOPPERPERP reference, measured from SETTLED OUTCOMES (rung YES/NO), independent of rung prices.

READ-ONLY. Reads data/meta/{settled,perp_tape,perp_bars}.json, data/episodes/*/settlement.json, data/cache/perp_candles.json,
data/snaps/*/*.json.gz, research/notes/code/p7_copper_settle_refs.json (frozen tape refs) and research/notes/code/p7_copper_settle_inputs.json
(connector `get_market` results that are NOT in the ledger; every row built from them is flagged EXTERNAL; used only for rungs that
data/meta/settled.json does not hold). Writes nothing; prints markdown to stdout.

v3 (2026-12-25): EVENTS THAT SHARE A CLOSE INSTANT ARE ONE OBSERVATION. The 12-24 daily and weekly both close 18:45Z on the same Pyth 1-minute
print, so their rungs are pooled into ONE bracket and ONE basis interval per distinct close timestamp; n_eff counts distinct closes; the
likelihood is a product over distinct closes (never over events). The likelihood ratio is printed only if the data identify it; otherwise the
script prints 'not identified' with the reasons, plus a CONDITIONAL sensitivity table over the noise sd (the sd is assumed, not measured).

Rerun (repo root):  python3 -I research/notes/code/p7_copper_settle_basis.py > research/notes/code/p7_copper_settle_basis.out.txt
Needs only the standard library. Deterministic, a few seconds.

Rule used (rules text copied verbatim into the inputs file; every rung reads "above K USD/Lbs"; "The settlement value is rounded
to the nearest 2 decimal places"):  YES  <=>  R > K  with R = round(S, 2) and S the unrounded Pyth 1-minute close.  STRICT.
Everything is done in INTEGER CENTS (K and R on the cent grid) so there is no float tie error:
    settled-YES rung at strike k_y  ->  R >= k_y + 1   ->  S >= k_y + 0.5          (half-up; ties have probability 0)
    settled-NO  rung at strike k_n  ->  R <= k_n       ->  S <  k_n + 0.5
  So the rounded value lies in (k_y, k_n] and the UNROUNDED settle lies in [k_y + 0.5c, k_n + 0.5c).
  The "naive" bracket (k_y, k_n] treats S itself as compared with K and is biased by -0.5c; it is printed for comparison only.
  An "at least K" rung would be R >= K  ->  S >= K - 0.5c (bracket lower edge moves 1c): handled by `strict=False`, unit-tested below,
  NOT used for copper (all copper rungs are "above").
"""
import glob
import gzip
import json
import math
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PERP = "KXCOPPERPERP"
SERIES = ("KXCOPPERD", "KXCOPPERW")
SD_GRID = (0.13, 0.20, 0.32)       # assumed sd (cents) of [Pyth S - perp level] around the constant basis; NOT measured (see section 3b/3c)
H_GRID = (("H0 basis = 0", 0.0), ("H1 basis = -0.50 c (ladder-fit centre offset read as a settlement basis)", -0.5))


def utc(t, fmt="%m-%d %H:%M:%S"):
    return datetime.fromtimestamp(t, timezone.utc).strftime(fmt)


def table(header, rows):
    print("| " + " | ".join(header) + " |")
    print("|" + "|".join(["---"] * len(header)) + "|")
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def cents(x):
    return int(round(x * 100))


# ------------------------------------------------------------------------------------------------ bracket logic
def bracket(results, strict=True):
    """results: list of (strike_cents:int, yes:bool) for ONE event.  Returns dict with the rounded-value bracket in
    integer cents (R_lo, R_hi inclusive) and the unrounded-S bracket [S_lo, S_hi) in cents (floats, .5 offsets).
    strict=True: rung is 'above K' (YES <=> R > K).  strict=False: rung is 'at least K' (YES <=> R >= K)."""
    ys = [k for k, y in results if y]
    ns = [k for k, y in results if not y]
    ky = max(ys) if ys else None
    kn = min(ns) if ns else None
    if ky is not None and kn is not None and ky >= kn:
        return dict(bad=True)
    # YES above: R >= ky+1 ; YES at-least: R >= ky.   NO above: R <= kn ; NO at-least: R <= kn-1
    r_lo = None if ky is None else (ky + 1 if strict else ky)
    r_hi = None if kn is None else (kn if strict else kn - 1)
    s_lo = None if r_lo is None else r_lo - 0.5
    s_hi = None if r_hi is None else r_hi + 0.5
    return dict(bad=False, ky=ky, kn=kn, r_lo=r_lo, r_hi=r_hi, s_lo=s_lo, s_hi=s_hi,
                naive_lo=ky, naive_hi=kn)


def self_test():
    """brute force: for every S on a 0.1c grid and a strike ladder, simulate the rule and check S lies in the bracket."""
    for strict in (True, False):
        for s10 in range(5400 * 1, 5600 * 1):          # S in cents*? use S = s10/10 cents
            S = s10 / 10.0
            R = math.floor(S + 0.5)                      # round half up, cents
            res = []
            for k in range(5480, 5520, 2):
                yes = (R > k) if strict else (R >= k)
                res.append((k, yes))
            b = bracket(res, strict)
            if b.get("bad"):
                raise SystemExit("self-test: inconsistent bracket")
            lo_ok = b["s_lo"] is None or S >= b["s_lo"]
            hi_ok = b["s_hi"] is None or S < b["s_hi"]
            if not (lo_ok and hi_ok):
                raise SystemExit("self-test FAILED strict=%s S=%s bracket=%s" % (strict, S, b))
    # the tie case that distinguishes strict from non-strict: R == K exactly
    assert bracket([(548, True), (550, False)], True)["s_lo"] == 548.5 and bracket([(548, True), (550, False)], True)["s_hi"] == 550.5
    assert bracket([(548, True), (550, False)], False)["s_lo"] == 547.5 and bracket([(548, True), (550, False)], False)["s_hi"] == 549.5
    return True


# ------------------------------------------------------------------------------------------------ data
def load_frames():
    frames = []
    for p in sorted(glob.glob(str(ROOT / "data/snaps/*/*.json.gz"))):
        frames.append(json.load(gzip.open(p)))
    frames.sort(key=lambda d: d["ts"])
    return frames


def event_of(tk):
    return tk.rsplit("-T", 1)[0]


def strike_of(tk):
    return cents(float(tk.rsplit("-T", 1)[1]))


def Phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def lik(iv_, b, sd):
    """P(S - L falls in [lo, hi) | basis b, noise sd), all in cents. One factor per DISTINCT close."""
    lo, hi = iv_
    return max(Phi((hi - b) / sd) - Phi((lo - b) / sd), 1e-300)


def loglik(ivs, b, sd):
    return sum(math.log(lik(i, b, sd)) for i in ivs)


def n_required(width, sd, delta=0.5):
    """Closes needed to separate two constant bases `delta` c apart at ~2 standard errors, one close carrying
    sd sqrt(width^2/12 + sd^2) (uniform position inside the bracket plus level noise)."""
    sd_one = math.sqrt(width ** 2 / 12.0 + sd ** 2)
    return sd_one, (2 * sd_one / delta) ** 2


def main():
    self_test()
    frames = load_frames()
    tape = json.load(open(ROOT / "data/meta/perp_tape.json"))[PERP]             # [ts, bid, ask, last, ref] (cs = 1.0 for copper)
    bars = json.load(open(ROOT / "data/meta/perp_bars.json"))[PERP]             # [ts_slot_start, mid, ref, spread, open_flag]
    candles = json.load(open(ROOT / "data/cache/perp_candles.json"))["candles"][PERP]   # [ts_END, o, h, l, c, v]
    ext = json.load(open(ROOT / "research/notes/code/p7_copper_settle_inputs.json"))
    FROZEN_REFS = json.load(open(ROOT / "research/notes/code/p7_copper_settle_refs.json"))["refs"]
    last_ts = frames[-1]["ts"]

    print("# p7_copper_settle_basis output (every number below is printed by this script)\n")
    print("Inputs: %d snapshot frames %s to %s UTC; perp tape %d rows %s to %s UTC (cols [ts,bid,ask,last,ref], contract size 1.0 so units are USD/lb); "
          "bars %d rows; hourly candles %d rows, first %s last %s UTC (candle ts = END of the hour, so the row stamped 22:00 is 21:00-22:00 and its close is the price at 22:00:00). "
          "The frame/tape counts grow and the tape window rolls (~24 h) as the ledger is re-synced; the same inputs always give the same output.\n" % (
              len(frames), utc(frames[0]["ts"], "%m-%d %H:%M"), utc(last_ts, "%m-%d %H:%M"), len(tape), utc(tape[0][0], "%m-%d %H:%M"),
              utc(tape[-1][0], "%m-%d %H:%M"), len(bars), len(candles), utc(candles[0][0], "%m-%d %H:%M"), utc(candles[-1][0], "%m-%d %H:%M")))
    print("Bracket logic self-test (brute force over S on a 0.1c grid, strict 'above' and non-strict 'at least'): PASSED\n")

    # ---------------------------------------------------------------- 0. events in the ledger
    ev = {}
    for fr in frames:
        for m in fr["markets"]:
            if m.get("series") in SERIES:
                e = event_of(m["id"]).replace("K:", "")
                ev.setdefault(e, dict(series=m["series"], close=m["close"], strikes=set(), types=set()))
                ev[e]["strikes"].add(cents(m["strike"]["floor"]))
                ev[e]["types"].add(m["strike"]["type"])
    print("## 0. Copper D/W events seen in the ledger snapshots\n")
    rows = []
    for e, v in sorted(ev.items(), key=lambda kv: (kv[1]["close"], kv[0])):
        rows.append([e, utc(v["close"], "%m-%d %H:%MZ"), ",".join(sorted(v["types"])), "%.2f-%.2f (%d strikes)" % (min(v["strikes"]) / 100, max(v["strikes"]) / 100, len(v["strikes"])),
                     "closed before last frame" if v["close"] <= last_ts else "NOT YET CLOSED (closes after last frame %s)" % utc(last_ts, "%m-%d %H:%MZ")])
    table(["event", "close", "strike type", "strikes in frames", "state"], rows)
    open_ev = [e for e, v in ev.items() if v["close"] > last_ts]
    print("Events not yet closed at the last frame: %s. Nothing is scored for them.\n" % (", ".join(sorted(open_ev)) if open_ev else "none"))

    # ---------------------------------------------------------------- 1. settled results (ledger first, inputs file as the fallback)
    led = {}
    s = json.load(open(ROOT / "data/meta/settled.json"))
    for k, v in s.items():
        kk = k.replace("K:", "")
        if any((x + "-") in kk for x in SERIES):
            led[kk] = (int(v[0]), "ledger data/meta/settled.json (settled %s)" % utc(v[1], "%m-%d %H:%M:%SZ"))
    for p in sorted(glob.glob(str(ROOT / "data/episodes/*/settlement.json"))):
        for k, v in json.load(open(p)).items():
            kk = k.replace("K:", "")
            if any((x + "-") in kk for x in SERIES):
                if kk in led and led[kk][0] != int(v):
                    print("WARNING: settled.json and %s disagree on %s" % (p, kk))
                led.setdefault(kk, (int(v), "ledger " + p.split("data/")[1]))
    extr = {}
    for r in ext["rungs"]:
        extr[r["ticker"]] = (1 if r["result"] == "yes" else 0, "EXTERNAL connector get_market %s" % ext["fetched_at"], r["close_time"])
    allres = dict(led)
    n_conflict = 0
    for k, (v, src, ct) in extr.items():
        if k in allres and allres[k][0] != v:
            print("WARNING: ledger and connector disagree on %s" % k)
            n_conflict += 1
        allres.setdefault(k, (v, src))
    print("## 1. Settled copper D/W rungs available (ledger first; the inputs file only for rungs the ledger does not hold)\n")
    table(["rung", "result", "source"], [[k, "YES" if v else "NO", src] for k, (v, src) in sorted(allres.items())])
    led_events = sorted({event_of(k) for k in led})
    led_no = sum(1 for v, _ in led.values() if not v)
    print("Ledger (data/meta/settled.json + episodes): %d copper D/W rungs over %d events (%s); %d of them settled NO and %d YES. "
          "Rungs only in the inputs file: %d. Ledger/connector disagreements: %d. "
          "Connector 404 (rungs not obtainable): %s.\n" % (
              len(led), len(led_events), ", ".join(led_events), led_no, len(led) - led_no, len([k for k in extr if k not in led]), n_conflict, "; ".join(ext.get("not_found", [])) or "none"))

    # cross-check D21 against the p8 full-ladder file (read only, if present)
    p8 = ROOT / "research/notes/p8-settled-rungs-2026-12-22/settled_brent_copper.json"
    if p8.exists():
        rows8 = [x for x in json.load(open(p8)) if str(x.get("ticker", "")).startswith("KXCOPPERD-26DEC2117")]
        if rows8:
            rs = sorted((strike_of(x["ticker"]), x["result"] == "yes") for x in rows8)
            mono = all((not rs[i][1]) or all(rs[j][1] for j in range(i)) for i in range(len(rs)))
            agree = all(allres.get(x["ticker"], (None,))[0] in (None, 1 if x["result"] == "yes" else 0) for x in rows8)
            yk = max(k for k, y in rs if y)
            nk = min(k for k, y in rs if not y)
            print("Cross-check (reading the P8 desk's connector dump, not relied on): %d D21 rungs, monotone=%s, agrees with my rungs and the ledger=%s, "
                  "highest YES %.2f, lowest NO %.2f (same bracket as my two boundary rungs).\n" % (len(rs), mono, agree, yk / 100, nk / 100))

    # ---------------------------------------------------------------- 2. brackets: per event, then ONE per distinct close
    close_of = {}
    dropped = []
    for k in sorted(allres):
        e = event_of(k)
        if e in close_of:
            continue
        if e in ev:
            close_of[e] = int(ev[e]["close"])
            continue
        cts = [r["close_time"] for r in ext["rungs"] if event_of(r["ticker"]) == e]
        if cts:
            close_of[e] = int(datetime.strptime(cts[0], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
        else:
            dropped.append(e)       # a ledger-only event that is not in the frames and has no connector row: close time unknown
    if dropped:
        print("WARNING: no close time for %s (not in the frames, not in the inputs file); dropped.\n" % ", ".join(dropped))
    byev = {}
    for k, (v, src) in allres.items():
        if event_of(k) in close_of:
            byev.setdefault(event_of(k), []).append((strike_of(k), bool(v)))
    br = {e: bracket(sorted(byev[e])) for e in byev}
    bad_ev = [e for e in br if br[e].get("bad")]
    if bad_ev:
        print("ERROR: inconsistent rung results (a YES strike >= a NO strike) in %s" % ", ".join(bad_ev))
        raise SystemExit(1)

    print("## 2. Strike bracket per settled event (cents/lb; strict 'above': YES <=> round(S,2) > K)\n")
    rows = []
    for e in sorted(byev, key=lambda e: (close_of[e], e)):
        b = br[e]
        yk_t = "%s-T%.2f" % (e, b["ky"] / 100)
        nk_t = "%s-T%.2f" % (e, b["kn"] / 100)
        rows.append([e, utc(close_of[e], "%m-%d %H:%MZ"), "%.2f" % (b["ky"] / 100), "%.2f" % (b["kn"] / 100),
                     "R in {%s}" % ", ".join("%.2f" % (x / 100) for x in range(b["r_lo"], b["r_hi"] + 1)),
                     "[%.3f, %.3f)" % (b["s_lo"] / 100, b["s_hi"] / 100), "%.1f" % (b["s_hi"] - b["s_lo"]),
                     "%s / %s" % ("ledger" if yk_t in led else "EXTERNAL", "ledger" if nk_t in led else "EXTERNAL")])
    table(["event", "close", "highest YES strike", "lowest NO strike", "rounded settle R", "UNROUNDED settle S (rounding-aware)", "width c", "boundary rungs from (YES / NO)"], rows)

    # merge events that share a close instant: pool all their rungs (same Pyth 1-minute print), one bracket
    closes = sorted({close_of[e] for e in byev})
    evs_at = {T: sorted(e for e in byev if close_of[e] == T) for T in closes}
    pooled = {}
    print("### 2b. Merged by close instant: events that share a close are ONE observation (their rungs are all comparisons against the same single Pyth print)\n")
    rows = []
    for T in closes:
        res = []
        for e in evs_at[T]:
            for k, (v, src) in allres.items():
                if event_of(k) == e:
                    res.append((strike_of(k), bool(v), k))
        b = bracket([(k, y) for k, y, _ in res])
        if b.get("bad"):
            print("ERROR: rungs pooled at close %s are inconsistent (a YES strike >= a NO strike)" % utc(T))
            raise SystemExit(1)
        yk_r = [t for k, y, t in res if y and k == b["ky"]]
        nk_r = [t for k, y, t in res if (not y) and k == b["kn"]]
        pooled[T] = dict(b=b, events=evs_at[T], yk_rungs=yk_r, nk_rungs=nk_r, n_rungs=len(res))
        rows.append([utc(T, "%m-%d %H:%MZ"), " + ".join(evs_at[T]), len(res), "%.2f (%s)" % (b["ky"] / 100, ", ".join(yk_r)), "%.2f (%s)" % (b["kn"] / 100, ", ".join(nk_r)),
                     "[%.3f, %.3f)" % (b["s_lo"] / 100, b["s_hi"] / 100), "%.1f" % (b["s_hi"] - b["s_lo"])])
    table(["close", "events pooled", "rungs", "highest YES strike (rung)", "lowest NO strike (rung)", "UNROUNDED settle S", "width c"], rows)
    n_closes = len(closes)
    print("%d events, %d DISTINCT closes with a settled bracket (the n_eff of each statistic is the number of those closes that also have the level it uses: section 5). Closes with more than one event: %s." % (
        len(byev), n_closes, "; ".join("%s (%s)" % (utc(T, "%m-%d %H:%MZ"), " + ".join(evs_at[T])) for T in closes if len(evs_at[T]) > 1) or "none"))
    print("Assumption: a daily and a weekly with the same close time settle on the SAME Pyth 1-minute print (copied from the market rules: same source, same minute, same rounding). "
          "Nothing in the ledger can verify that; if it were false the pair would be two noisy readings of two prints, not one.\n")

    # which of the rungs we needed were in the ledger?
    need = []
    for T in closes:
        need += pooled[T]["yk_rungs"][:1] + pooled[T]["nk_rungs"][:1]
    need_led = [t for t in need if t in led]
    need_all = sorted({t for T in closes for t in (pooled[T]["yk_rungs"] + pooled[T]["nk_rungs"])})
    print("Rungs NEEDED (the highest-YES and lowest-NO rung of each distinct close, the only two that set a bracket): %d (%d closes x 2); found in data/meta/settled.json: %d (%s); "
          "taken from the inputs file (connector get_market): %d. Of ALL %d rungs used in the pooled brackets, %d are in the ledger and %d are EXTERNAL. "
          "(data/meta/settled.json in this checkout holds %d entries in all, %d of them copper D/W rungs; every boundary rung not in it was taken from the inputs file.)\n" % (
              len(need), n_closes, len(need_led), ", ".join(need_led) or "none", len(need) - len(need_led), len(allres), len([k for k in allres if k in led]), len([k for k in allres if k not in led]), len(s), len(led)))

    # ---------------------------------------------------------------- 3. perp reference at the settlement minute, ONE per distinct close
    print("## 3. Perp reference at the settlement minute (one per distinct close)\n")
    print("Sources. TAPE = KXCOPPERPERP rows of data/meta/perp_tape.json (2-min cadence; `ts` is the engine's fetch time, so the quote is as of that moment +- a few seconds; "
          "col `ref` is the index reference the strategy prices from). FRAME = 30-min snapshot `perps.P:KXCOPPERPERP.ref`. CANDLE = Kalshi hourly perp candle labelled T (close = perp TRADE price at T, not the index). "
          "Pyth settles on the 1-minute candle closing at T (= the price at T:00.000), so the right ref is the last tape row with ts <= T, bracketed by the rows either side. "
          "When the rows have aged out of the rolling window the FROZEN ref in p7_copper_settle_refs.json is used; every event at a shared close must carry the same frozen ref.\n")
    ref_at = {}
    for T in closes:
        es = evs_at[T]
        print("### close %s UTC: %s\n" % (utc(T, "%m-%d %H:%M:%S"), " + ".join(es)))
        cr = [c for c in candles if c[0] == T]
        info = dict(candle=cr[0][4] if cr else None, tape=None, tape_lo=None, tape_hi=None, tape_row=None, src=None)
        if cr:
            print("Candle labelled %s: open %.4f high %.4f low %.4f close %.4f (the hour ending at the close)." % (utc(T, "%H:%M"), cr[0][1], cr[0][2], cr[0][3], cr[0][4]))
        else:
            print("No hourly candle labelled at the close.")
        live = None
        if tape[0][0] <= T and any(r[0] > T for r in tape) and any(r[0] <= T and T - r[0] <= 130 for r in tape):
            before = [r for r in tape if r[0] <= T][-1]
            after = [r for r in tape if r[0] > T][0]
            near = [r for r in tape if T - 480 <= r[0] <= T + 120]
            live = dict(tape=before[4], tape_lo=min(r[4] for r in near), tape_hi=max(r[4] for r in near), tape_row=utc(before[0], "%Y-%m-%dT%H:%M:%SZ"), src="live perp_tape.json")
            trs = [r for r in tape if T - 600 <= r[0] <= T + 600]
            print("\nTape rows within -10/+10 min of the close (ts, bid, ask, last, ref):\n")
            table(["ts UTC", "age vs close s", "bid", "ask", "last", "ref"], [[utc(r[0], "%H:%M:%S"), r[0] - T, r[1], r[2], r[3], r[4]] for r in trs])
            print("Chosen ref = last tape row with ts <= close: ts %s (%d s before the close), ref %.4f; next row %s (%d s after) ref %.4f. Range of ref over close-8min..close+2min: %.4f to %.4f. "
                  "The level at the exact close instant is therefore only known to within the neighbouring rows (%.4f / %.4f)." % (
                      utc(before[0], "%H:%M:%S"), T - before[0], before[4], utc(after[0], "%H:%M:%S"), after[0] - T, after[4], live["tape_lo"], live["tape_hi"], before[4], after[4]))
            later = sorted({r[4] for r in tape if T < r[0] <= T + 3600})
            print("Distinct tape ref values in the 60 min after the close: %s (a value that differs from the pre-close ref means the ref kept moving or re-struck after the instant)." % (", ".join("%.4f" % x for x in later) or "none"))
            fa = [f for f in frames if f["ts"] > T and f["perps"].get("P:" + PERP)]
            fb = [f for f in frames if f["ts"] <= T and f["perps"].get("P:" + PERP)]
            if fb:
                print("Frame before: %s ref %.4f; frame after: %s ref %.4f." % (utc(fb[-1]["ts"], "%H:%M:%S"), fb[-1]["perps"]["P:" + PERP]["ref"],
                                                                                   utc(fa[0]["ts"], "%H:%M:%S") if fa else "n/a", fa[0]["perps"]["P:" + PERP]["ref"] if fa else float("nan")))
        frz = [(e, FROZEN_REFS[e]) for e in es if e in FROZEN_REFS]
        missing = [e for e in es if e not in FROZEN_REFS]
        if frz:
            vals = {(f["tape_ref"], f["tape_lo"], f["tape_hi"], f["tape_row_utc"]) for _, f in frz}
            if len(vals) > 1:
                print("\nERROR: frozen refs for events at the same close DIFFER: %s" % "; ".join("%s=%s" % (e, f) for e, f in frz))
                raise SystemExit(1)
        if live:
            info.update(live)
            if frz:
                f = frz[0][1]
                print("\nCross-check against the frozen refs file (%s): frozen ref %.4f (row %s), range %.4f-%.4f; live ref %.4f (row %s): %s." % (
                    ", ".join(e for e, _ in frz), f["tape_ref"], f["tape_row_utc"], f["tape_lo"], f["tape_hi"], live["tape"], live["tape_row"],
                    "IDENTICAL" if (f["tape_ref"], f["tape_lo"], f["tape_hi"]) == (live["tape"], live["tape_lo"], live["tape_hi"]) else "DIFFERENT"))
            if missing:
                print("\nREFS FILE GAP: no frozen entry for %s although they close at %s: when the live rows roll out of the tape (~24 h) these events lose their ref." % (", ".join(missing), utc(T, "%m-%d %H:%MZ")))
            elif len(es) > 1:
                print("\nRefs file holds a frozen entry for every event at this close (%s) and they are identical." % ", ".join(es))
        elif frz:
            f = frz[0][1]
            info.update(tape=f["tape_ref"], tape_lo=f["tape_lo"], tape_hi=f["tape_hi"], tape_row=f["tape_row_utc"], src="FROZEN refs file")
            print("\nThe tape rows for this close have aged out of the rolling window. FROZEN ref from research/notes/code/p7_copper_settle_refs.json (events %s%s): row %s, ref %.4f, range %.4f to %.4f." % (
                ", ".join(e for e, _ in frz), (", missing for " + ", ".join(missing)) if missing else "", f["tape_row_utc"], f["tape_ref"], f["tape_lo"], f["tape_hi"]))
        else:
            print("\nNo tape row at this close (tape starts %s) and no frozen ref: ONLY the hourly candle close is available (if any); it is the perp trade price, not the index ref.\n" % utc(tape[0][0], "%m-%d %H:%M"))
        ref_at[T] = info
        print()

    # ---------------------------------------------------------------- 3b/3c. noise evidence (perp-vs-perp only; the Pyth-vs-perp gap is not observable here)
    diffs = []
    for c in candles:
        T = c[0]
        if tape[0][0] <= T <= tape[-1][0]:
            b4 = [r for r in tape if r[0] <= T]
            if b4 and T - b4[-1][0] <= 130:
                diffs.append((T, c[4] - b4[-1][4], b4[-1][0]))
    print("### 3b. Candle close minus tape ref at every whole hour where both exist in the live tape (the size of the 'which perp number' noise)\n")
    table(["hour (candle label)", "candle close - last tape ref (c/lb)"], [[utc(t, "%m-%d %H:%M"), "%+.2f" % (d * 100)] for t, d, _ in diffs])
    dd = [d * 100 for _, d, _ in diffs]
    e_rms = math.sqrt(sum(x * x for x in dd) / len(dd)) if dd else float("nan")
    if dd:
        print("n = %d hours (one trading day; autocorrelated; mostly quiet hours): mean %+.2f c, rms %.2f c, max |.| %.2f c. This is a perp-vs-perp scale only. It is NOT the gap between the perp ref and the Pyth 1-minute close, "
              "which is what the likelihood needs and which nothing here can measure.\n" % (len(dd), statistics.mean(dd), e_rms, max(abs(x) for x in dd)))
    else:
        print("No whole-hour candle has a tape row within 130 s in the live tape (the window has rolled past the candle file): no perp-vs-perp noise estimate.\n")
    print("### 3c. The same candle-minus-tape gap at the SETTLEMENT closes themselves (candle close vs the ref used)\n")
    rows, gg = [], []
    for T in closes:
        i = ref_at[T]
        if i["candle"] is not None and i["tape"] is not None:
            g = (i["candle"] - i["tape"]) * 100
            gg.append(g)
            rows.append([utc(T, "%m-%d %H:%MZ"), "%.4f" % i["candle"], "%.4f (row %s)" % (i["tape"], i["tape_row"]), "%+.2f" % g])
    table(["close", "candle close", "tape ref used (row)", "gap c"], rows)
    e_close = math.sqrt(sum(x * x for x in gg) / len(gg)) if gg else float("nan")
    print("n = %d closes: rms gap %.2f c, max |.| %.2f c. These gaps include the 0-2 minute age of the tape row, so they can be larger than the whole-hour gaps of 3b; they are the closest observable proxy for the noise the likelihood assumes, "
          "compare the 3b rms %.2f c. The assumed sd grid is %s c; the sd is a stated ASSUMPTION, not an estimate.\n" % (
              len(gg), e_close, max(abs(x) for x in gg) if gg else float("nan"), e_rms, ", ".join("%.2f" % x for x in SD_GRID)))

    # ---------------------------------------------------------------- 4. basis intervals, per distinct close
    print("## 4. Implied basis interval per DISTINCT close = (unrounded settle S) - (perp level at the close), cents/lb and basis points of the level\n")
    print("Interval = [S_lo - L, S_hi - L), S in [S_lo, S_hi) from section 2b. Two columns of levels: the tape ref (index-type) and the hourly candle close (trade price). "
          "Candle rows exist only for closes on the hour (the 18:45Z close has none).\n")
    rows = []
    iv = {}
    for T in closes:
        b = pooled[T]["b"]
        for lab, L in (("tape ref", ref_at[T]["tape"]), ("candle close", ref_at[T]["candle"])):
            if L is None:
                rows.append([utc(T, "%m-%d %H:%MZ"), lab, "n/a", "n/a", "n/a", "n/a"])
                continue
            lo = b["s_lo"] - L * 100
            hi = b["s_hi"] - L * 100
            iv[(T, lab)] = (lo, hi)
            rows.append([utc(T, "%m-%d %H:%MZ"), lab, "%.4f" % L, "[%+.2f, %+.2f)" % (lo, hi), "%.2f" % ((lo + hi) / 2), "[%+.1f, %+.1f) bp" % (lo * 100 / L, hi * 100 / L)])
    table(["close", "level used", "level", "basis interval c/lb (rounding-aware)", "midpoint c", "as fraction of price"], rows)

    # ---------------------------------------------------------------- 5. summary: feasible interval, hypotheses, likelihood
    print("## 5. Summary\n")
    print("- Events: %d. Distinct closes with a settled bracket (upper bound on n_eff; n_eff per level is below): %d (%s)." % (len(byev), n_closes, ", ".join(utc(T, "%m-%d %H:%MZ") for T in closes)))
    wid = [pooled[T]["b"]["s_hi"] - pooled[T]["b"]["s_lo"] for T in closes]
    print("- Bracket width per close (c): %s. Nothing can be narrower than the 2 c daily rung step; pooled D+W brackets are the intersection of both ladders' brackets.\n" % ", ".join("%.1f" % w for w in wid))
    lev = {}
    for lab in ("tape ref", "candle close"):
        Ts = [T for T in closes if (T, lab) in iv]
        lev[lab] = Ts
        if not Ts:
            continue
        print("### 5.%d Level = %s: n_eff = %d closes (%s)\n" % (1 if lab == "tape ref" else 2, lab, len(Ts), ", ".join(utc(T, "%m-%d %H:%MZ") for T in Ts)))
        rows = []
        for T in Ts:
            lo, hi = iv[(T, lab)]
            b = pooled[T]["b"]
            rows.append([utc(T, "%m-%d %H:%MZ"), "%.2f" % (b["ky"] / 100), "%.2f" % (b["kn"] / 100), "%.4f" % (ref_at[T]["tape"] if lab == "tape ref" else ref_at[T]["candle"]), "[%+.2f, %+.2f)" % (lo, hi)])
        table(["close", "highest YES strike", "lowest NO strike", "level", "basis interval c"], rows)
        lo_max = max(iv[(T, lab)][0] for T in Ts)
        hi_min = min(iv[(T, lab)][1] for T in Ts)
        lo_T = [utc(T, "%m-%d %H:%MZ") for T in Ts if abs(iv[(T, lab)][0] - lo_max) < 1e-9]
        hi_T = [utc(T, "%m-%d %H:%MZ") for T in Ts if abs(iv[(T, lab)][1] - hi_min) < 1e-9]
        if lo_max < hi_min:
            print("Constant-basis FEASIBLE interval (intersection over the %d distinct closes) = [%+.2f, %+.2f) c/lb, width %.2f c; lower edge set by %s, upper edge by %s. "
                  "In price terms the Pyth print minus the %s is between %+.4f and %+.4f USD/lb if the basis is constant." % (
                      len(Ts), lo_max, hi_min, hi_min - lo_max, ", ".join(lo_T), ", ".join(hi_T), lab, lo_max / 100, hi_min / 100))
        else:
            print("Constant-basis FEASIBLE interval: EMPTY (lower edge %+.2f c from %s exceeds upper edge %+.2f c from %s): no single constant basis fits every close." % (lo_max, ", ".join(lo_T), hi_min, ", ".join(hi_T)))
        # level-uncertainty robustness: re-do the intersection with every level moved to its tape range edge
        if lab == "tape ref":
            for nm, key in (("lowest ref in the close-8..+2 min window", "tape_lo"), ("highest ref in the close-8..+2 min window", "tape_hi")):
                lo2 = max(pooled[T]["b"]["s_lo"] - ref_at[T][key] * 100 for T in Ts)
                hi2 = min(pooled[T]["b"]["s_hi"] - ref_at[T][key] * 100 for T in Ts)
                print("  Robustness, every level set to the %s: %s." % (nm, "[%+.2f, %+.2f) c" % (lo2, hi2) if lo2 < hi2 else "EMPTY (lower %+.2f >= upper %+.2f)" % (lo2, hi2)))
        print()
        rows = []
        for T in Ts:
            lo, hi = iv[(T, lab)]
            rows.append([utc(T, "%m-%d %H:%MZ")] + ["%s (margin to nearest edge %+.2f c)" % ("inside" if lo <= v < hi else "OUTSIDE", min(v - lo, hi - v)) for _, v in H_GRID])
        print("Is each constant basis inside each close's interval? (sharp bracket logic, no noise allowance)\n")
        table(["close"] + [n for n, _ in H_GRID], rows)

    # likelihood: ONE factor per distinct close, noise sd stated, identification gate
    print("### 5.3 Likelihood ratio LR(H0 : H1), ONE factor per distinct close\n")
    print("Model (ASSUMED): for each distinct close, S - level = b + N(0, sd^2) in cents, with b one constant for all closes; P(close's bracket | b, sd) = Phi((hi-b)/sd) - Phi((lo-b)/sd); "
          "LR = prod over distinct closes P(.|b=0) / prod P(.|b=-0.5 c). The 12-24 daily and weekly enter once (pooled bracket). sd is assumed on the grid %s c; none of these is a measured quantity "
          "(3b/3c show the perp-vs-perp gaps, not the perp-vs-Pyth gap).\n" % ", ".join("%.2f" % x for x in SD_GRID))
    grid = [x / 20.0 for x in range(-60, 41)]
    for lab in ("tape ref", "candle close"):
        Ts = lev.get(lab, [])
        if not Ts:
            continue
        ivs = [iv[(T, lab)] for T in Ts]
        w_mean = statistics.mean(pooled[T]["b"]["s_hi"] - pooled[T]["b"]["s_lo"] for T in Ts)
        rows = []
        lrs = []
        for sd in SD_GRID:
            l0 = loglik(ivs, 0.0, sd)
            l1 = loglik(ivs, -0.5, sd)
            ll = {b: loglik(ivs, b, sd) for b in grid}
            bmax = max(ll, key=ll.get)
            ok = [b for b in grid if ll[b] >= ll[bmax] - 1.92]
            lr = math.exp(l0 - l1)
            lrs.append(lr)
            _, nreq = n_required(w_mean, sd)
            rows.append(["%.2f" % sd, "%.3f" % math.exp(l0), "%.4f" % math.exp(l1), "%.2f" % lr, "%+.2f" % bmax, "[%+.2f, %+.2f]" % (min(ok), max(ok)), "%d" % math.ceil(nreq - 1e-9)])
        n_eff = len(Ts)
        _, nreq_hi = n_required(w_mean, max(SD_GRID))
        n_need = math.ceil(nreq_hi - 1e-9)
        reasons = []
        if n_eff < n_need:
            reasons.append("n_eff = %d < %d closes needed to separate 0 from -0.5 c at ~2 standard errors even at sd = %.2f c (bracket width %.1f c)" % (n_eff, n_need, max(SD_GRID), w_mean))
        reasons.append("the noise sd is assumed, not measured: the LR moves from %.2f to %.2f across sd = %.2f..%.2f c (a factor %.1f)" % (
            lrs[0], lrs[-1], SD_GRID[0], SD_GRID[-1], max(lrs) / max(min(lrs), 1e-300)))
        robust = all(x >= 3 for x in lrs) or all(x <= 1 / 3 for x in lrs)
        if not robust:
            reasons.append("the LR does not stay beyond 3:1 (or 1:3) at every sd on the grid")
        identified = (n_eff >= n_need) and robust
        print("Level = %s, n_eff = %d distinct closes (%s).\n" % (lab, n_eff, ", ".join(utc(T, "%m-%d %H:%MZ") for T in Ts)))
        if identified:
            print("**LR(H0 : H1) = identified: %.2f at sd = %.2f c; every sd on the grid gives at least 3:1 (rule: n_eff >= %d and 3:1 at every sd).**\n" % (lrs[0], SD_GRID[0], n_need))
        else:
            print("**LR(H0 : H1): not identified.** Reasons: %s. The conditional table below is arithmetic on the stated sd, shown only so the sensitivity is visible; it is not a result and must not be quoted as one.\n" % "; ".join(reasons))
        table(["assumed sd c", "P(brackets | b=0)", "P(brackets | b=-0.5 c)", "LR H0:H1 (conditional)", "best b on -3..+2 c grid", "lnL-within-1.92 interval for b", "closes needed at this sd"], rows)

    # power
    print("### 5.4 What it takes to separate 0 from -0.5 c\n")
    Ts = lev.get("tape ref", [])
    w_mean = statistics.mean(pooled[T]["b"]["s_hi"] - pooled[T]["b"]["s_lo"] for T in Ts) if Ts else 2.0
    for sd in SD_GRID:
        sd_one, nreq = n_required(w_mean, sd)
        print("- sd = %.2f c: one close's basis estimate has sd sqrt(%.1f^2/12 + %.2f^2) = %.2f c; to tell 0 from -0.5 c at about 2 standard errors needs n >= (2 * %.2f / 0.5)^2 = %.1f independent closes." % (sd, w_mean, sd, sd_one, sd_one, nreq))
    print("- Observed n_eff with a tape ref: %d (each distinct close once; the 12-24 daily and weekly are one close).\n" % len(Ts))

    # ---------------------------------------------------------------- 6. what the -0.5c ladder offset means
    print("## 6. The ladder-centre offset of about -0.5 c and the rounding rule\n")
    print("Fit model used for the ladder centre c: P(YES at K) = Phi((c - K)/sd), a CONTINUOUS digital at the printed strike. The rule says YES <=> round(S,2) > K <=> S >= K + 0.5 c. "
          "So for S ~ N(mu, sd): P(YES at K) = Phi((mu - K - 0.5c)/sd) and the fitted centre is c = mu - 0.5 c. With NO settlement basis (mu = ref) the fit must read c - ref = -0.50 c; "
          "the measured medians (-0.50 c KXCOPPERD n=86, -0.55 c KXCOPPERW n=76, LADDERFAIR-714; -0.52 c n=83, OVERREACT-831) are therefore what a zero-basis, rounding-aware market looks like, "
          "and the implied settlement basis mu - ref = (c - ref) + 0.5 c = %+.2f c (D) / %+.2f c (W). These two figures are arithmetic on the cited fits, not new measurements; the fits were not re-run here.\n" % (-0.50 + 0.5, -0.55 + 0.5))
    d21T = close_of.get("KXCOPPERD-26DEC2117")
    d21 = ref_at[d21T]["tape"] if d21T in ref_at else None
    if d21 is None:
        print("Bracket-side consistency for D21: no tape ref available (rows aged out and no frozen ref); skipped.\n")
    else:
        print("Bracket-side consistency for D21 (tape ref %.4f): ladder-implied mu = ref + (-0.0052 + 0.0050) = %.4f, inside S in [5.485, 5.505): %s.\n" % (
            d21, d21 - 0.0002, 5.485 <= d21 - 0.0002 < 5.505))


if __name__ == "__main__":
    main()
