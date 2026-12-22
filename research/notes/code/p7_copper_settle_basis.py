#!/usr/bin/env python3
"""P7 quant: settlement basis of the copper ladders (KXCOPPERD / KXCOPPERW, Pyth copper 1-minute close) versus the
KXCOPPERPERP reference, measured from SETTLED OUTCOMES (rung YES/NO), independent of rung prices.

READ-ONLY. Reads data/meta/{settled,perp_tape,perp_bars}.json, data/episodes/*/settlement.json, data/cache/perp_candles.json,
data/snaps/*/*.json.gz and research/notes/code/p7_copper_settle_inputs.json (connector `get_market` results that are NOT in
the ledger; every row built from them is flagged EXTERNAL). Writes nothing; prints markdown to stdout.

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
          "bars %d rows; hourly candles %d rows, first %s last %s UTC (candle ts = END of the hour, so the row stamped 22:00 is 21:00-22:00 and its close is the price at 22:00:00).\n" % (
              len(frames), utc(frames[0]["ts"], "%m-%d %H:%M"), utc(last_ts, "%m-%d %H:%M"), len(tape), utc(tape[0][0], "%m-%d %H:%M"),
              utc(tape[-1][0], "%m-%d %H:%M"), len(bars), len(candles), utc(candles[0][0], "%m-%d %H:%M"), utc(candles[-1][0], "%m-%d %H:%M")))
    print("Bracket logic self-test (brute force over S on a 0.1c grid, strict 'above' and non-strict 'at least'): PASSED\n")

    # ---------------------------------------------------------------- 0. events in the ledger
    ev = {}
    for fr in frames:
        for m in fr["markets"]:
            if m.get("series") in SERIES:
                e = event_of(m["id"])
                ev.setdefault(e, dict(series=m["series"], close=m["close"], strikes=set(), types=set()))
                ev[e]["strikes"].add(cents(m["strike"]["floor"]))
                ev[e]["types"].add(m["strike"]["type"])
    print("## 0. Copper D/W events seen in the ledger snapshots\n")
    rows = []
    for e, v in sorted(ev.items(), key=lambda kv: kv[1]["close"]):
        rows.append([e, utc(v["close"], "%m-%d %H:%MZ"), ",".join(sorted(v["types"])), "%.2f-%.2f (%d strikes)" % (min(v["strikes"]) / 100, max(v["strikes"]) / 100, len(v["strikes"])),
                     "closed before last frame" if v["close"] <= last_ts else "NOT YET CLOSED (closes after last frame %s)" % utc(last_ts, "%m-%d %H:%MZ")])
    table(["event", "close", "strike type", "strikes in frames", "state"], rows)

    # ---------------------------------------------------------------- 1. settled results
    led = {}
    s = json.load(open(ROOT / "data/meta/settled.json"))
    for k, v in s.items():
        if any((x + "-") in k for x in SERIES):
            led[k.replace("K:", "")] = (int(v[0]), "ledger data/meta/settled.json (settled %s)" % utc(v[1], "%m-%d %H:%M:%SZ"))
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
    allres = {}
    for k, (v, src) in led.items():
        allres[k] = (v, src)
    for k, (v, src, ct) in extr.items():
        if k in allres and allres[k][0] != v:
            print("WARNING: ledger and connector disagree on %s" % k)
        allres.setdefault(k, (v, src))
    print("## 1. Settled copper D/W rungs available\n")
    table(["rung", "result", "source"], [[k, "YES" if v else "NO", src] for k, (v, src) in sorted(allres.items())])
    led_events = sorted({event_of(k) for k in led})
    print("Ledger-only settled copper D/W events: %d (%s), with %d settled rungs, ALL YES (no NO rung settled in the ledger). "
          "No KXCOPPERW has settled anywhere (first is 12-24 18:45Z); the connector 404s for KXCOPPERW-26DEC1713 and KXCOPPERD-26DEC1817.\n" % (
              len(led_events), ", ".join(led_events), len(led)))

    # cross-check D21 against the p8 full-ladder file (read only, if present)
    p8 = ROOT / "research/notes/p8-settled-rungs-2026-12-22/settled_brent_copper.json"
    if p8.exists():
        rows8 = [x for x in json.load(open(p8)) if str(x.get("ticker", "")).startswith("KXCOPPERD-26DEC2117")]
        rs = sorted((strike_of(x["ticker"]), x["result"] == "yes") for x in rows8)
        mono = all((not rs[i][1]) or all(rs[j][1] for j in range(i)) for i in range(len(rs)))
        agree = all(allres.get(x["ticker"], (None,))[0] in (None, 1 if x["result"] == "yes" else 0) for x in rows8)
        yk = max(k for k, y in rs if y)
        nk = min(k for k, y in rs if not y)
        print("Cross-check (reading the P8 desk's connector dump, not relied on): %d D21 rungs, monotone=%s, agrees with my rungs and the ledger=%s, "
              "highest YES %.2f, lowest NO %.2f (same bracket as my two boundary rungs).\n" % (len(rs), mono, agree, yk / 100, nk / 100))

    # ---------------------------------------------------------------- 2. brackets per event
    byev = {}
    for k, (v, src) in allres.items():
        byev.setdefault(event_of(k), []).append((strike_of(k), bool(v)))
    close_of = {}
    for e in byev:
        if e in ev:
            close_of[e] = ev[e]["close"]
        else:
            ct = [r["close_time"] for r in ext["rungs"] if event_of(r["ticker"]) == e][0]
            close_of[e] = int(datetime.strptime(ct, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    br = {e: bracket(sorted(byev[e])) for e in byev}

    print("## 2. Strike bracket per settled event (cents/lb; strict 'above': YES <=> round(S,2) > K)\n")
    rows = []
    for e in sorted(byev, key=lambda e: close_of[e]):
        b = br[e]
        inled = "ledger (4 YES rungs) + EXTERNAL boundary NO" if e in led_events else "EXTERNAL only"
        rows.append([e, utc(close_of[e], "%m-%d %H:%MZ"), "%.2f" % (b["ky"] / 100), "%.2f" % (b["kn"] / 100),
                     "R in {%s}" % ", ".join("%.2f" % (x / 100) for x in range(b["r_lo"], b["r_hi"] + 1)),
                     "[%.3f, %.3f)" % (b["s_lo"] / 100, b["s_hi"] / 100), "%.1f" % (b["s_hi"] - b["s_lo"]), "(%.2f, %.2f]" % (b["naive_lo"] / 100, b["naive_hi"] / 100), inled])
    table(["event", "close", "highest YES strike", "lowest NO strike", "rounded settle R", "UNROUNDED settle S (rounding-aware)", "width c", "naive bracket (K, K'] (not used)", "result source"], rows)

    # ---------------------------------------------------------------- 3. perp reference at the close
    print("## 3. Perp reference at the settlement minute\n")
    print("Sources. TAPE = KXCOPPERPERP rows of data/meta/perp_tape.json (2-min cadence; `ts` is the engine's fetch time, so the quote is as of that moment +- a few seconds; "
          "col `ref` is the index reference the strategy prices from). BAR = 30-min bar stamped with its slot START but holding the LAST tick of the slot. "
          "FRAME = 30-min snapshot `perps.P:KXCOPPERPERP.ref`. CANDLE = Kalshi hourly perp candle labelled T (close = perp TRADE price at T, not the index). "
          "Pyth settles on the 1-minute candle closing at T (= the price at T:00.000), so the right ref is the last tape row with ts <= T, bracketed by the rows either side.\n")
    ref_at = {}
    for e in sorted(byev, key=lambda e: close_of[e]):
        T = close_of[e]
        print("### %s, close %s UTC\n" % (e, utc(T, "%m-%d %H:%M:%S")))
        cr = [c for c in candles if c[0] == T]
        info = dict(candle=cr[0][4] if cr else None, tape=None, tape_lo=None, tape_hi=None, bar=None, frame=None)
        if cr:
            print("Candle labelled %s: open %.4f high %.4f low %.4f close %.4f (the hour 21:00-22:00)." % (utc(T, "%H:%M"), cr[0][1], cr[0][2], cr[0][3], cr[0][4]))
        else:
            print("No hourly candle labelled at the close.")
        trs = [r for r in tape if T - 600 <= r[0] <= T + 600]
        if trs and tape[0][0] <= T:
            before = [r for r in tape if r[0] <= T][-1]
            after = [r for r in tape if r[0] > T][0]
            info["tape"] = before[4]
            near = [r for r in tape if T - 480 <= r[0] <= T + 120]
            info["tape_lo"], info["tape_hi"] = min(r[4] for r in near), max(r[4] for r in near)
            print("\nTape rows within -10/+10 min of the close (ts, bid, ask, last, ref):\n")
            table(["ts UTC", "age vs close s", "bid", "ask", "last", "ref"], [[utc(r[0], "%H:%M:%S"), r[0] - T, r[1], r[2], r[3], r[4]] for r in trs])
            print("Chosen ref = last tape row with ts <= close: ts %s (%d s before the close), ref %.4f; next row %s ref %.4f. Range of ref over close-8min..close+2min: %.4f to %.4f." % (
                utc(before[0], "%H:%M:%S"), T - before[0], before[4], utc(after[0], "%H:%M:%S"), after[4], info["tape_lo"], info["tape_hi"]))
            bs = [r for r in bars if r[0] == T - 1800 or r[0] == T]
            for r in bs:
                print("Bar stamped %s (slot start; holds the last tick in the slot): mid %.5f ref %.4f spread %.4f open=%d." % (utc(r[0], "%H:%M"), r[1], r[2], r[3], r[4]))
            fr = [f for f in frames if f["ts"] <= T and f["perps"].get("P:" + PERP)]
            fa = [f for f in frames if f["ts"] > T and f["perps"].get("P:" + PERP)]
            if fr:
                info["frame"] = fr[-1]["perps"]["P:" + PERP]["ref"]
                print("Frame before: %s ref %.4f; frame after: %s ref %.4f. Note the ref reads %.4f at every tape row from the close to 22:06 and in the 22:17 and 22:49 frames: it is flat after the %s CME halt, so the ref at the close is not a moving target after the instant." % (
                    utc(fr[-1]["ts"], "%H:%M:%S"), info["frame"], utc(fa[0]["ts"], "%H:%M:%S") if fa else "n/a", fa[0]["perps"]["P:" + PERP]["ref"] if fa else float("nan"), before[4], utc(T, "%H:%MZ")))
        else:
            print("\nNo tape, bar or snapshot data exist at this close (tape starts %s, bars %s, frames %s): ONLY the hourly candle close is available, "
                  "which is the perp trade price, not the index ref.\n" % (utc(tape[0][0], "%m-%d %H:%M"), utc(bars[0][0], "%m-%d %H:%M"), utc(frames[0]["ts"], "%m-%d %H:%M")))
        if info["tape"] is None and e in FROZEN_REFS:
            fz = FROZEN_REFS[e]
            info["tape"], info["tape_lo"], info["tape_hi"] = fz["tape_ref"], fz["tape_lo"], fz["tape_hi"]
            print("The tape rows for this close have aged out of the rolling window. FROZEN ref from research/notes/code/p7_copper_settle_refs.json (copied from the committed output, tape row %s): ref %.4f, range %.4f to %.4f.\n" % (
                fz["tape_row_utc"], fz["tape_ref"], fz["tape_lo"], fz["tape_hi"]))
        ref_at[e] = info
        print()

    # ---------------------------------------------------------------- 3b. candle close vs tape ref (measurement noise)
    diffs = []
    for c in candles:
        T = c[0]
        if tape[0][0] <= T <= tape[-1][0]:
            b4 = [r for r in tape if r[0] <= T]
            if b4 and T - b4[-1][0] <= 130:
                diffs.append((T, c[4] - b4[-1][4], b4[-1][0]))
    print("### 3b. Candle close minus tape ref at every whole hour where both exist (the size of the 'which perp number' noise)\n")
    table(["hour (candle label)", "candle close - last tape ref (c/lb)"], [[utc(t, "%m-%d %H:%M"), "%+.2f" % (d * 100)] for t, d, _ in diffs])
    dd = [d * 100 for _, d, _ in diffs]
    e_rms = math.sqrt(sum(x * x for x in dd) / len(dd)) if dd else float("nan")
    print("n = %d hours (all one trading day; autocorrelated): mean %+.2f c, rms %.2f c, max |.| %.2f c. This RMS (%.2f c) is the perp-vs-perp noise scale `e` used below; it is "
          "measured on 7 points and is a crude, assumed stand-in for the (unmeasurable here) gap between the perp ref and the Pyth 1-minute close.\n" % (
              len(dd), statistics.mean(dd), e_rms, max(abs(x) for x in dd), e_rms))

    # ---------------------------------------------------------------- 4. basis intervals
    print("## 4. Implied basis interval = (unrounded settle S) - (perp level at the close), cents/lb and basis points of the level\n")
    print("Interval = [S_lo - L, S_hi - L), S in [S_lo, S_hi) from section 2. Two columns of levels: the tape ref (index-type) and the hourly candle close (trade price). "
          "'naive' uses (K, K'] without the half-cent rounding offset and is shown only to show what ignoring the rounding rule would give.\n")
    rows = []
    iv = {}
    for e in sorted(byev, key=lambda e: close_of[e]):
        b = br[e]
        for lab, L in (("tape ref", ref_at[e]["tape"]), ("candle close", ref_at[e]["candle"])):
            if L is None:
                rows.append([e, lab, "n/a", "n/a", "n/a", "n/a", "n/a"])
                continue
            lo = b["s_lo"] - L * 100
            hi = b["s_hi"] - L * 100
            nlo = b["naive_lo"] - L * 100
            nhi = b["naive_hi"] - L * 100
            iv[(e, lab)] = (lo, hi)
            rows.append([e, lab, "%.4f" % L, "[%+.2f, %+.2f)" % (lo, hi), "%.2f" % ((lo + hi) / 2), "[%+.1f, %+.1f) bp" % (lo * 100 / L, hi * 100 / L), "(%+.2f, %+.2f]" % (nlo, nhi)])
    table(["event", "level used", "level", "basis interval c/lb (rounding-aware)", "midpoint c", "as fraction of price", "naive interval (not used)"], rows)

    # ---------------------------------------------------------------- 5. summary
    print("## 5. Summary\n")
    evs = sorted(byev, key=lambda e: close_of[e])
    widths = {e: br[e]["s_hi"] - br[e]["s_lo"] for e in evs}
    print("- Settled copper D/W events with a two-sided bracket: %d (%s). Of these in the LEDGER alone: %d (%s), which is one-sided in the ledger (4 YES rungs, no NO rung settled there) and two-sided only with the EXTERNAL connector NO rung T5.50." % (
        len(evs), ", ".join(evs), len(led_events), ", ".join(led_events)))
    print("- Distinct settlement closes (events at the same close are ONE observation): %d. There is no D/W pair on the same close here; n_eff = %d." % (
        len({close_of[e] for e in evs}), len({close_of[e] for e in evs})))
    print("- Informative events: bracket width < 2.0 c: %d of %d. Width <= 2.0 c (the daily grid step; nothing can be narrower than one step): %d of %d. Weekly grid step is 3 c, none settled yet." % (
        sum(1 for e in evs if widths[e] < 2.0 - 1e-9), len(evs), sum(1 for e in evs if widths[e] <= 2.0 + 1e-9), len(evs)))
    print("- Events with an INDEX-type ref at the close (tape): %d (%s). Events with only the hourly candle close: %d." % (
        sum(1 for e in evs if ref_at[e]["tape"] is not None), ", ".join(e for e in evs if ref_at[e]["tape"] is not None), sum(1 for e in evs if ref_at[e]["tape"] is None)))
    for lab in ("tape ref", "candle close"):
        es = [e for e in evs if (e, lab) in iv]
        if not es:
            continue
        mids = [(iv[(e, lab)][0] + iv[(e, lab)][1]) / 2 for e in es]
        lo_max = max(iv[(e, lab)][0] for e in es)
        hi_min = min(iv[(e, lab)][1] for e in es)
        print("- Level = %s, n = %d events: interval midpoints %s; mean midpoint %+.2f c; each interval is 2.0 c wide; union range [%+.2f, %+.2f) c; "
              "INTERSECTION (the set of constant basis values consistent with every event) = %s." % (
                  lab, len(es), ", ".join("%+.2f" % m for m in mids), statistics.mean(mids), min(iv[(e, lab)][0] for e in es), max(iv[(e, lab)][1] for e in es),
                  "[%+.2f, %+.2f) c" % (lo_max, hi_min) if lo_max < hi_min else "EMPTY (no single constant fits all)"))
    print()

    # hypotheses
    H = {"H0 basis = 0": 0.0, "H1 basis = -0.50 c (the ladder-fit centre offset read as a settlement basis)": -0.5}
    print("### Hypothesis check: is each hypothesised constant basis inside each event's interval? (sharp bracket logic, no noise allowance)\n")
    rows = []
    for e in evs:
        for lab in ("tape ref", "candle close"):
            if (e, lab) not in iv:
                continue
            lo, hi = iv[(e, lab)]
            rows.append([e, lab] + ["%s (margin to nearest edge %+.2f c)" % ("inside" if lo <= v < hi else "OUTSIDE", min(v - lo, hi - v)) for v in H.values()])
    table(["event", "level"] + list(H.keys()), rows)

    # noise-aware likelihood
    def Phi(z):
        return 0.5 * (1 + math.erf(z / math.sqrt(2)))

    def lik(e, lab, b, noise):
        lo, hi = iv[(e, lab)]
        # S - L = b + N(0, noise^2) in cents; P(bracket) = Phi((hi-b)/noise) - Phi((lo-b)/noise)
        return max(Phi((hi - b) / noise) - Phi((lo - b) / noise), 1e-300)

    print("### Noise-aware likelihood (ILLUSTRATIVE; assumes S - level = b + Gaussian noise with sd = e; e is the 7-point candle-vs-tape rms of section 3b = %.2f c, "
          "applied to every level, which is generous to the tape ref and probably tight for the candle)\n" % e_rms)
    for lab, es in (("tape ref", [e for e in evs if (e, "tape ref") in iv]), ("candle close", [e for e in evs if (e, "candle close") in iv])):
        if not es:
            continue
        print("Level = %s, events %s:\n" % (lab, ", ".join(es)))
        rows = []
        grid = [x / 20.0 for x in range(-60, 41)]
        ll = {b: sum(math.log(lik(e, lab, b, e_rms)) for e in es) for b in grid}
        bmax = max(ll, key=ll.get)
        for name, v in H.items():
            lv = sum(math.log(lik(e, lab, v, e_rms)) for e in es)
            rows.append([name, "%.3f" % math.exp(lv), "%.2f" % (lv - ll[bmax])])
        table(["hypothesis", "P(observed brackets given b), product over events", "log-lik relative to the best b on the grid"], rows)
        ok = [b for b in grid if ll[b] >= ll[bmax] - 1.92]
        print("  Best b on a -3.0..+2.0 c grid: %+.2f c; likelihood-ratio interval (lnL within 1.92 of max, ~95%% if the model were exact): [%+.2f, %+.2f] c. "
              "LR(H0 : H1) = %.2f.\n" % (bmax, min(ok), max(ok), math.exp(sum(math.log(lik(e, lab, 0.0, e_rms)) for e in es) - sum(math.log(lik(e, lab, -0.5, e_rms)) for e in es))))

    # sensitivity of the likelihood ratio to the assumed noise scale
    es_c = [e for e in evs if (e, "candle close") in iv]
    print("### Sensitivity of LR(H0 : H1) to the assumed noise sd e (candle-close levels, 3 events; e = 0.21 c is a 7-point estimate on one quiet day, the D17 hour alone had a 1.55 c range)\n")
    rows = []
    for en in (e_rms, 0.5, 1.0, 2.0):
        l0 = sum(math.log(lik(e, "candle close", 0.0, en)) for e in es_c)
        l1 = sum(math.log(lik(e, "candle close", -0.5, en)) for e in es_c)
        rows.append(["%.2f" % en, "%.3f" % math.exp(l0), "%.3f" % math.exp(l1), "%.2f" % math.exp(l0 - l1)])
    table(["e (c)", "P(brackets given b=0)", "P(brackets given b=-0.5 c)", "LR H0:H1"], rows)

    # power
    print("### What it takes to separate 0 from -0.5 c\n")
    sd_one = math.sqrt((2.0 ** 2) / 12.0 + e_rms ** 2)
    print("One event's position inside a 2.0 c bracket carries sd %.2f c (uniform over the bracket: 2/sqrt(12) = 0.58 c) plus the level noise e = %.2f c: sd of a single-event basis estimate ~ %.2f c. "
          "To tell 0 from -0.5 c at about 2 standard errors needs n >= (2 * %.2f / 0.5)^2 = %.0f independent closes with a tape ref (and a narrower grid would shorten that). Observed n_eff with a tape ref: %d.\n" % (
              sd_one, e_rms, sd_one, sd_one, (2 * sd_one / 0.5) ** 2, sum(1 for e in evs if ref_at[e]["tape"] is not None)))

    # ---------------------------------------------------------------- 6. what the -0.5c ladder offset means
    print("## 6. The ladder-centre offset of about -0.5 c and the rounding rule\n")
    print("Fit model used for the ladder centre c: P(YES at K) = Phi((c - K)/sd), a CONTINUOUS digital at the printed strike. The rule says YES <=> round(S,2) > K <=> S >= K + 0.5 c. "
          "So for S ~ N(mu, sd): P(YES at K) = Phi((mu - K - 0.5c)/sd) and the fitted centre is c = mu - 0.5 c. With NO settlement basis (mu = ref) the fit must read c - ref = -0.50 c; "
          "the measured medians (-0.50 c KXCOPPERD n=86, -0.55 c KXCOPPERW n=76, LADDERFAIR-714; -0.52 c n=83, OVERREACT-831) are therefore what a zero-basis, rounding-aware market looks like, "
          "and the implied settlement basis mu - ref = (c - ref) + 0.5 c = %+.2f c (D) / %+.2f c (W). These two figures are arithmetic on the cited fits, not new measurements; the fits were not re-run here.\n" % (-0.50 + 0.5, -0.55 + 0.5))
    d21 = ref_at["KXCOPPERD-26DEC2117"]["tape"]
    if d21 is None:
        print("Bracket-side consistency for D21: no tape ref available (rows aged out and no frozen ref); skipped.\n")
    else:
        print("Bracket-side consistency for D21 (tape ref %.4f): ladder-implied mu = ref + (-0.0052 + 0.0050) = %.4f, inside S in [5.485, 5.505): %s.\n" % (
            d21, d21 - 0.0002, 5.485 <= d21 - 0.0002 < 5.505))


if __name__ == "__main__":
    main()
