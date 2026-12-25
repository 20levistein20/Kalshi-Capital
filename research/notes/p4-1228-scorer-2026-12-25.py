#!/usr/bin/env python3
"""p4-1228-scorer-2026-12-25.py - the 12-24 scorer (score_1228.py), corrected and extended by a read-only quant dry run.  Writes nothing; stdlib only; no network.

ONE COMMAND after the AAA 12-28 prints post (~15:00Z) and `bash scripts/sync_data.sh`, from the repo root:
  python3 -I research/notes/p4-1228-scorer-2026-12-25.py > research/notes/<your-note>.out.txt
Prints come, in this order, from: --gas/--diesel/--gas-bin/--diesel-bin/--results-json, then the 12-24 prints_1228.csv, then (automatically) the engine's own
rung results for the 12-28 events in data/meta/settled.json.  A print that did not come from one of those (or --final) is labelled SYNTHETIC.

  python3 -I research/notes/p4-1228-scorer-2026-12-25.py --dry-run   # three SYNTHETIC print pairs + hand recomputation of every P&L figure (PASS/MISMATCH)
  python3 -I research/notes/p4-1228-scorer-2026-12-25.py --verify    # constants vs notes, ladder crossings vs notes, audit P&L scenarios (must say ALL OK)
  python3 -I research/notes/p4-1228-scorer-2026-12-25.py --gas 3.363 --diesel 4.93     # SYNTHETIC what-if; add --final only for the real, sourced print
  python3 -I research/notes/p4-1228-scorer-2026-12-25.py --gas-bin 3.360 3.365 --diesel-bin 4.925 4.930 --final   # 0.5c bracket (lo, hi] from finalized D-28 rungs
  python3 -I research/notes/p4-1228-scorer-2026-12-25.py --results-json rungs.json   # {ticker: "yes"/"no"} or the settled.json shape {ticker: [1.0, ts]}

Changes against the 12-24 original (everything else is byte-for-byte its logic; --verify output is identical):
  1. ROOT/paths fixed for its new location (research/notes/); default prints CSV = the 12-24 directory's prints_1228.csv.
  2. P4-05 (13 YES KXDIESELW-26DEC28-T4.92 @0.44) is now scored: the fill regex only knew gas tickers (no T prefix) and the text said "P4-05 made 0 fills".
  3. P&L is reported as OPEN LEGS (what 12-28 settles: -70.94 / +47.06 / +61.06 and +7.05 / -5.95) AND TOTAL (open + 116.26 banked closed round trips: +45.32 / +163.32 / +177.32);
     the original printed only the total, so it never matched the desk's quoted figures.
  4. After settlement data/fills holds side=settle rows; the original replayed them as sells.  Now they are kept apart, cross-checked against the open-legs P&L, and the what-if keeps working.
  5. data/meta/settled.json ({ticker: [result, ts]}) is a read source (the original silently skipped the list values); a 2c W-only bracket is flagged WIDE and no verdict is invented from it.
  6. "HYPOTHETICAL" -> "SYNTHETIC"; --dry-run added.

Conventions (taken from the notes, none invented):
  * x = the BRACKET MIDPOINT of the settled 0.5c bracket (PASSTHROUGH-405 kill condition).  YES iff print > strike (strictly), so a print exactly on a strike lies in the bracket BELOW it.
  * Ladder crossing = probit-linear 0.5 crossing of two-sided rung mids (the repo convention, p4-prints-1222-1223-scoring-2026-12-23/score_prints.py).
  * P&L = cash flows of the fills in data/fills (P4-06 gas W-28, P4-05 diesel W-28) + settlement value of the open legs; no settlement fee (engine/broker.py settle()).  Errors are forecast minus x, cents.
  * Tickers: gas  K:KXAAAGASW-26DEC28-3.3400 (no T, 4 decimals);  diesel W K:KXDIESELW-26DEC28-T4.92, diesel D K:KXDIESELD-26DEC28-T4.985;  fills append :Y or :N.
"""
import argparse
import csv
import glob
import gzip
import json
import math
import os
import re
import sys
import datetime as dt
from decimal import Decimal as D, ROUND_CEILING
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))      # this file lives in research/notes/ (the 12-24 original is one level deeper)
DATA = os.path.join(ROOT, "data")                             # --data DIR overrides it (used only by the fixture tests)
UTC = dt.timezone.utc
_N = NormalDist()
probit = lambda p: _N.inv_cdf(min(max(p, 1e-4), 1 - 1e-4))
HALF = D("0.005")
C = D("0.01")

# ------------------------------------------------------------------------------------------------ recorded numbers (every one is verified against its file by --verify)
N405 = "research/ideas/PASSTHROUGH-405.md"
N406 = "research/ideas/PASSTHROUGH-406.md"
NMOM = "research/notes/p4-aaa-history-momentum-2026-12-22.md"
N123 = "research/notes/p4-prints-1222-1223-scoring-2026-12-23.md"
NAUD = "research/notes/p4-live-bot-audit-2026-12-23.md"
NDESK = "pods/P4/desk/2026-12-23.md"

# (key, label, value, status, source file, how it is defined)
PREREG = [
    ("S",      "405 S slew 1.15c/day (lag 6)",               "3.4229", "pre-registered 12-22", N405, "table, 12-28 column"),
    ("E1.014", "405 E exp, margin 1.014 (7-day)",            "3.3833", "pre-registered 12-22", N405, "table, E margin 1.014"),
    ("E0.93",  "405 E exp, margin 0.93",                     "3.3579", "pre-registered 12-22", N405, "table, E margin 0.93"),
    ("E0.75",  "405 E exp, margin 0.75",                     "3.3237", "pre-registered 12-22", N405, "table, E margin 0.75"),
    ("R405",   "405 R random walk (12-21 print 3.3424)",     "3.3424", "pre-registered 12-22", N405, "table, R"),
    ("L",      "405 L = W-28 crossing 12-22 05:58Z",         "3.3633", "pre-registered 12-22", N405, "table, ladder (frames), W28"),
    ("ROCK",   "405 slew 2.3c/day (rockets)",                "3.4974", "pre-registered 12-22", N405, "table, 12-28 column"),
    ("FULL",   "405 full lag-6 pass-through",                "3.4974", "pre-registered 12-22", N405, "table, 12-28 column"),
    ("EB",     "406 EB fixed margin (fit)",                  "3.2929", "pre-registered 12-22", N406, "table, 12-28 row"),
    ("P4PR",   "406 P4 prior (m 0.92)",                      "3.3176", "pre-registered 12-22", N406, "table, 12-28 row"),
    ("EA",     "406 EA origin margin",                       "3.3878", "pre-registered 12-22", N406, "table, 12-28 row"),
    ("SA",     "406 SA slew origin margin",                  "3.4079", "pre-registered 12-22", N406, "table, 12-28 row"),
    ("RW406",  "406 RW (12-21 print 3.3403)",                "3.3403", "pre-registered 12-22", N406, "table, 12-28 row"),
    ("P",      "P trend persistence (3.3425 + 0.65 x -7.25c)", "3.295", "pre-registered 12-22", NMOM, "item 3"),
]
# re-originated on the 12-23 print (NEW, NOT pre-registered; information only, never part of a verdict)
REORIG = [
    ("R'",      "R random walk from 12-23 print",             "3.3575", N123),
    ("E'0.75",  "405 E m0.75 re-originated",                  "3.3438", N123),
    ("E'0.93",  "405 E m0.93 re-originated",                  "3.3689", N123),
    ("E'1.014", "405 E m1.014 re-originated",                 "3.3879", N123),
    ("S'",      "405 S re-originated",                        "3.4150", N123),
    ("EB'live", "406 EB re-orig (wholesale = live ref)",      "3.3153", N123),
    ("EB'r22",  "406 EB re-orig (wholesale = 12-22 close)",   "3.3236", N123),
    ("P4PR'",   "406 P4 prior re-originated",                 "3.3407", N123),
    ("EA'live", "406 EA re-orig (live ref)",                  "3.3686", N123),
    ("EA'r22",  "406 EA re-orig (12-22 close)",               "3.3752", N123),
    ("SA'live", "406 SA re-orig (live ref)",                  "3.3852", N123),
    ("SA'r22",  "406 SA re-orig (12-22 close)",               "3.4002", N123),
    ("P'",      "P refreshed (3.3575 + 0.65 x -1.75c)",       "3.3461", N123),
]
# W-28 ladder crossings the notes recorded (for the record; the scored ladder is the LAST frame before close, computed below)
LADDER_HIST = [
    ("12-22 05:58Z (registration, = L)", "3.3633", N123), ("12-22 16:14Z", "3.3736", N123), ("12-23 04:31Z", "3.3617", N123),
    ("12-23 07:35Z", "3.3584", N123), ("12-23 12:09Z", "3.3458", N123), ("12-23 15:12Z", "3.3343", N123), ("12-23 16:14Z", "3.3338", N123),
    ("12-23 17:16Z (desk read)", "3.3404", NDESK),
]
DIESEL_HIST = [("12-21 20:44Z (registration)", "4.8918", N123), ("12-22 16:14Z", "4.9197", "research/notes/p4-prints-1222-1223-scoring-2026-12-23/ladder_zones.out.txt"), ("12-23 16:14Z", "4.9233", N123), ("12-23 17:16Z (desk read)", "4.9154", NDESK)]
THR = {  # thresholds, read from the idea / note files
    "405_S_supported": D("3.405"), "405_S_falsified": D("3.380"), "405_S_beats_L": D("3.393"),
    "406_EB_supported": D("3.320"), "406_EB_falsified": D("3.350"), "406_EB_beats_ladder": D("3.328"),
    "DSL_supports": D("4.90"), "DSL_falsifies": D("4.95"),
}
P22 = D("3.3525")          # settled 12-22 print, bin (3.350, 3.355] midpoint (N123); 405 item 2 "p22"
FALL_SPEED_C = D("1.11")   # 405: observed mean fall speed, cents/day
DSL_P21 = D("5.0225")      # diesel 12-21 print (momentum note), the origin of the 7-day check
DSL_PACE_C = D("-18.91")   # momentum note: next-7d mean change before 12-21 (51-day table), cents
DSL_P23 = D("5.0025")      # diesel 12-23 print, bin (5.000, 5.005] midpoint (N123)
AUDIT_BASELINE = {"n_fills": 6, "banked_closed_net": D("116.26"), "account_real": D("114.06"), "open_entry_fees": D("2.20")}
AUDIT_SCEN = [  # (label, X, expected P&L as-is) from p4-live-bot-audit-2026-12-23.md section 1 table
    ("ladder centre 3.3338", D("3.3338"), D("45.32")), ("model centre m0.93 3.3629", D("3.3629"), D("177.32")),
    ("model centre m0.75 3.3433", D("3.3433"), D("163.32")), ("persistence 12-23 mid 3.3575", D("3.3575"), D("163.32")),
    ("rule P 3.2954", D("3.2954"), D("45.32")), ("rule P refreshed 3.3480", D("3.3480"), D("163.32")),
]

