#!/usr/bin/env python3
"""Blind re-implementation of the P8 K3 late-session width scorer (2026-12-24).
Read-only, stdlib only, writes only to stdout.

Spec: ladders of "price above T" binary rungs settle 2026-12-24 22:00Z.
  Brent  KXBRENTD-26DEC2417   grid 0.50   frozen normal fit c=87.8673 s=0.2166
                                          (cross-check c=87.9153 s=0.3131)
  Natgas KXNATGASD-26DEC2417  grid 0.005  frozen normal fit c=3.1116  s=0.0206
Settled bracket (lo, hi]: lo = highest strike settled YES, hi = lowest strike settled NO.
S* = (lo+hi)/2, z = (S*-c)/s.  |z|<=1.5 consistent; |z|>2 too narrow; else grey.
Settled rungs: data/meta/settled.json, keys 'K:<EVENT>-T<strike>' -> [result, ts], 1.0 = YES.
Optional: --bracket brent=LO,HI natgas=LO,HI
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SETTLED = os.path.join(ROOT, "data", "meta", "settled.json")

SERIES = {
    "brent": dict(event="KXBRENTD-26DEC2417", grid=0.5, c=87.8673, s=0.2166,
                  xc=87.9153, xs=0.3131, nd=4),
    "natgas": dict(event="KXNATGASD-26DEC2417", grid=0.005, c=3.1116, s=0.0206,
                   xc=None, xs=None, nd=4),
}


def verdict(z):
    a = abs(z)
    if a <= 1.5:
        return "consistent"
    if a > 2:
        return "too narrow"
    return "grey"


def bracket_from_file(event, data):
    pat = re.compile(r"^K:" + re.escape(event) + r"-T(\d+(?:\.\d+)?)$")
    yes, no, other = [], [], []
    for k, v in data.items():
        m = pat.match(k)
        if not m:
            continue
        strike = float(m.group(1))
        res = v[0] if isinstance(v, (list, tuple)) else v
        if res == 1.0:
            yes.append(strike)
        elif res == 0.0:
            no.append(strike)
        else:
            other.append((strike, res))
    return yes, no, other


def parse_override(items):
    out = {}
    for it in items or []:
        name, _, rest = it.partition("=")
        name = name.strip().lower()
        if name not in SERIES:
            sys.exit("unknown series in --bracket: %r" % name)
        parts = rest.split(",")
        if len(parts) != 2:
            sys.exit("bad bracket for %s: %r" % (name, rest))
        lo, hi = float(parts[0]), float(parts[1])
        if not lo < hi:
            sys.exit("bracket for %s needs lo < hi: %r" % (name, rest))
        out[name] = (lo, hi)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bracket", nargs="+", metavar="NAME=LO,HI",
                    help="override settled bracket, e.g. brent=87.5,88.0 natgas=3.110,3.115")
    args = ap.parse_args()
    over = parse_override(args.bracket)

    data = {}
    if os.path.exists(SETTLED):
        with open(SETTLED) as f:
            data = json.load(f)
    print("settled.json: %d keys (%s)" % (len(data), SETTLED))

    for name, p in SERIES.items():
        print()
        print("== %s  %s  grid %g" % (name, p["event"], p["grid"]))
        print("registered: c = %.4f  s = %.4f" % (p["c"], p["s"]))
        if name in over:
            lo, hi = over[name]
            src = "override"
            print("bracket source: --bracket override")
        else:
            yes, no, other = bracket_from_file(p["event"], data)
            print("settled rungs in file: %d YES, %d NO, %d other" % (len(yes), len(no), len(other)))
            if not yes or not no:
                print("bracket: UNAVAILABLE (need at least one YES and one NO rung; "
                      "lo=%s hi=%s)" % (max(yes) if yes else None, min(no) if no else None))
                print("z: n/a   verdict: not scorable yet")
                continue
            lo, hi = max(yes), min(no)
            src = "file"
            if lo >= hi:
                print("bracket: INCONSISTENT lo=%g >= hi=%g (non-monotone settlement)" % (lo, hi))
                print("z: n/a   verdict: not scorable")
                continue
        width = hi - lo
        on_grid = abs(width / p["grid"] - round(width / p["grid"])) < 1e-6
        print("bracket (lo, hi]: (%g, %g]   width %.4g   %s" % (
            lo, hi, width, "= 1 grid step" if abs(width - p["grid"]) < 1e-9
            else ("= %d grid steps" % round(width / p["grid"]) if on_grid else "NOT a grid multiple")))
        sstar = (lo + hi) / 2.0
        z = (sstar - p["c"]) / p["s"]
        print("S* = %.4f" % sstar)
        print("z = (%.4f - %.4f) / %.4f = %.4f" % (sstar, p["c"], p["s"], z))
        print("verdict: %s  (|z| = %.4f)" % (verdict(z), abs(z)))
        if p["xc"] is not None:
            zx = (sstar - p["xc"]) / p["xs"]
            print("cross-check fit (c=%.4f, s=%.4f): z = %.4f  verdict: %s" % (
                p["xc"], p["xs"], zx, verdict(zx)))


if __name__ == "__main__":
    main()
