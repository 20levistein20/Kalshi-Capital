#!/usr/bin/env python3
"""P7 scoring kit: shared READ-ONLY helpers (written 2026-12-29 by a P7 quant).  Imported by the p7_scorekit_*.py scripts.

Reads only: engine.panel (frames, outcomes, prints) over data/, data/meta/*.json, and the frozen notes (to print their sha256).
Writes nothing.  No network, no account tool, no random numbers: the same ledger prints the same text.
"The clock" of every script is the ledger's own last frame, never the wall clock, so a rerun on the same ledger is identical.
"""
import datetime
import hashlib
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import panel  # noqa: E402

DATA = ROOT / "data"
CLIP = (0.01, 0.99)          # log-loss probability clip (the same clip the copper scorer uses)


def utc(ts):
    return "n/a" if ts is None else datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%d %H:%MZ")


def ts_of(iso):
    return datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def sha256(rel):
    p = ROOT / rel
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None


def check_note(rel, expected):
    """Print path + current sha256 and whether it equals the hash recorded when the kit was built (2026-12-29)."""
    cur = sha256(rel)
    if cur is None:
        print(f"  FROZEN SOURCE {rel}\n    MISSING FILE  !!!")
        return False
    ok = cur == expected
    print(f"  FROZEN SOURCE {rel}\n    sha256 {cur}\n    {'unchanged since the kit was built (hash recorded 2026-12-29)' if ok else '!!! CHANGED since the kit was built: kit recorded ' + expected + ' -> READ THE DIFF BEFORE TRUSTING THE FROZEN NUMBERS BELOW'}")
    return ok


def ncdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def p_above(k, mu, sd):
    """P(L > k) for L ~ Normal(mu, sd)."""
    return 1.0 - ncdf((k - mu) / sd)


def brier(p, y):
    return (p - y) ** 2


def logloss(p, y):
    p = min(CLIP[1], max(CLIP[0], p))
    return -math.log(p if y else 1.0 - p)


def strike_of(mid):
    """'K:KXEIACRUDEW-26DEC30-T420' -> 420.0 ; 'K:KXOILRIGS-26-480' -> 480.0"""
    tail = mid.rsplit("-", 1)[1]
    return float(tail[1:] if tail.startswith("T") else tail)


class Ledger:
    """One pass over every recorded frame (30-minute frames plus the near-close frames), keeping only the wanted events."""

    def __init__(self, event_ids, start=None):
        self.events = list(event_ids)
        self.rows = defaultdict(list)      # market id -> [(ts, yb, ya, ybs, yas, last, src)]
        self.close = {}                    # market id -> close ts
        self.frame_ts = []                 # every frame ts seen
        self.last_ts = None
        self.series_frames = defaultdict(set)
        pre = tuple("K:" + e + "-" for e in self.events)
        for fr, src in panel.frames(DATA, start=start, fine=True, with_source=True):
            ts = fr.get("ts")
            if ts is None:
                continue
            self.frame_ts.append(ts)
            self.last_ts = ts
            for m in fr["markets"]:
                i = m["id"]
                if i.startswith(pre):
                    self.rows[i].append((ts, m.get("yb"), m.get("ya"), m.get("ybs"), m.get("yas"), m.get("last"), src))
                    self.series_frames[m["event"]].add(ts)
                    if m.get("close"):
                        self.close[i] = m["close"]
        self.outcomes = panel.outcomes(DATA)
        self.prints = panel.prints(DATA)

    def rungs(self, event):
        return sorted((i for i in set(self.rows) | {k for k in self.outcomes if k.startswith("K:" + event + "-")}
                       if i.startswith("K:" + event + "-")), key=strike_of)

    def close_ts(self, event):
        cs = [self.close[i] for i in self.rows if i.startswith("K:" + event + "-") and i in self.close]
        return max(set(cs), key=cs.count) if cs else None

    def result(self, mid):
        r = self.outcomes.get(mid)
        return None if r is None else int(round(r[0]))

    def settle_ts(self, event):
        ts = [self.outcomes[i][1] for i in self.rungs(event) if i in self.outcomes]
        return max(ts) if ts else None

    def two_sided(self, mid, upto=None):
        return [r for r in self.rows.get(mid, []) if r[1] is not None and r[2] is not None and (upto is None or r[0] <= upto)]

    def last_mid(self, mid, close):
        """The market's last two-sided mid at or before the close: (mid, spread, ts, age_minutes) or None."""
        rs = self.two_sided(mid, close)
        if not rs:
            return None
        r = rs[-1]
        return ((r[1] + r[2]) / 2.0, r[2] - r[1], r[0], (close - r[0]) / 60.0)

    def last_trade(self, mid, close):
        """`last` field of the last frame carrying the rung at or before the close: (price, ts) or None."""
        rs = [r for r in self.rows.get(mid, []) if r[0] <= close and r[5] is not None]
        return None if not rs else (rs[-1][5], rs[-1][0])

    def settle_value(self, event):
        v = self.prints.get("K:" + event)
        return None if not v else v.get("v")

    def bracket(self, event, ge=False):
        """(highest strike that settled YES, lowest strike that settled NO) from the rung results: the print lies in
        (hi_yes, lo_no] for 'above K' rungs ([hi_yes, lo_no) for 'at least K' rungs when ge=True)."""
        ys, ns = [], []
        for i in self.rungs(event):
            r = self.result(i)
            if r is None:
                continue
            (ys if r == 1 else ns).append(strike_of(i))
        return (max(ys) if ys else None, min(ns) if ns else None)