# ------------------------------------------------------------------------------------------------ helpers
def d(x):
    return D(str(x))


def bracket_of(print_):
    """0.5c bracket (lo, hi] containing an exact print (YES iff print > strike, so a print on a strike is in the bracket below)."""
    hi = (print_ / HALF).to_integral_value(ROUND_CEILING) * HALF
    return hi - HALF, hi


def mid(b):
    return (b[0] + b[1]) / 2


def cents(x):
    return x * 100


def fc(x, nd=2):
    return ("%+." + str(nd) + "f") % float(x)


def utc(ts):
    return dt.datetime.fromtimestamp(ts, UTC).strftime("%m-%d %H:%M:%SZ")


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


# ------------------------------------------------------------------------------------------------ the print: where it comes from
class Print:
    """fuel print: bracket (lo, hi], exact (or None), label of origin, hypothetical flag."""
    def __init__(self, fuel, lo, hi, exact, origin, hypothetical):
        self.fuel, self.lo, self.hi, self.exact, self.origin, self.hyp = fuel, lo, hi, exact, origin, hypothetical
        self.x = (lo + hi) / 2
        self.wide = (hi - lo) > HALF   # a bracket wider than 0.5c (W rungs only, 2c): the registered "bracket midpoint" readings are NOT defined


def from_exact(fuel, v, origin, hyp):
    lo, hi = bracket_of(d(v))
    return Print(fuel, lo, hi, d(v), origin, hyp)


def from_bin(fuel, lo, hi, origin, hyp):
    lo, hi = d(lo), d(hi)
    if hi - lo != HALF:
        print("WARNING: %s bin (%s, %s] is not 0.5c wide; x is its midpoint but the thresholds may sit inside the bin" % (fuel, lo, hi))
    return Print(fuel, lo, hi, None, origin, hyp)


def _res_norm(res):
    """a rung result as yes/no/None.  Accepts "yes"/"no", 1/0, 1.0/0.0, True/False and the engine's data/meta/settled.json value [result, ts]."""
    if isinstance(res, (list, tuple)) and res:
        res = res[0]
    if res is None or isinstance(res, (dict, list)):
        return None
    t = str(res).strip().lower()
    if t in ("yes", "1", "1.0", "true"):
        return "yes"
    if t in ("no", "0", "0.0", "false"):
        return "no"
    return None


RUNG_RE = re.compile(r"^(?:K:)?(KXAAAGAS[DW]|KXDIESEL[DW])-26DEC28-T?([0-9.]+)$")   # gas rungs have NO T and 4 decimals (-3.3400); diesel rungs have T (-T4.92 W, -T4.985 D)


def rung_results_from_items(items):
    """[(ticker, result)] -> ({fuel: (lo, hi)}, {ticker: yes/no} for the 12-28 rungs).  The print lies in (largest YES strike, smallest NO strike]."""
    out = {"gas": ([], []), "diesel": ([], [])}   # yes strikes, no strikes
    seen = {}
    for tk, res in items:
        m = RUNG_RE.match(str(tk))
        r = _res_norm(res)
        if not m or r is None:
            continue
        fuel = "gas" if m.group(1).startswith("KXAAA") else "diesel"
        (out[fuel][0] if r == "yes" else out[fuel][1]).append(d(m.group(2)))
        seen[str(tk)] = r
    res = {}
    for fuel, (ys, ns) in out.items():
        if ys and ns:
            lo, hi = max(ys), min(ns)
            if lo >= hi:
                raise SystemExit("inconsistent rung results for %s: yes at %s but no at %s" % (fuel, lo, hi))
            res[fuel] = (lo, hi)
    return res, seen


def parse_results(path):
    """connector get_market results OR the engine's data/meta/settled.json -> {fuel: (lo, hi)}.
    Accepts {ticker: "yes"/"no"}, {ticker: [1.0, ts]} (settled.json), [{ticker/id, result}], or {"markets": [...]}."""
    raw = json.load(open(path))
    items = []
    if isinstance(raw, dict) and "markets" in raw:
        raw = raw["markets"]
    if isinstance(raw, dict):
        for k, v in raw.items():
            items.append((k, v.get("result") if isinstance(v, dict) else v))
    else:
        for r in raw:
            r = r.get("market", r)
            items.append((r.get("ticker") or r.get("id"), r.get("result")))
    return rung_results_from_items(items)[0]


def settled_rungs():
    """the 12-28 rung results the ENGINE has recorded (data/meta/settled.json), {ticker: yes/no}; {} if the file is absent."""
    p = os.path.join(DATA, "meta", "settled.json")
    if not os.path.exists(p):
        return {}
    raw = json.load(open(p))
    return rung_results_from_items([(k, v) for k, v in raw.items()])[1]


def read_csv_prints(path):
    """prints_1228.csv: fuel,date,lo,hi,print,source,recorded  (rows starting with # are skipped; only date 2026-12-28 rows count; last row wins)."""
    out = {}
    if not os.path.exists(path):
        return out
    lines = [ln for ln in open(path) if ln.strip() and not ln.lstrip().startswith("#")]
    for r in csv.DictReader(lines):
        if (r.get("date") or "").strip() != "2026-12-28":
            continue
        fuel = r["fuel"].strip().lower()
        if fuel not in ("gas", "diesel"):
            continue
        lo, hi, pr = (r.get("lo") or "").strip(), (r.get("hi") or "").strip(), (r.get("print") or "").strip()
        if pr and lo and hi and not (d(lo) < d(pr) <= d(hi)):
            raise SystemExit("prints_1228.csv: %s print %s is not inside its own bracket (%s, %s]" % (fuel, pr, lo, hi))
        if pr:
            out[fuel] = from_exact(fuel, pr, "prints_1228.csv (source: %s)" % (r.get("source") or "?").strip(), False)
        elif lo and hi:
            out[fuel] = from_bin(fuel, lo, hi, "prints_1228.csv (source: %s)" % (r.get("source") or "?").strip(), False)
    return out


def gather_prints(a):
    P = {}
    P.update(read_csv_prints(a.csv))
    if a.results_json:
        for fuel, (lo, hi) in parse_results(a.results_json).items():
            P[fuel] = from_bin(fuel, lo, hi, "connector results file %s" % os.path.basename(a.results_json), False)
    hyp = not a.final
    tag = "CLI --final (unverified: record the source)" if a.final else "CLI"
    for fuel, ex, bn in (("gas", a.gas, a.gas_bin), ("diesel", a.diesel, a.diesel_bin)):
        if ex is not None:
            P[fuel] = from_exact(fuel, ex, tag, hyp)
        elif bn is not None:
            P[fuel] = from_bin(fuel, bn[0], bn[1], tag, hyp)
    if not a.no_settled:   # automatic source: the engine's own recorded rung results for the 12-28 events (only when nothing else supplied that fuel)
        res = parse_results(os.path.join(DATA, "meta", "settled.json")) if os.path.exists(os.path.join(DATA, "meta", "settled.json")) else {}
        for fuel, (lo, hi) in res.items():
            if fuel not in P:
                P[fuel] = from_bin(fuel, lo, hi, "data/meta/settled.json (engine-recorded 12-28 rung results; cross-check on the connector)", False)
    if a.no_print:
        return {}
    return P


