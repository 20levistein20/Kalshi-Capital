#!/usr/bin/env python3
"""P8 quant 2026-12-25 (bell D): FROZEN forward scorer for the settlement-print basis rule.

Rule (registered 2026-12-25 12:2xZ, before any 12-25 close printed; nothing here is fitted):
    pred_k  = ref(c_k) + b_{k-1}          b_{k-1} = print_{k-1} - ref(c_{k-1})   (previous close of the SAME underlying)
    base_k  = ref(c_k)                    (the null: the perp's ref is the print)
    err_rule = print_k - pred_k ,  err_base = print_k - base_k    (own units, also in bp of the print)
ref(c) = `ref` of the last perp tape row at or before the close, accepted only if its age <= 150 s (same as
p8-print-vs-ref-2026-12-25-A.py, whose reader and observation builder this file imports unchanged).
Underlyings: gold, silver, copper, Brent, WTI, natgas (one observation per distinct close; weekly only if its
close has no daily).
FORWARD = closes at or after 2026-12-25 00:00Z. Everything before is a REHEARSAL (walk-forward over the 4-5 closes
Exclusions (registered 12-25 12:3xZ, after a blind re-implementation showed the 12-24 Brent, natgas and WTI tape frozen from ~18:46Z): a close whose perp quote (bid,ask,last,ref) was unchanged for >= 1800 s is excluded and its basis is not carried; a verdict needs 4 non-frozen forward closes.
the rule was motivated by: not evidence, only a plumbing and sign check).

Pre-registered reading (fixed now):
  * Brent and natgas (the two with a same-sign basis in the rehearsal): the rule is worth a bot's attention only if,
    over at least 4 FORWARD closes, |err_rule| < |err_base| on every one and rms(err_rule) <= 0.5 * rms(err_base).
    With fewer than 4 forward closes the verdict is "undecided", whatever the numbers.
  * Gold, silver, copper: the null (ref is the print) stands unless rms(err_rule) < rms(err_base) over at least 4
    forward closes; the rehearsal says the rule should NOT win there (basis sd 0.35 $ gold, no stable sign).
  * WTI: reported, no verdict (frozen quotes on half-days).
  * No bot is built from this. A tradeable edge would still need the ladder not to have priced the basis already
    (LESSONS: price against the ladder's own leave-one-out fit).
Run from the repo root:  python3 -I research/notes/p8-basis-forward-2026-12-25.py
Read-only. Reads data/ and research/perp_tape/ only. Deterministic. stdlib only.
"""
import bisect, importlib.util, json, math, os, sys, calendar

ROOT = os.getcwd()
sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("pvr", os.path.join(ROOT, "research/notes/p8-print-vs-ref-2026-12-25-A.py"))
pvr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pvr)

FORWARD_FROM = calendar.timegm((2026, 12, 25, 0, 0, 0))
MAX_AGE = 150.0


FROZEN_S = 1800.0   # registered 12-25 12:3xZ after the blind check: a quote unchanged this long is "frozen", not a ref


def ref_at(tape, tsl, tk, close):
    """-> (ref, frozen). frozen = the whole (bid,ask,last,ref) row unchanged for >= FROZEN_S before the close."""
    i = bisect.bisect_right(tsl[tk], close) - 1
    if i < 0:
        return None, False
    row = tape[tk][i]
    if close - row[0] > MAX_AGE or not row[4]:
        return None, False
    j = i
    while j > 0 and tape[tk][j - 1][1:5] == row[1:5]:
        j -= 1
    return row[4], (row[0] - tape[tk][j][0]) >= FROZEN_S


def rms(x):
    return math.sqrt(sum(a * a for a in x) / len(x)) if x else None


def main():
    sv = pvr.jload(os.path.join(ROOT, "data/meta/settle_values.json"))
    obs, notes = pvr.build_obs(sv)
    tickers = {pvr.UND[u][2] for u in pvr.UND}
    tape, _, _ = pvr.read_tape(tickers)
    tsl = {t: [r[0] for r in rows] for t, rows in tape.items()}
    print("P8 settlement-print basis rule: walk-forward rehearsal + frozen forward scorer")
    print(f"settle_values events {len(sv)}; observations {len(obs)}; forward from {pvr.iso(FORWARD_FROM)}")
    print(f"{'und':7} {'close':20} {'phase':9} {'print':>10} {'ref*sc':>10} {'basis_prev':>11} {'err_base':>9} {'err_rule':>9} {'bp_base':>8} {'bp_rule':>8}")
    results = {}
    for u in pvr.ORDER:
        tk, sc = pvr.UND[u][2], pvr.UND[u][3]
        prev_b = None
        for o in sorted((x for x in obs if x["u"] == u), key=lambda x: x["close"]):
            r, frozen = ref_at(tape, tsl, tk, o["close"])
            if r is None:
                print(f"{u:7} {pvr.iso(o['close']):20} skipped (no fresh perp row)")
                continue
            ref = r * sc
            b = o["v"] - ref
            tag = " FROZEN-REF" if frozen else ""
            phase = "FORWARD" if o["close"] >= FORWARD_FROM else "rehearsal"
            if frozen:
                print(f"{u:7} {pvr.iso(o['close']):20} {phase:9} {o['v']:10.4f} {ref:10.4f}  excluded: perp quote frozen >= {FROZEN_S:.0f}s (not a ref); basis not carried")
                continue
            if prev_b is not None:
                eb, er = o["v"] - ref, o["v"] - (ref + prev_b)
                print(f"{u:7} {pvr.iso(o['close']):20} {phase:9} {o['v']:10.4f} {ref:10.4f} {prev_b:11.4f} {eb:9.4f} {er:9.4f} {eb / o['v'] * 1e4:8.1f} {er / o['v'] * 1e4:8.1f}")
                results.setdefault(u, []).append((phase, eb, er, o["v"]))
            else:
                print(f"{u:7} {pvr.iso(o['close']):20} {phase:9} {o['v']:10.4f} {ref:10.4f} {'(first)':>11}")
            prev_b = b
    print()
    print("Summary (n = predictions with a previous close; verdicts only on FORWARD n >= 4):")
    for u in pvr.ORDER:
        rs = results.get(u, [])
        for phase in ("rehearsal", "FORWARD"):
            xs = [x for x in rs if x[0] == phase]
            if not xs:
                continue
            eb, er = [x[1] for x in xs], [x[2] for x in xs]
            wins = sum(1 for a, b in zip(eb, er) if abs(b) < abs(a))
            ok = phase == "FORWARD" and len(xs) >= 4
            verdict = "undecided (n < 4 forward)" if phase == "FORWARD" and not ok else ("rehearsal only" if phase == "rehearsal" else "SEE RULE")
            print(f"{u:7} {phase:9} n={len(xs)} rms_base={rms(eb):.4f} rms_rule={rms(er):.4f} rule_closer={wins}/{len(xs)}  {verdict}")


if __name__ == "__main__":
    main()
