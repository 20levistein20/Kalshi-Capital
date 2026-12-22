#!/usr/bin/env python3
"""Score the pre-registered P7-01 forecast (research/notes/p7-p701-preregistered-2026-12-22.md) once the D22 and weekly copper
ladders have settled.  READ-ONLY, NO NETWORK, nothing is fetched or written: it reads the frozen forecast JSON and the already-synced
ledger (data/meta/settled.json, data/fills/*.jsonl).  Run `bash scripts/sync_data.sh` first (separately) to pull the results.

    python3 research/notes/code/p7_p701_score_after_settle.py [--data DIR] [--frozen PATH] [--extra FILE.json]

--extra: optional JSON {"KXCOPPERD-26DEC2217-T5.48": 0.0, ...} of neighbouring-rung results the PM read by hand from the public connector
(get_market `result`) because the ledger only holds rungs the fund traded; they are labelled EXTERNAL in the printout.

Missing results are not an error: an event whose held rungs are not all settled in data/ prints PENDING and is left out of the totals.

Scoring rule (declared before the event, see the note):
  * one close per event, so the rungs of an event are perfectly nested and perfectly correlated: the realised outcome of an event is
    the class k = number of the held rungs that settled YES (the k lowest strikes).  Score per event and cell = ln P_cell(k).
  * F1, the falsification rule: a cell is FALSIFIED on an event if it gave under 5% to what happened, taken on the finest outcome the
    data show: the bracket of the whole settled ladder when it is in data/ (or in --extra), else the held-rung class.  On the held-rung
    classes alone no cell can fall under 5% (the smallest class probability is 7.6%), so F1 can only fire with ladder neighbours.
  * F2, the calibrated companion (prints beside F1): the realised bracket lies wholly beyond a cell's 2.5% / 97.5% quantile.
  * L(cell) = sum over settled events of the per-event score.  Two events = n_eff 2: descriptive only, proves nothing.
  * cells within TIE_NATS = ln 2 of the best non-falsified L are called indistinguishable.
  * finer outcome (used for F1/F2, not for L): full-ladder bracket ln P(round(S,2) in the interval fixed by the highest YES and
    lowest NO strike of the whole settled ladder), when the settled ladder is in data/.
"""
import argparse, glob, json, math, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[3]
FROZEN = ROOT / "research/notes/p7-p701-preregistered-2026-12-22.frozen.json"
BOT = "P7-01"
FALSIFY_P = 0.05
TIE_NATS = math.log(2.0)
EVENT_PREFIX = {"D22": "KXCOPPERD-26DEC2217-T", "W": "KXCOPPERW-26DEC2413-T"}
HALF_TICK = 0.005


def ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def p_above(s, k, t, vol):                              # same formula as engine.sdk.prob_above (driftless lognormal, N(d2))
    sd = vol * math.sqrt(t)
    return ncdf((math.log(s / k) - 0.5 * sd * sd) / sd)


def load_results(data):
    res = {}
    try:
        for tk, v in json.load(open(data / "meta/settled.json")).items():
            res[tk] = float(v[0])
    except (OSError, ValueError):
        pass
    return res