# ------------------------------------------------------------------------------------------------ ladder crossings from the recorded snapshots
def two_sided_rows(frame, event):
    rows = []
    for m in frame["markets"]:
        if m.get("event") == event and m.get("status") == "active" and (m.get("strike") or {}).get("floor") is not None:
            b, a = m.get("yb"), m.get("ya")
            rows.append((m["strike"]["floor"], (b + a) / 2 if b is not None and a is not None else None, m.get("close")))
    return sorted(rows, key=lambda r: r[0])


def crossing(rows):
    """repo convention: first two-sided rung with mid < 0.5 whose predecessor is two-sided >= 0.5; probit-linear between them."""
    for i, (k, v, _c) in enumerate(rows):
        if v is None or v >= 0.5:
            continue
        if i == 0 or rows[i - 1][1] is None or rows[i - 1][1] < 0.5:
            return None
        ka, va = rows[i - 1][0], rows[i - 1][1]
        za, zb = probit(va), probit(v)
        return ka + (k - ka) * za / (za - zb)
    return None


def crossing_linear(rows):
    """secondary convention: linear-in-probability between the same two rungs (the trader's desk read of 12-23 17:16Z, 4.9154, uses it)."""
    for i, (k, v, _c) in enumerate(rows):
        if v is None or v >= 0.5:
            continue
        if i == 0 or rows[i - 1][1] is None or rows[i - 1][1] < 0.5:
            return None
        ka, va = rows[i - 1][0], rows[i - 1][1]
        return ka + (k - ka) * (va - 0.5) / (va - v)
    return None


def load_frame(path):
    with gzip.open(path, "rt") as f:
        return json.load(f)


def crossing_at(rel, event):
    fr = load_frame(os.path.join(ROOT, rel))
    return crossing(two_sided_rows(fr, event)), fr["ts"]


def last_frame_before_close(event, cutoff=None):
    """the last recorded frame with ts <= the event's close (or <= cutoff, for tests) in which the 0.5 crossing exists.  Returns dict or None."""
    day = event.rsplit("-", 1)[-1]
    close_day = dt.datetime.strptime(day, "%y%b%d").replace(tzinfo=UTC)
    dirs = [(close_day - dt.timedelta(days=n)).strftime("%Y-%m-%d") for n in range(0, 4)]
    for dname in dirs:
        for path in sorted(glob.glob(os.path.join(DATA, "snaps", dname, "*.json.gz")), reverse=True):
            try:
                fr = load_frame(path)
            except Exception:
                continue
            rows = two_sided_rows(fr, event)
            if not rows:
                continue
            close = rows[0][2]
            if close is None or fr["ts"] > close or (cutoff is not None and fr["ts"] > cutoff):
                continue
            c = crossing(rows)
            if c is None:
                continue
            near = [(k, round(v, 3)) for k, v, _ in rows if v is not None and abs(k - c) < 0.0301]
            return {"event": event, "cross": c, "cross_lin": crossing_linear(rows), "ts": fr["ts"], "age_min": (close - fr["ts"]) / 60.0, "n_two": sum(1 for r in rows if r[1] is not None),
                    "near": near, "file": os.path.relpath(path, ROOT)}
    return None


# ------------------------------------------------------------------------------------------------ P4-06 fills and P&L
# fills: inst is "K:KXAAAGASW-26DEC28-3.3400:N" (gas: no T, 4 decimals) or "K:KXDIESELW-26DEC28-T4.92:Y" (diesel: T prefix); side is buy|sell|settle.
FILL_RE = re.compile(r"^K:(KXAAAGAS[DW]|KXDIESEL[DW])-26DEC28-T?([0-9.]+):([YN])$")


def load_fills(bot="P4-06"):
    """ALL rows of the bot in data/fills (buy, sell and, after settlement, the engine's own 'settle' rows)."""
    out = []
    for f in sorted(glob.glob(os.path.join(DATA, "fills", "*.jsonl"))):
        for line in open(f):
            line = line.strip()
            if line:
                r = json.loads(line)
                if r.get("bot") == bot:
                    out.append(r)
    out.sort(key=lambda r: r["ts"])
    return out


class Book:
    """One bot's 12-28 book from its fills (P4-06: gas W-28; P4-05: diesel W-28).  Average-cost accounting like the engine (engine/broker.py):
    realised = (sell px - avg) * q - fee.  The engine's own 'settle' rows (written after the print) are NOT replayed: they are kept apart
    (self.settled) so the what-if P&L at a SYNTHETIC print keeps working after settlement and the engine's figure can be cross-checked."""
    def __init__(self, fills):
        self.legs, self.other = {}, 0
        self.settled = []           # the engine's settle rows on 12-28 instruments
        self.fills = [r for r in fills if r["side"] != "settle"]
        self.n_settle_rows = len(fills) - len(self.fills)
        self.cash = D("0")          # sum of signed cash flows of the 12-28 fills, fees included
        self.real = D("0")          # engine-style realised P&L (closed trades net of fees, open-leg entry fees as costs)
        self.fees = D("0")
        self.closed_net = D("0")    # round trips fully closed: (px_sell - avg)*q - sell fee - entry fee share
        for r in fills:
            m = FILL_RE.match(r["inst"])
            if not m:
                self.other += 1
                continue
            if r["side"] == "settle":
                self.settled.append(r)
                continue
            ser, strike, side = m.group(1), d(m.group(2)), m.group(3)
            q, px, fee = d(r["qty"]), d(r["px"]), d(r["fee"])
            leg = self.legs.setdefault(r["inst"], {"series": ser, "strike": strike, "side": side, "q": D(0), "avg": D(0), "fee_in": D(0)})
            self.fees += fee
            if r["side"] == "buy":
                self.cash -= q * px + fee
                leg["avg"] = (leg["q"] * leg["avg"] + q * px) / (leg["q"] + q)
                leg["q"] += q
                leg["fee_in"] += fee
                self.real -= fee
            else:
                self.cash += q * px - fee
                self.real += (px - leg["avg"]) * q - fee
                share = leg["fee_in"] * min(D(1), q / leg["q"]) if leg["q"] > 0 else D(0)
                self.closed_net += (px - leg["avg"]) * q - fee - share
                leg["fee_in"] -= share
                leg["q"] -= q
        self.open = {k: v for k, v in self.legs.items() if v["q"] > 0}

    def _pay(self, v, x):
        yes = x > v["strike"]
        return D(1) if (yes if v["side"] == "Y" else not yes) else D(0)

    def open_pnl_at(self, x, fuel=None):
        """P&L of the still-open legs alone (payoff - q*avg - remaining entry fee) at exact print x: what the 12-28 settlement decides.  fuel = gas|diesel|None (all)."""
        tot = D(0)
        for v in self.open.values():
            if fuel and (v["series"].startswith("KXAAA") != (fuel == "gas")):
                continue
            tot += v["q"] * self._pay(v, x) - v["q"] * v["avg"] - v["fee_in"]
        return tot

    def pnl_at(self, x, fuel=None):
        """TOTAL P&L of the 12-28 book at exact print x = cash flows (incl. banked closed round trips) + open legs' payoff.  (= banked + open_pnl_at(x))."""
        tot = self.cash
        for v in self.open.values():
            if fuel and (v["series"].startswith("KXAAA") != (fuel == "gas")):
                continue
            tot += v["q"] * self._pay(v, x)
        return tot

    def pnl_range(self, lo, hi, fuel=None, open_only=False):
        """P&L over every exact print in (lo, hi]: legs whose strike lies inside [lo, hi) are undetermined."""
        f = self.open_pnl_at if open_only else self.pnl_at
        a, b = f(hi, fuel), f(lo + D("0.000001"), fuel)
        return min(a, b), max(a, b)


def account_check(book, bot="P4-06"):
    p = os.path.join(DATA, "accounts", "%s.json" % bot)
    if not os.path.exists(p):
        return "account file not present"
    a = json.load(open(p))
    ok_pos = {k: (v["q"]) for k, v in a.get("pos", {}).items()}
    mine = {k: float(v["q"]) for k, v in book.open.items()}
    if ok_pos != mine or a.get("n_settled", 0):
        return "account file no longer matches the fills' open book (settled or changed since the audit): check skipped (n_settled %s, open %s)" % (a.get("n_settled"), sorted(ok_pos))
    diff = float(book.real) - float(a["real"])
    return "account real %.2f vs fills-derived %.2f: %s" % (a["real"], float(book.real), "MATCH" if abs(diff) < 0.005 else "DIFF %+.2f" % diff)


# ------------------------------------------------------------------------------------------------ threshold evaluation
def rules_gas(x):
    """returns [(id, source, rule text, verdict, supports/falsifies)] evaluated on x (Decimal)."""
    T = THR
    out = []
    s = "FALSIFIED" if x <= T["405_S_falsified"] else ("SUPPORTED" if x >= T["405_S_supported"] else "UNDECIDED (3.380 < x < 3.405)")
    out.append(("405-1a", "PASSTHROUGH-405 kill 1", "S falsified iff x <= 3.380; S supported iff x >= 3.405", "S " + s))
    out.append(("405-1b", "PASSTHROUGH-405 kill 1", "S beats L iff x > 3.393 (midpoint of S 3.4229 and L 3.3633)", "S BEATS L" if x > T["405_S_beats_L"] else "L BEATS S (or tie)"))
    e = "SUPPORTED" if x <= T["406_EB_supported"] else ("FALSIFIED" if x >= T["406_EB_falsified"] else "UNDECIDED (3.320 < x < 3.350)")
    out.append(("406-2a", "PASSTHROUGH-406 kill 2", "EB supported iff x <= 3.320; EB falsified iff x >= 3.350", "EB " + e))
    out.append(("406-2b", "PASSTHROUGH-406 kill 2", "EB beats ladder (L) iff x < 3.328 (midpoint of EB 3.2929 and L 3.3633)", "EB BEATS L" if x < T["406_EB_beats_ladder"] else "L BEATS EB (or tie)"))
    return out


