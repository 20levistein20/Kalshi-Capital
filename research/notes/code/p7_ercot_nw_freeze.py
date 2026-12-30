#!/usr/bin/env python3
"""P7 INVENTORY-717, December 2026 ERCOT monthlies: KXERCOTNORTHM, KXERCOTWESTM (new) and KXERCOTHOUM (refresh of 12-27).
Paper only; writes NOTHING under data/. Reads data/meta/power_spp.json (engine/powerspp.py recorder) and the recorded frames
(engine.panel.frames). Deterministic: no wall clock, no randomness; the clock is the newest recorded frame / power-file stamp.

Run from the repo root:  python3 -I research/notes/code/p7_ercot_nw_freeze.py            (build inputs from data/, freeze)
                         python3 -I research/notes/code/p7_ercot_nw_freeze.py --verify   (recompute from the stored input file only)
Files written next to the note (live mode): p7-ercot-nw-freeze-2026-12-30.input.json   (the exact numbers used)
                                            p7-ercot-nw-freeze-2026-12-30.frozen.json  (the calls; sha256 printed)

THE RULE (the 12-27 note, p7_ercot_dec_mtd_freeze.py + sections 2 and 4). The note prints, for each strike K, the mean the MISSING
intervals must average for the month to end ABOVE K ("need") next to the lowest/highest mean of a same-length window of the
filed intervals (script: rolling window = number of missing intervals, step 24 intervals; 12-27 window 458 -> min 14.95, max 34.95),
and calls T20 YES (need 4.21, far under every window) and T30..T100 NO (need 50.0 .. 370.5, over the highest window).
The note never wrote a numeric rule for the middle, so this script applies the same comparison symmetrically and nothing else:
    YES      if need <  lowest same-length window mean of the filed intervals   (the rest would have to average lower than anything filed)
    NO       if need >  highest same-length window mean                         (the rest would have to average higher than anything filed)
    NO CALL  otherwise (the rung is inside the range the filed month has produced), or if the hub has fewer recorded intervals than
             the 12-27 freeze had (2,326 of 2,976 = 78.2%).
No judgement term (the 12-27 note's 'expected final mean 22-25' and its tail probabilities) is used. The --replay block below reruns the
rule on the 12-27 slice of the file (Dec 3 .. Dec 27 label 0530) and must print the seven 12-27 calls.
"""
import calendar, hashlib, json, math, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
NOTES = os.path.join(ROOT, "research", "notes")
INP = os.path.join(NOTES, "p7-ercot-nw-freeze-2026-12-30.input.json")
OUT = os.path.join(NOTES, "p7-ercot-nw-freeze-2026-12-30.frozen.json")
N_TOTAL = 31 * 96
HUBS = {"HB_HOUSTON": "KXERCOTHOUM", "HB_NORTH": "KXERCOTNORTHM", "HB_WEST": "KXERCOTWESTM"}
STRIKES = (10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 65, 100)
STEP = 24
MIN_RECORDED = 2326            # the 12-27 freeze's own coverage; fewer than this -> NO CALL
FROZEN_1227 = {"n": 2326, "sum": 56780.76}   # HB_HOUSTON Dec 3..27 label 0530, from the 12-27 note


def labels_sorted(rows):
    return sorted(rows)        # 'HHMM' zero padded, '2400' last


def build_inputs():
    sys.path.insert(0, ROOT)
    from pathlib import Path
    from engine import panel
    doc = json.load(open(os.path.join(ROOT, "data", "meta", "power_spp.json")))
    cols = doc["cols"]
    inp = {"power_file_fetched_ts": doc.get("fetched"), "hubs": {}, "quotes": {}}
    for hub in HUBS:
        i = cols.index(hub)
        days = {}
        for d in sorted(k for k in doc["days"] if k.startswith("2026-12-")):
            rows = doc["days"][d]
            days[d] = [[lab, rows[lab][i]] for lab in labels_sorted(rows) if rows[lab][i] is not None]
        inp["hubs"][hub] = days
    last, cnt, first = {}, {}, {}
    nfr, lastts = 0, None
    for f in panel.frames(Path(ROOT) / "data"):
        nfr += 1
        lastts = f["ts"]
        for m in f["markets"]:
            if m.get("series") in HUBS.values() and "-01DEC26-" in m["id"]:
                last[m["id"]] = {"ts": f["ts"], **{k: m.get(k) for k in ("yb", "ya", "ybs", "yas", "nb", "na", "last", "vol", "vol24", "oi")}}
                cnt[m["id"]] = cnt.get(m["id"], 0) + 1
                first.setdefault(m["id"], f["ts"])
    for k in last:
        last[k]["frames"] = cnt[k]
        last[k]["first_ts"] = first[k]
    inp["quotes"] = last
    inp["last_frame_ts"] = lastts
    inp["n_frames_scanned"] = nfr
    return inp