def load_fills(data):
    rows = []
    for f in sorted(glob.glob(str(data / "fills/*.jsonl"))):
        try:
            for line in open(f):
                d = json.loads(line)
                if d.get("bot") == BOT:
                    rows.append(d)
        except (OSError, ValueError):
            pass
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--frozen", default=str(FROZEN))
    ap.add_argument("--extra", default=None)
    a = ap.parse_args()
    data = pathlib.Path(a.data)
    try:
        fz = json.load(open(a.frozen))
    except OSError:
        print("frozen forecast not found:", a.frozen)
        return
    res = load_results(data)
    extra = {}
    if a.extra:
        try:
            extra = {("K:" + k if not k.startswith("K:") else k): float(v) for k, v in json.load(open(a.extra)).items()}
        except (OSError, ValueError) as e:
            print("could not read --extra:", e)
        res.update({k: v for k, v in extra.items() if k not in res})
        print(f"EXTERNAL results merged from {a.extra}: {len(extra)} markets (hand-read from the connector, not the ledger)")
    fills = load_fills(data)
    snap = fz["snapshot"]
    print(f"Scoring the forecast frozen on snapshot tick {snap['tick_utc']} (perp ref {snap['perp_ref']}); results from {data}/meta/settled.json")
    print(f"settled.json holds {len(res)} markets; P7-01 fill rows read: {len(fills)}")

    # ---- per event: realised class, P&L ------------------------------------------------------------------------------------
    ev_state = {}
    tot_pnl, tot_known = 0.0, True
    print("\n== REALISED OUTCOMES AND P&L OF P7-01's FROZEN LOTS (net of buy fees; hold-to-settle)")
    for ev, e in fz["events"].items():
        rungs = sorted(e["rungs"], key=lambda r: r["K"])
        out = {}
        for r in rungs:
            v = res.get("K:" + r["ticker"])
            if v is None:                               # fallback: the ledger's own settlement fill row
                for d in fills:
                    if d["inst"] == "K:" + r["ticker"] + ":Y" and d["side"] == "settle":
                        v = float(d["px"])
            out[r["ticker"]] = v
        done = all(v is not None for v in out.values())
        state = {"done": done, "rungs": rungs, "out": out}
        print(f"\n{ev} (close {e['close_utc']}): " + ("SETTLED" if done else "PENDING (" + ", ".join(t.split('-T')[1] for t, v in out.items() if v is None) + " not in data/)"))
        if done:
            yes = [out[r["ticker"]] > 0.5 for r in rungs]
            k = sum(yes)
            state["k"] = k
            state["nested"] = yes == [i < k for i in range(len(rungs))]
            if not state["nested"]:
                print("  WARNING: rung results are not nested (a lower strike NO above a higher strike YES): check data/, class score invalid")
            pnl = 0.0
            for r in rungs:
                p = r["qty"] * ((1.0 if out[r["ticker"]] > 0.5 else 0.0) - r["avg"]) - r["fee"]
                pnl += p
                print(f"  {r['ticker']:<28} {'YES' if out[r['ticker']] > 0.5 else 'NO ':<4} lots {r['qty']:>4.0f} avg {r['avg']:.2f} fee {r['fee']:.2f} -> {p:>9.2f}")
                for d in fills:                          # cross-check against the ledger's settle row, when it exists
                    if d["inst"] == "K:" + r["ticker"] + ":Y" and d["side"] == "settle" and abs(d.get("pnl", p) - p) > 0.015:
                        print(f"    WARNING ledger settle pnl {d['pnl']} differs from {p:.2f}")
            state["pnl"] = pnl
            tot_pnl += pnl
            lo = f"S < {e['thresholds_asc'][0]:.3f}" if k == 0 else f"S >= {e['thresholds_asc'][k - 1]:.3f}" + (f" and < {e['thresholds_asc'][k]:.3f}" if k < len(rungs) else "")
            print(f"  class k = {k} of {len(rungs)} YES  =>  settlement ({lo})  |  event P&L ${pnl:.2f}")
            # finer interval from the whole settled ladder
            lad = {}
            for tk, v in res.items():
                if tk.startswith("K:" + EVENT_PREFIX[ev]):
                    try:
                        lad[float(tk.split("-T")[1])] = v > 0.5
                    except ValueError:
                        pass
            yes_k = [K for K, y in lad.items() if y]
            no_k = [K for K, y in lad.items() if not y]
            ka, kb = (max(yes_k) if yes_k else None), (min(no_k) if no_k else None)
            if lad and (ka is None or kb is None or ka < kb):
                state["bracket"] = (None if ka is None else ka + HALF_TICK, None if kb is None else kb + HALF_TICK)
                print(f"  full ladder in data/: {len(lad)} rungs; round(S,2) in ({ka}, {kb}] i.e. S in [{state['bracket'][0]}, {state['bracket'][1]})")
            elif lad:
                print(f"  full ladder in data/ is not nested ({len(lad)} rungs): secondary score skipped")
        else:
            tot_known = False
        ev_state[ev] = state
    n_done = sum(1 for s in ev_state.values() if s["done"])
    print(f"\nREALISED P&L of the frozen 7 lots, settled events only: ${tot_pnl:.2f}" + ("" if tot_known else "  (PARTIAL: the pending event is excluded)"))
    moved = [d for d in fills if d["side"] == "sell" and any(d["inst"] == "K:" + r["ticker"] + ":Y" for e in fz["events"].values() for r in e["rungs"])]
    if moved:
        print(f"WARNING: {len(moved)} sell fill(s) on the frozen rungs exist in the ledger; hold-to-settle P&L above is NOT what the account booked.")

    if n_done == 0:
        print("\nNothing settled yet: run `bash scripts/sync_data.sh` after D22 (22:00Z 12-22) and again after the weekly (12-24 18:45Z), then rerun this script.")
        return

    # ---- per-cell log scores ---------------------------------------------------------------------------------------------------
    cells = fz["cells"]
    grid = [cid for cid, c in cells.items() if c["kind"] == "G"]
    ref = [cid for cid, c in cells.items() if c["kind"] == "R"]
    thr = math.log(FALSIFY_P)
    scores = {}
    for cid, c in cells.items():
        row = {}
        for ev, s in ev_state.items():
            if s["done"] and s["nested"]:
                p = c["class_prob"][ev][s["k"]]
                row[ev] = (p, math.log(p) if p > 0 else float("-inf"))
                if "bracket" in s:                       # secondary: full-ladder bracket probability
                    t = fz["events"][ev]["t_eff_years"]
                    lo_t, hi_t = s["bracket"]
                    p_lo = 1.0 if lo_t is None else p_above(c["s0"], lo_t, t, c["vol"])
                    p_hi = 0.0 if hi_t is None else p_above(c["s0"], hi_t, t, c["vol"])
                    pb = max(p_lo - p_hi, 1e-300)
                    row[ev + "_fine"] = (pb, math.log(pb))
                    row[ev + "_f2"] = (1.0 - p_hi) < 0.025 or (1.0 - p_lo) > 0.975      # P(S < upper bound) / P(S < lower bound)
        scores[cid] = row
    evs = [ev for ev, s in ev_state.items() if s["done"] and s["nested"]]
    both = len(evs) == len(ev_state)
    print(f"\n== PER-CELL LOG SCORE  (ln P of the realised class; F1 = under {FALSIFY_P:.0%} on the finest outcome, F2 = tail); events scored: {', '.join(evs)} (n_eff = {len(evs)})")
    hdr = f"{'cell':<26}" + "".join(f"{'P(' + ev + ')':>10}{'ln':>8}" for ev in evs) + f"{'L':>9}{'flag':>6}{'EV net $':>10}"
    print(hdr)
    ev_L = {}
    for cid in grid + ref:
        row = scores[cid]
        L = sum(row[ev][1] for ev in evs)
        f1 = any((row[ev + "_fine"][0] if ev + "_fine" in row else row[ev][0]) < FALSIFY_P for ev in evs)
        f2 = any(row.get(ev + "_f2", False) for ev in evs)
        flag = ("F1" if f1 else "") + ("F2" if f2 else "")
        ev_L[cid] = (L, flag)
        tag = "  (reference, unranked)" if cid in ref else ""
        print(f"{cid:<26}" + "".join(f"{row[ev][0]:>10.4f}{row[ev][1]:>8.3f}" for ev in evs) + f"{L:>9.3f}{flag:>6}{cells[cid]['ev_net']:>10.2f}{tag}")
    print(f"(realised P&L of the settled events ${tot_pnl:.2f}; the EV net column is the frozen full-position EV over both events)" if not both else
          f"(realised full-position P&L ${tot_pnl:.2f} vs frozen EV net per cell in the last column)")

    sec = [ev + "_fine" for ev in evs if ev + "_fine" in scores[grid[0]]]
    if sec:
        print("\n== FINER OUTCOME (full settled ladder bracket): used for F1/F2 only, not for L")
        for cid in grid:
            print(f"{cid:<26}" + "".join(f"  {k}: p {scores[cid][k][0]:.4f} ln {scores[cid][k][1]:.3f}" for k in sec))

    # ---- verdict, exactly as pre-declared -------------------------------------------------------------------------------------
    print("\n== VERDICT (pre-declared rule; n_eff = %d)" % len(evs))
    fals = [cid for cid in grid if "F1" in ev_L[cid][1]]
    fals2 = [cid for cid in grid if "F2" in ev_L[cid][1]]
    alive = [cid for cid in grid if cid not in fals]
    print("falsified by F1 (< 5% on the finest realised outcome):", ", ".join(fals) if fals else "none")
    print("tail-flagged by F2 (realised bracket beyond the 2.5/97.5% quantile):", ", ".join(fals2) if fals2 else "none")
    if not any(ev + "_fine" in scores[grid[0]] for ev in evs):
        print("NOTE: no settled ladder neighbours were in data/ or --extra, so F1 ran on the held-rung classes where it cannot fire.")
    if alive:
        best = max(ev_L[c][0] for c in alive)
        tie = [c for c in alive if best - ev_L[c][0] < TIE_NATS]
        print(f"best surviving L = {best:.3f}; within ln2 = {TIE_NATS:.3f} nats of it (indistinguishable): " + ", ".join(tie))
        print("worst surviving L = %.3f" % min(ev_L[c][0] for c in alive))
    else:
        print("every grid cell is falsified: the lognormal-at-ref family itself did not describe what happened.")
    print("axis means of L (grid cells only; vol averaged over both offsets, offset averaged over all vols):")
    for v in sorted({cells[c]["vol"] for c in grid}):
        ls = [ev_L[c][0] for c in grid if cells[c]["vol"] == v]
        print(f"  vol {v:g}: {sum(ls) / len(ls):.3f}")
    for o in sorted({cells[c]["offset"] for c in grid}):
        ls = [ev_L[c][0] for c in grid if cells[c]["offset"] == o]
        print(f"  offset {o * 100:+.1f}c: {sum(ls) / len(ls):.3f}")
    if not both:
        print("ONE EVENT ONLY: wait for the other before reading the totals; a single close is n_eff 1.")
    print("READING RULE: two closes are n_eff 2.  A higher L is descriptive.  It is NOT evidence that a vol input or a centre offset is right,\n"
          "and by itself justifies no change to any bot parameter.  Only a falsification (a cell under 5% on what happened) is a statement.")


if __name__ == "__main__":
    main()