def rules_diesel(x):
    T = THR
    v = "persistence SUPPORTED once" if x <= T["DSL_supports"] else ("persistence FALSIFIED once" if x > T["DSL_falsifies"] else "UNDECIDED (4.90 < x <= 4.95)")
    return [("DSL", "p4-aaa-history-momentum note, item 2", "print <= 4.90 supports persistence once; > 4.95 falsifies once", v)]


# ------------------------------------------------------------------------------------------------ report
def banner(pr, fuel):
    if pr is None:
        return "[%s: NO PRINT SUPPLIED]" % fuel
    if pr.hyp:
        return "*** SYNTHETIC %s PRINT (dry run, NOT a result, never store it): %s ***" % (fuel.upper(), pr.origin)
    return "FINAL %s print from %s" % (fuel.upper(), pr.origin)


def describe(pr):
    ex = "exact %s" % pr.exact if pr.exact is not None else "exact unknown"
    if pr.wide:
        return "WIDE bracket (%s, %s] (%.1fc): x would be %s but the registered 0.5c-bracket midpoint is NOT defined; verdicts are given only where the whole bracket agrees, %s" % (pr.lo, pr.hi, float(cents(pr.hi - pr.lo)), pr.x, ex)
    return "bracket (%s, %s], x = bracket midpoint %s, %s" % (pr.lo, pr.hi, pr.x, ex)


def rules_over(fn, pr):
    """fn(x) -> rule rows; for a WIDE bracket evaluate at both ends and keep a verdict only when they agree."""
    if not pr.wide:
        return fn(pr.x)
    a, b = fn(pr.lo + D("0.000001")), fn(pr.hi)
    return [(r[0], r[1], r[2], r[3] if r[3] == q[3] else "UNDETERMINED: the wide bracket spans the threshold (lo end: %s / hi end: %s)" % (r[3], q[3])) for r, q in zip(a, b)]


def section_inputs(P):
    print("=" * 100)
    print("p4-1228-scorer-2026-12-25.py - AAA 2026-12-28 scorer (read-only; data dir %s).  repo root: %s" % (DATA, ROOT))
    for fuel in ("gas", "diesel"):
        print(banner(P.get(fuel), fuel))
        if P.get(fuel):
            print("   " + describe(P[fuel]))
    if any(p.hyp for p in P.values()):
        print("   -> every figure below that depends on a SYNTHETIC print is a what-if, not a score.")
    print("=" * 100)


def section_i(P):
    print("\n## (i) PRE-REGISTERED THRESHOLDS (numbers copied from the idea/note files; --verify greps each one in its file)")
    g, dz = P.get("gas"), P.get("diesel")
    if g:
        print(banner(g, "gas"))
        print("  x (registered reading) = %s ; exact-print reading = %s" % (g.x, g.exact if g.exact is not None else "n/a"))
        reg = rules_over(rules_gas, g)
        alt = rules_gas(g.exact) if g.exact is not None else None
        for i, (rid, src, txt, v) in enumerate(reg):
            flag = ""
            if alt and alt[i][3] != v:
                flag = "   <-- BOUNDARY: exact print %s gives '%s' (the registered rule is on the bracket midpoint)" % (g.exact, alt[i][3])
            if g.exact is None and g.hi - g.lo == HALF:
                # bracket-only input: flag if a threshold sits inside the bracket (cannot happen for 0.5c brackets on the 0.005 grid)
                pass
            print("  [%s] %-24s %s\n         -> %s%s" % (rid, src, txt, v, flag))
        # item 2: rockets
        print("  [405-2 ] PASSTHROUGH-405 kill 2      rockets r = ((x - p22)/6 days)/1.11c, p22 = %s (settled 12-22 bin midpoint)" % P22)
        dx = cents(g.x - P22)
        if g.wide:
            print("         -> not evaluated: wide bracket (%s, %s] gives r between %.3f and %.3f (needs the 0.5c D-28 bracket)" % (g.lo, g.hi, float(cents(g.lo - P22) / 6 / FALL_SPEED_C), float(cents(g.hi - P22) / 6 / FALL_SPEED_C)))
        elif dx < 0:
            print("         -> x - p22 = %s c < 0: AAA fell again, r undefined, the lag-6 premise is dead (405 says so)" % fc(dx))
        else:
            r = (dx / 6) / FALL_SPEED_C
            cls = "r > 1.5 = FASTER up than the observed fall speed" if r > D("1.5") else ("0.5 <= r <= 1.5 = SYMMETRIC" if r >= D("0.5") else "r < 0.5 = SLOWER (S dies; feathers on the way up too)")
            print("         -> x - p22 = %s c, r = %.3f : %s" % (fc(dx), float(r), cls))
        # exclusions / continuation
        S, L, EB = d("3.4229"), d("3.3633"), d("3.2929")
        print("  [405-3 ] ex-ante exclusion tests for this event: |S - L| = %.1f c (excluded iff < 1c) -> %s ; RBOB 22Z close change over the 6-day lag window: %s -> %s" %
              (cents(abs(S - L)), "NOT excluded" if abs(S - L) >= D("0.01") else "EXCLUDED", rbob_window(), "(excluded iff < 5c)"))
        print("  [406-3 ] |EB - L| = %.1f c (excluded iff < 2c) -> %s" % (cents(abs(EB - L)), "NOT excluded" if abs(EB - L) >= D("0.02") else "EXCLUDED"))
        print("  [405-4 ] S is DROPPED if it beats L in fewer than 3 scorable Monday events (Dec 28, Jan 4, 11, 18) or its MAE is not below L's.")
        print("           This is event 1 of up to 4.  Best possible sign-test p: n=4 -> %.4f, n=5 (Jan 25) -> %.5f.  Cannot reach p < 0.05 inside 30 days." % (0.5 ** 4, 0.5 ** 5))
        print("  [406-1 ] already counted (12-22 print 3.3525 > 3.3403 = one miss against EB, 'not a kill alone'; recorded in %s)" % N123)
        print("  NOTE: 405 says a 12-28 print above 3.405 'would re-open [S] on one datum, not seat it' (PASSTHROUGH-406 kill 2).")
    else:
        print("  (no gas print supplied: thresholds listed, not evaluated)")
        for rid, src, txt, _ in rules_gas(D("3.36")):
            print("  [%s] %-24s %s" % (rid, src, txt))
    print()
    if dz:
        print(banner(dz, "diesel"))
        for rid, src, txt, v in rules_over(rules_diesel, dz):
            alt = rules_diesel(dz.exact)[0][3] if dz.exact is not None else None
            fl = "   <-- BOUNDARY: exact print %s gives '%s'" % (dz.exact, alt) if alt and alt != v else ""
            print("  [%s] %-36s %s\n         -> %s%s" % (rid, src, txt, v, fl))
        print("  NOTE: the registered ladder crossing (4.8918) was ALREADY below 4.90, so '<= 4.90 supports persistence' is the ladder's own zone;")
        print("        the discriminating number is the error versus the ladder in (iv), not the zone.")
    else:
        print("  (no diesel print supplied)")
        for rid, src, txt, _ in rules_diesel(D("4.92")):
            print("  [%s] %-36s %s" % (rid, src, txt))


def rbob_window():
    try:
        c = json.load(open(os.path.join(DATA, "cache", "perp_candles.json")))["candles"]["KXRBOBFUTURE"]
        ts = [r[0] for r in c]

        def R(day):
            t = dt.datetime(2026, 12, day, 22, tzinfo=UTC).timestamp()
            i = max(j for j, v in enumerate(ts) if v <= t)
            return c[i][4]
        return "12-15 %.4f -> 12-22 %.4f = %+.2f c (%s)" % (R(15), R(22), (R(22) - R(15)) * 100, "NOT excluded" if (R(22) - R(15)) * 100 >= 5 else "EXCLUDED")
    except Exception as e:  # pragma: no cover
        return "candles unavailable (%s)" % e