def readiness(L, event, close, label=None):
    """Data-readiness block: two-sided frames per rung, last two-sided frame, and the ladder-level count."""
    rungs = [i for i in L.rungs(event) if i in L.rows]
    try:
        rules = json.load(open(DATA / "meta" / "rules.json"))
        listed = sorted(k for k in rules if k.startswith("K:" + event + "-"))
        print(f"  RUNGS LISTED at the venue (data/meta/rules.json): {len(listed)} ({', '.join(k.rsplit('-', 1)[1] for k in listed)}); RECORDED in frames: {len(rungs)}; unrecorded rungs get no result in the ledger and cannot be scored")
    except (OSError, ValueError):
        pass
    print(f"  DATA READINESS {label or event}  (ledger last frame {utc(L.last_ts)}; close {utc(close) if close else 'n/a'})")
    if not rungs:
        print("    no recorded rung at all")
        return {}
    info = {}
    for i in rungs:
        rs = L.rows[i]
        ts2 = L.two_sided(i)
        n_pre = sum(1 for r in ts2 if close is None or r[0] <= close)
        info[i] = (len(rs), len(ts2), ts2[-1][0] if ts2 else None)
        fine2 = sum(1 for r in ts2 if r[6] == "fine")
        print(f"    {i.split('-',1)[1]:<22} frames {len(rs):>4}  two-sided {len(ts2):>4} (fine {fine2:>3})  last two-sided {utc(ts2[-1][0] if ts2 else None)}")
    by_ts = defaultdict(int)
    for i in rungs:
        for r in L.two_sided(i):
            by_ts[r[0]] += 1
    n3 = sum(1 for v in by_ts.values() if v >= 3)
    n5 = sum(1 for v in by_ts.values() if v >= 5)
    lastf = max((t for t, v in by_ts.items() if v >= 3), default=None)
    print(f"    frames with >=3 two-sided rungs: {n3}; with >=5: {n5}; last frame with >=3: {utc(lastf)}")
    if n3 == 0:
        print("    >>> SPARSE: no frame has 3 two-sided rungs; a ladder fit is impossible and any market comparison rests on single stale rungs")
    return info


def typed(argv, flag, label, lo, hi, kind="float", thousand_above=None):
    """Parse ONE human-typed input (--api, --level, --print, --eia-change) so that a bad or missing value can never stop a scorer.
    Returns the value, or None meaning NOT SUPPLIED (and prints the reason).  Accepts '+2.484', '-3.1', a unicode minus, '1,234',
    '--flag=value', a trailing 'M' / 'mb' / 'rigs', and an int-valued float for kind='int'.  Never reads a default.
    thousand_above: a magnitude at or above which the value is read as THOUSAND bbl (the WPSR table prints thousand bbl) and divided
    by 1000 with a printed note; the converted value must still lie in [lo, hi] or it is refused.
    Out of [lo, hi] -> refused (None) with the plausible range printed: a wrong unit must not become a score."""
    tok = None
    for n, a in enumerate(argv):
        if a == flag:
            tok = argv[n + 1] if n + 1 < len(argv) and not argv[n + 1].startswith("--") else ""
            break
        if a.startswith(flag + "="):
            tok = a.split("=", 1)[1]
            break
    if tok is None:
        return None
    raw = tok
    t = tok.strip().replace("\u2212", "-").replace("\u2013", "-").replace(",", "").replace(" ", "")
    for suf in ("mbbl", "mb", "rigs", "m"):
        if t.lower().endswith(suf):
            t = t[: -len(suf)]
            break
    try:
        v = float(t)
    except ValueError:
        print(f"  !!! {flag} '{raw}' is not a number: treated as NOT SUPPLIED ({label}); the scorer continues without it")
        return None
    if v != v or v in (float("inf"), float("-inf")):
        print(f"  !!! {flag} '{raw}' is not finite: treated as NOT SUPPLIED ({label})")
        return None
    if thousand_above is not None and abs(v) >= thousand_above:
        print(f"  UNIT NOTE: {flag} {raw} read as THOUSAND bbl (WPSR table units) -> {v / 1000.0:g} M bbl")
        v = v / 1000.0
    if not (lo <= v <= hi):
        print(f"  !!! {flag} {raw} is outside the plausible range [{lo:g}, {hi:g}] for {label}: treated as NOT SUPPLIED (wrong unit or typo?); nothing is scored from it")
        return None
    if kind == "int":
        if abs(v - round(v)) > 1e-9:
            print(f"  !!! {flag} {raw} is not a whole number ({label}): treated as NOT SUPPLIED")
            return None
        return int(round(v))
    return v