def tstr(ts):
    return time.strftime("%Y-%m-%d %H:%MZ", time.gmtime(ts)) if ts else "-"


def windows(seq, w):
    return [sum(seq[k:k + w]) / w for k in range(0, len(seq) - w + 1, STEP)] if 0 < w <= len(seq) else []


def call_for(need, lo, hi, n_rec):
    if n_rec < MIN_RECORDED or lo is None:
        return "NO CALL"
    if need < lo:
        return "YES"
    if need > hi:
        return "NO"
    return "NO CALL"


def analyse(inp, out):
    P = out.append
    res = {"hubs": {}}
    P(f"inputs: power file fetched {tstr(inp['power_file_fetched_ts'])}, last recorded frame {tstr(inp['last_frame_ts'])}, frames scanned {inp['n_frames_scanned']}")
    P(f"rule: need = (K*{N_TOTAL} - sum)/missing; YES if need < min same-length window mean; NO if need > max; else NO CALL; NO CALL if recorded < {MIN_RECORDED}")
    for hub, ser in HUBS.items():
        days = inp["hubs"][hub]
        seq = [v for d in sorted(days) for (_lab, v) in days[d]]
        n, s = len(seq), math.fsum(seq)
        miss = N_TOTAL - n
        full = sum(1 for d in days if len(days[d]) >= 92)
        short = {d: len(v) for d, v in days.items() if len(v) < 96}
        lo_p, hi_p = min(seq), max(seq)
        w = windows(seq, miss)
        lo, hi = (min(w), max(w)) if w else (None, None)
        dm = {d: math.fsum(v for _l, v in days[d]) / len(days[d]) for d in sorted(days) if len(days[d]) >= 92}
        P("")
        P(f"=== {hub} / {ser}-01DEC26 ===")
        P(f"recorded {n}/{N_TOTAL} = {n / N_TOTAL:.4%} (missing {miss}); days {len(days)} {min(days)}..{max(days)}, complete days (>=92) {full}; sum {s:.2f}; MTD mean {s / n:.4f}")
        P(f"days short of 96: {short}; last label of {max(days)}: {days[max(days)][-1][0]}")
        P(f"complete-day means: " + " ".join(f"{d[8:]}:{m:.1f}" for d, m in dm.items()))
        P(f"15-min price range recorded: min {lo_p:.2f} max {hi_p:.2f}; windows of {miss} intervals step {STEP}: n {len(w)}, min {lo:.3f}, max {hi:.3f}")
        P(f"final mean if the {miss} missing average exactly the MTD: {s / n:.4f}; at the recorded 15-min min {lo_p:.2f}: {(s + miss * lo_p) / N_TOTAL:.4f}; at the recorded max {hi_p:.2f}: {(s + miss * hi_p) / N_TOTAL:.4f}")
        rows = []
        P(f"{'rung':<5}{'need(miss mean)':>16}{'minwin':>9}{'maxwin':>9}{'call':>9}{'win<=need':>10}  hard-bound(recorded min/max)  quote (ledger frame)")
        ks = sorted(set(STRIKES) | {int(k.rsplit('-T', 1)[1]) for k in inp["quotes"] if k.startswith("K:" + ser + "-")})
        for K in ks:
            need = (K * N_TOTAL - s) / miss
            call = call_for(need, lo, hi, n)
            hb = "YES-even-at-min" if (s + miss * lo_p) / N_TOTAL > K else ("NO-even-at-max" if (s + miss * hi_p) / N_TOTAL <= K else "open")
            q = inp["quotes"].get(f"K:{ser}-01DEC26-T{K}")
            share = (sum(1 for x in w if x <= need) / len(w)) if w else None   # DESCRIPTIVE only, overlapping windows, NOT used by the rule
            row = {"strike": K, "need": round(need, 4), "call": call, "hard_bound": hb, "share_windows_le_need": (None if share is None else round(share, 4)), "quote": None}
            if q:
                yb, ya, nb, na = q["yb"], q["ya"], q["nb"], q["na"]
                mid = round((yb + ya) / 2, 4) if yb is not None and ya is not None else None
                if call == "YES":
                    cost, size = ya, q["yas"]
                elif call == "NO":
                    cost, size = na, q["ybs"]
                else:
                    cost, size = None, None
                row["quote"] = {"ts": q["ts"], "yb": yb, "ya": ya, "ybs": q["ybs"], "yas": q["yas"], "nb": nb, "na": na, "mid": mid,
                                "last": q["last"], "vol": q["vol"], "vol24": q["vol24"], "oi": q["oi"], "frames": q["frames"],
                                "age_h": round((inp["last_frame_ts"] - q["ts"]) / 3600, 2),
                                "call_price": cost, "call_size": size, "call_payoff_if_right": (None if cost is None else round(1 - cost, 4))}
                qs = (f"yes {yb}/{ya} sz {q['ybs']}/{q['yas']} last {q['last']} vol {q['vol']} vol24 {q['vol24']} oi {q['oi']} mid {mid} "
                      f"call-side ask {cost} (size {size}) payoff-if-right {row['quote']['call_payoff_if_right']} seen {tstr(q['ts'])} age {row['quote']['age_h']}h frames {q['frames']}")
            else:
                qs = "NOT RECORDED in the ledger"
            P(f"T{K:<4}{need:>16.3f}{(lo if lo is not None else float('nan')):>9.2f}{(hi if hi is not None else float('nan')):>9.2f}{call:>9}{(share if share is not None else float('nan')):>10.3f}  {hb:<16}  {qs}")
            rows.append(row)
        res["hubs"][hub] = {"series": ser, "n": n, "sum": round(s, 4), "missing": miss, "share": round(n / N_TOTAL, 6), "mtd_mean": round(s / n, 6),
                            "complete_days": full, "window_len": miss, "min_window": lo, "max_window": hi, "min_15m": lo_p, "max_15m": hi_p, "rungs": rows}
    # replay of the 12-27 rule on the 12-27 slice of the Houston series (must give the 12-27 calls)
    days = inp["hubs"]["HB_HOUSTON"]
    sl = [v for d in sorted(days) if d >= "2026-12-03" for (lab, v) in days[d] if d < "2026-12-27" or (d == "2026-12-27" and lab <= "0530")]
    n27, s27 = len(sl), math.fsum(sl)
    P("")
    P(f"=== replay of the 12-27 freeze on the Houston slice Dec 3 .. Dec 27 label 0530: n {n27}, sum {s27:.2f} (frozen: n {FROZEN_1227['n']}, sum {FROZEN_1227['sum']}) -> "
      + ("IDENTICAL, no revision of those intervals" if n27 == FROZEN_1227["n"] and round(s27, 2) == FROZEN_1227["sum"] else "!!! DIFFERENT (revised or incomplete)"))
    w27 = windows(sl, 458)
    lo27, hi27 = min(w27), max(w27)
    miss27 = N_TOTAL - n27
    got = []
    for K in (20, 30, 35, 40, 50, 65, 100):
        need = (K * N_TOTAL - s27) / miss27
        got.append(f"T{K} need {need:.2f} {call_for(need, lo27, hi27, n27)}")
    P(f"windows 458 step {STEP}: min {lo27:.2f} max {hi27:.2f} (12-27 note: 14.95 / 34.95); " + "; ".join(got))
    res["replay_1227"] = {"n": n27, "sum": round(s27, 4), "calls": got}
    return res


def main():
    out = []
    if "--verify" in sys.argv:
        inp = json.load(open(INP))
    else:
        inp = build_inputs()
        with open(INP, "w") as f:
            json.dump(inp, f, sort_keys=True, separators=(",", ":"))
            f.write("\n")
    inp_sha = hashlib.sha256(open(INP, "rb").read()).hexdigest()
    res = analyse(inp, out)
    res["input_sha256"] = inp_sha
    res["freeze_clock"] = {"last_frame": tstr(inp["last_frame_ts"]), "power_file": tstr(inp["power_file_fetched_ts"])}
    blob = json.dumps(res, sort_keys=True, indent=1) + "\n"
    if "--verify" in sys.argv:
        same = blob == open(OUT).read()
        out.append("")
        out.append("VERIFY: recomputed calls " + ("IDENTICAL to the frozen JSON" if same else "!!! DIFFER from the frozen JSON"))
    else:
        with open(OUT, "w") as f:
            f.write(blob)
    out.append("")
    out.append(f"input.json sha256 {inp_sha}")
    out.append(f"frozen.json sha256 {hashlib.sha256(blob.encode()).hexdigest()}")
    print("\n".join(out))


main()