def section_ii(P, ladders):
    print("\n## (ii) COMPETING PREDICTORS vs the 12-28 gas print (error = forecast - x, cents; 'outside' = distance from the forecast to the bracket)")
    g = P.get("gas")
    if g is not None and g.wide:
        print("  WARNING: the gas print is a WIDE bracket (%s, %s]: errors below use its midpoint %s and are INDICATIVE ONLY (up to +/- %.1f c); get the D-28 bracket." % (g.lo, g.hi, g.x, float(cents(g.hi - g.lo) / 2)))
    rows = [(k, lab, d(v), st, src) for k, lab, v, st, src, _ in PREREG]
    lad = []
    for ev, name in (("K:KXAAAGASW-26DEC28", "LADDER W-28 crossing, last frame before close"), ("K:KXAAAGASD-26DEC28", "LADDER D-28 crossing, last frame before close")):
        l = ladders.get(ev)
        if l:
            lad.append(("LAD-" + ev.split("-")[0][-1], "%s (%s, %.0f min before close)" % (name, utc(l["ts"]), l["age_min"]), d(round(l["cross"], 4)), "computed from data/snaps", l["file"]))
    if g is None:
        print("  (no gas print: forecasts listed only)")
    print("%-8s %-72s %8s  %-22s %9s %9s %8s" % ("key", "forecast", "value", "status", "err(c)", "|err|(c)", "outside"))
    allrows = rows + lad
    scored = []
    for k, lab, v, st, src in allrows:
        if g is None:
            print("%-8s %-72s %8s  %-22s" % (k, lab[:72], v, st))
            continue
        e = cents(v - g.x)
        out = D(0) if g.lo < v <= g.hi else cents(min(abs(v - g.lo), abs(v - g.hi)))
        scored.append((abs(e), k, lab, v, e, out, st))
        print("%-8s %-72s %8s  %-22s %9s %9.2f %8.2f" % (k, lab[:72], v, st, fc(e), abs(float(e)), float(out)))
    if g is None:
        return
    print("\n  ranking by |error| (pre-registered + ladder rows; ties share the same figure):")
    for i, (ae, k, lab, v, e, out, st) in enumerate(sorted(scored, key=lambda r: (r[0], r[1])), 1):
        print("   %2d. %-8s |err| %.2f c   %s" % (i, k, float(ae), lab[:70]))
    S, E, EB, Pp, L = (next(r for r in scored if r[1] == k) for k in ("S", "E1.014", "EB", "P", "L"))
    print("\n  head-to-head on this one event (n=1 cluster): S %.2f c | E(1.014) %.2f c | EB %.2f c | P %.2f c | L %.2f c | R405 %.2f c" %
          (float(S[0]), float(E[0]), float(EB[0]), float(Pp[0]), float(L[0]), float(next(r for r in scored if r[1] == 'R405')[0])))
    for k in ("LAD-W", "LAD-D"):
        r = next((r for r in scored if r[1] == k), None)
        if r:
            print("  %s: |err| %.2f c; S closer than it: %s ; EB closer than it: %s ; E(1.014) closer than it: %s ; P closer than it: %s" %
                  (k, float(r[0]), S[0] < r[0], EB[0] < r[0], E[0] < r[0], Pp[0] < r[0]))
    if g.exact is not None:
        print("  errors vs the EXACT print %s (secondary): " % g.exact + ", ".join("%s %s" % (k, fc(cents(v - g.exact))) for k, lab, v, st, src in rows if k in ("S", "E1.014", "EB", "P", "L", "R405")) +
              (", " + ", ".join("%s %s" % (k, fc(cents(v - g.exact))) for k, lab, v, st, src in lad) if lad else ""))
    print("\n  NEW / NOT pre-registered (12-23 re-originations; shown for information, never in a verdict):")
    for k, lab, v, src in REORIG:
        e = cents(d(v) - g.x)
        print("    %-9s %-48s %8s  err %s c" % (k, lab, v, fc(e)))
    print("\n  Ladder W-28 crossings recorded in the notes (for the record): " + "; ".join("%s %s" % (a, b) for a, b, _ in LADDER_HIST))
    print("  Caveat (12-23 note): wholesale FELL on 12-23, which enters at lag 5-7 on AAA 12-28..12-30, so 12-28 is a MIXED rockets/feathers test.")


def section_ladders(ladders):
    print("\n## LADDER FRAMES (last recorded frame at or before close, with a defined 0.5 crossing)")
    for ev, l in ladders.items():
        if l is None:
            print("  %-26s no usable frame found under data/snaps (not listed yet, or data/ not synced: run bash scripts/sync_data.sh)" % ev)
        else:
            stale = "   <-- STALE (> 10 min before close): a thin rung can mis-centre (12-23 diesel lesson)" if l["age_min"] > 10 else ""
            print("  %-26s crossing %.4f (linear-in-prob variant %.4f)  frame %s (%.1f min before close, %d two-sided rungs)  %s%s\n      rung mids near it: %s" %
                  (ev, l["cross"], l["cross_lin"], utc(l["ts"]), l["age_min"], l["n_two"], l["file"], stale, l["near"]))


def _plateaus(book, fuel):
    """[(label, open-legs P&L, total P&L)] on each plateau of the step function of the print, for the open legs of one fuel."""
    legs = [v for v in book.open.values() if v["series"].startswith("KXAAA") == (fuel == "gas")]
    strikes = sorted({v["strike"] for v in legs})
    out = []
    for i in range(len(strikes) + 1):
        if i == 0:
            lab, x = "print <= %s" % strikes[0], strikes[0] - D("0.0001")
        elif i == len(strikes):
            lab, x = "print > %s" % strikes[-1], strikes[-1] + D("0.0001")
        else:
            lab, x = "%s < print <= %s" % (strikes[i - 1], strikes[i]), strikes[i - 1] + D("0.0001")
        out.append((lab, book.open_pnl_at(x, fuel), book.pnl_at(x, fuel)))
    return out if strikes else []


def _book_header(bot, fuel, book, base):
    print("\n  --- %s (%s W-28 book) ---" % (bot, fuel))
    print("  fills read: %d buy/sell rows for %s on 12-28 instruments (+ %d engine 'settle' rows, + %d rows on other instruments ignored here)" %
          (len(book.fills) - book.other, bot, book.n_settle_rows, book.other))
    drift = []
    if len(book.fills) != base["n_fills"]:
        drift.append("fills count %d != %d at baseline" % (len(book.fills), base["n_fills"]))
    if abs(book.real - base["real"]) > D("0.005"):
        drift.append("fills-derived realised %s != baseline account.real %s" % (book.real.quantize(D("0.01")), base["real"]))
    if drift:
        print("  WARNING: the %s book changed since the 12-23/12-25 baseline (%s): scenario figures quoted in the notes no longer apply; the tables below use the CURRENT fills." % (bot, "; ".join(drift)))
    else:
        print("  book identical to the baseline (%d fills; realised %s)" % (base["n_fills"], base["real"]))
    for k, v in sorted(book.legs.items()):
        print("    %-36s net open qty %6s  avg cost %.4f  open-leg entry fee %s  %s" % (k, v["q"], float(v["avg"]), v["fee_in"].quantize(D("0.01")), "OPEN" if v["q"] > 0 else "closed"))
    print("  cash flows (entry costs and fees included) = %s ; engine-style realised = %s ; BANKED closed round trips net = %s ; fees = %s" %
          (book.cash.quantize(D("0.01")), book.real.quantize(D("0.01")), book.closed_net.quantize(D("0.01")), book.fees.quantize(D("0.01"))))
    print("  " + account_check(book, bot))
    if not book.open and not book.settled:
        print("  NO OPEN 12-28 legs: P&L is fixed at the cash flows above whatever the print is.")
    if book.settled:
        eng = sum(d(r["pnl"]) for r in book.settled)
        print("  THE ENGINE HAS SETTLED THIS BOOK: %d settle row(s) in data/fills, sum of their pnl (leg realised incl. entry fee) = %s dollars  <- the settled open-legs P&L, whatever print is given below" %
              (len(book.settled), eng.quantize(D("0.01"))))


def _print_pnl(book, fuel, pr, bot):
    """P&L lines at the supplied print + the cross-checks against the engine's settle rows and the recorded rung results."""
    if pr is None:
        print("  (no %s print supplied)" % fuel)
        _rung_pnl(book, fuel)
        return
    print("  " + banner(pr, fuel))
    if pr.wide:
        lo_o, hi_o = book.pnl_range(pr.lo, pr.hi, fuel, open_only=True)
        if lo_o == hi_o:
            print("  %s: bracket (%s, %s] is %.1fc wide but no open strike lies inside it: open-legs P&L %s is determined" % (bot, pr.lo, pr.hi, float(cents(pr.hi - pr.lo)), hi_o.quantize(D("0.01"))))
        else:
            print("  %s: WIDE BRACKET (%s, %s] (%.1fc, from W rungs only): open-legs P&L is UNDETERMINED, between %s and %s. Get the D-28 rung results (connector get_market) for a 0.5c bracket." %
                  (bot, pr.lo, pr.hi, float(cents(pr.hi - pr.lo)), lo_o.quantize(D("0.01")), hi_o.quantize(D("0.01"))))
        _rung_pnl(book, fuel)
        return
    x = pr.exact if pr.exact is not None else pr.hi
    lo_o, hi_o = book.pnl_range(pr.lo, pr.hi, fuel, open_only=True) if pr.exact is None else (book.open_pnl_at(x, fuel),) * 2
    if lo_o != hi_o:
        print("  %s: open-legs P&L undetermined inside bracket (%s, %s]: between %s and %s (a strike lies in the bracket: exact print needed)" % (bot, pr.lo, pr.hi, lo_o.quantize(D("0.01")), hi_o.quantize(D("0.01"))))
        return
    tot = book.pnl_at(x, fuel)
    print("  %s at print %s (bracket (%s, %s]):  OPEN LEGS (what 12-28 settles) %s dollars ; + banked closed round trips %s = TOTAL 12-28 book %s dollars" %
          (bot, pr.exact if pr.exact is not None else "in (%s, %s]" % (pr.lo, pr.hi), pr.lo, pr.hi, hi_o.quantize(D("0.01")), book.closed_net.quantize(D("0.01")), tot.quantize(D("0.01"))))
    # cross-check 1: the engine's own settle rows (only exist after settlement)
    if book.settled:
        eng = sum(d(r["pnl"]) for r in book.settled if FILL_RE.match(r["inst"]) and (FILL_RE.match(r["inst"]).group(1).startswith("KXAAA") == (fuel == "gas")))
        print("  cross-check vs the ENGINE's settle rows (data/fills side=settle, pnl field = leg realised incl. entry fee): %s vs open-legs %s -> %s" %
              (eng.quantize(D("0.01")), hi_o.quantize(D("0.01")), "MATCH" if abs(eng - hi_o) < D("0.005") else "MISMATCH (the print given is not the print the engine settled on)"))
    _rung_pnl(book, fuel, hi_o)