def banner(t):
    print("\n" + "=" * 100 + f"\n{t}\n" + "=" * 100)


def settled_status(L, event, expected_text):
    """Return 'NONE' | 'PARTIAL' | 'ALL' and print the NOT YET SETTLED line when nothing has settled."""
    rungs = L.rungs(event)
    res = [L.result(i) for i in rungs]
    n = sum(1 for r in res if r is not None)
    if n == 0:
        print(f"  NOT YET SETTLED  (no rung of {event} has a result in the ledger; expected: {expected_text}; ledger last frame {utc(L.last_ts)})")
        return "NONE"
    st = "ALL" if n == len(rungs) else "PARTIAL"
    print(f"  SETTLED {st}: {n} of {len(rungs)} known rungs have results (settle ts {utc(L.settle_ts(event))}); settlement print in settle_values/panel.prints: {L.settle_value(event)}")
    return st


def fmt(x, nd=3):
    return "  n/a " if x is None else f"{x:.{nd}f}"


def bracketing(ks, y, n_each=2):
    """The rungs next to the print: the n_each highest YES strikes and the n_each lowest NO strikes (the '4 rung' set of the 12-23 note)."""
    ys = sorted(k for k in ks if y[k] == 1)[-n_each:]
    ns = sorted(k for k in ks if y[k] == 0)[:n_each]
    return sorted(ys + ns)


def score_block(title, ks, y, forecasts, sets=None, bench=()):
    """Per-rung table and event means (Brier, log loss; the rungs of one event are ONE independent event, n_eff = 1).
    ks: strikes; y: {k: 0/1}; forecasts: {name: {k: P(YES)}} (a missing k means that forecaster has no value there);
    sets: {label: [k..]} (default: all scored rungs, and the bracketing four).
    bench: names of market benchmarks inside `forecasts`.  Each benchmark is compared separately, on the rungs where it AND every
    non-benchmark forecaster have a value (so a benchmark that is missing on a rung does not shrink the other comparisons)."""
    names = list(forecasts)
    models = [n for n in names if n not in bench]
    print(f"\n  {title}")
    w = max(len(n) for n in names) if names else 8
    print("    K       y  " + "  ".join(f"{n[:15]:>15}" for n in names))
    for k in ks:
        print(f"    {k:<7g} {y[k]:>1}  " + "  ".join(f"{forecasts[n][k]:>15.3f}" if k in forecasts[n] else f"{'-':>15}" for n in names))
    sets = sets or {"all scored rungs": list(ks), "bracketing four": bracketing(ks, y)}
    out = {}
    for lab, kk in sets.items():
        groups = [(None, models)] if not bench else [(b, models + [b]) for b in bench]
        if bench and not models:
            groups = [(b, [b]) for b in bench]
        for b, grp in groups:
            common = [k for k in kk if all(k in forecasts[n] for n in grp)]
            tag = f" vs benchmark '{b}'" if b else ""
            print(f"    -- set '{lab}'{tag}: {len(common)} of {len(kk)} rungs scored (a value from every forecaster in the comparison; n_eff of the event = 1)")
            if not common:
                continue
            res = {}
            for n in grp:
                res[n] = (sum(brier(forecasts[n][k], y[k]) for k in common) / len(common),
                          sum(logloss(forecasts[n][k], y[k]) for k in common) / len(common))
            for n in sorted(grp, key=lambda n: res[n][0]):
                print(f"       {n:<{w}}  Brier {res[n][0]:.4f}   log loss {res[n][1]:.4f}")
            out[(lab, b)] = res
    return out


def market_benchmarks(L, event, ks, close, max_spread=0.10):
    """The market columns for the rungs ks: {'MARKET mid': last two-sided mid at or before the close (any spread),
    'MARKET mid<=10c': the same only where its spread was <= max_spread, 'MARKET last': last-trade field of the last frame}, plus
    the per-rung detail lines (mid, spread, age, frame time)."""
    mid, mid10, trade, lines = {}, {}, {}, []
    for k in ks:
        i = next((j for j in L.rungs(event) if strike_of(j) == k), None)
        lm, lt = (L.last_mid(i, close), L.last_trade(i, close)) if i else (None, None)
        if lm:
            mid[k] = lm[0]
            if lm[1] <= max_spread + 1e-9:
                mid10[k] = lm[0]
        if lt:
            trade[k] = lt[0]
        lines.append(f"    K {k:g}: last two-sided mid {fmt(lm[0]) if lm else '  n/a '}"
                     + (f" spread {lm[1]:.2f} age {lm[3]:.0f} min (frame {utc(lm[2])})" if lm else " (NO two-sided frame before the close)")
                     + f" | last-trade field {fmt(lt[0], 2) if lt else 'n/a'}"
                     + (" | WIDE SPREAD: mid is not a price" if lm and lm[1] > max_spread + 1e-9 else ""))
    return {"MARKET mid": mid, "MARKET mid<=10c": mid10, "MARKET last": trade}, lines