def _rung_pnl(book, fuel, compare=None):
    """open-legs P&L straight from the recorded rung results of the HELD strikes (data/meta/settled.json): needs no bracket and no print."""
    rr = settled_rungs()
    held = [(k, v) for k, v in book.open.items() if v["series"].startswith("KXAAA") == (fuel == "gas")]
    if not held:
        return
    miss, tot_r = [], D(0)
    for k, v in held:
        key = k.rsplit(":", 1)[0]
        r = rr.get(key)
        if r is None:
            miss.append(key)
            continue
        pay = D(1) if ((r == "yes") == (v["side"] == "Y")) else D(0)
        tot_r += v["q"] * pay - v["q"] * v["avg"] - v["fee_in"]
    if miss:
        print("  recorded rung results for the held strikes: not yet in data/meta/settled.json (%s)" % ", ".join(miss))
    elif compare is None:
        print("  OPEN-LEGS P&L FROM THE RECORDED RUNG RESULTS of the held strikes (data/meta/settled.json; needs no print): %s dollars" % tot_r.quantize(D("0.01")))
    else:
        print("  cross-check vs recorded rung results of the held strikes (data/meta/settled.json): open-legs %s vs %s -> %s" %
              (tot_r.quantize(D("0.01")), compare.quantize(D("0.01")), "MATCH" if abs(tot_r - compare) < D("0.005") else "MISMATCH"))


def section_iii(P, books, grids=True):
    """books = {"P4-06": Book, "P4-05": Book}"""
    print("\n## (iii) P&L OF THE HELD 12-28 LEGS (fills in data/fills; settlement pays q x (1 or 0), no settlement fee, YES iff print STRICTLY greater than the strike)")
    print("  Two figures per bot: OPEN LEGS = what the 12-28 settlement decides (payoff - cost - entry fees; the figure the desk quotes: P4-06 -70.94 / +47.06 / +61.06, P4-05 +7.05 / -5.95)")
    print("  and TOTAL = open legs + the closed round trips already banked (the 12-24 scorer printed only this one: +45.32 / +163.32 / +177.32).")
    b6, b5 = books["P4-06"], books["P4-05"]
    _book_header("P4-06", "gas", b6, {"n_fills": 6, "real": AUDIT_BASELINE["account_real"]})
    _print_pnl(b6, "gas", P.get("gas"), "P4-06")
    for lab, op, tot in _plateaus(b6, "gas"):
        print("    plateau  %-28s open legs %9s   total %9s" % (lab, op.quantize(D("0.01")), tot.quantize(D("0.01"))))
    _book_header("P4-05", "diesel", b5, {"n_fills": 1, "real": D("-0.23")})
    _print_pnl(b5, "diesel", P.get("diesel"), "P4-05")
    for lab, op, tot in _plateaus(b5, "diesel"):
        print("    plateau  %-28s open legs %9s   total %9s" % (lab, op.quantize(D("0.01")), tot.quantize(D("0.01"))))
    if not grids:
        return
    print("\n  gas grid (exact print on the 0.5c grid; a print exactly on a strike pays NO) with the registered verdicts at x = bracket midpoint:")
    print("   %-7s %-8s %14s %12s   %-22s %-22s" % ("print", "x(mid)", "P4-06 open $", "P4-06 tot $", "405 S", "406 EB"))
    for i in range(0, 31):
        pg = D("3.300") + HALF * i
        bb = bracket_of(pg)
        r = rules_gas(mid(bb))
        print("   %-7s %-8s %14s %12s   %-22s %-22s" % (pg, mid(bb), b6.open_pnl_at(pg, "gas").quantize(D("0.01")), b6.pnl_at(pg, "gas").quantize(D("0.01")), r[0][3].split(" (")[0], r[2][3].split(" (")[0]))
    print("\n  diesel grid (P4-05 YES >4.92):")
    print("   %-7s %-8s %14s   %-30s" % ("print", "x(mid)", "P4-05 open $", "diesel persistence zone"))
    for i in range(0, 25):
        pz = D("4.860") + HALF * i
        bb = bracket_of(pz)
        print("   %-7s %-8s %14s   %-30s" % (pz, mid(bb), b5.open_pnl_at(pz, "diesel").quantize(D("0.01")), rules_diesel(mid(bb))[0][3]))


def section_iv(P, ladders):
    print("\n## (iv) DIESEL W-28 PERSISTENCE CHECK (one cluster, can never be significant)")
    z = P.get("diesel")
    print("  recorded W-28 diesel ladder crossings: " + "; ".join("%s %s" % (a, b) for a, b, _ in DIESEL_HIST))
    lw = ladders.get("K:KXDIESELW-26DEC28")
    ld = ladders.get("K:KXDIESELD-26DEC28")
    rows = [("LAD-W", "W-28 ladder, last frame before close", d(round(lw["cross"], 4)) if lw else None),
            ("LAD-D", "D-28 ladder, last frame before close", d(round(ld["cross"], 4)) if ld else None),
            ("LAD-Wlin", "W-28 ladder, linear-in-probability variant (desk-read convention)", d(round(lw["cross_lin"], 4)) if lw else None),
            ("LAD-REG", "W-28 ladder at registration (12-21 20:44Z)", d("4.8918")),
            ("RW21", "random walk from the 12-21 print", DSL_P21),
            ("PACE", "DERIVED, not registered: 12-21 print + 7-day mean pace -18.91c", DSL_P21 + DSL_PACE_C * C),
            ("RW23", "DERIVED, not registered: random walk from the 12-23 print", DSL_P23)]
    print("  12-21 print %s ; 7-day pace used by the note: %s c ; registered ladder -13c over 7 days (5.0225 - 4.8918 = %.2f c)" % (DSL_P21, DSL_PACE_C, cents(DSL_P21 - d("4.8918"))))
    if z is None:
        for k, lab, v in rows:
            print("   %-8s %-62s %s" % (k, lab, v if v is not None else "n/a (no frame)"))
        return
    print(banner(z, "diesel"))
    print("  print: %s ; change vs the 12-21 print %s c over 7 days" % (describe(z), fc(cents(z.x - DSL_P21))))
    print("   %-8s %-62s %8s %9s %9s" % ("key", "predictor", "value", "err(c)", "|err|(c)"))
    res = []
    for k, lab, v in rows:
        if v is None:
            print("   %-8s %-62s %8s" % (k, lab, "n/a"))
            continue
        e = cents(v - z.x)
        res.append((abs(e), k))
        print("   %-8s %-62s %8s %9s %9.2f" % (k, lab, v, fc(e), abs(float(e))))
    for rid, src, txt, v in rules_over(rules_diesel, z):
        print("  [%s] %s -> %s" % (rid, txt, v))
    ref = next((r for r in res if r[1] == "LAD-W"), None) or next((r for r in res if r[1] == "LAD-REG"), None)
    pace = next((r for r in res if r[1] == "PACE"), None)
    if ref and pace:
        print("  persistence-pace error %.2f c vs W-28 ladder error %.2f c -> %s closer (n=1)" % (float(pace[0]), float(ref[0]), "PERSISTENCE" if pace[0] < ref[0] else "LADDER"))
    print("  caveats: threshold zone <= 4.90 contains the registered ladder (4.8918); wholesale (ULSD) gave back most of its +28c rebound after 12-21.")
    print("           P4-05 holds 13 YES KXDIESELW-26DEC28 >4.92 @0.44 (P&L in section iii: +7.05 if print > 4.92, -5.95 if not).  One Monday = one cluster.")


# ------------------------------------------------------------------------------------------------ verification mode
def verify():
    bad = 0
    print("== VERIFY 1: every recorded constant appears in the file it cites")
    allc = [(k, v, src) for k, _, v, _, src, _ in PREREG] + [(k, v, src) for k, _, v, src in REORIG] + [(a, b, src) for a, b, src in LADDER_HIST + DIESEL_HIST]
    for k, v, src in allc:
        txt = read(src)
        found = v in txt
        if not found and v == "3.295":
            found = "3.295" in txt
        bad += 0 if found else 1
        print("   %-34s %-8s in %-62s %s" % (k, v, src, "OK" if found else "NOT FOUND"))
    for key, val in (("405_S_supported", "3.405"), ("405_S_falsified", "3.380"), ("405_S_beats_L", "3.393")):
        ok = val in read(N405)
        bad += 0 if ok else 1
        print("   threshold %-22s %-6s in %s %s" % (key, val, N405, "OK" if ok else "NOT FOUND"))
    for key, val in (("406_EB_supported", "3.320"), ("406_EB_falsified", "3.350"), ("406_EB_beats_ladder", "3.328")):
        ok = val in read(N406)
        bad += 0 if ok else 1
        print("   threshold %-22s %-6s in %s %s" % (key, val, N406, "OK" if ok else "NOT FOUND"))
    for key, val in (("DSL_supports", "4.90"), ("DSL_falsifies", "4.95")):
        ok = val in read(NMOM)
        bad += 0 if ok else 1
        print("   threshold %-22s %-6s in %s %s" % (key, val, NMOM, "OK" if ok else "NOT FOUND"))
    print("   midpoint check: (3.4229 + 3.3633)/2 = %s (405: 3.393) ; (3.2929 + 3.3633)/2 = %s (406: 3.328)" % ((d("3.4229") + d("3.3633")) / 2, (d("3.2929") + d("3.3633")) / 2))
    print("== VERIFY 2: ladder crossings recomputed from the recorded frames vs the notes")
    cases = [("gas W-28", "data/snaps/2026-12-22/0558.json.gz", "K:KXAAAGASW-26DEC28", "3.3633"), ("gas W-28", "data/snaps/2026-12-22/1614.json.gz", "K:KXAAAGASW-26DEC28", "3.3736"),
             ("gas W-28", "data/snaps/2026-12-23/0431.json.gz", "K:KXAAAGASW-26DEC28", "3.3617"), ("gas W-28", "data/snaps/2026-12-23/1614.json.gz", "K:KXAAAGASW-26DEC28", "3.3338"),
             ("diesel W-28", "data/snaps/2026-12-21/2044.json.gz", "K:KXDIESELW-26DEC28", "4.8918"), ("diesel W-28", "data/snaps/2026-12-22/1614.json.gz", "K:KXDIESELW-26DEC28", "4.9197"),
             ("diesel W-28", "data/snaps/2026-12-23/1614.json.gz", "K:KXDIESELW-26DEC28", "4.9233")]
    for lab, rel, ev, exp in cases:
        try:
            c, ts = crossing_at(rel, ev)
            ok = c is not None and abs(c - float(exp)) < 0.00006
            bad += 0 if ok else 1
            print("   %-12s %s -> %s vs note %s %s" % (lab, rel[-18:-8], "%.4f" % c if c else None, exp, "OK" if ok else "MISMATCH"))
        except Exception as e:
            bad += 1
            print("   %-12s %s: could not read (%s)" % (lab, rel, e))
    c, ts = crossing_at("data/snaps/2026-12-23/1716.json.gz", "K:KXDIESELW-26DEC28")
    fr = load_frame(os.path.join(ROOT, "data/snaps/2026-12-23/1716.json.gz"))
    lin = crossing_linear(two_sided_rows(fr, "K:KXDIESELW-26DEC28"))
    ok = abs(lin - 4.9154) < 0.00006
    bad += 0 if ok else 1
    print("   diesel W-28  12-23/1716 -> probit %.4f, linear %.4f vs desk note 4.9154 (desk read used the LINEAR variant) %s" % (c, lin, "OK" if ok else "MISMATCH"))
    for ev, cut, exp, lab in (("K:KXAAAGASD-26DEC22", dt.datetime(2026, 12, 22, 4, 59, tzinfo=UTC).timestamp(), 3.3524, "12-22 04:57:19Z"),
                              ("K:KXAAAGASD-26DEC23", dt.datetime(2026, 12, 23, 4, 59, tzinfo=UTC).timestamp(), 3.3584, "12-23 04:31:00Z, 28 min stale")):
        l = last_frame_before_close(ev)
        ok = l is not None and abs(l["cross"] - exp) < 0.00006
        bad += 0 if ok else 1
        print("   last-frame-before-close logic on %s: %s crossing %s vs note %s (frame %s, %.1f min before close) %s" %
              (ev, lab, "%.4f" % l["cross"] if l else None, exp, utc(l["ts"]) if l else None, l["age_min"] if l else -1, "OK" if ok else "MISMATCH"))
    print("== VERIFY 3: P4-06 P&L at the audit's scenario prints (p4-live-bot-audit-2026-12-23.md section 1)")
    fills = load_fills()
    book = Book(fills)
    for lab, X, exp in AUDIT_SCEN:
        got = book.pnl_at(X).quantize(D("0.01"))
        ok = got == exp
        bad += 0 if ok else 1
        print("   X = %-7s %-32s fills-derived %9s  audit %9s  %s" % (X, lab, got, exp, "MATCH" if ok else "MISMATCH"))
    for X in ("3.334", "3.358", "3.363"):
        print("   task check X = %s: %s" % (X, book.pnl_at(D(X)).quantize(D("0.01"))))
    print("   baseline: fills %d (audit 6) ; realised %s (audit 114.06) ; closed net %s (audit 116.26)" % (len(book.fills), book.real.quantize(D("0.01")), book.closed_net.quantize(D("0.01"))))
    print("== VERIFY RESULT: %s" % ("ALL OK" if bad == 0 else "%d PROBLEM(S)" % bad))
    return bad


def report(P, books, ladders, grids=True):
    section_inputs(P)
    section_i(P)
    section_ladders(ladders)
    section_ii(P, ladders)
    section_iii(P, books, grids)
    section_iv(P, ladders)
    print("\n" + "=" * 100)
    print("DO NOT CONCLUDE: n = 1 cluster; the best possible sign test over 4 Mondays is p = 0.0625 (>= 0.05); nothing here is an edge, a seat or a sizing signal.")
    print("This script wrote nothing. A SYNTHETIC print must never be copied into prints_1228.csv or any note as a result.")


# ------------------------------------------------------------------------------------------------ dry run: three SYNTHETIC print pairs + an independent hand recomputation
SYNTH = [("3.330", "4.90"), ("3.350", "4.93"), ("3.375", "4.96")]
# the desk's quoted figures (pods/P4/NOTES.md 2026-12-24 15:45Z, 2026-12-25 PM): OPEN legs only
TASK_EXPECT = {"gas": [("print <= 3.34", D("-70.94")), ("3.34 < print <= 3.36", D("47.06")), ("print > 3.36", D("61.06"))],
               "diesel": [("print > 4.92", D("7.05")), ("print <= 4.92", D("-5.95"))]}


def fee_cents(q, p):
    """taker fee ceil(0.07 * q * p * (1 - p)) in cents, exact rational arithmetic (no float rounding)."""
    from fractions import Fraction
    import math as _m
    return _m.ceil(Fraction(7, 100) * Fraction(str(q)) * Fraction(str(p)) * (1 - Fraction(str(p))) * 100)


def hand_recompute(bot):
    """INDEPENDENT of Book: reads the raw jsonl lines, exact Fractions.  Returns (legs, banked, fee_log) where legs = {inst: (side, strike, q, avg, entry_fee)} for open legs
    and banked = P&L of the legs that are fully closed (sells - buys - all fees).  fee_log = [(inst, side, q, px, recorded fee, recomputed fee, ok)]."""
    from fractions import Fraction as F
    rows = []
    for f in sorted(glob.glob(os.path.join(DATA, "fills", "*.jsonl"))):
        for line in open(f):
            if line.strip():
                r = json.loads(line)
                if r["bot"] == bot and "26DEC28" in r["inst"] and r["side"] in ("buy", "sell"):
                    rows.append(r)
    rows.sort(key=lambda r: r["ts"])
    per = {}
    fee_log = []
    for r in rows:
        q, px = F(str(r["qty"])), F(str(r["px"]))
        rec = F(str(r["fee"]))
        calc = F(fee_cents(r["qty"], r["px"]), 100)
        fee_log.append((r["inst"], r["side"], r["qty"], r["px"], rec, calc, rec == calc))
        L = per.setdefault(r["inst"], {"bq": F(0), "bc": F(0), "bf": F(0), "sq": F(0), "sp": F(0), "sf": F(0)})
        if r["side"] == "buy":
            L["bq"] += q; L["bc"] += q * px; L["bf"] += rec
        else:
            L["sq"] += q; L["sp"] += q * px; L["sf"] += rec
    legs, banked = {}, F(0)
    for inst, L in per.items():
        net = L["bq"] - L["sq"]
        if net == 0:
            banked += L["sp"] - L["bc"] - L["bf"] - L["sf"]
        elif L["sq"] == 0:
            m = re.match(r"^K:[A-Z]+-26DEC28-T?([0-9.]+):([YN])$", inst)
            legs[inst] = (m.group(2), F(m.group(1)), net, L["bc"] / L["bq"], L["bf"])
        else:
            raise SystemExit("hand_recompute: %s has a partial close, extend the hand code" % inst)
    return legs, banked, fee_log


def hand_open_pnl(legs, fuel, x):
    from fractions import Fraction as F
    x = F(str(x))
    tot = F(0)
    for inst, (side, k, q, avg, fee) in legs.items():
        if ("KXAAA" in inst) != (fuel == "gas"):
            continue
        yes = x > k
        pay = 1 if ((yes and side == "Y") or ((not yes) and side == "N")) else 0
        tot += q * pay - q * avg - fee
    return tot


def dry_run(books, ladders):
    print("#" * 100)
    print("# DRY RUN - every print below is SYNTHETIC (invented for this test, NOT a result, never store it anywhere)")
    print("# Three pairs (gas, diesel): %s" % ", ".join("(%s, %s)" % g for g in SYNTH))
    print("#" * 100)
    for i, (g, z) in enumerate(SYNTH):
        print("\n" + "#" * 100 + "\n# SYNTHETIC PAIR %d of %d: gas %s, diesel %s\n" % (i + 1, len(SYNTH), g, z) + "#" * 100)
        P = {"gas": from_exact("gas", g, "SYNTHETIC dry-run pair %d (--dry-run)" % (i + 1), True), "diesel": from_exact("diesel", z, "SYNTHETIC dry-run pair %d (--dry-run)" % (i + 1), True)}
        report(P, books, ladders, grids=(i == 0))
    # ---- independent check
    print("\n" + "#" * 100 + "\n# HAND RECOMPUTATION vs SCORER vs the desk's quoted figures (SYNTHETIC prints)\n" + "#" * 100)
    bad = 0
    from fractions import Fraction as F
    leg6, bank6, fl6 = hand_recompute("P4-06")
    leg5, bank5, fl5 = hand_recompute("P4-05")
    print("fee formula ceil(0.07*q*p*(1-p)) in cents, exact fractions, vs the fee recorded on every 12-28 fill:")
    for inst, side, q, px, rec, calc, ok in fl6 + fl5:
        bad += 0 if ok else 1
        print("   %-34s %-4s q %4s @ %-5s recorded %6.2f recomputed %6.2f %s" % (inst, side, q, px, float(rec), float(calc), "OK" if ok else "MISMATCH"))
    print("hand-computed legs (avg cost = sum(q*px)/sum(q) from the buys; entry fee = recorded):")
    for inst, (side, k, q, avg, fee) in sorted({**leg6, **leg5}.items()):
        print("   OPEN %-34s q %s  avg %s  entry cost %s + fee %s = %s" % (inst, q, float(avg), float(q * avg), float(fee), float(q * avg + fee)))
    print("   banked closed round trips (P4-06, N legs fully sold): %s dollars" % float(bank6))
    for fuel, leg, bot in (("gas", leg6, "P4-06"), ("diesel", leg5, "P4-05")):
        print("\n%s legs of %s: open-legs P&L by print" % (fuel, bot))
        print("   %-8s %-10s %12s %12s %12s   %s" % ("print", "x(mid)", "scorer", "hand", "desk quote", "status"))
        pts = [g for g, _ in SYNTH] if fuel == "gas" else [z for _, z in SYNTH]
        exp_for = (lambda v: TASK_EXPECT["gas"][0 if D(v) <= D("3.34") else (1 if D(v) <= D("3.36") else 2)][1]) if fuel == "gas" else (lambda v: TASK_EXPECT["diesel"][0 if D(v) > D("4.92") else 1][1])
        for v in pts:
            sc = books[bot].open_pnl_at(d(v), fuel).quantize(D("0.01"))
            hd = D(str(round(float(hand_open_pnl(leg, fuel, v)), 2))).quantize(D("0.01"))
            ex = exp_for(v)
            ok = (sc == hd == ex)
            bad += 0 if ok else 1
            print("   %-8s %-10s %12s %12s %12s   %s" % (v, mid(bracket_of(d(v))), sc, hd, ex, "PASS" if ok else "MISMATCH"))
        if fuel == "gas":
            print("   total 12-28 book (open legs + banked %s): " % float(bank6) + ", ".join("%s -> scorer %s / hand %s" % (v, books[bot].pnl_at(d(v), "gas").quantize(D("0.01")), round(float(hand_open_pnl(leg, 'gas', v) + bank6), 2)) for v in pts))
            tot_ok = all(abs(float(books[bot].pnl_at(d(v), "gas")) - float(hand_open_pnl(leg, "gas", v) + bank6)) < 0.005 for v in pts)
            bad += 0 if tot_ok else 1
            print("   total check (scorer total == hand open + hand banked): %s" % ("PASS" if tot_ok else "MISMATCH"))
    # exact boundary prints (strictly greater): a print ON a strike pays NO
    print("\nboundary prints (YES iff strictly greater): ")
    for v, fuel, bot, leg in (("3.340", "gas", "P4-06", leg6), ("3.360", "gas", "P4-06", leg6), ("4.920", "diesel", "P4-05", leg5)):
        sc = books[bot].open_pnl_at(d(v), fuel).quantize(D("0.01"))
        hd = round(float(hand_open_pnl(leg, fuel, v)), 2)
        ok = abs(float(sc) - hd) < 0.005
        bad += 0 if ok else 1
        print("   print exactly %s (%s): scorer %s hand %s %s" % (v, fuel, sc, hd, "PASS" if ok else "MISMATCH"))
    # independent verdict check on the bracket midpoint (plain comparisons, written separately from rules_gas / rules_diesel)
    print("\nverdict plumbing (bracket midpoint x, registered readings), independent comparisons:")
    for g, z in SYNTH:
        x = mid(bracket_of(d(g)))
        s_v = "FALSIFIED" if x <= D("3.380") else ("SUPPORTED" if x >= D("3.405") else "UNDECIDED")
        e_v = "SUPPORTED" if x <= D("3.320") else ("FALSIFIED" if x >= D("3.350") else "UNDECIDED")
        got = rules_gas(x)
        ok = got[0][3].split(" ")[1] == s_v and got[2][3].split(" ")[1] == e_v and (got[1][3] == "S BEATS L") == (x > D("3.393")) and (got[3][3] == "EB BEATS L") == (x < D("3.328"))
        xz = mid(bracket_of(d(z)))
        z_v = "SUPPORTED" if xz <= D("4.90") else ("FALSIFIED" if xz > D("4.95") else "UNDECIDED")
        okz = z_v in rules_diesel(xz)[0][3].upper()
        bad += 0 if (ok and okz) else 1
        print("   gas %s x=%s: S %s, EB %s, S>L %s, EB<L %s | diesel %s x=%s: persistence %s  %s" % (g, x, s_v, e_v, x > D("3.393"), x < D("3.328"), z, xz, z_v, "PASS" if (ok and okz) else "MISMATCH"))
    print("\nDRY-RUN RESULT: %s" % ("ALL PASS" if bad == 0 else "%d MISMATCH(ES)" % bad))
    return bad


def main():
    global DATA
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gas", help="exact AAA gas print for 12-28, e.g. 3.3634")
    ap.add_argument("--diesel", help="exact AAA diesel print for 12-28, e.g. 4.9012")
    ap.add_argument("--gas-bin", nargs=2, metavar=("LO", "HI"), help="settled gas bracket (LO, HI] from the finalized rungs")
    ap.add_argument("--diesel-bin", nargs=2, metavar=("LO", "HI"), help="settled diesel bracket (LO, HI]")
    ap.add_argument("--results-json", help="JSON of connector get_market results for 26DEC28 rungs {ticker: yes/no} (also accepts the engine's settled.json shape {ticker: [1.0, ts]})")
    ap.add_argument("--csv", default=os.path.join(ROOT, "research", "notes", "p4-1228-scorer-2026-12-24", "prints_1228.csv"), help="prints CSV (default: the 12-24 scorer's prints_1228.csv)")
    ap.add_argument("--final", action="store_true", help="mark CLI prints as the real print (default: SYNTHETIC dry run)")
    ap.add_argument("--no-print", action="store_true", help="ignore every print source")
    ap.add_argument("--no-settled", action="store_true", help="do not read the 12-28 rung results from data/meta/settled.json")
    ap.add_argument("--data", help="alternative data/ directory (fixture tests only; --verify always reads the real repo)")
    ap.add_argument("--dry-run", action="store_true", help="run the three SYNTHETIC print pairs and check every P&L figure against a hand recomputation from the raw fills")
    ap.add_argument("--verify", action="store_true", help="self-check against the notes and the audit")
    a = ap.parse_args()
    if a.data:
        DATA = os.path.abspath(a.data)
    if a.verify:
        sys.exit(1 if verify() else 0)
    books = {"P4-06": Book(load_fills("P4-06")), "P4-05": Book(load_fills("P4-05"))}
    ladders = {ev: last_frame_before_close(ev) for ev in ("K:KXAAAGASW-26DEC28", "K:KXAAAGASD-26DEC28", "K:KXDIESELW-26DEC28", "K:KXDIESELD-26DEC28")}
    if a.dry_run:
        sys.exit(1 if dry_run(books, ladders) else 0)
    P = gather_prints(a)
    report(P, books, ladders)


if __name__ == "__main__":
    main()
